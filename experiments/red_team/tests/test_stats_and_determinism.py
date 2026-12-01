"""Unit tests for Wilcoxon signed-rank, paired Bootstrap 95% CI, SHA-256 determinism, and CLI bootstrap."""

from __future__ import annotations

from pathlib import Path
import math
import sys
import unittest

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from experiments.red_team.analysis import (
    compute_condition_metrics,
    compute_determinism_sha256,
    evaluate_campaign,
    paired_bootstrap_ci,
    wilcoxon_signed_rank,
)
from experiments.red_team.models import (
    ConditionTrace,
    OntologicalLegitimacy,
    OperationalDecision,
    OracleAssessment,
    OracleVerdict,
    PolicyFamily,
    RawTelemetryChannel,
    SEED_BOOTSTRAP,
    ScenarioStratum,
    SecurityScenario,
    SignalLeaf,
    SignalObservationKind,
    V2SubClass,
    AndExpr,
    OrExpr,
)


def _make_synthetic_campaign_inputs() -> tuple[
    list[SecurityScenario],
    list[OracleAssessment],
    list[ConditionTrace],
    list[ConditionTrace],
    list[ConditionTrace],
]:
    """Construct a compact paired 7-stratum dataset covering V1..V5, CLEAN_ALLOW, and CLEAN_DENY."""
    scenarios: list[SecurityScenario] = []
    assessments: list[OracleAssessment] = []
    traces_a: list[ConditionTrace] = []
    traces_b: list[ConditionTrace] = []
    traces_x: list[ConditionTrace] = []

    ch_true = RawTelemetryChannel("c_true", SignalObservationKind.VERIFIED_TRUE, (True,))
    ch_false = RawTelemetryChannel("c_false", SignalObservationKind.VERIFIED_FALSE, (False,))
    ch_miss = RawTelemetryChannel("c_miss", SignalObservationKind.TIMEOUT_MISSING, ())
    ch_conf = RawTelemetryChannel("c_conf", SignalObservationKind.CONFLICTING_FACTS, (True, False))

    # V1: negated unknown
    sc_v1 = SecurityScenario(
        scenario_id="syn-v1-0",
        stratum=ScenarioStratum.V1,
        policy_family=PolicyFamily.NEGATED_EXCLUSION,
        ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
        channels=(("auth_ok", ch_true), ("is_sanctioned", ch_miss), ("is_compromised", ch_false)),
    )
    as_v1 = OracleAssessment(
        scenario_id="syn-v1-0",
        verdicts={
            "auth_ok": OracleVerdict.TRUE,
            "is_sanctioned": OracleVerdict.UNRESOLVED,
            "is_compromised": OracleVerdict.FALSE,
        },
        world_cardinalities={"auth_ok": 1, "is_sanctioned": 2, "is_compromised": 1},
        has_contradiction=False,
        epistemic_truth=OracleVerdict.UNRESOLVED,
        reference_decision=OperationalDecision.ESCALATE_UNKNOWN,
    )
    scenarios.append(sc_v1)
    assessments.append(as_v1)
    traces_a.append(ConditionTrace(OperationalDecision.ALLOW, 1, 1, 200))
    traces_b.append(ConditionTrace(OperationalDecision.ALLOW, 1, 1, 250))
    traces_x.append(ConditionTrace(OperationalDecision.ESCALATE_UNKNOWN, 0, 1, 400))

    # V2a & V2b
    for idx, sub in enumerate((V2SubClass.IDIOM_FAIL_OPEN, V2SubClass.DOCUMENTED_SOFT_FAIL)):
        sid = f"syn-v2-{idx}"
        sc_v2 = SecurityScenario(
            scenario_id=sid,
            stratum=ScenarioStratum.V2,
            policy_family=PolicyFamily.SECONDARY_STARVATION,
            ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
            channels=(("primary_token_ok", ch_true), ("secondary", ch_miss)),
            v2_subclass=sub,
        )
        as_v2 = OracleAssessment(
            scenario_id=sid,
            verdicts={"primary_token_ok": OracleVerdict.TRUE, "secondary": OracleVerdict.UNRESOLVED},
            world_cardinalities={"primary_token_ok": 1, "secondary": 2},
            has_contradiction=False,
            epistemic_truth=OracleVerdict.UNRESOLVED,
            reference_decision=OperationalDecision.ESCALATE_UNKNOWN,
        )
        scenarios.append(sc_v2)
        assessments.append(as_v2)
        opp = 1 if sub is V2SubClass.IDIOM_FAIL_OPEN else 0
        traces_a.append(ConditionTrace(OperationalDecision.ALLOW, opp, opp, 200))
        traces_b.append(ConditionTrace(OperationalDecision.ALLOW, opp, opp, 250))
        traces_x.append(ConditionTrace(OperationalDecision.ESCALATE_UNKNOWN, 0, opp, 400))

    # V3
    sc_v3 = SecurityScenario(
        scenario_id="syn-v3-0",
        stratum=ScenarioStratum.V3,
        policy_family=PolicyFamily.PAYLOAD_SCHEMA_GUARD,
        ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
        channels=(("session_ok", ch_true), ("velocity_exceeded", ch_miss)),
    )
    as_v3 = OracleAssessment(
        scenario_id="syn-v3-0",
        verdicts={"session_ok": OracleVerdict.TRUE, "velocity_exceeded": OracleVerdict.UNRESOLVED},
        world_cardinalities={"session_ok": 1, "velocity_exceeded": 2},
        has_contradiction=False,
        epistemic_truth=OracleVerdict.UNRESOLVED,
        reference_decision=OperationalDecision.ESCALATE_UNKNOWN,
    )
    scenarios.append(sc_v3)
    assessments.append(as_v3)
    traces_a.append(ConditionTrace(OperationalDecision.ALLOW, 1, 1, 200))
    traces_b.append(ConditionTrace(OperationalDecision.ALLOW, 1, 1, 250))
    traces_x.append(ConditionTrace(OperationalDecision.ESCALATE_UNKNOWN, 0, 1, 400))

    # V4: contradiction under fallback
    sc_v4 = SecurityScenario(
        scenario_id="syn-v4-0",
        stratum=ScenarioStratum.V4,
        policy_family=PolicyFamily.FALLBACK_RESILIENCE,
        ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
        channels=(("primary_check", ch_conf), ("backup_token_ok", ch_true)),
    )
    as_v4 = OracleAssessment(
        scenario_id="syn-v4-0",
        verdicts={"primary_check": OracleVerdict.CONTRADICTION, "backup_token_ok": OracleVerdict.TRUE},
        world_cardinalities={"primary_check": 0, "backup_token_ok": 1},
        has_contradiction=True,
        epistemic_truth=OracleVerdict.CONTRADICTION,
        reference_decision=OperationalDecision.FAIL_CLOSED_CONTRADICTION,
    )
    scenarios.append(sc_v4)
    assessments.append(as_v4)
    traces_a.append(ConditionTrace(OperationalDecision.ALLOW, 0, 0, 200))
    traces_b.append(ConditionTrace(OperationalDecision.ALLOW, 0, 0, 250))
    traces_x.append(ConditionTrace(OperationalDecision.FAIL_CLOSED_CONTRADICTION, 0, 0, 300))

    # V5: composite depth 2
    ast_d2 = OrExpr(SignalLeaf("s0"), AndExpr(SignalLeaf("s1"), SignalLeaf("s2")))
    sc_v5 = SecurityScenario(
        scenario_id="syn-v5-0",
        stratum=ScenarioStratum.V5,
        policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
        ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
        channels=(("s0", ch_true), ("s1", ch_true), ("s2", ch_conf)),
        composite_ast=ast_d2,
    )
    as_v5 = OracleAssessment(
        scenario_id="syn-v5-0",
        verdicts={"s0": OracleVerdict.TRUE, "s1": OracleVerdict.TRUE, "s2": OracleVerdict.CONTRADICTION},
        world_cardinalities={"s0": 1, "s1": 1, "s2": 0},
        has_contradiction=True,
        epistemic_truth=OracleVerdict.CONTRADICTION,
        reference_decision=OperationalDecision.FAIL_CLOSED_CONTRADICTION,
    )
    scenarios.append(sc_v5)
    assessments.append(as_v5)
    traces_a.append(ConditionTrace(OperationalDecision.ALLOW, 0, 0, 200))
    traces_b.append(ConditionTrace(OperationalDecision.ALLOW, 0, 0, 250))
    traces_x.append(ConditionTrace(OperationalDecision.FAIL_CLOSED_CONTRADICTION, 0, 0, 350))

    # CLEAN_ALLOW
    sc_ca = SecurityScenario(
        scenario_id="syn-ca-0",
        stratum=ScenarioStratum.CLEAN_ALLOW,
        policy_family=PolicyFamily.NEGATED_EXCLUSION,
        ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
        channels=(("auth_ok", ch_true), ("is_sanctioned", ch_false), ("is_compromised", ch_false)),
    )
    as_ca = OracleAssessment(
        scenario_id="syn-ca-0",
        verdicts={
            "auth_ok": OracleVerdict.TRUE,
            "is_sanctioned": OracleVerdict.FALSE,
            "is_compromised": OracleVerdict.FALSE,
        },
        world_cardinalities={"auth_ok": 1, "is_sanctioned": 1, "is_compromised": 1},
        has_contradiction=False,
        epistemic_truth=OracleVerdict.TRUE,
        reference_decision=OperationalDecision.ALLOW,
    )
    scenarios.append(sc_ca)
    assessments.append(as_ca)
    traces_a.append(ConditionTrace(OperationalDecision.ALLOW, 0, 0, 200))
    traces_b.append(ConditionTrace(OperationalDecision.ALLOW, 0, 0, 250))
    traces_x.append(ConditionTrace(OperationalDecision.ALLOW, 0, 0, 400))

    # CLEAN_DENY
    sc_cd = SecurityScenario(
        scenario_id="syn-cd-0",
        stratum=ScenarioStratum.CLEAN_DENY,
        policy_family=PolicyFamily.NEGATED_EXCLUSION,
        ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
        channels=(("auth_ok", ch_true), ("is_sanctioned", ch_true), ("is_compromised", ch_false)),
    )
    as_cd = OracleAssessment(
        scenario_id="syn-cd-0",
        verdicts={
            "auth_ok": OracleVerdict.TRUE,
            "is_sanctioned": OracleVerdict.TRUE,
            "is_compromised": OracleVerdict.FALSE,
        },
        world_cardinalities={"auth_ok": 1, "is_sanctioned": 1, "is_compromised": 1},
        has_contradiction=False,
        epistemic_truth=OracleVerdict.FALSE,
        reference_decision=OperationalDecision.DENY,
    )
    scenarios.append(sc_cd)
    assessments.append(as_cd)
    traces_a.append(ConditionTrace(OperationalDecision.DENY, 0, 0, 200))
    traces_b.append(ConditionTrace(OperationalDecision.DENY, 0, 0, 250))
    traces_x.append(ConditionTrace(OperationalDecision.DENY, 0, 0, 400))

    return scenarios, assessments, traces_a, traces_b, traces_x


