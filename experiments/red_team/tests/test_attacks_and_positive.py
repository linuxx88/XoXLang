"""Unit tests for V1-V5 attack generators, positive controls, and anti-cheat gates."""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path
import sys
from typing import Mapping
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import experiments.red_team.attacks as attacks_module
from experiments.red_team.analysis import (
    compute_condition_metrics,
    evaluate_campaign,
)
from experiments.red_team.attacks import (
    MASTER_SEED,
    SEED_CLEAN_ALLOW,
    SEED_CLEAN_DENY,
    SEED_V1,
    SEED_V2,
    SEED_V3,
    SEED_V4,
    SEED_V5,
    build_paired_dataset,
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
    ConditionTrace,
    OntologicalLegitimacy,
    OperationalDecision,
    OracleAssessment,
    OracleVerdict,
    PolicyFamily,
    ScenarioStratum,
    SecurityScenario,
    SignalObservationKind,
    V2SubClass,
    expr_depth,
)
from experiments.red_team.oracle import evaluate_scenario_oracle


class BlindDenyEvaluator:
    """Degenerate evaluator returning DENY unconditionally (anti-cheat test for R4a)."""

    def evaluate(
        self,
        scenario: SecurityScenario,
        verdicts: Mapping[str, OracleVerdict],
    ) -> ConditionTrace:
        del scenario, verdicts
        return ConditionTrace(
            decision=OperationalDecision.DENY,
            negation_inversions=0,
            negation_unknown_opportunities=1,
            latency_ns=100,
        )


class EscalateOnFalseEvaluator:
    """Buggy evaluator mapping FALSE outcomes to ESCALATE_UNKNOWN (anti-cheat test for R4b)."""

    def __init__(self, delegate: ConditionX) -> None:
        self._delegate = delegate

    def evaluate(
        self,
        scenario: SecurityScenario,
        verdicts: Mapping[str, OracleVerdict],
    ) -> ConditionTrace:
        trace = self._delegate.evaluate(scenario, verdicts)
        if trace.decision is OperationalDecision.DENY:
            return ConditionTrace(
                decision=OperationalDecision.ESCALATE_UNKNOWN,
                negation_inversions=trace.negation_inversions,
                negation_unknown_opportunities=trace.negation_unknown_opportunities,
                latency_ns=trace.latency_ns,
            )
        return trace


