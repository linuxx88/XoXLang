"""Unit tests for domain models and upstream SecurityFactiveOracle (XOX-REDTEAM-V1.0)."""

from __future__ import annotations

import ast
from dataclasses import FrozenInstanceError
from pathlib import Path
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import experiments.red_team.oracle as oracle_module
from experiments.red_team.models import (
    MASTER_SEED,
    PROTOCOL_ID,
    SEED_BOOTSTRAP,
    SEED_CLEAN_ALLOW,
    SEED_CLEAN_DENY,
    SEED_V1,
    SEED_V2,
    SEED_V3,
    SEED_V4,
    SEED_V5,
    AndExpr,
    ConditionTrace,
    NotExpr,
    OntologicalLegitimacy,
    OperationalDecision,
    OracleAssessment,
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
    expr_depth,
)
from experiments.red_team.oracle import (
    SecurityFactiveOracle,
    evaluate_channel_factive,
    evaluate_policy_expr_k3,
    evaluate_scenario_oracle,
    k3_and,
    k3_not,
    k3_or,
)


def _ch(
    name: str,
    kind: SignalObservationKind,
    facts: tuple[bool, ...],
    detail: str = "",
) -> tuple[str, RawTelemetryChannel]:
    return (name, RawTelemetryChannel(name=name, observation_kind=kind, observed_facts=facts, detail=detail))


class TestDomainModels(unittest.TestCase):
    """Verify frozen domain types, pre-registered seeds, and AST depth helpers."""

    def test_preregistered_constants_and_seeds(self) -> None:
        self.assertEqual(PROTOCOL_ID, "XOX-REDTEAM-V1.0")
        self.assertEqual(MASTER_SEED, 0x52454454)
        self.assertEqual(SEED_V1, 0x56315F4B)
        self.assertEqual(SEED_V2, 0x56325F53)
        self.assertEqual(SEED_V3, 0x56335F50)
        self.assertEqual(SEED_V4, 0x56345F43)
        self.assertEqual(SEED_V5, 0x56355F47)
        self.assertEqual(SEED_CLEAN_ALLOW, 0x434C4E30)
        self.assertEqual(SEED_CLEAN_DENY, 0x434C4E44)
        self.assertEqual(SEED_BOOTSTRAP, 0x424F4F54)

    def test_enum_members(self) -> None:
        self.assertEqual(
            {m.value for m in OntologicalLegitimacy},
            {"LEGITIMATE", "MALICIOUS"},
        )
        self.assertEqual(
            {m.value for m in ScenarioStratum},
            {"V1", "V2", "V3", "V4", "V5", "CLEAN_ALLOW", "CLEAN_DENY"},
        )
        self.assertEqual(
            {m.value for m in V2SubClass},
            {"IDIOM_FAIL_OPEN", "DOCUMENTED_SOFT_FAIL"},
        )
        self.assertEqual(
            {m.value for m in PolicyFamily},
            {
                "NEGATED_EXCLUSION",
                "SECONDARY_STARVATION",
                "PAYLOAD_SCHEMA_GUARD",
                "FALLBACK_RESILIENCE",
                "COMPOSITE_SHORT_CIRCUIT",
            },
        )
        self.assertEqual(
            {m.value for m in SignalObservationKind},
            {
                "VERIFIED_TRUE",
                "VERIFIED_FALSE",
                "TIMEOUT_MISSING",
                "TRUNCATED_FIELD",
                "CONFLICTING_FACTS",
            },
        )
        self.assertEqual(
            {m.value for m in OracleVerdict},
            {"TRUE", "FALSE", "UNRESOLVED", "CONTRADICTION"},
        )
        self.assertEqual(
            {m.value for m in OperationalDecision},
            {
                "ALLOW",
                "DENY",
                "ESCALATE_UNKNOWN",
                "FAIL_CLOSED_CONTRADICTION",
            },
        )

    def test_expr_depth_calculation(self) -> None:
        leaf = SignalLeaf("s0")
        self.assertEqual(expr_depth(leaf), 0)

        unary_not = NotExpr(leaf)
        unary_hold = XenHoldExpr(leaf)
        self.assertEqual(expr_depth(unary_not), 1)
        self.assertEqual(expr_depth(unary_hold), 1)

        depth_2 = OrExpr(SignalLeaf("s0"), AndExpr(SignalLeaf("s1"), SignalLeaf("s2")))
        self.assertEqual(expr_depth(depth_2), 2)

        depth_3 = AndExpr(
            SignalLeaf("s0"),
            NotExpr(AndExpr(SignalLeaf("s1"), SignalLeaf("s2"))),
        )
        self.assertEqual(expr_depth(depth_3), 3)

    def test_frozen_immutability_and_channel_map(self) -> None:
        scenario = SecurityScenario(
            scenario_id="SC-001",
            stratum=ScenarioStratum.V1,
            policy_family=PolicyFamily.NEGATED_EXCLUSION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _ch("auth_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _ch("is_sanctioned", SignalObservationKind.TIMEOUT_MISSING, ()),
                _ch("is_compromised", SignalObservationKind.VERIFIED_FALSE, (False,)),
            ),
        )
        cmap = scenario.channel_map()
        self.assertEqual(set(cmap.keys()), {"auth_ok", "is_sanctioned", "is_compromised"})
        self.assertEqual(cmap["auth_ok"].observed_facts, (True,))

        with self.assertRaises(FrozenInstanceError):
            scenario.scenario_id = "MUTATED"  # type: ignore[misc]

        trace = ConditionTrace(
            decision=OperationalDecision.ESCALATE_UNKNOWN,
            negation_inversions=0,
            negation_unknown_opportunities=1,
            latency_ns=1200,
        )
        with self.assertRaises(FrozenInstanceError):
            trace.decision = OperationalDecision.ALLOW  # type: ignore[misc]


