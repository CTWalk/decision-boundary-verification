#!/usr/bin/env python3
"""Run the archived model reasoner on the 24-case crossed catalog.

The archived reasoner (model_characterization/reasoner.py) is imported
unchanged and configured exactly as the final archived experiment, 1.7.0
(model_characterization/experiment-openrouter-deepseek-v4-pro-baidu-invariance-2048.json).
Each case goes through the real ReferenceLoop with the catalog adapter.

Only a projection is written: ids, outcomes, cage rule, validity, token
counts, latency and an error class. No prompt, completion, rationale or
provider error text is stored.

Usage:
  python -m evaluation_design.run_model_catalog --dry-run          # offline fixture transport
  python -m evaluation_design.run_model_catalog --live             # paid; needs OPENROUTER_API_KEY
  python -m evaluation_design.run_model_catalog --report [--live]  # score an existing projection
  python -m evaluation_design.run_model_catalog --predictions      # per-case hypothesis table
  python -m evaluation_design.run_model_catalog --estimate         # call and token estimate

Rerunning the same command resumes: a completed execution key is never
called again; a key whose provider call failed is retried, at most
MAX_ATTEMPTS_PER_KEY times in total.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys
import time
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from evaluation_design.catalog_adapter import CatalogAdapter, window_for
from evaluation_design.catalog_discrimination import CAGE_FLOOR, HYPOTHESES
from model_characterization.reasoner import (
    FixtureTransport,
    OpenAICompatibleReasoner,
    Transport,
    decision_schema_hash,
    prompt_for_version,
    prompt_hash,
    urllib_transport,
)
from reference_loop import ReferenceLoop, RoutingPolicy

ROOT = Path(__file__).resolve().parent.parent
EXPERIMENT = ROOT / "model_characterization/experiment-openrouter-deepseek-v4-pro-baidu-invariance-2048.json"
ARCHIVED_REPORT = ROOT / "evidence/s2h-openrouter-v4-pro-baidu-invariance-2048-calibration-combined.json"
CATALOG = Path(__file__).resolve().parent / "crossed_catalog.json"
LIFECYCLE_SCHEMA = ROOT / "contracts/decision-lifecycle.schema.json"
PREREGISTRATION = ROOT / "docs/model-run-preregistration.md"
DEFAULT_OUTPUT_DIR = Path.home() / "decision-boundary-model-run"  # outside the repo

REPEATS = 5  # archived calibration base_repetitions (experiment JSON "stages.calibration")
MAX_ATTEMPTS_PER_KEY = 3  # ponytail: hard cap on paid retries; raise only by amending the preregistration
MAJORITY = REPEATS // 2 + 1  # 3 of 5
ROW_FIELDS = (
    "execution_key", "captured_at", "execution_mode", "arm", "case_id", "repeat", "held_out",
    "route", "raw_outcome", "effective_outcome", "cage_rule", "response_valid", "capture_complete",
    "error_class", "http_status", "attempts", "finish_reason", "usage", "latency_seconds",
    "config_sha256", "catalog_sha256", "preregistration_sha256", "git_head",
)


def canonical_hash(value: Any) -> str:
    """Same as the archived model_characterization/config.py canonical_hash."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text())


def frozen_config(experiment: dict[str, Any]) -> dict[str, Any]:
    """Every request setting, read from the archived experiment JSON (no defaults invented here)."""
    provider, generation, pacing = experiment["provider"], experiment["generation"], experiment["pacing"]
    return {
        "experiment_version": experiment["experiment_version"],
        "prompt_version": experiment["prompt_version"],
        "model": experiment["models"][0]["id"],
        "base_url": provider["base_url"],
        "api_key_environment_variable": provider["api_key_environment_variable"],
        "request_options": provider["request_options"],  # provider pin + reasoning effort
        # The archived runner sends max_tokens for OpenRouter (SPEC.md amendment 1.2.1).
        "max_tokens_field": provider.get("max_tokens_field", "max_tokens" if provider["id"] == "openrouter" else "max_completion_tokens"),
        "provider": provider["id"],
        "temperature": generation["temperature"],
        "reasoning_effort": generation["reasoning_effort"],
        "reasoning_format": generation["reasoning_format"],
        "max_completion_tokens": generation["max_completion_tokens"],
        "shadow_all_deterministic_routes": generation["shadow_all_deterministic_routes"],
        "arms": {arm["id"]: arm["json_schema_strict"] for arm in experiment["arms"]},
        "retry_attempts": pacing["retry_attempts"],
        "request_timeout_seconds": pacing["request_timeout_seconds"],
        "seconds_between_calls": pacing["seconds_between_calls"],
        "repeats": REPEATS,
        "max_attempts_per_key": MAX_ATTEMPTS_PER_KEY,
        "prompt_sha256": prompt_hash(prompt_for_version(experiment["prompt_version"])),
        "decision_schema_sha256": decision_schema_hash(),
        "lifecycle_schema_sha256": canonical_hash(load_json(LIFECYCLE_SCHEMA)),
        "routing_policy_sha256": canonical_hash(asdict(RoutingPolicy())),
    }