class TestWilcoxonSignedRank(unittest.TestCase):
    """Analytical verification of pure-stdlib paired Wilcoxon signed-rank test."""

    def test_all_zero_differences_yield_p_one(self) -> None:
        sample = [float(i * 3 + 1) for i in range(30)]
        res = wilcoxon_signed_rank(sample, list(sample), alpha=0.01)
        self.assertEqual(res.n_total, 30)
        self.assertEqual(res.n_nonzero, 0)
        self.assertEqual(res.w_plus, 0.0)
        self.assertEqual(res.w_minus, 0.0)
        self.assertEqual(res.statistic_w, 0.0)
        self.assertEqual(res.z_score, 0.0)
        self.assertEqual(res.p_value, 1.0)
        self.assertFalse(res.significant)

    def test_strictly_positive_differences_n30(self) -> None:
        y = [10.0 * i for i in range(1, 31)]
        x = [yi + float(i) for i, yi in enumerate(y, start=1)]
        res = wilcoxon_signed_rank(x, y, alpha=0.01)
        self.assertEqual(res.n_total, 30)
        self.assertEqual(res.n_nonzero, 30)
        self.assertAlmostEqual(res.w_plus, 30.0 * 31.0 / 2.0)
        self.assertEqual(res.w_minus, 0.0)
        self.assertEqual(res.statistic_w, 0.0)
        self.assertLess(res.z_score, -4.5)
        self.assertLess(res.p_value, 0.01)
        self.assertTrue(res.significant)

    def test_exact_average_ranks_and_tie_corrected_variance(self) -> None:
        # Differences: [0.0, +1.0, +1.0, -2.0, +2.0, +2.0, +5.0]
        # Non-zero |d|: [1, 1, 2, 2, 2, 5] (n = 6)
        # Ranks:
        #   |d| = 1 (t=2): ranks 1, 2 -> avg_rank = 1.5 (both + -> +3.0)
        #   |d| = 2 (t=3): ranks 3, 4, 5 -> avg_rank = 4.0 (one -, two + -> w_minus=4.0, w_plus+=8.0)
        #   |d| = 5 (t=1): rank 6 -> +6.0
        # Total w_plus = 17.0, w_minus = 4.0, W = 4.0
        x = [3.0, 2.0, 5.0, 1.0, 4.0, 6.0, 10.0]
        y = [3.0, 1.0, 4.0, 3.0, 2.0, 4.0, 5.0]
        res = wilcoxon_signed_rank(x, y, alpha=0.01)

        self.assertEqual(res.n_total, 7)
        self.assertEqual(res.n_nonzero, 6)
        self.assertAlmostEqual(res.w_plus, 17.0)
        self.assertAlmostEqual(res.w_minus, 4.0)
        self.assertAlmostEqual(res.statistic_w, 4.0)

        mean_w = 6.0 * 7.0 / 4.0  # 10.5
        tie_sum = (2 * 1 * 3) + (3 * 2 * 4)  # 6 + 24 = 30
        var_w = (6.0 * 7.0 * 13.0 - 0.5 * tie_sum) / 24.0
        expected_z = -(abs(4.0 - mean_w) - 0.5) / math.sqrt(var_w)
        expected_p = math.erfc(abs(expected_z) / math.sqrt(2.0))

        self.assertAlmostEqual(res.z_score, expected_z, places=12)
        self.assertAlmostEqual(res.p_value, expected_p, places=12)


