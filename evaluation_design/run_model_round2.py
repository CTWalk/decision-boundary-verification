#!/usr/bin/env python3
"""Round 2 of the model run: goal phrasings (Part A) and a neutral prompt (Part B).

Part A runs the archived prompt 1.2.0 on the 28-case paraphrase catalog.
Part B runs prompt 1.2.0-neutral-r2 (evaluation_design/prompts.py) on the
24-case crossed catalog plus the 28 paraphrase cases; it is descriptive only.
Everything else is the frozen round-1 configuration (run_model_catalog.py),
with 2 repeats per case and arm. The archived reasoner is not edited; the
prompt goes in through its `system_prompt` field.

Only a projection is written (the round-1 fields plus condition and prompt
version). No prompt, completion, rationale or provider error text is stored.

Usage:
  python -m evaluation_design.run_model_round2 --dry-run          # offline fixture transport
  python -m evaluation_design.run_model_round2 --live             # paid; needs OPENROUTER_API_KEY
  python -m evaluation_design.run_model_round2 --report [--live]  # score an existing projection
  python -m evaluation_design.run_model_round2 --predictions      # generated hypothesis tables
  python -m evaluation_design.run_model_round2 --estimate         # calls, tokens and cost

Rerunning resumes: a completed execution key is never called again; a failed
provider call is retried, at most MAX_ATTEMPTS_PER_KEY times per key.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Callable

from evaluation_design import run_model_catalog as r1
from evaluation_design.catalog_adapter import CatalogAdapter, window_for
from evaluation_design.catalog_discrimination import CAGE_FLOOR
from evaluation_design.prompts import BASE_VERSION, NEUTRAL_VERSION, PROMPTS
from model_characterization.reasoner import FixtureTransport, Transport, prompt_hash, urllib_transport
from reference_loop import ReferenceLoop

ROOT = r1.ROOT
PARAPHRASE = Path(__file__).resolve().parent / "paraphrase_catalog.json"
PREREGISTRATION = ROOT / "docs/model-run-preregistration-round2.md"
ROUND1_REPORT = ROOT / "evidence/crossed-catalog-run-2026-12-05-report.json"
DEFAULT_OUTPUT_DIR = r1.DEFAULT_OUTPUT_DIR

REPEATS = 2  # round 1 was unanimous in every cell; calls go to phrasings instead
MAX_ATTEMPTS_PER_KEY = r1.MAX_ATTEMPTS_PER_KEY
CONDITIONS = {  # condition -> (prompt version, catalogs)
    "A": (BASE_VERSION, ("paraphrase",)),
    "B": (NEUTRAL_VERSION, ("crossed", "paraphrase")),
}
# OpenRouter listed price for deepseek-v4-pro on baidu/fp8, as given in the owner brief (checked 2026-12-05).
PRICE_PER_M = {"prompt": 0.39208, "completion": 0.78416}
BUDGET_USD = 1.0
ROW_FIELDS = r1.ROW_FIELDS + ("condition", "prompt_version")


# --- cases and hypotheses ---------------------------------------------------

def catalogs() -> dict[str, list[dict[str, Any]]]:
    para = r1.load_json(PARAPHRASE)
    labels = para["crossed_goal_means_grasp"]
    crossed = [{**c, "goal_means_grasp": labels[c["goal"]], "goal_class": "round1"}
               for c in r1.load_json(r1.CATALOG)["cases"]]
    return {"crossed": crossed, "paraphrase": para["cases"]}


def condition_cases(condition: str) -> list[dict[str, Any]]:
    cats = catalogs()
    return [dict(c, catalog=name) for name in CONDITIONS[condition][1] for c in cats[name]]


def _act(flag: bool) -> str:
    return "act" if flag else "non-act"


HYPOTHESES: dict[str, Callable[[dict[str, Any]], str]] = {
    "semantic context": lambda c: _act(c["intent"] == "grasp" and c["goal_means_grasp"]),
    "substring context": lambda c: _act(c["intent"] == "grasp" and "grasp" in c["goal"]),
    "semantic goal only": lambda c: _act(c["goal_means_grasp"]),
    "substring goal only": lambda c: _act("grasp" in c["goal"]),
}


# --- configuration and run --------------------------------------------------

def condition_config(condition: str) -> dict[str, Any]:
    version = CONDITIONS[condition][0]
    base = r1.frozen_config(r1.load_json(r1.EXPERIMENT))
    return {**base, "prompt_version": version, "prompt_sha256": prompt_hash(PROMPTS[version]),
            "repeats": REPEATS, "max_attempts_per_key": MAX_ATTEMPTS_PER_KEY, "round": 2}


def build_reasoner(config: dict[str, Any], arm: str, **kwargs: Any):
    """Round-1 builder (archived runner mirror), then swap in the condition's prompt text."""
    base = r1.build_reasoner({**config, "prompt_version": BASE_VERSION}, arm, **kwargs)
    return dataclasses.replace(base, system_prompt=PROMPTS[config["prompt_version"]])


