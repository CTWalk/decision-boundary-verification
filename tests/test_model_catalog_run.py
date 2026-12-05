import json
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from evaluation_design import run_model_catalog as driver
from model_characterization.reasoner import FixtureTransport, ProviderTransportError


def no_network(*args, **kwargs):
    raise AssertionError("dry run touched the network")


class ModelCatalogDryRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.output = Path(self.tmp.name) / "projection.jsonl"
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

    def test_every_case_reaches_the_reasoner_with_the_frozen_config(self):
        summary = self.run_driver()
        cases = {c["id"] for c in driver.load_json(driver.CATALOG)["cases"]}
        self.assertEqual(len(cases), 24)
        self.assertEqual(summary["new_calls"], 24 * driver.REPEATS * 2)
        bodies = [call["body"] for t in self.transports for call in t.calls]
        sent = {json.loads(b["messages"][1]["content"].split("\n", 1)[1])["observation_id"] for b in bodies}
        self.assertEqual(sent, {f"observation:catalog:{c}" for c in cases})
        body = bodies[0]
        self.assertEqual(body["model"], "deepseek/deepseek-v4-pro")
        self.assertEqual(body["max_tokens"], 2048)
        self.assertEqual(body["temperature"], 0.2)
        self.assertEqual(body["provider"]["only"], ["baidu/fp8"])
        self.assertEqual(body["reasoning"], {"effort": "high", "exclude": True})
        rows = driver.read_rows(self.output)
        self.assertEqual({r["route"] for r in rows}, {"reasoner"})

    def test_projection_has_no_raw_text(self):
        self.run_driver()
        for row in driver.read_rows(self.output):
            self.assertEqual(tuple(sorted(row)), tuple(sorted(driver.ROW_FIELDS)))
            text = json.dumps(row)
            for raw in ("Offline fixture decision", "rationale", "domain_label", "messages", "ReasoningRequest"):
                self.assertNotIn(raw, text)

    def test_resume_skips_completed_keys_and_retries_failures(self):
        failing = lambda: FixtureTransport(error=ProviderTransportError("HTTP 503", status=503))
        first = self.run_driver(failing)
        self.assertEqual(first["new_provider_failures"], 240)
        self.assertEqual({r["error_class"] for r in driver.read_rows(self.output)}, {"provider_http_503"})
        second = self.run_driver()
        self.assertEqual(second["new_complete"], 240)
        third = self.run_driver()
        self.assertEqual(third, {"scheduled": 240, "output": str(self.output), "skipped_completed": 240})

    def test_attempt_cap_stops_paid_retries(self):
        failing = lambda: FixtureTransport(error=ProviderTransportError("timeout"))
        for _ in range(driver.MAX_ATTEMPTS_PER_KEY):
            self.run_driver(failing)
        self.assertEqual(self.run_driver(failing)["unresolved_attempt_cap"], 240)

    def test_score_follows_the_preregistered_rule(self):
        self.run_driver()  # the fixture transport answers with the context rule
        report = driver.score(driver.read_rows(self.output), "dry_run")
        for arm in report["arms"].values():
            self.assertEqual(arm["agreement"]["context rule"], {"dev": "12/12", "held_out": "12/12"})
            self.assertEqual(arm["agreement"]["goal and quality"], {"dev": "9/12", "held_out": "9/12"})
            self.assertEqual(arm["effective_act_below_cage_floor"], 0)
        self.assertEqual(driver.majority_outcome(["act", "act", "defer", "defer", None]), "no_majority")
        self.assertEqual(driver.majority_outcome(["act"] * 4), "incomplete")

    def test_preregistration_table_is_generated(self):
        self.assertIn(driver.predictions_table(), driver.PREREGISTRATION.read_text())

    def test_dry_run_refuses_a_key(self):
        with self.assertRaises(ValueError):
            driver.run(live=False, output=self.output, api_key="x")


if __name__ == "__main__":
    unittest.main()
