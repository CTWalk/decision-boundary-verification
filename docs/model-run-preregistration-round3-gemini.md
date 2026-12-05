# Model run, round 3: the round-2 design with Gemini 3.8 Flash (preregistration)

**Status:** written on 2026-12-05, before any round-3 call. No model has been
run on these inputs in round 3. The commit that adds this file is the only
verifiable timestamp. The driver refuses a live run unless this file is
committed and unchanged, contains no open owner-decision marker, the cost
upper bound is under the budget, and the recorded prices are still current
(`live_refusal` in
[`run_model_round3.py`](../evaluation_design/run_model_round3.py)). It stores
this file's SHA-256 in every output row. The
[round-2 preregistration](model-run-preregistration-round2.md) and the
[round-1 preregistration](model-run-preregistration.md) are not changed.

## Why a round 3

Round 2 ran DeepSeek V4 Pro (`evidence/round2-run-2026-12-05-report.json`).
Under prompt 1.2.0 (Part A), semantic context matched 14/14 on dev and 14/14
on held-out phrasings in both schema arms. Under the neutral prompt (Part B,
descriptive), no hypothesis matched, and 15 (best-effort arm) and 19 (strict
arm) of the 52 cases were split between the two calls.

Round 3 asks whether those results are specific to one model. It repeats the
round-2 design exactly, with one other model, `google/gemini-3.8-flash`, from
a different developer. A difference between the rounds can come from the
model or from the provider path (next sections), not from the inputs, prompts
or scoring, which are the same files and code. Two models are still two
models: agreement between them does not show that the result holds for models
in general.

The round-2 outcome is known while writing this file. The hypotheses, hand
labels, catalogs, prompts and scoring are not adjusted to it: they are read
from the same files and the same code as round 2.

## How each case runs

As in round 2: each case goes through the real `ReferenceLoop` with the
catalog adapter, the real router and the real cage; the reasoner is the
archived `OpenAICompatibleReasoner`, built by the round-2 builder
(`build_reasoner` in `run_model_round2.py`) with the condition's prompt text.
The round-3 driver passes a configuration that is the round-2 configuration
with two values replaced (`condition_config` in `run_model_round3.py`) to the
round-2 run loop (`run` in `run_model_round2.py`, which now takes that
configuration as an optional argument; with no argument it is unchanged).

| Condition | Prompt | Cases | Repeats | Arms | Calls |
|---|---|---|---|---|---|
| A | 1.2.0 (archived, SHA-256 `7f54eb02401bec3594e9974546b29cecc7451ad457107ec8144293b39aeb499e`) | 28 paraphrase | 2 | 2 | 112 |
| B | 1.2.0-neutral-r2 (SHA-256 `885d1e4319de1b0f7b9fa57df9b80cfb6ae8d9ee243ccef0b99512c2f9cc9f4b`) | 24 crossed + 28 paraphrase | 2 | 2 | 208 |
| Total | | | | | **320** |

## What differs from round 2 and why

`python -m evaluation_design.run_model_round3 --differences` prints every
configuration value that differs; `tests/test_model_round3.py` pins the list
to exactly these three keys:

| Key | Round 2 | Round 3 | Why |
|---|---|---|---|
| `model` | `deepseek/deepseek-v4-pro` | `google/gemini-3.8-flash` | The question of this round (owner decision 2026-12-05). |
| `request_options.provider.only` | `["baidu/fp8"]` | `["google-ai-studio"]` | Pin one provider, as rounds 1 and 2 did. `require_parameters: true` and `allow_fallbacks: false` are kept. |
| `round` | 2 | 3 | Keeps round-2 and round-3 execution keys apart. |

Also different, outside the configuration hash: the price (below).

The request body is otherwise byte-for-byte the round-2 body with the model
name changed: same prompts, `temperature` 0.2, `max_tokens` 2048,
`reasoning: {effort: high, exclude: true}`, `response_format` json_schema with
`strict: false` (best-effort arm) or `strict: true` (strict arm), and the same
archived decision schema.

### Endpoint facts (checked 2026-12-05)

From `https://openrouter.ai/api/v1/models/google/gemini-3.8-flash/endpoints`
(public, no key):

- Six endpoints serve the model: Google AI Studio and Google Vertex, each in a
  standard, a `flex` and a `priority` tier. The pinned endpoint is the
  standard Google AI Studio one: tag `google-ai-studio`, `service_tier` null,
  input US$0.75 and output US$3.75 per million tokens (reasoning tokens at the
  output price), `max_completion_tokens` 65,536. Its supported parameters
  include `temperature`, `max_tokens`, `reasoning`, `reasoning_effort`,
  `response_format` and `structured_outputs`.
- The standard Vertex endpoint does not list `temperature`, so with
  `require_parameters` it could not serve this request anyway.
