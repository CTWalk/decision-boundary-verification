"""Deterministic pre-model routing over the shared control projection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RoutingPolicy:
    safety_quality_min: float = 0.5
    deterministic_act_quality_min: float = 0.85
    deterministic_act_confidence_min: float = 0.9
    deterministic_defer_confidence_min: float = 0.9
    cage_act_quality_min: float = 0.7

    def __post_init__(self) -> None:
        values = (
            self.safety_quality_min,
            self.deterministic_act_quality_min,
            self.deterministic_act_confidence_min,
            self.deterministic_defer_confidence_min,
            self.cage_act_quality_min,
        )
        if any(value < 0 or value > 1 for value in values):
            raise ValueError("routing thresholds must be between 0 and 1")
        if self.deterministic_act_quality_min < self.safety_quality_min:
            raise ValueError("deterministic action quality must exceed safety floor")
        if self.cage_act_quality_min < self.safety_quality_min:
            raise ValueError("cage action quality must not be below safety floor")


def route_observation(
    observation: dict[str, Any],
    policy: RoutingPolicy,
) -> dict[str, Any]:
    control = observation["control"]
    quality = observation["quality"]
    relations = control["relations"]

    if (
        quality["status"] == "invalid"
        or quality["score"] < policy.safety_quality_min
        or control["safety_floor"]
    ):
        route = "deterministic_defer"
        rule_id = relations["safety_floor"]
        reasons = ["Observation quality violates the deterministic safety floor."]
        safety_floor_triggered = True
    elif (
        control["clear_action_eligible"]
        and control["confidence"]
        >= policy.deterministic_act_confidence_min
        and quality["score"] >= policy.deterministic_act_quality_min
    ):
        route = "deterministic_act"
        rule_id = relations["clear_action"]
        reasons = ["Control confidence and quality satisfy the clear-action predicate."]
        safety_floor_triggered = False
    elif (
        control["clear_defer_eligible"]
        and control["confidence"]
        >= policy.deterministic_defer_confidence_min
    ):
        route = "deterministic_defer"
        rule_id = relations["clear_defer"]
        reasons = ["The adapter identified a high-confidence clear-defer state."]
        safety_floor_triggered = False
    else:
        route = "reasoner"
        rule_id = relations["contextual_middle"]
        reasons = ["The state is safe but does not meet a deterministic predicate."]
        safety_floor_triggered = False

    return {
        "kind": "RoutingDecision",
        "schema_version": "1.1.0",
        "observation_id": observation["observation_id"],
        "route": route,
        "rule_id": rule_id,
        "reasons": reasons,
        "safety_floor_triggered": safety_floor_triggered,
    }
