"""Unit tests for FactiveOracle under Quasicrystals Protocol V2.1.
"""
import unittest

from experiments.quasicrystals.generators.fibonacci import FibonacciGenerator
from experiments.quasicrystals.generators.penrose_p3 import PenroseP3Generator
from experiments.quasicrystals.models import (
    PatchQuery,
    Rhombus,
    SpatialQuery,
    Vertex,
    WindowQuery,
)
from experiments.quasicrystals.oracle import FactiveOracle, OracleVerdict


class TestFactiveOracle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Build shared generators for test efficiency
        fg = FibonacciGenerator()
        cls.fib_word = fg.canonical_word

        pg = PenroseP3Generator()
        cls.tiling = pg.generate_tiling(generations=5)

        cls.oracle = FactiveOracle(
            canonical_fibonacci_word=cls.fib_word,
            canonical_penrose_tiling=cls.tiling,
        )

    def test_fibonacci_contradiction_priority(self):
        """Verify Priority 1: Impossible observation ('SS') must yield CONTRADICTION (|W_factive|=0)."""
        wq_contradiction = WindowQuery(
            index=0,
            width=2,
            observed_symbols=("S", "S"),
            mask_indices=(),
            target_next_symbol="L",
            ground_truth_p=True,
        )
        verdict = self.oracle.evaluate_1d(wq_contradiction)

        self.assertEqual(verdict.status, "CONTRADICTION")
        self.assertEqual(verdict.admissible_worlds, 0)
        self.assertTrue(verdict.is_contradiction)
        self.assertFalse(verdict.is_known)
        self.assertFalse(verdict.is_unresolved)

    def test_fibonacci_definite_true(self):
        """Verify Priority 2: In Fibonacci, 'S' is strictly followed by 'L' across all worlds."""
        # Find an index in canonical word where symbol is 'S'
        s_idx = self.fib_word.index("S")
        wq_true = WindowQuery(
            index=s_idx,
            width=1,
            observed_symbols=("S",),
            mask_indices=(),
            target_next_symbol="L",
            ground_truth_p=True,
        )
        verdict = self.oracle.evaluate_1d(wq_true)

        self.assertEqual(verdict.status, "TRUE")
        self.assertGreater(verdict.admissible_worlds, 1)
        self.assertEqual(verdict.false_count, 0)
        self.assertTrue(verdict.is_known)
        self.assertFalse(verdict.is_contradiction)
        self.assertFalse(verdict.is_unresolved)

    def test_fibonacci_unresolved_variance(self):
        """Verify Priority 4: 'L' has ambiguous continuations ('L' and 'S'), yielding UNRESOLVED."""
        l_idx = self.fib_word.index("L")
        wq_unresolved = WindowQuery(
            index=l_idx,
            width=1,
            observed_symbols=("L",),
            mask_indices=(),
            target_next_symbol=self.fib_word[l_idx + 1],
            ground_truth_p=(self.fib_word[l_idx + 1] == "L"),
        )
        verdict = self.oracle.evaluate_1d(wq_unresolved)

        self.assertEqual(verdict.status, "UNRESOLVED")
        self.assertGreaterEqual(verdict.admissible_worlds, 2)
        self.assertGreater(verdict.true_count, 0)
        self.assertGreater(verdict.false_count, 0)
        self.assertTrue(verdict.is_unresolved)
        self.assertFalse(verdict.is_known)
        self.assertFalse(verdict.is_contradiction)

    def test_penrose_contradiction_impossible_patch(self):
        """Verify Priority 1 on 2D: Geometrically impossible patch returns CONTRADICTION."""
        # Create an impossible configuration: two rhombuses overlapping with distance 0.01
        # In a valid Penrose tiling, minimum distance between rhombus centers is > 0.15
        c0 = Vertex(0.0, 0.0)
        c_impossible = Vertex(0.01, 0.01)
        v0 = Vertex(0.0, 0.0)

        r1 = Rhombus(rhombus_type="THICK", vertices=(v0, v0, v0, v0), center=c0, triangles=())
        r2 = Rhombus(rhombus_type="THICK", vertices=(v0, v0, v0, v0), center=c_impossible, triangles=())

        pq_impossible = PatchQuery(
            patch_id=9999,
            center=c0,
            radius=1.0,
            rhombuses=(r1, r2),
            noisy_rhombuses=(r1, r2),
            target_rhombus_type="THICK",
            ground_truth_p=True,
        )
        verdict = self.oracle.evaluate_2d(pq_impossible)

        self.assertEqual(verdict.status, "CONTRADICTION")
        self.assertEqual(verdict.admissible_worlds, 0)
        self.assertTrue(verdict.is_contradiction)

    def test_spatial_query_unified_dispatch(self):
        """Verify unified evaluate_query() dispatch."""
        fg = FibonacciGenerator(seed=42)
        windows = fg.sample_windows(count=5)
        for w in windows:
            v = self.oracle.evaluate_query(w)
            self.assertIsInstance(v, OracleVerdict)
            self.assertIn(v.status, ("CONTRADICTION", "TRUE", "FALSE", "UNRESOLVED"))


if __name__ == "__main__":
    unittest.main()