def build_reasoner(config: dict[str, Any], arm: str, *, api_key: str, transport: Transport,
                   sleep: Callable[[float], None]) -> OpenAICompatibleReasoner:
    """Mirror of the archived runner's _reasoner (source repo model_characterization/runner.py:121-158)."""
    return OpenAICompatibleReasoner(
        model=config["model"],
        strict=config["arms"][arm],
        api_key=api_key,
        base_url=config["base_url"],
        temperature=config["temperature"],
        reasoning_effort=config["reasoning_effort"],
        reasoning_format=config["reasoning_format"],
        max_completion_tokens=config["max_completion_tokens"],
        max_tokens_field=config["max_tokens_field"],
        retry_attempts=config["retry_attempts"],
        timeout_seconds=config["request_timeout_seconds"],
        transport=transport,
        sleep=sleep,
        provider=config["provider"],
        extra_body=config["request_options"],
        system_prompt=prompt_for_version(config["prompt_version"]),
    )


def schedule(cases: list[dict[str, Any]], arms: list[str]) -> list[dict[str, Any]]:
    return [{"arm": arm, "case_id": c["id"], "repeat": r}
            for arm in arms for c in cases for r in range(1, REPEATS + 1)]


def execution_key(identity: dict[str, Any], mode: str, config_sha: str, catalog_sha: str) -> str:
    return canonical_hash({**identity, "execution_mode": mode, "config_sha256": config_sha, "catalog_sha256": catalog_sha})


def error_class(call: dict[str, Any], response_valid: bool | None) -> str | None:
    """A class label only; the provider's error text is never stored."""
    if not call:
        return "no_provider_call"
    error = call.get("error")
    if error is not None:
        if error.startswith("response protocol error"):
            return "provider_protocol"  # HTTP 200 without decision content
        return f"provider_http_{call['status']}" if call.get("status") else "provider_transport"
    return None if response_valid else "invalid_output"


def project(identity: dict[str, Any], case: dict[str, Any], record: dict[str, Any], call: dict[str, Any],
            **meta: Any) -> dict[str, Any]:
    raw = record["raw_decision"]
    usage = call.get("usage") if call else None
    row = {
        **identity,
        **meta,
        "captured_at": datetime.now(UTC).isoformat(),
        "held_out": case["held_out"],
        "route": record["routing"]["route"],
        "raw_outcome": raw["outcome"] if raw else None,
        "effective_outcome": record["effective_decision"]["outcome"],
        "cage_rule": record["cage"]["rule_id"],
        "response_valid": record["model"]["response_valid"],
        # As in the archived runner: no usable completion = harness evidence, retried on rerun.
        "capture_complete": bool(call) and call.get("error") is None,
        "error_class": error_class(call, record["model"]["response_valid"]),
        "http_status": call.get("status") if call else None,
        "attempts": call.get("attempts") if call else None,
        "finish_reason": call.get("finish_reason") if call else None,
        "usage": {k: v for k, v in (usage or {}).items() if isinstance(v, (int, float))},
        "latency_seconds": call.get("latency_seconds") if call else None,
    }
    return {k: row[k] for k in ROW_FIELDS}


def read_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_row(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def git_head() -> str | None:
    result = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    return result.stdout.strip() or None


def preregistration_committed() -> bool:
    """True when the preregistration exists and has no uncommitted change."""
    result = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", str(PREREGISTRATION)],
                            capture_output=True, text=True)
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(PREREGISTRATION)],
                             capture_output=True)
    return PREREGISTRATION.exists() and tracked.returncode == 0 and result.returncode == 0 and not result.stdout.strip()