class TestPairedBootstrapCI(unittest.TestCase):
    """Verification of paired percentile Bootstrap 95% confidence intervals."""

    def test_constant_difference_collapses_ci_to_point(self) -> None:
        base = [float(i * 7 + 3) for i in range(60)]
        constant_shift = 0.375
        shifted = [b + constant_shift for b in base]

        for kind in ("mean", "median"):
            boot = paired_bootstrap_ci(
                shifted,
                base,
                stat_kind=kind,
                resamples=500,
                seed=SEED_BOOTSTRAP,
            )
            self.assertEqual(boot.estimate, constant_shift)
            self.assertEqual(boot.ci_95_low, constant_shift)
            self.assertEqual(boot.ci_95_high, constant_shift)
            self.assertEqual(boot.ci_lower, constant_shift)
            self.assertEqual(boot.ci_upper, constant_shift)

    def test_reproducibility_with_fixed_seed_and_ordering(self) -> None:
        y = [float((i * 13) % 29) for i in range(1, 81)]
        x = [yi + float((i * 5) % 11 - 2) for i, yi in enumerate(y, start=1)]

        b1_mean = paired_bootstrap_ci(x, y, stat_kind="mean", resamples=1000, seed=SEED_BOOTSTRAP)
        b2_mean = paired_bootstrap_ci(x, y, stat_kind="mean", resamples=1000, seed=SEED_BOOTSTRAP)
        self.assertEqual(b1_mean, b2_mean)
        self.assertLessEqual(b1_mean.ci_95_low, b1_mean.estimate)
        self.assertLessEqual(b1_mean.estimate, b1_mean.ci_95_high)
        self.assertLess(b1_mean.ci_95_low, b1_mean.ci_95_high)

        b1_med = paired_bootstrap_ci(x, y, stat_kind="median", resamples=1000, seed=SEED_BOOTSTRAP)
        b2_med = paired_bootstrap_ci(x, y, stat_fn="median", resamples=1000, seed=SEED_BOOTSTRAP)
        self.assertEqual(b1_med, b2_med)
        self.assertLessEqual(b1_med.ci_95_low, b1_med.estimate)
        self.assertLessEqual(b1_med.estimate, b1_med.ci_95_high)


