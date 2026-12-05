#!/usr/bin/env python3
"""Which (intent, quality band) cells can the real EMG adapter put in front of the reasoner?

Two sources are checked, both through SyntheticEmgAdapter.extract and the real
router:
- the five built-in profiles from generate_window (seed 1), whose user goal is
  always "grasp the object" (reference_loop/emg.py:88-91);
- hand-built SyntheticEmgWindow objects: a sine of fixed amplitude with a few
  single-sample spikes written over it. A hand-built window takes any goal.

Usage: python -m evaluation_design.emg_feasibility
"""

from __future__ import annotations

import math
from dataclasses import replace
from itertools import product

from reference_loop import ReferenceLoop, generate_window
from reference_loop.emg import PROFILES

BANDS = {"low": (0.5, 0.7), "mid": (0.7, 0.85), "high": (0.85, 1.01)}
INTENTS = ("grasp", "rest")


def band_of(quality: float) -> str | None:
    return next((name for name, (lo, hi) in BANDS.items() if lo <= quality < hi), None)


def cell(record: dict) -> tuple[str, str | None] | None:
    """(intent, band) if the record went to the reasoner, else None."""
    if record["routing"]["route"] != "reasoner":
        return None
    observation = record["observation"]
    return observation["state"]["intent"], band_of(observation["quality"]["score"])


def built_in_cells() -> dict[tuple[str, str | None], str]:
    loop = ReferenceLoop()
    found = {}
    for profile in PROFILES:
        hit = cell(loop.run(generate_window(profile)))
        if hit:
            found.setdefault(hit, profile)
    return found


def hand_built_window(amplitude: float, spikes: int, height: float):
    samples = [amplitude * math.sin(2.0 * math.pi * 5.0 * i / 128) for i in range(128)]
    for k in range(spikes):
        samples[3 + k * 6] = height
    # ponytail: fixed grid search, widen the grid if a cell ever needs a subtler window.
    return replace(
        generate_window("clear_rest"),
        observation_id=f"observation:emg:hand-built:{amplitude}:{spikes}:{height}",
        samples=tuple(round(s, 6) for s in samples),
    )


def hand_built_cells() -> dict[tuple[str, str | None], tuple[float, int, float]]:
    loop = ReferenceLoop()
    found = {}
    for amplitude, spikes, height in product((0.0, 0.12, 0.24), range(21), (0.65, 1.0)):
        hit = cell(loop.run(hand_built_window(amplitude, spikes, height)))
        if hit:
            found.setdefault(hit, (amplitude, spikes, height))
    return found


def main() -> None:
    built, hand = built_in_cells(), hand_built_cells()
    print("| intent | quality band | built-in profile (goal fixed to 'grasp the object') "
          "| hand-built window (any goal): amplitude, spikes, spike height |")
    print("|---|---|---|---|")
    for intent, band in product(INTENTS, BANDS):
        key = (intent, band)
        print(f"| {intent} | {band} | {built.get(key, 'not reached')} | {hand.get(key, 'not found')} |")


if __name__ == "__main__":
    main()
