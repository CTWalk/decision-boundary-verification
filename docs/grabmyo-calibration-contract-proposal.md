# GRABMyo development input contract — proposal for #3

**2026-09-20; owner accepted this provisional pilot before fitting.** The
[calibration plan](plan-grabmyo-calibration.md) owns the calibration and reserves
the signal contract and replacement feature for the owner. This proposal makes
those choices reviewable. It does not change the experiment, production adapter,
intent boundary or any routing threshold.

## Declaration before analysis

- Source: GRABMyo 1.1.0; development participants 1–3, all three sessions.
- Fit/design: participants 1–2. Check: participant 3, all sessions, one unchanged
  application after rule selection. Participants 4–43 remain blind.
- Prior known exposure: participant 1/session 1/gestures 16 and 17/trial 1,
  the recorded feasibility pair. No claim that participant 1 is untouched.
  Participant 3 is reserved before this session's signal/header inspection.
- Downloading and checking bytes against release hashes does not inspect the
  signal numerically. Signals stay outside git; the downloader writes the full
  selected-file inventory there. No newly promoted participant is allowed.

## Proposed Step-3 contract

| Choice | Exact proposal and reason |
|---|---|
| Windows | 2 seconds (4096 samples), 1-second increment. At 2048 Hz use starts 1024, 3072 and 5120 in each 10240-sample record: three complete windows inside a 0.5-second inset at both ends. This gives 0.5-Hz spectral bins. |
| Transition limitation | Never concatenate trials. Exclude the first/last 0.5 seconds and windows crossing record boundaries. These are recording-boundary insets, **not verified movement-onset exclusions**: no within-record onset labels have been established. Do not close protocol item 5 for the intent experiment on this proxy alone. |
| Channels | Select by exact header names F1–F16 and W1–W12, report each group separately; exclude U1–U4. Missing/duplicate names, wrong units/rate/length, or non-finite values exclude the whole affected record with its reason. |
| Units | WFDB physical `p_signal`, mV; no per-record or per-subject normalization. Raw-count rail occupancy is a storage diagnostic only. |
| Filtering | No added filter. Remove each window's mean for the spectral estimate only; no high-pass cleanup before the diagnostic. No filter state or startup samples. A later intent filter remains a separate contract choice. |
| Spectrum | Per channel: SciPy Welch, periodic Hann, `nperseg=4096`, `noverlap=0`, `nfft=4096`, `detrend='constant'`, `scaling='density'`. One segment per analysis window. Mean PSD over channels within each named group. No claim of within-window Welch variance reduction. |
| Integration | Sum selected PSD bins × 0.5 Hz: [0.5,10), [10,20), [20,450]. Endpoints follow those intervals exactly. This differs from the historical feasibility trapezoids and will be labelled as such. |
| Numerical policy | Float64 calculations; no rounding before comparisons. A zero/non-finite denominator makes the candidate undefined, counted explicitly; no epsilon selected after seeing results. |
| Reference classes | Gesture 17 is rest; all others are active for descriptive reporting. Gesture identity is not a feature-selection target. No intent recognition or tuning of `0.06` occurs. |

## Predeclared candidate and fitting proposal

These are candidate engineering diagnostics, not validated natural-artifact
detectors. Acceptance of this proposal permits a development pilot, not a
positive result or automatic closure of item 1.

1. **Legacy audit only:** per-channel storage counts divided by 32768 to expose
   the old clipping/jump/score/status mismatch. Label these as encoding-scale
   diagnostics; do not use this scaling for the physical-valued candidates.
2. **Exploratory ratio:** `P[10,20) / P[20,450]`.
3. **Explicit PSD-excess variant:** for group PSD `S(f)`, define
   `B(f)=(f/20)*mean(S(f) for 20<=f<40)`. Integrate
   `max(S(f)-B(f),0)` over [10,20), divide by `P[20,450]`.
   This is a proposed background approximation inspired by the plan's
   PSD-excess family; it is **not a reproduced published SM-ratio formula**.
   Keep [0.5,10) as a separate observation outside the nominal hardware band.
4. **Clipping proxy:** fraction of samples in constant-valued runs of at least
   three samples, per channel, then mean across each group. Equality is exact
   on physical values decoded from stored counts. This can detect injected
   plateaus but cannot establish hardware saturation from record scaling.

For each fit window, inject separately (never combine): 5-Hz and 15-Hz sine
contamination with amplitudes 0, 0.5, 1 and 2 times the channel's unmodified
demeaned RMS; hard clipping at infinite, 2, 1 and 0.5 times that RMS around its
unmodified mean. Phase is fixed at zero relative to window start. The local
RMS defines a controlled perturbation dose only; it does not normalize the
input or select a threshold. Zero-RMS windows are reported separately.

Eligibility requires finite computability in every included fit
participant/session/group cell, and nondecreasing median responses at each
dose in every cell, with a strict rise from zero to highest dose. Report the
fraction of individual windows violating monotonicity as well. The excess
candidate's eligibility uses 15-Hz injection; 5-Hz is a separate passband-limit
diagnostic. The plateau candidate uses clipping. Do not silently substitute
the exploratory ratio if the excess candidate fails.

If eligible, propose the weighted 95th and 99th percentiles of unmodified
fit-window scores as operating-range boundaries for each candidate and group.
Each participant receives half the weight, each session a third within that
participant; windows divide their cell weight equally. Quantiles are the
smallest observed value whose cumulative weight reaches the requested level.
These cutoffs describe fit-data operating ranges, **not known clean/dirty
separation**. Retain ties; if the two cutoffs coincide, report an unusable
three-level rule rather than inventing a gap.

For review only, a monotone proxy score could map values at/below the 95th
percentile to 1, values between the cutoffs linearly toward 0, and values
at/above the 99th percentile to 0; take the minimum over the two eligible
diagnostics and groups. Its `0.5/0.85` status boundaries and interaction with
the five routing thresholds require explicit assessment. If a needed
diagnostic is ineligible, no combined quality score is proposed as calibrated.

The participant-3 check reports the identical distributions, exclusions,
monotonicity and status rates using frozen fit values. Failure remains failure;
retuning consumes the holdout and requires an amendment. Record script/config
hashes before opening check data. Do not silently claim that healthy-subject
quality engineering establishes residual-limb intent or natural-artifact
sensitivity.

## Acceptance record

On 2026-09-20 the owner selected the recommended provisional pilot after being
offered this contract, the fit/check split and the alternative of preparation
without fitting. This authorizes the standalone development pilot, not final
production integration or automatic closure of protocol item 1.
The 2-second window is appropriate for the bounded offline diagnostic; it is
not proposed as a real-time control latency. Onset exclusion for the later
intent comparison and a defensible natural-artifact interpretation remain
explicit review items regardless of whether this pilot succeeds.
