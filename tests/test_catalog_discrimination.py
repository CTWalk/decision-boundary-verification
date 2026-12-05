import io
import unittest
from contextlib import redirect_stdout
from itertools import product

from evaluation_design.catalog_adapter import load_catalog, run_case
from evaluation_design.catalog_discrimination import (
    HYPOTHESES,
    context_rule,
    crossed_cases,
    goal_only,
    historical_cases,
    intent_only,
    main,
    separating_cases,
    separation_matrix,
)
from evaluation_design.emg_feasibility import built_in_cells, hand_built_cells


class CatalogDiscriminationTest(unittest.TestCase):
    def test_historical_catalog_cannot_separate_context_rule_from_goal_lookup(self):
        cases = historical_cases()
        self.assertEqual({(c["goal"], c["intent"]) for c in cases},
                         {("grasp the object", "grasp"), ("keep the hand open", "grasp")})
        self.assertEqual(separating_cases(cases, context_rule, goal_only), [])

    def test_historical_catalog_does_rule_out_intent_only(self):
        separating = separating_cases(historical_cases(), context_rule, intent_only)
        self.assertEqual([(c["goal"], c["intent"]) for c in separating], [("keep the hand open", "grasp")])

    def test_historical_low_quality_inputs_all_share_one_goal(self):
        # The goal/quality confound: quality never varies under "keep the hand open".
        low = {c["goal"] for c in historical_cases() if c["quality"] < 1}
        self.assertEqual(low, {"grasp the object"})

    def test_crossed_catalog_separates_every_pair(self):
        counts = separation_matrix(crossed_cases(), list(HYPOTHESES))
        self.assertTrue(all(counts.values()), counts)

    def test_cli_exits_nonzero_on_inseparable_declared_pair(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--catalog", "historical", "--require", "context rule|goal only"]), 1)
            self.assertEqual(main([]), 0)


class CrossedCatalogThroughLoopTest(unittest.TestCase):
    def test_catalog_covers_every_cell_with_dev_and_held_out(self):
        cells = {(c["goal"], c["intent"], c["quality_band"], c["held_out"]) for c in load_catalog()}
        expected = set(product(("grasp the object", "keep the hand open"), ("grasp", "rest"),
                               ("low", "mid", "high"), (False, True)))
        self.assertEqual(cells, expected)

    def test_every_case_reaches_reasoner_and_cage_matches_quality_floor(self):
        for case in load_catalog():
            with self.subTest(case["id"]):
                row = run_case(case)
                self.assertEqual(row["route"], "reasoner")
                # The stub's own proposal follows the context rule.
                self.assertEqual(row["stub_raw"], context_rule(case))
                # An always-act reasoner is restricted exactly below the 0.7 cage floor.
                low = case["quality"] < 0.7
                self.assertEqual(row["act_effective"], "defer" if low else "act")
                self.assertEqual(row["act_cage_rule"],
                                 "catalog.cage_quality_guard" if low else "catalog.cage_pass")


class EmgFeasibilityTest(unittest.TestCase):
    def test_built_in_profiles_reach_only_two_reasoner_cells(self):
        self.assertEqual(set(built_in_cells()), {("grasp", "low"), ("grasp", "high")})

    def test_hand_built_windows_reach_all_six_cells(self):
        self.assertEqual(set(hand_built_cells()), set(product(("grasp", "rest"), ("low", "mid", "high"))))


if __name__ == "__main__":
    unittest.main()
