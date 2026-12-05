# Reproduction guide

## 1. Offline software-only checks

Run from the repository root with Python 3.14.5; other versions are untested. All steps passed on 2026-12-05 in CI and on macOS ([record](VERIFICATION.md)), using the same install as the [CI workflow](.github/workflows/release-preflight.yml). The catalog-discrimination step and its 9 tests were added afterwards and have passed locally only. The test-quality checks are in [test quality](docs/test-quality.md#reproduce).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c requirements-dev.lock 'jsonschema[format-nongpl]==4.26.0'
.venv/bin/python validate_contracts.py
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python run_reference_loop.py --profile ambiguous_grasp --pretty
.venv/bin/python run_oracle_qualification.py --output /tmp/dbv-s2a-new.json
.venv/bin/python -m evaluation_design.catalog_discrimination
```

Compare the new qualification report with [historical evidence](evidence/rerun-attempt-01-s2a-report.json): acceptance checks, case count, baseline failures, mutant IDs and detection expectations; do not overwrite archived evidence. No model API or hardware is involved.

## 2. Read-only evidence audit

The [claim ledger](evidence/README.md) identifies the input JSON for each reported result. Use the source manifest to check original Git blob identity with `git hash-object PATH`. For the preregistration, hash the exact file bytes with `shasum -a 256 FILE` (macOS) or `sha256sum FILE` (Linux). Compare the four values with [preregistration](docs/grabmyo-p4-confirmation-preregistration.md) and the confirmation JSON. These checks verify artifact identity, not the timing claim independently of source history.

The model projection can be analyzed without a model: select stage=calibration, retain the last completed row per execution_key, select route=reasoner, then tabulate goal/intent/raw_outcome and compare cage_restricted to quality_score < 0.7. Include incomplete attempts in the capture census, not the model denominator.

## 3. Optional historical signal-analysis reproduction

These steps need the EMG analysis packages: `.venv/bin/python -m pip install -r requirements-dev.txt`. Obtain [GRABMyo 1.1.0](https://physionet.org/content/grabmyo/1.1.0/) through its documented public release. Use distinct external directories for development and confirmation; never overwrite original reports. The downloader checks release SHA-256 sums. It selects participants 1–3 by default, or only 4 when invoked with argument 4. Do not extend selection to 5–43 for this historical analysis.

```sh
export GRABMYO_DATA="$(cd .. && pwd)/dbv-grabmyo-development"
.venv/bin/python analysis/grabmyo_download_development.py
.venv/bin/python -m unittest discover -s analysis -p test_grabmyo_pilot.py -v
.venv/bin/python analysis/grabmyo_development_calibration.py fit --data "$GRABMYO_DATA" --output /tmp/dbv-grabmyo-new/fit.json
.venv/bin/python analysis/grabmyo_development_calibration.py check --data "$GRABMYO_DATA" --fit-report /tmp/dbv-grabmyo-new/fit.json --output /tmp/dbv-grabmyo-new/check.json
```

For participant 4, the existing confirmation script references the **archived** fit JSON and unchanged pilot feature code:

```sh
export GRABMYO_DATA="$(cd .. && pwd)/dbv-grabmyo-confirmation"
.venv/bin/python analysis/grabmyo_download_development.py 4
.venv/bin/python analysis/grabmyo_p4_confirmation.py --data "$GRABMYO_DATA" --output /tmp/dbv-p4-new/confirmation.json
```

Participant 4 has already been analyzed, so this repeats an old check; it is not a new confirmation. If results differ, do not retune; report the difference. Keep new outputs apart from the archived reports, and note your environment and the archive hashes. Compare counts, features, thresholds and check results. Do not expect regenerated files to have the same hash as the archived ones. Two inputs are not distributed: the original feature CSVs, and the original participant-4 download list (its hash is in the confirmation JSON).
