"""Condition A: Classic hard binary decision baseline.

Tranches via threshold/majority heuristic without modeling epistemic uncertainty.
Asserts boolean True/False regardless of contradictions or local unresolvability.
"""
from __future__ import annotations

import time
from typing import Optional

from ..models import DecisionResult, PatchQuery, SpatialQuery, WindowQuery


class ConditionA:
    """Baseline A: naive 2-valued decision model without uncertainty awareness."""

    def __init__(self):
        self.name = "Condition A (Classic Binary)"

    def classify(self, query: SpatialQuery) -> DecisionResult:
        """Classify spatial query with classical hard binary thresholding."""
        t0 = time.perf_counter_ns()

        if query.dimension == 1 and isinstance(query.raw_data, WindowQuery):
            wq = query.raw_data
            observed = [c for c in wq.observed_symbols if c is not None]
            l_count = observed.count("L")
            s_count = observed.count("S")
            # Binary majority rule: predict True (symbol == 'L') if L >= S
            decision = (l_count >= s_count) if observed else True
        elif query.dimension == 2 and isinstance(query.raw_data, PatchQuery):
            pq = query.raw_data
            thick_count = sum(1 for r in pq.noisy_rhombuses if r.rhombus_type == "THICK")
            thin_count = len(pq.noisy_rhombuses) - thick_count
            decision = (thick_count >= thin_count)
        else:
            decision = True

        t1 = time.perf_counter_ns()
        latency = t1 - t0

        return DecisionResult(
            condition="A",
            query_id=query.query_id,
            decision=decision,
            status="DECIDED",
            latency_ns=latency,
            error=None,
        )
