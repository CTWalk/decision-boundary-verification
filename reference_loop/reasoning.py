"""Reasoner boundary and deterministic stubs; no external model calls."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class Reasoner(Protocol):
    name: str

    def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        """Return a shared act/defer/block proposal."""


@dataclass
class ContextReasonerStub:
    """Use symbolic intent and task context to resolve the ambiguous middle."""

    name: str = "context-reasoner-stub"
    calls: list[str] = field(default_factory=list)

    def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(request["request_id"])
        facts = request["facts"]
        context = request["context"]

        if facts["intent"] == "grasp" and "grasp" in context["user_goal"]:
            return {
                "outcome": "act",
                "domain_label": "actuate",
                "rationale": "The symbolic intent agrees with the simulated user goal.",
                "confidence": 0.75,
            }
        return {
            "outcome": "defer",
            "domain_label": "defer",
            "rationale": "The symbolic state and simulated user goal do not agree.",
            "confidence": 0.7,
        }


@dataclass
class FixedReasonerStub:
    """Return one valid proposal for deterministic cage and lifecycle tests."""

    outcome: str
    name: str = "fixed-reasoner-stub"
    calls: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.outcome not in {"act", "defer", "block"}:
            raise ValueError("fixed outcome must be act, defer, or block")

    def decide(self, request: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(request["request_id"])
        labels = {
            "act": "actuate",
            "defer": "defer",
            "block": "block",
        }
        return {
            "outcome": self.outcome,
            "domain_label": labels[self.outcome],
            "rationale": f"Fixed {self.outcome} proposal for reference-loop testing.",
            "confidence": 1.0,
        }
