#!/usr/bin/env python3
"""Round 3 of the model run: the round-2 design with one other model, Gemini 3.8 Flash.

Everything is round 2 (run_model_round2.py, reused, not copied): catalogs, prompts
1.2.0 and 1.2.0-neutral-r2, conditions A and B, 2 repeats, both schema arms,
temperature, max tokens, reasoning effort, hypotheses, hand labels, scoring,
retries and pacing. Only the model and the pinned provider change
(`differences()`); see docs/model-run-preregistration-round3-gemini.md.

Usage:
  python -m evaluation_design.run_model_round3 --dry-run          # offline fixture transport
  python -m evaluation_design.run_model_round3 --live             # paid; needs OPENROUTER_API_KEY
  python -m evaluation_design.run_model_round3 --report [--live]  # score an existing projection
  python -m evaluation_design.run_model_round3 --predictions      # generated hypothesis tables (same as round 2)
  python -m evaluation_design.run_model_round3 --estimate         # calls, tokens and cost
  python -m evaluation_design.run_model_round3 --differences      # every setting that differs from round 2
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

r1 = r2.r1
ROOT = r1.ROOT
PREREGISTRATION = ROOT / "docs/model-run-preregistration-round3-gemini.md"
ROUND2_REPORT = ROOT / "evidence/round2-run-2026-12-05-report.json"
OWNER_MARKER = "OWNER DECISION"

# https://openrouter.ai/api/v1/models/google/gemini-3.8-flash/endpoints, fetched 2026-12-05: the standard-tier
# Google AI Studio endpoint (tag "google-ai-studio", service_tier null) lists temperature, reasoning,
# response_format and structured_outputs, max_completion_tokens 65536, and these prices.
MODEL = "google/gemini-3.8-flash"
PROVIDER = "google-ai-studio"  # a base slug does not opt into flex/priority tier endpoints (provider-routing docs)
PRICE_PER_M = {"prompt": 0.75, "completion": 3.75}
# Google lists these standard-tier prices "through December 31, 2026" and double from 2027-01-01
# (https://aistudio.google.com/docs/whats-new-gemini-3.8); the upper bound would then exceed the budget.
PRICES_VALID_UNTIL = datetime.date(2026, 12, 31)
BUDGET_USD = 5.0  # owner decision 2026-12-05


def condition_config(condition: str) -> dict[str, Any]:
    base = r2.condition_config(condition)
    options = base["request_options"]
    return {**base, "round": 3, "model": MODEL,
            "request_options": {**options, "provider": {**options["provider"], "only": [PROVIDER]}}}


def differences() -> dict[str, list[Any]]:
    """Every configuration value that differs from round 2: {key: [round 2, round 3]}."""
    out = {}
    for cond in r2.CONDITIONS:
        old, new = r2.condition_config(cond), condition_config(cond)
        out.update({k: [old[k], new[k]] for k in old if old[k] != new[k]})
    return dict(sorted(out.items()))


def estimate() -> dict[str, Any]:
    """Central: round-2 actual tokens per completed call. Upper bound: every call at max tokens."""
    report = r1.load_json(ROUND2_REPORT)["conditions"]
    seen = sum(c["completed_calls"] for c in report.values())
    per_call = {k: sum(a["usage"][k] for c in report.values() for a in c["arms"].values()) / seen
                for k in ("prompt_tokens", "completion_tokens")}
    config = condition_config("A")
    calls = len(r2.schedule(list(config["arms"])))
    prompt = per_call["prompt_tokens"] * calls
    central = per_call["completion_tokens"] * calls
    upper = config["max_completion_tokens"] * calls

    def cost(completion: float) -> float:
        return round((prompt * PRICE_PER_M["prompt"] + completion * PRICE_PER_M["completion"]) / 1e6, 4)

    return {
        "calls": calls,
        "round2_source": f"{ROUND2_REPORT.relative_to(ROOT)} conditions.*.arms.*.usage",
        "round2_completed_calls": seen,
        "round2_tokens_per_call": per_call,
        "estimated_prompt_tokens_total": round(prompt),
        "estimated_completion_tokens_total_central": round(central),
        "completion_tokens_total_upper_bound": upper,
        "price_usd_per_million": PRICE_PER_M,
        "cost_usd_central": cost(central),
        "cost_usd_upper_bound": cost(upper),
        "budget_usd": BUDGET_USD,
        "upper_bound_within_budget": cost(upper) < BUDGET_USD,
    }


def live_refusal(path: Path = PREREGISTRATION, today: datetime.date | None = None) -> str | None:
    if (today or datetime.date.today()) > PRICES_VALID_UNTIL:
        return f"prices are recorded only until {PRICES_VALID_UNTIL}; re-check them and amend the preregistration"
    if not r2.preregistration_committed(path):
        return f"{path.name} must be committed and unchanged"
    if OWNER_MARKER in path.read_text():
        return f"{path.name} still has an open {OWNER_MARKER}"
    if estimate()["upper_bound_within_budget"] is not True:
        return f"upper-bound cost is not under US${BUDGET_USD}"
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="offline fixture transport, no network")
    mode.add_argument("--live", action="store_true", help="paid OpenRouter calls")
    mode.add_argument("--predictions", action="store_true")
    mode.add_argument("--estimate", action="store_true")
    mode.add_argument("--differences", action="store_true")
    parser.add_argument("--report", action="store_true", help="with --dry-run/--live: score, do not call")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    if args.predictions:
        for name in ("paraphrase", "crossed"):
            print(f"## {name}\n\n{r2.predictions_table(name)}\n")
        return 0
    if args.estimate or args.differences:
        print(json.dumps(estimate() if args.estimate else differences(), indent=2))
        return 0
    run_mode = "live" if args.live else "dry_run"
    output = args.output or r2.DEFAULT_OUTPUT_DIR / f"round3-gemini-{run_mode}-projection.jsonl"
    if args.report:
        print(json.dumps(r2.score(r1.read_rows(output), run_mode, config_fn=condition_config,
                                  estimate_fn=estimate), indent=2))
        return 0
    api_key = None
    if args.live:
        if reason := live_refusal():
            print(f"refusing live run: {reason}", file=sys.stderr)
            return 2
        variable = condition_config("A")["api_key_environment_variable"]
        api_key = os.environ.get(variable)
        if not api_key:
            print(f"refusing live run: {variable} is not set", file=sys.stderr)
            return 2
    print(json.dumps(r2.run(live=args.live, output=output, api_key=api_key, config_fn=condition_config,
                            preregistration=PREREGISTRATION), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
