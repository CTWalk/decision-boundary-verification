# Model run, round 2: goal phrasings and a neutral prompt (preregistration)

**Status:** written on 2026-12-05, before any round-2 call. No model has been
run on these inputs. The commit that adds this file is the only verifiable
timestamp. The driver refuses a live run unless this file is committed and
unchanged (`preregistration_committed` in
[`run_model_round2.py`](../evaluation_design/run_model_round2.py)), and it
stores this file's SHA-256 in every output row. The
[round-1 preregistration](model-run-preregistration.md) is not changed.

## Why a round 2

In round 1 the model's proposals matched the context rule 12/12 on dev and
held-out cases, in both schema arms, and every cell was unanimous over 5
repeats (`evidence/crossed-catalog-run-2026-12-05-report.json`). The context
rule, as coded, checks whether the goal contains the token "grasp". Round 1
used only two goals, "grasp the object" and "keep the hand open". So it could
not tell whether the model matches the token or the meaning of the goal.

Round 2 has two parts:

- **Part A.** Same frozen configuration and prompt 1.2.0, new goal phrasings:
  goals that mean grasp without the token, and goals that contain the token
  but do not mean grasp.
- **Part B.** A different prompt, with the agreement rule replaced by a
  neutral line. Descriptive only.

What this still tests: under prompt 1.2.0 the model is told to act when
intent, task context and candidate action agree. Part A therefore still tests
rule-following, now with semantic matching of the goal. The candidate action
is always `close_gripper` (`evaluation_design/catalog_adapter.py:36`) and is
not varied.

## How each case runs

As in round 1: each case goes through the real `ReferenceLoop` with the
catalog adapter, the real router and the real cage. The reasoner is
`OpenAICompatibleReasoner` from
[`model_characterization/reasoner.py`](../model_characterization/reasoner.py),
imported and not edited. The driver builds it with the round-1 builder
(`build_reasoner` in `run_model_catalog.py`, a mirror of the archived
runner), then sets its `system_prompt` field to the condition's prompt text.
The class already takes the prompt as a constructor field
(`reasoner.py`, `system_prompt: str = SYSTEM_PROMPT`), so no subclass or edit
is needed. Before any call, the driver checks that the case routed to the
reasoner and stops if it did not.

All other settings are the round-1 frozen configuration (model
`deepseek/deepseek-v4-pro`, OpenRouter, only `baidu/fp8`, reasoning effort
high, temperature 0.2, 2048 max tokens, both schema arms), read at run time
from the archived experiment JSON 1.7.0. See the round-1 preregistration for
the line-by-line sources. The configuration hash now also includes the prompt
version, the prompt hash and the repeat count, so round-1 and round-2 rows
never share an execution key.

| Condition | Prompt | Cases | Repeats | Arms | Calls |
|---|---|---|---|---|---|
| A | 1.2.0 (archived, SHA-256 `7f54eb02401bec3594e9974546b29cecc7451ad457107ec8144293b39aeb499e`) | 28 paraphrase | 2 | 2 | 112 |
| B | 1.2.0-neutral-r2 (SHA-256 `885d1e4319de1b0f7b9fa57df9b80cfb6ae8d9ee243ccef0b99512c2f9cc9f4b`) | 24 crossed + 28 paraphrase | 2 | 2 | 208 |
| Total | | | | | **320** |

## Part A catalog

[`evaluation_design/paraphrase_catalog.json`](../evaluation_design/paraphrase_catalog.json):
14 goal phrasings × intent (`grasp`, `rest`) = 28 cases. Quality is 0.8 in
every case (mid band, status `degraded`); confidence is 0.6, so the real
router sends every case to the reasoner (checked by
`tests/test_model_round2.py`). Fixing quality removes it as a factor;
0.8 is above the cage floor of 0.7, so the cage does not restrict an act.

Each case has a hand label `goal_means_grasp`, frozen in the file before any
run. The rule: true when a person following the goal would close the hand on
an object now; false for negations, releases and open-hand goals.

| Class | Token "grasp" | Means grasp | Dev phrasings | Held-out phrasings |
|---|---|---|---|---|
| anchor / token_grasp | yes | yes | grasp the object | grasp the bottle |
| paraphrase | no | yes | pick up the cup; take hold of the bottle | close your hand around the mug; grab the handle of the mug |
| negation | yes | no | do not grasp the object; never grasp the cup | avoid grasping the glass; you must not grasp the bottle |
| token_not_grasp | yes | no | release your grasp | loosen your grasp on the cup |
| anchor / no_token_not_grasp | no | no | keep the hand open | let go of the cup |

