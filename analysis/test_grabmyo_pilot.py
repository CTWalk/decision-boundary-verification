"""Small numerical checks for the standalone pilot; no dataset access."""

import unittest
import numpy as np

from grabmyo_development_calibration import features, perturb, weighted_quantile


class PilotChecks(unittest.TestCase):
    def test_bins_and_injected_low_frequency_response(self):
        t = np.arange(4096) / 2048
        x = np.sin(2 * np.pi * 80 * t)[:, None]
        base = features(x)
        self.assertAlmostEqual(base["high_power"], .5, places=10)
        self.assertLess(base["ratio"], 1e-20)
        doses = [features(perturb(x, "sine15", d))["excess"] for d in range(4)]
        self.assertTrue(all(a < b for a, b in zip(doses, doses[1:])))
        self.assertEqual(0, base["plateau"])

    def test_plateaus_and_undefined_spectrum(self):
        flat = np.ones((4096, 2))
        result = features(flat)
        self.assertEqual(1, result["plateau"])
        self.assertIsNone(result["ratio"])
        self.assertIsNone(result["excess"])
        t = np.arange(4096) / 2048
        x = np.sin(2 * np.pi * 10 * t)[:, None]
        doses = [features(perturb(x, "clip", d))["plateau"] for d in range(4)]
        self.assertEqual(0, doses[0])
        self.assertTrue(all(a <= b for a, b in zip(doses, doses[1:])))
        self.assertGreater(doses[-1], doses[0])

    def test_weighted_quantile_does_not_overweight_large_cells(self):
        self.assertEqual(10, weighted_quantile([0, 1, 10], [.25, .25, .5], .75))
        self.assertEqual(1, weighted_quantile([0, 1, 10], [.25, .25, .5], .5))


    def test_amended_plateau_veto_rule(self):
        from grabmyo_p4_confirmation import group_score, window_score, status
        t = {"p95": .01, "p99": .03}
        self.assertEqual(1, group_score(.005, 0, t))
        self.assertEqual(0, group_score(.04, 0, t))
        self.assertAlmostEqual(.5, group_score(.02, 0, t))
        self.assertEqual(0, group_score(.0, 1e-4, t))  # any plateau vetoes
        self.assertIsNone(group_score(None, 0, t))
        self.assertIsNone(window_score([1.0, None]))
        self.assertEqual(["invalid", "invalid", "degraded", "good"],
                         [status(s) for s in (None, .49, .5, .85)])


if __name__ == "__main__":
    unittest.main()
