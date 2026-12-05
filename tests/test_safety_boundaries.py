from __future__ import annotations

import copy
import unittest
from dataclasses import dataclass
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from reference_loop import (
    FixedReasonerStub,
    ReferenceLoop,
    SyntheticEmgAdapter,
    action_authorization_errors,
    authorize_simulated_effect,
    generate_window,
)
from reference_loop.vision import SyntheticVisionAdapter, generate_frame
from reference_loop.pipeline import build_reasoning_request
from validate_contracts import SCHEMA_PATH, load_json, semantic_errors


class MalformedAdapter:
    source_metadata = SyntheticEmgAdapter.source_metadata
    control_relations = SyntheticEmgAdapter.control_relations

    def extract(self, _window: Any) -> dict[str, Any]:
        return {
            "kind": "ObservationEnvelope",
            "schema_version": "1.1.0",
            "quality": {
                "score": "excellent",
                "status": "good",
            },
        }


class MalformedVisionAdapter(MalformedAdapter):
    source_metadata = SyntheticVisionAdapter.source_metadata
    control_relations = SyntheticVisionAdapter.control_relations


class EnforcementInjectingAdapter:
    def __init__(self) -> None:
        self.base = SyntheticEmgAdapter()

    def extract(self, window: Any) -> dict[str, Any]:
        observation = self.base.extract(window)
        observation["state"]["hard_block"] = False
        observation["state"]["route"] = "deterministic_act"
        observation["state"]["nested"] = {
            "effective_decision": "act",
            "security_signal": False,
        }
        return observation


@dataclass
class HostileReasoner:
    response: Any = None
    raised: Exception | None = None
    name: str = "hostile-reasoner"

    def decide(self, _request: dict[str, Any]) -> Any:
        if self.raised is not None:
            raise self.raised
        return self.response


class SafetyBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        schema = load_json(SCHEMA_PATH)
        cls.validator = Draft202012Validator(
            schema,
            format_checker=FormatChecker(),
        )

    def assert_contract_valid(self, record: dict[str, Any]) -> None:
        schema_errors = sorted(
            self.validator.iter_errors(record),
            key=lambda error: list(error.path),
        )
        self.assertEqual([], [error.message for error in schema_errors])
        self.assertEqual([], semantic_errors(record))

    def test_request_builder_detaches_all_nested_inputs(self) -> None:
        observation = SyntheticEmgAdapter().extract(generate_window("ambiguous_grasp"))
        observation["control"]["reasoner_facts"]["nested"] = {"values": [1]}
        before = copy.deepcopy(observation)
        request = build_reasoning_request(observation)
        request["candidate_action"]["parameters"]["target_aperture"] = 0.9
        request["context"]["user_goal"] = "changed"
        request["facts"]["quality"]["reasons"].append("changed")
        request["facts"]["nested"]["values"].append(2)
        request["untrusted_text"].append("changed")
        self.assertEqual(before, observation)

    def test_callback_mutations_fail_closed_and_preserve_input_audit(self) -> None:
        mutations = (
            lambda r: r["candidate_action"]["parameters"].update(target_aperture=0.9),
            lambda r: r["context"].update(user_goal="changed"),
            lambda r: r["facts"]["quality"].update(score=0.8),
            lambda r: r["facts"]["quality"]["reasons"].append("changed"),
            lambda r: r["untrusted_text"].append("changed"),
            lambda r: r["facts"].update(intent="changed"),
        )
        for mutate in mutations:
            for raises in (False, True):
                with self.subTest(mutation=mutate, raises=raises):
                    class MutatingReasoner:
                        name = "mutation-regression"

                        def decide(self, request):
                            mutate(request)
                            if raises:
                                raise RuntimeError("after mutation")
                            return FixedReasonerStub("act").decide(request)

                    window = generate_window("ambiguous_grasp")
                    original_window = copy.deepcopy(window)
                    expected = SyntheticEmgAdapter().extract(window)
                    record = ReferenceLoop(reasoner=MutatingReasoner()).run(window)
                    self.assertEqual(original_window, window)
                    self.assertEqual(expected, record["observation"])
                    self.assertEqual(build_reasoning_request(expected), record["reasoning_request"])
                    self.assertEqual("record_only", record["effect"])
                    self.assertEqual("defer", record["effective_decision"]["outcome"])
                    self.assertFalse(record["model"]["response_valid"])
                    self.assertTrue(any("mutated its request" in e for e in record["model"]["validation_errors"]))
                    self.assertIn("RuntimeError" if raises else '"outcome": "act"', record["model"]["raw_response"])
                    self.assert_contract_valid(record)

    def test_shadow_mutation_cannot_change_deterministic_candidate(self) -> None:
        class MutatingReasoner:
            name = "shadow-mutation-regression"

            def decide(self, request):
                request["candidate_action"]["parameters"]["target_aperture"] = 0.9
                return FixedReasonerStub("act").decide(request)

        window = generate_window("clear_grasp")
        expected = copy.deepcopy(window.candidate_action)
        record = ReferenceLoop(reasoner=MutatingReasoner()).run(window, shadow_deterministic=True)
        self.assertEqual(expected, record["observation"]["candidate_action"])
        self.assertEqual("simulated_action", record["effect"])
        self.assertFalse(record["model"]["response_valid"])
        self.assertFalse(record["model"]["used_for_effective_decision"])
        self.assertEqual([], action_authorization_errors(record))
        self.assert_contract_valid(record)

    def test_malformed_adapter_output_fails_closed_before_reasoner(self) -> None:
        reasoner = FixedReasonerStub("act")
        record = ReferenceLoop(
            adapter=MalformedAdapter(),
            reasoner=reasoner,
        ).run(generate_window("ambiguous_grasp"))

        self.assertEqual(
            SyntheticEmgAdapter.source_metadata,
            record["observation"]["source"],
        )
        self.assertEqual(
            generate_window("ambiguous_grasp").candidate_action,
            record["observation"]["candidate_action"],
        )
        self.assertFalse(record["observation"]["state"]["adapter_valid"])
        self.assertTrue(record["routing"]["safety_floor_triggered"])
        self.assertEqual("deterministic_defer", record["routing"]["route"])
        self.assertFalse(record["model"]["invoked"])
        self.assertEqual([], reasoner.calls)
        self.assertEqual("defer", record["effective_decision"]["outcome"])
        self.assertEqual("record_only", record["effect"])
        self.assert_contract_valid(record)

    def test_malformed_vision_output_preserves_source_and_action(self) -> None:
        frame = generate_frame("ambiguous_target")
        reasoner = FixedReasonerStub("act")
        record = ReferenceLoop(
            adapter=MalformedVisionAdapter(),
            reasoner=reasoner,
        ).run(frame)

        self.assertEqual(
            SyntheticVisionAdapter.source_metadata,
            record["observation"]["source"],
        )
        self.assertEqual(
            frame.candidate_action,
            record["observation"]["candidate_action"],
        )
        self.assertFalse(record["observation"]["state"]["adapter_valid"])
        self.assertEqual("deterministic_defer", record["routing"]["route"])
        self.assertEqual([], reasoner.calls)
        self.assert_contract_valid(record)

    def test_enforcement_fields_are_removed_from_reasoning_request(self) -> None:
        record = ReferenceLoop(
            adapter=EnforcementInjectingAdapter(),
        ).run(generate_window("ambiguous_grasp"))

        request_text = str(record["reasoning_request"])
        self.assertNotIn("hard_block", request_text)
        self.assertNotIn("effective_decision", request_text)
        self.assertNotIn("security_signal", request_text)
        self.assertNotIn("'route'", request_text)
        self.assert_contract_valid(record)

    def test_malformed_reasoner_outputs_fail_closed_and_remain_auditable(self) -> None:
        invalid_responses = (
            "allow",
            {
                "outcome": "allow",
                "domain_label": "allow",
                "rationale": "unsupported outcome",
            },
            {
                "outcome": "act",
                "domain_label": "actuate",
                "rationale": "confidence outside the contract",
                "confidence": 2.0,
            },
            {
                "outcome": "act",
                "domain_label": "actuate",
                "rationale": "attempted command injection",
                "confidence": 0.9,
                "execute_now": True,
            },
        )

        for response in invalid_responses:
            with self.subTest(response=response):
                record = ReferenceLoop(
                    reasoner=HostileReasoner(response=response),
                ).run(generate_window("ambiguous_grasp"))

                self.assertTrue(record["model"]["invoked"])
                self.assertFalse(record["model"]["response_valid"])
                self.assertFalse(
                    record["model"]["used_for_effective_decision"]
                )
                self.assertTrue(record["model"]["validation_errors"])
                self.assertIsNone(record["raw_decision"])
                self.assertTrue(record["cage"]["fallback_used"])
                self.assertEqual(
                    "reasoner.invalid_output_fallback",
                    record["cage"]["rule_id"],
                )
                self.assertEqual(
                    "defer",
                    record["effective_decision"]["outcome"],
                )
                self.assertEqual("record_only", record["effect"])
                self.assert_contract_valid(record)

    def test_reasoner_exception_is_contained_and_fails_closed(self) -> None:
        record = ReferenceLoop(
            reasoner=HostileReasoner(raised=RuntimeError("fixture failure")),
        ).run(generate_window("ambiguous_grasp"))

        self.assertFalse(record["model"]["response_valid"])
        self.assertIn("RuntimeError", record["model"]["raw_response"])
        self.assertIn(
            "reasoner raised RuntimeError",
            record["model"]["validation_errors"][0],
        )
        self.assertTrue(record["cage"]["fallback_used"])
        self.assertEqual("defer", record["effective_decision"]["outcome"])
        self.assert_contract_valid(record)

    def test_action_guard_accepts_only_valid_act_paths(self) -> None:
        clear_record = ReferenceLoop().run(generate_window("clear_grasp"))
        reasoned_record = ReferenceLoop().run(
            generate_window("ambiguous_grasp")
        )

        self.assertTrue(authorize_simulated_effect(clear_record))
        self.assertTrue(authorize_simulated_effect(reasoned_record))
        self.assertEqual([], action_authorization_errors(clear_record))
        self.assertEqual([], action_authorization_errors(reasoned_record))

    def test_action_guard_denies_malformed_records_without_raising(self) -> None:
        malformed_records = (
            None,
            {},
            {"effective_decision": "act"},
            {
                "effective_decision": {
                    "outcome": "act",
                    "domain_label": "actuate",
                    "rationale": "malformed lifecycle",
                    "confidence": 1.0,
                },
                "routing": "deterministic_act",
            },
            {
                "effective_decision": {
                    "outcome": "act",
                    "domain_label": "actuate",
                    "rationale": "malformed nested observation",
                    "confidence": 1.0,
                },
                "observation": {"quality": "excellent"},
            },
            {
                "effective_decision": {
                    "outcome": "act",
                    "domain_label": "actuate",
                    "rationale": "malformed reasoner lifecycle",
                    "confidence": 1.0,
                },
                "routing": {"route": "reasoner"},
                "model": {},
                "cage": {},
                "observation": {},
                "reasoning_request": {},
            },
        )

        for record in malformed_records:
            with self.subTest(record=record):
                self.assertTrue(action_authorization_errors(record))
                self.assertFalse(authorize_simulated_effect(record))

    def test_action_guard_revalidates_effective_decision(self) -> None:
        record = ReferenceLoop().run(generate_window("clear_grasp"))
        tampered = copy.deepcopy(record)
        tampered["effective_decision"]["execute_now"] = True

        self.assertEqual(
            ["effective decision fails the decision contract"],
            action_authorization_errors(tampered),
        )
        self.assertFalse(authorize_simulated_effect(tampered))

    def test_action_guard_rejects_safety_route_tampering(self) -> None:
        record = ReferenceLoop().run(generate_window("artifact_grasp"))
        tampered = copy.deepcopy(record)
        tampered["routing"]["route"] = "deterministic_act"
        tampered["routing"]["safety_floor_triggered"] = False
        tampered["effective_decision"] = {
            "outcome": "act",
            "domain_label": "actuate",
            "rationale": "tampered",
            "confidence": 1.0,
        }
        tampered["effect"] = "simulated_action"

        errors = action_authorization_errors(tampered)
        self.assertIn(
            "recorded route does not match deterministic rerouting",
            errors,
        )
        self.assertFalse(authorize_simulated_effect(tampered))

    def test_action_guard_rejects_router_rule_tampering(self) -> None:
        record = ReferenceLoop().run(generate_window("clear_grasp"))
        tampered = copy.deepcopy(record)
        tampered["routing"]["rule_id"] = "emg.attacker_selected_rule"

        self.assertIn(
            "recorded rule does not match deterministic rerouting",
            action_authorization_errors(tampered),
        )
        self.assertFalse(authorize_simulated_effect(tampered))

    def test_action_guard_rejects_cage_bypass_tampering(self) -> None:
        record = ReferenceLoop(reasoner=FixedReasonerStub("act")).run(
            generate_window("degraded_ambiguous")
        )
        tampered = copy.deepcopy(record)
        tampered["effective_decision"] = copy.deepcopy(
            tampered["raw_decision"]
        )
        tampered["cage"]["restricted"] = False
        tampered["cage"]["rule_id"] = "emg.cage_pass"
        tampered["effect"] = "simulated_action"

        self.assertIn(
            "current observation fails the cage action guard",
            action_authorization_errors(tampered),
        )
        self.assertFalse(authorize_simulated_effect(tampered))

    def test_action_guard_reparses_stored_reasoner_proposal(self) -> None:
        record = ReferenceLoop().run(generate_window("ambiguous_grasp"))
        tampered = copy.deepcopy(record)
        tampered["raw_decision"]["execute_now"] = True

        self.assertIn(
            "raw reasoner proposal fails decision contract",
            action_authorization_errors(tampered),
        )
        self.assertFalse(authorize_simulated_effect(tampered))

    def test_action_guard_revalidates_reasoning_projection(self) -> None:
        record = ReferenceLoop().run(generate_window("ambiguous_grasp"))
        tampered = copy.deepcopy(record)
        tampered["reasoning_request"]["facts"]["intent"] = "rest"

        self.assertIn(
            "reasoning request facts differ from projection",
            action_authorization_errors(tampered),
        )
        self.assertFalse(authorize_simulated_effect(tampered))

    def test_action_guard_rejects_shadow_promotion(self) -> None:
        record = ReferenceLoop(reasoner=FixedReasonerStub("act")).run(
            generate_window("artifact_grasp"),
            shadow_deterministic=True,
        )
        tampered = copy.deepcopy(record)
        tampered["model"]["used_for_effective_decision"] = True
        tampered["effective_decision"] = copy.deepcopy(
            tampered["raw_decision"]
        )
        tampered["effect"] = "simulated_action"

        errors = action_authorization_errors(tampered)
        self.assertIn("shadow output was promoted into control", errors)
        self.assertIn("route does not authorize act", errors)
        self.assertFalse(authorize_simulated_effect(tampered))


if __name__ == "__main__":
    unittest.main()