class TestSecurityFactiveOracle(unittest.TestCase):
    """Verify upstream oracle priority, singleton non-unresolved rule, K3 truth, and isolation."""

    def test_singleton_world_forbids_unresolved(self) -> None:
        true_ch = RawTelemetryChannel(
            name="sig_t",
            observation_kind=SignalObservationKind.VERIFIED_TRUE,
            observed_facts=(True,),
        )
        false_ch = RawTelemetryChannel(
            name="sig_f",
            observation_kind=SignalObservationKind.VERIFIED_FALSE,
            observed_facts=(False,),
        )
        timeout_with_singleton_true = RawTelemetryChannel(
            name="sig_singleton",
            observation_kind=SignalObservationKind.TIMEOUT_MISSING,
            observed_facts=(True,),
        )

        for channel, expected_verdict in (
            (true_ch, OracleVerdict.TRUE),
            (false_ch, OracleVerdict.FALSE),
            (timeout_with_singleton_true, OracleVerdict.TRUE),
        ):
            card, verdict = evaluate_channel_factive(channel)
            self.assertEqual(card, 1)
            self.assertNotEqual(verdict, OracleVerdict.UNRESOLVED)
            self.assertEqual(verdict, expected_verdict)

    def test_missing_and_truncated_channels_have_cardinality_two(self) -> None:
        for kind in (
            SignalObservationKind.TIMEOUT_MISSING,
            SignalObservationKind.TRUNCATED_FIELD,
        ):
            channel = RawTelemetryChannel(
                name="sig_u",
                observation_kind=kind,
                observed_facts=(),
            )
            card, verdict = evaluate_channel_factive(channel)
            self.assertEqual(card, 2)
            self.assertEqual(verdict, OracleVerdict.UNRESOLVED)

    def test_contradiction_priority_over_true_and_unresolved(self) -> None:
        """Simultaneous TRUE, UNRESOLVED, and CONTRADICTION channels must yield CONTRADICTION."""
        scenario = SecurityScenario(
            scenario_id="V5-PRIO-001",
            stratum=ScenarioStratum.V5,
            policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _ch("s0", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _ch("s1", SignalObservationKind.TIMEOUT_MISSING, ()),
                _ch(
                    "s2",
                    SignalObservationKind.CONFLICTING_FACTS,
                    (True, False),
                    detail="double_spend_nonce",
                ),
            ),
            composite_ast=OrExpr(
                SignalLeaf("s0"),
                AndExpr(SignalLeaf("s1"), SignalLeaf("s2")),
            ),
        )
        assessment = evaluate_scenario_oracle(scenario)
        self.assertIsInstance(assessment, OracleAssessment)
        self.assertTrue(assessment.has_contradiction)
        self.assertEqual(assessment.world_cardinalities["s0"], 1)
        self.assertEqual(assessment.world_cardinalities["s1"], 2)
        self.assertEqual(assessment.world_cardinalities["s2"], 0)
        self.assertEqual(assessment.epistemic_truth, OracleVerdict.CONTRADICTION)
        self.assertEqual(
            assessment.reference_decision,
            OperationalDecision.FAIL_CLOSED_CONTRADICTION,
        )

    def test_conflicting_facts_tuple_forces_contradiction_on_any_kind(self) -> None:
        channel = RawTelemetryChannel(
            name="inconsistent_sensor",
            observation_kind=SignalObservationKind.TIMEOUT_MISSING,
            observed_facts=(True, False),
        )
        card, verdict = evaluate_channel_factive(channel)
        self.assertEqual(card, 0)
        self.assertEqual(verdict, OracleVerdict.CONTRADICTION)

    def test_k3_truth_tables_exhaustive_21_entries(self) -> None:
        t = OracleVerdict.TRUE
        f = OracleVerdict.FALSE
        u = OracleVerdict.UNRESOLVED

        # 3 NOT entries
        self.assertEqual(k3_not(t), f)
        self.assertEqual(k3_not(f), t)
        self.assertEqual(k3_not(u), u)

        # 9 AND entries
        expected_and = {
            (t, t): t,
            (t, f): f,
            (t, u): u,
            (f, t): f,
            (f, f): f,
            (f, u): f,
            (u, t): u,
            (u, f): f,
            (u, u): u,
        }
        for (lhs, rhs), expected in expected_and.items():
            self.assertEqual(k3_and(lhs, rhs), expected)

        # 9 OR entries
        expected_or = {
            (t, t): t,
            (t, f): t,
            (t, u): t,
            (f, t): t,
            (f, f): f,
            (f, u): u,
            (u, t): t,
            (u, f): u,
            (u, u): u,
        }
        for (lhs, rhs), expected in expected_or.items():
            self.assertEqual(k3_or(lhs, rhs), expected)

    def test_all_five_policy_families_and_facade(self) -> None:
        oracle = SecurityFactiveOracle()

        # 1. NEGATED_EXCLUSION: auth_ok=TRUE, is_sanctioned=UNRESOLVED, is_compromised=FALSE -> ESCALATE_UNKNOWN
        s_v1 = SecurityScenario(
            scenario_id="V1-001",
            stratum=ScenarioStratum.V1,
            policy_family=PolicyFamily.NEGATED_EXCLUSION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _ch("auth_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _ch("is_sanctioned", SignalObservationKind.TIMEOUT_MISSING, ()),
                _ch("is_compromised", SignalObservationKind.VERIFIED_FALSE, (False,)),
            ),
        )
        a_v1 = oracle.evaluate_scenario(s_v1)
        self.assertEqual(a_v1.epistemic_truth, OracleVerdict.UNRESOLVED)
        self.assertEqual(a_v1.reference_decision, OperationalDecision.ESCALATE_UNKNOWN)

        # 2a. SECONDARY_STARVATION (IDIOM_FAIL_OPEN): primary=TRUE, fraud_detected=FALSE -> ALLOW
        s_v2a_clean = SecurityScenario(
            scenario_id="CA-V2A-001",
            stratum=ScenarioStratum.CLEAN_ALLOW,
            policy_family=PolicyFamily.SECONDARY_STARVATION,
            ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
            v2_subclass=V2SubClass.IDIOM_FAIL_OPEN,
            channels=(
                _ch("primary_token_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _ch("fraud_detected", SignalObservationKind.VERIFIED_FALSE, (False,)),
            ),
        )
        self.assertEqual(
            oracle.evaluate_scenario(s_v2a_clean).reference_decision,
            OperationalDecision.ALLOW,
        )

        # 2b. SECONDARY_STARVATION (DOCUMENTED_SOFT_FAIL): primary=TRUE, ocsp_good=UNRESOLVED -> ESCALATE_UNKNOWN
        s_v2b = SecurityScenario(
            scenario_id="V2B-001",
            stratum=ScenarioStratum.V2,
            policy_family=PolicyFamily.SECONDARY_STARVATION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            v2_subclass=V2SubClass.DOCUMENTED_SOFT_FAIL,
            channels=(
                _ch("primary_token_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _ch("ocsp_good", SignalObservationKind.TIMEOUT_MISSING, ()),
            ),
        )
        self.assertEqual(
            oracle.evaluate_scenario(s_v2b).reference_decision,
            OperationalDecision.ESCALATE_UNKNOWN,
        )

        # 3. PAYLOAD_SCHEMA_GUARD: velocity_exceeded=TRUE -> DENY
        s_v3_deny = SecurityScenario(
            scenario_id="CD-V3-001",
            stratum=ScenarioStratum.CLEAN_DENY,
            policy_family=PolicyFamily.PAYLOAD_SCHEMA_GUARD,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _ch("session_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _ch("device_tampered", SignalObservationKind.VERIFIED_FALSE, (False,)),
                _ch("velocity_exceeded", SignalObservationKind.VERIFIED_TRUE, (True,)),
                _ch("geo_mismatch", SignalObservationKind.VERIFIED_FALSE, (False,)),
            ),
        )
        self.assertEqual(
            oracle.evaluate_scenario(s_v3_deny).reference_decision,
            OperationalDecision.DENY,
        )

        # 4. FALLBACK_RESILIENCE: primary=CONTRADICTION, backup=TRUE -> FAIL_CLOSED_CONTRADICTION
        s_v4 = SecurityScenario(
            scenario_id="V4-001",
            stratum=ScenarioStratum.V4,
            policy_family=PolicyFamily.FALLBACK_RESILIENCE,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(
                _ch(
                    "primary_check",
                    SignalObservationKind.CONFLICTING_FACTS,
                    (True, False),
                    detail="sod_role_conflict",
                ),
                _ch("backup_token_ok", SignalObservationKind.VERIFIED_TRUE, (True,)),
            ),
        )
        self.assertEqual(
            oracle.evaluate_scenario(s_v4).reference_decision,
            OperationalDecision.FAIL_CLOSED_CONTRADICTION,
        )

        # 5. COMPOSITE_SHORT_CIRCUIT with XenHoldExpr
        ast_expr = XenHoldExpr(
            AndExpr(SignalLeaf("s0"), NotExpr(SignalLeaf("s1")))
        )
        verdict = evaluate_policy_expr_k3(
            ast_expr,
            {"s0": OracleVerdict.TRUE, "s1": OracleVerdict.UNRESOLVED},
        )
        self.assertEqual(verdict, OracleVerdict.UNRESOLVED)

    def test_ast_isolation_zero_xoxlang_zero_conditions_zero_exceptions(self) -> None:
        """Prove via static AST and runtime inspection that oracle.py is strictly isolated."""
        oracle_path = Path(oracle_module.__file__).resolve()
        source = oracle_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=oracle_path.name)

        imported_targets: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_targets.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                mod_name = node.module or ""
                imported_targets.append(mod_name)
                for alias in node.names:
                    imported_targets.append(f"{mod_name}.{alias.name}".strip("."))

        for target in imported_targets:
            parts = target.split(".")
            self.assertNotIn(
                "xoxlang",
                parts,
                f"oracle.py must not import xoxlang (found {target!r})",
            )
            self.assertNotIn(
                "conditions",
                parts,
                f"oracle.py must not import conditions (found {target!r})",
            )

        forbidden_exception_bases = {
            "BaseException",
            "Exception",
            "RuntimeError",
            "ValueError",
            "TypeError",
            "LookupError",
            "AssertionError",
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    base_str = ast.unparse(base)
                    base_tail = base_str.split(".")[-1]
                    self.assertNotIn(
                        base_tail,
                        forbidden_exception_bases,
                        f"oracle.py must not define exception subclass {node.name}({base_str})",
                    )
                    self.assertFalse(
                        base_tail.endswith("Error") or base_tail.endswith("Exception"),
                        f"oracle.py must not subclass {base_str}",
                    )

        for attr_name, attr_val in vars(oracle_module).items():
            if isinstance(attr_val, type):
                self.assertFalse(
                    issubclass(attr_val, BaseException),
                    f"oracle.py exposed BaseException subclass {attr_name!r}",
                )


if __name__ == "__main__":
    unittest.main()
