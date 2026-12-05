# Curation verification and publication gates — 2026-12-05

## Completed in this curation

- Pinned the source snapshot to commit 2e87be64cb519dc5f6b9064991198489223ac336.
- Selected a bounded allowlist; did not copy private history, raw model transcripts, external raw recordings, model weights, speculative future research or personal planning documents.
- Checked copied Git blob identities against the source; retained historical bytes and paths needed by the analysis scripts.
- Screened selected text with limited credential-format and personal-local-path patterns. This is not a comprehensive secrets or privacy audit.
- Inspected archived qualification acceptance and mutant results, fit/check records and participant-4 report. Recounted all 386 historical model capture rows using completed execution keys; generated a minimized projection. Checked that the denominator counts completed executions only, and that the restricted rows equal the below-floor rows.
- Checked GRABMyo release identity, citation and dataset license on PhysioNet. No data access beyond reading existing reports was needed.

## Destination readback

Verified the imported snapshot at `65320971657ba34d06bfce4af3abb20126ca7eb5`:

| Check | Observed |
|---|---|
| Source-manifest Git blob identity | 43/43 original files match |
| Derived model projection identity | Matches recorded destination blob |
| Model projection recount | 386 rows; 350 calibration rows; 330 completed unique calibration executions; 190 reasoner-routed; 150 act / 40 defer; 100 restricted; 0 restriction/below-floor set mismatches |
| S2A archive | PASS; 12/12 mutants and 7/7 critical mutants; 0 baseline failures; 18 retained cases; 16 detect a mutant |
| Pilot archive | Combined rule unavailable in fit and check; both plateau p95/p99 pairs equal zero |
| Confirmation archive | 12 eligible cells; 0 sine15 and clip monotonicity violations (true by construction, see README); 74 sine5 violations (20 archived: 15 floating-point rises below 4e-16, 5 real); 965/42/64 status counts |
| Reader-facing navigation | 53/53 local links resolve across 10 new documents; archived source-only links are outside this count |

SHA-256 recomputed over the exact file bytes. All four confirmation preregistration inputs matched the recorded values: accepted amendment, confirmation script, pilot script, and archived fit JSON. The pilot input contract and development-inventory CSV also matched their recorded hashes. These identity checks cannot independently prove when a human first accessed a dataset. Raw recordings and external feature CSVs were not inspected or rerun.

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

Later on 2026-12-05, three source files were imported byte-for-byte (`model_characterization/SPEC.md`, `reasoner.py`, and the 1.7.0 experiment JSON; manifest now 46 original + 1 derived), and a catalog-discrimination check with 3 tests was added (40 tests total). A local run of every workflow step on this working tree passed: 46 + 1 Git blob identities and 6 SHA-256 match, 40 tests OK, qualification identical to the archive. No CI run covers these changes yet.

## Required before public release

- [x] Fresh checkout; run contract validation, curated unit tests, and planted-fault qualification. Record actual Python/package versions and exact destination commit; preserve any failures. Completed at `37a2fad` in CI run 47477109113 and a local macOS run; no failures (see Software rerun above).
- [x] Verify actual SHA-256 against the preregistration and report; check original source manifest and relative links in the reader-facing documents. Completed on the curated import at `65320971657ba34d06bfce4af3abb20126ca7eb5`.
- [ ] Reproduce the historical signal analysis if claiming fresh reproduction; otherwise keep the clear archive-only label. Preserve external data and feature-output restrictions.
- [ ] Review all selected content and derived projection for credentials, personal information, rights and publication suitability. Pattern screening is not proof of absence.
- [ ] Owner selects and supplies repository code/document license; verify dependency and third-party terms; do not presume project license from dataset CC BY 4.0.
- [ ] Owner approves visibility change. No release or general-purpose validation claim until gates appropriate to that claim are met.

The original research repository is unchanged. No new model inference, dataset inspection, hardware experiment or independent clinical review occurred during curation. The only new executions are the software reruns above.
