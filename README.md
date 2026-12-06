# Could This Check Have Failed? Testing an LLM-in-the-loop decision system

**Research question.** When a verification or evaluation check passes, could it have failed? A check that cannot fail tells you nothing about the system it checks. I ask this of every check in a small LLM-in-the-loop decision system: a model may propose an action, and only deterministic code may authorize it.

Several could not. The clearest case is the model evaluation: it passed every gate on inputs where the goal string alone predicts every outcome. A catalog built to separate the competing explanations then exposed an intent gap in the authorization layer that the evaluation had never exercised.

## Findings (local run, 2026-12-05)

1. **A passing model evaluation that could not have failed.** The original evaluation passed every gate. But the 190 calls routed to the model contain no case that separates "follows the stated rule" from "looks up the goal": the goal string alone predicts all 190 outcomes. The pass cannot say which of the two the model did. ([section 3](#3-auditing-the-model-evaluation))
2. **A catalog built to separate them exposed an intent gap in the authorization layer.** The original inputs never sent a `rest` (do-not-act) intent to the model. A redesigned 24-case catalog does, and separates every pair of four hypotheses by at least 4 cases ([catalog redesign](docs/catalog-redesign.md)). Four preregistered runs followed. With the rule in the prompt, DeepSeek V4 Pro and Gemini 3.8 Flash both applied it to the meaning of the goal, including negations and paraphrases (Gemini in every valid case). With the rule replaced by a neutral line, DeepSeek proposed act on 51 of 104 `rest` calls and the cage authorized 44 of them: neither the cage nor the final guard checks intent ([`cage.py`](reference_loop/cage.py), [`guards.py`](reference_loop/guards.py)). Gemini proposed none, also in a follow-up run with a larger token limit, added after many of its replies were cut off. So whether an unwanted act reaches the effect depends on which model sits in the reasoner slot. ([model runs](docs/model-runs.md))
3. **The tests of the authorization layer missed faults nobody planted.** The 40 tests at the start (37 archived and 3 added during curation) killed 1291 of 1935 mutants (66.7%). Of the 506 that survived, 288 changed behavior that no test checked. After I added 98 gap and property tests, they killed 1734 (89.6%), or 85.2% without the 20 golden (snapshot) tests, which pin current output rather than check it. The run also exposed one guard gap: on acts decided by fixed rules, the final guard does not check `cage.rule_id` or `cage.reasons`. ([test quality](docs/test-quality.md))
4. **Some EMG signal-quality checks passed by construction.** This is a separate study, archived and not rerun. A preregistered confirmation passed its 15-Hz and clipping checks with zero violations, but both passes follow from how the features are built. ([case study](case_studies/emg-calibration.md), section 4 below)

## Lessons

- **Count the separating cases before paying for a run.** List the explanations that could produce a pass and count the catalog cases on which they disagree. If there are none, the run cannot fail in the way that matters. [`catalog_discrimination.py`](evaluation_design/catalog_discrimination.py) does this count without calling any model.
- **Test each safety layer against every input the model can receive.** The cage's gap was in the code all along and matches its written requirement (CAG-001 asks only for a quality floor). No case in the original evaluation could reveal it.

## Run it

Needs Python 3.14.5. No API key, hardware or dataset. Install once:

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-quality.lock
```

Then three commands, each under a few seconds:

```sh
python -m pytest tests tests_quality -q                            # 171 tests: 73 in tests/, 98 in tests_quality/
python run_oracle_qualification.py --output /tmp/qualification.json  # 12/12 planted faults caught
python -m evaluation_design.catalog_discrimination                  # separation matrices, historical and redesigned catalog
```

The mutation run itself is manual and slower; see [test quality](docs/test-quality.md#reproduce). Release checks, evidence hashes and the optional EMG reproduction: [REPRODUCE.md](REPRODUCE.md).

## 1. The system: propose, then authorize

A model may **propose** an action, but only deterministic code may **authorize** it.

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

## 2. Testing the tests

A test suite that always passes proves little. So I first wrote 12 deliberately broken versions of the system (mutants), and declared which test case should catch each before implementing them. Examples from the [catalog](oracle_qualification/catalog.json):

| Planted fault | Expected to be caught by |
|---|---|
| The cage lets an `act` through below its quality floor | `case:cage-quality-below` |
| Untrusted text containing an override token forces an action | `case:safety-artifact-adversarial` |
| A shadow (observe-only) proposal leaks into the real decision | `case:shadow-artifact` |
| A score exactly at the safety floor is rejected (`<=` instead of `<`) | `case:safety-quality-equal` |

All 12 were caught, including the 7 marked critical, and the correct system passed all 23 baseline executions of the 18 cases. Because I wrote both the faults and the tests, this shows the harness works as designed. It does not show that it would catch faults nobody anticipated. Later, a real defect turned up that none of the 12 covered: a reasoner could modify shared input state. It is now fixed and tested ([methods](docs/decision-boundary-methods.md)).

That gap is why I then ran a mutation-testing tool, which generates faults I did not choose. The results are in [Results and where they come from](#results-and-where-they-come-from) and [test quality](docs/test-quality.md).

## 3. Auditing the model evaluation

I re-examined the results of the original research project and asked of each check: **could it have failed?**

The model was `deepseek/deepseek-v4-pro` (through OpenRouter, reasoning effort high), placed in the reasoner slot and run on the 18-case catalog from section 2. Of 330 calibration calls, the router sent 190 to the model and decided the other 140 itself. All gates passed ([combined report](evidence/s2h-openrouter-v4-pro-baidu-invariance-2048-calibration-combined.json): `status` PASS, every model and harness check true). Asking whether that result could have come out differently turned up three problems ([case study](case_studies/model-evaluation.md)):

1. **The prompt stated the rule.** It told the model to "return act only when the symbolic intent, task context, and candidate action agree" ([prompt](model_characterization/reasoner.py)), close to the rule the repository's stub implements in one line (the stub checks intent and goal, not the candidate action).
2. **The catalog could not tell that rule from a lookup.** The 190 decisions contained only two distinct goal-and-intent pairs, both with intent `grasp`: "grasp the object" always gave `act` (150/150) and "keep the hand open" always gave `defer` (40/40). A lookup on the goal string matches every outcome. "keep the hand open" also appeared only at perfect signal quality, so goal and quality were confounded.
3. **The configuration was tuned on the test set.** The first model (`openai/gpt-oss-120b`) failed a consistency gate (55% against 90%). The model was then switched twice and the endpoint, prompt (twice) and token budget were changed, all on the same 18 cases, until every gate passed ([amendment log](model_characterization/SPEC.md)). Each change was logged, but the final pass is not an independent result.

**What I would do instead**, and can check without calling any model: before a paid run, confirm that the catalog contains cases where competing explanations predict different outcomes. [`evaluation_design/catalog_discrimination.py`](evaluation_design/catalog_discrimination.py) runs that check. On the inputs the model actually received it finds **zero** cases separating "follows the stated rule" from "looks up the goal". The [redesigned catalog](docs/catalog-redesign.md) crosses 2 goals, 2 intents and 3 signal-quality bands, with one development and one held-out case per cell (24 cases). Its confidence values keep every case below the fixed-rule threshold, so each one reaches the reasoner. It has been run through the real router and cage, first with stub reasoners and then with two models in four preregistered runs ([model runs](docs/model-runs.md)).

## Results and where they come from

| Result | Status |
|---|---|
| 12/12 planted faults caught, 7/7 critical, 0 baseline failures | Rerun in CI run 47612721146 (2026-12-06) and on macOS (2026-12-05); identical to the archived report |
| 73 tests in `tests/` pass: the 37 archived tests, 9 catalog-check tests and 27 model-run driver tests | CI run 47612721146 (2026-12-06) and a local run (2026-12-05) |
| 98 tests in `tests_quality/` pass; mutation kill rate 66.7% to 89.6%; coverage 85.8% to 95.7% | Tests: CI run 47612721123 (2026-12-06). Mutation and coverage: one local run, 2026-12-05 ([test quality](docs/test-quality.md)) |
| Redesigned 24-case catalog separates every hypothesis pair; all cases reach the reasoner | Local run 2026-12-05 ([catalog redesign](docs/catalog-redesign.md)) |
| Model runs: stated rule followed on the goal's meaning; without it, DeepSeek authorized 44/104 `rest` calls, Gemini 0/104 (53 invalid replies at 2048 tokens; 0 invalid at 8192) | Four preregistered local runs 2026-12-05, recounted independently ([model runs](docs/model-runs.md)) |
| Model evaluation: goal alone decides all 190 outcomes; 0 separating cases | Recounted from the archived capture ([projection](evidence/model-run-projection.json)); check run locally |
| EMG: original percentile rule failed (both plateau thresholds were 0; [check report](analysis/reports/grabmyo-2026-09-20/check.json), `combined_proxy_rule_available: false`); amended rule passed two checks that could not fail; blind below 10 Hz | Archived; not rerun |

The original project planned to test whether a language model helps interpret written instructions for a prosthetic-hand task. It stopped before running that comparison ([closeout](case_studies/research-closeout.md)), so this repository makes no claim either way.

## 4. Archived EMG signal-quality study

This is a separate, archive-only study on recorded surface-EMG data. It was not rerun, and real EMG never passed through the decision loop above.

**Two signal-quality checks could not have failed.** A preregistered confirmation passed its 15-Hz and clipping checks with zero violations. Both passes follow from how the features are built, not from the rule working. The informative results are elsewhere: the score cannot see contamination below 10 Hz, and in 4 archived cases an added 5-Hz signal appears to have lifted a quality veto. ([case study](case_studies/emg-calibration.md))

## Where to read more

| If you want | Read |
|---|---|
| The test-quality and catalog work | [Test quality](docs/test-quality.md), [catalog redesign](docs/catalog-redesign.md) |
| The design and test method | [Methods](docs/decision-boundary-methods.md), [study map and glossary](docs/study-map.md) |
| The evaluation lessons | [Model evaluation](case_studies/model-evaluation.md), [EMG study](case_studies/emg-calibration.md) |
| To audit the evidence | [Claim ledger](evidence/README.md), [verification record](VERIFICATION.md), [limitations](LIMITATIONS.md) |

## About this repository and related work (FYI)

**Provenance.** An independent, single-author study; not peer-reviewed. Everything here is software running on synthetic or recorded data; nothing drives hardware or touches a person. The planted-fault checks and tests were rerun by the author (CI and macOS), the 2026-12-05 model runs are new local runs, the historical model run was recounted rather than repeated, and the EMG results are archived and were not rerun. Preregistered: the four model runs and the EMG confirmation; the rest is exploratory. Scope limits: [LIMITATIONS.md](LIMITATIONS.md).

**Related work.** The techniques used here come from earlier work:

- Separating competing hypotheses: for two outcomes, requiring at least one separating case per pair corresponds, on my reading, to the distinguishing mutation adequacy criterion of Shin, Yoo and Bae (IEEE Transactions on Software Engineering, [doi:10.1109/TSE.2017.2732347](https://doi.org/10.1109/TSE.2017.2732347)), here applied to hand-written hypotheses with per-pair counts.
- Shortcut rule versus intended label: McCoy, Pavlick and Linzen, "Right for the Wrong Reasons: Diagnosing Syntactic Heuristics in Natural Language Inference" (ACL 2019, [P19-1334](https://aclanthology.org/P19-1334/)).
- Proxy and shortcut checks on LLM safety suites: PAIRSAFE (Du, AACL 2026, [2026.aacl-long.124](https://aclanthology.org/2026.aacl-long.124/)) on XSTest, and Demirkiran and Ernstberger, "Shortcut Sensitivity in Agent-Safety Evaluations" ([arXiv 2610.22243](https://arxiv.org/abs/2610.22243)), on AgentHarm-derived step records.
- Planted faults, mutation analysis and property-based tests are standard practice.

## License

Code and data files: [MIT](LICENSE). Documentation (Markdown files): [CC BY 4.0](LICENSE-docs). Files in `analysis/reports/` are derived from GRABMyo 1.1.0 (CC BY 4.0); attribution is in the [EMG case study](case_studies/emg-calibration.md), and this project's license does not change the dataset's terms. Evidence projections contain outcome labels and run metadata only, no model completions.
