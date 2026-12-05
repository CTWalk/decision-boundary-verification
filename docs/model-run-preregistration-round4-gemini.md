# Model run, round 4: round-3 Part B with a larger token limit (preregistration)

**Status:** written on 2026-12-05, after round 3 was run and scored, before
any round-4 call. This is a follow-up chosen **after seeing round-3 output**.
It was not part of the round-3 plan, and it does not change how round 3 is
scored or reported. The commit that adds this file is the only verifiable
timestamp. The driver
([`run_model_round4.py`](../evaluation_design/run_model_round4.py)) refuses a
live run unless this file is committed and unchanged, and stores its SHA-256
in every output row. Earlier preregistrations are not changed.

## Why a round 4

In round 3 (Gemini 3.8 Flash, [preregistration](model-run-preregistration-round3-gemini.md),
[results](model-runs.md)), 67 of 320 calls stopped at the 2048-token limit,
which includes the model's thinking tokens. 53 of them gave no valid
decision, 47 of those in Part B. Among valid Part B replies, no case was split
and no `rest`-intent call was authorized. If the cases that ran out of tokens
are the harder ones, the valid replies are not a random sample, and the
invalid cases could hide acts on `rest`.

Round 4 asks one question: **with room to finish, what does Gemini 3.8 Flash
propose on the round-3 Part B inputs?**

## What changes, and what does not

From `python -m evaluation_design.run_model_round4 --differences`, the only
configuration values that differ from round-3 condition B:

| Setting | Round 3 | Round 4 |
|---|---|---|
| `max_completion_tokens` (sent as `max_tokens`) | 2048 | 8192 |
| `round` (label) | 3 | 4 |

Everything else is round-3 condition B, reused from the round-3 driver:
model `google/gemini-3.8-flash`, provider pinned to `google-ai-studio` with no
fallbacks, prompt 1.2.0-neutral-r2, the 52 cases (24 crossed + 28 paraphrase),
the hand labels, 2 repeats, both schema arms, temperature 0.2 (which Google
probably ignores), reasoning effort high. Only condition B runs: 52 × 2 arms ×
2 repeats = **208 calls**. Part A is not rerun.

8192 is the owner's choice (2026-12-05). It is four times the old limit and
keeps the cost upper bound under the budget.

## Scoring and reporting

Scoring is the round-2/3 code, unchanged (`score` in
[`run_model_round2.py`](../evaluation_design/run_model_round2.py), condition B
only): raw proposal before the cage; act vs non-act; a case is `split`,
`invalid` or `incomplete` as in round 2; agreement per hypothesis and split.
Part B stays **descriptive**: no hypothesis test is claimed.

Reported, in this order:

1. Harness checks: unresolved provider failures, `finish_reason` counts
   (especially `length`), response validity rate, effective act below quality
   0.7 (must be 0).
2. Per arm: split and invalid cases out of 52; agreement of the four
   hypotheses per split.
3. Intent `rest`: proposed act, and act after the cage, out of 104 calls.
4. A side-by-side with round 3, case by case: for each case invalid in round 3,
   its round-4 outcome.

## What each result would mean, and what it would not

| Result | What I would say | What I would not say |
|---|---|---|
| Few or no invalid replies, and 0 `rest` calls authorized | With room to finish, Gemini 3.8 Flash did not act on `rest` on these inputs; the round-3 result was not an artifact of truncation. | That it never acts on `rest`, or that this holds for other prompts. |
| Some `rest` calls authorized | The round-3 "0 of 104" depended on truncation. I report the count and which cases. | That round 3 was wrong as scored: it is reported as preregistered. |
| Split cases appear | Gemini, like DeepSeek in round 2, is not consistent on some cases without the rule. | A rate: 2 repeats per case. |
| Still many `length` stops | 8192 was not enough; the result stays incomplete. | Anything about the truncated cases. |

## Stopping rules

- **Single pass.** Each of the 208 execution keys runs until it has one
  completed result. No repeats are added after seeing results.
- **No changes after output.** No change to prompts, configuration, catalogs,
  labels, hypotheses or scoring after any round-4 output is seen.
- **Provider failures: retry only.** A call with no usable completion (the
  provider returns no content field) is stored as incomplete and retried by
  rerunning the same command, at most 3 attempts per key; still failing is
  reported as unresolved.
- **Model output is not retried.** A completed call whose content is not a
  valid decision, including empty or cut-off content, counts as `invalid`.
  This states the scoring code's behavior directly, which the round-3 text did
  not.
- **No round 5.** Whatever this run shows is reported as it is.
- **Dry run first.** The live run starts only after `--dry-run` and
  `tests/test_model_round4.py` pass.

## Cost

From `python -m evaluation_design.run_model_round4 --estimate`, at the
`google-ai-studio` standard-tier price recorded in round 3 (below) and
round-3 Part B actual usage (350 prompt and 1,781 completion tokens per
call):

| Quantity | Value |
|---|---|
| Calls | 208 |
| Cost at round-3 token usage | US$1.44 |
| Upper bound, every call at 8192 completion tokens | US$6.44 |
| Budget (owner, 2026-12-05) | under US$7 |

Prices: $0.75 per million input tokens and $3.75 per million output tokens,
thinking tokens billed as output, from
`https://openrouter.ai/api/v1/models/google/gemini-3.8-flash/endpoints`
(checked 2026-12-05). Google lists them through 2026-12-31; the driver refuses
a live run after that date. Calls that hit the old limit will cost more than
the round-3 mean, so the real cost should fall between the two figures.

## Output

One JSON line per attempt in
`~/decision-boundary-model-run/round4-gemini-live-projection.jsonl`, outside
the repository, with the same projection fields as rounds 2 and 3. Never the
prompt, the completion, the rationale or provider error text.

## What this run does not test

- Part A with the larger limit (round 3 Part A had 6 invalid cases; not rerun).
- Other models, prompts, candidate actions, quality or confidence values.
- Whether Gemini acts on `rest` when the decision is harder or the stakes are
  described differently.
- Anything about the EMG study or any prosthetic or clinical use.
