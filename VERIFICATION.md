# Curation verification and publication gates — 2026-12-05

## Completed in this curation

- Pinned the source snapshot to commit 2e87be64cb519dc5f6b9064991198489223ac336.
- Selected a bounded allowlist; did not copy private history, raw model transcripts, external raw recordings, model weights, speculative future research or personal planning documents.
- Checked copied Git blob identities against the source; retained historical bytes and paths needed by the analysis scripts.
- Screened selected text with limited credential-format and personal-local-path patterns. This is not a comprehensive secrets or privacy audit.
- Inspected archived qualification acceptance and mutant results, fit/check records and participant-4 report. Recounted all 386 historical model capture rows using completed execution keys; generated a minimized projection. Checked that the denominator counts completed executions only, and that the restricted rows equal the below-floor rows.
- Checked GRABMyo release identity, citation and dataset license on PhysioNet. No data access beyond reading existing reports was needed.

## Provenance check of the imported files

After importing the files (commit `65320971657ba34d06bfce4af3abb20126ca7eb5`), I checked that they match the source and that the archived reports say what the documents claim:

| What I checked | Result |
|---|---|
| Copied files vs. source repository (Git blob IDs in the [source manifest](evidence/source-manifest.json)) | 43/43 match |
| Model projection file (the one derived file) | Git blob ID matches the manifest |
| Recount of the model projection | 386 rows; 350 calibration rows; 330 completed calibration runs; 190 sent to the model; 150 act / 40 defer; 100 restricted; restricted rows are exactly the below-floor rows |
| Archived qualification report | PASS; 12/12 faulty variants and 7/7 critical ones detected; 0 baseline failures; 18 retained cases; 16 detect a variant |
| Archived pilot reports (fit and check) | Combined rule unavailable; both plateau p95/p99 pairs are zero |
| Archived participant-4 report | 12 eligible cells; 0 monotonicity violations for 15-Hz and clipping (true by construction, see the [EMG case study](case_studies/emg-calibration.md)); 74 for 5-Hz (of 20 archived examples, 15 are floating-point rises below 4e-16 and 5 are real); 965/42/64 status counts |
| Links in reader documents | 53/53 local links resolve across 10 new documents; links inside archived files are not counted |

I recomputed SHA-256 over the exact file bytes. The four files named in the participant-4 preregistration all match: accepted amendment, confirmation script, pilot script, and archived fit JSON. The pilot input contract and development-inventory CSV also match their recorded hashes. Matching hashes show the files did not change. They do not show when anyone first accessed a dataset. I did not inspect or rerun raw recordings or external feature CSVs.

## Software rerun (2026-12-05)

Both runs execute every step of [`.github/workflows/release-preflight.yml`](.github/workflows/release-preflight.yml). The EMG signal analysis is not part of this workflow and was not rerun.

| Check | CI | Local |
|---|---|---|
| Run | GitHub Actions run 47477109113, job `verify`, triggered by push; conclusion `success` | Fresh `git clone` of this repository, 2026-12-05 |
| Commit | `37a2fad9ddb5bfcb962e5c6535cd33f694b28f92` | `37a2fad9ddb5bfcb962e5c6535cd33f694b28f92` (clean clone; uncommitted doc edits were not part of it) |
| Platform | Runner image `ubuntu-24.04` version 20261129.29.1 (Ubuntu 24.04.5 LTS) | macOS 15.7.4, arm64 |
| Python | 3.14.5 (`actions/setup-python@v5`) | 3.14.5 (venv created with `uv` 0.11.26) |
| Packages | `jsonschema[format-nongpl]==4.26.0` constrained by `requirements-dev.lock`; 19 packages in `pip freeze` | Same install command; `pip freeze` identical to CI (19 packages) |
| Archived identities | 43 original + 1 derived Git blob identities match; 6 recorded SHA-256 match | Same |
| Contract validation | PASS | PASS |
| Regression tests | 37 tests, OK | 37 tests, OK |
| Reference-loop smoke | Exit 0 | Exit 0 |
| Planted-fault qualification | PASS; summary, acceptance checks and per-mutant detection identical to the archived S2A report (12/12 mutants, 7/7 critical, 23 baseline executions, 18 retained, 16 detecting) | Same |

The same steps were run again locally on the working tree at `37a2fad` with uncommitted documentation-only edits (no code, contract or evidence file changed). All steps passed with the same results.

