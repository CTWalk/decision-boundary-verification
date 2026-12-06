# Scope and limitations

Every limit is stated here once. Other documents link here instead of repeating it.

## Whole repository

- This is a curated research record. It is not a medical device, a certified safety system, or a general framework shown to work on other systems.
- It is a single-author exploratory study, not peer-reviewed. No originality is claimed for its methods; related work is listed in the [README](README.md#about-this-repository-and-related-work-fyi).
- The project is closed. No further experiments are planned; open questions stay open.
- It makes no clinical, regulatory, patient-safety or physical-actuation claim. Nothing here is approved for use on a person, and no participant was exposed to any simulated or physical output.
- The software study and the EMG study are separate. Real sEMG never passed through the decision loop.
- All reruns were started by the author. No independent party has reproduced any result.
- Matching Git blob IDs proves files were copied intact, not that the experiments were correct.
- Archived reports are kept byte-for-byte, including superseded wording and links to private planning material that is not published. Corrections appear in the reader-facing documents instead.

## Software study (decision loop and planted faults)

- One author built the system, the planted faults and the tests. The 12 faults are a small, hand-chosen set.
- Not established: behavior on an independently built system, a full hazard analysis, tamper-proof audit records, or correctness with asynchronous reasoners.
- Rerun on macOS on 2026-12-05 and in CI on 2026-12-06 ([record](VERIFICATION.md)).
- The cage checks only signal quality (floor 0.7) and the safety floor, not intent or goal ([`cage.py:23-35`](reference_loop/cage.py)). Its recorded requirement, CAG-001 in the [catalog](oracle_qualification/catalog.json), asks only for the action-quality floor. Respecting the task context is the reasoner's requirement (REA-001).
- So, under the default routing policy, a `rest` reading with confidence below 0.9 goes to the reasoner ([`routing.py:60-70`](reference_loop/routing.py)). If the reasoner proposes act and quality is at least 0.7, the act is authorized. The [catalog redesign](docs/catalog-redesign.md) shows this with a reasoner that always proposes act (local run).
- The historical model run never saw a `rest` case: all 190 runs routed to the model had intent `grasp` ([projection](evidence/model-run-projection.json)). The 2026-12-05 runs did: without the stated rule, DeepSeek V4 Pro proposed act on 51 of 104 `rest` calls and the cage authorized 44 ([model runs](docs/model-runs.md)).
- Signal quality cannot stand in for intent. In the decision loop, the EMG quality score comes only from clipped samples (|x| ≥ 0.99) and large jumps between samples (≥ 0.65) ([`emg.py:154-168`](reference_loop/emg.py)). Neither says which movement was meant. A clean signal from the wrong movement gets full quality, so the cage's quality floor does not reduce the intent risk above. The quality rule in the separate EMG study is no different: it scores low-frequency spectral excess and runs of three or more equal samples ([`features()`](analysis/grabmyo_development_calibration.py), line 32), with no information about the gesture.
- The intent thresholds only make sense on the synthetic signal. The generator makes one unitless channel: a sine plus uniform noise, clamped to [-1, 1] ([`emg.py:68-80`](reference_loop/emg.py)). `rest` means mean absolute value below 0.06, and grasp confidence grows as (value − 0.06) / 0.30 ([`emg.py:158-163`](reference_loop/emg.py)). 0.06 sits between the built-in profiles: `clear_rest` has a mean absolute value of about 0.002 and `ambiguous_grasp` about 0.15 (local run, default seed). It does not come from muscle physiology or electrode gain, and nothing maps it to real sEMG in millivolts. So intent confidences, and the router's 0.9 cutoff applied to them, mean something only on this synthetic scale.

## Test-quality and catalog work

- The mutation run is one local run on 2026-12-05; the 98 added tests were rerun in CI run 47612721123.
- Mutation scores depend on mutmut's mutation operators. 86 of the 443 new kills depend on golden tests, which pin current output rather than check it is right.
- 300 generated examples per property is a sample, not a proof.
- The catalog matrix alone shows which of four chosen hypotheses the catalog could tell apart, not which one a model follows. The model runs below address that for two models.

## Model runs on the redesigned catalogs (2026-12-05)

- Four local runs, two models (DeepSeek V4 Pro, Gemini 3.8 Flash), 2 repeats per case in rounds 2 to 4. No independent party has run them.
- The goal labels and the four hypotheses are the author's. A model could follow a rule not on the list.
- Part B (no stated rule) is descriptive, not an ablation: the rest of the prompt still carries the task.
- Gemini gave no valid decision on 53 of 320 calls, 47 of them in Part B, because its thinking counts inside the 2048-token limit. The valid replies may not be a random sample.
- Round 4 reran Gemini's Part B with an 8192-token limit: all 208 replies valid, 0 `rest` calls proposed as act. It was chosen after seeing round 3, and it is a new sample, so it does not show what the truncated round-3 calls would have returned. Part A was not rerun.
- The round-3 preregistration text and its scoring code differ on empty replies; the code was followed and the rule was not changed after output ([details](docs/model-runs.md#limits-of-these-runs)).
- Gemini probably ignored temperature 0.2, and its two schema arms may have reached Google as the same request, so they are not two conditions.
- The preregistrations were committed locally before each run and pushed later, with commit ids changed by a re-authoring ([commit map](evidence/commit-map-2026-12-05.md)); the order rests on author-set commit dates.

## Historical model evaluation

- Results apply only to that catalog and those prompts. The model run was not repeated; its archived capture was recounted.
- The two-entry lookup was fitted after the fact. The full raw capture is withheld, so outsiders can recount the published projection but not check it against the original.
- "The goal decides the outcome" describes the catalog, not the model. There is no generalization and no comparison showing whether the model added value.

## EMG signal-quality study

- An offline secondary analysis of a public dataset (GRABMyo 1.1.0). It is not a controller trial, and no new participants were recruited.
- No ground truth for natural artifacts, so no sensitivity or specificity. No population estimate, onset annotation or validated intent decoder. Overlapping windows are not independent samples.
- Archive-only: the analysis was not rerun.
- The sub-10 Hz blind spot follows from the score's feature bands. The plateau-veto lifting is inferred from 4 of the 20 archived 5-Hz examples; the other 54 of 74 violations were not archived.

## Release

- Code and data files are released under MIT, documentation under CC BY 4.0 ([README](README.md#license)). Files in `analysis/reports/` are derived from GRABMyo 1.1.0 (CC BY 4.0); attribution is in the EMG case study; this project's license does not change the dataset's terms.
