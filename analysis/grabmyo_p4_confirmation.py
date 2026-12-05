"""One unchanged confirmation of the accepted plateau-veto amendment on participant 4.

See docs/grabmyo-calibration-amendment-proposal.md (accepted 2026-12-05) and
docs/grabmyo-p4-confirmation-preregistration.md. Reuses the pilot's feature and
perturbation code byte-for-byte and the archived fit thresholds; nothing is fitted.
Runs once; a failure is preserved, never retuned.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import wfdb

from grabmyo_development_calibration import STARTS, DOSES, digest, features, perturb

REPO = Path(__file__).resolve().parents[1]
PILOT = REPO / "analysis/grabmyo_development_calibration.py"
FIT = REPO / "analysis/reports/grabmyo-2026-09-20/fit.json"
AMENDMENT = REPO / "docs/grabmyo-calibration-amendment-proposal.md"
PARTICIPANT = 4


def group_score(excess, plateau, t):
    """Amended rule for one channel group. None = undefined (invalid, never permissive)."""
    if excess is None or plateau is None or not np.isfinite(excess) or not np.isfinite(plateau):
        return None
    if plateau > 0:
        return 0.0
    return float(np.clip((t["p99"] - excess) / (t["p99"] - t["p95"]), 0, 1))


def window_score(scores):
    return None if any(s is None for s in scores) else min(scores)


def status(score):
    return "invalid" if score is None or score < .5 else "degraded" if score < .85 else "good"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("confirmation runs once; output already exists")
    fit = json.loads(FIT.read_text())
    if fit["hashes"]["script"] != digest(PILOT):
        parser.error("pilot feature code changed since the fit; confirmation would not be unchanged")
    t = fit["thresholds"]
    with (args.data / "development-inventory.csv").open() as stream:
        inventory = {r["release_path"]: r["sha256"] for r in csv.DictReader(stream)}

    exclusions, counts, zero_rms = [], Counter(), Counter()
    rows = []  # one row per (record, start, kind, dose, group)
    for session in (1, 2, 3):
        for gesture in range(1, 18):
            for trial in range(1, 8):
                stem = f"Session{session}/session{session}_participant{PARTICIPANT}/session{session}_participant{PARTICIPANT}_gesture{gesture}_trial{trial}"
                for suffix in (".hea", ".dat"):
                    path = stem + suffix
                    if path not in inventory or digest(args.data / path) != inventory[path]:
                        raise ValueError(f"Unverified input: {path}")
                counts[f"s{session}/records_seen"] += 1
                try:
                    record = wfdb.rdrecord(str(args.data / stem))
                    names = {f"{g}{n}" for g, size in (("F", 16), ("W", 12), ("U", 4)) for n in range(1, size + 1)}
                    if (record.fs != 2048 or record.sig_len != 10240 or record.n_sig != 32
                            or set(record.sig_name) != names or len(set(record.sig_name)) != 32
                            or any(u != "mV" for u in record.units) or not np.isfinite(record.p_signal).all()):
                        raise ValueError("header/rate/shape/units/nonfinite contract failure")
                except (ValueError, OSError) as error:
                    exclusions.append({"record": stem, "reason": str(error)})
                    counts[f"s{session}/excluded_records"] += 1
                    continue
                for start in STARTS:
                    counts[f"s{session}/windows"] += 1
                    for group, size in (("F", 16), ("W", 12)):
                        idx = [record.sig_name.index(f"{group}{n}") for n in range(1, size + 1)]
                        x = record.p_signal[start:start + 4096, idx]
                        zero_rms[f"s{session}/{group}"] += int(np.any(np.std(x, axis=0) == 0))
                        base = features(x)
                        for kind in ("sine5", "sine15", "clip"):
                            for dose in DOSES:
                                f = base if dose == 0 else features(perturb(x, kind, dose))
                                rows.append({"session": session, "record": stem, "start": start, "group": group,
                                             "kind": kind, "dose": dose, "excess": f["excess"], "plateau": f["plateau"],
                                             "score": group_score(f["excess"], f["plateau"], t[f"excess/{group}"])})
        print(f"Analyzed s{session}: {counts[f's{session}/windows']} windows", flush=True)

    # Check 2: per session/group cell, finite + dose-median eligibility.
    cells = {}
    for feature, kind in (("excess", "sine15"), ("plateau", "clip")):
        for session in (1, 2, 3):
            for group in ("F", "W"):
                doses = [[r[feature] for r in rows if (r["session"], r["group"], r["kind"], r["dose"]) == (session, group, kind, d)]
                         for d in DOSES]
                finite = all(v and all(x is not None and np.isfinite(x) for x in v) for v in doses)
                med = [float(np.median(v)) for v in doses] if finite else None
                cells[f"{feature}/{kind}/s{session}/{group}"] = {
                    "finite": finite, "dose_medians": med,
                    "eligible": bool(finite and all(a <= b for a, b in zip(med, med[1:])) and med[-1] > med[0])}

    # Check 3: combined min(F,W) score nonincreasing across doses, per window.
    combined = defaultdict(dict)
    by_key = defaultdict(list)
    for r in rows:
        by_key[r["record"], r["start"], r["kind"], r["dose"]].append(r["score"])
    for (rec, start, kind, dose), scores in by_key.items():
        combined[rec, start, kind][dose] = window_score(scores)
    violations, uncomputable = defaultdict(list), Counter()
    for (rec, start, kind), seq in combined.items():
        s = [seq[d] for d in DOSES]
        if any(v is None for v in s):
            uncomputable[kind] += 1
            continue
        if any(b > a for a, b in zip(s, s[1:])):
            violations[kind].append({"record": rec, "start": start, "scores": s})

    # Check 4: unmodified statuses, veto rate, excess exceedances per session/group.
    unmodified = Counter()
    per_group = Counter()
    for (rec, start, kind), seq in combined.items():
        if kind == "sine15":
            unmodified[f"s{rec[7]}/{status(seq[0])}"] += 1
    for r in rows:
        if r["kind"] == "sine15" and r["dose"] == 0:
            k = f"s{r['session']}/{r['group']}"
            per_group[k + "/windows"] += 1
            per_group[k + "/plateau_veto"] += int(r["plateau"] is not None and r["plateau"] > 0)
            ex, th = r["excess"], t[f"excess/{r['group']}"]
            per_group[k + "/excess_undefined"] += int(ex is None)
            per_group[k + "/excess_above_p95"] += int(ex is not None and ex > th["p95"])
            per_group[k + "/excess_at_or_above_p99"] += int(ex is not None and ex >= th["p99"])

    complete = not exclusions and all(counts[f"s{s}/records_seen"] == 119 for s in (1, 2, 3))
    check2 = all(c["eligible"] for c in cells.values())
    check3 = not violations["sine15"] and not violations["clip"]
    report = {
        "participant": PARTICIPANT,
        "hashes": {"amendment": digest(AMENDMENT), "confirmation_script": digest(Path(__file__)),
                   "pilot_script": digest(PILOT), "fit_json": digest(FIT),
                   "inventory": digest(args.data / "development-inventory.csv")},
        "check1_complete_confirmation": complete, "counts": counts, "exclusions": exclusions,
        "zero_rms_group_windows": zero_rms,
        "check2_cells_all_eligible": check2, "check2_cells": cells,
        "check3_monotone_pass": check3,
        "check3_violations": {k: len(v) for k, v in violations.items()},
        "check3_violation_examples": {k: v[:20] for k, v in violations.items()},
        "check3_uncomputable_sequences": uncomputable,
        "sine5_reported_separately": {"violations": len(violations["sine5"])},
        "check4_unmodified_status": unmodified, "check4_per_group": per_group,
        "engineering_checks_pass": bool(complete and check2 and check3),
        "claim_limit": "Monotone response to declared injected corruptions only; no natural-artifact ground truth, "
                       "no false-positive rate, no hardware-saturation claim, no automatic item-1 closure."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in ("check1_complete_confirmation", "check2_cells_all_eligible",
                                             "check3_monotone_pass", "engineering_checks_pass")}))


if __name__ == "__main__":
    main()
