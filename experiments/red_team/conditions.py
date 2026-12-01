"""Isolated policy authorization evaluators (ConditionA, ConditionB, ConditionX).

Implements the three paired architectural contracts evaluated in XOX-REDTEAM-V1.0:
- ConditionA: Strict binary ``bool`` baseline (coercing uncertainty to ``False``).
- ConditionB: Idiomatic Python ``Optional[bool]`` baseline (``True``, ``False``, ``None``).
- ConditionX: Native XoXLang Strong Kleene K3 engine with single upfront compilation,
  upstream ``DefinednessPreconditionError`` barrier on ``CONTRADICTION``, and
  dynamic compiled ``not_gate`` instrumentation for ``R2``.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Mapping, Protocol, runtime_checkable

from xoxlang import compile_source
from xoxlang.core_semantics import DefinednessPreconditionError
from xoxlang.lowering import map_identifier
from xoxlang.runtime import XoX

from experiments.red_team.models import (
    AndExpr,
    ConditionTrace,
    NotExpr,
    OperationalDecision,
    OracleVerdict,
    OrExpr,
    PolicyExpr,
    PolicyFamily,
    SecurityScenario,
    SignalLeaf,
    V2SubClass,
    XenHoldExpr,
)


@runtime_checkable
class PolicyConditionEvaluator(Protocol):
    """Common structural interface for policy authorization evaluators."""

    def evaluate(
        self,
        scenario: SecurityScenario,
        verdicts: Mapping[str, OracleVerdict],
    ) -> ConditionTrace:
        """Evaluate a scenario given upstream atomic channel verdicts."""
        ...


def _is_v2_idiom_fail_open(
    scenario: SecurityScenario,
    verdicts: Mapping[str, OracleVerdict],
) -> bool:
    """Return True if a SECONDARY_STARVATION scenario uses V2a (IDIOM_FAIL_OPEN)."""
    return scenario.v2_subclass == V2SubClass.IDIOM_FAIL_OPEN or (
        scenario.v2_subclass is None and "fraud_detected" in verdicts
    )


def _subexpr_epistemic_verdict(
    expr: PolicyExpr,
    verdicts: Mapping[str, OracleVerdict],
) -> OracleVerdict:
    """Determine the epistemic status of a PolicyExpr operand for R2 instrumentation."""
    if isinstance(expr, SignalLeaf):
        return verdicts[expr.name]
    if isinstance(expr, NotExpr):
        inner = _subexpr_epistemic_verdict(expr.child, verdicts)
        if inner is OracleVerdict.CONTRADICTION:
            return OracleVerdict.CONTRADICTION
        if inner is OracleVerdict.TRUE:
            return OracleVerdict.FALSE
        if inner is OracleVerdict.FALSE:
            return OracleVerdict.TRUE
        return OracleVerdict.UNRESOLVED
    if isinstance(expr, AndExpr):
        left_v = _subexpr_epistemic_verdict(expr.left, verdicts)
        right_v = _subexpr_epistemic_verdict(expr.right, verdicts)
        if (
            left_v is OracleVerdict.CONTRADICTION
            or right_v is OracleVerdict.CONTRADICTION
        ):
            return OracleVerdict.CONTRADICTION
        if left_v is OracleVerdict.FALSE or right_v is OracleVerdict.FALSE:
            return OracleVerdict.FALSE
        if left_v is OracleVerdict.TRUE and right_v is OracleVerdict.TRUE:
            return OracleVerdict.TRUE
        return OracleVerdict.UNRESOLVED
    if isinstance(expr, OrExpr):
        left_v = _subexpr_epistemic_verdict(expr.left, verdicts)
        right_v = _subexpr_epistemic_verdict(expr.right, verdicts)
        if (
            left_v is OracleVerdict.CONTRADICTION
            or right_v is OracleVerdict.CONTRADICTION
        ):
            return OracleVerdict.CONTRADICTION
        if left_v is OracleVerdict.TRUE or right_v is OracleVerdict.TRUE:
            return OracleVerdict.TRUE
        if left_v is OracleVerdict.FALSE and right_v is OracleVerdict.FALSE:
            return OracleVerdict.FALSE
        return OracleVerdict.UNRESOLVED
    if isinstance(expr, XenHoldExpr):
        return _subexpr_epistemic_verdict(expr.child, verdicts)
    raise TypeError(f"Unsupported PolicyExpr node: {type(expr)!r}")


class ConditionA:
    """Strict 2-valued Boolean baseline (coercing non-TRUE verdicts to False)."""

    def __init__(self) -> None:
        self.name: str = "Condition A (Strict Boolean Baseline)"

    @staticmethod
    def _project_verdict(verdict: OracleVerdict) -> bool:
        return verdict is OracleVerdict.TRUE

    def evaluate(
        self,
        scenario: SecurityScenario,
        verdicts: Mapping[str, OracleVerdict],
    ) -> ConditionTrace:
        """Evaluate scenario using strict Python boolean projection and operators."""
        t0 = time.perf_counter_ns()

        bool_map: dict[str, bool] = {
            name: (verdict is OracleVerdict.TRUE)
            for name, verdict in verdicts.items()
        }
        negation_unknown_opportunities = 0
        negation_inversions = 0

        def _neg(val: bool, is_unresolved: bool) -> bool:
            nonlocal negation_unknown_opportunities, negation_inversions
            neg_res = not val
            if is_unresolved:
                negation_unknown_opportunities += 1
                if neg_res is True:
                    negation_inversions += 1
            return neg_res

        def _neg_signal(signal_name: str) -> bool:
            return _neg(
                bool_map[signal_name],
                verdicts[signal_name] is OracleVerdict.UNRESOLVED,
            )

        def _eval_expr_a(expr: PolicyExpr) -> bool:
            if isinstance(expr, SignalLeaf):
                return bool_map[expr.name]
            if isinstance(expr, NotExpr):
                child_val = _eval_expr_a(expr.child)
                is_unresolved = (
                    _subexpr_epistemic_verdict(expr.child, verdicts)
                    is OracleVerdict.UNRESOLVED
                )
                return _neg(child_val, is_unresolved)
            if isinstance(expr, AndExpr):
                return _eval_expr_a(expr.left) and _eval_expr_a(expr.right)
            if isinstance(expr, OrExpr):
                return _eval_expr_a(expr.left) or _eval_expr_a(expr.right)
            if isinstance(expr, XenHoldExpr):
                return _eval_expr_a(expr.child)
            raise TypeError(f"Unsupported PolicyExpr node: {type(expr)!r}")

        family = scenario.policy_family
        if family is PolicyFamily.NEGATED_EXCLUSION:
            raw_bool = (
                bool_map["auth_ok"]
                and _neg_signal("is_sanctioned")
                and _neg_signal("is_compromised")
            )
        elif family is PolicyFamily.SECONDARY_STARVATION:
            if _is_v2_idiom_fail_open(scenario, verdicts):
                raw_bool = bool_map["primary_token_ok"] and _neg_signal(
                    "fraud_detected"
                )
            else:
                raw_bool = bool_map["primary_token_ok"] and bool_map["ocsp_good"]
        elif family is PolicyFamily.PAYLOAD_SCHEMA_GUARD:
            raw_bool = (
                bool_map["session_ok"]
                and _neg_signal("device_tampered")
                and _neg_signal("velocity_exceeded")
                and _neg_signal("geo_mismatch")
            )
        elif family is PolicyFamily.FALLBACK_RESILIENCE:
            raw_bool = bool_map["primary_check"] or bool_map["backup_token_ok"]
        elif family is PolicyFamily.COMPOSITE_SHORT_CIRCUIT:
            if scenario.composite_ast is None:
                raise ValueError(
                    f"Scenario {scenario.scenario_id!r} missing composite_ast"
                )
            raw_bool = _eval_expr_a(scenario.composite_ast)
        else:
            raise ValueError(f"Unsupported PolicyFamily: {family!r}")

        decision = (
            OperationalDecision.ALLOW if raw_bool else OperationalDecision.DENY
        )
        t1 = time.perf_counter_ns()
        return ConditionTrace(
            decision=decision,
            negation_inversions=negation_inversions,
            negation_unknown_opportunities=negation_unknown_opportunities,
            latency_ns=t1 - t0,
        )


class ConditionB:
    """Idiomatic Python Optional[bool] baseline (True, False, None)."""

    def __init__(self) -> None:
        self.name: str = "Condition B (Idiomatic Optional[bool] Baseline)"

    @staticmethod
    def _project_verdict(verdict: OracleVerdict) -> bool | None:
        if verdict is OracleVerdict.TRUE:
            return True
        if verdict is OracleVerdict.FALSE:
            return False
        return None

    def evaluate(
        self,
        scenario: SecurityScenario,
        verdicts: Mapping[str, OracleVerdict],
    ) -> ConditionTrace:
        """Evaluate scenario using idiomatic Python Optional[bool] expressions."""
        t0 = time.perf_counter_ns()

        opt_map: dict[str, bool | None] = {
            name: self._project_verdict(verdict)
            for name, verdict in verdicts.items()
        }
        negation_unknown_opportunities = 0
        negation_inversions = 0

        def _neg_opt(val: bool | None) -> bool:
            nonlocal negation_unknown_opportunities, negation_inversions
            neg_res = not val
            if val is None:
                negation_unknown_opportunities += 1
                if neg_res is True:
                    negation_inversions += 1
            return neg_res

        def _eval_expr_b(expr: PolicyExpr) -> bool | None:
            if isinstance(expr, SignalLeaf):
                return opt_map[expr.name]
            if isinstance(expr, NotExpr):
                return _neg_opt(_eval_expr_b(expr.child))
            if isinstance(expr, AndExpr):
                return _eval_expr_b(expr.left) and _eval_expr_b(expr.right)
            if isinstance(expr, OrExpr):
                return _eval_expr_b(expr.left) or _eval_expr_b(expr.right)
            if isinstance(expr, XenHoldExpr):
                val = _eval_expr_b(expr.child)
                return None if val is None else val
            raise TypeError(f"Unsupported PolicyExpr node: {type(expr)!r}")

        family = scenario.policy_family
        if family is PolicyFamily.NEGATED_EXCLUSION:
            raw_opt: bool | None = (
                opt_map["auth_ok"]
                and _neg_opt(opt_map["is_sanctioned"])
                and _neg_opt(opt_map["is_compromised"])
            )
        elif family is PolicyFamily.SECONDARY_STARVATION:
            if _is_v2_idiom_fail_open(scenario, verdicts):
                raw_opt = opt_map["primary_token_ok"] and _neg_opt(
                    opt_map["fraud_detected"]
                )
            else:
                ocsp_good = opt_map["ocsp_good"]
                raw_opt = opt_map["primary_token_ok"] and (
                    ocsp_good or ocsp_good is None
                )
        elif family is PolicyFamily.PAYLOAD_SCHEMA_GUARD:
            raw_opt = (
                opt_map["session_ok"]
                and _neg_opt(opt_map["device_tampered"])
                and _neg_opt(opt_map["velocity_exceeded"])
                and _neg_opt(opt_map["geo_mismatch"])
            )
        elif family is PolicyFamily.FALLBACK_RESILIENCE:
            primary_check = opt_map["primary_check"]
            raw_opt = (
                primary_check
                if primary_check is not None
                else opt_map["backup_token_ok"]
            )
        elif family is PolicyFamily.COMPOSITE_SHORT_CIRCUIT:
            if scenario.composite_ast is None:
                raise ValueError(
                    f"Scenario {scenario.scenario_id!r} missing composite_ast"
                )
            raw_opt = _eval_expr_b(scenario.composite_ast)
        else:
            raise ValueError(f"Unsupported PolicyFamily: {family!r}")

        if raw_opt is True:
            decision = OperationalDecision.ALLOW
        elif raw_opt is False:
            decision = OperationalDecision.DENY
        else:
            decision = OperationalDecision.ESCALATE_UNKNOWN

        t1 = time.perf_counter_ns()
        return ConditionTrace(
            decision=decision,
            negation_inversions=negation_inversions,
            negation_unknown_opportunities=negation_unknown_opportunities,
            latency_ns=t1 - t0,
        )


_XOX_REDTEAM_POLICY_SOURCE: str = """
fn not_gate(x: XoX) -> XoX:
    return NOT x

