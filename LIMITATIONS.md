# Scope and limitations

Every limit is stated here once. Other documents link here instead of repeating it.

## Whole repository

- This is a curated research record. It is not a medical device, a certified safety system, or a general framework shown to work on other systems.
- It makes no clinical, regulatory, patient-safety or physical-actuation claim. Nothing here is approved for use on a person, and no participant was exposed to any simulated or physical output.
- The software study and the EMG study are separate. Real sEMG never passed through the decision loop.
- All reruns were started by the author. No independent party has reproduced any result.
- Matching Git blob IDs proves files were copied intact, not that the experiments were correct.
- Archived reports are kept byte-for-byte, including superseded wording and links to private planning material that is not published. Corrections appear in the reader-facing documents instead.

## Software study (decision loop and planted faults)

- One author built the system, the planted faults and the tests. The 12 faults are a small, hand-chosen set.
- Not established: behavior on an independently built system, a full hazard analysis, tamper-proof audit records, or correctness with asynchronous reasoners.
- Rerun on 2026-12-05 in CI and on macOS ([record](VERIFICATION.md)).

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

- The repository license and public release are pending the owner's decision. GRABMyo's own license (CC BY 4.0) is separate from this project's license.
