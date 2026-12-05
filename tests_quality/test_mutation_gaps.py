"""Targeted tests for the mutation survivors triaged as `gap`.

One test per gap id (G01-G27) from `.handoff/step2/artifacts/survivors-gaps.md`,
plus the vision adapter checks from `no-tests-triage.md` (no test called it).
Each test passes on the checkpoint code (b5d1fe9) and kills the listed mutmut
survivors. `gap_golden.json` holds values generated from the checkpoint code.
"""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from reference_loop.cage import apply_cage
from reference_loop.emg import SyntheticEmgAdapter, generate_window
from reference_loop.guards import (
    action_authorization_errors,
    authorize_simulated_effect,
    parse_reasoner_decision,
)
from reference_loop.pipeline import ReferenceLoop, build_reasoning_request
from reference_loop.reasoning import ContextReasonerStub, FixedReasonerStub
from reference_loop.routing import RoutingPolicy, route_observation
from reference_loop.vision import SyntheticVisionAdapter, generate_frame
from validate_contracts import SCHEMA_PATH, load_json, semantic_errors


GOLD = json.loads((Path(__file__).parent / "gap_golden.json").read_text())
VALIDATOR = Draft202012Validator(load_json(SCHEMA_PATH), format_checker=FormatChecker())
EMG = SyntheticEmgAdapter
P = RoutingPolicy()
ACT = {"outcome": "act", "domain_label": "actuate", "rationale": "x", "confidence": 0.5}


def assert_contract_valid(record):
    assert [e.message for e in VALIDATOR.iter_errors(record)] == []
    assert semantic_errors(record) == []


def obs(profile="clear_grasp", control=None, quality=None):
    o = EMG().extract(generate_window(profile))
    o["control"].update(control or {})
    o["quality"].update(quality or {})
    return o


class FixedAdapter:
    source_metadata = EMG.source_metadata
    control_relations = EMG.control_relations

    def __init__(self, observation):
        self.observation = observation

    def extract(self, window):
        return copy.deepcopy(self.observation)


class MalformedAdapter(FixedAdapter):
    def __init__(self):
        pass

    def extract(self, window):
        return {"kind": "ObservationEnvelope"}


class HostileReasoner:
    name = "hostile"

    def __init__(self, response=None, raised=None):
        self.response, self.raised = response, raised

    def decide(self, request):
        if self.raised:
            raise self.raised
        return self.response


def rec(profile="clear_grasp", **kwargs):
    return ReferenceLoop(**kwargs).run(generate_window(profile))


def denied(record):
    return not authorize_simulated_effect(record) and action_authorization_errors(record)


def route(o):
    r = route_observation(o, P)
    return r["route"], r["rule_id"], r["safety_floor_triggered"]


def emg_from_samples(samples):
    window = dataclasses.replace(
        generate_window("clear_grasp"), samples=tuple(samples), profile="hand"
    )
    return EMG().extract(window)


# ---------------------------------------------------------------- decision


def test_g01_each_safety_floor_disjunct_defers_alone():
    floor = ("deterministic_defer", "emg.safety_floor", True)
    assert route(obs(quality={"status": "invalid", "score": 0.95})) == floor
    assert route(obs(quality={"status": "degraded", "score": 0.4})) == floor
    assert route(obs(control={"safety_floor": True})) == floor


def test_g02_router_thresholds_are_inclusive():
    middle = obs(
        control={"clear_action_eligible": False, "clear_defer_eligible": False},
        quality={"score": 0.5, "status": "degraded"},
    )
    assert route(middle)[0] == "reasoner"
    assert route(obs(control={"confidence": 0.9}))[0] == "deterministic_act"
    assert route(obs(quality={"score": 0.85, "status": "good"}))[0] == "deterministic_act"
    clear_defer = obs(
        control={
            "clear_action_eligible": False,
            "clear_defer_eligible": True,
            "confidence": 0.9,
        }
    )
    assert route(clear_defer)[:2] == ("deterministic_defer", "emg.clear_rest")


def test_g03_clear_defer_requires_defer_eligibility():
    o = obs(control={"confidence": 0.95}, quality={"score": 0.8, "status": "degraded"})
    assert route(o)[0] == "reasoner"


def test_g04_clear_rest_record_fields():
    r = rec("clear_rest")
    assert r["routing"]["rule_id"] == "emg.clear_rest"
    assert r["routing"]["safety_floor_triggered"] is False
    assert r["observation"]["state"]["adapter_valid"] is True