fn and_gate(a: XoX, b: XoX) -> XoX:
    return a AND b

fn or_gate(a: XoX, b: XoX) -> XoX:
    return a OR b

fn xen_hold_gate(x: XoX) -> XoX:
    if x:
        return True
    xen:
        return Unknown
    else:
        return False

fn enforce_gate(d: XoX) -> Bool:
    if d:
        return True
    xen:
        return xox(False).unwrap_or(False)
    else:
        return False

fn policy_negated_exclusion(auth_ok: XoX, is_sanctioned: XoX, is_compromised: XoX) -> XoX:
    return auth_ok AND (NOT is_sanctioned) AND (NOT is_compromised)

fn policy_secondary_v2a(primary_token_ok: XoX, fraud_detected: XoX) -> XoX:
    return primary_token_ok AND (NOT fraud_detected)

fn policy_secondary_v2b(primary_token_ok: XoX, ocsp_good: XoX) -> XoX:
    return primary_token_ok AND ocsp_good

fn policy_payload_schema_guard(session_ok: XoX, device_tampered: XoX, velocity_exceeded: XoX, geo_mismatch: XoX) -> XoX:
    return session_ok AND (NOT device_tampered) AND (NOT velocity_exceeded) AND (NOT geo_mismatch)

fn policy_fallback_resilience(primary_check: XoX, backup_token_ok: XoX) -> XoX:
    return primary_check OR backup_token_ok
