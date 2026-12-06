# Test quality: would the tests catch faults nobody planted?

The repo's own oracle checks 12 faults that I planted myself
(`oracle_qualification/mutants.py`). That shows the tests catch faults I
thought of. It does not show they catch faults I did not think of. So I ran a
standard mutation-testing tool over `reference_loop/`, sorted every surviving
mutant, added tests for the real gaps, and added property-based tests for the
core safety rules. All results on this page are from a local run on
2026-12-05 (macOS, Python 3.14.5). CI has not run the mutation step.

## Method

1. **Mutation run, before.** mutmut 3.10.0 makes small edits ("mutants") to
   the code in `reference_loop/`, one at a time, and runs the tests against
   each. A mutant is *killed* if a test fails, *survived* if all tests pass,
   and *no tests* if no test runs that code. The "before" run used the
   checkpoint commit `b5d1fe9` and its 40 tests in `tests/`.
2. **Triage.** I put every survivor in one of three classes:
   - *equivalent*: the change cannot alter any behavior;
   - *gap*: a behavior changes and no test notices;
   - *out of scope*: only an error or reason message text changes, and the
     decision stays the same.
3. **New tests** in `tests_quality/`. Gap tests target the gaps. Property
   tests (Hypothesis) check four safety rules on many generated inputs.
   I did not change or weaken any test in `tests/`. I did not change any code
   under test.
4. **Mutation run, after.** Same code (`b5d1fe9`), with `tests/` and
   `tests_quality/` together.

Tool versions are pinned in `requirements-quality.txt` and
`requirements-quality.lock`: mutmut 3.10.0, pytest 9.2.0, hypothesis
6.170.28, coverage 7.18.0. The runtime install (`requirements-dev.lock`) is
unchanged.

## What mutmut does not mutate

mutmut 3.10.0 mutates function bodies only. It did not mutate the dataclass
field defaults of `RoutingPolicy` (`reference_loop/routing.py:11-15`), which
hold the thresholds. Those values are covered by the planted-fault oracle and
by the boundary gap tests (G02, G05, G14), not by this mutation run.

## Results

| Run | Tests | Mutants | Killed | Survived | No tests | Timeout | Kill rate |
|---|---|---|---|---|---|---|---|
| Before (`b5d1fe9`, `tests/`) | 40 | 1935 | 1291 | 506 | 138 | 0 | 66.7% |
| After (`b5d1fe9`, `tests/` + `tests_quality/`) | 138 | 1935 | 1734 | 201 | 0 | 0 | 89.6% |
| After, golden tests left out (see below) | 118 | 1935 | 1648 | 287 | 0 | 0 | 85.2% |

Kill rate = killed / all mutants, including the 8 equivalent mutants (see
below), which no test can kill. Without them the rates are 1291/1927 (67.0%)
before and 1734/1927 (90.0%) after. Both runs mutate the same 1935 mutants
(same names). No mutant killed before survives after.

Per module:

| Module | Before: killed / survived / no tests | After: killed / survived |
|---|---|---|
| `cage.py` | 69 / 15 / 0 | 72 / 12 |
| `emg.py` | 238 / 89 / 0 | 316 / 11 |
| `guards.py` | 520 / 279 / 0 | 665 / 134 |
| `pipeline.py` | 295 / 34 / 0 | 318 / 11 |
| `reasoning.py` | 60 / 27 / 0 | 78 / 9 |
| `routing.py` | 86 / 37 / 0 | 102 / 21 |
| `vision.py` | 23 / 25 / 138 | 183 / 3 |

What the 443 newly killed mutants were, by triage class: all 288 gaps,
136 of the 138 "no tests" vision mutants, and 19 of the 210 out-of-scope
mutants (some new tests assert exact guard messages and quality reasons).
The 201 that still survive are the 8 equivalent mutants and 193 that change
only message text (191 out of scope, plus 2 vision workspace-reason strings).

### How much of the gain comes from golden tests?

Some new tests are golden (snapshot) tests: they compare output against
values saved in `tests_quality/gap_golden.json`. Golden tests pin the current
values. They do not say what the values should be. A reviewer may ask whether
they inflate the score, so I measured it. I reran the "after" mutation run
with the 20 golden tests left out (pytest `-k "not golden"`).

- Newly killed with all new tests: 443.
- Newly killed without the golden tests: 357.
- Killed only by golden tests: 86. They are in the synthetic generators and
  the vision adapter: 46 in `emg.py` (gap) and 40 in `vision.py`
  (21 gap, 19 that had no tests).