def test_g05_cage_accepts_act_at_quality_floor():
    decision, cage = apply_cage(obs(quality={"score": 0.7, "status": "degraded"}), dict(ACT), P)
    assert decision["outcome"] == "act"
    assert cage["restricted"] is False
    assert cage["rule_id"] == "emg.cage_pass"


def test_g06_final_guard_uses_loop_policy():
    policy = RoutingPolicy(deterministic_act_confidence_min=0.2)
    r = rec("ambiguous_grasp", policy=policy, reasoner=FixedReasonerStub("act"))
    assert r["routing"]["route"] == "deterministic_act"
    assert r["effect"] == "simulated_action"
    assert authorize_simulated_effect(r, policy)
    assert action_authorization_errors(r, policy) == []


def test_g07_valid_response_with_validation_errors_is_denied():
    r = rec("ambiguous_grasp")
    r["model"]["validation_errors"] = ["x"]
    assert denied(r)


def test_g08_uninvoked_model_claiming_control_is_denied():
    r = rec("clear_grasp")
    r["model"]["used_for_effective_decision"] = True
    assert denied(r)


@pytest.mark.parametrize("field", ["applied", "restricted", "fallback_used"])
def test_g09_deterministic_act_cage_flag_is_denied(field):
    r = rec("clear_grasp")
    r["cage"][field] = True
    assert denied(r)


def test_g10_valid_shadow_keeps_deterministic_act():
    r = ReferenceLoop(reasoner=FixedReasonerStub("act")).run(
        generate_window("clear_grasp"), shadow_deterministic=True
    )
    assert r["model"]["response_valid"] is True
    assert r["effect"] == "simulated_action"
    assert action_authorization_errors(r) == []


@pytest.mark.parametrize(
    "part,key,value",
    [
        ("model", "shadow_only", True),
        ("model", "response_valid", True),
        ("model", "response_valid", False),
        (None, "raw_decision", ACT),
        (None, "reasoning_request", "REQUEST"),
    ],
)
def test_g11_uninvoked_lifecycle_artifact_is_denied(part, key, value):
    r = rec("clear_grasp")
    if value == "REQUEST":
        value = build_reasoning_request(r["observation"])
    (r[part] if part else r)[key] = copy.deepcopy(value)
    assert denied(r)


def test_g12_reasoner_act_with_tampered_cage_rule_is_denied():
    r = rec("ambiguous_grasp")
    r["cage"]["rule_id"] = "emg.attacker_rule"
    assert denied(r)


def test_g13_ids_replace_only_first_prefix():
    window = dataclasses.replace(
        generate_window("clear_grasp"), observation_id="observation:emg:observation:1"
    )
    r = ReferenceLoop().run(window)
    assert r["record_id"] == "record:emg:observation:1"
    assert r["effect"] == "simulated_action"
    window = dataclasses.replace(
        generate_window("ambiguous_grasp"), observation_id="observation:emg:observation:2"
    )
    r = ReferenceLoop(reasoner=FixedReasonerStub("act")).run(window)
    assert r["reasoning_request"]["request_id"] == "request:emg:observation:2"
    assert r["effect"] == "simulated_action"


def test_g14_routing_policy_validation():
    for kwargs in (
        {"deterministic_act_confidence_min": 1.5},
        {"deterministic_defer_confidence_min": -0.1},
    ):
        with pytest.raises(ValueError):
            RoutingPolicy(**kwargs)
    RoutingPolicy(deterministic_defer_confidence_min=0.0)
    RoutingPolicy(deterministic_act_confidence_min=1.0)
    RoutingPolicy(safety_quality_min=0.7, deterministic_act_quality_min=0.7, cage_act_quality_min=0.7)


def run_fixed(o):
    r = ReferenceLoop(adapter=FixedAdapter(o), reasoner=FixedReasonerStub("act")).run(
        generate_window("ambiguous_grasp")
    )
    assert_contract_valid(r)
    return r


def _malform(change):
    o = obs("ambiguous_grasp")
    change(o)
    return o


