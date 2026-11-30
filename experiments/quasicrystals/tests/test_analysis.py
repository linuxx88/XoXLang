"""Unit tests for StatisticalAnalysis in experiments/quasicrystals/analysis.py.
"""
from __future__ import annotations

import json
import unittest

from experiments.quasicrystals.analysis import (
    BenchmarkReport,
    BootstrapCI,
    StatisticalAnalysis,
    WilcoxonResult,
)
from experiments.quasicrystals.models import DecisionResult
from experiments.quasicrystals.oracle import OracleVerdict


def _make_result(
    condition: str,
    query_id: str,
    decision: bool | None,
    status: str,
    latency_ns: int = 1000,
) -> DecisionResult:
    return DecisionResult(
        condition=condition,
        query_id=query_id,
        decision=decision,
        status=status,
        latency_ns=latency_ns,
        error=None,
    )


def _make_verdict(status: str, ground_truth: bool) -> OracleVerdict:
    if status == "CONTRADICTION":
        return OracleVerdict("CONTRADICTION", 0, 0, 0, ground_truth)
    if status == "TRUE":
        return OracleVerdict("TRUE", 2, 2, 0, ground_truth)
    if status == "FALSE":
        return OracleVerdict("FALSE", 2, 0, 2, ground_truth)
    return OracleVerdict("UNRESOLVED", 2, 1, 1, ground_truth)


class TestStatisticalAnalysis(unittest.TestCase):
    def test_wilcoxon_zero_diff_exclusion_and_all_zero(self) -> None:
        analyzer = StatisticalAnalysis(alpha=0.01, bootstrap_resamples=200, seed=7)

        # 2 zero diffs + 10 strictly positive diffs
        sample_x = [1.0, 2.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0]
        sample_b = [1.0, 2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        res = analyzer.wilcoxon_signed_rank(sample_x, sample_b)
        self.assertIsInstance(res, WilcoxonResult)
        self.assertEqual(res.n_total, 12)
        self.assertEqual(res.n_nonzero, 10)
        self.assertEqual(res.w_minus, 0.0)
        self.assertEqual(res.w_plus, 55.0)
        self.assertLess(res.p_value, 0.01)
        self.assertTrue(res.significant)

        # All-zero diffs
        res_zero = analyzer.wilcoxon_signed_rank([5.0, 5.0, 5.0], [5.0, 5.0, 5.0])
        self.assertEqual(res_zero.n_nonzero, 0)
        self.assertEqual(res_zero.p_value, 1.0)
        self.assertFalse(res_zero.significant)

    def test_wilcoxon_tie_handling_and_rank_sum(self) -> None:
        analyzer = StatisticalAnalysis(alpha=0.01, bootstrap_resamples=200, seed=7)
        # |diffs| = [1, 1, 2, 2, 2, 3] -> ranks: 1.5, 1.5, 4.0, 4.0, 4.0, 6.0
        sample_x = [1.0, -1.0, 2.0, 2.0, -2.0, 3.0]
        sample_b = [0.0] * 6
        res = analyzer.wilcoxon_signed_rank(sample_x, sample_b)
        self.assertEqual(res.n_nonzero, 6)
        self.assertAlmostEqual(res.w_plus, 1.5 + 4.0 + 4.0 + 6.0, places=9)
        self.assertAlmostEqual(res.w_minus, 1.5 + 4.0, places=9)
        self.assertAlmostEqual(res.w_plus + res.w_minus, 6 * 7 / 2.0, places=9)

    def test_paired_bootstrap_determinism_and_bounds(self) -> None:
        a1 = StatisticalAnalysis(alpha=0.01, bootstrap_resamples=500, seed=1234)
        a2 = StatisticalAnalysis(alpha=0.01, bootstrap_resamples=500, seed=1234)
        x = [10.0, 12.0, 14.0, 11.0, 13.0, 15.0, 16.0, 12.0]
        b = [8.0, 9.0, 11.0, 10.0, 10.0, 12.0, 13.0, 11.0]

        ci1 = a1.paired_bootstrap_ci(x, b, statistic="mean")
        ci2 = a2.paired_bootstrap_ci(x, b, statistic="mean")
        self.assertIsInstance(ci1, BootstrapCI)
        self.assertEqual(ci1, ci2)
        self.assertEqual(ci1.confidence_level, 0.95)
        self.assertLessEqual(ci1.ci_lower, ci1.estimate)
        self.assertLessEqual(ci1.estimate, ci1.ci_upper)

    def test_compute_paired_metrics_m1_m2_m3_m5_and_json(self) -> None:
        oracle = [
            _make_verdict("TRUE", True),
            _make_verdict("FALSE", False),
            _make_verdict("UNRESOLVED", True),
            _make_verdict("CONTRADICTION", False),
        ]
        # Condition A: decides on everything -> M2 > 0, M3 = 1
        res_a = [
            _make_result("A", "q0", True, "DECIDED", 100),
            _make_result("A", "q1", False, "DECIDED", 100),
            _make_result("A", "q2", False, "DECIDED", 100),
            _make_result("A", "q3", True, "DECIDED", 100),
        ]
        # Condition B: oracle-faithful with sentinels
        res_b = [
            _make_result("B", "q0", True, "DECIDED", 1000),
            _make_result("B", "q1", False, "DECIDED", 1000),
            _make_result("B", "q2", None, "ABSTAINED", 1000),
            _make_result("B", "q3", None, "CONTRADICTION_FAIL_CLOSED", 1000),
        ]
        # Condition X: K3 faithful + fail-closed, latency <= 1.25x B
        res_x = [
            _make_result("X", "q0", True, "DECIDED", 1100),
            _make_result("X", "q1", False, "DECIDED", 1100),
            _make_result("X", "q2", False, "ABSTAINED", 1100),
            _make_result("X", "q3", None, "CONTRADICTION_FAIL_CLOSED", 1100),
        ]

        analyzer = StatisticalAnalysis(alpha=0.01, bootstrap_resamples=200, seed=42)
        report = analyzer.compute_paired_metrics(res_a, res_b, res_x, oracle)
        self.assertIsInstance(report, BenchmarkReport)

        # Condition A: 2/4 accurate, 2/2 false certainty on undecidable/contradiction, 1 masked contradiction
        self.assertAlmostEqual(report.metrics_a.m1_geometric_accuracy, 0.5)
        self.assertAlmostEqual(report.metrics_a.m2_false_certainty_rate, 1.0)
        self.assertEqual(report.metrics_a.m3_contradiction_masking_count, 1)

        # Condition X: M2=0.0, M3=0, M5=1.0, p50 ratio=1.10 <= 1.25 -> overall_pass=True
        self.assertAlmostEqual(report.metrics_x.m1_geometric_accuracy, 0.5)
        self.assertEqual(report.metrics_x.m2_false_certainty_rate, 0.0)
        self.assertEqual(report.metrics_x.m3_contradiction_masking_count, 0)
        self.assertEqual(report.metrics_x.m5_k3_composition_coherence, 1.0)
        self.assertAlmostEqual(report.latency_p50_ratio_x_over_b, 1.1)
        self.assertTrue(report.overall_pass)

        # JSON serializable
        payload = json.dumps(report.to_dict())
        self.assertIn("overall_pass", payload)


if __name__ == "__main__":
    unittest.main()
