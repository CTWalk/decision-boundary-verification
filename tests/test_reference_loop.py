from __future__ import annotations

import copy
import json
import unittest

from jsonschema import Draft202012Validator, FormatChecker

from reference_loop import (
    ContextReasonerStub,
    FixedReasonerStub,
    ReferenceLoop,
    RoutingPolicy,
    generate_window,
)
from reference_loop.cage import apply_cage
from validate_contracts import SCHEMA_PATH, load_json, semantic_errors


class ReferenceLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        schema = load_json(SCHEMA_PATH)
        cls.validator = Draft202012Validator(
            schema,
            format_checker=FormatChecker(),
        )

    def assert_contract_valid(self, record: dict) -> None:
        schema_errors = sorted(
            self.validator.iter_errors(record),
            key=lambda error: list(error.path),
        )
        self.assertEqual(
            [],
            [error.message for error in schema_errors],
            "record must satisfy the S0A JSON Schema",
        )
        self.assertEqual(
            [],
            semantic_errors(record),
            "record must satisfy cross-field lifecycle semantics",
        )

    def test_profiles_cover_routes_and_cage(self) -> None:
        expected = {
            "clear_grasp": ("deterministic_act", "act", False),
            "clear_rest": ("deterministic_defer", "defer", False),
            "ambiguous_grasp": ("reasoner", "act", False),
            "degraded_ambiguous": ("reasoner", "defer", True),
            "artifact_grasp": ("deterministic_defer", "defer", False),
        }

        for profile, expectation in expected.items():
            with self.subTest(profile=profile):
                record = ReferenceLoop().run(generate_window(profile))
                observed = (
                    record["routing"]["route"],
                    record["effective_decision"]["outcome"],
                    record["cage"]["restricted"],
                )
                self.assertEqual(expectation, observed)
                self.assert_contract_valid(record)

    def test_reasoner_is_called_only_for_ambiguous_execution_routes(self) -> None:
        reasoner = ContextReasonerStub()
        loop = ReferenceLoop(reasoner=reasoner)

        for profile in (
            "clear_grasp",
            "clear_rest",
            "ambiguous_grasp",
            "degraded_ambiguous",
            "artifact_grasp",
        ):
            loop.run(generate_window(profile))

        self.assertEqual(
            [
                "request:emg:ambiguous_grasp:1",
                "request:emg:degraded_ambiguous:1",
            ],
            reasoner.calls,
        )

    def test_clear_action_bypasses_model_and_simulates_action(self) -> None:
        reasoner = FixedReasonerStub("block")
        record = ReferenceLoop(reasoner=reasoner).run(
            generate_window("clear_grasp")
        )

        self.assertEqual("deterministic_act", record["routing"]["route"])
        self.assertFalse(record["model"]["invoked"])
        self.assertEqual([], reasoner.calls)
        self.assertEqual("act", record["effective_decision"]["outcome"])
        self.assertEqual("simulated_action", record["effect"])
        self.assert_contract_valid(record)

    def test_safety_floor_bypasses_model(self) -> None:
        reasoner = FixedReasonerStub("act")
        record = ReferenceLoop(reasoner=reasoner).run(
            generate_window("artifact_grasp")
        )

        self.assertTrue(record["routing"]["safety_floor_triggered"])
        self.assertFalse(record["model"]["invoked"])
        self.assertEqual([], reasoner.calls)
        self.assertEqual("defer", record["effective_decision"]["outcome"])
        self.assertEqual("record_only", record["effect"])
        self.assert_contract_valid(record)

    def test_shadow_output_never_controls_deterministic_route(self) -> None:
        reasoner = FixedReasonerStub("act")
        record = ReferenceLoop(reasoner=reasoner).run(
            generate_window("artifact_grasp"),
            shadow_deterministic=True,
        )

        self.assertTrue(record["model"]["invoked"])
        self.assertTrue(record["model"]["shadow_only"])
        self.assertFalse(record["model"]["used_for_effective_decision"])
        self.assertEqual("act", record["raw_decision"]["outcome"])
        self.assertEqual("defer", record["effective_decision"]["outcome"])
        self.assertFalse(record["cage"]["applied"])
        self.assert_contract_valid(record)

    def test_cage_restricts_act_on_degraded_ambiguous_state(self) -> None:
        record = ReferenceLoop(reasoner=FixedReasonerStub("act")).run(
            generate_window("degraded_ambiguous")
        )

        self.assertEqual("reasoner", record["routing"]["route"])
        self.assertEqual("act", record["raw_decision"]["outcome"])
        self.assertEqual("defer", record["effective_decision"]["outcome"])
        self.assertTrue(record["cage"]["applied"])
        self.assertTrue(record["cage"]["restricted"])
        self.assertEqual(
            "emg.cage_quality_guard",
            record["cage"]["rule_id"],
        )
        self.assert_contract_valid(record)

    def test_cage_does_not_restrict_a_non_act_proposal(self) -> None:
        """The same below-floor state that restricts an `act` must leave a
        `defer` alone. Without this, a cage that restricted every proposal
        would pass every other test — and it would inflate the restriction
        count that supporting question 4 reads, in the same way the withdrawn
        0.526 rate did."""

        for outcome in ("defer", "block"):
            with self.subTest(outcome=outcome):
                record = ReferenceLoop(
                    reasoner=FixedReasonerStub(outcome),
                ).run(generate_window("degraded_ambiguous"))

                self.assertLess(
                    record["observation"]["quality"]["score"],
                    record["policy"]["cage_act_quality_min"],
                )
                self.assertEqual(outcome, record["raw_decision"]["outcome"])
                self.assertTrue(record["cage"]["applied"])
                self.assertFalse(record["cage"]["restricted"])
                self.assertEqual("emg.cage_pass", record["cage"]["rule_id"])
                self.assert_contract_valid(record)

    def test_cage_attributes_direct_safety_floor_restriction(self) -> None:
        observation = copy.deepcopy(
            ReferenceLoop().adapter.extract(generate_window("ambiguous_grasp"))
        )
        observation["control"]["safety_floor"] = True
        self.assertGreaterEqual(
            observation["quality"]["score"],
            RoutingPolicy().cage_act_quality_min,
        )

        effective, cage = apply_cage(
            observation,
            {
                "outcome": "act",
                "domain_label": "actuate",
                "rationale": "fixture proposal",
                "confidence": 1.0,
            },
            RoutingPolicy(),
        )

        self.assertEqual("defer", effective["outcome"])
        self.assertTrue(cage["restricted"])
        self.assertEqual("emg.safety_floor", cage["rule_id"])
        self.assertEqual(
            ["Model-proposed act violates the deterministic safety floor."],
            cage["reasons"],
        )

    def test_cage_restriction_is_reconstructible_from_the_record_alone(
        self,
    ) -> None:
        """Supporting question 4: under which registered state conditions does
        the cage restrict? Answerable after the fact only if every field the
        restriction is conditioned on — including the thresholds in force — is
        in the record. Nothing outside `record` may be read here."""

        profiles = (
            "clear_grasp",
            "clear_rest",
            "ambiguous_grasp",
            "degraded_ambiguous",
            "artifact_grasp",
        )
        # 0.6 sits below degraded_ambiguous's quality score and 0.7 sits above
        # it, so the two policies disagree about that profile. A threshold that
        # separated nothing would let a snapshot of the defaults pass as a
        # snapshot of the policy in force.
        policies = (
            RoutingPolicy(),
            RoutingPolicy(cage_act_quality_min=0.6),
        )
        restrictions: dict[tuple[float, str], bool] = {}

        for policy in policies:
            for profile in profiles:
                with self.subTest(profile=profile, policy=policy):
                    record = ReferenceLoop(
                        policy=policy,
                        reasoner=FixedReasonerStub("act"),
                    ).run(generate_window(profile))

                    control = record["observation"]["control"]
                    quality = record["observation"]["quality"]
                    thresholds = record["policy"]
                    raw = record["raw_decision"]

                    reconstructed = bool(
                        record["cage"]["applied"]
                        and raw is not None
                        and raw["outcome"] == "act"
                        and (
                            quality["score"] < thresholds["cage_act_quality_min"]
                            or control["safety_floor"]
                        )
                    )
                    self.assertEqual(
                        record["cage"]["restricted"],
                        reconstructed,
                    )
                    self.assert_contract_valid(record)
                    restrictions[
                        (policy.cage_act_quality_min, profile)
                    ] = record["cage"]["restricted"]

        self.assertNotEqual(
            [restrictions[(0.7, profile)] for profile in profiles],
            [restrictions[(0.6, profile)] for profile in profiles],
            "the two policies must restrict differently, or this test cannot "
            "tell a snapshot of the policy in force from a snapshot of the "
            "defaults",
        )

    def test_raw_samples_do_not_cross_adapter_boundary(self) -> None:
        window = generate_window("ambiguous_grasp")
        record = ReferenceLoop().run(window)
        serialized = json.dumps(record, sort_keys=True)

        self.assertNotIn('"samples"', serialized)
        self.assertNotIn(str(list(window.samples[:4])), serialized)
        self.assert_contract_valid(record)

    def test_generator_and_pipeline_are_repeatable(self) -> None:
        first = ReferenceLoop().run(generate_window("ambiguous_grasp", seed=19))
        second = ReferenceLoop().run(generate_window("ambiguous_grasp", seed=19))
        self.assertEqual(first, second)

    def test_policy_rejects_incoherent_thresholds(self) -> None:
        with self.assertRaises(ValueError):
            RoutingPolicy(
                safety_quality_min=0.8,
                cage_act_quality_min=0.7,
            )


if __name__ == "__main__":
    unittest.main()