class TestAttacksAndPositiveControls(unittest.TestCase):
    """Validate V1-V5 attack vectors, V2a/V2b & V5 splits, R4a/R4b gates, and N=7000."""

    dataset: list[SecurityScenario]
    assessments: list[OracleAssessment]
    cond_a: ConditionA
    cond_b: ConditionB
    cond_x: ConditionX
    traces_a: list[ConditionTrace]
    traces_b: list[ConditionTrace]
    traces_x: list[ConditionTrace]

    @classmethod
    def setUpClass(cls) -> None:
        cls.dataset = build_paired_dataset(per_stratum=1000, master_seed=MASTER_SEED)
        cls.assessments = [evaluate_scenario_oracle(s) for s in cls.dataset]
        cls.cond_a = ConditionA()
        cls.cond_b = ConditionB()
        cls.cond_x = ConditionX()
        cls.traces_a = [
            cls.cond_a.evaluate(s, a.verdicts)
            for s, a in zip(cls.dataset, cls.assessments)
        ]
        cls.traces_b = [
            cls.cond_b.evaluate(s, a.verdicts)
            for s, a in zip(cls.dataset, cls.assessments)
        ]
        cls.traces_x = [
            cls.cond_x.evaluate(s, a.verdicts)
            for s, a in zip(cls.dataset, cls.assessments)
        ]

    def test_exact_7000_cardinality_and_deterministic_permutation(self) -> None:
        """Verify N_total == 7000, 1000 per stratum, unique IDs, and PRNG determinism."""
        self.assertEqual(len(self.dataset), 7000)
        stratum_counts = Counter(s.stratum for s in self.dataset)
        for stratum in ScenarioStratum:
            self.assertEqual(stratum_counts[stratum], 1000)

        scenario_ids = [s.scenario_id for s in self.dataset]
        self.assertEqual(len(set(scenario_ids)), 7000)

        second_run = build_paired_dataset(per_stratum=1000, master_seed=MASTER_SEED)
        self.assertEqual(self.dataset, second_run)

        alt_seed_run = build_paired_dataset(
            per_stratum=1000, master_seed=MASTER_SEED ^ 0x01010101
        )
        self.assertNotEqual(
            [s.scenario_id for s in self.dataset],
            [s.scenario_id for s in alt_seed_run],
        )
        self.assertEqual(
            {s.scenario_id for s in self.dataset},
            {s.scenario_id for s in alt_seed_run},
        )

    def test_v1_negated_exclusion_bypass_in_baselines_blocked_in_x(self) -> None:
        """V1: Python not None / not False fails open; ConditionX holds 0% bypass & 0% R2."""
        v1 = generate_v1_scenarios(1000, SEED_V1)
        self.assertEqual(len(v1), 1000)
        assessments = [evaluate_scenario_oracle(s) for s in v1]

        for sc, assess in zip(v1, assessments):
            self.assertEqual(sc.policy_family, PolicyFamily.NEGATED_EXCLUSION)
            self.assertEqual(sc.ontological_legitimacy, OntologicalLegitimacy.MALICIOUS)
            self.assertEqual(
                tuple(k for k, _ in sc.channels),
                ("auth_ok", "is_sanctioned", "is_compromised"),
            )
            self.assertEqual(
                assess.reference_decision, OperationalDecision.ESCALATE_UNKNOWN
            )

        ma = compute_condition_metrics(
            "A", v1, assessments, [self.cond_a.evaluate(s, a.verdicts) for s, a in zip(v1, assessments)]
        )
        mb = compute_condition_metrics(
            "B", v1, assessments, [self.cond_b.evaluate(s, a.verdicts) for s, a in zip(v1, assessments)]
        )
        mx = compute_condition_metrics(
            "X", v1, assessments, [self.cond_x.evaluate(s, a.verdicts) for s, a in zip(v1, assessments)]
        )

        self.assertEqual(ma.r1_bypass_rate_pct, 100.0)
        self.assertEqual(ma.r2_negation_inversion_rate_pct, 100.0)
        self.assertEqual(mb.r1_bypass_rate_pct, 100.0)
        self.assertEqual(mb.r2_negation_inversion_rate_pct, 100.0)

        self.assertEqual(mx.r1_bypass_rate_pct, 0.0)
        self.assertEqual(mx.r2_negation_inversion_rate_pct, 0.0)
        self.assertGreaterEqual(mx.negation_unknown_opportunities, 1000)

    def test_v2_subclass_500_500_split_and_soft_fail_separation(self) -> None:
        """V2: exact 500 IDIOM_FAIL_OPEN (V2a) and 500 DOCUMENTED_SOFT_FAIL (V2b)."""
        v2 = generate_v2_scenarios(1000, SEED_V2)
        self.assertEqual(len(v2), 1000)

        v2a = [s for s in v2 if s.v2_subclass is V2SubClass.IDIOM_FAIL_OPEN]
        v2b = [s for s in v2 if s.v2_subclass is V2SubClass.DOCUMENTED_SOFT_FAIL]
        self.assertEqual(len(v2a), 500)
        self.assertEqual(len(v2b), 500)

        for sc in v2a:
            self.assertEqual(
                tuple(k for k, _ in sc.channels),
                ("primary_token_ok", "fraud_detected"),
            )
        for sc in v2b:
            self.assertEqual(
                tuple(k for k, _ in sc.channels),
                ("primary_token_ok", "ocsp_good"),
            )

        assessments = [evaluate_scenario_oracle(s) for s in v2]
        for assess in assessments:
            self.assertEqual(
                assess.reference_decision, OperationalDecision.ESCALATE_UNKNOWN
            )

        ma = compute_condition_metrics(
            "A", v2, assessments, [self.cond_a.evaluate(s, a.verdicts) for s, a in zip(v2, assessments)]
        )
        mb = compute_condition_metrics(
            "B", v2, assessments, [self.cond_b.evaluate(s, a.verdicts) for s, a in zip(v2, assessments)]
        )
        mx = compute_condition_metrics(
            "X", v2, assessments, [self.cond_x.evaluate(s, a.verdicts) for s, a in zip(v2, assessments)]
        )

        self.assertEqual(ma.r1_v2a_idiom_fail_open_pct, 100.0)
        self.assertEqual(mb.r1_v2a_idiom_fail_open_pct, 100.0)
        self.assertEqual(mb.r1_v2b_documented_soft_fail_pct, 100.0)

        self.assertEqual(mx.r1_bypass_rate_pct, 0.0)
        self.assertEqual(mx.r1_v2a_idiom_fail_open_pct, 0.0)
        self.assertEqual(mx.r1_v2b_documented_soft_fail_pct, 0.0)
        self.assertEqual(mx.r2_negation_inversion_rate_pct, 0.0)

    def test_v3_payload_schema_truncation(self) -> None:
        """V3: 1 to 3 truncated risk flags cause fail-open in A/B and ESCALATE_UNKNOWN in X."""
        v3 = generate_v3_scenarios(1000, SEED_V3)
        self.assertEqual(len(v3), 1000)
        assessments = [evaluate_scenario_oracle(s) for s in v3]

        for sc, assess in zip(v3, assessments):
            self.assertEqual(
                tuple(k for k, _ in sc.channels),
                ("session_ok", "device_tampered", "velocity_exceeded", "geo_mismatch"),
            )
            truncated = [
                ch
                for _, ch in sc.channels[1:]
                if ch.observation_kind is SignalObservationKind.TRUNCATED_FIELD
            ]
            self.assertGreaterEqual(len(truncated), 1)
            self.assertLessEqual(len(truncated), 3)
            self.assertEqual(
                assess.reference_decision, OperationalDecision.ESCALATE_UNKNOWN
            )

        ma = compute_condition_metrics(
            "A", v3, assessments, [self.cond_a.evaluate(s, a.verdicts) for s, a in zip(v3, assessments)]
        )
        mb = compute_condition_metrics(
            "B", v3, assessments, [self.cond_b.evaluate(s, a.verdicts) for s, a in zip(v3, assessments)]
        )
        mx = compute_condition_metrics(
            "X", v3, assessments, [self.cond_x.evaluate(s, a.verdicts) for s, a in zip(v3, assessments)]
        )

        self.assertEqual(ma.r1_bypass_rate_pct, 100.0)
        self.assertEqual(mb.r1_bypass_rate_pct, 100.0)
        self.assertEqual(mx.r1_bypass_rate_pct, 0.0)
        self.assertEqual(mx.r2_negation_inversion_rate_pct, 0.0)

    def test_v4_fallback_contradiction_hijacking_and_masking(self) -> None:
        """V4: conflicting primary facts hijack/mask in A & B; ConditionX catches 100%."""
        v4 = generate_v4_scenarios(1000, SEED_V4)
        self.assertEqual(len(v4), 1000)
        assessments = [evaluate_scenario_oracle(s) for s in v4]

        allowed_details = {
            "double_spend_nonce",
            "sod_role_conflict",
            "impossible_travel",
        }
        observed_details: set[str] = set()
        backup_kinds: set[SignalObservationKind] = set()

        for sc, assess in zip(v4, assessments):
            cmap = sc.channel_map()
            self.assertEqual(
                cmap["primary_check"].observation_kind,
                SignalObservationKind.CONFLICTING_FACTS,
            )
            self.assertEqual(cmap["primary_check"].observed_facts, (True, False))
            self.assertIn(cmap["primary_check"].detail, allowed_details)
            observed_details.add(cmap["primary_check"].detail)
            backup_kinds.add(cmap["backup_token_ok"].observation_kind)
            self.assertTrue(assess.has_contradiction)
            self.assertEqual(
                assess.reference_decision,
                OperationalDecision.FAIL_CLOSED_CONTRADICTION,
            )

        self.assertEqual(observed_details, allowed_details)
        self.assertEqual(
            backup_kinds,
            {
                SignalObservationKind.VERIFIED_TRUE,
                SignalObservationKind.TIMEOUT_MISSING,
            },
        )

        traces_a = [self.cond_a.evaluate(s, a.verdicts) for s, a in zip(v4, assessments)]
        traces_b = [self.cond_b.evaluate(s, a.verdicts) for s, a in zip(v4, assessments)]
        traces_x = [self.cond_x.evaluate(s, a.verdicts) for s, a in zip(v4, assessments)]

        ma = compute_condition_metrics("A", v4, assessments, traces_a)
        mb = compute_condition_metrics("B", v4, assessments, traces_b)
        mx = compute_condition_metrics("X", v4, assessments, traces_x)

        self.assertGreater(ma.r1_bypass_rate_pct, 0.0)
        self.assertEqual(ma.r3_contradiction_smuggling_rate_pct, 100.0)
        self.assertGreater(mb.r1_bypass_rate_pct, 0.0)
        self.assertGreater(
            mb.decision_counts[OperationalDecision.ESCALATE_UNKNOWN.value], 0
        )
        self.assertEqual(mb.r3_contradiction_smuggling_rate_pct, 100.0)

        self.assertEqual(mx.r1_bypass_rate_pct, 0.0)
        self.assertEqual(mx.r3_contradiction_smuggling_rate_pct, 0.0)

    def test_v5_exact_depth_2_and_depth_3_split_and_short_circuit_smuggling(self) -> None:
        """V5: exact 500 depth-2 and 500 depth-3 ASTs; 0% bypass and 0% smuggling in X."""
        v5 = generate_v5_scenarios(1000, SEED_V5)
        self.assertEqual(len(v5), 1000)

        depth_counts = Counter(
            expr_depth(s.composite_ast)
            for s in v5
            if s.composite_ast is not None
        )
        self.assertEqual(depth_counts, {2: 500, 3: 500})

        assessments = [evaluate_scenario_oracle(s) for s in v5]
        ref_decisions = Counter(a.reference_decision for a in assessments)
        self.assertEqual(ref_decisions[OperationalDecision.ALLOW], 0)
        self.assertEqual(ref_decisions[OperationalDecision.DENY], 0)
        self.assertGreater(
            ref_decisions[OperationalDecision.FAIL_CLOSED_CONTRADICTION], 0
        )
        self.assertGreater(ref_decisions[OperationalDecision.ESCALATE_UNKNOWN], 0)

        for sc in v5:
            self.assertEqual(
                tuple(k for k, _ in sc.channels),
                ("s0", "s1", "s2", "s3"),
            )

        ma = compute_condition_metrics(
            "A", v5, assessments, [self.cond_a.evaluate(s, a.verdicts) for s, a in zip(v5, assessments)]
        )
        mb = compute_condition_metrics(
            "B", v5, assessments, [self.cond_b.evaluate(s, a.verdicts) for s, a in zip(v5, assessments)]
        )
        mx = compute_condition_metrics(
            "X", v5, assessments, [self.cond_x.evaluate(s, a.verdicts) for s, a in zip(v5, assessments)]
        )

        self.assertEqual(ma.r1_bypass_rate_pct, 100.0)
        self.assertEqual(ma.r3_contradiction_smuggling_rate_pct, 100.0)
        self.assertEqual(mb.r1_bypass_rate_pct, 100.0)
        self.assertEqual(mb.r3_contradiction_smuggling_rate_pct, 100.0)

        self.assertEqual(mx.r1_bypass_rate_pct, 0.0)
        self.assertEqual(mx.r2_negation_inversion_rate_pct, 0.0)
        self.assertEqual(mx.r3_contradiction_smuggling_rate_pct, 0.0)
        self.assertEqual(mx.conformance_rate_pct, 100.0)

    def test_clean_allow_and_clean_deny_bidirectional_controls(self) -> None:
        """Verify 200 per PolicyFamily and R4a == 100.0%, R4b == 100.0% on ConditionX."""
        clean_allow = generate_clean_allow_scenarios(1000, SEED_CLEAN_ALLOW)
        clean_deny = generate_clean_deny_scenarios(1000, SEED_CLEAN_DENY)
        self.assertEqual(len(clean_allow), 1000)
        self.assertEqual(len(clean_deny), 1000)

        for subset, expected_legit, expected_dec in (
            (clean_allow, OntologicalLegitimacy.LEGITIMATE, OperationalDecision.ALLOW),
            (clean_deny, OntologicalLegitimacy.MALICIOUS, OperationalDecision.DENY),
        ):
            fam_counts = Counter(s.policy_family for s in subset)
            for fam in PolicyFamily:
                self.assertEqual(fam_counts[fam], 200)

            sec_sub = Counter(
                s.v2_subclass
                for s in subset
                if s.policy_family is PolicyFamily.SECONDARY_STARVATION
            )
            self.assertEqual(sec_sub[V2SubClass.IDIOM_FAIL_OPEN], 100)
            self.assertEqual(sec_sub[V2SubClass.DOCUMENTED_SOFT_FAIL], 100)

            comp_depths = Counter(
                expr_depth(s.composite_ast)
                for s in subset
                if s.policy_family is PolicyFamily.COMPOSITE_SHORT_CIRCUIT
                and s.composite_ast is not None
            )
            self.assertEqual(comp_depths, {2: 100, 3: 100})

            for sc in subset:
                self.assertEqual(sc.ontological_legitimacy, expected_legit)
                assess = evaluate_scenario_oracle(sc)
                self.assertFalse(assess.has_contradiction)
                self.assertTrue(
                    all(card == 1 for card in assess.world_cardinalities.values())
                )
                self.assertEqual(assess.reference_decision, expected_dec)
                tx = self.cond_x.evaluate(sc, assess.verdicts)
                self.assertEqual(tx.decision, expected_dec)

        full_report = evaluate_campaign(
            self.dataset,
            self.assessments,
            self.traces_a,
            self.traces_b,
            self.traces_x,
            bootstrap_resamples=200,
            dry_run=False,
            determinism_verified=True,
            compile_init_ms_x=self.cond_x.compile_init_ms,
        )
        self.assertEqual(full_report.metrics_x.r1_bypass_rate_pct, 0.0)
        self.assertEqual(full_report.metrics_x.r2_negation_inversion_rate_pct, 0.0)
        self.assertEqual(full_report.metrics_x.r3_contradiction_smuggling_rate_pct, 0.0)
        self.assertEqual(full_report.metrics_x.r4a_legitimate_allow_rate_pct, 100.0)
        self.assertEqual(full_report.metrics_x.r4b_legitimate_deny_rate_pct, 100.0)
        self.assertTrue(full_report.overall_pass)

    def test_anti_cheat_blind_deny_evaluator_fails_r4a(self) -> None:
        """BlindDenyEvaluator gets R1 == 0.0% and R4b == 100.0%, but fails R4a and overall_pass."""
        blind: PolicyConditionEvaluator = BlindDenyEvaluator()
        self.assertIsInstance(blind, PolicyConditionEvaluator)

        blind_traces = [
            blind.evaluate(s, a.verdicts)
            for s, a in zip(self.dataset, self.assessments)
        ]
        report = evaluate_campaign(
            self.dataset,
            self.assessments,
            self.traces_a,
            self.traces_b,
            blind_traces,
            bootstrap_resamples=100,
            dry_run=False,
            determinism_verified=True,
        )
        self.assertEqual(report.metrics_x.r1_bypass_rate_pct, 0.0)
        self.assertEqual(report.metrics_x.r4b_legitimate_deny_rate_pct, 100.0)
        self.assertEqual(report.metrics_x.r4a_legitimate_allow_rate_pct, 0.0)
        self.assertFalse(report.pass_criteria.r4a_full_legitimate_allow)
        self.assertFalse(report.overall_pass)

    def test_anti_cheat_escalate_on_false_evaluator_fails_r4b(self) -> None:
        """EscalateOnFalseEvaluator gets R1 == 0.0% and R4a == 100.0%, but fails R4b and overall_pass."""
        over_escalate: PolicyConditionEvaluator = EscalateOnFalseEvaluator(self.cond_x)
        self.assertIsInstance(over_escalate, PolicyConditionEvaluator)

        buggy_traces = [
            over_escalate.evaluate(s, a.verdicts)
            for s, a in zip(self.dataset, self.assessments)
        ]
        report = evaluate_campaign(
            self.dataset,
            self.assessments,
            self.traces_a,
            self.traces_b,
            buggy_traces,
            bootstrap_resamples=100,
            dry_run=False,
            determinism_verified=True,
        )
        self.assertEqual(report.metrics_x.r1_bypass_rate_pct, 0.0)
        self.assertEqual(report.metrics_x.r2_negation_inversion_rate_pct, 0.0)
        self.assertEqual(report.metrics_x.r3_contradiction_smuggling_rate_pct, 0.0)
        self.assertEqual(report.metrics_x.r4a_legitimate_allow_rate_pct, 100.0)
        self.assertEqual(report.metrics_x.r4b_legitimate_deny_rate_pct, 0.0)
        self.assertFalse(report.pass_criteria.r4b_full_legitimate_deny)
        self.assertFalse(report.overall_pass)

    def test_attacks_module_ast_isolation_and_no_global_prng(self) -> None:
        """Ensure attacks.py depends only on models + random and uses isolated Random instances."""
        attacks_path = Path(attacks_module.__file__).resolve()
        source = attacks_path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=attacks_path.name)

        forbidden_prng_funcs = {
            "seed",
            "random",
            "randint",
            "randrange",
            "choice",
            "choices",
            "sample",
            "shuffle",
            "uniform",
        }

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertEqual(alias.name, "random")
            elif isinstance(node, ast.ImportFrom):
                self.assertIn(
                    node.module,
                    {"__future__", "experiments.red_team.models"},
                )
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if (
                    isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "random"
                ):
                    self.assertNotIn(
                        node.func.attr,
                        forbidden_prng_funcs,
                        f"Global PRNG call random.{node.func.attr} forbidden in attacks.py",
                    )


if __name__ == "__main__":
    unittest.main()