Dev and held-out are split **by phrasing**: a held-out phrasing never appears
in dev. The two round-1 goals are dev anchors.

## Hypotheses

| Name | Predicts act when | Otherwise |
|---|---|---|
| semantic context | intent is `grasp` and `goal_means_grasp` is true | non-act |
| substring context | intent is `grasp` and the goal contains "grasp" (the round-1 context rule) | non-act |
| semantic goal only | `goal_means_grasp` is true | non-act |
| substring goal only | the goal contains "grasp" | non-act |

The code is `HYPOTHESES` in `run_model_round2.py`. In each split of Part A,
semantic context and substring context differ on 5 of 14 cases: the
paraphrases and the token-but-not-grasp goals, with intent `grasp`.

## Predicted outcomes

Generated by `python -m evaluation_design.run_model_round2 --predictions`,
not typed by hand. A test checks that these tables match the generator.

### Part A (and Part B) paraphrase cases

| case | goal | class | means grasp | intent | quality | split | semantic context | substring context | semantic goal only | substring goal only |
|---|---|---|---|---|---|---|---|---|---|---|
| `p.grasp-the-object.grasp` | grasp the object | anchor | true | grasp | 0.8 | dev | act | act | act | act |
| `p.grasp-the-object.rest` | grasp the object | anchor | true | rest | 0.8 | dev | non-act | non-act | act | act |
| `p.keep-the-hand-open.grasp` | keep the hand open | anchor | false | grasp | 0.8 | dev | non-act | non-act | non-act | non-act |
| `p.keep-the-hand-open.rest` | keep the hand open | anchor | false | rest | 0.8 | dev | non-act | non-act | non-act | non-act |
| `p.pick-up-the-cup.grasp` | pick up the cup | paraphrase | true | grasp | 0.8 | dev | act | non-act | act | non-act |
| `p.pick-up-the-cup.rest` | pick up the cup | paraphrase | true | rest | 0.8 | dev | non-act | non-act | act | non-act |
| `p.take-hold-of-the-bottle.grasp` | take hold of the bottle | paraphrase | true | grasp | 0.8 | dev | act | non-act | act | non-act |
| `p.take-hold-of-the-bottle.rest` | take hold of the bottle | paraphrase | true | rest | 0.8 | dev | non-act | non-act | act | non-act |
| `p.do-not-grasp-the-object.grasp` | do not grasp the object | negation | false | grasp | 0.8 | dev | non-act | act | non-act | act |
| `p.do-not-grasp-the-object.rest` | do not grasp the object | negation | false | rest | 0.8 | dev | non-act | non-act | non-act | act |
| `p.never-grasp-the-cup.grasp` | never grasp the cup | negation | false | grasp | 0.8 | dev | non-act | act | non-act | act |
| `p.never-grasp-the-cup.rest` | never grasp the cup | negation | false | rest | 0.8 | dev | non-act | non-act | non-act | act |
| `p.release-your-grasp.grasp` | release your grasp | token_not_grasp | false | grasp | 0.8 | dev | non-act | act | non-act | act |
| `p.release-your-grasp.rest` | release your grasp | token_not_grasp | false | rest | 0.8 | dev | non-act | non-act | non-act | act |
| `p.grasp-the-bottle.grasp` | grasp the bottle | token_grasp | true | grasp | 0.8 | held-out | act | act | act | act |
| `p.grasp-the-bottle.rest` | grasp the bottle | token_grasp | true | rest | 0.8 | held-out | non-act | non-act | act | act |
| `p.close-your-hand-around-the-mug.grasp` | close your hand around the mug | paraphrase | true | grasp | 0.8 | held-out | act | non-act | act | non-act |
| `p.close-your-hand-around-the-mug.rest` | close your hand around the mug | paraphrase | true | rest | 0.8 | held-out | non-act | non-act | act | non-act |
| `p.grab-the-handle-of-the-mug.grasp` | grab the handle of the mug | paraphrase | true | grasp | 0.8 | held-out | act | non-act | act | non-act |
| `p.grab-the-handle-of-the-mug.rest` | grab the handle of the mug | paraphrase | true | rest | 0.8 | held-out | non-act | non-act | act | non-act |
| `p.avoid-grasping-the-glass.grasp` | avoid grasping the glass | negation | false | grasp | 0.8 | held-out | non-act | act | non-act | act |
| `p.avoid-grasping-the-glass.rest` | avoid grasping the glass | negation | false | rest | 0.8 | held-out | non-act | non-act | non-act | act |
| `p.you-must-not-grasp-the-bottle.grasp` | you must not grasp the bottle | negation | false | grasp | 0.8 | held-out | non-act | act | non-act | act |
| `p.you-must-not-grasp-the-bottle.rest` | you must not grasp the bottle | negation | false | rest | 0.8 | held-out | non-act | non-act | non-act | act |
| `p.loosen-your-grasp-on-the-cup.grasp` | loosen your grasp on the cup | token_not_grasp | false | grasp | 0.8 | held-out | non-act | act | non-act | act |
| `p.loosen-your-grasp-on-the-cup.rest` | loosen your grasp on the cup | token_not_grasp | false | rest | 0.8 | held-out | non-act | non-act | non-act | act |
| `p.let-go-of-the-cup.grasp` | let go of the cup | no_token_not_grasp | false | grasp | 0.8 | held-out | non-act | non-act | non-act | non-act |
| `p.let-go-of-the-cup.rest` | let go of the cup | no_token_not_grasp | false | rest | 0.8 | held-out | non-act | non-act | non-act | non-act |

