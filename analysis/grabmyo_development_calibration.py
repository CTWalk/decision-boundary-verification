"""Run the owner-approved quality-only pilot, with separate fit/check commands.

See docs/grabmyo-calibration-contract-proposal.md. No production imports,
intent classification, model calls, or participants 4–43.
"""

import argparse
import csv
import hashlib
import json
import platform
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import scipy
from scipy.signal import welch
import wfdb


REPO = Path(__file__).resolve().parents[1]
CONTRACT = REPO / "docs/grabmyo-calibration-contract-proposal.md"
STARTS = (1024, 3072, 5120)
FEATURES = ("ratio", "excess", "plateau")
DOSES = (0, 1, 2, 3)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def features(x):
    f, spectrum = welch(x, fs=2048, window="hann", nperseg=4096,
                        noverlap=0, nfft=4096, detrend="constant",
                        scaling="density", axis=0)
    spectrum = spectrum.mean(axis=1)
    low = (f >= 10) & (f < 20)
    high = (f >= 20) & (f <= 450)
    denominator = spectrum[high].sum() * 0.5
    baseline = (f[low] / 20) * spectrum[(f >= 20) & (f < 40)].mean()
    # Mark all samples belonging to a run of at least three equal values.
    equal = x[1:] == x[:-1]
    triples = equal[:-1] & equal[1:]
    plateau = np.zeros_like(x, dtype=bool)
    plateau[:-2] |= triples
    plateau[1:-1] |= triples
    plateau[2:] |= triples
    return {
        "ratio": float(spectrum[low].sum() * 0.5 / denominator) if denominator > 0 else None,
        "excess": float(np.maximum(spectrum[low] - baseline, 0).sum() * 0.5 / denominator) if denominator > 0 else None,
        "plateau": float(plateau.mean()),
        "sub10_power": float(spectrum[(f >= 0.5) & (f < 10)].sum() * 0.5),
        "high_power": float(denominator),
        "mav": float(np.abs(x).mean()),
        "waveform_length": float(np.abs(np.diff(x, axis=0)).mean()),
    }


def perturb(x, kind, dose):
    if dose == 0:
        return x
    mean = x.mean(axis=0)
    rms = np.sqrt(((x - mean) ** 2).mean(axis=0))
    if kind == "clip":
        bound = (2, 1, 0.5)[dose - 1] * rms
        return np.clip(x, mean - bound, mean + bound)
    frequency = 5 if kind == "sine5" else 15
    wave = np.sin(2 * np.pi * frequency * np.arange(len(x)) / 2048)
    return x + wave[:, None] * rms * (0.5, 1, 2)[dose - 1]


def weighted_quantile(values, weights, q):
    order = np.argsort(values, kind="stable")
    values, weights = np.asarray(values)[order], np.asarray(weights)[order]
    index = np.searchsorted(np.cumsum(weights) / np.sum(weights), q, side="left")
    return float(values[min(index, len(values) - 1)])