Later on 2026-12-05, three source files were imported byte-for-byte (`model_characterization/SPEC.md`, `reasoner.py`, and the 1.7.0 experiment JSON; manifest now 46 original + 1 derived), and a catalog-discrimination check with 3 tests was added (40 tests total). A local run of every workflow step on this working tree passed: 46 + 1 Git blob identities and 6 SHA-256 match, 40 tests OK, qualification identical to the archive. The 2026-12-06 CI runs below cover these changes.

Still later on 2026-12-05, the catalog-check tests grew to 9 (46 tests in `tests/`), and 98 test-quality tests were added in `tests_quality/` ([test quality](docs/test-quality.md), [catalog redesign](docs/catalog-redesign.md)). A local run of the release preflight and of the quality check on this working tree passed. The 2026-12-06 CI runs below cover these changes.

The four model-run preregistration commits (`36f1f24`, `d28af12`, `26b119d`, `25e7687`) each added driver tests: 7, 9, 6 and 5, so `tests/` now holds 73 tests (37 archived, 9 catalog-check, 27 driver). A local run of the release preflight on 2026-12-05 after round 4 passed: 73 tests OK, artifact identities match, qualification identical to the archive. `pytest tests tests_quality` gives 171 passed. The 2026-12-06 CI runs below cover these changes.

Of the 15 commits after `37a2fad`, the first 14 were re-authored with a noreply email before their first push (the 15th was written with it); contents and dates are unchanged. Evidence files and documents keep the original commit ids; [the commit map](evidence/commit-map-2026-12-05.md) gives the re-authored id for each. On 2026-12-06, before the public release, all 20 commits were re-authored again to one anonymous name and noreply email, again with identical trees and dates; [the second map](evidence/commit-map-2026-12-06.md) gives the public id for every id cited in this file (for example `37a2fad` is public `249831e`). CI run 47477109113 ran in the author's private repository on `37a2fad`.

## CI on the public repository (2026-12-06)

Both workflows ran on the first push to this repository, at `a440c14d6c839e5733d39d19ce632b913f4055d1`. Later commits change documentation only.

| Check | Release preflight, run 47612721146 | Test quality, run 47612721123 |
|---|---|---|
| Platform | Runner image `ubuntu-24.04` version 20261129.29.1, Python 3.14.5 | Same |
| Archived identities | Original and derived Git blob identities match; 6 recorded SHA-256 match | — |
| Tests | `tests/`: 73 tests, OK | `tests_quality/`: 98 passed |
| Planted-fault qualification | PASS; identical to the archived report (12/12 mutants, 7/7 critical, 23 baseline executions) | — |
| Conclusion | `success` | `success` |

The mutation run itself (`quality/run_mutation.sh`) is not part of CI; its result is the local run in [test quality](docs/test-quality.md).

## Required before public release

- [x] Fresh checkout; run contract validation, curated unit tests, and planted-fault qualification. Record actual Python/package versions and exact destination commit; preserve any failures. Completed at `37a2fad` in CI run 47477109113 and a local macOS run; no failures (see Software rerun above).
- [x] Verify actual SHA-256 against the preregistration and report; check original source manifest and relative links in the reader-facing documents. Completed on the curated import at `65320971657ba34d06bfce4af3abb20126ca7eb5`.
- [ ] Reproduce the historical signal analysis if claiming fresh reproduction; otherwise keep the clear archive-only label. Preserve external data and feature-output restrictions. Not claimed: the EMG study keeps its archive-only label.
- [x] Review all selected content and derived projection for credentials, personal information, rights and publication suitability. Pattern screening is not proof of absence. 2026-12-06: the owner read the README; all tracked files and the full history were pattern-scanned (key formats, author and committer emails, personal names, local paths, third-party suite files: 0 hits); projections hold outcome labels and run metadata only. Approved by the owner.
- [x] Owner selects and supplies repository code/document license; verify dependency and third-party terms; do not presume project license from dataset CC BY 4.0. Owner chose MIT for code and data files ([LICENSE](LICENSE)) and CC BY 4.0 for documentation ([LICENSE-docs](LICENSE-docs)), 2026-12-06; GRABMyo-derived files keep the dataset's terms ([README](README.md#license)).
- [x] Owner approves visibility change. No release or general-purpose validation claim until gates appropriate to that claim are met. Approved by the owner on 2026-12-06.

The original research repository is unchanged. No dataset inspection, hardware experiment or independent clinical review occurred during curation. New executions are the software reruns and CI runs above and, on 2026-12-05, four preregistered paid model runs on the redesigned catalogs ([model runs](docs/model-runs.md)); no other new model inference occurred.