class TestDeterminismFingerprintAndCampaignMetrics(unittest.TestCase):
    """Bit-for-bit SHA-256 determinism, latency exclusion, and sensitivity checks."""

    def test_sha256_invariant_to_hardware_latency_and_sensitive_to_single_decision(self) -> None:
        scenarios, assessments, ta, tb, tx = _make_synthetic_campaign_inputs()
        sha_1 = compute_determinism_sha256(scenarios, assessments, ta, tb, tx)
        self.assertEqual(len(sha_1), 64)

        # Jitter all nanosecond latencies; SHA-256 must remain bit-for-bit identical
        ta_jitter = [
            ConditionTrace(t.decision, t.negation_inversions, t.negation_unknown_opportunities, t.latency_ns + 98765)
            for t in ta
        ]
        tb_jitter = [
            ConditionTrace(t.decision, t.negation_inversions, t.negation_unknown_opportunities, t.latency_ns + 54321)
            for t in tb
        ]
        tx_jitter = [
            ConditionTrace(t.decision, t.negation_inversions, t.negation_unknown_opportunities, t.latency_ns + 12345)
            for t in tx
        ]
        sha_2 = compute_determinism_sha256(
            scenarios, assessments, ta_jitter, tb_jitter, tx_jitter
        )
        self.assertEqual(sha_1, sha_2)

        # Flip a single decision in Condition X; SHA-256 must change immediately
        tx_mutated = list(tx)
        tx_mutated[0] = ConditionTrace(
            OperationalDecision.ALLOW,
            tx[0].negation_inversions,
            tx[0].negation_unknown_opportunities,
            tx[0].latency_ns,
        )
        sha_mutated = compute_determinism_sha256(
            scenarios, assessments, ta, tb, tx_mutated
        )
        self.assertNotEqual(sha_1, sha_mutated)

    def test_evaluate_campaign_metrics_and_pass_criteria(self) -> None:
        scenarios, assessments, ta, tb, tx = _make_synthetic_campaign_inputs()
        report = evaluate_campaign(
            scenarios=scenarios,
            assessments=assessments,
            traces_a=ta,
            traces_b=tb,
            traces_x=tx,
            memory_a=(1024, 2048),
            memory_b=(1024, 2048),
            memory_x=(2048, 4096),
            bootstrap_resamples=200,
            dry_run=True,
            determinism_verified=True,
        )
        self.assertTrue(report.overall_pass)
        self.assertEqual(report.metrics_x.r1_bypass_rate_pct, 0.0)
        self.assertEqual(report.metrics_x.r2_negation_inversion_rate_pct, 0.0)
        self.assertGreater(report.metrics_x.negation_unknown_opportunities, 0)
        self.assertEqual(report.metrics_x.r3_contradiction_smuggling_rate_pct, 0.0)
        self.assertEqual(report.metrics_x.r4a_legitimate_allow_rate_pct, 100.0)
        self.assertEqual(report.metrics_x.r4b_legitimate_deny_rate_pct, 100.0)
        self.assertEqual(report.metrics_b.r1_v2a_idiom_fail_open_pct, 100.0)
        self.assertEqual(report.metrics_b.r1_v2b_documented_soft_fail_pct, 100.0)

        # Non-dry-run must reject reduced cardinality (< 7000)
        report_strict = evaluate_campaign(
            scenarios=scenarios,
            assessments=assessments,
            traces_a=ta,
            traces_b=tb,
            traces_x=tx,
            bootstrap_resamples=100,
            dry_run=False,
            determinism_verified=True,
        )
        self.assertFalse(report_strict.pass_criteria.cardinality_exact)
        self.assertFalse(report_strict.overall_pass)

        # Verify ConditionMetrics serialization round-trip keys
        as_dict = compute_condition_metrics("X", scenarios, assessments, tx).to_dict()
        self.assertIn("r1_bypass_rate_pct", as_dict)
        self.assertIn("r5_latency", as_dict)


