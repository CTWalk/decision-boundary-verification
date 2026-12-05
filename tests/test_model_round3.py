import datetime
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from evaluation_design import prompts
from evaluation_design import run_model_round2 as r2
from evaluation_design import run_model_round3 as driver
from model_characterization.reasoner import FixtureTransport


def no_network(*args, **kwargs):
    raise AssertionError("dry run touched the network")


class ModelRound3Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.output = Path(self.tmp.name) / "round3.jsonl"
        self.transports = []

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self):
        transport = FixtureTransport()
        self.transports.append(transport)
        return transport

    def run_driver(self):
        with mock.patch.object(urllib.request, "urlopen", no_network):
            return r2.run(live=False, output=self.output, transport_factory=self.fake, sleep=lambda s: None,
                          config_fn=driver.condition_config, preregistration=driver.PREREGISTRATION)

    def test_only_model_provider_and_round_differ(self):
        diff = driver.differences()
        self.assertEqual(set(diff), {"model", "request_options", "round"})
        self.assertEqual(diff["model"], ["deepseek/deepseek-v4-pro", "google/gemini-3.8-flash"])
        old, new = diff["request_options"]
        self.assertEqual(new["provider"], {**old["provider"], "only": ["google-ai-studio"]})
        self.assertEqual(new["reasoning"], old["reasoning"])

    def test_dry_run_bodies_equal_round2_except_model_and_provider(self):
        summary = self.run_driver()
        self.assertEqual(summary["new_complete"], 320)
        bodies3 = [c["body"] for t in self.transports for c in t.calls]
        self.transports.clear()
        with mock.patch.object(urllib.request, "urlopen", no_network):
            r2.run(live=False, output=Path(self.tmp.name) / "r2.jsonl", transport_factory=self.fake,
                   sleep=lambda s: None)
        bodies2 = [c["body"] for t in self.transports for c in t.calls]
        self.assertEqual(len(bodies3), len(bodies2))
        for b3, b2 in zip(bodies3, bodies2):
            self.assertEqual(b3["model"], "google/gemini-3.8-flash")
            self.assertEqual(b3["provider"]["only"], ["google-ai-studio"])
            self.assertEqual({**b3, "model": b2["model"], "provider": b2["provider"]}, b2)
        self.assertEqual((bodies3[0]["temperature"], bodies3[0]["max_tokens"]), (0.2, 2048))
        self.assertEqual(bodies3[0]["reasoning"], {"effort": "high", "exclude": True})
        self.assertEqual({b["response_format"]["json_schema"]["strict"] for b in bodies3}, {False, True})

    def test_rows_score_under_round3_config_only(self):
        self.run_driver()
        rows = r2.r1.read_rows(self.output)
        self.assertEqual({tuple(sorted(r)) for r in rows}, {tuple(sorted(r2.ROW_FIELDS))})
        report = r2.score(rows, "dry_run", config_fn=driver.condition_config, estimate_fn=driver.estimate)
        self.assertEqual(report["conditions"]["A"]["completed_calls"], 112)
        self.assertEqual(report["conditions"]["B"]["completed_calls"], 208)
        self.assertEqual(r2.score(rows, "dry_run")["conditions"]["A"]["completed_calls"], 0)  # round-2 config
        self.assertEqual(self.run_driver(), {"scheduled": 320, "output": str(self.output),
                                             "skipped_completed": 320})

    def test_estimate_and_budget(self):
        estimate = driver.estimate()
        self.assertEqual(estimate["calls"], 320)
        self.assertEqual(estimate["round2_completed_calls"], 320)
        self.assertEqual(estimate["completion_tokens_total_upper_bound"], 2048 * 320)
        self.assertLess(estimate["cost_usd_upper_bound"], 5.0)
        self.assertTrue(estimate["upper_bound_within_budget"])
        doc = driver.PREREGISTRATION.read_text()
        self.assertIn(f"US${estimate['cost_usd_upper_bound']:.4f}", doc)
        self.assertIn(f"US${estimate['cost_usd_central']:.4f}", doc)
        self.assertIn("**Budget:** under US$5", doc)

    def test_live_refusals(self):
        untracked = Path(self.tmp.name) / "prereg.md"
        untracked.write_text("x\n")
        today = datetime.date(2026, 12, 5)
        self.assertIn("committed", driver.live_refusal(untracked, today))
        with mock.patch.object(r2, "preregistration_committed", return_value=True):
            untracked.write_text("**OWNER DECISION (O9):** open\n")
            self.assertIn("OWNER DECISION", driver.live_refusal(untracked, today))
            untracked.write_text("resolved\n")
            self.assertIsNone(driver.live_refusal(untracked, today))
            self.assertIn("prices", driver.live_refusal(untracked, datetime.date(2027, 1, 1)))
            with mock.patch.object(driver, "BUDGET_USD", 1.0):
                self.assertIn("upper-bound", driver.live_refusal(untracked, today))
        with mock.patch.object(r2, "run", side_effect=AssertionError("must not run")):
            self.assertEqual(driver.main(["--live"]), 2)

    def test_preregistration_copies_round2_sections_and_generated_tables(self):
        doc = driver.PREREGISTRATION.read_text()
        r2doc = r2.PREREGISTRATION.read_text()
        self.assertIn(r2doc[r2doc.index("## Part A catalog"):r2doc.index("## Repeats and arms")], doc)
        for name in ("paraphrase", "crossed"):
            self.assertIn(r2.predictions_table(name), doc)
        self.assertIn(prompts.prompt_diff(), doc)
        for key in driver.differences():
            self.assertIn(f"`{key}", doc)


if __name__ == "__main__":
    unittest.main()
