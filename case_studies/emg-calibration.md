# Offline sEMG quality diagnostics: failed candidate and prospective confirmation

## Purpose and material

This case study evaluates whether selected engineering features respond to deliberately injected signal corruption, and preserves a failed candidate instead of silently changing its calibration. It is not an intent classifier or a clinical validation study.

Data: Jiang, N., Pradhan, A., & He, J. (2024). *Gesture Recognition and Biometrics ElectroMyogram (GRABMyo)*, version 1.1.0, PhysioNet. [DOI: 10.13026/89dm-f662](https://doi.org/10.13026/89dm-f662). The [release page](https://physionet.org/content/grabmyo/1.1.0/) specifies CC BY 4.0. The dataset includes recordings from 43 participants across three sessions; the study used only the declared subset. No raw recordings or newly collected participant data are included. Derived reports retain the dataset's participant/session labels. Cite PhysioNet as requested by the release page.

## Design

- Fit: participants 1–2, all three sessions, 714 records, 2,142 included windows. Participant 1 had prior feasibility exposure.
- Unchanged development check: participant 3, 357 records, 1,071 windows.
- Amendment confirmation: participant 4, 357 records, 1,071 windows; reserved before access according to the dated preregistration. Participants 5–43 remain unexamined according to the source record.
- 2-second windows at 2,048 Hz, 1-second increment, three windows per 5-second recording with 0.5-second boundary insets. Overlapping windows are not independent samples; insets are not verified movement-onset exclusions.
- 16 forearm and 12 wrist channels, separately aggregated; WFDB physical mV values; exact channel and input checks; no additional filtering. See the [original input contract](../docs/grabmyo-calibration-contract-proposal.md) for exact PSD and perturbation definitions.

The feature candidates include a spectral-excess proxy and a constant-value plateau proxy. Low-frequency sine contamination (5 and 15 Hz) and clipping were injected separately at declared doses. These are controlled perturbations, not independently labeled natural artifacts.

## Result 1 — September 20 development pilot

The combined three-level quality rule failed: both plateau percentile thresholds (p95 and p99) were zero for both channel groups. No epsilon or replacement threshold was chosen after observing the failure. Spectral-excess thresholds remained distinct:

| Group | p95 | p99 |
|---|---:|---:|
| Forearm | 0.008121643068068462 | 0.03230280502774296 |
| Wrist | 0.0394994348114492 | 0.09926985636678602 |

These cutoffs describe the fit distribution, not known clean/dirty separation. See [pilot report](../docs/grabmyo-development-pilot-2026-09-20.md), [fit JSON](../analysis/reports/grabmyo-2026-09-20/fit.json) and [check JSON](../analysis/reports/grabmyo-2026-09-20/check.json).

## Result 2 — December 5 amendment confirmation

The [accepted amendment](../docs/grabmyo-calibration-amendment-proposal.md) reused the original spectral thresholds, assigned score zero when a positive plateau fraction is present, and used the minimum group score. The rule and four artifact hashes were recorded in the [preregistration](../docs/grabmyo-p4-confirmation-preregistration.md) before participant 4 was acquired, according to the source record. One unchanged run was reported; no refitting.

| Check | Recorded result |
|---|---|
| Records / windows / exclusions | 357 / 1,071 / 0 |
| Finite, dose-median eligibility cells | 12/12 passed |
| Combined-score monotonicity under registered 15-Hz / clipping doses | 0 / 0 violations |
| Separate 5-Hz diagnostic | 74 nonmonotone sequences (not a pass criterion) |

| Session | Good | Degraded | Invalid |
|---|---:|---:|---:|
| 1 | 334 | 12 | 11 |
| 2 | 313 | 24 | 20 |
| 3 | 318 | 6 | 33 |
| Total | 965 (90.1%) | 42 (3.9%) | 64 (6.0%) |

The owner accepted the bounded rule and its approximately 6% invalid burden for the now-discontinued experiment. These percentages are descriptive, not sensitivity or specificity. No threshold was chosen for these observed rates after confirmation.

[Original confirmation report](../docs/grabmyo-p4-confirmation-2026-12-05.md) · [Machine-readable results](../analysis/reports/grabmyo-p4-2026-12-05/confirmation.json).

## Interpretation

The evidence supports response to registered injected corruptions on one further participant. It does not establish natural-artifact detection, hardware saturation, residual-limb performance, real-time control, or clinical benefit. Participant-level external validity and independent validation remain open. No new participants were accessed during this curation.