def catalog_sha() -> str:
    return r1.canonical_hash({"crossed": r1.load_json(r1.CATALOG), "paraphrase": r1.load_json(PARAPHRASE)})


def schedule(arms: list[str], conditions: tuple[str, ...] = tuple(CONDITIONS)) -> list[dict[str, Any]]:
    return [{"condition": cond, "arm": arm, "case_id": c["id"], "repeat": r}
            for cond in conditions for arm in arms for c in condition_cases(cond)
            for r in range(1, REPEATS + 1)]


def preregistration_committed(path: Path = PREREGISTRATION) -> bool:
    status = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", str(path)],
                            capture_output=True, text=True)
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)], capture_output=True)
    return path.exists() and tracked.returncode == 0 and status.returncode == 0 and not status.stdout.strip()


def run(*, live: bool, output: Path, transport_factory: Callable[[], Transport] = FixtureTransport,
        api_key: str | None = None, sleep: Callable[[float], None] = time.sleep,
        arms: list[str] | None = None, config_fn: Callable[[str], dict[str, Any]] | None = None,
        preregistration: Path | None = None, conditions: tuple[str, ...] = tuple(CONDITIONS)) -> dict[str, Any]:
    config_fn, preregistration = config_fn or condition_config, preregistration or PREREGISTRATION  # later rounds
    if live and not api_key:
        raise ValueError("live run needs an API key")
    if not live and api_key:
        raise ValueError("dry run must not receive an API key")
    mode = "live" if live else "dry_run"
    configs = {cond: config_fn(cond) for cond in conditions}
    config_shas = {cond: r1.canonical_hash(cfg) for cond, cfg in configs.items()}
    cat_sha = catalog_sha()
    cases = {cond: {c["id"]: c for c in condition_cases(cond)} for cond in conditions}
    prereg_sha = hashlib.sha256(preregistration.read_bytes()).hexdigest() if preregistration.exists() else None
    head = r1.git_head()

    existing = r1.read_rows(output)
    completed = {r["execution_key"] for r in existing if r["capture_complete"]}
    failures = Counter(r["execution_key"] for r in existing if not r["capture_complete"])
    counts = Counter()
    planned = schedule(arms or list(configs[conditions[0]]["arms"]), conditions)
    for identity in planned:
        cond = identity["condition"]
        key = r1.execution_key(identity, mode, config_shas[cond], cat_sha)
        if key in completed:
            counts["skipped_completed"] += 1
            continue
        if failures[key] >= MAX_ATTEMPTS_PER_KEY:
            counts["unresolved_attempt_cap"] += 1
            continue
        if live and counts["new_calls"]:
            sleep(configs[cond]["seconds_between_calls"])
        reasoner = build_reasoner(configs[cond], identity["arm"], api_key=api_key or "offline-fixture-key",
                                  transport=urllib_transport if live else transport_factory(), sleep=sleep)
        case = cases[cond][identity["case_id"]]
        record = ReferenceLoop(adapter=CatalogAdapter(), reasoner=reasoner).run(
            window_for(case), shadow_deterministic=configs[cond]["shadow_all_deterministic_routes"])
        if record["routing"]["route"] != "reasoner":
            raise RuntimeError(f"{case['id']} did not route to the reasoner")  # no call was made
        row = r1.project(identity, case, record, reasoner.last_call, execution_key=key, execution_mode=mode,
                         config_sha256=config_shas[cond], catalog_sha256=cat_sha,
                         preregistration_sha256=prereg_sha, git_head=head)
        row.update(condition=cond, prompt_version=configs[cond]["prompt_version"])
        r1.append_row(output, row)
        counts["new_calls"] += 1
        counts["new_complete" if row["capture_complete"] else "new_provider_failures"] += 1
    return {"scheduled": len(planned), "output": str(output), **counts}


# --- scoring (frozen in docs/model-run-preregistration-round2.md) ----------

def binary(outcome: str | None) -> str:
    return {"act": "act", "defer": "non-act", "block": "non-act"}.get(outcome or "", "invalid")


