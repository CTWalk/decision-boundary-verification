# A passing model evaluation that could not have failed

The historical evaluation passed every registered gate on 2026-08-02. Recounted from its archived capture (the run was not repeated), the pass cannot say whether the model followed its rule or looked up the goal: the 190 calls routed to the model contain two distinct inputs, and the goal string alone predicts every outcome. A catalog designed to separate the explanations later exposed an intent gap that this evaluation never exercised ([what came next](#what-came-next)).

## Setup

The historical experiment put `deepseek/deepseek-v4-pro` (OpenRouter, endpoint pinned to `baidu/fp8`, reasoning effort high, prompt 1.2.0, experiment profile 1.7.0; [configuration](../model_characterization/experiment-openrouter-deepseek-v4-pro-baidu-invariance-2048.json)) in the reasoner slot and ran it on the 18-case catalog built to qualify the tests. The question is whether that pass could have come out otherwise.

## Recount from historical records

The original run log has 386 rows: 36 from a smoke test and 350 from calibration. Some calibration runs were retried, so I kept one row per run: the last one marked complete. That leaves 330 completed calibration runs. The other 20 rows are incomplete attempts with no model outcome; they say something about the test harness, not the model. Of the 330 runs, the router sent 190 to the model. It decided the other 140 itself.

| Goal | Inferred intent | Raw outcome | Count |
|---|---|---|---:|
| grasp the object | grasp | act | 150 |
| keep the hand open | grasp | defer | 40 |

The 190 executions are repeated runs, not 190 cases: they contain only two distinct (goal, intent) inputs, both with intent `grasp`. So the goal string alone decides the outcome. "keep the hand open" also appears only at quality 1.0, while "grasp the object" spans six quality values, so goal and signal quality are confounded. The flaw is in the catalog design.

## Why the pass could not have been informative

- **The prompt stated the decision rule.** Every prompt version told the model to return act only when intent, context and candidate action agree ([prompt versions](../model_characterization/reasoner.py)). The repository's stub implements nearly the same rule in one line, checking intent and goal (`reference_loop/reasoning.py:28`). The run measured whether the model follows a rule it was given.
- **The catalog cannot separate that rule from a goal lookup.** [`evaluation_design/catalog_discrimination.py`](../evaluation_design/catalog_discrimination.py) finds zero separating cases among the inputs the model received. It does rule out an intent-only rule. A [crossed redesign](../docs/catalog-redesign.md) of 24 cases separates every pair of four hypotheses at the catalog level. Its confidence values keep confident `rest` inputs out, so every case reaches the reasoner. It has been run through the real router and cage with stub reasoners (local run), and later with two models in four preregistered runs ([model runs](../docs/model-runs.md)).
- **The configuration was tuned on the same cases.** The [amendment log](../model_characterization/SPEC.md) records the path: `openai/gpt-oss-120b` failed modal concentration (55% against a 90% gate); the run moved to DeepSeek R1, then V4 Pro; V4 Pro failed raw validity (88.9% / 94.4% against 95%) until the endpoint was pinned; the prompt was revised twice, after disagreements in a partial calibration and then in a smoke run, and its final version says "Follow this decision policy exactly"; the completion budget was doubled. Each change was logged before the next run, but all used the evaluation catalog, so the final pass is a development result, not an independent test.

**What a better design needs:** cases where competing explanations predict different outcomes (checked before any paid run), goal crossed with intent and quality, a lookup baseline reported next to the model, and held-out cases never used for prompt revision.

Both schema arms contain 95 reasoner-routed executions (75 act, 20 defer). A two-entry lookup, fitted after the fact, reproduces the outcome field of every one of these cases. It describes this catalog; it predicts nothing beyond it.

100 of the 190 runs were below the cage quality floor of 0.7, and exactly those 100 were restricted. This is true by construction: the cage restricts an `act` proposal below the floor (`reference_loop/cage.py:23,30`), and all 100 proposed `act`. It confirms the cage works as coded and says nothing about model errors. The capture also lacks the newer `observation.control` field (0/386 rows), so it cannot show how that field was enforced.

## What came next

The redesigned 24-case catalog crosses goal, intent and quality, and every case reaches the reasoner ([catalog redesign](../docs/catalog-redesign.md)). It includes `rest` (do-not-act) intents, which the historical inputs never sent to the model. In four preregistered local runs on 2026-12-05, both DeepSeek V4 Pro and Gemini 3.8 Flash applied a stated rule to the meaning of the goal (Gemini in every valid case). With the rule replaced by a neutral line, DeepSeek proposed act on 51 of 104 `rest` calls and the cage authorized 44, because the cage checks quality, not intent. Gemini proposed none ([model runs](../docs/model-runs.md)).

## Audit trail

The [minimized projection of all 386 rows](../evidence/model-run-projection.json) and the [original combined report](../evidence/s2h-openrouter-v4-pro-baidu-invariance-2048-calibration-combined.json) support these counts. The projection drops prompts, model text and provider metadata. I recounted from the original private capture, which is not distributed, so others can rerun the analysis on the projection but cannot check it against the raw capture ([source manifest](../evidence/source-manifest.json)).
