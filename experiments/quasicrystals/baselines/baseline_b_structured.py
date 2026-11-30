"""Condition B: Structured binary baseline with Optional[bool] sentinels.

Uses standard Python conventions (None, enum status, manual guards)
to model uncertainty without native first-class ternary logic.
"""
from __future__ import annotations

import time
from typing import Optional

from ..models import DecisionResult, SpatialQuery
from ..oracle import FactiveOracle, OracleVerdict


class ConditionB:
    """Baseline B: structured decision model using Optional[bool] and ad-hoc guards."""

    def __init__(self, oracle: Optional[FactiveOracle] = None):
        self.name = "Condition B (Structured Sentinels)"
        self.oracle = oracle or FactiveOracle()

    def classify(self, query: SpatialQuery) -> DecisionResult:
        """Classify spatial query using oracle consultation and Optional[bool] sentinels."""
        t0 = time.perf_counter_ns()

        verdict: OracleVerdict = self.oracle.evaluate_query(query)

        if verdict.is_contradiction:
            decision = None
            status = "CONTRADICTION_FAIL_CLOSED"
        elif verdict.is_unresolved:
            decision = None
            status = "ABSTAINED"
        elif verdict.status == "TRUE":
            decision = True
            status = "DECIDED"
        elif verdict.status == "FALSE":
            decision = False
            status = "DECIDED"
        else:
            decision = None
            status = "UNCERTAIN"

        t1 = time.perf_counter_ns()
        latency = t1 - t0

        return DecisionResult(
            condition="B",
            query_id=query.query_id,
            decision=decision,
            status=status,
            latency_ns=latency,
            error=None,
        )
