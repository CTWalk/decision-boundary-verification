# Quality-rule amendment for review — 2026-09-22

> **2026-12-05 owner decision: ACCEPTED as written**, including the
> participant-4 reservation and the stop-on-failure rule. Pre-registration
> hashes are in [`grabmyo-p4-confirmation-preregistration.md`](grabmyo-p4-confirmation-preregistration.md),
> recorded before any participant-4 byte was fetched. The "proposal only"
> line below is superseded by this marker.

**Proposal only; not accepted, fitted, checked or integrated.** The completed
[September 20 pilot](grabmyo-development-pilot-2026-09-20.md) satisfies #3's
failed-candidate reporting path. It does not close protocol §11 item 1.
This is a possible next calibration pass, not a requirement to keep #3 open.

> **2026-10-01 read-only preparation check:** arithmetic application of the
> proposed rule to the **already archived participants 1–2 fit features** found
> 0 increasing-score sequences among 2,142 15-Hz and 2,142 clipping sequences.
> Among 2,142 unmodified windows the proposed labels were 1,997 good, 48
> degraded and 97 invalid. No feature, cutoff or proposal parameter changed.
> This is not a new fit, a held-out confirmation or acceptance of the rule.
> Participant 4 remains untouched. The original statement “not checked” above
> is superseded only for this arithmetic preparation check.
>
> Input: external `pilot-2026-09-20/fit.csv`, SHA-256
> `fcb2b4d4ee54b3c11b801fba0090af15d059223837e0b37268dc539051949eb2`.
> Use the original fit JSON's exact thresholds. For every
> `(record, start, perturbation, dose)` pair, calculate each group's proposed
> score below, take `min(F,W)`, and count any adjacent-dose increase among
> doses 0–3. Count unmodified statuses once, using the sine15/dose-0 rows.
> Both groups and all four doses were present in every included sequence.
> This reports only the registered doses: smaller or combined perturbations
> can behave differently; adding a sine can remove exact-equality plateaus.

## Reason and exact change

The accepted pilot's plateau p95 and p99 were both zero in both channel
groups. Preserve that failure. A rare binary condition need not support two
distinct quantiles. Recommend testing a separate, conservative plateau veto:

- Keep the accepted contract's windows, channels, physical units, spectrum,
  PSD-excess formula, exact-equality plateau runs of at least three samples,
  invalid-input handling and independent perturbations unchanged.
- Keep the **exact** forearm/wrist PSD-excess p95/p99 values in
  `analysis/reports/grabmyo-2026-09-20/fit.json`; never refit them on participant
  3 or a new confirmation participant.
- For each group, excess at/below p95 gives score 1; at/above p99 gives 0;
  otherwise score is `(p99 - excess) / (p99 - p95)`.
- Any positive plateau fraction in either group makes the window score 0,
  with reason `plateau_detected`. Otherwise use the smaller excess score.
  Undefined/non-finite inputs remain invalid, never a permissive score.
- Preserve the proposed status mapping: score < 0.5 is invalid; score
  >= 0.5 and < 0.85 is degraded; score >= 0.85 is good. These remain engineering
  operating ranges, not calibrated probabilities or clean/artifact labels.

The veto detects the registered plateau pattern. It does **not** establish
hardware saturation: quantization or a naturally constant segment can also
produce equality. Its conservative rejection cost must be reported. No
natural-artifact sensitivity or specificity can be estimated from these data.
No new tolerance, minimum run length, cutoff or routing threshold is selected.

## Prospective confirmation and stopping rule

Participants 1–2 remain fitting data. Participant 3 has been inspected and is
descriptive development data from now on; it cannot be a fresh confirmation.
Subject to explicit owner acceptance, reserve **participant 4, sessions 1–3**
(357 records) for one unchanged confirmation. Participants **5–43 remain
blind**. Do not acquire or inspect participant-4 headers/signals before that
acceptance, including downloading records merely to try the amendment.

Before opening those data, record the accepted amendment hash, analysis-script
hash and reused fit JSON hash. Use release checksums and the original three
windows per record. No new fit or adaptive selection occurs.

Predeclare the following engineering checks:

1. Report every selected record, exclusion and exclusion reason. Any missing
   or invalid record prevents a complete-confirmation claim; do not silently
   replace it or promote another participant.
2. Require finite computability and the original dose-median eligibility rule
   in every participant/session/group cell for excess under 15-Hz injection
   and plateau fraction under clipping. Report 5-Hz results separately.
3. Require the combined score to be nonincreasing across each ordered 15-Hz
   and clipping dose for every computable window. Report every violation;
   any violation fails this engineering check. Report zero-RMS cases without
   disguising undefined perturbations as successful checks.
4. Report unmodified good/degraded/invalid rates, plateau-veto rate and
   excess-cutoff exceedances per session/group. Report changes from the
   exposed development data descriptively, without choosing a pass threshold
   after observing them. These rates are not false-positive rates.
5. Stop after the unchanged confirmation. Preserve a failure; do not change
   parameters, rerun a revised rule against participant 4 as a holdout or
   inspect participant 5 to seek a passing result.

Passing these checks would support only a reproducible, monotone response to
the declared injected corruptions. The owner still decides whether that
bounded interpretation and observed rejection burden justify the experiment's
quality rule. It would not automatically close item 1, solve movement-onset
exclusion, validate intent recognition or authorize comparison execution.

## Decision required

Recommend this **bounded confirmation**, if continuing calibration is desired,
because it directly addresses the observed quantile degeneracy while retaining
the fitted spectral cutoffs. The alternative is to accept #3 as completed with
a failed candidate and leave item 1 blocked without consuming another subject.

The [calibration plan](plan-grabmyo-calibration.md) explicitly reserves the
signal contract, replacement feature and item-1 conclusion to the owner and
prohibits silently changing the blind split. That is why this changed rule and
participant-4 reservation need a new decision; the original pilot acceptance
does not cover them. No acceptance has been inferred from “continue”.
