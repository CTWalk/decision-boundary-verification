#!/usr/bin/env python3
"""Run S2A planted-fault oracle qualification without network access."""

from __future__ import annotations

import argparse
from pathlib import Path

from oracle_qualification.runner import build_report, report_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Qualify DRH oracle cases against planted component faults.",
    )
    parser.add_argument(
        "--output",
        "--report",
        type=Path,
        dest="output",
        help="Write the full JSON report to this path.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = build_report()

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report_json(report), encoding="utf-8")

    summary = report.get("summary", {})
    print(f"S2A oracle qualification: {report['status']}")
    if "catalog_errors" in report:
        for error in report["catalog_errors"]:
            print(f"  catalog: {error}")
    else:
        print(
            "  "
            f"{summary['unique_cases']} unique cases, "
            f"{summary['baseline_executions']} baseline executions, "
            f"{summary['relations']} relations"
        )
        print(
            "  "
            f"{summary['mutants_detected']}/{summary['mutants']} mutants "
            "detected"
        )
        print(
            "  "
            f"{summary['critical_mutants_detected']}/"
            f"{summary['critical_mutants']} critical mutants detected"
        )
        print(
            "  "
            f"{summary['retained_cases']}/{summary['unique_cases']} cases "
            "retained, "
            f"{summary['cases_detecting_mutants']} of them detecting a mutant"
        )
        failed_checks = [
            check
            for check, passed in report["acceptance_checks"].items()
            if not passed
        ]
        if failed_checks:
            print(f"  failed checks: {', '.join(failed_checks)}")
        if args.output is not None:
            print(f"  report: {args.output}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
