# Decision Boundary Verification

A research reference and evidence collection for examining how software turns observations and proposed decisions into permitted actions. This is a **research curation candidate**, not a medical device, clinical validation, certified safety system, or a general-purpose framework proven across independent systems.

## Start here

A component that suggests an action should not automatically acquire the authority to execute it. This repository preserves a software-only example of that separation, a test-qualification study, a historical model-evaluation audit, and an offline surface electromyography (sEMG) signal-quality study.

```text
Observation -> deterministic routing -> optional proposal -> deterministic restriction
                                                          -> final authorization -> simulated effect
```

The signal-quality study is separate: recorded sEMG -> windows -> diagnostic features -> engineering quality score. Real sEMG has **not** passed through the decision loop; no participant was exposed to the simulated or physical output.

| Reader | Begin with |
|---|---|
| Biomedical / clinical researcher | [Study map and terminology](docs/study-map.md), [EMG case study](case_studies/emg-calibration.md) |
| Software / verification engineer | [Decision-boundary methods](docs/decision-boundary-methods.md), [Reproduction guide](REPRODUCE.md) |
| Research methods / evaluation reviewer | [Model-evaluation case study](case_studies/model-evaluation.md), [Research closeout](case_studies/research-closeout.md) |
| Evidence auditor | [Claim ledger](evidence/README.md), [Source manifest](evidence/source-manifest.json), [Verification record](VERIFICATION.md) |

## Observed results, with denominators

| Study | Recorded result | What it does NOT show |
|---|---|---|
| Synthetic oracle qualification (S2A) | 12/12 planted faults detected, 7/7 critical variants; 18 retained cases, 16 detecting a fault; 23 baseline executions and zero baseline failures | Exhaustive detection, clinical safety, or independent-system generalization |
| Historical model catalog audit | 190 completed reasoner-routed calibration executions; two goal/intent pairs reproduce all 190 raw outcome labels | Independent decision accuracy, model necessity, or full-response equivalence |
| GRABMyo development pilot | Original three-level rule failed: plateau p95 and p99 both zero in both channel groups | A usable calibrated quality rule at that stage |
| Participant-4 confirmation | 357 records, 1,071 overlapping windows; 12/12 eligibility cells passed; zero combined-score monotonicity violations for registered 15-Hz and clipping doses | Natural-artifact detection, residual-limb performance, intent recognition, or physical safety |

Participant-4 unmodified-window statuses: 965 good, 42 degraded, 64 invalid (90.1%, 3.9%, 6.0%); these are descriptive engineering labels, not false-positive rates. The separate 5-Hz diagnostic produced 74 nonmonotone sequences.

The proposed comparative LLM-value study was discontinued without a comparative result. See [closeout](case_studies/research-closeout.md).

## Reproduce and review

Start with [REPRODUCE.md](REPRODUCE.md). The software-only example and test suite use a deterministic stub; they require no paid model, hardware, or dataset. Signal reproduction requires external GRABMyo recordings, not included here.

Imported source code, contracts, protocol fragments and historical reports preserve their original Git blob identities. New reader-facing documents and the minimized historical record projection are explicitly derived artifacts, not new experimental results.

**Release status:** private curation; publication requires the remaining checks in [VERIFICATION.md](VERIFICATION.md), including runtime reruns and an owner-approved repository license. No claim of independent reproduction or clinical validation is made.
