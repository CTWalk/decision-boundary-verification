import datetime
import tempfile
import unittest
from pathlib import Path

from evaluation_design import run_model_round2 as r2
from evaluation_design import run_model_round4 as r4


class Round4Test(unittest.TestCase):
    def test_only_token_limit_differs_from_round3(self):
        self.assertEqual(r4.differences(), {"max_completion_tokens": [2048, 8192], "round": [3, 4]})

    def test_schedule_is_condition_b_only(self):
        planned = r2.schedule(list(r4.condition_config("B")["arms"]), r4.CONDITIONS)
        self.assertEqual(len(planned), 208)
        self.assertEqual({p["condition"] for p in planned}, {"B"})

    def test_upper_bound_under_budget(self):
        est = r4.estimate()
        self.assertTrue(est["upper_bound_within_budget"])
        self.assertLess(est["cost_usd_upper_bound"], r4.BUDGET_USD)

    def test_live_refuses_uncommitted_or_late(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIn("committed", r4.live_refusal(Path(tmp) / "missing.md", today=datetime.date(2026, 12, 5)))
        self.assertIn("prices", r4.live_refusal(today=datetime.date(2027, 1, 1)))

    def test_dry_run_scores_condition_b(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "dry.jsonl"
            result = r2.run(live=False, output=out, config_fn=r4.condition_config,
                            preregistration=r4.PREREGISTRATION, conditions=r4.CONDITIONS, sleep=lambda s: None)
            self.assertEqual(result["new_complete"], 208)
            report = r2.score(r2.r1.read_rows(out), "dry_run", config_fn=r4.condition_config,
                              estimate_fn=r4.estimate, conditions=r4.CONDITIONS)
            self.assertEqual(list(report["conditions"]), ["B"])
            self.assertEqual(report["conditions"]["B"]["completed_calls"], 208)


if __name__ == "__main__":
    unittest.main()
