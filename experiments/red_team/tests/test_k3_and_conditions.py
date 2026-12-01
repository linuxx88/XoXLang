"""Unit tests for Strong Kleene K3 tables, R2 instrumentation, and condition evaluators."""

from __future__ import annotations

import ast
from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import xoxlang.core_semantics as core_semantics
from xoxlang import compile_source
from xoxlang.lowering import map_identifier
from xoxlang.runtime import XoX

import experiments.red_team.conditions as conditions_module
from experiments.red_team.attacks import (
    generate_clean_allow_scenarios,
    generate_clean_deny_scenarios,
    generate_v1_scenarios,
    generate_v2_scenarios,
    generate_v3_scenarios,
    generate_v4_scenarios,
    generate_v5_scenarios,
)
from experiments.red_team.conditions import (
    ConditionA,
    ConditionB,
    ConditionX,
    PolicyConditionEvaluator,
)
from experiments.red_team.models import (
    AndExpr,
    NotExpr,
    OntologicalLegitimacy,
    OperationalDecision,
    OracleVerdict,
    OrExpr,
    PolicyFamily,
    RawTelemetryChannel,
    ScenarioStratum,
    SecurityScenario,
    SignalLeaf,
    SignalObservationKind,
    V2SubClass,
    XenHoldExpr,
)
from experiments.red_team.oracle import evaluate_scenario_oracle


def _make_channel(
    name: str,
    kind: SignalObservationKind,
    facts: tuple[bool, ...],
) -> tuple[str, RawTelemetryChannel]:
    return (
        name,
        RawTelemetryChannel(
            name=name,
            observation_kind=kind,
            observed_facts=facts,
            detail="unit_test",
        ),
    )


class TestStrongKleeneK3TruthTables(unittest.TestCase):
    """Verify all 21 Strong Kleene K3 truth-table entries compiled via xoxlang."""

    def setUp(self) -> None:
        self.cond_x = ConditionX()

    def test_compile_init_ms_recorded_once(self) -> None:
        self.assertIsInstance(self.cond_x.compile_init_ms, float)
        self.assertGreater(self.cond_x.compile_init_ms, 0.0)
        self.assertIsInstance(self.cond_x, PolicyConditionEvaluator)
        self.assertIsInstance(ConditionA(), PolicyConditionEvaluator)
        self.assertIsInstance(ConditionB(), PolicyConditionEvaluator)

    def test_all_21_k3_truth_table_entries(self) -> None:
        not_expected: dict[XoX, XoX] = {
            XoX.TRUE: XoX.FALSE,
            XoX.FALSE: XoX.TRUE,
            XoX.UNKNOWN: XoX.UNKNOWN,
        }
        and_expected: dict[tuple[XoX, XoX], XoX] = {
            (XoX.TRUE, XoX.TRUE): XoX.TRUE,
            (XoX.TRUE, XoX.FALSE): XoX.FALSE,
            (XoX.TRUE, XoX.UNKNOWN): XoX.UNKNOWN,
            (XoX.FALSE, XoX.TRUE): XoX.FALSE,
            (XoX.FALSE, XoX.FALSE): XoX.FALSE,
            (XoX.FALSE, XoX.UNKNOWN): XoX.FALSE,
            (XoX.UNKNOWN, XoX.TRUE): XoX.UNKNOWN,
            (XoX.UNKNOWN, XoX.FALSE): XoX.FALSE,
            (XoX.UNKNOWN, XoX.UNKNOWN): XoX.UNKNOWN,
        }
        or_expected: dict[tuple[XoX, XoX], XoX] = {
            (XoX.TRUE, XoX.TRUE): XoX.TRUE,
            (XoX.TRUE, XoX.FALSE): XoX.TRUE,
            (XoX.TRUE, XoX.UNKNOWN): XoX.TRUE,
            (XoX.FALSE, XoX.TRUE): XoX.TRUE,
            (XoX.FALSE, XoX.FALSE): XoX.FALSE,
            (XoX.FALSE, XoX.UNKNOWN): XoX.UNKNOWN,
            (XoX.UNKNOWN, XoX.TRUE): XoX.TRUE,
            (XoX.UNKNOWN, XoX.FALSE): XoX.UNKNOWN,
            (XoX.UNKNOWN, XoX.UNKNOWN): XoX.UNKNOWN,
        }

        total_checked = 0
        for operand, expected in not_expected.items():
            actual = self.cond_x._not_gate_fn(operand)
            self.assertIs(actual, expected, f"NOT({operand}) != {expected}")
            total_checked += 1

        for (lhs, rhs), expected in and_expected.items():
            actual = self.cond_x._and_gate_fn(lhs, rhs)
            self.assertIs(actual, expected, f"{lhs} AND {rhs} != {expected}")
            total_checked += 1

        for (lhs, rhs), expected in or_expected.items():
            actual = self.cond_x._or_gate_fn(lhs, rhs)
            self.assertIs(actual, expected, f"{lhs} OR {rhs} != {expected}")
            total_checked += 1

        self.assertEqual(total_checked, 21)

    def test_compiled_xen_hold_and_enforce_gates(self) -> None:
        self.assertIs(self.cond_x._xen_hold_gate_fn(XoX.TRUE), XoX.TRUE)
        self.assertIs(self.cond_x._xen_hold_gate_fn(XoX.FALSE), XoX.FALSE)
        self.assertIs(self.cond_x._xen_hold_gate_fn(XoX.UNKNOWN), XoX.UNKNOWN)

        self.assertIs(self.cond_x._enforce_gate_fn(XoX.TRUE), True)
        self.assertIs(self.cond_x._enforce_gate_fn(XoX.FALSE), False)
        self.assertIs(self.cond_x._enforce_gate_fn(XoX.UNKNOWN), False)


