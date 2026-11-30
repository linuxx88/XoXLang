"""Unit tests for Fibonacci 1D quasicrystal generator.
"""
import unittest

from experiments.quasicrystals.generators.fibonacci import FibonacciGenerator


class TestFibonacciGenerator(unittest.TestCase):
    def setUp(self):
        self.generator = FibonacciGenerator(seed=0x5F3759DF)

    def test_canonical_word_length_and_frequencies(self):
        word = self.generator.canonical_word
        self.assertEqual(len(word), 144, "Canonical Fibonacci word must have length 144 (F_12)")
        self.assertEqual(word.count("L"), 89, "Canonical word must contain exactly 89 L symbols (F_11)")
        self.assertEqual(word.count("S"), 55, "Canonical word must contain exactly 55 S symbols (F_10)")

    def test_substitution_determinism(self):
        gen1 = FibonacciGenerator(seed=123)
        gen2 = FibonacciGenerator(seed=456)
        # Substitution is 100% deterministic independent of seed
        self.assertEqual(gen1.canonical_word, gen2.canonical_word)

    def test_window_sampling_determinism_and_bounds(self):
        queries1 = self.generator.sample_windows(count=50, widths=(3, 5, 8), mask_ratios=(0.0, 0.2, 0.4))
        self.assertEqual(len(queries1), 50)

        # Check determinism with same seed
        gen_same = FibonacciGenerator(seed=0x5F3759DF)
        queries2 = gen_same.sample_windows(count=50, widths=(3, 5, 8), mask_ratios=(0.0, 0.2, 0.4))

        for q1, q2 in zip(queries1, queries2):
            self.assertEqual(q1.query_id, q2.query_id)
            self.assertEqual(q1.raw_data.index, q2.raw_data.index)
            self.assertEqual(q1.raw_data.observed_symbols, q2.raw_data.observed_symbols)
            self.assertEqual(q1.raw_data.target_next_symbol, q2.raw_data.target_next_symbol)
            self.assertEqual(q1.ground_truth_p, q2.ground_truth_p)

    def test_ground_truth_accuracy(self):
        queries = self.generator.sample_windows(count=100)
        word = self.generator.canonical_word

        for q in queries:
            raw = q.raw_data
            idx = raw.index
            w = raw.width
            # Target is the symbol at idx + w
            expected_next = word[idx + w]
            self.assertEqual(raw.target_next_symbol, expected_next)
            self.assertEqual(q.ground_truth_p, (expected_next == "L"))


if __name__ == "__main__":
    unittest.main()