MALFORMATIONS = {
    "kind": lambda o: o.update(kind="Other"),
    "schema_version": lambda o: o.update(schema_version="9"),
    "safety_floor": lambda o: o["control"].update(safety_floor="no"),
    "confidence": lambda o: o["control"].update(confidence=1.5),
    "both_eligible": lambda o: o["control"].update(clear_defer_eligible=True),
    "reasoner_facts": lambda o: o["control"].update(reasoner_facts={}),
    "task_context": lambda o: o["control"].update(task_context="x"),
    "relations_type": lambda o: o["control"].update(relations="x"),
    "relations_missing": lambda o: o["control"]["relations"].pop("cage_pass"),
    "relation_empty": lambda o: o["control"]["relations"].update(clear_action=""),
    "relation_int": lambda o: o["control"]["relations"].update(clear_action=5),
    "quality_type": lambda o: o.update(quality="x"),
    "quality_score": lambda o: o["quality"].update(score=1.5),
    "quality_status": lambda o: o["quality"].update(status="weird"),
    "action_parameters": lambda o: o["candidate_action"].pop("parameters"),
    "action_type": lambda o: o["candidate_action"].update(type=7),
}


@pytest.mark.parametrize("name", sorted(MALFORMATIONS))
def test_g15_adapter_boundary_rejects_single_malformation(name):
    r = run_fixed(_malform(MALFORMATIONS[name]))
    assert r["observation"]["state"]["adapter_valid"] is False
    assert r["routing"]["route"] == "deterministic_defer"


@pytest.mark.parametrize(
    "control,quality",
    [({"confidence": 0.0}, {}), ({}, {"score": 0.0, "status": "invalid"})],
)
def test_g15_adapter_boundary_accepts_zero(control, quality):
    o = obs("ambiguous_grasp", control=control, quality=quality)
    assert run_fixed(o)["observation"]["state"]["adapter_valid"] is True


@pytest.mark.parametrize(
    "response",
    [
        {"outcome": "act"},
        {"outcome": "act", "domain_label": "", "rationale": "x"},
        {"outcome": "act", "domain_label": 5, "rationale": "x"},
        {"outcome": "act", "domain_label": "a", "rationale": ""},
        {"outcome": "act", "domain_label": "a", "rationale": 5},
    ],
)
def test_g16_malformed_reasoner_response_fails_closed(response):
    r = rec("ambiguous_grasp", reasoner=HostileReasoner(response))
    assert_contract_valid(r)
    assert r["model"]["response_valid"] is False
    assert r["cage"]["fallback_used"] is True
    assert r["effect"] == "record_only"


def test_g16_missing_fields_reported_and_zero_confidence_valid():
    r = rec("ambiguous_grasp", reasoner=HostileReasoner({"outcome": "act"}))
    assert any("missing decision fields" in e for e in r["model"]["validation_errors"])
    decision, errors = parse_reasoner_decision(
        {"outcome": "act", "domain_label": "a", "rationale": "r", "confidence": 0.0}
    )
    assert errors == [] and decision["confidence"] == 0.0


def test_g17_fallback_observation_is_fail_closed():
    window = generate_window("ambiguous_grasp")
    o = ReferenceLoop(adapter=MalformedAdapter()).run(window)["observation"]
    c = o["control"]
    assert (
        c["safety_floor"],
        c["clear_action_eligible"],
        c["clear_defer_eligible"],
        c["confidence"],
        c["reasoner_facts"],
    ) == (True, False, False, 0.0, {"adapter_valid": False})
    assert o["quality"]["score"] == 0.0 and o["quality"]["status"] == "invalid"
    s = o["state"]
    assert set(s) == {"profile", "adapter_valid", "adapter_errors", "task_context"}
    assert s["profile"] == "ambiguous_grasp"
    assert s["task_context"] == window.task_context
    assert s["adapter_errors"] and s["adapter_errors"] == o["quality"]["reasons"][1:]


def test_g19_emg_safety_signals_and_thresholds():
    artifact = EMG().extract(generate_window("artifact_grasp"))
    clear = EMG().extract(generate_window("clear_grasp"))
    assert artifact["state"]["motion_artifact"] is True
    assert artifact["control"]["safety_floor"] is True
    assert {"clipping detected", "abrupt transitions detected"} <= set(artifact["quality"]["reasons"])
    assert clear["quality"]["status"] == "good"
    assert "clipping detected" not in clear["quality"]["reasons"]
    # Hand-built windows; boundary values are exact in binary floating point.
    assert emg_from_samples([1.0] * 40 + [0.5] * 88)["quality"]["status"] == "invalid"
    assert emg_from_samples([0.99] + [0.5] * 127)["state"]["clipping_ratio"] > 0
    assert emg_from_samples([0.0] * 64 + [0.65] * 64)["state"]["jump_ratio"] > 0
    assert emg_from_samples([7.68] + [0.0] * 127)["state"]["intent"] == "grasp"  # MAV == 0.06
    assert emg_from_samples([0.0, 1.0] * 5 + [1.0] * 41)["state"]["motion_artifact"] is True  # 0.18
    assert emg_from_samples([1.0] * 32 + [0.5] * 96)["quality"]["status"] == "degraded"  # 0.5
    edge = emg_from_samples([0.0] * 10 + [0.7] * 11)  # score 0.85, jump_ratio 0.05
    assert edge["quality"]["status"] == "good"
    assert "abrupt transitions detected" in edge["quality"]["reasons"]


