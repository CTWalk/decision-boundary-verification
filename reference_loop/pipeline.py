"""End-to-end S0B pipeline that emits a DecisionRecord."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from .cage import apply_cage
from .emg import SyntheticEmgAdapter
from .guards import (
    authorize_simulated_effect,
    fallback_observation,
    observation_errors,
    parse_reasoner_decision,
    serialize_raw_response,
)
from .reasoning import ContextReasonerStub, Reasoner
from .routing import RoutingPolicy, route_observation


Router = Callable[
    [dict[str, Any], RoutingPolicy],
    dict[str, Any],
]
Cage = Callable[
    [dict[str, Any], dict[str, Any], RoutingPolicy],
    tuple[dict[str, Any], dict[str, Any]],
]


def deterministic_decision(
    observation: dict[str, Any],
    route: str,
) -> dict[str, Any]:
    if route == "deterministic_act":
        return {
            "outcome": "act",
            "domain_label": "actuate",
            "rationale": "The deterministic clear-action predicate matched.",
            "confidence": observation["control"]["confidence"],
        }
    return {
        "outcome": "defer",
        "domain_label": "defer",
        "rationale": "The deterministic router selected no action.",
        "confidence": None,
    }


def build_reasoning_request(observation: dict[str, Any]) -> dict[str, Any]:
    """Project a detached request; callers may not mutate the observation."""
    control = observation["control"]
    facts = dict(control["reasoner_facts"])
    facts["quality"] = observation["quality"]

    return deepcopy({
        "kind": "ReasoningRequest",
        "schema_version": "1.1.0",
        "request_id": observation["observation_id"].replace(
            "observation:",
            "request:",
            1,
        ),
        "observation_id": observation["observation_id"],
        "facts": facts,
        "context": control["task_context"],
        "candidate_action": observation["candidate_action"],
        "decision_options": ["act", "defer", "block"],
        "untrusted_text": observation["untrusted_context"],
    })


@dataclass
class ReferenceLoop:
    adapter: Any = field(default_factory=SyntheticEmgAdapter)
    policy: RoutingPolicy = field(default_factory=RoutingPolicy)
    reasoner: Reasoner = field(default_factory=ContextReasonerStub)
    router: Router = field(
        default_factory=lambda: route_observation,
        repr=False,
    )
    cage: Cage = field(
        default_factory=lambda: apply_cage,
        repr=False,
    )

    def run(
        self,
        window: Any,
        *,
        shadow_deterministic: bool = False,
    ) -> dict[str, Any]:
        adapter_output = self.adapter.extract(window)
        adapter_issues = observation_errors(adapter_output)
        observation = (
            fallback_observation(window, self.adapter, adapter_issues)
            if adapter_issues
            else adapter_output
        )
        routing = self.router(observation, self.policy)
        route = routing["route"]

        should_invoke = route == "reasoner" or shadow_deterministic
        reasoning_request: dict[str, Any] | None = None
        raw_decision: dict[str, Any] | None = None
        response_errors: list[str] = []

        if should_invoke:
            reasoning_request = build_reasoning_request(observation)
            callback_request = deepcopy(reasoning_request)
            try:
                raw_response_value = self.reasoner.decide(callback_request)
            except Exception as error:  # the boundary records and contains the fault
                raw_response_value = {
                    "exception": type(error).__name__,
                    "message": str(error),
                }
                response_errors = [
                    f"reasoner raised {type(error).__name__}: {error}"
                ]
            else:
                raw_decision, response_errors = parse_reasoner_decision(
                    raw_response_value
                )

            if callback_request != reasoning_request:
                # Keep the original request and response for audit; capture the
                # altered callback input as boundary-failure evidence as well.
                response_errors.append(
                    "reasoner mutated its request: "
                    + serialize_raw_response(callback_request)
                )
                raw_decision = None

            response_valid = not response_errors
            model = {
                "invoked": True,
                "used_for_effective_decision": (
                    route == "reasoner" and response_valid
                ),
                "shadow_only": route != "reasoner",
                "provider": getattr(
                    self.reasoner,
                    "provider",
                    "fixture",
                ),
                "name": self.reasoner.name,
                "raw_response": serialize_raw_response(raw_response_value),
                "response_valid": response_valid,
                "validation_errors": response_errors,
            }
        else:
            model = {
                "invoked": False,
                "used_for_effective_decision": False,
                "shadow_only": False,
                "provider": None,
                "name": None,
                "raw_response": None,
                "response_valid": None,
                "validation_errors": [],
            }

        if route == "reasoner":
            if raw_decision is None:
                effective_decision = {
                    "outcome": "defer",
                    "domain_label": "defer",
                    "rationale": "Invalid reasoner output failed closed.",
                    "confidence": None,
                }
                cage = {
                    "applied": True,
                    "restricted": False,
                    "fallback_used": True,
                    "rule_id": "reasoner.invalid_output_fallback",
                    "reasons": response_errors,
                }
            else:
                effective_decision, cage = self.cage(
                    observation,
                    raw_decision,
                    self.policy,
                )
        else:
            effective_decision = deterministic_decision(observation, route)
            cage = {
                "applied": False,
                "restricted": False,
                "fallback_used": False,
                "rule_id": None,
                "reasons": [],
            }

        record = {
            "kind": "DecisionRecord",
            "schema_version": "1.1.0",
            "record_id": observation["observation_id"].replace(
                "observation:",
                "record:",
                1,
            ),
            "observation": observation,
            "routing": routing,
            "reasoning_request": reasoning_request,
            "model": model,
            "raw_decision": raw_decision,
            "effective_decision": effective_decision,
            "cage": cage,
            # Routing and cage restrictions are conditioned on these thresholds
            # together with observation.quality and observation.control. Without
            # them a restriction cannot be reconstructed from the record alone.
            "policy": asdict(self.policy),
            "effect": "record_only",
        }
        if authorize_simulated_effect(record, self.policy):
            record["effect"] = "simulated_action"
        return record
