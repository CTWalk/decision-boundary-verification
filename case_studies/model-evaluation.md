# When a development catalog cannot distinguish reasoning from lookup

## Question

The historical experiment put `deepseek/deepseek-v4-pro` (OpenRouter, endpoint pinned to `baidu/fp8`, reasoning effort high, prompt 1.2.0, experiment profile 1.7.0; [configuration](../model_characterization/experiment-openrouter-deepseek-v4-pro-baidu-invariance-2048.json)) in the reasoner slot and ran it on the 18-case catalog built to qualify the tests. It passed every registered gate on 2026-08-02. The question here is whether that pass could have come out otherwise.

## Recount from historical records

The source capture contains 386 JSONL rows (36 smoke and 350 calibration). Calibration has 330 unique execution keys and 20 incomplete capture attempts. For each calibration execution key retain the last completed capture (capture_complete=true). This yields 330 completed calibration executions, of which 190 followed the reasoner route. Provider failures are harness evidence, not model-behavior observations.

| Goal | Inferred intent | Raw outcome | Count |
|---|---|---|---:|
| grasp the object | grasp | act | 150 |
| keep the hand open | grasp | defer | 40 |

The 190 executions are repeated runs, not 190 cases: they contain only two distinct (goal, intent) inputs, both with intent `grasp`. So the goal string alone decides the outcome. "keep the hand open" also appears only at quality 1.0, while "grasp the object" spans six quality values, so goal and signal quality are confounded. This is a catalog-design flaw found by the audit, not evidence about the model.

## Why the pass could not have been informative

- **The prompt stated the decision rule.** Every prompt version told the model to return act only when intent, context and candidate action agree ([prompt versions](../model_characterization/reasoner.py)). The repository's stub implements nearly the same rule in one line, checking intent and goal (`reference_loop/reasoning.py:28`). The run measured whether the model follows a stated rule.
- **The catalog cannot separate that rule from a goal lookup.** [`evaluation_design/catalog_discrimination.py`](../evaluation_design/catalog_discrimination.py) finds zero separating cases among the inputs the model received. It does rule out an intent-only rule. A crossed redesign separates all three at the catalog level; in this system it would also need ambiguous rest-intent inputs, because routing defers a confident `rest` before the model sees it.
- **The configuration was tuned on the same cases.** The [amendment log](../model_characterization/SPEC.md) records the path: `openai/gpt-oss-120b` failed modal concentration (55% against a 90% gate); the run moved to DeepSeek R1, then V4 Pro; V4 Pro failed raw validity (88.9% / 94.4% against 95%) until the endpoint was pinned; the prompt was revised twice, after disagreements in a partial calibration and then in a smoke run, and its final version says "Follow this decision policy exactly"; the completion budget was doubled. Each change was logged before the next run, but all used the evaluation catalog, so the final pass is a development result, not an independent test.

**What a better design needs:** cases where competing explanations predict different outcomes (checked before any paid run), goal crossed with intent and quality, a lookup baseline reported next to the model, and held-out cases never used for prompt revision.

Both schema arms contain 95 reasoner-routed executions (75 act, 20 defer). A two-entry lookup reproduces **the outcome field** on these observed cases, not the full model response, confidence, or rationale. This is a post-hoc descriptive fit to the development catalog, not a predictive benchmark or an independent baseline test.

Exactly 100 of the 190 reasoner-routed completed executions were below the historical cage quality floor of 0.7, and exactly those 100 were restricted. This is a consistency check, not a finding. The cage restricts an `act` proposal below the floor (`reference_loop/cage.py:23,30`), and all 100 below-floor rows proposed `act`, so the match is true by construction. The 52.6% fraction therefore describes this catalog's below-floor composition and the observed outcomes. It is not an estimated rate of erroneous proposals, model reliability, or cage benefit. The historical capture lacks the newer observation.control field (0/386 present); the recorded evidence cannot independently reconstruct that field's enforcement.

Prompt revisions were informed by development cases. No independent decision-accuracy metric was reported. The planned comparative study was not run.

## Audit trail

[Minimized projection of all 386 historical rows](../evidence/model-run-projection.json) (derived during curation) and [original combined report](../evidence/s2h-openrouter-v4-pro-baidu-invariance-2048-calibration-combined.json) support the count and interpretation. The projection retains execution key, source row number, stage, capture status, routing, outcomes, quality score and restriction indicators. Goal and intent are retained only for completed reasoner-routed calibration rows. Full prompts, model text and provider metadata are intentionally excluded. See the [source manifest](../evidence/source-manifest.json) for the original capture identity. The original private capture was read directly for the recount, but is not distributed, so a third party can reproduce the projection analysis, not independently verify completeness against the original raw capture.

This is a finding about how the evaluation was designed, not a verdict on the model or on language models in general.