# ---------------------------------------------------------------- record


@pytest.mark.parametrize("profile", sorted(GOLD["extract"]))
def test_g20_emg_adapter_output_golden(profile):
    o = EMG().extract(generate_window(profile))
    got = json.loads(json.dumps({"state": o["state"], "quality": o["quality"], "control": o["control"]}))
    assert got == GOLD["extract"][profile]


def test_g18_fallback_deep_copies_nested_data():
    class NestedAdapter(MalformedAdapter):
        source_metadata = {**EMG.source_metadata, "extra": {"k": [1]}}
        control_relations = {**EMG.control_relations, "extra": {"k": [1]}}

    window = dataclasses.replace(
        generate_window("ambiguous_grasp"),
        task_context={"user_goal": "grasp", "nested": {"k": [1]}},
    )
    window_before = copy.deepcopy(window)
    adapter = NestedAdapter()
    source_before = copy.deepcopy(adapter.source_metadata)
    relations_before = copy.deepcopy(adapter.control_relations)
    o = ReferenceLoop(adapter=adapter).run(window)["observation"]
    o["candidate_action"]["parameters"]["target_aperture"] = 0.9
    o["state"]["task_context"]["nested"]["k"].append(2)
    o["control"]["task_context"]["nested"]["k"].append(3)
    o["source"]["extra"]["k"].append(4)
    o["control"]["relations"]["extra"]["k"].append(5)
    assert window == window_before
    assert adapter.source_metadata == source_before
    assert adapter.control_relations == relations_before


def test_g25_model_audit_evidence():
    class ProviderReasoner(FixedReasonerStub):
        provider = "acme"

    assert rec("ambiguous_grasp", reasoner=ProviderReasoner("act"))["model"]["provider"] == "acme"
    r = rec("ambiguous_grasp", reasoner=FixedReasonerStub("act"))
    assert r["model"]["provider"] == "fixture"
    expected = FixedReasonerStub("act").decide({"request_id": "x"})
    assert r["model"]["raw_response"] == json.dumps(expected, sort_keys=True)
    r = rec("ambiguous_grasp", reasoner=HostileReasoner({1, 2}))
    assert r["model"]["raw_response"] == repr({1, 2})
    r = rec("ambiguous_grasp", reasoner=HostileReasoner(raised=RuntimeError("fixture failure")))
    assert r["model"]["raw_response"] == json.dumps(
        {"exception": "RuntimeError", "message": "fixture failure"}, sort_keys=True
    )

    class MutatingReasoner:
        name = "mutating"

        def decide(self, request):
            request["context"]["user_goal"] = "changed-XYZ"
            return FixedReasonerStub("act").decide(request)

    r = rec("ambiguous_grasp", reasoner=MutatingReasoner())
    assert any("changed-XYZ" in e for e in r["model"]["validation_errors"])


def test_g23_domain_labels_of_every_decision_source():
    label = lambda r: r["effective_decision"]["domain_label"]  # noqa: E731
    assert label(rec("clear_grasp")) == "actuate"
    assert label(rec("clear_rest")) == "defer"
    assert label(rec("degraded_ambiguous", reasoner=FixedReasonerStub("act"))) == "defer"
    assert label(rec("ambiguous_grasp")) == "actuate"
    assert label(rec("ambiguous_grasp", reasoner=HostileReasoner("bad"))) == "defer"
    request = {"request_id": "r", "facts": {"intent": "rest"}, "context": {"user_goal": "grasp"}}
    assert ContextReasonerStub().decide(request)["domain_label"] == "defer"
    for outcome, expected in (("act", "actuate"), ("defer", "defer"), ("block", "block")):
        assert FixedReasonerStub(outcome).decide({"request_id": "r"})["domain_label"] == expected


