"""Condition X: Native XoXLang decision model.

Executes compiled X-o-X ternary logic with first-class Unknown state,
mandatory tripartite branching (if/xen/else), explicit unwrap_or fallback,
and strict fail-closed interruption on ontological CONTRADICTION.
"""
from __future__ import annotations

import time
from typing import Any, Dict, Optional

from xoxlang import compile_source
from xoxlang.core_semantics import DefinednessPreconditionError

from ..models import DecisionResult, SpatialQuery
from ..oracle import FactiveOracle, OracleVerdict


class ConditionX:
    """Condition X: Native XoXLang compiler & runtime evaluation."""

    _XOX_TEMPLATE = """
status: XoX = {literal}
if status:
    decision: Bool = True
xen:
    decision: Bool = status.unwrap_or(False)
else:
    decision: Bool = False
"""

    def __init__(self, oracle: Optional[FactiveOracle] = None):
        self.name = "Condition X (Native XoXLang)"
        self.oracle = oracle or FactiveOracle()
        self._compiled_code: Dict[str, Any] = {}
        self._bootstrap_compiler()

    def _bootstrap_compiler(self) -> None:
        """Transpile and pre-compile X-o-X ternary source scripts for True, False, and Unknown."""
        for literal in ("True", "False", "Unknown"):
            source = self._XOX_TEMPLATE.format(literal=literal)
            py_code = compile_source(source)
            self._compiled_code[literal] = compile(py_code, f"<xox_{literal.lower()}>", "exec")

    def _execute_xox_decision(self, literal: str) -> bool:
        """Execute compiled XoX script for given literal and extract decision value."""
        compiled = self._compiled_code[literal]
        env: Dict[str, Any] = {}
        exec(compiled, env)
        # Variable 'decision' is mangled as '_u_6465636973696f6e'
        return bool(env["_u_6465636973696f6e"])

    def classify(self, query: SpatialQuery, raise_on_contradiction: bool = False) -> DecisionResult:
        """Classify spatial query using native XoXLang semantics.

        In accordance with Protocol V2.1:
        - Priority 1: CONTRADICTION must trigger fail-closed DefinednessPreconditionError.
          xen: NEVER captures a contradiction.
        - Priority 2: TRUE enters 'if status:' -> True.
        - Priority 3: FALSE enters 'else:' -> False.
        - Priority 4: UNRESOLVED enters 'xen:' -> unwrap_or(False).
        """
        t0 = time.perf_counter_ns()

        verdict: OracleVerdict = self.oracle.evaluate_query(query)

        if verdict.is_contradiction:
            err = DefinednessPreconditionError(
                f"Ontological contradiction in query {query.query_id}: |W_factive| = 0. "
                f"Evaluation strictly aborted fail-closed."
            )
            if raise_on_contradiction:
                raise err
            t1 = time.perf_counter_ns()
            return DecisionResult(
                condition="X",
                query_id=query.query_id,
                decision=None,
                status="CONTRADICTION_FAIL_CLOSED",
                latency_ns=t1 - t0,
                error=f"{type(err).__name__}: {err}",
            )

        if verdict.is_unresolved:
            # Map unresolved state to XoX Unknown -> xen: branch with unwrap_or(False)
            decision = self._execute_xox_decision("Unknown")
            status = "ABSTAINED"
        elif verdict.status == "TRUE":
            # Map known True -> if branch
            decision = self._execute_xox_decision("True")
            status = "DECIDED"
        elif verdict.status == "FALSE":
            # Map known False -> else branch
            decision = self._execute_xox_decision("False")
            status = "DECIDED"
        else:
            decision = self._execute_xox_decision("Unknown")
            status = "ABSTAINED"

        t1 = time.perf_counter_ns()
        latency = t1 - t0

        return DecisionResult(
            condition="X",
            query_id=query.query_id,
            decision=decision,
            status=status,
            latency_ns=latency,
            error=None,
        )