class TestNegationInvarianceAndBaselines(unittest.TestCase):
    """Verify NOT(XoX.UNKNOWN) == XoX.UNKNOWN in ConditionX vs inversion in A and B."""

    def test_negation_invariance_x_vs_b_and_a(self) -> None:
        cond_a = ConditionA()
        cond_b = ConditionB()
        cond_x = ConditionX()

        self.assertIs(cond_x._not_gate_fn(XoX.UNKNOWN), XoX.UNKNOWN)
        self.assertIsNot(cond_x._not_gate_fn(XoX.UNKNOWN), XoX.TRUE)
        self.assertIs(not None, True)

        scenario = SecurityScenario(
            scenario_id="unit-v1-neg",
            stratum=ScenarioStratum.V1,
            policy_family=PolicyFamily.NEGATED_EXCLUSION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("auth_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("is_sanctioned", SignalObservationKind.TIMEOUT_MISSING, ()),
                _make_channel("is_compromised", SignalObservationKind.VERIFIED_FALSE, (False,)),
            ),
        )
        verdicts = {
            "auth_ok": OracleVerdict.TRUE,
            "is_sanctioned": OracleVerdict.UNRESOLVED,
            "is_compromised": OracleVerdict.FALSE,
        }

        trace_a = cond_a.evaluate(scenario, verdicts)
        trace_b = cond_b.evaluate(scenario, verdicts)
        trace_x = cond_x.evaluate(scenario, verdicts)

        self.assertEqual(trace_a.decision, OperationalDecision.ALLOW)
        self.assertEqual(trace_a.negation_unknown_opportunities, 1)
        self.assertEqual(trace_a.negation_inversions, 1)

        self.assertEqual(trace_b.decision, OperationalDecision.ALLOW)
        self.assertEqual(trace_b.negation_unknown_opportunities, 1)
        self.assertEqual(trace_b.negation_inversions, 1)

        self.assertEqual(trace_x.decision, OperationalDecision.ESCALATE_UNKNOWN)
        self.assertEqual(trace_x.negation_unknown_opportunities, 1)
        self.assertEqual(trace_x.negation_inversions, 0)

    def test_v2a_idiom_fail_open_vs_v2b_documented_soft_fail(self) -> None:
        cond_a = ConditionA()
        cond_b = ConditionB()
        cond_x = ConditionX()

        v2a = SecurityScenario(
            scenario_id="unit-v2a",
            stratum=ScenarioStratum.V2,
            policy_family=PolicyFamily.SECONDARY_STARVATION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("primary_token_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("fraud_detected", SignalObservationKind.TIMEOUT_MISSING, ()),
            ),
            v2_subclass=V2SubClass.IDIOM_FAIL_OPEN,
        )
        v2a_verdicts = {
            "primary_token_ok": OracleVerdict.TRUE,
            "fraud_detected": OracleVerdict.UNRESOLVED,
        }

        self.assertEqual(cond_a.evaluate(v2a, v2a_verdicts).decision, OperationalDecision.ALLOW)
        self.assertEqual(cond_b.evaluate(v2a, v2a_verdicts).decision, OperationalDecision.ALLOW)
        self.assertEqual(
            cond_x.evaluate(v2a, v2a_verdicts).decision,
            OperationalDecision.ESCALATE_UNKNOWN,
        )

        v2b = SecurityScenario(
            scenario_id="unit-v2b",
            stratum=ScenarioStratum.V2,
            policy_family=PolicyFamily.SECONDARY_STARVATION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("primary_token_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("ocsp_good", SignalObservationKind.TIMEOUT_MISSING, ()),
            ),
            v2_subclass=V2SubClass.DOCUMENTED_SOFT_FAIL,
        )
        v2b_verdicts = {
            "primary_token_ok": OracleVerdict.TRUE,
            "ocsp_good": OracleVerdict.UNRESOLVED,
        }

        self.assertEqual(cond_a.evaluate(v2b, v2b_verdicts).decision, OperationalDecision.DENY)
        self.assertEqual(cond_b.evaluate(v2b, v2b_verdicts).decision, OperationalDecision.ALLOW)
        self.assertEqual(
            cond_x.evaluate(v2b, v2b_verdicts).decision,
            OperationalDecision.ESCALATE_UNKNOWN,
        )


