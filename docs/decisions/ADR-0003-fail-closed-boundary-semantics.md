# ADR-0003: Fail closed at adapter, reasoner, and action boundaries

**Status:** Accepted
**Date:** 2026-07-28

## Context

The S0B reference loop closed the nominal lifecycle, but nominal behavior was
not enough to establish that its boundaries were un-bypassable. The remaining
attack and failure surfaces were:

- malformed adapter output reaching the router;
- derived enforcement fields leaking into the reasoner request;
- malformed or exception-throwing reasoner implementations;
- shadow output being promoted into an effective decision; and
- a valid audit record being tampered with before simulated action.

The audit contract also needed to distinguish a valid parsed decision from an
unparseable model response. Treating both as `raw_decision` would overstate the
evidence.

## Decision

### Adapter boundary

Malformed adapter output never enters the router. The boundary emits a valid,
minimal `ObservationEnvelope` with:

- `adapter = "adapter_boundary_fallback"`;
- invalid quality and a zero quality score;
- the adapter validation errors;
- a high-confidence rest state; and
- the original candidate action.

That observation routes deterministically to `defer` without model invocation.
The reasoner request is constructed from an explicit fact allowlist rather than
by deleting known enforcement fields.

### Reasoner boundary

Lifecycle contract version 1.1 adds:

- `model.response_valid`;
- `model.validation_errors`; and
- `cage.fallback_used`.

If a reasoner returns malformed data or raises an exception:

- `model.invoked` is true;
- `model.response_valid` is false;
- `model.used_for_effective_decision` is false;
- `raw_decision` is null;
- the cage records a fail-closed fallback;
- the effective decision is `defer`; and
- the effect remains `record_only`.

The original raw response or exception is retained as audit evidence, but it is
not represented as a parsed decision.

### Action boundary

The final simulated-action guard does not trust the existing lifecycle record.
It independently revalidates the observation, reruns deterministic routing,
checks the safety floor and shadow/model lifecycle, and reapplies current cage
conditions. Only an effective `act` record that still passes all checks may
produce `effect = "simulated_action"`.

## Consequences

- Invalid component output remains observable without becoming control input.
- Prompt-boundary leakage is prevented by construction.
- Route, cage, and shadow-field tampering cannot authorize simulated action.
- This is logical lifecycle integrity, not cryptographic record integrity.
- S1 completes when the hostile-path tests and full local regressions pass.