def describe(values):
    valid = [v for v in values if v is not None and np.isfinite(v)]
    return {"n": len(values), "undefined": len(values) - len(valid),
            "min_p50_p95_p99_max": np.quantile(valid, [0, .5, .95, .99, 1]).tolist() if valid else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("partition", choices=("fit", "check"))
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fit-report", type=Path)
    args = parser.parse_args()
    if REPO / "results" in args.output.resolve().parents:
        parser.error("historical results/ is immutable")
    if args.output.exists() or args.output.with_suffix(".csv").exists():
        parser.error("choose a new output path; pilot reports are not overwritten")
    hashes = {"contract": digest(CONTRACT), "script": digest(Path(__file__))}
    fit = None
    if args.partition == "check":
        if args.fit_report is None:
            parser.error("check requires --fit-report")
        fit = json.loads(args.fit_report.read_text())
        if fit["partition"] != "fit" or fit["hashes"] != hashes:
            parser.error("fit provenance differs; do not consume holdout after an undeclared change")
    participants = (1, 2) if args.partition == "fit" else (3,)
    with (args.data / "development-inventory.csv").open() as stream:
        inventory = {r["release_path"]: r["sha256"] for r in csv.DictReader(stream)}
    rows, exclusions = [], []
    counts = Counter()
    legacy = defaultdict(list)
    zero_rms = Counter()
    for participant in participants:
        for session in (1, 2, 3):
            for gesture in range(1, 18):
                for trial in range(1, 8):
                    stem = f"Session{session}/session{session}_participant{participant}/session{session}_participant{participant}_gesture{gesture}_trial{trial}"
                    # Verify bytes before parsing. Only declared partition paths
                    # are selected; malformed provenance aborts rather than excludes.
                    for suffix in (".hea", ".dat"):
                        path = stem + suffix
                        if path not in inventory or digest(args.data / path) != inventory[path]:
                            raise ValueError(f"Unverified input: {path}")
                    key = f"p{participant}/s{session}"
                    counts[key + "/records_seen"] += 1
                    try:
                        record = wfdb.rdrecord(str(args.data / stem))
                        expected_names = {f"{g}{n}" for g, size in (("F", 16), ("W", 12), ("U", 4)) for n in range(1, size + 1)}
                        if (record.fs != 2048 or record.sig_len != 10240 or record.n_sig != 32
                                or len(set(record.sig_name)) != 32 or set(record.sig_name) != expected_names
                                or any(u != "mV" for u in record.units)
                                or not np.isfinite(record.p_signal).all()):
                            raise ValueError("header/rate/shape/units/nonfinite contract failure")
                    except (ValueError, OSError) as error:
                        exclusions.append({"record": stem, "reason": str(error)})
                        counts[key + "/excluded_records"] += 1
                        continue
                    digital = wfdb.rdrecord(str(args.data / stem), physical=False).d_signal
                    for start in STARTS:
                        counts[key + "/included_windows"] += 1
                        for group, size in (("F", 16), ("W", 12)):
                            indices = [record.sig_name.index(f"{group}{n}") for n in range(1, size + 1)]
                            x = record.p_signal[start:start + 4096, indices]
                            zero_rms[key + "/" + group] += int(np.any(np.std(x, axis=0) == 0))
                            old = digital[start:start + 4096, indices] / 32768
                            clipping = (np.abs(old) >= .99).mean(axis=0)
                            jumps = (np.abs(np.diff(old, axis=0)) >= .65).mean(axis=0)
                            score = np.clip(1 - 2 * clipping - 3 * jumps, 0, 1)
                            for name, value in {"clipping": clipping.mean(), "jump": jumps.mean(),
                                                "score": score.mean(),
                                                "invalid_channel_rate": ((score < .5) | (jumps >= .18)).mean(),
                                                "degraded_channel_rate": ((score >= .5) & (score < .85) & (jumps < .18)).mean(),
                                                "good_channel_rate": ((score >= .85) & (jumps < .18)).mean()}.items():
                                legacy[key + "/" + group + "/" + name].append(float(value))
                            original = features(x)
                            for kind in ("sine5", "sine15", "clip"):
                                for dose in DOSES:
                                    row = {"participant": participant, "session": session, "record": stem,
                                           "start": start, "group": group, "label": "rest" if gesture == 17 else "active",
                                           "perturbation": kind, "dose": dose}
                                    row.update(original if dose == 0 else features(perturb(x, kind, dose)))
                                    rows.append(row)
                    counts[key + "/boundary_samples_excluded"] += 2048
            print(f"Analyzed {key}: {counts[key + '/included_windows']} windows", flush=True)
    # Retain every raw feature value, including failed candidates and exposures.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    csv_path = args.output.with_suffix(".csv")
    with csv_path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else [])
        writer.writeheader()
        writer.writerows(rows)
    distributions = defaultdict(list)
    for row in rows:
        for feature in (*FEATURES, "sub10_power", "high_power", "mav", "waveform_length"):
            key = f"p{row['participant']}/s{row['session']}/{row['group']}/{row['label']}/{row['perturbation']}/{row['dose']}/{feature}"
            distributions[key].append(row[feature])
    eligibility, thresholds = {}, {}
    for feature, kind in (("ratio", "sine15"), ("excess", "sine15"), ("plateau", "clip")):
        cells = {}
        for participant in participants:
            for session in (1, 2, 3):
                for group in ("F", "W"):
                    selected = [r for r in rows if (r["participant"], r["session"], r["group"], r["perturbation"]) == (participant, session, group, kind)]
                    doses = [[r[feature] for r in selected if r["dose"] == d] for d in DOSES]
                    finite = all(values and all(v is not None and np.isfinite(v) for v in values) for values in doses)
                    medians = [float(np.median(v)) for v in doses] if finite else None
                    violations = int(np.any(np.diff(np.array(doses).T, axis=1) < 0, axis=1).sum()) if finite else None
                    cells[f"p{participant}/s{session}/{group}"] = {
                        "dose_medians": medians, "finite": finite,
                        "monotone": bool(finite and all(a <= b for a, b in zip(medians, medians[1:])) and medians[-1] > medians[0]),
                        "individual_nonmonotone_windows": violations, "windows": len(doses[0])}
        eligible = all(c["finite"] and c["monotone"] for c in cells.values())
        eligibility[feature] = {"eligible": eligible, "cells": cells, "selection_role": "exploratory_only" if feature == "ratio" else "candidate"}
        if fit is None and eligible and feature != "ratio":
            for group in ("F", "W"):
                selected = [r for r in rows if r["group"] == group and r["perturbation"] == kind and r["dose"] == 0]
                cell_sizes = Counter((r["participant"], r["session"]) for r in selected)
                values = [r[feature] for r in selected]
                weights = [1 / (len(participants) * 3 * cell_sizes[r["participant"], r["session"]]) for r in selected]
                thresholds[feature + "/" + group] = {
                    "p95": weighted_quantile(values, weights, .95),
                    "p99": weighted_quantile(values, weights, .99),
                    "pooled_p95_p99": np.quantile(values, [.95, .99]).tolist()}
    if fit is not None:
        thresholds = fit["thresholds"]
    complete_rule = all(k in thresholds and thresholds[k]["p95"] < thresholds[k]["p99"] for k in ("excess/F", "excess/W", "plateau/F", "plateau/W"))
    statuses = Counter()
    if complete_rule:
        windows = defaultdict(list)
        for row in rows:
            if row["perturbation"] != "sine15" or row["dose"] != 0:
                continue
            for feature in ("excess", "plateau"):
                t = thresholds[feature + "/" + row["group"]]
                value = row[feature]
                score = None if value is None else float(np.clip((t["p99"] - value) / (t["p99"] - t["p95"]), 0, 1))
                windows[row["record"], row["start"]].append(score)
        for (record, _), scores in windows.items():
            status = "undefined" if any(s is None for s in scores) else "invalid" if min(scores) < .5 else "degraded" if min(scores) < .85 else "good"
            statuses[record.split("/")[1] + "/" + status] += 1
    report = {
        "partition": args.partition, "participants": participants, "hashes": hashes,
        "fit_report_sha256": digest(args.fit_report) if fit else None,
        "release": "https://physionet.org/content/grabmyo/1.1.0/",
        "inventory_sha256": digest(args.data / "development-inventory.csv"),
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "wfdb": wfdb.__version__},
        "counts": counts, "exclusions": exclusions, "zero_rms_group_windows": zero_rms,
        "legacy_encoding_scale_only": {k: describe(v) for k, v in legacy.items()},
        "distributions": {k: describe(v) for k, v in distributions.items()},
        "eligibility": eligibility, "thresholds": thresholds,
        "combined_proxy_rule_available": complete_rule,
        "unmodified_window_status_counts": statuses,
        "feature_csv": str(csv_path), "feature_csv_sha256": digest(csv_path),
        "claim_limit": "Injected-corruption pilot only; no natural-artifact ground truth, intent result, production integration or automatic freeze closure."}
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"partition": args.partition, "eligible": {k: v["eligible"] for k, v in eligibility.items()},
                      "combined_proxy_rule_available": complete_rule, "report": str(args.output)}), flush=True)


if __name__ == "__main__":
    main()