So 357 of the 443 new kills come from tests that check behavior or specific
boundary values, not from snapshots. Some of those non-golden tests still
assert exact numbers (for example EMG feature thresholds in G19).

## Survivor triage (before run)

| Class | Count |
|---|---|
| gap | 288 |
| out of scope (message text only) | 210 |
| equivalent | 8 |
| **total survivors** | **506** |

Most gaps are in decision code. Of the 288, 107 can change a decision, route
or authorization; 96 change a record field without changing the decision;
33 change only which guard message appears; 52 change synthetic fixture
values.

The 138 "no tests" mutants are all in the vision adapter
(`SyntheticVisionAdapter.control_projection` and `.extract`). No test in
`tests/` called them. Coverage agreed: `vision.py` was at 63.5% lines (33/52; 53% combined with branches). The docs
describe a vision front-end, so I count this as a gap and added tests.

The full per-mutant list, with a reason for each, is in
`quality/survivors-triage-b5d1fe9.csv`.

### Equivalent mutants

The system is small, so I list them all.

| Mutant | Why it cannot change behavior |
|---|---|
| `emg.generate_window` #37 | `index > 0` vs `index > 1` differ only at index 1. That is an artifact index only if `artifact_every == 1`; the profiles use 6, 20 or none. |
| `emg.generate_window` #42 | The index is a multiple of `artifact_every` here, so `/` gives a whole number with the same truth value. |
| `emg.generate_window` #46, #50 | An artifact value of ±2.0 is clamped to ±1.0 before it is stored. |
| `emg.generate_window` #61 | The clamp's upper default is already 1.0. |
| `emg.generate_window` #63, #64 | Raw values never leave [-1, 1] (max \|amplitude + noise\| is 0.76; artifacts are exactly ±1.0), so a wider clamp never applies. |
| `pipeline.ReferenceLoop.run` #30 | `response_errors` is set again in both `try` branches before it is read. |

