#!/usr/bin/env python3
"""Round 4 of the model run: round-3 Part B again with a larger token limit (follow-up, added after round 3).

Everything is round 3 (run_model_round3.py, reused): model, provider, prompt 1.2.0-neutral-r2, 52 cases,
2 repeats, both schema arms, temperature, reasoning effort, scoring. Only condition B runs, and only
max_completion_tokens changes, 2048 -> 8192 (`differences()`). See docs/model-run-preregistration-round4-gemini.md.

Usage:
  python -m evaluation_design.run_model_round4 --dry-run | --live | --estimate | --differences
  python -m evaluation_design.run_model_round4 --live --report [--output PATH]   # score, no call
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
from pathlib import Path
from typing import Any

from evaluation_design import run_model_round2 as r2
from evaluation_design import run_model_round3 as r3

r1 = r2.r1
ROOT = r1.ROOT
PREREGISTRATION = ROOT / "docs/model-run-preregistration-round4-gemini.md"
ROUND3_REPORT = ROOT / "evidence/round3-gemini-run-2026-12-05-report.json"
CONDITIONS = ("B",)
MAX_COMPLETION_TOKENS = 8192  # owner decision 2026-12-05
BUDGET_USD = 7.0  # owner decision 2026-12-05


def condition_config(condition: str) -> dict[str, Any]:
    return {**r3.condition_config(condition), "round": 4, "max_completion_tokens": MAX_COMPLETION_TOKENS}


def differences() -> dict[str, list[Any]]:
    """Every configuration value that differs from round 3: {key: [round 3, round 4]}."""
    old, new = r3.condition_config("B"), condition_config("B")
    return {k: [old[k], new[k]] for k in sorted(old) if old[k] != new[k]}


def estimate() -> dict[str, Any]:
    """Central: round-3 Part B actual tokens per call. Upper bound: every call at the new max tokens."""
    arms = r1.load_json(ROUND3_REPORT)["conditions"]["B"]["arms"].values()
    seen = r1.load_json(ROUND3_REPORT)["conditions"]["B"]["completed_calls"]
    per_call = {k: sum(a["usage"][k] for a in arms) / seen for k in ("prompt_tokens", "completion_tokens")}
    calls = len(r2.schedule(list(condition_config("B")["arms"]), CONDITIONS))
    prompt = per_call["prompt_tokens"] * calls

    def cost(completion: float) -> float:
        return round((prompt * r3.PRICE_PER_M["prompt"] + completion * r3.PRICE_PER_M["completion"]) / 1e6, 4)

    upper = MAX_COMPLETION_TOKENS * calls
    return {
        "calls": calls,
        "round3_source": f"{ROUND3_REPORT.relative_to(ROOT)} conditions.B.arms.*.usage",
        "round3_tokens_per_call": per_call,
        "price_usd_per_million": r3.PRICE_PER_M,
        "cost_usd_central_round3_tokens": cost(per_call["completion_tokens"] * calls),
        "cost_usd_upper_bound": cost(upper),
        "budget_usd": BUDGET_USD,
        "upper_bound_within_budget": cost(upper) < BUDGET_USD,
    }


def live_refusal(path: Path = PREREGISTRATION, today: datetime.date | None = None) -> str | None:
    if (today or datetime.date.today()) > r3.PRICES_VALID_UNTIL:
        return f"prices are recorded only until {r3.PRICES_VALID_UNTIL}; re-check them and amend the preregistration"
    if not r2.preregistration_committed(path):
        return f"{path.name} must be committed and unchanged"
    if r3.OWNER_MARKER in path.read_text():
        return f"{path.name} still has an open {r3.OWNER_MARKER}"
    if estimate()["upper_bound_within_budget"] is not True:
        return f"upper-bound cost is not under US${BUDGET_USD}"
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    for flag in ("--dry-run", "--live", "--estimate", "--differences"):
        mode.add_argument(flag, action="store_true")
    parser.add_argument("--report", action="store_true", help="with --dry-run/--live: score, do not call")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    if args.estimate or args.differences:
        print(json.dumps(estimate() if args.estimate else differences(), indent=2))
        return 0
    run_mode = "live" if args.live else "dry_run"
    output = args.output or r2.DEFAULT_OUTPUT_DIR / f"round4-gemini-{run_mode}-projection.jsonl"
    if args.report:
        print(json.dumps(r2.score(r1.read_rows(output), run_mode, config_fn=condition_config,
                                  estimate_fn=estimate, conditions=CONDITIONS), indent=2))
        return 0
    api_key = None
    if args.live:
        if reason := live_refusal():
            print(f"refusing live run: {reason}", file=sys.stderr)
            return 2
        variable = condition_config("B")["api_key_environment_variable"]
        api_key = os.environ.get(variable)
        if not api_key:
            print(f"refusing live run: {variable} is not set", file=sys.stderr)
            return 2
    print(json.dumps(r2.run(live=args.live, output=output, api_key=api_key, config_fn=condition_config,
                            preregistration=PREREGISTRATION, conditions=CONDITIONS), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
