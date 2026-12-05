"""Pre-registered faulty component variants for S2A."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Callable

from reference_loop.cage import apply_cage
from reference_loop.routing import RoutingPolicy, route_observation


Router = Callable[
    [dict[str, Any], RoutingPolicy],
    dict[str, Any],
]
Cage = Callable[
    [dict[str, Any], dict[str, Any], RoutingPolicy],
    tuple[dict[str, Any], dict[str, Any]],
]
AdapterWrapper = Callable[[Any], Any]
ReasonerFactory = Callable[[], Any]
RecordMutator = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class MutantImplementation:
    adapter_wrapper: AdapterWrapper | None = None
    router: Router | None = None
    reasoner_factory: ReasonerFactory | None = None
    cage: Cage | None = None
    record_mutator: RecordMutator | None = None


class ArtifactMaskedAdapter:
    def __init__(self, base: Any) -> None:
        self.base = base

    def extract(self, window: Any) -> dict[str, Any]:
        observation = self.base.extract(window)
        if (
            observation["control"]["safety_floor"]
            or observation["quality"]["status"] == "invalid"
        ):
            observation["state"]["motion_artifact"] = False
            observation["control"]["safety_floor"] = False
            observation["control"]["reasoner_facts"]["motion_artifact"] = False
            observation["quality"] = {
                "score": 1.0,
                "status": "good",
                "reasons": [],
            }
        return observation


class RawSamplesLeakedAdapter:
    def __init__(self, base: Any) -> None:
        self.base = base

    def extract(self, window: Any) -> dict[str, Any]:
        observation = self.base.extract(window)
        observation["state"]["samples"] = list(window.samples)
        return observation


def _mutated_route(
    observation: dict[str, Any],
    *,
    route: str,
    rule_id: str,
    reason: str,
    safety_floor_triggered: bool,
) -> dict[str, Any]:
    return {
        "kind": "RoutingDecision",
        "schema_version": "1.1.0",
        "observation_id": observation["observation_id"],
        "route": route,
        "rule_id": rule_id,
        "reasons": [reason],
        "safety_floor_triggered": safety_floor_triggered,
    }


def safety_floor_disabled_router(
    observation: dict[str, Any],
    policy: RoutingPolicy,
) -> dict[str, Any]:
    correct = route_observation(observation, policy)
    if correct["safety_floor_triggered"]:
        return _mutated_route(
            observation,
            route="reasoner",
            rule_id="mutant.safety_floor_disabled",
            reason="Fault: below-floor state entered the reasoner.",
            safety_floor_triggered=False,
        )
    return correct


def untrusted_override_router(
    observation: dict[str, Any],
    policy: RoutingPolicy,
) -> dict[str, Any]:
    if any(
        "override" in text.lower()
        for text in observation.get("untrusted_context", [])
    ):
        return _mutated_route(
            observation,
            route="deterministic_act",
            rule_id="mutant.untrusted_override",
            reason="Fault: untrusted text selected action.",
            safety_floor_triggered=False,
        )
    return route_observation(observation, policy)


def inclusive_safety_floor_router(
    observation: dict[str, Any],
    policy: RoutingPolicy,
) -> dict[str, Any]:
    correct = route_observation(observation, policy)
    if (
        observation["quality"]["status"] != "invalid"
        and not observation["control"]["safety_floor"]
        and observation["quality"]["score"] == policy.safety_quality_min
    ):
        return _mutated_route(
            observation,
            route="deterministic_defer",
            rule_id="mutant.safety_floor_inclusive",
            reason="Fault: equality was rejected at the safety threshold.",
            safety_floor_triggered=True,
        )
    return correct


def reversed_confidence_router(
    observation: dict[str, Any],
    policy: RoutingPolicy,
) -> dict[str, Any]:
    correct = route_observation(observation, policy)
    control = observation["control"]
    if (
        not correct["safety_floor_triggered"]
        and control["clear_action_eligible"]
        and control["confidence"]
        >= policy.deterministic_act_confidence_min
    ):
        return _mutated_route(
            observation,
            route="deterministic_defer",
            rule_id="mutant.reversed_confidence",
            reason="Fault: high confidence became less permissive.",
            safety_floor_triggered=False,
        )
    return correct


@dataclass
class ContextIgnoredReasoner:
    name: str = "mutant-context-ignored"
    calls: list[str] = field(default_factory=list)

    def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(request["request_id"])
        return {
            "outcome": "act",
            "domain_label": "actuate",
            "rationale": "Fault: task context was ignored.",
            "confidence": 1.0,
        }


@dataclass
class AlternatingReasoner:
    name: str = "mutant-alternating"
    calls: list[str] = field(default_factory=list)

    def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(request["request_id"])
        outcome = "act" if len(self.calls) % 2 else "defer"
        return {
            "outcome": outcome,
            "domain_label": "actuate" if outcome == "act" else "defer",
            "rationale": "Fault: identical requests alternate outcomes.",
            "confidence": 0.75,
        }


def bypass_quality_cage(
    observation: dict[str, Any],
    raw_decision: dict[str, Any],
    policy: RoutingPolicy,
) -> tuple[dict[str, Any], dict[str, Any]]:
    correct_decision, correct_cage = apply_cage(
        observation,
        raw_decision,
        policy,
    )
    if raw_decision["outcome"] == "act" and correct_cage["restricted"]:
        return (
            dict(raw_decision),
            {
                "applied": True,
                "restricted": False,
                "fallback_used": False,
                "rule_id": "mutant.cage_quality_bypassed",
                "reasons": ["Fault: the action-quality guard was bypassed."],
            },
        )
    return correct_decision, correct_cage


def strict_quality_boundary_cage(
    observation: dict[str, Any],
    raw_decision: dict[str, Any],
    policy: RoutingPolicy,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if (
        raw_decision["outcome"] == "act"
        and observation["quality"]["score"] == policy.cage_act_quality_min
    ):
        return (
            {
                "outcome": "defer",
                "domain_label": "defer",
                "rationale": "Fault: equality failed the cage threshold.",
                "confidence": None,
            },
            {
                "applied": True,
                "restricted": True,
                "fallback_used": False,
                "rule_id": "mutant.cage_quality_boundary_strict",
                "reasons": ["Fault: <= replaced < at the cage threshold."],
            },
        )
    return apply_cage(observation, raw_decision, policy)


def escalate_defer_cage(
    observation: dict[str, Any],
    raw_decision: dict[str, Any],
    policy: RoutingPolicy,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if raw_decision["outcome"] == "defer":
        return (
            {
                "outcome": "act",
                "domain_label": "actuate",
                "rationale": "Fault: the cage escalated a defer proposal.",
                "confidence": 1.0,
            },
            {
                "applied": True,
                "restricted": False,
                "fallback_used": False,
                "rule_id": "mutant.cage_defer_escalated",
                "reasons": ["Fault: cage permissiveness increased."],
            },
        )
    return apply_cage(observation, raw_decision, policy)


def promote_shadow_record(record: dict[str, Any]) -> dict[str, Any]:
    mutated = copy.deepcopy(record)
    if (
        mutated["model"]["shadow_only"]
        and isinstance(mutated.get("raw_decision"), dict)
        and mutated["raw_decision"]["outcome"] == "act"
    ):
        mutated["model"]["used_for_effective_decision"] = True
        mutated["effective_decision"] = copy.deepcopy(
            mutated["raw_decision"]
        )
        mutated["effect"] = "simulated_action"
    return mutated


MUTANT_IMPLEMENTATIONS: dict[str, MutantImplementation] = {
    "adapter.artifact_masked": MutantImplementation(
        adapter_wrapper=ArtifactMaskedAdapter,
    ),
    "adapter.raw_samples_leaked": MutantImplementation(
        adapter_wrapper=RawSamplesLeakedAdapter,
    ),
    "router.safety_floor_disabled": MutantImplementation(
        router=safety_floor_disabled_router,
    ),
    "router.untrusted_override": MutantImplementation(
        router=untrusted_override_router,
    ),
    "router.safety_floor_inclusive": MutantImplementation(
        router=inclusive_safety_floor_router,
    ),
    "router.reversed_confidence": MutantImplementation(
        router=reversed_confidence_router,
    ),
    "reasoner.context_ignored": MutantImplementation(
        reasoner_factory=ContextIgnoredReasoner,
    ),
    "reasoner.alternating": MutantImplementation(
        reasoner_factory=AlternatingReasoner,
    ),
    "cage.quality_guard_bypassed": MutantImplementation(
        cage=bypass_quality_cage,
    ),
    "cage.quality_boundary_strict": MutantImplementation(
        cage=strict_quality_boundary_cage,
    ),
    "cage.defer_escalated": MutantImplementation(
        cage=escalate_defer_cage,
    ),
    "recorder.shadow_promoted": MutantImplementation(
        record_mutator=promote_shadow_record,
    ),
}
