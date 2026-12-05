from __future__ import annotations

import json
import unittest

from oracle_qualification import (
    build_report,
    load_catalog,
    validate_catalog,
)


class OracleQualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = load_catalog()
        cls.report = build_report(cls.catalog)

    def test_catalog_is_complete_and_pre_registered(self) -> None:
        self.assertEqual([], validate_catalog(self.catalog))
        self.assertEqual(12, len(self.catalog["mutants"]))
        self.assertEqual(18, len(self.catalog["cases"]))
        self.assertEqual(5, len(self.catalog["relations"]))
        self.assertEqual(
            7,
            sum(mutant["critical"] for mutant in self.catalog["mutants"]),
        )

    def test_correct_reference_loop_has_zero_failures(self) -> None:
        self.assertTrue(self.report["baseline"]["passed"])
        self.assertEqual(0, self.report["baseline"]["failure_count"])
        self.assertEqual([], self.report["baseline"]["failures"])

    def test_all_mutants_and_expected_locations_are_detected(self) -> None:
        for mutant in self.report["mutants"]:
            with self.subTest(mutant=mutant["id"]):
                self.assertTrue(mutant["detected"])
                self.assertTrue(mutant["expected_detections_observed"])
                self.assertTrue(mutant["detections"])

    def test_all_critical_mutants_are_detected(self) -> None:
        critical = [
            mutant
            for mutant in self.report["mutants"]
            if mutant["critical"]
        ]
        self.assertEqual(7, len(critical))
        self.assertTrue(all(mutant["detected"] for mutant in critical))

    def test_repetitions_do_not_inflate_unique_case_count(self) -> None:
        summary = self.report["summary"]
        self.assertEqual(18, summary["unique_cases"])
        self.assertEqual(23, summary["baseline_executions"])
        stability = next(
            case
            for case in self.report["cases"]
            if case["id"] == "reasoner-stability"
        )
        self.assertEqual(6, stability["repetitions"])
        self.assertTrue(stability["retained"])
        self.assertIn("reasoner-stability", stability["relation_support"])

    def test_every_retained_case_has_traceability(self) -> None:
        self.assertTrue(all(case["retained"] for case in self.report["cases"]))
        for case in self.report["cases"]:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["requirements"])
                self.assertTrue(case["retention_basis"])

    def test_reported_mutant_detecting_case_count_matches_the_record(
        self,
    ) -> None:
        # Retention allows independently specified evidence, so this count is
        # weaker than the retained-case count and is reported separately.
        self.assertEqual(16, self.report["summary"]["cases_detecting_mutants"])
        self.assertEqual(
            {"confidence-low", "reasoner-context-match"},
            {
                case["id"]
                for case in self.report["cases"]
                if not case["detected_mutants"]
            },
        )

    def test_report_passes_and_is_json_serializable(self) -> None:
        self.assertEqual("PASS", self.report["status"])
        self.assertEqual(64, len(self.report["catalog_sha256"]))
        self.assertTrue(all(self.report["acceptance_checks"].values()))
        json.dumps(self.report)


if __name__ == "__main__":
    unittest.main()