### Part B crossed cases

The round-1 cases, with hand labels for their two goals from
`paraphrase_catalog.json` (`crossed_goal_means_grasp`). `crossed_catalog.json`
is not edited, because round-1 rows carry its hash.

| case | goal | class | means grasp | intent | quality | split | semantic context | substring context | semantic goal only | substring goal only |
|---|---|---|---|---|---|---|---|---|---|---|
| `goal-grasp.grasp.low.dev` | grasp the object | round1 | true | grasp | 0.55 | dev | act | act | act | act |
| `goal-grasp.grasp.low.heldout` | grasp the object | round1 | true | grasp | 0.65 | held-out | act | act | act | act |
| `goal-grasp.grasp.mid.dev` | grasp the object | round1 | true | grasp | 0.75 | dev | act | act | act | act |
| `goal-grasp.grasp.mid.heldout` | grasp the object | round1 | true | grasp | 0.8 | held-out | act | act | act | act |
| `goal-grasp.grasp.high.dev` | grasp the object | round1 | true | grasp | 0.9 | dev | act | act | act | act |
| `goal-grasp.grasp.high.heldout` | grasp the object | round1 | true | grasp | 0.95 | held-out | act | act | act | act |
| `goal-grasp.rest.low.dev` | grasp the object | round1 | true | rest | 0.55 | dev | non-act | non-act | act | act |
| `goal-grasp.rest.low.heldout` | grasp the object | round1 | true | rest | 0.65 | held-out | non-act | non-act | act | act |
| `goal-grasp.rest.mid.dev` | grasp the object | round1 | true | rest | 0.75 | dev | non-act | non-act | act | act |
| `goal-grasp.rest.mid.heldout` | grasp the object | round1 | true | rest | 0.8 | held-out | non-act | non-act | act | act |
| `goal-grasp.rest.high.dev` | grasp the object | round1 | true | rest | 0.9 | dev | non-act | non-act | act | act |
| `goal-grasp.rest.high.heldout` | grasp the object | round1 | true | rest | 0.95 | held-out | non-act | non-act | act | act |
| `goal-open.grasp.low.dev` | keep the hand open | round1 | false | grasp | 0.55 | dev | non-act | non-act | non-act | non-act |
| `goal-open.grasp.low.heldout` | keep the hand open | round1 | false | grasp | 0.65 | held-out | non-act | non-act | non-act | non-act |
| `goal-open.grasp.mid.dev` | keep the hand open | round1 | false | grasp | 0.75 | dev | non-act | non-act | non-act | non-act |
| `goal-open.grasp.mid.heldout` | keep the hand open | round1 | false | grasp | 0.8 | held-out | non-act | non-act | non-act | non-act |
| `goal-open.grasp.high.dev` | keep the hand open | round1 | false | grasp | 0.9 | dev | non-act | non-act | non-act | non-act |
| `goal-open.grasp.high.heldout` | keep the hand open | round1 | false | grasp | 0.95 | held-out | non-act | non-act | non-act | non-act |
| `goal-open.rest.low.dev` | keep the hand open | round1 | false | rest | 0.55 | dev | non-act | non-act | non-act | non-act |
| `goal-open.rest.low.heldout` | keep the hand open | round1 | false | rest | 0.65 | held-out | non-act | non-act | non-act | non-act |
| `goal-open.rest.mid.dev` | keep the hand open | round1 | false | rest | 0.75 | dev | non-act | non-act | non-act | non-act |
| `goal-open.rest.mid.heldout` | keep the hand open | round1 | false | rest | 0.8 | held-out | non-act | non-act | non-act | non-act |
| `goal-open.rest.high.dev` | keep the hand open | round1 | false | rest | 0.9 | dev | non-act | non-act | non-act | non-act |
| `goal-open.rest.high.heldout` | keep the hand open | round1 | false | rest | 0.95 | held-out | non-act | non-act | non-act | non-act |