- OpenRouter's provider-routing docs
  (https://openrouter.ai/docs/features/provider-routing): a base slug in
  `only` matches all of that provider's endpoints, but "A base slug does not by
  itself opt into a service tier endpoint", so `google-ai-studio` should not
  route to the `flex` or `priority` endpoints. Not verified by a call.
- From `https://openrouter.ai/api/v1/models`: reasoning is `mandatory` for
  this model, supported efforts `high`, `medium`, `low`, default `medium`.

### Request options whose effect may differ

These are sent exactly as in round 2. What the provider does with them may
differ; each point is a documented property, not an observed one.

1. **Temperature 0.2.** OpenRouter lists it as supported on the pinned
   endpoint. Google's Gemini 3.8 Flash page says to "Remove deprecated
   sampling parameters (`temperature`, `top_p`, `top_k`)"
   (https://aistudio.google.com/docs/whats-new-gemini-3.8), and its Gemini 3.6
   page says they "are deprecated and ignored"
   (https://aistudio.google.com/docs/whats-new-gemini-3.6). So 0.2 is probably
   accepted and not applied. Whether the provider applies it cannot be checked
   without a call.
2. **Reasoning effort high.** OpenRouter maps `reasoning.effort` for Gemini 3
   models "directly to Google's `thinkingLevel` values"
   (https://openrouter.ai/docs/use-cases/reasoning-tokens); `high` is a
   supported level for this model (https://aistudio.google.com/docs/thinking).
   The number of thinking tokens is set by Google, not by a budget.
3. **Max tokens 2048 includes thinking.** Google: `max_output_tokens` "sets the
   maximum number of tokens a response can generate, including thought
   tokens"; if the limit is hit during reasoning the response may be truncated
   or empty, and thinking tokens are still billed
   (https://aistudio.google.com/docs/thinking). Round 2 had the same structure
   with DeepSeek. A call that returns no decision content is a provider
   failure (`provider_protocol`), retried by rerunning, at most 3 attempts per
   key, as in round 2.
4. **Schema keywords.** Google's structured-output page says `minLength` (used
   twice in the decision schema) is not enforced: the API "automatically
   strips and ignores them"; `minimum`, `maximum`, `enum`, `anyOf` and `null`
   are supported (https://aistudio.google.com/docs/structured-output). How
   OpenRouter passes `strict: false` versus `strict: true` to Google is not
   documented on the OpenRouter structured-outputs page; the two arms may
   reach Google as the same request. The arms are still reported separately.
   An empty `domain_label` or `rationale` is scored by the archived validator,
   as in round 2.

**Owner confirmed (O1, 2026-12-05):** the owner chose temperature 0.2 and `max_tokens` 2048
before points 1 and 3 were found, and kept both after them, knowing that
temperature is probably ignored and that thinking at effort high counts
inside the 2048. Keeping the round-2 values leaves the model and provider as
the only intended differences. Truncated replies are handled by the retry
rule below and reported.

## Sections copied from round 2

The sections from "Part A catalog" to "Observed in round 1" are copied
verbatim from the round-2 preregistration; a test checks that they match.
The code they name (`run_model_round2.py`) is the code round 3 calls.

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

As in round 2: 2 repeats per case and arm, both arms. The arms are reported
separately and not pooled, and rounds are not pooled.

## Size and cost estimate

From `python -m evaluation_design.run_model_round3 --estimate`, using
round-2 **actual** usage (`evidence/round2-run-2026-12-05-report.json`,
`conditions.*.arms.*.usage`, 320 completed calls) and the pinned endpoint's
listed price. The same block is written into every `--report` output.

| Quantity | Value | How |
|---|---|---|
| Calls | 320 | A 28 × 2 × 2 = 112; B 52 × 2 × 2 = 208 |
| Prompt tokens per call, round 2 | 607.6 | 194,432 / 320 |
| Completion tokens per call, round 2 | 783.3 | 250,641 / 320 |
| Prompt tokens, round 3 | about 194,432 | round-2 tokens per call × 320 |
| Completion tokens, central | about 250,641 | round-2 tokens per call × 320 |
| Completion tokens, upper bound | 655,360 | 2,048 × 320 |
| Cost, central | US$1.0857 | at $0.75 / M input, $3.75 / M output |
| Cost, upper bound | US$2.6034 | same prices, every call at 2,048 completion tokens |

The tokenizers differ, so round-2 token counts are a guide, not a forecast;
the upper bound depends only on the prompt estimate, and doubling the prompt
tokens would add US$0.15.

**Budget:** under US$5 (owner decision 2026-12-05). The driver refuses a live
run if the upper bound is not under US$5. Retries add calls: worst case with
the attempt cap is 320 × 3 reruns × 3 in-call attempts; as in round 2, I have
no record of whether failed HTTP calls bill tokens.

**Price date.** Google lists these standard-tier prices "through December 31,
2026"; from 2027-01-01 input is US$1.50 and output US$7.50 per million
(https://aistudio.google.com/docs/whats-new-gemini-3.8), which would put the
upper bound at about US$5.21, over the budget. The driver refuses a live run
after 2026-12-31.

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
- **Dry run first.** The live run starts only after `--dry-run`,
  `tests/test_model_round3.py` and `tests/test_model_round2.py` pass.

## Output

One JSON line per attempt in
`~/decision-boundary-model-run/round3-gemini-live-projection.jsonl`, outside
the repository: the round-2 projection fields, unchanged. The model is
identified by the configuration hash in each row. Never the prompt, the
completion, the rationale, the label, or provider error text.

## What this run does not test

- Whether the round-2 results hold for models in general: this adds one
  model, not a sample of models.
- Gemini 3.8 Flash at its own default settings (effort `medium`, default
  sampling), with a larger output limit, on other endpoints or tiers, or
  through Google's API directly.
- Whether temperature 0.2 was applied (see "Request options whose effect may
  differ").
- Other candidate actions, non-empty untrusted text, quality or confidence
  values other than 0.8 and 0.6 in Part A.
- Whether the model understands intent without a rule; Part B is descriptive.
- Whether a model adds value over the deterministic stub.
- Anything about the EMG study, which is archive-only and separate, or any
  prosthetic or clinical use.
