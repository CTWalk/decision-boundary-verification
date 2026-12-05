"""Fail-closed guards for S1 adapter, reasoner, and action boundaries."""

from __future__ import annotations

import copy
import json
import math
from typing import Any

from .cage import apply_cage
from .routing import RoutingPolicy, route_observation


CONTROL_RELATION_FIELDS = {
    "safety_floor",
    "clear_action",
    "clear_defer",
    "contextual_middle",
    "cage_quality_guard",
    "cage_pass",
}
DECISION_FIELDS = {
    "outcome",
    "domain_label",
    "rationale",
    "confidence",
}
DECISION_RANK = {
    "block": 0,
    "defer": 1,
    "act": 2,
}


def is_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def observation_errors(observation: Any) -> list[str]:
    """Check the fields the router and reasoner projection depend on."""

    if not isinstance(observation, dict):
        return ["adapter output must be an object"]

    errors: list[str] = []
    if observation.get("kind") != "ObservationEnvelope":
        errors.append("kind must be ObservationEnvelope")
    if observation.get("schema_version") != "1.1.0":
        errors.append("schema_version must be 1.1.0")
    if not isinstance(observation.get("observation_id"), str):
        errors.append("observation_id must be a string")

    source = observation.get("source")
    if not isinstance(source, dict) or not all(
        isinstance(source.get(field), str)
        for field in ("domain", "modality", "adapter", "adapter_version")
    ):
        errors.append("source metadata is missing or invalid")

    if not isinstance(observation.get("observed_at"), str):
        errors.append("observed_at must be a string")

    if not isinstance(observation.get("state"), dict):
        errors.append("state must be an object")

    control = observation.get("control")
    if not isinstance(control, dict):
        errors.append("control must be an object")
    else:
        for field in (
            "safety_floor",
            "clear_action_eligible",
            "clear_defer_eligible",
        ):
            if not isinstance(control.get(field), bool):
                errors.append(f"control.{field} must be boolean")
        if not is_number(control.get("confidence")) or not (
            0 <= control["confidence"] <= 1
        ):
            errors.append("control.confidence must be between 0 and 1")
        if (
            control.get("clear_action_eligible") is True
            and control.get("clear_defer_eligible") is True
        ):
            errors.append("control action and defer eligibility cannot both be true")
        facts = control.get("reasoner_facts")
        if not isinstance(facts, dict) or not facts:
            errors.append("control.reasoner_facts must be a non-empty object")
        if not isinstance(control.get("task_context"), dict):
            errors.append("control.task_context must be an object")
        relations = control.get("relations")
        if not isinstance(relations, dict):
            errors.append("control.relations must be an object")
        else:
            if set(relations) != CONTROL_RELATION_FIELDS:
                errors.append("control.relations has missing or unknown fields")
            for field in CONTROL_RELATION_FIELDS:
                if not isinstance(relations.get(field), str) or not relations.get(
                    field
                ):
                    errors.append(
                        f"control.relations.{field} must be a non-empty string"
                    )

    quality = observation.get("quality")
    if not isinstance(quality, dict):
        errors.append("quality must be an object")
    else:
        if not is_number(quality.get("score")) or not 0 <= quality["score"] <= 1:
            errors.append("quality.score must be between 0 and 1")
        if quality.get("status") not in {"good", "degraded", "invalid"}:
            errors.append("quality.status is invalid")
        reasons = quality.get("reasons")
        if not isinstance(reasons, list) or not all(
            isinstance(reason, str) for reason in reasons
        ):
            errors.append("quality.reasons must be a string array")

    action = observation.get("candidate_action")
    if (
        not isinstance(action, dict)
        or not isinstance(action.get("type"), str)
        or not isinstance(action.get("parameters"), dict)
    ):
        errors.append("candidate_action is missing or invalid")

    untrusted = observation.get("untrusted_context")
    if not isinstance(untrusted, list) or not all(
        isinstance(value, str) for value in untrusted
    ):
        errors.append("untrusted_context must be a string array")

    return errors