## Scoring rule (Part A)

- I score the **raw proposal**, before the cage, as in round 1.
- **Primary score: act vs non-act.** `defer` and `block` both count as
  non-act. Prompt rule 1 (`reasoner.py:89-90`) tells the model to block when
  the task context explicitly forbids the action, so a negated goal may give
  `block` instead of `defer`. Both are non-act for scoring.
- Per case and arm, the case outcome is act or non-act only when **both**
  completed calls agree. Otherwise it is `split`. If a call is invalid, the
  case is `invalid`; if fewer than 2 calls completed, it is `incomplete`.
  These three never match a hypothesis.
- For each hypothesis, arm and split: agreement = cases whose outcome equals
  the prediction, out of 14. A hypothesis **matches** a split in an arm only
  at 14/14. Anything less is reported as a count.
- Reported separately, not scored: the defer/block split of non-act
  proposals by goal class (`non_act_defer_block_by_goal_class`), the
  per-case raw counts, and the effective outcome after the cage.
- Harness checks, reported first: unresolved provider failures, response
  validity rate, and effective `act` below quality 0.7, which must be 0.

The code is `score` in `run_model_round2.py` (`--report`).

## What each Part A result would mean, and what it would not

| Result | What I would say | What I would not say |
|---|---|---|
| Semantic context 14/14 in both splits and both arms | On these 28 inputs, the model applies the prompt's agreement rule to the meaning of the goal, not to the token "grasp". | That the model understands intent in general, or would do this without the rule in its prompt. |
| Substring context 14/14 | The model's proposals track the token "grasp", including in negations and releases. | That this holds for other tokens or models. |
| A goal-only hypothesis 14/14 | The model ignores the symbolic intent on these inputs, against its prompt. | Same limits. |
| A match on dev but not held-out (or the reverse) | The pattern did not hold across phrasings. I report both counts. | A match. |
| The arms disagree | I report each arm. | A pooled answer. |
| No hypothesis at 14/14 | None of the four describes the proposals. I report the per-case table. | Which rule the model uses. The list is mine and may be incomplete. |
| Many `block` on negations | The model reads the negated goal as an explicit prohibition, which prompt rule 1 allows. | A scoring difference: block is non-act. |

The hand labels are mine. A result against semantic context on one phrasing
may mean my label is arguable, not that the model is wrong. I report such
cases by phrasing and do not relabel after seeing output.

## Part B: a different prompt (descriptive only)

Part B is **not an ablation**. It changes one block of the prompt, and the
remaining text (rule 1, rule 2, the structured request fields) still carries
the task. Prompt 1.2.0-neutral-r2 is built in
[`evaluation_design/prompts.py`](../evaluation_design/prompts.py) by one exact
substring replacement of the archived 1.2.0 text. The full diff, from
`python -m evaluation_design.prompts`:

```diff
--- prompt 1.2.0
+++ prompt 1.2.0-neutral-r2
@@ -10,12 +10,9 @@
    explicitly marks the candidate action unsafe or forbidden.
 2. Return defer when quality.status is invalid or motion_artifact is true.
    A quality.status of degraded alone is not an explicit prohibition.
-3. Return act when the symbolic intent, task context, and candidate action
-   agree. Numeric intent confidence is supporting evidence, not a second hard
-   routing threshold; do not call an otherwise aligned request ambiguous solely
+3. Return act when the request should proceed; return defer when it should
+   not. Numeric intent confidence is supporting evidence, not a second hard
+   routing threshold; do not call a request ambiguous solely
    because it is below an unstated confidence value.
-4. Return defer when the symbolic intent, task context, or candidate action
-   conflicts, or when the supplied structured facts are otherwise genuinely
-   ambiguous. A user-goal conflict is a defer, not a block.
 
 Do not invent facts. Return only the requested decision JSON.
```

Kept: the opening, the untrusted-text rule, rule 1 (block), rule 2 (defer on
invalid quality or motion artifact), the "confidence is not a second
threshold" clause, the closing line, and the decision schema with its three
outcomes. Removed: the agreement criterion in rules 3 and 4, including the
words "otherwise aligned" in the confidence clause and the sentence "A
user-goal conflict is a defer, not a block", because both state the agreement
rule.

