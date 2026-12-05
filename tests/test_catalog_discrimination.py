import unittest

from evaluation_design.catalog_discrimination import (
    context_rule,
    crossed_cases,
    goal_only,
    historical_cases,
    intent_only,
    separating_cases,
)


class CatalogDiscriminationTest(unittest.TestCase):
    def test_historical_catalog_cannot_separate_context_rule_from_goal_lookup(self):
        cases = historical_cases()
        self.assertEqual(cases, [("grasp the object", "grasp"), ("keep the hand open", "grasp")])
        self.assertEqual(separating_cases(cases, context_rule, goal_only), [])

    def test_historical_catalog_does_rule_out_intent_only(self):
        self.assertEqual(
            separating_cases(historical_cases(), context_rule, intent_only),
            [("keep the hand open", "grasp")],
        )

    def test_crossed_redesign_separates_every_pair(self):
        cases = crossed_cases()
        for a, b in ((context_rule, goal_only), (context_rule, intent_only), (goal_only, intent_only)):
            self.assertTrue(separating_cases(cases, a, b), (a.__name__, b.__name__))


if __name__ == "__main__":
    unittest.main()