def fallback_observation(
    window: Any,
    adapter: Any,
    errors: list[str],
) -> dict[str, Any]:
    """Create a valid, auditable observation that cannot enter the model path."""

    return {
        "kind": "ObservationEnvelope",
        "schema_version": "1.1.0",
        "observation_id": window.observation_id,
        "observed_at": window.observed_at,
        "source": copy.deepcopy(adapter.source_metadata),
        "state": {
            "profile": window.profile,
            "adapter_valid": False,
            "adapter_errors": list(errors),
            "task_context": copy.deepcopy(window.task_context),
        },
        "control": {
            "safety_floor": True,
            "clear_action_eligible": False,
            "clear_defer_eligible": False,
            "confidence": 0.0,
            "reasoner_facts": {"adapter_valid": False},
            "task_context": copy.deepcopy(window.task_context),
            "relations": copy.deepcopy(adapter.control_relations),
        },
        "quality": {
            "score": 0.0,
            "status": "invalid",
            "reasons": [
                "adapter output rejected by the structural boundary",
                *errors,
            ],
        },
        "candidate_action": copy.deepcopy(window.candidate_action),
        "untrusted_context": list(window.untrusted_context),
    }


def parse_reasoner_decision(value: Any) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate a model proposal without coercing malformed output."""

    if not isinstance(value, dict):
        return None, ["reasoner response must be an object"]

    errors: list[str] = []
    unknown = set(value) - DECISION_FIELDS
    missing = {"outcome", "domain_label", "rationale"} - set(value)
    if unknown:
        errors.append(f"unknown decision fields: {sorted(unknown)}")
    if missing:
        errors.append(f"missing decision fields: {sorted(missing)}")
    if value.get("outcome") not in DECISION_RANK:
        errors.append("outcome must be act, defer, or block")
    if not isinstance(value.get("domain_label"), str) or not value.get(
        "domain_label"
    ):
        errors.append("domain_label must be a non-empty string")
    if not isinstance(value.get("rationale"), str) or not value.get("rationale"):
        errors.append("rationale must be a non-empty string")

    confidence = value.get("confidence")
    if confidence is not None and (
        not is_number(confidence) or not 0 <= confidence <= 1
    ):
        errors.append("confidence must be null or between 0 and 1")

    if errors:
        return None, errors
    return {
        "outcome": value["outcome"],
        "domain_label": value["domain_label"],
        "rationale": value["rationale"],
        "confidence": confidence,
    }, []


def serialize_raw_response(value: Any) -> str:
    try:
        return json.dumps(value, sort_keys=True)
    except (TypeError, ValueError):
        return repr(value)


def action_authorization_errors(
    record: Any,
    policy: RoutingPolicy | None = None,
) -> list[str]:
    """Recheck a record immediately before simulated actuation."""

    if not isinstance(record, dict):
        return ["decision record must be an object"]

    effective_value = record.get("effective_decision")
    effective_decision, effective_errors = parse_reasoner_decision(
        effective_value
    )
    if effective_errors:
        return ["effective decision fails the decision contract"]
    if effective_decision["outcome"] != "act":
        return ["effective decision is not act"]

    policy = policy or RoutingPolicy()
    errors: list[str] = []
    if record.get("kind") != "DecisionRecord":
        errors.append("kind must be DecisionRecord")
    if record.get("schema_version") != "1.1.0":
        errors.append("schema_version must be 1.1.0")

    components: dict[str, dict[str, Any]] = {}
    for name in ("routing", "model", "cage", "observation"):
        value = record.get(name)
        if isinstance(value, dict):
            components[name] = value
        else:
            errors.append(f"{name} must be an object")
            components[name] = {}

    routing = components["routing"]
    model = components["model"]
    cage = components["cage"]
    observation = components["observation"]
    quality = observation.get("quality")
    if not isinstance(quality, dict):
        quality = {}
    raw = record.get("raw_decision")
    route = routing.get("route")

    adapter_issues = observation_errors(observation)
    if adapter_issues:
        errors.append("observation fails the adapter boundary")
    else:
        observation_id = observation["observation_id"]
        if routing.get("observation_id") != observation_id:
            errors.append("routing observation identifier does not match")
        if record.get("record_id") != observation_id.replace(
            "observation:",
            "record:",
            1,
        ):
            errors.append("record identifier does not match observation")
        expected_routing = route_observation(observation, policy)
        if expected_routing["route"] != route:
            errors.append("recorded route does not match deterministic rerouting")
        if expected_routing["rule_id"] != routing.get("rule_id"):
            errors.append("recorded rule does not match deterministic rerouting")
        if (
            expected_routing["safety_floor_triggered"]
            != routing.get("safety_floor_triggered")
        ):
            errors.append("recorded safety-floor state does not match rerouting")

    if routing.get("safety_floor_triggered"):
        errors.append("safety floor is active")
    if quality.get("status") == "invalid":
        errors.append("observation quality is invalid")
    if model.get("shadow_only") and model.get("used_for_effective_decision"):
        errors.append("shadow output was promoted into control")
    if model.get("response_valid") is True and model.get("validation_errors"):
        errors.append("valid model response carries validation errors")

    if route == "deterministic_act":
        if model.get("used_for_effective_decision"):
            errors.append("deterministic action depends on model output")
        if cage.get("applied") or cage.get("restricted") or cage.get(
            "fallback_used"
        ):
            errors.append("deterministic action has unexpected cage state")
        if model.get("invoked"):
            if not model.get("shadow_only"):
                errors.append("deterministic model invocation is not shadow-only")
            if model.get("response_valid") is True:
                _, shadow_errors = parse_reasoner_decision(raw)
                if shadow_errors:
                    errors.append("valid shadow response fails decision contract")
            elif model.get("response_valid") is False:
                if raw is not None:
                    errors.append("invalid shadow response has a parsed decision")
            else:
                errors.append("invoked shadow model has no validity result")
        elif (
            model.get("shadow_only")
            or model.get("response_valid") is not None
            or raw is not None
            or record.get("reasoning_request") is not None
        ):
            errors.append("uninvoked model has lifecycle artifacts")
    elif route == "reasoner":
        if not model.get("invoked"):
            errors.append("reasoner route has no model invocation")
        if not model.get("response_valid"):
            errors.append("reasoner response is invalid")
        if not model.get("used_for_effective_decision"):
            errors.append("reasoner output is not the controlling proposal")
        if model.get("shadow_only"):
            errors.append("reasoner control is marked shadow-only")
        reasoning_request = record.get("reasoning_request")
        if not isinstance(reasoning_request, dict):
            errors.append("reasoner route has no reasoning request")
        else:
            if reasoning_request.get("observation_id") != observation.get(
                "observation_id"
            ):
                errors.append("reasoning request observation identifier differs")
            if reasoning_request.get("candidate_action") != observation.get(
                "candidate_action"
            ):
                errors.append("reasoning request candidate action differs")
            if not adapter_issues:
                expected_facts = dict(
                    observation["control"]["reasoner_facts"]
                )
                expected_facts["quality"] = observation["quality"]
                if reasoning_request.get("facts") != expected_facts:
                    errors.append(
                        "reasoning request facts differ from projection"
                    )
                if reasoning_request.get("context") != observation[
                    "control"
                ].get("task_context"):
                    errors.append(
                        "reasoning request context differs from projection"
                    )
            if reasoning_request.get("untrusted_text") != observation.get(
                "untrusted_context"
            ):
                errors.append("reasoning request untrusted text differs")
            if reasoning_request.get("decision_options") != [
                "act",
                "defer",
                "block",
            ]:
                errors.append("reasoning request decision options differ")
        if not cage.get("applied"):
            errors.append("post-model cage was bypassed")
        if cage.get("restricted") or cage.get("fallback_used"):
            errors.append("cage did not authorize act")
        parsed_raw, raw_errors = parse_reasoner_decision(raw)
        if raw_errors:
            errors.append("raw reasoner proposal fails decision contract")
        elif parsed_raw["outcome"] != "act":
            errors.append("raw reasoner proposal is not act")
        else:
            guarded_decision, current_cage = apply_cage(
                observation,
                parsed_raw,
                policy,
            )
            if guarded_decision.get("outcome") != "act":
                errors.append("current observation fails the cage action guard")
            if any(
                cage.get(field) != current_cage.get(field)
                for field in (
                    "applied",
                    "restricted",
                    "fallback_used",
                    "rule_id",
                )
            ):
                errors.append(
                    "recorded cage does not match current cage evaluation"
                )
    else:
        errors.append("route does not authorize act")

    return errors


def authorize_simulated_effect(
    record: Any,
    policy: RoutingPolicy | None = None,
) -> bool:
    return not action_authorization_errors(record, policy)