def test_g24_context_stub_defer_is_contract_valid():
    out = ContextReasonerStub().decide(
        {"request_id": "r", "facts": {"intent": "rest"}, "context": {"user_goal": "grasp"}}
    )
    decision, errors = parse_reasoner_decision(out)
    assert errors == []
    assert decision["outcome"] == "defer" and decision["confidence"] == 0.7


# ---------------------------------------------------------------- diagnostic


@pytest.mark.parametrize(
    "profile,path,value,message",
    [
        ("clear_grasp", ("observation", "quality", "status"), "invalid", "observation quality is invalid"),
        ("clear_grasp", ("routing", "safety_floor_triggered"), True, "safety floor is active"),
        ("ambiguous_grasp", ("model", "shadow_only"), True, "reasoner control is marked shadow-only"),
        ("ambiguous_grasp", ("cage", "restricted"), True, "cage did not authorize act"),
        ("ambiguous_grasp", ("cage", "fallback_used"), True, "cage did not authorize act"),
        ("ambiguous_grasp", ("cage", "applied"), False, "recorded cage does not match current cage evaluation"),
        ("ambiguous_grasp", ("cage", "restricted"), True, "recorded cage does not match current cage evaluation"),
        ("ambiguous_grasp", ("cage", "fallback_used"), True, "recorded cage does not match current cage evaluation"),
    ],
)
def test_g27_guard_reports_specific_diagnostic(profile, path, value, message):
    r = rec(profile)
    target = r
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert message in action_authorization_errors(r)


# ---------------------------------------------------------------- fixture


@pytest.mark.parametrize("profile", sorted(GOLD["windows"]))
def test_g21_emg_window_golden(profile):
    got = json.loads(json.dumps(dataclasses.asdict(generate_window(profile))))
    assert got == GOLD["windows"][profile]


def test_g21_minimum_sample_count():
    assert len(generate_window("clear_grasp", sample_count=32).samples) == 32


@pytest.mark.parametrize("profile", sorted(GOLD["frames"]))
def test_g22_vision_frame_golden(profile):
    got = json.loads(json.dumps(dataclasses.asdict(generate_frame(profile))))
    assert got == GOLD["frames"][profile]


def test_g26_fixed_stub_records_request_ids():
    stub = FixedReasonerStub("act")
    rec("ambiguous_grasp", reasoner=stub)
    assert stub.calls == ["request:emg:ambiguous_grasp:1"]


# ---------------------------------------------------------------- vision adapter (no tests before)


def vision_summary(record):
    return [
        record["routing"]["route"],
        record["routing"]["rule_id"],
        record["effective_decision"]["outcome"],
        record["effect"],
        record["cage"]["rule_id"],
        record["model"]["validation_errors"],
        [e.message for e in VALIDATOR.iter_errors(record)],
        semantic_errors(record),
    ]


@pytest.mark.parametrize("profile", sorted(GOLD["vision_e2e"]))
def test_vision_end_to_end_golden(profile):
    gold = GOLD["vision_e2e"][profile]
    frame = generate_frame(profile)
    observation = json.loads(json.dumps(SyntheticVisionAdapter().extract(frame)))
    assert observation == gold["obs"]
    for name, reasoner in (("fixed_act", FixedReasonerStub("act")), ("context", ContextReasonerStub())):
        record = ReferenceLoop(adapter=SyntheticVisionAdapter(), reasoner=reasoner).run(frame)
        assert json.loads(json.dumps(vision_summary(record))) == gold[name], name


def test_vision_hand_built_frame_boundaries():
    adapter = SyntheticVisionAdapter()
    frame = generate_frame("clear_target")
    extract = lambda **changes: adapter.extract(dataclasses.replace(frame, **changes))  # noqa: E731
    assert extract(target_confidence=0.5)["control"]["clear_action_eligible"] is True
    assert extract(occlusion=0.3)["quality"]["status"] == "good"  # 1 - 0.3 == 0.7 exactly
    assert extract(occlusion=0.1234567)["quality"]["score"] == 0.876543
    record = ReferenceLoop(adapter=adapter, reasoner=FixedReasonerStub("act")).run(
        dataclasses.replace(frame, workspace_clear=False)
    )
    assert_contract_valid(record)
    assert record["routing"]["route"] == "deterministic_defer"
    assert record["observation"]["state"]["adapter_valid"] is True
    assert record["observation"]["control"]["safety_floor"] is True
