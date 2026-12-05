# Offline sEMG quality diagnostics: a failed rule, an amended rule, and checks that could not fail

## Purpose and material

This case study evaluates whether selected engineering features respond to deliberately injected signal corruption, and preserves a failed candidate instead of silently changing its calibration. It is not an intent classifier or a clinical validation study.

Data: Jiang, N., Pradhan, A., & He, J. (2024). *Gesture Recognition and Biometrics ElectroMyogram (GRABMyo)*, version 1.1.0, PhysioNet. [DOI: 10.13026/89dm-f662](https://doi.org/10.13026/89dm-f662). The [release page](https://physionet.org/content/grabmyo/1.1.0/) specifies CC BY 4.0. The dataset includes recordings from 43 participants across three sessions; the study used only the declared subset. No raw recordings or newly collected participant data are included. Derived reports retain the dataset's participant/session labels. Cite PhysioNet as requested by the release page.

## Design

- Fit: participants 1–2, all three sessions, 714 records, 2,142 included windows. Participant 1 had prior feasibility exposure.
- Unchanged development check: participant 3, 357 records, 1,071 windows.
- Amendment confirmation: participant 4, 357 records, 1,071 windows; reserved for this check by the [preregistration](../docs/grabmyo-p4-confirmation-preregistration.md). The project records say participants 5–43 were never opened ([preregistration](../docs/grabmyo-p4-confirmation-preregistration.md), [result](../docs/grabmyo-p4-confirmation-2026-12-05.md)).
- 2-second windows at 2,048 Hz, 1-second increment, three windows per 5-second recording with 0.5-second boundary insets. Overlapping windows are not independent samples; insets are not verified movement-onset exclusions.
- 16 forearm and 12 wrist channels, separately aggregated; WFDB physical mV values; exact channel and input checks; no additional filtering. See the [original input contract](../docs/grabmyo-calibration-contract-proposal.md) for exact PSD and perturbation definitions.

The feature candidates include a spectral-excess proxy and a constant-value plateau proxy. Low-frequency sine contamination (5 and 15 Hz) and clipping were injected separately at declared doses. These are controlled perturbations, not independently labeled natural artifacts.

## Result 1 — September 20 development pilot

The combined three-level quality rule failed: both plateau percentile thresholds (p95 and p99) were zero for both channel groups. No epsilon or replacement threshold was chosen after observing the failure. Spectral-excess thresholds remained distinct:

| Group | p95 | p99 |
|---|---:|---:|
| Forearm | 0.0081 | 0.0323 |
| Wrist | 0.0395 | 0.0993 |

Values are rounded; the exact values are in the [fit JSON](../analysis/reports/grabmyo-2026-09-20/fit.json) (`thresholds` → `excess/F` and `excess/W`). These cutoffs describe the fit distribution, not known clean/dirty separation. See the [pilot report](../docs/grabmyo-development-pilot-2026-09-20.md) and [check JSON](../analysis/reports/grabmyo-2026-09-20/check.json).

## Result 2 — December 5 amendment confirmation

The [accepted amendment](../docs/grabmyo-calibration-amendment-proposal.md) reused the original spectral thresholds, assigned score zero when a positive plateau fraction is present, and used the minimum group score. The rule and four file hashes were recorded in the [preregistration](../docs/grabmyo-p4-confirmation-preregistration.md). That file says it was written at 2026-12-05T02:15:28Z, before any participant-4 data was fetched. No archived file records when the data was fetched. This repository's git history starts at curation later that day, so it cannot check the order. The hashes do show that the rule and code did not change between the preregistration and the run. One unchanged run was reported; no refitting.

| Check | Recorded result |
|---|---|
| Records / windows / exclusions | 357 / 1,071 / 0 |
| Finite, dose-median eligibility cells | 12/12 passed |
| Combined-score monotonicity under registered 15-Hz / clipping doses | 0 / 0 violations (true by construction; see note) |
| Separate 5-Hz diagnostic | 74 nonmonotone sequences (not a pass criterion); of 20 archived, 15 are floating-point rises below 4e-16, 5 are real |

**Note added 2026-12-05 (reader-facing; the archived report is unchanged).** The 15-Hz and clipping checks could not realistically fail. The 15-Hz excess feature measures the injected sine's own power: archived dose medians (0.123–0.133, 0.51–0.54, 2.08–2.15) match the predicted 0.125 / 0.5 / 2.0 of channel variance, and dose 1 already exceeds p99, so the score floors at zero. Clip bounds are nested (2, 1, 0.5 × the unclipped RMS), so the plateau fraction is nondecreasing per window. These passes confirm the code meets its specification; they are not evidence that the rule detects contamination. The 5-Hz count uses a strict `b > a` comparison (`analysis/grabmyo_p4_confirmation.py:122`); the 54 unarchived violations were not split. Of the 5 real rises, four go from 0 to 1, which suggests an added low-frequency sine can break a natural plateau and lift the veto; that mechanism is inferred from those 4 examples, not observed directly. The fifth rises from 0 to 0.59 and is not explained here.

| Session | Good | Degraded | Invalid |
|---|---:|---:|---:|
| 1 | 334 | 12 | 11 |
| 2 | 313 | 24 | 20 |
| 3 | 318 | 6 | 33 |
| Total | 965 (90.1%) | 42 (3.9%) | 64 (6.0%) |

I accepted the amended rule and its roughly 6% invalid rate for the now-discontinued experiment. These percentages are descriptive, not sensitivity or specificity. No threshold was chosen for these observed rates after confirmation.

[Original confirmation report](../docs/grabmyo-p4-confirmation-2026-12-05.md) · [Machine-readable results](../analysis/reports/grabmyo-p4-2026-12-05/confirmation.json).

## Interpretation

On one further participant, the code responded to the injected corruptions as specified; two of those responses were guaranteed by construction (note above). It does not establish natural-artifact detection, hardware saturation, residual-limb performance, real-time control, or clinical benefit. Participant-level external validity and independent validation remain open. No new participants were accessed during this curation.
