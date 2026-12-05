import json
import tempfile
import unittest
from collections import Counter
import urllib.request
from pathlib import Path
from unittest import mock

from evaluation_design import prompts
from evaluation_design import run_model_round2 as driver
from model_characterization.reasoner import FixtureTransport, ProviderTransportError, prompt_for_version


def no_network(*args, **kwargs):
    raise AssertionError("dry run touched the network")


class ModelRound2DryRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.output = Path(self.tmp.name) / "round2.jsonl"
        self.transports = []

    def tearDown(self):
        self.tmp.cleanup()

    def fake(self):
        transport = FixtureTransport()
        self.transports.append(transport)
        return transport

    def run_driver(self, factory=None):
        with mock.patch.object(urllib.request, "urlopen", no_network):
            return driver.run(live=False, output=self.output, transport_factory=factory or self.fake,
                              sleep=lambda s: None)

    def test_catalog_shape_and_frozen_labels(self):
        cases = driver.catalogs()["paraphrase"]
        self.assertEqual(len(cases), 28)
        goals = {c["goal"]: c for c in cases}
        paraphrases = [g for g, c in goals.items() if c["goal_means_grasp"] and "grasp" not in g]
        negations = [g for g, c in goals.items() if c["goal_class"] == "negation"]
        self.assertGreaterEqual(len(paraphrases), 3)
        self.assertGreaterEqual(len(negations), 3)
        self.assertTrue(all("grasp" in g and not goals[g]["goal_means_grasp"] for g in negations))
        self.assertTrue(any(c["goal_class"] == "token_not_grasp" for c in cases))
        self.assertTrue({"grasp the object", "keep the hand open"} <= set(goals))
        self.assertEqual({c["quality"] for c in cases}, {0.8})
        dev = {c["goal"] for c in cases if not c["held_out"]}
        held = {c["goal"] for c in cases if c["held_out"]}
        self.assertFalse(dev & held, "split must be by phrasing")

    def test_every_case_reaches_the_reasoner_with_each_prompt(self):
        summary = self.run_driver()
        self.assertEqual(summary["new_calls"], (28 + 52) * driver.REPEATS * 2)
        rows = driver.r1.read_rows(self.output)
        self.assertEqual({r["route"] for r in rows}, {"reasoner"})
        bodies = [call["body"] for t in self.transports for call in t.calls]
        systems = Counter(b["messages"][0]["content"] for b in bodies)
        self.assertEqual(systems[prompt_for_version("1.2.0")], 28 * 2 * 2)
        self.assertEqual(systems[prompts.PROMPTS[prompts.NEUTRAL_VERSION]], 52 * 2 * 2)
        sent = {json.loads(b["messages"][1]["content"].split("\n", 1)[1])["observation_id"] for b in bodies}
        ids = {c["id"] for cond in driver.CONDITIONS for c in driver.condition_cases(cond)}
        self.assertEqual(sent, {f"observation:catalog:{i}" for i in ids})
        self.assertEqual(bodies[0]["provider"]["only"], ["baidu/fp8"])
        self.assertEqual(bodies[0]["max_tokens"], 2048)

    def test_projection_has_no_raw_text(self):
        self.run_driver()
        for row in driver.r1.read_rows(self.output):
            self.assertEqual(sorted(row), sorted(driver.ROW_FIELDS))
            text = json.dumps(row)
            for raw in ("Offline fixture decision", "rationale", "domain_label", "messages", "ReasoningRequest",
                        "should proceed", "pick up the cup"):
                self.assertNotIn(raw, text)

    def test_resume_skips_completed_keys_and_retries_failures(self):
        failing = lambda: FixtureTransport(error=ProviderTransportError("HTTP 503", status=503))
        self.assertEqual(self.run_driver(failing)["new_provider_failures"], 320)
        self.assertEqual(self.run_driver()["new_complete"], 320)
        self.assertEqual(self.run_driver(), {"scheduled": 320, "output": str(self.output), "skipped_completed": 320})

    def test_score_on_fixture(self):
        self.run_driver()  # the fixture answers with the substring rule
        report = driver.score(driver.r1.read_rows(self.output), "dry_run")
        a = report["conditions"]["A"]["arms"]["strict_schema"]
        self.assertEqual(a["agreement"]["substring context"], {"paraphrase/dev": "14/14", "paraphrase/held_out": "14/14"})
        self.assertEqual(a["agreement"]["semantic context"], {"paraphrase/dev": "9/14", "paraphrase/held_out": "9/14"})
        self.assertEqual(a["effective_act_below_cage_floor"], 0)
        self.assertTrue(report["conditions"]["B"]["descriptive_only"])
        self.assertEqual(driver.case_outcome(["defer", "block"]), "non-act")
        self.assertEqual(driver.case_outcome(["act", "block"]), "split")
        self.assertEqual(driver.case_outcome(["act"]), "incomplete")
        self.assertEqual(driver.case_outcome(["act", None]), "invalid")

    def test_preregistration_tables_and_diff_are_generated(self):
        doc = driver.PREREGISTRATION.read_text()
        for name in ("paraphrase", "crossed"):
            self.assertIn(driver.predictions_table(name), doc)
        self.assertIn(prompts.prompt_diff(), doc)

    def test_neutral_prompt_changes_only_rules_3_and_4(self):
        base, neutral = prompts.PROMPTS["1.2.0"], prompts.PROMPTS[prompts.NEUTRAL_VERSION]
        self.assertEqual(base.replace(prompts.AGREEMENT_RULES, prompts.NEUTRAL_RULES), neutral)
        self.assertNotIn("agree", neutral)
        self.assertIn("1. Return block only", neutral)
        self.assertIn("2. Return defer when quality.status is invalid", neutral)

    def test_cost_upper_bound_within_budget(self):
        estimate = driver.estimate()
        self.assertEqual(estimate["calls"], 320)
        self.assertTrue(estimate["upper_bound_within_budget"])

    def test_dry_run_refuses_a_key(self):
        with self.assertRaises(ValueError):
            driver.run(live=False, output=self.output, api_key="x")


if __name__ == "__main__":
    unittest.main()
