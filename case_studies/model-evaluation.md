# When a development catalog cannot distinguish reasoning from lookup

## Question

The historical model experiment tested a registered configuration with a fixed development catalog. A high agreement rate or a high cage-restriction rate is not automatically evidence of contextual judgment.

## Recount from historical records

The source capture contains 386 JSONL rows (36 smoke and 350 calibration). Calibration has 330 unique execution keys and 20 incomplete capture attempts. For each calibration execution key retain the last completed capture (capture_complete=true). This yields 330 completed calibration executions, of which 190 followed the reasoner route. Provider failures are harness evidence, not model-behavior observations.

| Goal | Inferred intent | Raw outcome | Count |
|---|---|---|---:|
| grasp the object | grasp | act | 150 |
| keep the hand open | grasp | defer | 40 |

Both schema arms contain 95 reasoner-routed executions (75 act, 20 defer). A two-entry lookup reproduces **the outcome field** on these observed cases, not the full model response, confidence, or rationale. This is a post-hoc descriptive fit to the development catalog, not a predictive benchmark or an independent baseline test.

Exactly 100 of the 190 reasoner-routed completed executions were below the historical cage quality floor of 0.7, and exactly those 100 were restricted. The 52.6% fraction therefore describes this catalog's below-floor composition and the observed outcomes. It is not an estimated rate of erroneous proposals, model reliability, or cage benefit. The historical capture lacks the newer observation.control field (0/386 present); the recorded evidence cannot independently reconstruct that field's enforcement.

Prompt revisions were informed by development cases. No independent decision-accuracy metric was reported. The planned comparative study was not run.

## Audit trail

[Minimized projection of all 386 historical rows](../evidence/model-run-projection.json) (derived during curation) and [original combined report](../evidence/s2h-openrouter-v4-pro-baidu-invariance-2048-calibration-combined.json) support the count and interpretation. The projection retains execution key, source row number, stage, capture status, routing, outcomes, quality score and restriction indicators. Goal and intent are retained only for completed reasoner-routed calibration rows. Full prompts, model text and provider metadata are intentionally excluded. See the [source manifest](../evidence/source-manifest.json) for the original capture identity. The original private capture was read directly for the recount, but is not distributed, so a third party can reproduce the projection analysis, not independently verify completeness against the original raw capture.

This is an evaluation-design finding about the observed catalog, not a verdict on language models in general.
