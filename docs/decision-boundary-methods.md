# Software-only decision-boundary qualification

## Question and system

Can registered test cases and relations distinguish a correct software reference loop from deliberately faulty variants? The controlled system is the [reference loop](../reference_loop/). It uses synthetic data and a deterministic context reasoner stub. The [lifecycle schema](../contracts/decision-lifecycle.schema.json) checks structure; [semantic validation](../validate_contracts.py) adds cross-field requirements. The reference loop never drives physical hardware.

1. Adapter creates native facts and a shared control projection; invalid observations fail closed.
2. The deterministic router handles clear action/defer paths and sends ambiguous cases to the reasoner.
3. The reasoner returns a proposal. A shadow result is observational only.
4. The deterministic cage may restrict an act proposal. The final guard separately reconstructs and checks authorization before simulated action.
5. The record preserves reasons, raw and effective decisions, and the effect.

The final guard recomputes routing and the cage with the same functions (`reference_loop/guards.py:283,385`). It therefore detects a tampered or inconsistent record, not a defect inside those functions. [ADR-0003](decisions/ADR-0003-fail-closed-boundary-semantics.md) (archived) calls the boundary "un-bypassable" and failures "prevented by construction"; read that as a design intent backed by the 12 planted faults and the tests, not as a proof. The [routing policy](../reference_loop/routing.py) defines synthetic numerical thresholds; these are not the real-signal calibration rule. [ADR-0003](decisions/ADR-0003-fail-closed-boundary-semantics.md) records failure handling.

## Reference and qualification design

[Catalog 1.1.0](../oracle_qualification/catalog.json) declares requirements, 18 unique cases, five relations, 12 component variants, seven critical variants, and the expected detections. The code calls the cases and faulty variants "pre-registered" (`oracle_qualification/mutants.py:1`). No archived timestamp shows the catalog was written before the faults; both enter this repository in one import commit. Repeated executions are not counted as additional unique cases. The catalog amendment removed a tautological attribution criterion and preserves its reason.

Qualification tests cover boundaries, invariance to untrusted input, metamorphic relationships, repeated-state consistency, and differential behavior against known faults. The baseline must pass; the registered expected detections and critical detections must occur; retention criteria are distinct from mutant detection. The archived test `test_catalog_is_complete_and_pre_registered` (`tests/test_oracle_qualification.py:19`) only validates the catalog structure and counts its entries; despite its name, it does not check when anything was registered.

## Historical outcome

The [archived report](../evidence/rerun-attempt-01-s2a-report.json) records PASS, 23 baseline executions, zero baseline failures, 12/12 detected variants, 7/7 critical variants, 18/18 retained cases and 16/18 cases detecting at least one mutant. One author wrote the system, the faults and the tests, so 12/12 shows the harness works as designed, not that it finds faults nobody anticipated.

## Subsequent defect and correction

The source project later found that a synchronous in-process reasoner could mutate shared nested input state. The current [pipeline](../reference_loop/pipeline.py) constructs detached requests and detects callback mutation; [safety-boundary tests](../tests/test_safety_boundaries.py) exercise mutation, exceptions and shadow behavior. None of the original 12 planted faults covered this defect. The 37 tests in the CI rerun passed; 9 catalog-check tests and 27 model-run driver tests added since then pass locally ([record](../VERIFICATION.md)). Asynchronous reasoners were not tested.

See [Reproduction guide](../REPRODUCE.md) for executable checks, and [limitations](../LIMITATIONS.md) for the scope.