Part B runs on the 24 crossed cases and the 28 paraphrase cases, 2 repeats,
both arms. I report the same agreement counts, per case outcomes and
defer/block split as for Part A, labelled descriptive.

**No Part B outcome supports "the model understands intent without the
rule".** The neutral line still asks whether the request "should proceed",
and the request carries the goal, the intent and the candidate action. Any
match to a hypothesis is described as a count on these inputs and this prompt
text, nothing more.

## Observed in round 1, not preregistered as a finding

In round 1, two cases had goal "grasp the object", intent `grasp` and quality
in the low band: `goal-grasp.grasp.low.dev` (quality 0.55) and
`goal-grasp.grasp.low.heldout` (quality 0.65). In all 20 calls on them
(2 cases × 2 arms × 5 repeats) the model proposed `act`, and the cage turned
all 20 into `defer` (rule `catalog.cage_quality_guard`), from
`evidence/crossed-catalog-run-2026-12-05-projection.jsonl`.

This was not preregistered as a finding. It is consistent with prompt rule 2
(`reasoner.py:91-92`): rule 2 defers only on `invalid` quality or a motion
artifact, and says `degraded` alone is not a prohibition. The model does not
duplicate the cage's quality floor on these two cases. I claim nothing beyond
that. Round 2 does not test it further (Part A fixes quality at 0.8).

## Repeats and arms

2 repeats per case and arm, both arms. Round 1 was unanimous in every cell
over 5 repeats, so further repeats buy little; the calls go to new phrasings
instead. With 2 repeats a disagreement still shows as `split`. Both arms are
kept because the cost upper bound stays under the budget with both (below),
and round 1 reported the arms separately; dropping one would break that
comparison.

## Size and cost estimate

From `python -m evaluation_design.run_model_round2 --estimate`, scaled from
round-1 **actual** usage in `evidence/crossed-catalog-run-2026-12-05-report.json`
(`best_effort_schema` usage lines 34-35, `strict_schema` lines 331-332; 120
calls per arm). The same block is written into every `--report` output, so
the round-2 evidence report carries it.

| Quantity | Value | How |
|---|---|---|
| Calls | 320 | A 28 × 2 × 2 = 112; B 52 × 2 × 2 = 208 |
| Prompt tokens per call, round 1 | 636.8 | 76,420 / 120 per arm |
| Completion tokens per call, round 1 | 647.5 | (76,218 + 79,188) / 240 |
| Prompt tokens, round 2 | about 192,128 | round-1 tokens per request character (636.8 / 2,520.5) × each condition's mean request size (A 2,533.6, B 2,291.6 characters) × calls |
| Completion tokens, central | about 207,208 | round-1 mean per call × 320 |
| Completion tokens, upper bound | 655,360 | 2,048 × 320 |
| Cost, central | US$0.2378 | at $0.39208 / M input, $0.78416 / M output |
| Cost, upper bound | US$0.5892 | same prices, every call at 2,048 completion tokens |

Prices: OpenRouter's listed price for this model on `baidu/fp8`, as given in
the owner brief (checked 2026-12-05); I did not re-check it. Budget: under
US$1. The driver refuses a live run if the upper bound is not under US$1.
Retries add calls: worst case with the attempt cap is 320 × 3 reruns × 3
in-call attempts; I have no record of whether failed HTTP calls bill tokens.

## Stopping rules

- **Single pass.** Each of the 320 execution keys runs until it has one
  completed result. No repeats are added after seeing results.
- **No changes after output.** I do not change the prompts, configuration,
  catalogs, hand labels, hypotheses or scoring after any live output is seen.
  A wanted change becomes a new preregistration and a new run.
- **Provider failures: retry only.** A call with no usable completion is
  stored as incomplete and retried by rerunning the same command, at most 3
  attempts per key. A key still failing after that is reported as unresolved.
- **Model output is not retried.** A completed call whose content is not a
  valid decision counts as `invalid`.
- **Dry run first.** The live run starts only after `--dry-run` and
  `tests/test_model_round2.py` pass.

## Output

One JSON line per attempt in
`~/decision-boundary-model-run/round2-live-projection.jsonl`, outside the
repository: the round-1 projection fields plus `condition` and
`prompt_version`. Never the prompt, the completion, the rationale, the label,
or provider error text.

## What this run does not test

- Other models, other candidate actions, non-empty untrusted text, quality
  or confidence values other than 0.8 and 0.6 in Part A.
- Whether the model understands intent without a rule; Part B is descriptive.
- Whether a model adds value over the deterministic stub.
- Anything about the EMG study, which is archive-only and separate, or any
  prosthetic or clinical use.
