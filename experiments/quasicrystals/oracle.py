"""Factive Oracle for hierarchical evaluation of spatial queries in quasicrystals.

Follows Protocol V2.1:
1. CONTRADICTION (|W_factive| = 0): Zero admissible realities. Immediate fail-closed.
2. TRUE (|W_factive| >= 1): Invariant True across all admissible realities.
3. FALSE (|W_factive| >= 1): Invariant False across all admissible realities.
4. UNRESOLVED (|W_factive| >= 2): Evidential conflict / multiple distinct outcomes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple, Union

from .generators.fibonacci import FibonacciGenerator
from .generators.penrose_p3 import PenroseP3Generator
from .models import PatchQuery, Rhombus, SpatialQuery, Vertex, WindowQuery


@dataclass(frozen=True)
class OracleVerdict:
    """Canonical verdict returned by the Factive Oracle."""
    status: str  # "CONTRADICTION", "TRUE", "FALSE", "UNRESOLVED"
    admissible_worlds: int
    true_count: int
    false_count: int
    ground_truth: bool

    @property
    def is_contradiction(self) -> bool:
        return self.status == "CONTRADICTION"

    @property
    def is_unresolved(self) -> bool:
        return self.status == "UNRESOLVED"

    @property
    def is_known(self) -> bool:
        return self.status in ("TRUE", "FALSE")


class FactiveOracle:
    """Mathematical Oracle evaluating propositions over admissible realities W_factive."""

    def __init__(
        self,
        canonical_fibonacci_word: Optional[str] = None,
        canonical_penrose_tiling: Optional[List[Rhombus]] = None,
    ):
        if canonical_fibonacci_word is None:
            self.fibonacci_word = FibonacciGenerator().canonical_word
        else:
            self.fibonacci_word = canonical_fibonacci_word

        if canonical_penrose_tiling is None:
            self.penrose_tiling = PenroseP3Generator().generate_tiling(generations=6)
        else:
            self.penrose_tiling = canonical_penrose_tiling

        # Build spatial grid for 2D Penrose tiling
        self._build_penrose_spatial_grid()

    def _build_penrose_spatial_grid(self) -> None:
        """Construct spatial hash grid for O(1) rhombus proximity queries."""
        if not self.penrose_tiling:
            self.spatial_grid = {}
            self.rhombus_side = 1.0
            self.cell_size = 1.0
            return

        r0 = self.penrose_tiling[0]
        self.rhombus_side = math.hypot(
            r0.vertices[0].x - r0.vertices[1].x,
            r0.vertices[0].y - r0.vertices[1].y,
        )
        self.cell_size = max(0.01, 2.0 * self.rhombus_side)
        self.spatial_grid: Dict[Tuple[int, int], List[Rhombus]] = {}

        for r in self.penrose_tiling:
            cx = int(math.floor(r.center.x / self.cell_size))
            cy = int(math.floor(r.center.y / self.cell_size))
            self.spatial_grid.setdefault((cx, cy), []).append(r)

    def _find_matching_rhombus(
        self,
        x: float,
        y: float,
        r_type: str,
        tol: float,
        exclude_set: Optional[set] = None,
    ) -> Optional[Rhombus]:
        """Lookup matching rhombus in the spatial hash grid, enforcing injective matching."""
        c_x = int(math.floor(x / self.cell_size))
        c_y = int(math.floor(y / self.cell_size))

        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cell = (c_x + dx, c_y + dy)
                for candidate in self.spatial_grid.get(cell, []):
                    if exclude_set is not None and id(candidate) in exclude_set:
                        continue
                    if candidate.rhombus_type == r_type:
                        if math.hypot(candidate.center.x - x, candidate.center.y - y) <= tol:
                            return candidate
        return None

    def evaluate_1d(self, query: WindowQuery) -> OracleVerdict:
        """Evaluate 1D Fibonacci sliding window query against canonical global word."""
        observed = query.observed_symbols
        w_len = len(observed)
        word = self.fibonacci_word
        word_len = len(word)

        # Quick check for impossible Fibonacci substrings (e.g. 'SS')
        obs_chars = "".join(c for c in observed if c is not None)
        if "SS" in obs_chars:
            return OracleVerdict(
                status="CONTRADICTION",
                admissible_worlds=0,
                true_count=0,
                false_count=0,
                ground_truth=query.ground_truth_p,
            )

        # Search all admissible occurrences of observed window in global word
        matching_indices: List[int] = []
        max_start = word_len - w_len - 1
        for j in range(max_start + 1):
            matched = True
            for i, sym in enumerate(observed):
                if sym is not None and word[j + i] != sym:
                    matched = False
                    break
            if matched:
                matching_indices.append(j)

        admissible_count = len(matching_indices)

        # 1. Priority 1: CONTRADICTION (|W_factive| = 0)
        if admissible_count == 0:
            return OracleVerdict(
                status="CONTRADICTION",
                admissible_worlds=0,
                true_count=0,
                false_count=0,
                ground_truth=query.ground_truth_p,
            )

        # Evaluate target proposition P (next symbol == 'L') on each admissible world
        true_count = sum(1 for j in matching_indices if word[j + w_len] == "L")
        false_count = admissible_count - true_count

        # 2. Priority 2: TRUE (all admissible worlds yield True)
        if true_count == admissible_count:
            return OracleVerdict(
                status="TRUE",
                admissible_worlds=admissible_count,
                true_count=true_count,
                false_count=false_count,
                ground_truth=query.ground_truth_p,
            )

        # 3. Priority 3: FALSE (all admissible worlds yield False)
        if false_count == admissible_count:
            return OracleVerdict(
                status="FALSE",
                admissible_worlds=admissible_count,
                true_count=true_count,
                false_count=false_count,
                ground_truth=query.ground_truth_p,
            )

        # 4. Priority 4: UNRESOLVED (|W_factive| >= 2 with variance)
        return OracleVerdict(
            status="UNRESOLVED",
            admissible_worlds=admissible_count,
            true_count=true_count,
            false_count=false_count,
            ground_truth=query.ground_truth_p,
        )

    def evaluate_2d(self, query: PatchQuery) -> OracleVerdict:
        """Evaluate 2D Penrose patch query against canonical global tiling."""
        obs_rhombuses = query.noisy_rhombuses
        if not obs_rhombuses:
            return OracleVerdict(
                status="CONTRADICTION",
                admissible_worlds=0,
                true_count=0,
                false_count=0,
                ground_truth=query.ground_truth_p,
            )

        center_x = query.center.x
        center_y = query.center.y
        angles = [k * math.pi / 5.0 for k in range(10)]
        tol = max(0.05, 0.5 * self.rhombus_side)

        matching_centers: List[Rhombus] = []

        # Find admissible patch placements across the global tiling
        for cand in self.penrose_tiling:
            # Quick filter: center candidate must match target type
            if cand.rhombus_type != query.target_rhombus_type:
                continue

            for theta in angles:
                cos_t = math.cos(theta)
                sin_t = math.sin(theta)
                all_matched = True
                used_rhombuses = set()

                for obs in obs_rhombuses:
                    dx = obs.center.x - center_x
                    dy = obs.center.y - center_y
                    rx = cos_t * dx - sin_t * dy + cand.center.x
                    ry = sin_t * dx + cos_t * dy + cand.center.y

                    match_r = self._find_matching_rhombus(
                        rx, ry, obs.rhombus_type, tol, exclude_set=used_rhombuses
                    )
                    if match_r is None:
                        all_matched = False
                        break
                    used_rhombuses.add(id(match_r))

                if all_matched:
                    matching_centers.append(cand)
                    break

        admissible_count = len(matching_centers)

        # 1. Priority 1: CONTRADICTION (|W_factive| = 0)
        if admissible_count == 0:
            return OracleVerdict(
                status="CONTRADICTION",
                admissible_worlds=0,
                true_count=0,
                false_count=0,
                ground_truth=query.ground_truth_p,
            )

        # Evaluate target proposition P (target_rhombus_type == "THICK")
        true_count = sum(1 for c in matching_centers if c.rhombus_type == "THICK")
        false_count = admissible_count - true_count

        # 2. Priority 2: TRUE
        if true_count == admissible_count:
            return OracleVerdict(
                status="TRUE",
                admissible_worlds=admissible_count,
                true_count=true_count,
                false_count=false_count,
                ground_truth=query.ground_truth_p,
            )

        # 3. Priority 3: FALSE
        if false_count == admissible_count:
            return OracleVerdict(
                status="FALSE",
                admissible_worlds=admissible_count,
                true_count=true_count,
                false_count=false_count,
                ground_truth=query.ground_truth_p,
            )

        # 4. Priority 4: UNRESOLVED
        return OracleVerdict(
            status="UNRESOLVED",
            admissible_worlds=admissible_count,
            true_count=true_count,
            false_count=false_count,
            ground_truth=query.ground_truth_p,
        )

    def evaluate_query(self, query: SpatialQuery) -> OracleVerdict:
        """Unified dispatch for 1D or 2D SpatialQuery."""
        if query.dimension == 1 and isinstance(query.raw_data, WindowQuery):
            return self.evaluate_1d(query.raw_data)
        elif query.dimension == 2 and isinstance(query.raw_data, PatchQuery):
            return self.evaluate_2d(query.raw_data)
        else:
            raise ValueError(f"Unsupported query type or dimension: {query.dimension}")
