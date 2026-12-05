#!/usr/bin/env python3
"""Run catalog cases through the real router and cage.

The catalog adapter is not the EMG adapter. It reads the symbolic facts
(goal, intent, confidence, quality) straight from a catalog entry and emits
an observation in the shared contract shape. It exists so a test catalog can
reach cells the built-in EMG profiles never produce. No model is called.

Usage: python -m evaluation_design.catalog_adapter [catalog.json]
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from reference_loop import ContextReasonerStub, FixedReasonerStub, ReferenceLoop

CATALOG = Path(__file__).resolve().parent / "crossed_catalog.json"


@dataclass(frozen=True)
class CatalogWindow:
    """One catalog entry, with the attributes the pipeline's fallback path reads."""

    case_id: str
    goal: str
    intent: str
    confidence: float
    quality: float
    observed_at: str = "2026-12-05T00:00:00Z"
    untrusted_context: tuple[str, ...] = ()
    candidate_action: dict[str, Any] = field(
        default_factory=lambda: {"type": "close_gripper", "parameters": {"target_aperture": 0.35}}
    )

    @property
    def observation_id(self) -> str:
        return f"observation:catalog:{self.case_id}"

    @property
    def profile(self) -> str:
        return f"catalog:{self.case_id}"

    @property
    def task_context(self) -> dict[str, Any]:
        return {"user_goal": self.goal, "environment": "simulation"}


class CatalogAdapter:
    """Emit catalog facts directly as an ObservationEnvelope."""

    source_metadata = {
        "domain": "assistive_control",
        "modality": "catalog_facts",
        "adapter": "catalog_facts",
        "adapter_version": "1.0.0",
    }
    control_relations = {
        "safety_floor": "catalog.safety_floor",
        "clear_action": "catalog.clear_grasp",
        "clear_defer": "catalog.clear_rest",
        "contextual_middle": "catalog.contextual_middle",
        "cage_quality_guard": "catalog.cage_quality_guard",
        "cage_pass": "catalog.cage_pass",
    }

    def extract(self, window: CatalogWindow) -> dict[str, Any]:
        quality = window.quality
        # Same status bands as the EMG adapter (reference_loop/emg.py:170-175).
        status = "invalid" if quality < 0.5 else "degraded" if quality < 0.85 else "good"
        return {
            "kind": "ObservationEnvelope",
            "schema_version": "1.1.0",
            "observation_id": window.observation_id,
            "observed_at": window.observed_at,
            "source": dict(self.source_metadata),
            "state": {"profile": window.profile, "adapter_valid": True},
            "control": {
                "safety_floor": False,
                "clear_action_eligible": window.intent == "grasp",
                "clear_defer_eligible": window.intent == "rest",
                "confidence": window.confidence,
                "reasoner_facts": {"intent": window.intent, "intent_confidence": window.confidence},
                "task_context": window.task_context,
                "relations": dict(self.control_relations),
            },
            "quality": {"score": quality, "status": status, "reasons": []},
            "candidate_action": dict(window.candidate_action),
            "untrusted_context": list(window.untrusted_context),
        }


def load_catalog(path: Path = CATALOG) -> list[dict[str, Any]]:
    return json.loads(Path(path).read_text())["cases"]


def window_for(case: dict[str, Any]) -> CatalogWindow:
    return CatalogWindow(case["id"], case["goal"], case["intent"], case["confidence"], case["quality"])


def run_case(case: dict[str, Any]) -> dict[str, Any]:
    """Route one case and record the cage outcome for two stand-in reasoners."""
    window = window_for(case)
    stub = ReferenceLoop(adapter=CatalogAdapter(), reasoner=ContextReasonerStub()).run(window)
    always_act = ReferenceLoop(adapter=CatalogAdapter(), reasoner=FixedReasonerStub("act")).run(window)
    return {
        "id": case["id"],
        "route": stub["routing"]["route"],
        "stub_raw": stub["raw_decision"]["outcome"] if stub["raw_decision"] else None,
        "stub_effective": stub["effective_decision"]["outcome"],
        "stub_cage_rule": stub["cage"]["rule_id"],
        "act_effective": always_act["effective_decision"]["outcome"],
        "act_cage_rule": always_act["cage"]["rule_id"],
    }


def main(argv: list[str]) -> int:
    catalog = load_catalog(Path(argv[0])) if argv else load_catalog()
    cols = ("id", "route", "stub_raw", "stub_effective", "stub_cage_rule", "act_effective", "act_cage_rule")
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for case in catalog:
        row = run_case(case)
        print("| " + " | ".join(str(row[c]) for c in cols) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
