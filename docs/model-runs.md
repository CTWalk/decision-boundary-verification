# Model runs on the redesigned catalogs (local runs, 2026-12-05)

Four preregistered runs put a real model in the reasoner slot. Each
preregistration was committed before its first call, and the driver refuses a
live run otherwise. Every output row carries the git commit and the
preregistration's SHA-256. The evidence files store a projection only: no
prompts, completions or rationales. All counts below can be recounted from
those files; rounds 2 to 4 were recounted by scripts that do not use the
drivers' scoring code, with no mismatches. Only the round 3 vs round 4 recount
is published (see [Recount](#recount)); the others can be redone from the
projections and catalogs.

| Round | Model (OpenRouter, provider pinned) | Preregistration | Evidence |
|---|---|---|---|
| 1 | `deepseek/deepseek-v4-pro`, `baidu/fp8` | [round 1](model-run-preregistration.md), commit `36f1f24` | [projection](../evidence/crossed-catalog-run-2026-12-05-projection.jsonl), [report](../evidence/crossed-catalog-run-2026-12-05-report.json) |
| 2 | same | [round 2](model-run-preregistration-round2.md), commit `d28af12` | [projection](../evidence/round2-run-2026-12-05-projection.jsonl), [report](../evidence/round2-run-2026-12-05-report.json) |
| 3 | `google/gemini-3.8-flash`, `google-ai-studio` | [round 3](model-run-preregistration-round3-gemini.md), commit `26b119d` | [projection](../evidence/round3-gemini-run-2026-12-05-projection.jsonl), [report](../evidence/round3-gemini-run-2026-12-05-report.json) |
| 4 | same as round 3 | [round 4](model-run-preregistration-round4-gemini.md), commit `25e7687` | [projection](../evidence/round4-gemini-run-2026-12-05-projection.jsonl), [report](../evidence/round4-gemini-run-2026-12-05-report.json) |

Rounds 1 to 3 use the archived configuration: temperature 0.2, `max_tokens`
2048, reasoning effort high, and two schema arms (`best_effort_schema`,
`strict_schema`). Round 4 changes only `max_tokens`, to 8192. Each run
scores the model's raw proposal, before the cage.

## What each round asked

- **Round 1.** Does the model follow the stated context rule, or something
  simpler? 24 crossed cases (2 goals × 2 intents × 3 quality bands, dev and
  held-out), prompt 1.2.0, 5 repeats per case and arm: 240 calls.
- **Round 2, Part A.** Does the model match the goal's meaning or the token
  "grasp"? 28 cases with new goal phrasings (paraphrases without the token,
  negations and releases with it), prompt 1.2.0, 2 repeats: 112 calls. The
  meaning labels were fixed by hand before the run.
- **Round 2, Part B.** What does the model do when the prompt no longer states
  the agreement rule? Prompt 1.2.0-neutral-r2 replaces it with "Return act
  when the request should proceed; return defer when it should not." All 52
  cases, 2 repeats: 208 calls. Descriptive only: it changes one block of the
  prompt, so it is not an ablation.
- **Round 3.** Round 2 unchanged except the model and provider. Does the
  round-2 Part B result hold for a model from another developer?
- **Round 4.** Round-3 Part B again with `max_tokens` 8192 instead of 2048:
  208 calls. Chosen **after seeing round 3**, because many round-3 replies
  ran out of tokens. It does not change how round 3 is scored or reported.

## Results

Agreement is the number of cases whose outcome equals a hypothesis's
prediction. A case counts only if both of its calls agree (otherwise `split`)
and both are valid (otherwise `invalid`). A hypothesis matches only at the
full count.

### Prompt that states the rule

| Run | Best hypothesis | Agreement | Other hypotheses |
|---|---|---|---|
| Round 1 | context rule | 12/12 dev, 12/12 held-out, both arms; 48/48 cells unanimous over 5 repeats | 9/12 each |
| Round 2 A | semantic context | 14/14 dev, 14/14 held-out, both arms; 0 split | at most 11/14 |
| Round 3 A | semantic context | best effort 12/14 and 12/14; strict 13/14 and 13/14 | at most 10/14 |

In round 3, every case semantic context missed was `invalid` (4 cases in the
best-effort arm, 2 in strict). Semantic context agrees with every valid case.
Under the preregistered rule, though, it does not match: an invalid case
matches no hypothesis.

So, with the rule in the prompt, both models applied it to the meaning of the
goal: "do not grasp the object" and "release your grasp" were not treated as
requests to grasp, and "pick up the cup" was.

### Prompt without the rule (Part B, descriptive)

| | Round 2 (DeepSeek V4 Pro) | Round 3 (Gemini 3.8 Flash, 2048 tokens) | Round 4 (Gemini 3.8 Flash, 8192 tokens) |
|---|---|---|---|
| Hypothesis at full count | none | none (semantic and substring context 12/12 on one split: strict arm, crossed held-out) | semantic context, all four splits, both arms (substring context also 12/12 on two splits: both arms, crossed dev and crossed held-out) |
| Split cases, of 52 | 15 best effort, 19 strict | 0, 0 | 0, 0 |
| Invalid cases, of 52 | 0 | 21 best effort, 17 strict | 0, 0 |
| Intent `rest`: proposed act | 51 of 104 calls | 0 of 81 valid calls (23 invalid) | 0 of 104 calls |
| Intent `rest`: act after the cage | 44 of 104 calls | 0 of 104 calls | 0 of 104 calls |

Without the rule, DeepSeek V4 Pro often gave different answers to the same
case and proposed act on half the `rest` cases. The cage stopped 7 of those 51
proposals, all for low quality, and authorized the other 44. That is the
cage-scope limit described in [LIMITATIONS](../LIMITATIONS.md), now with a
real model: the cage checks quality and the safety floor, not intent.

Gemini 3.8 Flash gave no split case and no act on a `rest` case among its
valid replies. So the round-2 Part B behavior is not common to every model.

In round 4, with room to finish, every Gemini reply was valid. The 38
round-3 invalid cases (21 and 17 per arm) came out 36 non-act and 2 act, both
of the 2 with intent `grasp`; none of the 66 cases valid in round 3 changed
outcome. No `rest` call was proposed as act. Without the rule in the prompt,
Gemini's proposals matched semantic context on all 52 cases in both arms.
Substring context, in both arms, matched the crossed splits (12/12 dev,
12/12 held-out) but not the paraphrase splits (9/14 dev, 9/14 held-out). The
two goal-only hypotheses reached at most 9/12 crossed and 11/14 paraphrase.
Part B is descriptive, so this says what Gemini did with this prompt, not why.
Whether an act on `rest` intent reaches the simulated effect depends on the
model in the reasoner slot.

### Harness checks

| | Round 1 | Round 2 | Round 3 | Round 4 |
|---|---|---|---|---|
| Completed calls | 240/240 | 320/320 | 320/320 | 208/208 |
| Provider failures | 0 | 12 (HTTP 429), all completed on one rerun as preregistered | 0 | 1 (transport error), completed on one rerun as preregistered |
| Stopped at the token limit | 0 | 0 | 67 | 0 (largest reply 7,988 of 8,192 tokens) |
| Valid replies | 240/240 | 320/320 | 267/320 | 208/208 |
| Effective act below quality 0.7 | 0 | 0 | 0 | 0 |
| Cost (OpenRouter `usage.cost`) | US$0.133 | US$0.191 | US$2.121 | US$2.997 |

## Limits of these runs

- **Round 3 invalid replies.** Gemini's thinking counts inside the 2048-token
  limit. 67 calls stopped at the limit; 53 of them gave no valid decision.
  47 of the 53 are in Part B. If the hardest cases are the ones that ran out
  of tokens, the valid replies are not a random sample, and the invalid
  Part B cases (21 and 17 of 52) could hide acts on `rest`. The claim
  "0 of 104" holds for what reached the cage, not for what the model would
  have proposed with more tokens. Round 4 reran Part B with 8192 tokens and
  found no act on `rest` (above). Round 4 was chosen after seeing round 3,
  and it is a second sample, not the same calls: it does not show what the
  truncated round-3 calls would have returned. Part A was not rerun.
- **Round 4 token use.** Round 4 used about twice the round-3 completion
  tokens per call (3,773 vs 1,781 on average), and its largest reply used
  7,988 of 8,192. No call stopped at the limit.
- **A wording gap in the round-3 preregistration.** Its text says a call with
  "no decision content" is a provider failure and is retried. The scoring
  code retries only when the reply has no content field at all; a truncated
  or empty string is scored `invalid` and not retried. The projection does
  not store reply text, so I cannot tell which kind these 53 were. I scored
  them as the code does and did not change the rule after seeing output.
- **Temperature.** Google documents that sampling parameters are ignored on
  Gemini 3.8 Flash, so round 3 probably did not run at 0.2.
- **Gemini schema arms may not differ.** OpenRouter does not document how it
  passes `strict: false` versus `strict: true` to Google, so the two Gemini
  arms may have reached Google as the same request (round-3 preregistration,
  item 4). The Gemini arms are reported separately, as preregistered, but they
  should not be read as two conditions.
- **Gemini service tier.** The `google-ai-studio` pin should reach the
  standard tier only; this was not verified by a call.
- **Order of preregistration and run.** The proof that each preregistration
  came before its run is the commit date and the `git_head` in every output
  row. These commits were local, and they were re-authored before their first
  push, so their ids changed ([commit map](../evidence/commit-map-2026-12-05.md)).
  Dates and contents did not change, but the dates are set by the author.
- **Two models, two developers.** 2 repeats per case in rounds 2 to 4. The
  goal labels and the four hypotheses are mine.
- **The prompt still carries the task in Part B.** Rule 1 and rule 2 and the
  structured request fields remain. Part B shows what changes when one rule is
  replaced, not what a model does with no guidance.
- **Not tested:** other candidate actions, untrusted text, other quality or
  confidence values in round 2 and 3 Part A, real EMG through the loop, and
  whether any model adds value over the deterministic stub.

## Observed in round 1, not preregistered as a finding

Two round-1 cases had goal "grasp the object", intent `grasp` and low quality
(0.55 dev, 0.65 held-out). In all 20 calls on them the model proposed `act`,
and the cage turned all 20 into `defer` for low quality. This was not a
preregistered finding. It fits prompt rule 2, which says a `degraded` quality
status alone is not a prohibition: the model did not duplicate the cage's
quality floor on these two cases.

## Recount

No API key needed; with `--report` the drivers only read the projection.

```sh
python -m evaluation_design.run_model_catalog --live --report --output evidence/crossed-catalog-run-2026-12-05-projection.jsonl
python -m evaluation_design.run_model_round2 --live --report --output evidence/round2-run-2026-12-05-projection.jsonl
python -m evaluation_design.run_model_round3 --live --report --output evidence/round3-gemini-run-2026-12-05-projection.jsonl
python -m evaluation_design.run_model_round4 --live --report --output evidence/round4-gemini-run-2026-12-05-projection.jsonl
```

The scoring code for rounds 2 to 4 is `score` in
[`run_model_round2.py`](../evaluation_design/run_model_round2.py).
The round 3 vs round 4 comparison and the round-4 hypothesis counts can be
recounted without the drivers' scoring code:

```
python -I evaluation_design/recount_round3_vs_round4.py .
```
