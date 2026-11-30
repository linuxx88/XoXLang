"""Unit tests for comparative decision conditions A, B, and X.
"""
import unittest

from xoxlang.core_semantics import DefinednessPreconditionError

from experiments.quasicrystals.baselines.baseline_a_classic import ConditionA
from experiments.quasicrystals.baselines.baseline_b_structured import ConditionB
from experiments.quasicrystals.baselines.condition_x_xox import ConditionX
from experiments.quasicrystals.generators.fibonacci import FibonacciGenerator
from experiments.quasicrystals.models import SpatialQuery, WindowQuery
from experiments.quasicrystals.oracle import FactiveOracle


class TestConditions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.oracle = FactiveOracle()
        cls.cond_a = ConditionA()
        cls.cond_b = ConditionB(oracle=cls.oracle)
        cls.cond_x = ConditionX(oracle=cls.oracle)

        # Create 3 canonical query scenarios
        # 1. Contradiction query (impossible 'SS' in Fibonacci)
        cls.q_contradiction = SpatialQuery(
            query_id="q_contra",
            dimension=1,
            raw_data=WindowQuery(
                index=0,
                width=2,
                observed_symbols=("S", "S"),
                mask_indices=(),
                target_next_symbol="L",
                ground_truth_p=True,
            ),
            ground_truth_p=True,
        )

        # 2. Invariant True query ('S' is always followed by 'L' in Fibonacci)
        s_idx = cls.oracle.fibonacci_word.index("S")
        cls.q_true = SpatialQuery(
            query_id="q_true",
            dimension=1,
            raw_data=WindowQuery(
                index=s_idx,
                width=1,
                observed_symbols=("S",),
                mask_indices=(),
                target_next_symbol="L",
                ground_truth_p=True,
            ),
            ground_truth_p=True,
        )

        # 3. Unresolved query ('L' is followed by both 'L' and 'S')
        l_idx = cls.oracle.fibonacci_word.index("L")
        cls.q_unresolved = SpatialQuery(
            query_id="q_unres",
            dimension=1,
            raw_data=WindowQuery(
                index=l_idx,
                width=1,
                observed_symbols=("L",),
                mask_indices=(),
                target_next_symbol=cls.oracle.fibonacci_word[l_idx + 1],
                ground_truth_p=(cls.oracle.fibonacci_word[l_idx + 1] == "L"),
            ),
            ground_truth_p=(cls.oracle.fibonacci_word[l_idx + 1] == "L"),
        )

    def test_condition_a_behavior(self):
        """Condition A masks contradiction and asserts false certainty on unresolved cases."""
        res_contra = self.cond_a.classify(self.q_contradiction)
        self.assertIsInstance(res_contra.decision, bool)
        self.assertEqual(res_contra.status, "DECIDED")  # Masks contradiction!

        res_unres = self.cond_a.classify(self.q_unresolved)
        self.assertIsInstance(res_unres.decision, bool)
        self.assertEqual(res_unres.status, "DECIDED")  # False certainty!

    def test_condition_b_behavior(self):
        """Condition B catches contradiction and abstains on unresolved cases."""
        res_contra = self.cond_b.classify(self.q_contradiction)
        self.assertIsNone(res_contra.decision)
        self.assertEqual(res_contra.status, "CONTRADICTION_FAIL_CLOSED")

        res_true = self.cond_b.classify(self.q_true)
        self.assertTrue(res_true.decision)
        self.assertEqual(res_true.status, "DECIDED")

        res_unres = self.cond_b.classify(self.q_unresolved)
        self.assertIsNone(res_unres.decision)
        self.assertEqual(res_unres.status, "ABSTAINED")

    def test_condition_x_behavior(self):
        """Condition X executes native XoX compiler and strictly halts on contradiction."""
        # Contradiction: must fail-closed
        res_contra = self.cond_x.classify(self.q_contradiction)
        self.assertIsNone(res_contra.decision)
        self.assertEqual(res_contra.status, "CONTRADICTION_FAIL_CLOSED")
        self.assertIn("DefinednessPreconditionError", res_contra.error)

        # Contradiction: raising variant
        with self.assertRaises(DefinednessPreconditionError):
            self.cond_x.classify(self.q_contradiction, raise_on_contradiction=True)

        # Invariant True: executes if branch
        res_true = self.cond_x.classify(self.q_true)
        self.assertTrue(res_true.decision)
        self.assertEqual(res_true.status, "DECIDED")

        # Unresolved: executes xen branch with unwrap_or(False)
        res_unres = self.cond_x.classify(self.q_unresolved)
        self.assertFalse(res_unres.decision)  # unwrap_or fallback default
        self.assertEqual(res_unres.status, "ABSTAINED")


if __name__ == "__main__":
    unittest.main()
