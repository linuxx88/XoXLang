"""Fibonacci 1D sequence generator and deterministic sliding window sampler.
"""
from __future__ import annotations

import random
from typing import List, Sequence, Tuple, Optional

from ..models import WindowQuery, SpatialQuery

PHI = (1.0 + 5.0**0.5) / 2.0


class FibonacciGenerator:
    """Deterministic Fibonacci 1D quasicrystal generator and query sampler."""

    def __init__(self, seed: int = 0x5F3759DF):
        self.seed = seed
        self._canonical_word: Optional[str] = None

    def build_canonical_word(self, steps: int = 10) -> str:
        """Construct the finite word w_11 (length 144 = 89 L + 55 S) by applying substitution steps to 'L'."""
        w = "L"
        for _ in range(steps):
            next_chars = []
            for char in w:
                if char == "L":
                    next_chars.append("LS")
                elif char == "S":
                    next_chars.append("L")
                else:
                    raise ValueError(f"Unknown symbol: {char}")
            w = "".join(next_chars)
        self._canonical_word = w
        return w

    @property
    def canonical_word(self) -> str:
        if self._canonical_word is None:
            self.build_canonical_word(10)
        return self._canonical_word

    def sample_windows(
        self,
        count: int = 1000,
        widths: Sequence[int] = (3, 5, 8),
        mask_ratios: Sequence[float] = (0.0, 0.2, 0.4),
    ) -> List[SpatialQuery]:
        """Sample deterministic sliding window queries from the canonical Fibonacci word."""
        word = self.canonical_word
        word_len = len(word)
        rng = random.Random(self.seed)

        queries: List[SpatialQuery] = []
        for i in range(count):
            w_len = rng.choice(widths)
            mask_ratio = rng.choice(mask_ratios)

            max_start = word_len - w_len - 1
            if max_start < 0:
                raise ValueError(f"Window length {w_len} too large for word length {word_len}")
            start_idx = rng.randint(0, max_start)

            subword = list(word[start_idx : start_idx + w_len])
            target_next = word[start_idx + w_len]

            num_masks = int(round(w_len * mask_ratio))
            if num_masks > 0:
                mask_indices = tuple(sorted(rng.sample(range(w_len), min(num_masks, w_len))))
            else:
                mask_indices = ()

            observed: List[Optional[str]] = list(subword)
            for m_idx in mask_indices:
                observed[m_idx] = None

            wq = WindowQuery(
                index=start_idx,
                width=w_len,
                observed_symbols=tuple(observed),
                mask_indices=mask_indices,
                target_next_symbol=target_next,
                ground_truth_p=(target_next == "L"),
            )

            sq = SpatialQuery(
                query_id=f"fib_1d_{i:04d}",
                dimension=1,
                raw_data=wq,
                ground_truth_p=wq.ground_truth_p,
            )
            queries.append(sq)

        return queries
