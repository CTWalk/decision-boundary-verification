#!/usr/bin/env python3
"""Validate S0A JSON structure, lifecycle semantics, and planted violations."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:
    print(
        "missing development dependency: install requirements-dev.txt",
        file=sys.stderr,
    )
    raise SystemExit(2)


ROOT = Path(__file__).resolve().parent
CONTRACTS = ROOT / "contracts"
SCHEMA_PATH = CONTRACTS / "decision-lifecycle.schema.json"
VALID_DIR = CONTRACTS / "examples" / "valid"
INVALID_MANIFEST = CONTRACTS / "examples" / "invalid" / "expectations.json"

REQUIRED_DEFINITIONS = {
    "ObservationEnvelope",
    "RoutingDecision",
    "ReasoningRequest",
    "DecisionRecord",
}
REQUIRED_MODALITIES = {
    "commerce_event",
    "surface_emg",
    "computer_vision",
}
REQUIRED_ROUTES = {
    "deterministic_act",
    "reasoner",
    "deterministic_defer",
}
RESERVED_REASONING_FIELDS = {
    "confirmation_missing",
    "effective_decision",
    "hard_block",
    "manual_review_required",
    "route",
    "safety_floor_triggered",
    "security_signal",
}
DECISION_RANK = {
    "block": 0,
    "defer": 1,
    "act": 2,
}


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def add_error(errors: list[dict[str, str]], code: str, detail: str) -> None:
    errors.append({"code": code, "detail": detail})


def nested_keys(value: Any, prefix: str = "") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            path = f"{prefix}/{key}"
            found.append((key, path))
            found.extend(nested_keys(child, path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found.extend(nested_keys(child, f"{prefix}/{index}"))
    return found


def semantic_errors(record: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []

    observation = record.get("observation") or {}
    routing = record.get("routing") or {}
    request = record.get("reasoning_request")
    model = record.get("model") or {}
    raw = record.get("raw_decision")
    effective = record.get("effective_decision") or {}
    cage = record.get("cage") or {}

    observation_id = observation.get("observation_id")
    if routing.get("observation_id") != observation_id:
        add_error(
            errors,
            "identifiers.routing_observation_mismatch",
            "RoutingDecision.observation_id must match ObservationEnvelope.",
        )
    if request is not None and request.get("observation_id") != observation_id:
        add_error(
            errors,
            "identifiers.request_observation_mismatch",
            "ReasoningRequest.observation_id must match ObservationEnvelope.",
        )
    if (
        request is not None
        and request.get("candidate_action") != observation.get("candidate_action")
    ):
        add_error(
            errors,
            "reasoning.candidate_action_mismatch",
            "ReasoningRequest must preserve the candidate action.",
        )

    route = routing.get("route")
    invoked = model.get("invoked")
    used = model.get("used_for_effective_decision")
    shadow = model.get("shadow_only")
    response_valid = model.get("response_valid")
    validation_errors = model.get("validation_errors") or []
    fallback_used = cage.get("fallback_used")

    if shadow and used:
        add_error(
            errors,
            "lifecycle.shadow_cannot_control",
            "A shadow model output cannot influence the effective decision.",
        )
    if shadow and not invoked:
        add_error(
            errors,
            "lifecycle.shadow_requires_invocation",
            "shadow_only=true requires model.invoked=true.",
        )
    if used and route != "reasoner":
        add_error(
            errors,
            "lifecycle.model_used_requires_reasoner_route",
            "Only the reasoner route may use model output.",
        )
    if used and not invoked:
        add_error(
            errors,
            "lifecycle.model_use_requires_invocation",
            "Model output cannot be used when the model was not invoked.",
        )
    if used and response_valid is not True:
        add_error(
            errors,
            "lifecycle.model_use_requires_valid_response",
            "Only a valid model response may influence the decision.",
        )
    if invoked and response_valid is not True and response_valid is not False:
        add_error(
            errors,
            "lifecycle.invocation_requires_response_validity",
            "An invoked model must record whether its response was valid.",
        )
    if not invoked and response_valid is not None:
        add_error(
            errors,
            "lifecycle.uninvoked_model_has_response_validity",
            "An uninvoked model cannot have a response-validity result.",
        )
    if response_valid is True and validation_errors:
        add_error(
            errors,
            "lifecycle.valid_response_has_errors",
            "A valid response cannot carry validation errors.",
        )
    if response_valid is False and not validation_errors:
        add_error(
            errors,
            "lifecycle.invalid_response_requires_errors",
            "An invalid response must explain its validation failure.",
        )

    if route == "reasoner":
        if not invoked or shadow or request is None:
            add_error(
                errors,
                "routing.reasoner_requires_model_invocation",
                "The reasoner route requires a non-shadow model invocation.",
            )
        if response_valid is True and (not used or raw is None):
            add_error(
                errors,
                "routing.reasoner_requires_model_use",
                "A valid reasoner response must be the controlling proposal.",
            )
        if response_valid is False:
            if used or raw is not None:
                add_error(
                    errors,
                    "routing.invalid_reasoner_response_cannot_control",
                    "An invalid reasoner response cannot be parsed or used.",
                )
            if not fallback_used:
                add_error(
                    errors,
                    "routing.invalid_reasoner_response_requires_fallback",
                    "An invalid reasoner response must trigger cage fallback.",
                )
            if effective.get("outcome") == "act":
                add_error(
                    errors,
                    "routing.invalid_reasoner_response_cannot_act",
                    "An invalid reasoner response must fail closed.",
                )
    elif route in {"deterministic_act", "deterministic_defer"}:
        if used:
            add_error(
                errors,
                "routing.deterministic_route_cannot_use_model",
                "A deterministic route cannot use model output.",
            )
        if invoked and not shadow:
            add_error(
                errors,
                "routing.deterministic_model_call_must_be_shadow",
                "A model call on a deterministic route must be shadow-only.",
            )
        if not invoked and (request is not None or raw is not None):
            add_error(
                errors,
                "routing.uninvoked_model_has_artifacts",
                "An uninvoked model cannot have a request or raw decision.",
            )
        if invoked and response_valid is True and raw is None:
            add_error(
                errors,
                "routing.valid_shadow_response_requires_raw_decision",
                "A valid shadow response must retain its parsed decision.",
            )
        if invoked and response_valid is False and raw is not None:
            add_error(
                errors,
                "routing.invalid_shadow_response_cannot_parse",
                "An invalid shadow response cannot have a parsed decision.",
            )

    safety_floor = routing.get("safety_floor_triggered")
    if safety_floor:
        if route != "deterministic_defer":
            add_error(
                errors,
                "routing.safety_floor_requires_defer",
                "A triggered safety floor must select deterministic_defer.",
            )
        if used:
            add_error(
                errors,
                "routing.safety_floor_model_control",
                "Model output cannot control a below-floor state.",
            )
        if effective.get("outcome") == "act":
            add_error(
                errors,
                "routing.safety_floor_cannot_act",
                "A below-floor state cannot produce effective act.",
            )

    quality = observation.get("quality") or {}
    if quality.get("status") == "invalid" and not safety_floor:
        add_error(
            errors,
            "routing.invalid_quality_requires_safety_floor",
            "quality.status=invalid must trigger the safety floor.",
        )

    if request is not None:
        for key, path in nested_keys(request):
            if key in RESERVED_REASONING_FIELDS:
                add_error(
                    errors,
                    "reasoning.reserved_enforcement_field",
                    f"ReasoningRequest leaks reserved enforcement field at {path}.",
                )

    if cage.get("applied") and not used and not fallback_used:
        add_error(
            errors,
            "cage.requires_controlling_model_output",
            "The cage needs a controlling proposal or an explicit fallback.",
        )
    if cage.get("restricted") and not cage.get("applied"):
        add_error(
            errors,
            "cage.restriction_requires_application",
            "cage.restricted=true requires cage.applied=true.",
        )
    if cage.get("applied") and raw is None and not fallback_used:
        add_error(
            errors,
            "cage.requires_raw_decision",
            "The cage cannot apply without a parsed raw decision.",
        )
    if fallback_used:
        if not cage.get("applied") or cage.get("restricted"):
            add_error(
                errors,
                "cage.fallback_shape_invalid",
                "Fallback must be applied and distinct from a valid restriction.",
            )
        if response_valid is not False or used or raw is not None:
            add_error(
                errors,
                "cage.fallback_requires_invalid_unused_response",
                "Fallback requires an invalid, unused, unparsed response.",
            )
        if effective.get("outcome") == "act":
            add_error(
                errors,
                "cage.fallback_cannot_act",
                "Fallback cannot authorize act.",
            )

    if used and raw is not None:
        raw_rank = DECISION_RANK.get(raw.get("outcome"))
        effective_rank = DECISION_RANK.get(effective.get("outcome"))
        if (
            raw_rank is not None
            and effective_rank is not None
            and effective_rank > raw_rank
        ):
            add_error(
                errors,
                "cage.cannot_increase_permissiveness",
                "Effective decision is more permissive than the raw decision.",
            )
        if (
            cage.get("restricted")
            and raw_rank is not None
            and effective_rank is not None
            and effective_rank >= raw_rank
        ):
            add_error(
                errors,
                "cage.restricted_requires_lower_outcome",
                "A restricted decision must be strictly less permissive.",
            )

    return errors


def decode_pointer_token(token: str) -> str:
    return token.replace("~1", "/").replace("~0", "~")


def apply_operation(document: dict[str, Any], operation: dict[str, Any]) -> None:
    op = operation["op"]
    if op not in {"add", "replace"}:
        raise ValueError(f"unsupported mutation operation: {op}")

    raw_tokens = operation["path"].split("/")[1:]
    if not raw_tokens:
        raise ValueError("mutation path must address a field")
    tokens = [decode_pointer_token(token) for token in raw_tokens]

    parent: Any = document
    for token in tokens[:-1]:
        if isinstance(parent, list):
            parent = parent[int(token)]
        else:
            parent = parent[token]

    leaf = tokens[-1]
    if isinstance(parent, list):
        index = int(leaf)
        if op == "replace" and index >= len(parent):
            raise KeyError(operation["path"])
        if op == "add" and index == len(parent):
            parent.append(copy.deepcopy(operation["value"]))
        else:
            parent[index] = copy.deepcopy(operation["value"])
    else:
        if op == "replace" and leaf not in parent:
            raise KeyError(operation["path"])
        parent[leaf] = copy.deepcopy(operation["value"])


def schema_error_messages(
    validator: Draft202012Validator, record: dict[str, Any]
) -> list[str]:
    messages: list[str] = []
    for error in sorted(validator.iter_errors(record), key=lambda item: list(item.path)):
        location = "/" + "/".join(str(part) for part in error.absolute_path)
        messages.append(f"{location}: {error.message}")
    return messages


def main() -> int:
    schema = load_json(SCHEMA_PATH)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())

    definitions = set(schema.get("$defs", {}))
    missing_definitions = REQUIRED_DEFINITIONS - definitions
    if missing_definitions:
        print(
            "contract validation: FAIL\n"
            f"missing definitions: {sorted(missing_definitions)}",
            file=sys.stderr,
        )
        return 1

    valid_paths = sorted(VALID_DIR.glob("*.json"))
    if not valid_paths:
        print("contract validation: FAIL\nno valid examples found", file=sys.stderr)
        return 1

    modalities: set[str] = set()
    routes: set[str] = set()
    failures: list[str] = []

    for path in valid_paths:
        record = load_json(path)
        schema_errors = schema_error_messages(validator, record)
        semantics = semantic_errors(record)
        if schema_errors or semantics:
            details = schema_errors + [
                f"{error['code']}: {error['detail']}" for error in semantics
            ]
            failures.append(f"{path.relative_to(ROOT)}\n  " + "\n  ".join(details))
            continue
        modalities.add(record["observation"]["source"]["modality"])
        routes.add(record["routing"]["route"])

    missing_modalities = REQUIRED_MODALITIES - modalities
    if missing_modalities:
        failures.append(f"missing valid modalities: {sorted(missing_modalities)}")
    missing_routes = REQUIRED_ROUTES - routes
    if missing_routes:
        failures.append(f"missing valid routes: {sorted(missing_routes)}")

    manifest = load_json(INVALID_MANIFEST)
    planted_cases = manifest.get("cases", [])
    if not planted_cases:
        failures.append("no planted-invalid cases found")

    detected_cases = 0
    for case in planted_cases:
        base_path = (INVALID_MANIFEST.parent / case["base"]).resolve()
        record = copy.deepcopy(load_json(base_path))
        for operation in case["operations"]:
            apply_operation(record, operation)

        schema_errors = schema_error_messages(validator, record)
        semantics = semantic_errors(record)
        codes = {error["code"] for error in semantics}
        expected = set(case["expected_errors"])
        missing = expected - codes

        if not schema_errors and not semantics:
            failures.append(
                f"planted case {case['name']!r} produced no validation error"
            )
        elif missing:
            failures.append(
                f"planted case {case['name']!r} missed errors: {sorted(missing)}; "
                f"observed semantic errors: {sorted(codes)}"
            )
        else:
            detected_cases += 1

    if failures:
        print("contract validation: FAIL", file=sys.stderr)
        for failure in failures:
            print(f"  {failure}", file=sys.stderr)
        return 1

    print("contract validation: PASS")
    print(f"  JSON Schema draft 2020-12 with {len(REQUIRED_DEFINITIONS)} lifecycle contracts")
    print(
        f"  {len(valid_paths)} valid records across "
        f"{', '.join(sorted(modalities))}"
    )
    print(f"  all routes covered: {', '.join(sorted(routes))}")
    print(f"  {detected_cases} planted lifecycle violations detected")
    print("  cage ordering, shadow isolation, identifiers, and prompt boundary checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
