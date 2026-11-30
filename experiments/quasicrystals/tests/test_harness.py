"""Unit tests for the comparative experiment harness in run_experiment.py.
"""
from __future__ import annotations

import json
import unittest

from experiments.quasicrystals.run_experiment import (
    CampaignResult,
    build_paired_query_suite,
    run_campaign,
)


class TestExperimentHarness(unittest.TestCase):
    def test_build_paired_query_suite_determinism(self) -> None:
        suite1 = build_paired_query_suite(total_queries=15, seed=42)
        suite2 = build_paired_query_suite(total_queries=15, seed=42)

        self.assertEqual(len(suite1), 15)
        self.assertEqual(
            [(q.query_id, q.dimension, q.ground_truth_p) for q in suite1],
            [(q.query_id, q.dimension, q.ground_truth_p) for q in suite2],
        )

    def test_run_campaign_dry_run_end_to_end(self) -> None:
        result = run_campaign(warmup=2, queries=15, seed=42, dry_run=True)
        self.assertIsInstance(result, CampaignResult)

        self.assertTrue(result.metadata["dry_run"])
        self.assertEqual(result.metadata["warmup_count"], 2)
        self.assertEqual(result.metadata["query_count"], 15)
        self.assertEqual(result.report.n_queries, 15)

        for cond in ("A", "B", "X"):
            self.assertIn(cond, result.memory)
            self.assertGreaterEqual(result.memory[cond].current_bytes, 0)
            self.assertGreaterEqual(result.memory[cond].peak_bytes, 0)

        serialized = json.dumps(result.to_dict())
        self.assertIn("protocol_version", serialized)


if __name__ == "__main__":
    unittest.main()
