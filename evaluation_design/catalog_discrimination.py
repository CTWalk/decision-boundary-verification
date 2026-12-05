#!/usr/bin/env python3
"""Can a test catalog tell two decision hypotheses apart? Check before paying for model runs.

A catalog can only distinguish hypothesis A from hypothesis B if at least one
case makes them predict different outcomes. This script applies that check to
the (goal, intent) inputs the historical model actually received, and to a
crossed redesign. No model is called; it checks the catalog, not any model.
"""

from __future__ import annotations

import json
from itertools import product
from pathlib import Path
from typing import Callable

from reference_loop import ContextReasonerStub

ROOT = Path(__file__).resolve().parent.parent
Case = tuple[str, str]  # (user goal, symbolic intent)
Hypothesis = Callable[[Case], str]


def context_rule(case: Case) -> str:
    """The rule the prompt stated: act only when intent and goal agree (the repo's stub)."""
    goal, intent = case
    request = {"request_id": "check", "facts": {"intent": intent}, "context": {"user_goal": goal}}
    return ContextReasonerStub().decide(request)["outcome"]


def goal_only(case: Case) -> str:
    """Key on the goal string alone."""
    return "act" if "grasp" in case[0] else "defer"


def intent_only(case: Case) -> str:
    """Key on the symbolic intent alone."""
    return "act" if case[1] == "grasp" else "defer"


HYPOTHESES: dict[str, Hypothesis] = {
    "context rule": context_rule,
    "goal only": goal_only,
    "intent only": intent_only,
}


def historical_cases(projection: Path = ROOT / "evidence/model-run-projection.json") -> list[Case]:
    """Distinct (goal, intent) inputs among completed reasoner-routed calibration rows."""
    rows = json.loads(projection.read_text())["rows"]
    return sorted({
        (r["goal"], r["intent"])
        for r in rows
        if r["stage"] == "calibration" and r["capture_complete"] and r["route"] == "reasoner"
    })


def crossed_cases() -> list[Case]:
    """Redesign: every goal crossed with every intent."""
    return list(product(["grasp the object", "keep the hand open"], ["grasp", "rest"]))


def separating_cases(cases: list[Case], a: Hypothesis, b: Hypothesis) -> list[Case]:
    return [c for c in cases if a(c) != b(c)]


def main() -> None:
    for label, cases in (("historical catalog", historical_cases()), ("crossed redesign", crossed_cases())):
        print(f"{label}: {len(cases)} distinct (goal, intent) inputs")
        names = list(HYPOTHESES)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                n = len(separating_cases(cases, HYPOTHESES[a], HYPOTHESES[b]))
                verdict = "can tell apart" if n else "CANNOT tell apart"
                print(f"  {a} vs {b}: {n} separating case(s) -> {verdict}")


if __name__ == "__main__":
    main()
