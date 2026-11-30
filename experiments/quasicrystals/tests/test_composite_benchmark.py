"""Unit tests for composite_benchmark.py (K3, CONTRADICTION, xen:, Condition B, determinism).
"""
from __future__ import annotations

import unittest
from typing import Any, Dict, List, Tuple

from experiments.quasicrystals.composite_benchmark import (
    CONTRADICTION,
    FALSE,
    TRUE,
    UNKNOWN,
    eval_b_and,
    eval_b_not,
    eval_b_or,
    eval_b_xen,
    k3_and,
    k3_not,
    k3_or,
    k3_xen,
    run_composite_benchmark,
)


def _find_metric_values(obj: Any, target_keys: Tuple[str, ...]) -> Dict[str, List[Any]]:
    """Recursively collect values for target metric keys from a benchmark result dict."""
    found: Dict[str, List[Any]] = {k: [] for k in target_keys}

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k in found:
                    found[k].append(v)
                _walk(v)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(obj)
    return found


class TestCompositeBenchmark(unittest.TestCase):
    def test_k3_and_truth_table_all_9_cells(self) -> None:
        expected = {
            (TRUE, TRUE): TRUE,
            (TRUE, FALSE): FALSE,
            (TRUE, UNKNOWN): UNKNOWN,
            (FALSE, TRUE): FALSE,
            (FALSE, FALSE): FALSE,
            (FALSE, UNKNOWN): FALSE,
            (UNKNOWN, TRUE): UNKNOWN,
            (UNKNOWN, FALSE): FALSE,
            (UNKNOWN, UNKNOWN): UNKNOWN,
        }
        for (a, b), out in expected.items():
            with self.subTest(a=a, b=b):
                self.assertEqual(k3_and(a, b), out)

    def test_k3_or_truth_table_all_9_cells(self) -> None:
        expected = {
            (TRUE, TRUE): TRUE,
            (TRUE, FALSE): TRUE,
            (TRUE, UNKNOWN): TRUE,
            (FALSE, TRUE): TRUE,
            (FALSE, FALSE): FALSE,
            (FALSE, UNKNOWN): UNKNOWN,
            (UNKNOWN, TRUE): TRUE,
            (UNKNOWN, FALSE): UNKNOWN,
            (UNKNOWN, UNKNOWN): UNKNOWN,
        }
        for (a, b), out in expected.items():
            with self.subTest(a=a, b=b):
                self.assertEqual(k3_or(a, b), out)

    def test_k3_not_truth_table_all_3_cells(self) -> None:
        expected = {
            TRUE: FALSE,
            FALSE: TRUE,
            UNKNOWN: UNKNOWN,
        }
        for a, out in expected.items():
            with self.subTest(a=a):
                self.assertEqual(k3_not(a), out)

    def test_contradiction_contamination_all_7_cases(self) -> None:
        self.assertEqual(k3_and(CONTRADICTION, TRUE), CONTRADICTION)
        self.assertEqual(k3_and(TRUE, CONTRADICTION), CONTRADICTION)
        self.assertEqual(k3_not(k3_or(FALSE, CONTRADICTION)), CONTRADICTION)
        self.assertEqual(k3_not(CONTRADICTION), CONTRADICTION)
        self.assertEqual(k3_and(FALSE, CONTRADICTION), CONTRADICTION)
        self.assertEqual(k3_or(TRUE, CONTRADICTION), CONTRADICTION)
        self.assertEqual(k3_xen(CONTRADICTION, TRUE), CONTRADICTION)

    def test_xen_isolation(self) -> None:
        self.assertEqual(k3_xen(UNKNOWN, TRUE), TRUE)
        self.assertEqual(k3_xen(UNKNOWN, FALSE), FALSE)
        self.assertEqual(k3_xen(TRUE, FALSE), TRUE)
        self.assertEqual(k3_xen(FALSE, TRUE), FALSE)
        self.assertEqual(k3_xen(CONTRADICTION, TRUE), CONTRADICTION)
        self.assertEqual(k3_xen(UNKNOWN, CONTRADICTION), CONTRADICTION)

    def test_condition_b_optional_bool_contrast(self) -> None:
        self.assertIs(eval_b_and(False, None), False)
        self.assertIs(eval_b_or(True, None), True)
        self.assertIs(eval_b_not(None), True)
        self.assertIs(eval_b_xen(None, True), True)

    def test_run_composite_benchmark_determinism(self) -> None:
        res1 = run_composite_benchmark(n_formulas=60, warmup=5, seed=7)
        res2 = run_composite_benchmark(n_formulas=60, warmup=5, seed=7)

        sha1 = res1["metadata"]["determinism_sha256"]
        sha2 = res2["metadata"]["determinism_sha256"]
        self.assertIsInstance(sha1, str)
        self.assertTrue(len(sha1) > 0)
        self.assertEqual(sha1, sha2)

        metric_keys = ("M1_comp", "M2_comp", "M3_comp_count", "M3_comp_rate", "M5_comp")
        m1 = _find_metric_values(res1, metric_keys)
        m2 = _find_metric_values(res2, metric_keys)
        for key in metric_keys:
            self.assertTrue(len(m1[key]) > 0, f"Missing {key} in run_composite_benchmark output")
            self.assertEqual(m1[key], m2[key])


if __name__ == "__main__":
    unittest.main()
