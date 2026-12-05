# Participant-4 confirmation result — 2026-12-05

Single unchanged run of the [accepted amendment](grabmyo-calibration-amendment-proposal.md)
under the [pre-registration](grabmyo-p4-confirmation-preregistration.md). All four
pre-registered hashes match the run's recorded hashes. Raw report:
[`analysis/reports/grabmyo-p4-2026-12-05/confirmation.json`](../analysis/reports/grabmyo-p4-2026-12-05/confirmation.json).
Participants 5–43 untouched.

## Predeclared engineering checks

| Check | Result |
|---|---|
| 1. Complete selection | **Pass.** 357/357 records, 1,071 windows, 0 exclusions, 0 zero-RMS group windows. |
| 2. Finite + dose-median eligibility (15-Hz excess, clipping plateau), every session/group cell | **Pass.** 12/12 cells. |
| 3. Combined score nonincreasing over 15-Hz and clipping doses | **Pass.** 0 violations, 0 uncomputable sequences. |
| 5-Hz (reported separately, not a pass criterion) | 74 nonmonotone sequences. |

## Check 4 — descriptive rates (unmodified windows; not false-positive rates)

| Session | good | degraded | invalid |
|---|---|---|---|
| 1 | 334 | 12 | 11 |
| 2 | 313 | 24 | 20 |
| 3 | 318 | 6 | 33 |
| **Total** | 965 (90.1%) | 42 (3.9%) | 64 (6.0%) |

Exposed development data (participants 1–2, archived-fit arithmetic):
93.2% / 2.2% / 4.5%. Plateau vetoes per session/group: 1–6 of 357.
Session 3 wrist windows at or above the excess p99: 24/357, against 1–3 in
every other session/group cell; this drives session 3's invalid count. No pass
threshold was set for these rates and none is chosen now.

> **2026-12-05 owner decision: rule ADOPTED** as the experiment's quality
> rule, accepting the ~6% invalid burden. §11 item 1 is closed.

## What this supports

Only a reproducible, monotone response to the declared injected 15-Hz and
clipping corruptions on one further participant. No natural-artifact ground
truth, no hardware-saturation claim, no false-positive rate. It does **not**
close protocol §11 item 1 by itself: the owner still decides whether this
bounded interpretation and the observed ~6% rejection burden justify adopting
the rule for the experiment. Stop rule: no rerun, retune or participant 5.