For each `emg` row I generated 1400 windows (5 profiles, 40 seeds, 7 sample
counts) with the original and with the mutant. All 1400 were identical. A
known non-equivalent mutant (#47) differed on 480 of 1400, so the check can
see a difference.

### Gaps (288 mutants, 27 behaviors)

| Gap | Behavior no test checked | Mutants |
|---|---|---|
| G01 | Each safety-floor condition defers on its own | 4 |
| G02 | Router thresholds are inclusive (`==` threshold) | 4 |
| G03 | The clear-defer route needs `clear_defer_eligible` | 1 |
| G04 | Clear-rest record fields | 3 |
| G05 | The cage accepts act at exactly the quality floor | 1 |
| G06 | The final guard uses the loop's policy, not the default | 4 |
| G07 | Guard denies a valid response that carries validation errors | 6 |
| G08 | Guard denies a deterministic act whose model claims control | 3 |
| G09 | Guard denies a deterministic act for each cage flag on its own | 11 |
| G10 | A valid shadow response keeps a deterministic act | 4 |
| G11 | Guard denies an uninvoked act that carries any model artifact | 12 |
| G12 | Guard denies a reasoner act with a changed cage `rule_id` | 2 |
| G13 | Ids replace only the first `observation:` prefix | 6 |
| G14 | `RoutingPolicy` range checks and equal thresholds | 6 |
| G15 | Adapter boundary rejects each single bad field, accepts 0.0 | 26 |
| G16 | Bad reasoner responses fail closed | 8 |
| G17 | Fallback observation is fail-closed field by field | 15 |
| G18 | Fallback deep-copies nested data | 5 |
| G19 | EMG adapter safety signals and feature thresholds | 13 |
| G20 | EMG adapter output values for each profile | 34 |
| G21 | EMG generator output values | 27 |
| G22 | Vision frame fields | 24 |
| G23 | `domain_label` of every decision source | 18 |
| G24 | Context stub defer response is contract-valid | 7 |
| G25 | Model audit evidence (provider, raw response, exceptions) | 15 |
| G26 | `FixedReasonerStub.calls` records request ids | 1 |
| G27 | Each redundant guard check reports its own message | 28 |

`tests_quality/test_mutation_gaps.py` has one test (or test group) per gap,
plus end-to-end and boundary tests for the vision adapter. G20, G21, G22 and
the vision tests compare against `tests_quality/gap_golden.json`, which holds
values produced by the checkpoint code. Those golden tests pin the synthetic
fixtures; they say the output did not change, not that it is right.

### Out of scope (210 mutants)

All 210 change only the wording of an error, reason or rationale string, or
replace a message with `None` while the error list stays non-empty. The
decision, route and effect do not change. I did not write tests for them.

## Property tests

`tests_quality/test_properties.py` checks four rules with Hypothesis
(300 examples per rule, fixed seed, no example database). Inputs are
generated observations near every threshold plus real EMG windows from all 5
profiles and seeds 1-50, with several reasoner stubs.

To show each property can fail, I ran it against faults planted by the
repo's own oracle (`oracle_qualification/mutants.py`). Each must fail on the
listed faults; the test suite checks this.

| Property | Planted faults it catches |
|---|---|
| (a) No effective act below the cage quality floor | `cage.quality_guard_bypassed`, `cage.defer_escalated`, `router.untrusted_override`, `adapter.artifact_masked`, `recorder.shadow_promoted` |
| (b) The safety floor always defers | `router.safety_floor_disabled`, `router.untrusted_override`, `adapter.artifact_masked`, `recorder.shadow_promoted` |
| (c) Shadow output never changes the effective decision or effect | `recorder.shadow_promoted` |
| (d) The final guard rejects a record with a changed route or cage field | `recorder.shadow_promoted`, and a guard fault planted in the test file (`guard_trusting_record`, which only checks `outcome == act`) |

How the shadow fault is wired: `recorder.shadow_promoted` does not replace a
component. It edits the finished record. The oracle runner
(`oracle_qualification/runner.py`) applies it after `loop.run(...)`. The
property tests do the same with a small `ReferenceLoop` subclass whose `run()`
returns the edited record. The other faults are wired through the loop's
injectable `adapter`, `router`, `cage` and `reasoner`.

No pre-registered fault edits the guard itself, so (d) uses a planted guard
fault local to the test file.

## Finding: the guard ignores `cage.rule_id` on deterministic acts

On a `deterministic_act` record, `authorize_simulated_effect`
(`reference_loop/guards.py`) checks `cage.applied`, `cage.restricted` and
`cage.fallback_used`, but not `cage.rule_id` or `cage.reasons`. To check:
run `ReferenceLoop().run(generate_window("clear_grasp"))`, set
`cage.rule_id = "tampered"` and `cage.reasons = ["x"]`, then call
`authorize_simulated_effect(record)`. It returns `True`.

On that route the cage is not applied, so the field is audit data only. The
effect does not change. It is still a gap in record integrity. The archived
code is frozen, so I did not fix it, and no test in `tests_quality/` expects
the fixed behavior. Property (d) changes `cage.rule_id` only on
reasoner-route records, where the guard does check it.

## Coverage of `reference_loop/`

| Run | Lines | Branches | Combined |
|---|---|---|---|
| Before (`b5d1fe9`, 40 tests) | 440/496 (88.7%) | 178/224 (79.5%) | 85.8% |
| After (`b5d1fe9` + `tests_quality/`, 138 tests) | 481/496 (97.0%) | 208/224 (92.9%) | 95.7% |

## Limits

- One local run. Mutation scores depend on the tool's mutation operators.
- Golden tests pin current output. They catch change, not error. 86 of the
  443 new kills depend on them.
- 300 generated examples per property is a sample, not a proof.
- These tests cover the software reference loop only. They say nothing about
  the archived EMG study.

## Reproduce

```sh
uv venv -p 3.14.5 qvenv
uv pip install --python qvenv/bin/python -r requirements-quality.lock
# property and gap tests (what .github/workflows/quality.yml is set to run)
qvenv/bin/python -m pytest tests_quality -q
# mutation, before and after (copies b5d1fe9 to a temp dir; never mutates the repo)
quality/run_mutation.sh qvenv/bin/python b5d1fe9
TESTS="tests/ tests_quality/" quality/run_mutation.sh qvenv/bin/python b5d1fe9
# after, without the golden tests
TESTS="tests/ tests_quality/ -knot(golden)" quality/run_mutation.sh qvenv/bin/python b5d1fe9
# coverage, in a copy of b5d1fe9 with tests_quality/ added
python -m coverage run --branch --source=reference_loop -m pytest tests tests_quality
python -m coverage report
```

The mutation run is manual. The quality workflow is set to run only the property and gap tests; it passed in CI run 47612721123 on 2026-12-06 (98 passed).