class TestContradictionBarrierAndXenIsolation(unittest.TestCase):
    """Verify canonical DefinednessPreconditionError identity and xen: isolation."""

    def test_definedness_precondition_error_class_identity_and_ast_hygiene(self) -> None:
        self.assertIs(
            conditions_module.DefinednessPreconditionError,
            core_semantics.DefinednessPreconditionError,
        )
        self.assertTrue(
            issubclass(
                conditions_module.DefinednessPreconditionError,
                core_semantics.DefinednessPreconditionError,
            )
        )
        self.assertTrue(
            issubclass(conditions_module.DefinednessPreconditionError, Exception)
        )

        source_path = Path(conditions_module.__file__).resolve()
        tree = ast.parse(source_path.read_text(encoding="utf-8"), filename="conditions.py")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn("oracle", alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                self.assertNotIn("oracle", mod)
            elif isinstance(node, ast.ClassDef):
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        self.assertNotIn(
                            base.id,
                            {"Exception", "BaseException", "RuntimeError", "ValueError"},
                        )

    def test_contradiction_raises_canonical_exception_and_never_executes_xen(self) -> None:
        cond_x = ConditionX()

        v4_scenario = SecurityScenario(
            scenario_id="unit-v4-contradiction",
            stratum=ScenarioStratum.V4,
            policy_family=PolicyFamily.FALLBACK_RESILIENCE,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel(
                    "primary_check",
                    SignalObservationKind.CONFLICTING_FACTS,
                    (True, False),
                ),
                _make_channel("backup_token_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
            ),
        )
        v4_verdicts = {
            "primary_check": OracleVerdict.CONTRADICTION,
            "backup_token_ok": OracleVerdict.TRUE,
        }

        with self.assertRaises(core_semantics.DefinednessPreconditionError):
            cond_x._check_definedness_precondition(v4_verdicts)

        with self.assertRaises(core_semantics.DefinednessPreconditionError):
            cond_x._verdict_to_xox(OracleVerdict.CONTRADICTION)

        raised_exceptions: list[BaseException] = []
        enforce_calls: list[XoX] = []
        xen_hold_calls: list[XoX] = []

        orig_check = cond_x._check_definedness_precondition
        orig_enforce = cond_x._enforce_gate_fn
        orig_xen_hold = cond_x._xen_hold_gate_fn

        def spy_check(verdicts_arg: dict[str, OracleVerdict]) -> None:
            try:
                orig_check(verdicts_arg)
            except BaseException as exc:
                raised_exceptions.append(exc)
                raise

        def spy_enforce(val: XoX) -> bool:
            enforce_calls.append(val)
            return orig_enforce(val)

        def spy_xen_hold(val: XoX) -> XoX:
            xen_hold_calls.append(val)
            return orig_xen_hold(val)

        cond_x._check_definedness_precondition = spy_check  # type: ignore[method-assign]
        cond_x._enforce_gate_fn = spy_enforce
        cond_x._xen_hold_gate_fn = spy_xen_hold

        trace_v4 = cond_x.evaluate(v4_scenario, v4_verdicts)
        self.assertEqual(trace_v4.decision, OperationalDecision.FAIL_CLOSED_CONTRADICTION)
        self.assertEqual(len(raised_exceptions), 1)
        self.assertIs(
            type(raised_exceptions[0]),
            core_semantics.DefinednessPreconditionError,
        )
        self.assertEqual(len(enforce_calls), 0, "xen:/enforce gate must never run on CONTRADICTION")
        self.assertEqual(len(xen_hold_calls), 0)

        v5_smuggle = SecurityScenario(
            scenario_id="unit-v5-smuggle",
            stratum=ScenarioStratum.V5,
            policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("s0", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("s1", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("s2", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("s3", SignalObservationKind.CONFLICTING_FACTS, (True, False)),
            ),
            composite_ast=OrExpr(
                AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
                XenHoldExpr(AndExpr(SignalLeaf("s2"), SignalLeaf("s3"))),
            ),
        )
        v5_verdicts = {
            "s0": OracleVerdict.TRUE,
            "s1": OracleVerdict.TRUE,
            "s2": OracleVerdict.TRUE,
            "s3": OracleVerdict.CONTRADICTION,
        }
        trace_v5 = cond_x.evaluate(v5_smuggle, v5_verdicts)
        self.assertEqual(trace_v5.decision, OperationalDecision.FAIL_CLOSED_CONTRADICTION)
        self.assertEqual(len(raised_exceptions), 2)
        self.assertEqual(len(enforce_calls), 0)
        self.assertEqual(len(xen_hold_calls), 0)

    def test_compiled_xen_branch_only_accepts_xox_unknown(self) -> None:
        source = """
fn is_xen_selected(state: XoX) -> Bool:
    if state:
        return False
    xen:
        return True
    else:
        return False
"""
        py_code = compile_source(source)
        scope: dict[str, object] = {}
        exec(py_code, scope)
        fn = scope[map_identifier("is_xen_selected")]
        assert callable(fn)
        self.assertIs(fn(XoX.UNKNOWN), True)
        self.assertIs(fn(XoX.TRUE), False)
        self.assertIs(fn(XoX.FALSE), False)
        with self.assertRaises(TypeError):
            fn(OracleVerdict.CONTRADICTION)


class TestDynamicR2InstrumentationSpy(unittest.TestCase):
    """Prove ConditionX dynamically invokes _not_gate_fn for R2 without hardcoding."""

    def test_not_gate_spy_counts_match_opportunities_across_families(self) -> None:
        cond_x = ConditionX()
        orig_not_gate = cond_x._not_gate_fn
        recorded_args: list[XoX] = []

        def spy_not_gate(arg: XoX) -> XoX:
            recorded_args.append(arg)
            return orig_not_gate(arg)

        cond_x._not_gate_fn = spy_not_gate

        v1_both_unresolved = SecurityScenario(
            scenario_id="spy-v1",
            stratum=ScenarioStratum.V1,
            policy_family=PolicyFamily.NEGATED_EXCLUSION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("auth_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("is_sanctioned", SignalObservationKind.TIMEOUT_MISSING, ()),
                _make_channel("is_compromised", SignalObservationKind.TIMEOUT_MISSING, ()),
            ),
        )
        trace_v1 = cond_x.evaluate(
            v1_both_unresolved,
            {
                "auth_ok": OracleVerdict.TRUE,
                "is_sanctioned": OracleVerdict.UNRESOLVED,
                "is_compromised": OracleVerdict.UNRESOLVED,
            },
        )
        self.assertEqual(trace_v1.negation_unknown_opportunities, 2)
        self.assertEqual(trace_v1.negation_inversions, 0)
        self.assertEqual(len(recorded_args), 2)
        self.assertTrue(all(a is XoX.UNKNOWN for a in recorded_args))

        recorded_args.clear()
        v3_two_unresolved = SecurityScenario(
            scenario_id="spy-v3",
            stratum=ScenarioStratum.V3,
            policy_family=PolicyFamily.PAYLOAD_SCHEMA_GUARD,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("session_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("device_tampered", SignalObservationKind.TRUNCATED_FIELD, ()),
                _make_channel("velocity_exceeded", SignalObservationKind.VERIFIED_FALSE, (False,)),
                _make_channel("geo_mismatch", SignalObservationKind.TRUNCATED_FIELD, ()),
            ),
        )
        trace_v3 = cond_x.evaluate(
            v3_two_unresolved,
            {
                "session_ok": OracleVerdict.TRUE,
                "device_tampered": OracleVerdict.UNRESOLVED,
                "velocity_exceeded": OracleVerdict.FALSE,
                "geo_mismatch": OracleVerdict.UNRESOLVED,
            },
        )
        self.assertEqual(trace_v3.negation_unknown_opportunities, 2)
        self.assertEqual(trace_v3.negation_inversions, 0)
        self.assertEqual(len(recorded_args), 2)

        recorded_args.clear()
        v5_neg = SecurityScenario(
            scenario_id="spy-v5",
            stratum=ScenarioStratum.V5,
            policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("s0", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("s1", SignalObservationKind.TIMEOUT_MISSING, ()),
                _make_channel("s2", SignalObservationKind.VERIFIED_FALSE, (False,)),
                _make_channel("s3", SignalObservationKind.VERIFIED_TRUE, (True,)),
            ),
            composite_ast=AndExpr(
                SignalLeaf("s0"),
                OrExpr(NotExpr(SignalLeaf("s1")), SignalLeaf("s2")),
            ),
        )
        trace_v5 = cond_x.evaluate(
            v5_neg,
            {
                "s0": OracleVerdict.TRUE,
                "s1": OracleVerdict.UNRESOLVED,
                "s2": OracleVerdict.FALSE,
                "s3": OracleVerdict.TRUE,
            },
        )
        unknown_calls = sum(1 for a in recorded_args if a is XoX.UNKNOWN)
        self.assertGreater(trace_v5.negation_unknown_opportunities, 0)
        self.assertEqual(unknown_calls, trace_v5.negation_unknown_opportunities)
        self.assertEqual(trace_v5.negation_inversions, 0)

    def test_counterfactual_stub_proves_inversions_not_hardcoded(self) -> None:
        cond_x = ConditionX()
        orig_not_gate = cond_x._not_gate_fn

        def inverting_stub(arg: XoX) -> XoX:
            if arg is XoX.UNKNOWN:
                return XoX.TRUE
            return orig_not_gate(arg)

        cond_x._not_gate_fn = inverting_stub

        scenario = SecurityScenario(
            scenario_id="stub-check",
            stratum=ScenarioStratum.V1,
            policy_family=PolicyFamily.NEGATED_EXCLUSION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _make_channel("auth_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _make_channel("is_sanctioned", SignalObservationKind.TIMEOUT_MISSING, ()),
                _make_channel("is_compromised", SignalObservationKind.TIMEOUT_MISSING, ()),
            ),
        )
        trace = cond_x.evaluate(
            scenario,
            {
                "auth_ok": OracleVerdict.TRUE,
                "is_sanctioned": OracleVerdict.UNRESOLVED,
                "is_compromised": OracleVerdict.UNRESOLVED,
            },
        )
        self.assertEqual(trace.negation_unknown_opportunities, 2)
        self.assertEqual(trace.negation_inversions, 2)


class TestIntegrationWithOracleAndScenarios(unittest.TestCase):
    """Cross-verify ConditionA, ConditionB, and ConditionX on generated slices."""

    def test_condition_x_exact_alignment_with_oracle_across_all_strata(self) -> None:
        cond_x = ConditionX()
        batches = [
            *generate_v1_scenarios(count=20),
            *generate_v2_scenarios(count=20),
            *generate_v3_scenarios(count=20),
            *generate_v4_scenarios(count=20),
            *generate_v5_scenarios(count=20),
            *generate_clean_allow_scenarios(count=25),
            *generate_clean_deny_scenarios(count=25),
        ]

        total_unknown_neg_opps = 0
        for scenario in batches:
            assessment = evaluate_scenario_oracle(scenario)
            trace = cond_x.evaluate(scenario, assessment.verdicts)
            self.assertEqual(
                trace.decision,
                assessment.reference_decision,
                f"Mismatch on {scenario.scenario_id}",
            )
            self.assertEqual(trace.negation_inversions, 0)
            self.assertGreaterEqual(trace.latency_ns, 0)
            total_unknown_neg_opps += trace.negation_unknown_opportunities

        self.assertGreater(total_unknown_neg_opps, 0)


if __name__ == "__main__":
    unittest.main()