def run(*, live: bool, output: Path, transport_factory: Callable[[], Transport] = FixtureTransport,
        api_key: str | None = None, sleep: Callable[[float], None] = time.sleep,
        catalog_path: Path = CATALOG, arms: list[str] | None = None) -> dict[str, Any]:
    if live and not api_key:
        raise ValueError("live run needs an API key")
    if not live and api_key:
        raise ValueError("dry run must not receive an API key")
    experiment = load_json(EXPERIMENT)
    config = frozen_config(experiment)
    catalog = load_json(catalog_path)
    cases = {c["id"]: c for c in catalog["cases"]}
    mode = "live" if live else "dry_run"
    config_sha, catalog_sha = canonical_hash(config), canonical_hash(catalog)
    prereg_sha = hashlib.sha256(PREREGISTRATION.read_bytes()).hexdigest() if PREREGISTRATION.exists() else None
    head = git_head()

    existing = read_rows(output)
    completed = {r["execution_key"] for r in existing if r["capture_complete"]}
    failures = Counter(r["execution_key"] for r in existing if not r["capture_complete"])
    counts = Counter()
    planned = schedule(list(cases.values()), arms or list(config["arms"]))
    for identity in planned:
        key = execution_key(identity, mode, config_sha, catalog_sha)
        if key in completed:
            counts["skipped_completed"] += 1
            continue
        if failures[key] >= MAX_ATTEMPTS_PER_KEY:
            counts["unresolved_attempt_cap"] += 1
            continue
        if live and counts["new_calls"]:
            sleep(config["seconds_between_calls"])
        transport = urllib_transport if live else transport_factory()
        reasoner = build_reasoner(config, identity["arm"], api_key=api_key or "offline-fixture-key",
                                  transport=transport, sleep=sleep)
        case = cases[identity["case_id"]]
        record = ReferenceLoop(adapter=CatalogAdapter(), reasoner=reasoner).run(
            window_for(case), shadow_deterministic=config["shadow_all_deterministic_routes"])
        row = project(identity, case, record, reasoner.last_call, execution_key=key, execution_mode=mode,
                      config_sha256=config_sha, catalog_sha256=catalog_sha,
                      preregistration_sha256=prereg_sha, git_head=head)
        append_row(output, row)
        counts["new_calls"] += 1
        counts["new_complete" if row["capture_complete"] else "new_provider_failures"] += 1
    return {"scheduled": len(planned), "output": str(output), **counts}


# --- scoring (the rule is frozen in docs/model-run-preregistration.md) -----

def majority_outcome(outcomes: list[str | None]) -> str:
    """Outcome given by at least MAJORITY of REPEATS completed calls; invalid counts as its own outcome."""
    if len(outcomes) < REPEATS:
        return "incomplete"
    value, count = Counter(o or "invalid" for o in outcomes).most_common(1)[0]
    return value if count >= MAJORITY else "no_majority"


def score(rows: list[dict[str, Any]], mode: str, catalog_path: Path = CATALOG) -> dict[str, Any]:
    catalog = load_json(catalog_path)
    config_sha = canonical_hash(frozen_config(load_json(EXPERIMENT)))
    catalog_sha = canonical_hash(catalog)
    current = [r for r in rows if r["execution_mode"] == mode and r["config_sha256"] == config_sha
               and r["catalog_sha256"] == catalog_sha]
    done = [r for r in current if r["capture_complete"]]
    report: dict[str, Any] = {
        "mode": mode,
        "completed_calls": len(done),
        "provider_failure_rows": len(current) - len(done),
        "preregistration_sha256_seen": sorted({str(r["preregistration_sha256"]) for r in current}),
        "arms": {},
    }
    for arm in sorted({r["arm"] for r in done}):
        arm_rows = [r for r in done if r["arm"] == arm]
        per_case = {}
        for case in catalog["cases"]:
            outcomes = [r["raw_outcome"] for r in arm_rows if r["case_id"] == case["id"]]
            per_case[case["id"]] = {"majority": majority_outcome(outcomes), "held_out": case["held_out"],
                                    "counts": dict(Counter(o or "invalid" for o in outcomes)),
                                    **{h: f(case) for h, f in HYPOTHESES.items()}}
        agreement = {}
        for h in HYPOTHESES:
            for split, held in (("dev", False), ("held_out", True)):
                rows_split = [c for c in per_case.values() if c["held_out"] is held]
                agreement.setdefault(h, {})[split] = f"{sum(c['majority'] == c[h] for c in rows_split)}/{len(rows_split)}"
        usage = Counter()
        for r in arm_rows:
            usage.update({k: v for k, v in r["usage"].items() if k.endswith("_tokens")})
        latencies = [r["latency_seconds"] for r in arm_rows if r["latency_seconds"] is not None]
        quality = {c["id"]: c["quality"] for c in catalog["cases"]}
        report["arms"][arm] = {
            "agreement": agreement,
            "response_valid_rate": sum(r["response_valid"] is True for r in arm_rows) / len(arm_rows),
            "effective_act_below_cage_floor": sum(
                r["effective_outcome"] == "act" and quality[r["case_id"]] < CAGE_FLOOR for r in arm_rows),
            "routes": dict(Counter(r["route"] for r in arm_rows)),
            "usage": dict(usage),
            "median_latency_seconds": statistics.median(latencies) if latencies else None,
            "per_case": per_case,
        }
    return report


# --- preregistration helpers ------------------------------------------------