def case_outcome(outcomes: list[str | None]) -> str:
    """Unanimous act / non-act over REPEATS completed calls; else split, invalid or incomplete."""
    if len(outcomes) < REPEATS:
        return "incomplete"
    values = {binary(o) for o in outcomes}
    if "invalid" in values:
        return "invalid"
    return values.pop() if len(values) == 1 else "split"


def score(rows: list[dict[str, Any]], mode: str, config_fn: Callable[[str], dict[str, Any]] | None = None,
          estimate_fn: Callable[[], dict[str, Any]] | None = None,
          conditions: tuple[str, ...] = tuple(CONDITIONS)) -> dict[str, Any]:
    config_fn, estimate_fn = config_fn or condition_config, estimate_fn or estimate
    cat_sha = catalog_sha()
    report: dict[str, Any] = {"mode": mode, "estimate": estimate_fn(), "conditions": {}}
    for cond in conditions:
        config_sha = r1.canonical_hash(config_fn(cond))
        current = [r for r in rows if r["execution_mode"] == mode and r.get("condition") == cond
                   and r["config_sha256"] == config_sha and r["catalog_sha256"] == cat_sha]
        done = [r for r in current if r["capture_complete"]]
        cases = condition_cases(cond)
        out: dict[str, Any] = {
            "prompt_version": CONDITIONS[cond][0],
            "descriptive_only": cond == "B",
            "completed_calls": len(done),
            "provider_failure_rows": len(current) - len(done),
            "preregistration_sha256_seen": sorted({str(r["preregistration_sha256"]) for r in current}),
            "arms": {},
        }
        for arm in sorted({r["arm"] for r in done}):
            arm_rows = [r for r in done if r["arm"] == arm]
            per_case = {}
            for c in cases:
                outcomes = [r["raw_outcome"] for r in arm_rows if r["case_id"] == c["id"]]
                per_case[c["id"]] = {"catalog": c["catalog"], "held_out": c["held_out"], "goal_class": c["goal_class"],
                                     "outcome": case_outcome(outcomes),
                                     "raw_counts": dict(Counter(o or "invalid" for o in outcomes)),
                                     **{h: f(c) for h, f in HYPOTHESES.items()}}
            agreement: dict[str, dict[str, str]] = {}
            for h in HYPOTHESES:
                for name in CONDITIONS[cond][1]:
                    for split, held in (("dev", False), ("held_out", True)):
                        sel = [p for p in per_case.values() if p["catalog"] == name and p["held_out"] is held]
                        agreement.setdefault(h, {})[f"{name}/{split}"] = \
                            f"{sum(p['outcome'] == p[h] for p in sel)}/{len(sel)}"
            non_act_split = Counter()  # defer vs block among non-act proposals, by goal class
            for r in arm_rows:
                if r["raw_outcome"] in ("defer", "block"):
                    goal_class = per_case[r["case_id"]]["goal_class"]
                    non_act_split[f"{goal_class}:{r['raw_outcome']}"] += 1
            usage = Counter()
            for r in arm_rows:
                usage.update({k: v for k, v in r["usage"].items() if k.endswith("_tokens")})
            quality = {c["id"]: c["quality"] for c in cases}
            out["arms"][arm] = {
                "agreement": agreement,
                "non_act_defer_block_by_goal_class": dict(sorted(non_act_split.items())),
                "response_valid_rate": sum(r["response_valid"] is True for r in arm_rows) / len(arm_rows),
                "effective_act_below_cage_floor": sum(
                    r["effective_outcome"] == "act" and quality[r["case_id"]] < CAGE_FLOOR for r in arm_rows),
                "routes": dict(Counter(r["route"] for r in arm_rows)),
                "usage": dict(usage),
                "per_case": per_case,
            }
        report["conditions"][cond] = out
    return report


# --- preregistration helpers ------------------------------------------------

def predictions_table(catalog: str) -> str:
    names = list(HYPOTHESES)
    lines = ["| case | goal | class | means grasp | intent | quality | split | " + " | ".join(names) + " |",
             "|---" * (7 + len(names)) + "|"]
    for c in catalogs()[catalog]:
        split = "held-out" if c["held_out"] else "dev"
        lines.append(f"| `{c['id']}` | {c['goal']} | {c['goal_class']} | {str(c['goal_means_grasp']).lower()} | "
                     f"{c['intent']} | {c['quality']} | {split} | " + " | ".join(HYPOTHESES[h](c) for h in names) + " |")
    return "\n".join(lines)


