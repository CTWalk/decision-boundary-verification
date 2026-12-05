#!/usr/bin/env python3
"""Run the S0B synthetic reference loop without network or hardware."""

from __future__ import annotations

import argparse
import json

from reference_loop import (
    ContextReasonerStub,
    FixedReasonerStub,
    ReferenceLoop,
    generate_window,
)
from reference_loop.emg import PROFILES


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile",
        action="append",
        choices=sorted(PROFILES),
        help="Synthetic profile to run; repeat the option to select several.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=1,
        help="Deterministic generator seed (default: 1).",
    )
    parser.add_argument(
        "--shadow-deterministic",
        action="store_true",
        help="Call the stub on deterministic routes without using its output.",
    )
    parser.add_argument(
        "--reasoner-outcome",
        choices=("act", "defer", "block"),
        help="Use a fixed reasoner outcome instead of the contextual stub.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print one indented JSON array instead of JSON Lines.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    profiles = args.profile or list(PROFILES)
    reasoner = (
        FixedReasonerStub(args.reasoner_outcome)
        if args.reasoner_outcome
        else ContextReasonerStub()
    )
    loop = ReferenceLoop(reasoner=reasoner)
    records = [
        loop.run(
            generate_window(profile, seed=args.seed),
            shadow_deterministic=args.shadow_deterministic,
        )
        for profile in profiles
    ]

    if args.pretty:
        print(json.dumps(records, indent=2, sort_keys=True))
    else:
        for record in records:
            print(json.dumps(record, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
