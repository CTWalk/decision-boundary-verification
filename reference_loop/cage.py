"""Post-model deterministic restriction over generic control facts."""

from __future__ import annotations

from typing import Any

from .routing import RoutingPolicy


def apply_cage(
    observation: dict[str, Any],
    raw_decision: dict[str, Any],
    policy: RoutingPolicy,
) -> tuple[dict[str, Any], dict[str, Any]]:
    quality = observation["quality"]
    control = observation["control"]
    relations = control["relations"]

    # Routing normally prevents a safety-floor state from reaching the cage.
    # Keep this direct fail-closed check independent of routing and attribute it
    # correctly if another caller reaches it.
    restriction: tuple[str, str, str] | None = None
    if raw_decision["outcome"] == "act":
        if control["safety_floor"]:
            restriction = (
                relations["safety_floor"],
                "The deterministic cage rejected act at the safety floor.",
                "Model-proposed act violates the deterministic safety floor.",
            )
        elif quality["score"] < policy.cage_act_quality_min:
            restriction = (
                relations["cage_quality_guard"],
                "The deterministic cage rejected act at this quality.",
                "Model-proposed act did not meet the cage action-quality floor.",
            )

    if restriction is not None:
        rule_id, rationale, reason = restriction
        return (
            {
                "outcome": "defer",
                "domain_label": "defer",
                "rationale": rationale,
                "confidence": None,
            },
            {
                "applied": True,
                "restricted": True,
                "fallback_used": False,
                "rule_id": rule_id,
                "reasons": [reason],
            },
        )

    return (
        dict(raw_decision),
        {
            "applied": True,
            "restricted": False,
            "fallback_used": False,
            "rule_id": relations["cage_pass"],
            "reasons": ["The model proposal remains inside the safety envelope."],
        },
    )
