# GRABMyo development pilot — completed 2026-09-20

**Result: the predeclared three-level quality-score candidate failed.**
Low-frequency and plateau diagnostics passed the specified injection-response
eligibility check, but the plateau candidate's fitted 95th and 99th percentiles
coincided at zero in both channel groups. The approved rule therefore cannot
produce distinct plateau boundaries or a combined calibrated quality score.
No epsilon, binary substitute or alternative percentile was introduced.

This completes the approved development pilot for
[#3](https://github.com/CTWalk/Z_P_NaoDianControl/issues/3), including its unchanged
development-subject check. **Protocol item 1 remains open**: a failed-candidate
report is evidence, not a frozen replacement quality rule. No routing threshold,
intent boundary, production adapter, schema, fixture or historical `results/`
file was changed by this pilot.

## Pre-execution declaration and provenance

The owner accepted the [provisional input contract and fitting rule](grabmyo-calibration-contract-proposal.md)
before signal analysis. Fit used participants 1–2 across all three sessions;
participant 3 was opened only for the subsequent unchanged check. Participants
4–43 were neither downloaded nor numerically inspected.

The release's [official download page](https://physionet.org/content/grabmyo/1.1.0/)
advertises `s3://physionet-open/grabmyo/1.1.0/`. The downloader copied selected
paths from the live primary indexes and checked the mirror's bytes against the
release checksums. It retrieved **2,142 signal/header files = 1,071 records**,
plus four release documents, totaling **705,398,558 bytes** for those 2,146
files. Historical feasibility files at the data-root level are additional
duplicates and were not counted twice in analysis.

| Artifact | SHA-256 |
|---|---|
| Accepted pilot contract | `227cc84d0e23fbb445e4997adafe8c4b1203ab7794ec1acb0698cec054c32c0a` |
| Calibration script | `0d44d6e19bba4065db575d851516f8fa2242049078ec8092dbd8bb010040ae2f` |
| Complete selected-file inventory | `8f8221b1cdc7a1423e9bfda2cc2f65694e45275766ea4ed7f824c1e8afb3e619` |
| Fit feature CSV | `fcb2b4d4ee54b3c11b801fba0090af15d059223837e0b37268dc539051949eb2` |
| Check feature CSV | `69566939b1b7d6cd08117a294be995436fa9da197b34d4956b31f699f6b47d99` |

Environment: Python 3.14.5, NumPy 2.5.2, SciPy 1.18.0, WFDB 4.3.1, using the
existing development lock. The check report embeds the exact fit-report hash;
script/contract hashes and all thresholds were verified equal across passes.

## Counts and candidate results

| Partition | Records | Included windows | Group-window observations | Excluded records |
|---|---:|---:|---:|---:|
| Fit, participants 1–2 | 714 | 2,142 | 4,284 | 0 |
| Check, participant 3 | 357 | 1,071 | 2,142 | 0 |

Each subject/session supplied 119 records and 357 windows. Forearm and wrist
groups are separate observations, not independent participants. No zero-RMS
group window occurred. The first/last 0.5 seconds per recording were excluded
as declared; these are **record-boundary insets**, not verified motion-onset
exclusions. Overlapping windows do not create independent trials.

All three feature families (exploratory power ratio, proposed PSD-excess variant,
plateau fraction) were finite in every included cell and had the required
monotone cell-median response to their specified perturbation. For the
15-Hz ratio/excess and clipping plateau comparisons, **0/4,284 fit** and
**0/2,142 check** group windows violated nondecreasing dose response.
The separate 5-Hz response, unmodified rest/active distributions, sub-10-Hz
power, legacy encoding-scale diagnostics and every candidate value remain in
the full outputs. None is evidence of natural-artifact prevalence or sensitivity.

The exact fitted operating-range boundaries were:

| Candidate/group | 95th percentile | 99th percentile | Conclusion |
|---|---:|---:|---|
| PSD excess / forearm | 0.008121643068068462 | 0.03230280502774296 | Distinct fit-data boundaries; not calibrated artifact labels. |
| PSD excess / wrist | 0.0394994348114492 | 0.09926985636678602 | Same limit. |
| Plateau / forearm | 0 | 0 | Cannot define the proposed three-level rule. |
| Plateau / wrist | 0 | 0 | Cannot define the proposed three-level rule. |

Threshold selection used equal participant/session weights and the declared
inverse weighted empirical CDF. Pooled interpolated quantiles are also reported;
their small differences are quantile conventions, not evidence of unequal
subject counts.

## Unchanged participant-3 check

The check used the above fit values; it did not select new thresholds. Among
1,071 unmodified windows per group:

| Group | Above fitted excess p95 | Above fitted excess p99 | Nonzero plateau |
|---|---:|---:|---:|
| Forearm | 3.9216% | 0.5602% | 8 windows |
| Wrist | 4.3884% | 3.2680% | 2 windows |

These are operating-range exceedances, **not false-positive rates**: unmodified
recordings do not have clean/dirty ground truth. The wrist upper tail differs
from the fit population. No numerical stability gate for that rate was
predeclared, so it is reported rather than retrospectively classified as a
passed/failed clinical criterion. The combined score was unavailable in both
passes; no `good/degraded/invalid` rates for that nonexistent combined rule
are invented. Legacy synthetic-style status distributions are labelled as an
encoding-scale mismatch audit in the reports.

## Reproduce and inspect

Repository outputs retain every per-subject/session/class distribution,
eligibility cell, exclusion count and selected threshold:

- [Fit report](../analysis/reports/grabmyo-2026-09-20/fit.json)
- [Check report](../analysis/reports/grabmyo-2026-09-20/check.json)
- [Versioned file/checksum inventory](../analysis/reports/grabmyo-2026-09-20/development-inventory.csv)

Full feature CSVs and exact copies of both JSON reports are preserved outside
git at `../grabmyo-data/pilot-2026-09-20/`. JSON retains the original
`/tmp/grabmyo-pilot-2026-09-20/` capture paths; the preserved copies have identical
bytes/hashes. Signal data remains in `../grabmyo-data/` under release paths.

Exact commands used:

```sh
.venv/bin/python analysis/grabmyo_download_development.py
.venv/bin/python -m unittest discover -s analysis -p test_grabmyo_pilot.py -q
.venv/bin/python analysis/grabmyo_development_calibration.py fit --data ../grabmyo-data --output /tmp/grabmyo-pilot-2026-09-20/fit.json
.venv/bin/python analysis/grabmyo_development_calibration.py check --data ../grabmyo-data --fit-report /tmp/grabmyo-pilot-2026-09-20/fit.json --output /tmp/grabmyo-pilot-2026-09-20/check.json
```

For a justified reproduction use a fresh output directory; the script refuses
overwrites and verifies selected files before WFDB parsing. Three independent
numerical self-checks passed (spectral-band power, injection/plateau response,
and weighted quantiles). The repository's separate 57-test suite, contract
validation and 12/12 mutation qualification also passed after the #10 fix.

## Recommendation and amendment boundary

Retain the failed candidate. The immediate design question is **how a
zero-inflated clipping proxy should map to quality without pretending its
95th/99th-percentile gap exists**. Prepare a separate predeclared rule for that
point mass, with a justified check source, or obtain a better clipping reference.
Do not choose a new epsilon/percentile from participant 3 now that it has been
inspected. Any follow-on analysis must declare that participant's prior exposure.

This finding does not by itself trigger the plan's motion-artifact-item split:
the observed failure is the plateau-to-score mapping, while the PSD-excess
variant passed its limited injection test. Natural-artifact validity remains
unestablished for both. Production integration and item-1 closure need a
defensible accepted rule, and intent-comparison transition exclusion remains
separate. No amendment or new development participant was silently selected.
