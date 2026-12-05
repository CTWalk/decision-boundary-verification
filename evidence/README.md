# Claim ledger

This ledger identifies what a reviewer can inspect now, and what remains unverified. Historical recorded outcomes are not new execution results.

| ID | Bounded claim | Supporting material | Verification level |
|---|---|---|---|
| SW-01 | 12/12 planted variants, 7/7 critical; baseline 0 failures, 18 retained, 16 detect a fault | [Catalog](../oracle_qualification/catalog.json), [S2A report](rerun-attempt-01-s2a-report.json) | Source summary, mutant records and acceptance checked; runtime rerun pending |
| SW-02 | Request detachment and callback-mutation detection implemented | [Pipeline](../reference_loop/pipeline.py), [tests](../tests/test_safety_boundaries.py) | Source inspection; regression execution pending |
| EV-01 | Two observed goal/intent pairs reproduce all 190 raw outcome labels among completed reasoner-routed calibration executions | [Projection](model-run-projection.json), [combined report](s2h-openrouter-v4-pro-baidu-invariance-2048-calibration-combined.json) | Raw capture recounted during curation; public projection independently countable |
| EV-02 | 100/190 restricted, identical set to below-floor rows | Same projection | Row-level recount; no causal or clinical interpretation |
| EMG-01 | Original plateau percentile rule failed; both quantiles zero in both groups | [Fit](../analysis/reports/grabmyo-2026-09-20/fit.json), [check](../analysis/reports/grabmyo-2026-09-20/check.json), [pilot report](../docs/grabmyo-development-pilot-2026-09-20.md) | Archived report inspected; raw signal rerun pending |
| EMG-02 | Participant-4 declared engineering checks passed, with 74 separate 5-Hz violations and descriptive 965/42/64 statuses | [Confirmation](../analysis/reports/grabmyo-p4-2026-12-05/confirmation.json), [preregistration](../docs/grabmyo-p4-confirmation-preregistration.md) | Archive values inspected; signal reproduction pending |
| RC-01 | LLM-value comparison discontinued without a comparative outcome | [Closeout](../case_studies/research-closeout.md) | Source owner record; no empirical comparative finding |

See [source manifest](source-manifest.json) for byte-preserved files and derived projection lineage. See [verification record](../VERIFICATION.md) for publication gates.
