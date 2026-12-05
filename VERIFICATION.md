# Curation verification and publication gates — 2026-12-05

## Completed in this curation

- Pinned the source snapshot to commit 2e87be64cb519dc5f6b9064991198489223ac336.
- Selected a bounded allowlist; did not copy private history, raw model transcripts, external raw recordings, model weights, speculative future research or personal planning documents.
- Checked copied Git blob identities against the source; retained historical bytes and paths needed by the analysis scripts.
- Screened selected text with limited credential-format and personal-local-path patterns. This is not a comprehensive secrets or privacy audit.
- Inspected archived qualification acceptance and mutant results, fit/check records and participant-4 report. Recounted all 386 historical model capture rows using completed execution keys; generated a minimized projection. Checked the corrected denominator and restricted/below-floor set equality.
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
| Confirmation archive | 12 eligible cells; 0 sine15 and clip monotonicity violations; 74 sine5 violations; 965/42/64 status counts |
| Reader-facing navigation | 53/53 local links resolve across 10 new documents; archived source-only links are outside this count |

SHA-256 recomputed over the fetched UTF-8 artifact bytes with a hash implementation checked against the standard empty-string and abc vectors. All four confirmation preregistration inputs matched the recorded values: accepted amendment, confirmation script, pilot script, and archived fit JSON. The pilot input contract and development-inventory CSV also matched their recorded hashes. These identity checks cannot independently prove when a human first accessed a dataset. Raw recordings and external feature CSVs were not inspected or rerun.

## Required before public release

- [ ] Fresh checkout; run contract validation, curated unit tests, and planted-fault qualification. Record actual Python/package versions and exact destination commit; preserve any failures.
- [x] Verify actual SHA-256 against the preregistration and report; check original source manifest and relative links in the reader-facing documents. Completed on the curated import at `65320971657ba34d06bfce4af3abb20126ca7eb5`.
- [ ] Reproduce the historical signal analysis if claiming fresh reproduction; otherwise keep the clear archive-only label. Preserve external data and feature-output restrictions.
- [ ] Review all selected content and derived projection for credentials, personal information, rights and publication suitability. Pattern screening is not proof of absence.
- [ ] Owner selects and supplies repository code/document license; verify dependency and third-party terms; do not presume project license from dataset CC BY 4.0.
- [ ] Owner approves visibility change. No release or general-purpose validation claim until gates appropriate to that claim are met.

The original research repository is unchanged. No new model inference, dataset inspection, hardware experiment or independent clinical review occurred during curation.
