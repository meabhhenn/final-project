from __future__ import annotations

import unittest

from drift.analysis import evaluate_metric, mann_kendall_p_value, theil_sen


class AnalysisTests(unittest.TestCase):
    def test_theil_sen_detects_positive_trend(self) -> None:
        slope, interval = theil_sen([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
        self.assertEqual(slope, 1.0)
        self.assertGreater(interval[0], 0)

    def test_mann_kendall_detects_monotonic_series(self) -> None:
        self.assertLess(mann_kendall_p_value(list(range(12))), 0.05)

    def test_detection_requires_all_gates(self) -> None:
        result = evaluate_metric(
            "M3",
            [7.4, 7.5, 7.6, 7.5, 7.4, 7.6],
            [8.5, 9.5, 10.5, 11.5],
            size_multiplier=2.5,
            min_change=0.75,
            trend_window=10,
            alpha=0.05,
            min_valid_weeks=3,
            persistence_weeks=4,
            consistency_share=0.75,
        )
        self.assertTrue(result.detected)
        self.assertEqual(set(result.gates), {"G1", "G2", "G3", "G4"})

    def test_stable_series_does_not_pass_change_gate(self) -> None:
        result = evaluate_metric(
            "M3",
            [7.4, 7.5, 7.6, 7.5, 7.4, 7.6],
            [7.5, 7.4, 7.6, 7.5],
            size_multiplier=2.5,
            min_change=0.75,
            trend_window=10,
            alpha=0.05,
            min_valid_weeks=3,
            persistence_weeks=4,
            consistency_share=0.75,
        )
        self.assertFalse(result.detected)
        self.assertFalse(result.gates["G2"].passed)


if __name__ == "__main__":
    unittest.main()
