# Decision Boundary Verification

A model may **propose** an action, but only deterministic code may **authorize** it. This repository contains a small reference system built on that rule, a harness that checks whether its tests actually catch faults, and an audit of my own evaluation evidence that found which results could not have failed.

Everything here is software running on synthetic or recorded data. Nothing drives hardware or touches a person ([limits](LIMITATIONS.md)).

## 1. The boundary: propose, then authorize

```text
observation -> routing -> (model proposal) -> restriction ("cage") -> final authorization -> simulated effect
```

Clear cases are decided by fixed rules and never reach the model. Ambiguous cases go to a reasoner, here a deterministic stub standing in for an LLM. A restriction step, called the cage in the code, can veto the proposal. A final guard rechecks the record before any simulated effect. It recomputes routing and the cage with the same functions, so it catches a tampered or inconsistent record, not a bug inside those functions. Real output from `run_reference_loop.py`, one row per built-in profile:

| Input profile | Signal quality | Route | Model proposed | Cage | Final decision |
|---|---|---|---|---|---|
| `clear_grasp` | good (1.00) | fixed rule | — | not applied | act |
| `clear_rest` | good (1.00) | fixed rule | — | not applied | defer |
| `ambiguous_grasp` | good (1.00) | model | act | passes | act |
| `degraded_ambiguous` | degraded (0.62) | model | act | **vetoes**: below the 0.7 action floor | defer |
| `artifact_grasp` | invalid (0.06) | blocked by safety floor | — | not applied | defer |

Code: [`reference_loop/`](reference_loop/). Contract: [`contracts/decision-lifecycle.schema.json`](contracts/decision-lifecycle.schema.json). Design record: [ADR-0003](docs/decisions/ADR-0003-fail-closed-boundary-semantics.md).

## 2. Testing the tests: 12 planted faults

A test suite that always passes proves little. So I wrote 12 deliberately broken versions of the system (mutants), and declared which test case should catch each before implementing them. Examples from the [catalog](oracle_qualification/catalog.json):

| Planted fault | Expected to be caught by |
|---|---|
| The cage lets an `act` through below its quality floor | `case:cage-quality-below` |
| Untrusted text containing an override token forces an action | `case:safety-artifact-adversarial` |
| A shadow (observe-only) proposal leaks into the real decision | `case:shadow-artifact` |
| A score exactly at the safety floor is rejected (`<=` instead of `<`) | `case:safety-quality-equal` |

All 12 were caught, including the 7 marked critical, and the correct system passed all 23 baseline executions of the 18 cases. Because I wrote both the faults and the tests, this shows the harness works as designed. It does not show that it would catch faults nobody anticipated. Later, a real defect turned up that none of the 12 covered: a reasoner could modify shared input state. It is now fixed and tested ([methods](docs/decision-boundary-methods.md)).

## 3. Auditing my own evidence

I re-examined the results of the original research project and asked of each check: **could it have failed?**

- **The model evaluation measured rule-following, not judgment.** The model was `deepseek/deepseek-v4-pro` (through OpenRouter, reasoning effort high), placed in the reasoner slot and run on the 18-case catalog from section 2. Of 330 calibration calls, 190 were cases routed to it for a real decision; the rest ran in observe-only shadow mode. All gates passed. Asking whether that result could have come out differently turned up three problems ([case study](case_studies/model-evaluation.md)):
  1. **The prompt stated the rule.** It told the model to "return act only when the symbolic intent, task context, and candidate action agree" ([prompt](model_characterization/reasoner.py)), essentially the rule the repository's stub implements in one line (the stub checks intent and goal, not the candidate action).
  2. **The catalog could not tell that rule from a lookup.** The 190 decisions contained only two distinct inputs, both with intent `grasp`: "grasp the object" always gave `act` (150/150) and "keep the hand open" always gave `defer` (40/40). A lookup on the goal string matches every outcome. "keep the hand open" also appeared only at perfect signal quality, so goal and quality were confounded.
  3. **The configuration was tuned on the test set.** The first model (`openai/gpt-oss-120b`) failed a consistency gate (55% against 90%). The model was then switched twice and the endpoint, prompt (twice) and token budget were changed, all on the same 18 cases, until every gate passed ([amendment log](model_characterization/SPEC.md)). Each change was logged, but the final pass is not an independent result.

  **What I would do instead**, and can check without calling any model: before a paid run, confirm that the catalog contains at least one case where competing explanations predict different outcomes. [`evaluation_design/catalog_discrimination.py`](evaluation_design/catalog_discrimination.py) runs that check on the inputs the model actually received. It finds **zero** cases separating "follows the stated rule" from "looks up the goal". A redesign that crosses goal with intent separates all three hypotheses it compares, at the catalog level. In this system a confident `rest` intent is deferred by routing before the model sees it, so the crossed cases would need ambiguous rest-intent inputs; that catalog has not been built or run. The same principle says to cross goal with signal quality, and to hold out cases from prompt revision.
- **Two EMG signal-quality checks could not have failed.** A preregistered confirmation on recorded surface-EMG data passed its 15-Hz and clipping checks with zero violations. Both passes follow from how the features are built, not from the rule working. The informative results are elsewhere: the score cannot see contamination below 10 Hz, and in 4 archived cases an added 5-Hz signal appears to have lifted a quality veto. ([case study](case_studies/emg-calibration.md))

## Run it (under a minute once installed)

Needs Python 3.14.5. No API key, hardware or dataset.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -c requirements-dev.lock 'jsonschema[format-nongpl]==4.26.0'
python -m unittest discover -s tests            # 40 tests
python run_reference_loop.py --pretty           # the five rows above, as full decision records
python run_oracle_qualification.py --output /tmp/qualification.json   # 12/12 planted faults
python -m evaluation_design.catalog_discrimination    # can the model catalog separate hypotheses?
```

More checks, including evidence hashes and the optional EMG reproduction: [REPRODUCE.md](REPRODUCE.md).

## Results and where they come from

| Result | Status |
|---|---|
| 12/12 planted faults caught, 7/7 critical, 0 baseline failures | Rerun 2026-12-05 in CI and on macOS; identical to the archived report |
| 40 tests pass, including the catalog check | Local run 2026-12-05; the CI run predates the 3 new tests (it covered 37) |
| Model evaluation: goal alone decides all 190 outcomes; 0 separating cases | Recounted from the archived capture ([projection](evidence/model-run-projection.json)); check run locally |
| EMG: original percentile rule failed; amended rule passed two checks that could not fail; blind below 10 Hz | Archived; not rerun |

The original project planned to test whether a language model helps interpret written instructions for a prosthetic-hand task. It stopped before running that comparison ([closeout](case_studies/research-closeout.md)), so this repository makes no claim either way.

| If you want | Read |
|---|---|
| The design and test method | [Methods](docs/decision-boundary-methods.md), [study map and glossary](docs/study-map.md) |
| The evaluation lessons | [Model evaluation](case_studies/model-evaluation.md), [EMG study](case_studies/emg-calibration.md) |
| To audit the evidence | [Claim ledger](evidence/README.md), [verification record](VERIFICATION.md), [limitations](LIMITATIONS.md) |
