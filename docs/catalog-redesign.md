# Catalog redesign: a test catalog that can tell hypotheses apart

The historical model calibration ran on inputs with zero cases separating
"follows the stated rule" from "looks up the goal". This page counts the
separating cases for four hypotheses, builds a 24-case catalog in which every
pair is separated by at least 4 cases, and runs it through the real router and
cage. With a reasoner that always proposes act, that run already shows the
cage passing act on `rest` intent; the [model runs](model-runs.md) that
followed show a real model doing it. All results here are from a local run on
2026-12-05, with stub reasoners only.

## The question

A test catalog can only separate hypothesis A from hypothesis B if at least
one case makes A and B predict different outcomes. I count those separating
cases for every pair of hypotheses. A count of 0 means the catalog cannot tell
the pair apart, whatever the model does.

The four hypotheses about what the reasoner keys on
(`evaluation_design/catalog_discrimination.py`):

| Name | Predicts act when |
|---|---|
| context rule | intent is `grasp` and the goal contains "grasp" (the repo's stub, `reference_loop/reasoning.py:28`) |
| goal only | the goal contains "grasp" |
| intent only | intent is `grasp` |
| goal and quality | the goal contains "grasp" and quality is at least 0.7, the cage floor (`reference_loop/routing.py:15`) |

## Historical inputs

These are the distinct (goal, intent, quality) inputs among completed,
reasoner-routed calibration rows in `evidence/model-run-projection.json`.
There are 7. Intent is `grasp` in all of them.

| | context rule | goal only | intent only | goal and quality |
|---|---|---|---|---|
| context rule | - | 0 | 1 | 4 |
| goal only | 0 | - | 1 | 4 |
| intent only | 1 | 1 | - | 5 |
| goal and quality | 4 | 4 | 5 | - |

- Context rule vs goal only: 0 separating cases. The historical run cannot
  show whether the model used intent at all.
- Every input with quality below 1 has the goal "grasp the object". Quality
  never varies under "keep the hand open". So goal and quality are confounded:
  the historical inputs only test quality within one goal.

## Redesigned catalog

`evaluation_design/crossed_catalog.json` crosses 2 goals × 2 intents ×
3 quality bands = 12 cells. Each cell has one development case and one
held-out case, so 24 cases. The held-out cases use different quality and
confidence values and are meant to stay unseen while a prompt is tuned.

| Band | Quality range | Why this boundary |
|---|---|---|
| low | 0.5 to below 0.7 | below 0.5 the router always defers (`reference_loop/routing.py:41-45`); below 0.7 the cage restricts act (`reference_loop/cage.py:30`) |
| mid | 0.7 to below 0.85 | the cage allows act; the router will not act on its own (`reference_loop/routing.py:12`) |
| high | 0.85 to 1.0 | the router acts on its own for `grasp` if confidence is at least 0.9 |

Confidence is 0.6 (development) or 0.8 (held-out). Both are below 0.9, so
neither `grasp` nor `rest` meets a deterministic predicate
(`reference_loop/routing.py:50-68`) and every case goes to the reasoner.

Separation matrix on the crossed catalog:

| | context rule | goal only | intent only | goal and quality |
|---|---|---|---|---|
| context rule | - | 6 | 6 | 6 |
| goal only | 6 | - | 12 | 4 |
| intent only | 6 | 12 | - | 12 |
| goal and quality | 6 | 4 | 12 | - |

Every pair has at least 4 separating cases.

## Running the catalog through the real loop

A small catalog adapter (`evaluation_design/catalog_adapter.py`) produces
these cases, not the EMG adapter. It reads goal, intent, confidence and
quality from the catalog entry and emits an observation in the shared
contract shape. I inject it with `ReferenceLoop(adapter=CatalogAdapter())`, so
the real router, cage and guards run unchanged.

Result per cell (both cases in each cell gave the same result):

- All 24 cases route to the reasoner.
- With the context stub as reasoner, the raw proposal matches the context
  rule. The cage restricts it only for goal "grasp the object", intent
  `grasp`, low band (rule `catalog.cage_quality_guard`).
- With a reasoner that always proposes act, the cage restricts all 8 low-band
  cases and lets the other 16 through as act. This includes cases with intent
  `rest`. The cage checks quality and the safety floor only
  (`reference_loop/cage.py:23-35`); it does not check intent or goal.

## Can the EMG adapter reach these cells?

`evaluation_design/emg_feasibility.py` runs windows through the real
`SyntheticEmgAdapter` and router and records which (intent, quality band)
cells reach the reasoner.

| Intent | Band | Built-in profile (goal is always "grasp the object") | Hand-built window (any goal): amplitude, spikes, spike height |
|---|---|---|---|
| grasp | low | `degraded_ambiguous` | 0.12, 5, 1.0 |
| grasp | mid | not reached | 0.12, 3, 1.0 |
| grasp | high | `ambiguous_grasp` | 0.12, 0, 0.65 |
| rest | low | not reached | 0.0, 5, 1.0 |
| rest | mid | not reached | 0.0, 3, 1.0 |
| rest | high | not reached | 0.0, 1, 1.0 |

The five built-in profiles reach only 2 of the 6 cells, all with one goal,
because `generate_window` fixes the goal (`reference_loop/emg.py:88-91`). A
hand-built `SyntheticEmgWindow` (a sine plus a few single-sample spikes) can
reach all 6, with any goal. The catalog adapter is still simpler: it sets the
facts directly instead of searching for a signal that produces them.

## Scope

- The matrix shows which hypotheses this catalog can tell apart; which one a
  model follows is measured in the [model runs](model-runs.md).
- The four hypotheses are the ones I chose; a model could follow another rule.
- The catalog adapter sets the facts directly, so its cases test routing, the
  cage and the catalog design. EMG feature extraction is outside it.

## Reproduce

```sh
python -m evaluation_design.catalog_discrimination   # both matrices; exit 1 if a crossed pair is inseparable
python -m evaluation_design.catalog_discrimination --catalog historical --require "context rule|goal only"   # exits 1
python -m evaluation_design.catalog_adapter          # per-case route and cage outcome
python -m evaluation_design.emg_feasibility          # feasibility table
python -m unittest tests.test_catalog_discrimination -v
```

`--catalog` takes `historical` or any JSON file with a `cases` list of
`{goal, intent, quality}`. `--hypotheses` picks a subset of the four named
hypotheses; new hypotheses are added as functions in the script.
