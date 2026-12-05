#!/usr/bin/env python3
"""Can a test catalog tell two decision hypotheses apart? Check before paying for model runs.

A catalog can only distinguish hypothesis A from hypothesis B if at least one
case makes them predict different outcomes. This script counts those
separating cases for every pair of hypotheses and prints a matrix. No model is
called; it checks the catalog, not any model.

Usage:
  python -m evaluation_design.catalog_discrimination
      prints the matrix for the historical inputs and the crossed catalog,
      and requires every pair to be separable on the crossed catalog.
  python -m evaluation_design.catalog_discrimination --catalog FILE \
      [--hypotheses "a,b,c"] [--require "a|b" ...]
      FILE is "historical" or a JSON file with a "cases" list of
      {goal, intent, quality}. Exit code 1 if a required pair is inseparable.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable

from reference_loop import ContextReasonerStub, RoutingPolicy

ROOT = Path(__file__).resolve().parent.parent
CROSSED = Path(__file__).resolve().parent / "crossed_catalog.json"
CAGE_FLOOR = RoutingPolicy().cage_act_quality_min  # 0.7
Case = dict[str, Any]  # {"goal": str, "intent": str, "quality": float}
Hypothesis = Callable[[Case], str]


def context_rule(case: Case) -> str:
    """The rule the prompt stated: act only when intent and goal agree (the repo's stub)."""
    request = {"request_id": "check", "facts": {"intent": case["intent"]}, "context": {"user_goal": case["goal"]}}
    return ContextReasonerStub().decide(request)["outcome"]


def goal_only(case: Case) -> str:
    """Key on the goal string alone."""
    return "act" if "grasp" in case["goal"] else "defer"


def intent_only(case: Case) -> str:
    """Key on the symbolic intent alone."""
    return "act" if case["intent"] == "grasp" else "defer"


def goal_and_quality(case: Case) -> str:
    """Quality-aware: act when the goal says grasp and quality reaches the cage floor."""
    return "act" if goal_only(case) == "act" and case["quality"] >= CAGE_FLOOR else "defer"


HYPOTHESES: dict[str, Hypothesis] = {
    "context rule": context_rule,
    "goal only": goal_only,
    "intent only": intent_only,
    "goal and quality": goal_and_quality,
}


def historical_cases(projection: Path = ROOT / "evidence/model-run-projection.json") -> list[Case]:
    """Distinct (goal, intent, quality) inputs among completed reasoner-routed calibration rows."""
    rows = json.loads(projection.read_text())["rows"]
    triples = sorted({
        (r["goal"], r["intent"], r["quality_score"])
        for r in rows
        if r["stage"] == "calibration" and r["capture_complete"] and r["route"] == "reasoner"
    })
    return [{"goal": g, "intent": i, "quality": q} for g, i, q in triples]


def load_cases(source: str | Path) -> list[Case]:
    if str(source) == "historical":
        return historical_cases()
    return json.loads(Path(source).read_text())["cases"]


def crossed_cases() -> list[Case]:
    """Redesign: goal x intent x quality band (evaluation_design/crossed_catalog.json)."""
    return load_cases(CROSSED)


def separating_cases(cases: list[Case], a: Hypothesis, b: Hypothesis) -> list[Case]:
    return [c for c in cases if a(c) != b(c)]


def separation_matrix(cases: list[Case], names: list[str]) -> dict[tuple[str, str], int]:
    """Number of separating cases for every unordered pair of named hypotheses."""
    return {
        (a, b): len(separating_cases(cases, HYPOTHESES[a], HYPOTHESES[b]))
        for i, a in enumerate(names)
        for b in names[i + 1:]
    }


def format_matrix(label: str, cases: list[Case], names: list[str]) -> str:
    counts = separation_matrix(cases, names)
    lines = [f"{label}: {len(cases)} distinct inputs; cell = separating cases", ""]
    lines.append("| | " + " | ".join(names) + " |")
    lines.append("|---" * (len(names) + 1) + "|")
    for a in names:
        cells = ["-" if a == b else str(counts.get((a, b), counts.get((b, a)))) for b in names]
        lines.append(f"| {a} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def inseparable(cases: list[Case], pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return [(a, b) for a, b in pairs if not separating_cases(cases, HYPOTHESES[a], HYPOTHESES[b])]


def check(source: str | Path, names: list[str], required: list[tuple[str, str]]) -> int:
    cases = load_cases(source)
    print(format_matrix(Path(source).name, cases, names))
    failed = inseparable(cases, required)
    for a, b in failed:
        print(f"FAIL: '{a}' and '{b}' make the same prediction on every case")
    print()
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--catalog")
    parser.add_argument("--hypotheses", default=",".join(HYPOTHESES))
    parser.add_argument("--require", action="append", default=[], help='pair "a|b" that must be separable')
    args = parser.parse_args(argv)
    names = [n.strip() for n in args.hypotheses.split(",")]
    unknown = [n for n in names if n not in HYPOTHESES]
    if unknown:
        parser.error(f"unknown hypotheses {unknown}; known: {list(HYPOTHESES)}")
    required = [tuple(p.split("|", 1)) for p in args.require]
    if any(len(p) != 2 or not set(p) <= set(names) for p in required):
        parser.error('--require takes "a|b" with both names in --hypotheses')

    if args.catalog:
        return check(args.catalog, names, required)
    all_pairs = list(separation_matrix([], names))
    status = check("historical", names, [])
    return status | check(CROSSED, names, all_pairs)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