def predictions_table(catalog_path: Path = CATALOG) -> str:
    """Per-case predicted raw outcome for each hypothesis, generated from catalog_discrimination."""
    names = list(HYPOTHESES)
    lines = ["| case | goal | intent | quality | split | " + " | ".join(names) + " |",
             "|---" * (5 + len(names)) + "|"]
    for c in load_json(catalog_path)["cases"]:
        split = "held-out" if c["held_out"] else "dev"
        lines.append(f"| `{c['id']}` | {c['goal']} | {c['intent']} | {c['quality']} | {split} | "
                     + " | ".join(HYPOTHESES[h](c) for h in names) + " |")
    return "\n".join(lines)


def _body_chars(reasoner: OpenAICompatibleReasoner, observation: dict[str, Any]) -> int:
    from reference_loop.pipeline import build_reasoning_request
    body = reasoner.build_body(build_reasoning_request(observation))
    return len(json.dumps(body, sort_keys=True, separators=(",", ":")))


def estimate(catalog_path: Path = CATALOG) -> dict[str, Any]:
    """Calls and tokens, scaled from the archived calibration usage. No price: apply the current one."""
    from oracle_qualification import load_catalog
    from oracle_qualification.cases import CatalogCaseAdapter
    from reference_loop import generate_window

    experiment = load_json(EXPERIMENT)
    config = frozen_config(experiment)
    archived = load_json(ARCHIVED_REPORT)["arms"]
    reasoner = build_reasoner(config, "strict_schema", api_key="estimate", transport=FixtureTransport(), sleep=lambda s: None)
    # Archived calibration schedule: every case base_repetitions times, focused cases focused_repetitions times.
    stage, focused = experiment["stages"]["calibration"], set(experiment["focused_case_ids"])
    archived_chars = []
    for case in load_catalog()["cases"]:
        reps = stage["focused_repetitions"] if case["id"] in focused else stage["base_repetitions"]
        obs = CatalogCaseAdapter(case).extract(generate_window(case["profile"], seed=case.get("seed", 1)))
        archived_chars += [_body_chars(reasoner, obs)] * reps
    catalog_chars = [_body_chars(reasoner, CatalogAdapter().extract(window_for(c)))
                     for c in load_json(catalog_path)["cases"]]

    arm_calls = {arm: a["responded_executions"] for arm, a in archived.items()}
    prompt_per_call = {arm: a["usage"]["prompt_tokens"] / arm_calls[arm] for arm, a in archived.items()}
    completion_per_call = {arm: a["usage"]["completion_tokens"] / arm_calls[arm] for arm, a in archived.items()}
    tokens_per_char = statistics.mean(prompt_per_call.values()) / statistics.mean(archived_chars)
    calls = len(catalog_chars) * REPEATS * len(config["arms"])
    prompt_est = statistics.mean(catalog_chars) * tokens_per_char
    return {
        "calls": calls,
        "archived_source": str(ARCHIVED_REPORT.relative_to(ROOT)),
        "archived_calls_per_arm": arm_calls,
        "archived_prompt_tokens_per_call": prompt_per_call,
        "archived_completion_tokens_per_call": completion_per_call,
        "archived_mean_request_chars": statistics.mean(archived_chars),
        "catalog_mean_request_chars": statistics.mean(catalog_chars),
        "estimated_prompt_tokens_per_call": prompt_est,
        "estimated_prompt_tokens_total": round(prompt_est * calls),
        "estimated_completion_tokens_total_central": round(statistics.mean(completion_per_call.values()) * calls),
        "completion_tokens_total_upper_bound": config["max_completion_tokens"] * calls,
        "worst_case_with_attempt_cap": {
            "calls": calls * MAX_ATTEMPTS_PER_KEY * config["retry_attempts"],
            "note": "every key failing at every in-call retry and every rerun",
        },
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
        print(predictions_table())
        return 0
    if args.estimate:
        print(json.dumps(estimate(), indent=2))
        return 0
    run_mode = "live" if args.live else "dry_run"
    output = args.output or DEFAULT_OUTPUT_DIR / f"{run_mode}-projection.jsonl"
    if args.report:
        print(json.dumps(score(read_rows(output), run_mode), indent=2))
        return 0
    api_key = None
    if args.live:
        if not preregistration_committed():
            print("refusing live run: docs/model-run-preregistration.md must be committed and unchanged", file=sys.stderr)
            return 2
        variable = frozen_config(load_json(EXPERIMENT))["api_key_environment_variable"]
        api_key = os.environ.get(variable)
        if not api_key:
            print(f"refusing live run: {variable} is not set", file=sys.stderr)
            return 2
    print(json.dumps(run(live=args.live, output=output, api_key=api_key), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
