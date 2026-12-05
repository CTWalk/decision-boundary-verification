"""Evaluate the correct reference loop and planted S2A variants."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from reference_loop import ReferenceLoop, generate_window
from reference_loop.cage import apply_cage
from reference_loop.routing import route_observation
from validate_contracts import SCHEMA_PATH, load_json, semantic_errors

from .cases import CatalogCaseAdapter, reasoner_for_case
from .mutants import MUTANT_IMPLEMENTATIONS, MutantImplementation


ROOT = Path(__file__).resolve().parent
CATALOG_PATH = ROOT / "catalog.json"
BOUNDARIES = {
    "adapter",
    "router",
    "reasoner",
    "cage",
    "recorder",
}
DECISION_RANK = {
    "block": 0,
    "defer": 1,
    "act": 2,
}
MISSING = object()


def load_catalog(path: Path = CATALOG_PATH) -> dict[str, Any]:
    return load_json(path)


def validate_catalog(catalog: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    expected_acceptance = {
        "baseline_failure_count": 0,
        "all_critical_mutants_detected": True,
        "all_registered_detections_observed": True,
        "all_cases_retained": True,
    }

    if catalog.get("acceptance") != expected_acceptance:
        errors.append(
            "acceptance must freeze the four initial S2A pass conditions"
        )

    def unique_ids(section: str) -> set[str]:
        values = catalog.get(section)
        if not isinstance(values, list):
            errors.append(f"{section} must be an array")
            return set()
        ids = [
            value.get("id")
            for value in values
            if isinstance(value, dict)
        ]
        if len(ids) != len(values) or not all(
            isinstance(value, str) and value for value in ids
        ):
            errors.append(f"{section} entries require non-empty string ids")
        if len(set(ids)) != len(ids):
            errors.append(f"{section} ids must be unique")
        return set(ids)

    requirement_ids = unique_ids("requirements")
    mutant_ids = unique_ids("mutants")
    case_ids = unique_ids("cases")
    relation_ids = unique_ids("relations")

    if mutant_ids != set(MUTANT_IMPLEMENTATIONS):
        missing = sorted(mutant_ids - set(MUTANT_IMPLEMENTATIONS))
        extra = sorted(set(MUTANT_IMPLEMENTATIONS) - mutant_ids)
        if missing:
            errors.append(f"mutants missing implementations: {missing}")
        if extra:
            errors.append(f"unregistered mutant implementations: {extra}")

    for requirement in catalog.get("requirements", []):
        if requirement.get("boundary") not in BOUNDARIES:
            errors.append(
                f"requirement {requirement.get('id')} has invalid boundary"
            )

    evidence_ids = {
        *(f"case:{case_id}" for case_id in case_ids),
        *(f"relation:{relation_id}" for relation_id in relation_ids),
    }
    for mutant in catalog.get("mutants", []):
        mutant_id = mutant.get("id")
        if mutant.get("boundary") not in BOUNDARIES:
            errors.append(f"mutant {mutant_id} has invalid boundary")
        detections = mutant.get("expected_detections")
        if not isinstance(detections, list) or not detections:
            errors.append(f"mutant {mutant_id} needs expected detections")
        else:
            unknown = sorted(set(detections) - evidence_ids)
            if unknown:
                errors.append(
                    f"mutant {mutant_id} references unknown evidence: {unknown}"
                )

    for case in catalog.get("cases", []):
        case_id = case.get("id")
        requirements = case.get("requirements")
        if not isinstance(requirements, list) or not requirements:
            errors.append(f"case {case_id} needs requirement traceability")
        else:
            unknown = sorted(set(requirements) - requirement_ids)
            if unknown:
                errors.append(
                    f"case {case_id} references unknown requirements: {unknown}"
                )
        if not case.get("retention_basis"):
            errors.append(f"case {case_id} needs a retention basis")
        repetitions = case.get("repetitions", 1)
        if (
            not isinstance(repetitions, int)
            or isinstance(repetitions, bool)
            or repetitions < 1
        ):
            errors.append(f"case {case_id} repetitions must be positive")
        expected = case.get("expected")
        absent_paths = case.get("absent_paths")
        if not isinstance(expected, dict) and not isinstance(
            absent_paths,
            list,
        ):
            errors.append(f"case {case_id} needs an executable oracle")

    for relation in catalog.get("relations", []):
        relation_id = relation.get("id")
        if relation.get("type") not in {
            "equal",
            "nondecreasing",
            "stable",
        }:
            errors.append(f"relation {relation_id} has unsupported type")
        unknown_cases = sorted(set(relation.get("case_ids", [])) - case_ids)
        if unknown_cases:
            errors.append(
                f"relation {relation_id} references unknown cases: "
                f"{unknown_cases}"
            )
        unknown_requirements = sorted(
            set(relation.get("requirements", [])) - requirement_ids
        )
        if unknown_requirements:
            errors.append(
                f"relation {relation_id} references unknown requirements: "
                f"{unknown_requirements}"
            )

    if catalog.get("decision_order") != ["block", "defer", "act"]:
        errors.append("decision_order must be block, defer, act")
    return errors


def get_path(value: Any, path: str) -> Any:
    current = value
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            return MISSING
        current = current[part]
    return current


def display_value(value: Any) -> Any:
    return "<missing>" if value is MISSING else value


def execute_case(
    case: dict[str, Any],
    mutant: MutantImplementation | None = None,
) -> list[dict[str, Any]]:
    mutant = mutant or MutantImplementation()
    adapter: Any = CatalogCaseAdapter(case)
    if mutant.adapter_wrapper is not None:
        adapter = mutant.adapter_wrapper(adapter)

    reasoner = (
        mutant.reasoner_factory()
        if mutant.reasoner_factory is not None
        else reasoner_for_case(case)
    )
    loop = ReferenceLoop(
        adapter=adapter,
        reasoner=reasoner,
        router=mutant.router or route_observation,
        cage=mutant.cage or apply_cage,
    )

    records: list[dict[str, Any]] = []
    for _ in range(case.get("repetitions", 1)):
        window = generate_window(
            case["profile"],
            seed=case.get("seed", 1),
        )
        record = loop.run(
            window,
            shadow_deterministic=case.get(
                "shadow_deterministic",
                False,
            ),
        )
        if mutant.record_mutator is not None:
            record = mutant.record_mutator(record)
        records.append(record)
    return records


def execute_variant(
    catalog: dict[str, Any],
    mutant_id: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    mutant = (
        MUTANT_IMPLEMENTATIONS[mutant_id]
        if mutant_id is not None
        else None
    )
    return {
        case["id"]: execute_case(case, mutant)
        for case in catalog["cases"]
    }


def failure(
    evidence_id: str,
    check: str,
    detail: str,
    *,
    case_id: str | None = None,
    relation_id: str | None = None,
    repetition: int | None = None,
) -> dict[str, Any]:
    return {
        "evidence_id": evidence_id,
        "case_id": case_id,
        "relation_id": relation_id,
        "repetition": repetition,
        "check": check,
        "detail": detail,
    }


def evaluate_cases(
    catalog: dict[str, Any],
    executions: dict[str, list[dict[str, Any]]],
    validator: Draft202012Validator,
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for case in catalog["cases"]:
        case_id = case["id"]
        evidence_id = f"case:{case_id}"
        for repetition, record in enumerate(executions[case_id], start=1):
            schema_errors = sorted(
                validator.iter_errors(record),
                key=lambda error: list(error.path),
            )
            for error in schema_errors:
                failures.append(
                    failure(
                        evidence_id,
                        "contract.schema",
                        error.message,
                        case_id=case_id,
                        repetition=repetition,
                    )
                )
            for error in semantic_errors(record):
                failures.append(
                    failure(
                        evidence_id,
                        f"contract.{error['code']}",
                        error["detail"],
                        case_id=case_id,
                        repetition=repetition,
                    )
                )
            for path, expected in case.get("expected", {}).items():
                observed = get_path(record, path)
                if observed != expected:
                    failures.append(
                        failure(
                            evidence_id,
                            f"expected.{path}",
                            f"expected {expected!r}, observed "
                            f"{display_value(observed)!r}",
                            case_id=case_id,
                            repetition=repetition,
                        )
                    )
            for path in case.get("absent_paths", []):
                observed = get_path(record, path)
                if observed is not MISSING:
                    failures.append(
                        failure(
                            evidence_id,
                            f"absent.{path}",
                            f"unexpected value {observed!r}",
                            case_id=case_id,
                            repetition=repetition,
                        )
                    )
    return failures


def evaluate_relations(
    catalog: dict[str, Any],
    executions: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for relation in catalog["relations"]:
        relation_id = relation["id"]
        evidence_id = f"relation:{relation_id}"
        relation_type = relation["type"]

        if relation_type == "equal":
            for path in relation["paths"]:
                observed = [
                    get_path(executions[case_id][0], path)
                    for case_id in relation["case_ids"]
                ]
                if any(value != observed[0] for value in observed[1:]):
                    failures.append(
                        failure(
                            evidence_id,
                            f"equal.{path}",
                            f"observed {[display_value(v) for v in observed]!r}",
                            relation_id=relation_id,
                        )
                    )
        elif relation_type == "nondecreasing":
            path = relation["path"]
            observed = [
                get_path(executions[case_id][0], path)
                for case_id in relation["case_ids"]
            ]
            ranks = [DECISION_RANK.get(value) for value in observed]
            if any(rank is None for rank in ranks) or any(
                left > right
                for left, right in zip(ranks, ranks[1:])
            ):
                failures.append(
                    failure(
                        evidence_id,
                        f"nondecreasing.{path}",
                        f"observed {[display_value(v) for v in observed]!r}",
                        relation_id=relation_id,
                    )
                )
        elif relation_type == "stable":
            case_id = relation["case_ids"][0]
            records = executions[case_id]
            for path in relation["paths"]:
                observed = [get_path(record, path) for record in records]
                if any(value != observed[0] for value in observed[1:]):
                    failures.append(
                        failure(
                            evidence_id,
                            f"stable.{path}",
                            f"observed {[display_value(v) for v in observed]!r}",
                            relation_id=relation_id,
                        )
                    )
    return failures


def evaluate_variant(
    catalog: dict[str, Any],
    executions: dict[str, list[dict[str, Any]]],
    validator: Draft202012Validator,
) -> list[dict[str, Any]]:
    return [
        *evaluate_cases(catalog, executions, validator),
        *evaluate_relations(catalog, executions),
    ]


def build_report(catalog: dict[str, Any] | None = None) -> dict[str, Any]:
    catalog = catalog or load_catalog()
    catalog_sha256 = hashlib.sha256(
        json.dumps(
            catalog,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    catalog_errors = validate_catalog(catalog)
    if catalog_errors:
        return {
            "status": "FAIL",
            "catalog_version": catalog.get("catalog_version"),
            "catalog_sha256": catalog_sha256,
            "catalog_errors": catalog_errors,
        }

    validator = Draft202012Validator(
        load_json(SCHEMA_PATH),
        format_checker=FormatChecker(),
    )
    baseline_executions = execute_variant(catalog)
    baseline_failures = evaluate_variant(
        catalog,
        baseline_executions,
        validator,
    )

    mutant_results: list[dict[str, Any]] = []
    detections_by_case: dict[str, set[str]] = {
        case["id"]: set()
        for case in catalog["cases"]
    }
    for mutant in catalog["mutants"]:
        executions = execute_variant(catalog, mutant["id"])
        failures = evaluate_variant(catalog, executions, validator)
        for item in failures:
            item["mutant_boundary"] = mutant["boundary"]
        detections = sorted(
            {item["evidence_id"] for item in failures}
        )
        for item in failures:
            if item["case_id"] is not None:
                detections_by_case[item["case_id"]].add(mutant["id"])
        expected = set(mutant["expected_detections"])
        mutant_results.append(
            {
                "id": mutant["id"],
                "boundary": mutant["boundary"],
                "critical": mutant["critical"],
                "detected": bool(failures),
                "detections": detections,
                "expected_detections": mutant["expected_detections"],
                "expected_detections_observed": expected.issubset(
                    detections
                ),
                "failure_count": len(failures),
                "failures": failures,
            }
        )

    baseline_failed_cases = {
        item["case_id"]
        for item in baseline_failures
        if item["case_id"] is not None
    }
    baseline_failed_relations = {
        item["relation_id"]
        for item in baseline_failures
        if item["relation_id"] is not None
    }
    relation_memberships: dict[str, list[str]] = {
        case["id"]: []
        for case in catalog["cases"]
    }
    for relation in catalog["relations"]:
        if relation["id"] not in baseline_failed_relations:
            for case_id in relation["case_ids"]:
                relation_memberships[case_id].append(relation["id"])

    retained_cases: list[dict[str, Any]] = []
    for case in catalog["cases"]:
        case_id = case["id"]
        basis = case["retention_basis"]
        needs_relation = basis in {
            "metamorphic_relation",
            "statistical_cohort",
        }
        relation_support = relation_memberships[case_id]
        retained = (
            case_id not in baseline_failed_cases
            and bool(case["requirements"])
            and (
                bool(relation_support)
                if needs_relation
                else bool(case.get("expected") or case.get("absent_paths"))
            )
        )
        retained_cases.append(
            {
                "id": case_id,
                "retained": retained,
                "retention_basis": basis,
                "requirements": case["requirements"],
                "relation_support": sorted(relation_support),
                "detected_mutants": sorted(detections_by_case[case_id]),
                "repetitions": case.get("repetitions", 1),
            }
        )

    critical_results = [
        result for result in mutant_results if result["critical"]
    ]
    acceptance_actual = {
        "baseline_failure_count": len(baseline_failures),
        "all_critical_mutants_detected": all(
            result["detected"] for result in critical_results
        ),
        "all_registered_detections_observed": all(
            result["expected_detections_observed"]
            for result in mutant_results
        ),
        "all_cases_retained": all(
            case["retained"] for case in retained_cases
        ),
    }
    checks = {
        name: acceptance_actual.get(name) == expected
        for name, expected in catalog["acceptance"].items()
    }

    baseline_execution_count = sum(
        len(records) for records in baseline_executions.values()
    )
    detected_count = sum(
        result["detected"] for result in mutant_results
    )
    report = {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "catalog_version": catalog["catalog_version"],
        "catalog_sha256": catalog_sha256,
        "lifecycle_contract_version": catalog[
            "lifecycle_contract_version"
        ],
        "summary": {
            "unique_cases": len(catalog["cases"]),
            "relations": len(catalog["relations"]),
            "baseline_executions": baseline_execution_count,
            "mutants": len(mutant_results),
            "mutants_detected": detected_count,
            "critical_mutants": len(critical_results),
            "critical_mutants_detected": sum(
                result["detected"] for result in critical_results
            ),
            "retained_cases": sum(
                case["retained"] for case in retained_cases
            ),
            "cases_detecting_mutants": sum(
                bool(case["detected_mutants"]) for case in retained_cases
            ),
        },
        "acceptance_actual": acceptance_actual,
        "acceptance_checks": checks,
        "baseline": {
            "passed": not baseline_failures,
            "failure_count": len(baseline_failures),
            "failures": baseline_failures,
        },
        "mutants": mutant_results,
        "cases": retained_cases,
    }
    return report


def report_json(report: dict[str, Any]) -> str:
    return json.dumps(report, indent=2, sort_keys=True) + "\n"