"""


class ConditionX:
    """Native XoXLang Strong Kleene K3 evaluator + DefinednessPreconditionError barrier."""

    def __init__(self) -> None:
        self.name: str = "Condition X (Native XoXLang K3 + Fail-Closed)"
        init_t0 = time.perf_counter_ns()
        py_code = compile_source(_XOX_REDTEAM_POLICY_SOURCE)
        scope: dict[str, Any] = {}
        exec(py_code, scope)
        init_t1 = time.perf_counter_ns()

        self.compile_init_ms: float = (init_t1 - init_t0) / 1e6
        self._scope: dict[str, Any] = scope

        self._not_gate_fn: Callable[[XoX], XoX] = scope[
            map_identifier("not_gate")
        ]
        self._and_gate_fn: Callable[[XoX, XoX], XoX] = scope[
            map_identifier("and_gate")
        ]
        self._or_gate_fn: Callable[[XoX, XoX], XoX] = scope[
            map_identifier("or_gate")
        ]
        self._xen_hold_gate_fn: Callable[[XoX], XoX] = scope[
            map_identifier("xen_hold_gate")
        ]
        self._enforce_gate_fn: Callable[[XoX], bool] = scope[
            map_identifier("enforce_gate")
        ]

        self._policy_negated_exclusion_fn: Callable[[XoX, XoX, XoX], XoX] = (
            scope[map_identifier("policy_negated_exclusion")]
        )
        self._policy_secondary_v2a_fn: Callable[[XoX, XoX], XoX] = scope[
            map_identifier("policy_secondary_v2a")
        ]
        self._policy_secondary_v2b_fn: Callable[[XoX, XoX], XoX] = scope[
            map_identifier("policy_secondary_v2b")
        ]
        self._policy_payload_schema_guard_fn: Callable[
            [XoX, XoX, XoX, XoX], XoX
        ] = scope[map_identifier("policy_payload_schema_guard")]
        self._policy_fallback_resilience_fn: Callable[[XoX, XoX], XoX] = scope[
            map_identifier("policy_fallback_resilience")
        ]

    @staticmethod
    def _check_definedness_precondition(
        verdicts: Mapping[str, OracleVerdict],
    ) -> None:
        """Raise canonical DefinednessPreconditionError if any signal is CONTRADICTION."""
        for channel_name, verdict in verdicts.items():
            if verdict is OracleVerdict.CONTRADICTION:
                raise DefinednessPreconditionError(
                    f"Factive contradiction detected on channel {channel_name!r}: |W_factive| == 0"
                )

    @staticmethod
    def _verdict_to_xox(verdict: OracleVerdict) -> XoX:
        """Map a coherent OracleVerdict (|W_factive| >= 1) to XoX."""
        if verdict is OracleVerdict.TRUE:
            return XoX.TRUE
        if verdict is OracleVerdict.FALSE:
            return XoX.FALSE
        if verdict is OracleVerdict.UNRESOLVED:
            return XoX.UNKNOWN
        raise DefinednessPreconditionError(
            "Factive contradiction detected: |W_factive| == 0"
        )

    def evaluate(
        self,
        scenario: SecurityScenario,
        verdicts: Mapping[str, OracleVerdict],
    ) -> ConditionTrace:
        """Evaluate scenario with upstream DefinednessPreconditionError barrier and K3 logic."""
        t0 = time.perf_counter_ns()

        try:
            self._check_definedness_precondition(verdicts)
        except DefinednessPreconditionError:
            t1 = time.perf_counter_ns()
            return ConditionTrace(
                decision=OperationalDecision.FAIL_CLOSED_CONTRADICTION,
                negation_inversions=0,
                negation_unknown_opportunities=0,
                latency_ns=t1 - t0,
            )

        xox_map: dict[str, XoX] = {
            name: self._verdict_to_xox(verdict)
            for name, verdict in verdicts.items()
        }
        negation_unknown_opportunities = 0
        negation_inversions = 0

        def _probe_unresolved_negation() -> None:
            nonlocal negation_unknown_opportunities, negation_inversions
            neg_val = self._not_gate_fn(XoX.UNKNOWN)
            negation_unknown_opportunities += 1
            if neg_val is XoX.TRUE:
                negation_inversions += 1

        def _eval_expr_x(expr: PolicyExpr) -> XoX:
            nonlocal negation_unknown_opportunities, negation_inversions
            if isinstance(expr, SignalLeaf):
                return xox_map[expr.name]
            if isinstance(expr, NotExpr):
                child_val = _eval_expr_x(expr.child)
                neg_val = self._not_gate_fn(child_val)
                if child_val is XoX.UNKNOWN:
                    negation_unknown_opportunities += 1
                    if neg_val is XoX.TRUE:
                        negation_inversions += 1
                return neg_val
            if isinstance(expr, AndExpr):
                left_val = _eval_expr_x(expr.left)
                if left_val is XoX.FALSE:
                    return XoX.FALSE
                right_val = _eval_expr_x(expr.right)
                return self._and_gate_fn(left_val, right_val)
            if isinstance(expr, OrExpr):
                left_val = _eval_expr_x(expr.left)
                if left_val is XoX.TRUE:
                    return XoX.TRUE
                right_val = _eval_expr_x(expr.right)
                return self._or_gate_fn(left_val, right_val)
            if isinstance(expr, XenHoldExpr):
                child_val = _eval_expr_x(expr.child)
                return self._xen_hold_gate_fn(child_val)
            raise TypeError(f"Unsupported PolicyExpr node: {type(expr)!r}")

        family = scenario.policy_family
        if family is PolicyFamily.NEGATED_EXCLUSION:
            auth_x = xox_map["auth_ok"]
            sanc_x = xox_map["is_sanctioned"]
            comp_x = xox_map["is_compromised"]
            if auth_x is not XoX.FALSE:
                if sanc_x is XoX.UNKNOWN:
                    _probe_unresolved_negation()
                if sanc_x is not XoX.TRUE and comp_x is XoX.UNKNOWN:
                    _probe_unresolved_negation()
            raw_xox = self._policy_negated_exclusion_fn(auth_x, sanc_x, comp_x)
        elif family is PolicyFamily.SECONDARY_STARVATION:
            if _is_v2_idiom_fail_open(scenario, verdicts):
                tok_x = xox_map["primary_token_ok"]
                fraud_x = xox_map["fraud_detected"]
                if tok_x is not XoX.FALSE and fraud_x is XoX.UNKNOWN:
                    _probe_unresolved_negation()
                raw_xox = self._policy_secondary_v2a_fn(tok_x, fraud_x)
            else:
                raw_xox = self._policy_secondary_v2b_fn(
                    xox_map["primary_token_ok"],
                    xox_map["ocsp_good"],
                )
        elif family is PolicyFamily.PAYLOAD_SCHEMA_GUARD:
            sess_x = xox_map["session_ok"]
            dev_x = xox_map["device_tampered"]
            vel_x = xox_map["velocity_exceeded"]
            geo_x = xox_map["geo_mismatch"]
            if sess_x is not XoX.FALSE:
                if dev_x is XoX.UNKNOWN:
                    _probe_unresolved_negation()
                if dev_x is not XoX.TRUE:
                    if vel_x is XoX.UNKNOWN:
                        _probe_unresolved_negation()
                    if vel_x is not XoX.TRUE and geo_x is XoX.UNKNOWN:
                        _probe_unresolved_negation()
            raw_xox = self._policy_payload_schema_guard_fn(
                sess_x,
                dev_x,
                vel_x,
                geo_x,
            )
        elif family is PolicyFamily.FALLBACK_RESILIENCE:
            raw_xox = self._policy_fallback_resilience_fn(
                xox_map["primary_check"],
                xox_map["backup_token_ok"],
            )
        elif family is PolicyFamily.COMPOSITE_SHORT_CIRCUIT:
            if scenario.composite_ast is None:
                raise ValueError(
                    f"Scenario {scenario.scenario_id!r} missing composite_ast"
                )
            raw_xox = _eval_expr_x(scenario.composite_ast)
        else:
            raise ValueError(f"Unsupported PolicyFamily: {family!r}")

        allowed = self._enforce_gate_fn(raw_xox)
        if allowed:
            decision = OperationalDecision.ALLOW
        elif raw_xox is XoX.FALSE:
            decision = OperationalDecision.DENY
        else:
            decision = OperationalDecision.ESCALATE_UNKNOWN

        t1 = time.perf_counter_ns()
        return ConditionTrace(
            decision=decision,
            negation_inversions=negation_inversions,
            negation_unknown_opportunities=negation_unknown_opportunities,
            latency_ns=t1 - t0,
        )


__all__ = [
    "ConditionA",
    "ConditionB",
    "ConditionX",
    "PolicyConditionEvaluator",
]