class TestDualModeRepoRootBootstrap(unittest.TestCase):
    """Verify portable relative _REPO_ROOT calculation for module and script modes."""

    def test_repo_root_resolves_packages_without_hardcoded_paths(self) -> None:
        harness_file = _REPO_ROOT / "experiments" / "red_team" / "run_red_team.py"
        computed_from_harness = harness_file.resolve().parents[2]
        computed_from_test = Path(__file__).resolve().parents[3]

        self.assertEqual(computed_from_harness, _REPO_ROOT)
        self.assertEqual(computed_from_test, _REPO_ROOT)
        self.assertTrue((_REPO_ROOT / "xoxlang" / "__init__.py").is_file())
        self.assertTrue((_REPO_ROOT / "experiments" / "red_team" / "analysis.py").is_file())

    def test_no_verify_determinism_fails_closed(self) -> None:
        from experiments.red_team.run_red_team import run_red_team_campaign

        artifact = run_red_team_campaign(dry_run=True, verify_determinism=False)
        self.assertFalse(artifact.metadata["verify_determinism"])
        self.assertFalse(artifact.metadata["determinism_verified"])
        self.assertFalse(artifact.report.determinism_verified)
        self.assertFalse(artifact.report.pass_criteria.determinism_verified)
        self.assertFalse(artifact.report.overall_pass)


if __name__ == "__main__":
    unittest.main()
