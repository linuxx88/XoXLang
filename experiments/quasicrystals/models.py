"""Data models for quasicrystals experimental protocol V2.1.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Optional, Sequence, Tuple, Union


@dataclass(frozen=True)
class WindowQuery:
    """1D Fibonacci sliding window query."""
    index: int
    width: int
    observed_symbols: Tuple[Optional[str], ...]
    mask_indices: Tuple[int, ...]
    target_next_symbol: str
    ground_truth_p: bool  # True if target_next_symbol == 'L'


@dataclass(frozen=True)
class Vertex:
    """2D Geometric vertex with tolerance-based equality and hashing."""
    x: float
    y: float

    def rounded_coords(self, precision: int = 7) -> Tuple[float, float]:
        # Normalize -0.0 to 0.0
        rx = round(self.x, precision) + 0.0
        ry = round(self.y, precision) + 0.0
        return (rx, ry)

    def __eq__(self, other: Any) -> bool:
        if not isinstance(other, Vertex):
            return False
        return self.rounded_coords() == other.rounded_coords()

    def __hash__(self) -> int:
        return hash(self.rounded_coords())

    def distance_to(self, other: Vertex) -> float:
        return math.hypot(self.x - other.x, self.y - other.y)


@dataclass(frozen=True)
class RobinsonTriangle:
    """Directed Robinson triangle (A: acute, B: obtuse)."""
    kind: str  # 'A' or 'B'
    v0: Vertex  # Apex: 36 deg for A, 108 deg for B
    v1: Vertex  # Base vertex 1
    v2: Vertex  # Base vertex 2


@dataclass(frozen=True)
class Rhombus:
    """P3 Penrose Rhombus (THICK or THIN) assembled from Robinson triangles."""
    rhombus_type: str  # "THICK" or "THIN"
    vertices: Tuple[Vertex, Vertex, Vertex, Vertex]  # 4 boundary vertices
    center: Vertex
    triangles: Tuple[RobinsonTriangle, RobinsonTriangle]


@dataclass(frozen=True)
class PatchQuery:
    """2D Penrose circular patch query."""
    patch_id: int
    center: Vertex
    radius: float
    rhombuses: Tuple[Rhombus, ...]
    noisy_rhombuses: Tuple[Rhombus, ...]
    target_rhombus_type: str  # "THICK" or "THIN"
    ground_truth_p: bool  # True if target_rhombus_type == "THICK"


@dataclass(frozen=True)
class SpatialQuery:
    """Unified spatial query envelope across 1D and 2D domains."""
    query_id: str
    dimension: int  # 1 or 2
    raw_data: Union[WindowQuery, PatchQuery]
    ground_truth_p: bool  # Canonical boolean ground truth for proposition P


@dataclass(frozen=True)
class DecisionResult:
    """Structured decision output produced by an evaluation condition (A, B, X)."""
    condition: str  # "A", "B", or "X"
    query_id: str
    decision: Optional[bool]
    status: str  # "DECIDED", "ABSTAINED", "CONTRADICTION_FAIL_CLOSED", "CONTRADICTION_MASKED"
    latency_ns: int
    error: Optional[str] = None