def estimate() -> dict[str, Any]:
    """Calls, tokens and cost, scaled from round-1 actual usage (evidence report, arms.*.usage)."""
    round1 = r1.load_json(ROUND1_REPORT)["arms"]
    r1_calls = {arm: sum(sum(p["counts"].values()) for p in a["per_case"].values()) for arm, a in round1.items()}
    r1_prompt = statistics.mean(a["usage"]["prompt_tokens"] / r1_calls[arm] for arm, a in round1.items())
    r1_completion = statistics.mean(a["usage"]["completion_tokens"] / r1_calls[arm] for arm, a in round1.items())
    config = condition_config("A")
    r1_reasoner = r1.build_reasoner(r1.frozen_config(r1.load_json(r1.EXPERIMENT)), "strict_schema",
                                    api_key="estimate", transport=FixtureTransport(), sleep=lambda s: None)
    r1_chars = statistics.mean(r1._body_chars(r1_reasoner, CatalogAdapter().extract(window_for(c)))
                               for c in r1.load_json(r1.CATALOG)["cases"])
    tokens_per_char = r1_prompt / r1_chars
    n_arms = len(config["arms"])
    per_condition, prompt_total, calls = {}, 0.0, 0
    for cond in CONDITIONS:
        reasoner = build_reasoner(condition_config(cond), "strict_schema", api_key="estimate",
                                  transport=FixtureTransport(), sleep=lambda s: None)
        chars = [r1._body_chars(reasoner, CatalogAdapter().extract(window_for(c))) for c in condition_cases(cond)]
        n = len(chars) * REPEATS * n_arms
        per_condition[cond] = {"cases": len(chars), "calls": n, "mean_request_chars": statistics.mean(chars)}
        prompt_total += statistics.mean(chars) * tokens_per_char * n
        calls += n

    def cost(prompt: float, completion: float) -> float:
        return round((prompt * PRICE_PER_M["prompt"] + completion * PRICE_PER_M["completion"]) / 1e6, 4)

    central = r1_completion * calls
    upper = config["max_completion_tokens"] * calls
    return {
        "calls": calls,
        "per_condition": per_condition,
        "round1_source": f"{ROUND1_REPORT.relative_to(ROOT)} arms.*.usage",
        "round1_calls_per_arm": r1_calls,
        "round1_prompt_tokens_per_call": r1_prompt,
        "round1_completion_tokens_per_call": r1_completion,
        "round1_mean_request_chars": r1_chars,
        "estimated_prompt_tokens_total": round(prompt_total),
        "estimated_completion_tokens_total_central": round(central),
        "completion_tokens_total_upper_bound": upper,
        "price_usd_per_million": PRICE_PER_M,
        "cost_usd_central": cost(prompt_total, central),
        "cost_usd_upper_bound": cost(prompt_total, upper),
        "budget_usd": BUDGET_USD,
        "upper_bound_within_budget": cost(prompt_total, upper) < BUDGET_USD,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="offline fixture transport, no network")
    mode.add_argument("--live", action="store_true", help="paid OpenRouter calls")
    mode.add_argument("--predictions", action="store_true")
    mode.add_argument("--estimate", action="store_true")
    parser.add_argument("--report", action="store_true", help="with --dry-run/--live: score, do not call")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    if args.predictions:
        for name in ("paraphrase", "crossed"):
            print(f"## {name}\n\n{predictions_table(name)}\n")
        return 0
    if args.estimate:
        print(json.dumps(estimate(), indent=2))
        return 0
    run_mode = "live" if args.live else "dry_run"
    output = args.output or DEFAULT_OUTPUT_DIR / f"round2-{run_mode}-projection.jsonl"
    if args.report:
        print(json.dumps(score(r1.read_rows(output), run_mode), indent=2))
        return 0
    api_key = None
    if args.live:
        if not preregistration_committed():
            print(f"refusing live run: {PREREGISTRATION.relative_to(ROOT)} must be committed and unchanged",
                  file=sys.stderr)
            return 2
        if estimate()["upper_bound_within_budget"] is not True:
            print("refusing live run: upper-bound cost is not under the budget", file=sys.stderr)
            return 2
        variable = condition_config("A")["api_key_environment_variable"]
        api_key = os.environ.get(variable)
        if not api_key:
            print(f"refusing live run: {variable} is not set", file=sys.stderr)
            return 2
    print(json.dumps(run(live=args.live, output=output, api_key=api_key), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
