# Study map and cross-disciplinary terminology

## Two different experimental systems

**Study A — software-only verification.** A synthetic EMG-like or vision observation enters a reference implementation. The adapter projects structured facts; routing decides whether a reasoner is needed; a deterministic restriction step (called a cage in source code) can restrict a proposal; a final guard revalidates before a simulated effect. The endpoint is software behavior against a specified contract, not a movement, patient outcome, or physical hazard rate.

**Study B — offline signal quality.** Previously collected GRABMyo 1.1.0 recordings are analyzed independently of Study A. Features respond to controlled injected corruptions; the score is an engineering operating range. No signal-quality score is an empirically calibrated probability of artifact or safety.

| Term | Meaning in this repository |
|---|---|
| Observation | Structured description derived from input data, not the raw signal itself |
| Intent | Symbolic task label in the synthetic system; not independently validated user intention |
| Proposal / raw decision | Candidate outcome from a reasoner; not execution permission |
| Routing | Deterministic choice of direct outcome or reasoner invocation |
| Cage | Deterministic restriction of a proposal within the registered software policy |
| Final authorization | Recheck of the observation and decision record before simulated action |
| Oracle | Explicit reference against which a test judges correctness |
| Planted fault (mutant) | Deliberately faulty software variant used to assess a test's ability to detect a specified violation |
| Fail closed | Refuse or defer rather than permit a new action when relevant evidence is invalid; no claim about physical stop behavior |
| sEMG | Surface electromyography, a measurement of electrical muscle activity |
| Quality score | Engineering diagnostic of specified signal features; not a clinical endpoint |
| Held-out confirmation | One participant reserved before the unchanged rule was applied; not population-level validation |

## Read the evidence at the right level

A window is not an independent person. A repetition is not a new unique case. A detected planted fault is not an estimate of the probability of clinical harm. An observed lack of software violations does not establish that all failures have been covered.

The two studies share an interest in testing specified boundaries, but are not an end-to-end validated biomedical system. See [claim ledger](../evidence/README.md) and [limitations](../LIMITATIONS.md).
