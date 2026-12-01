"""Independent upstream security factive oracle (O_sec) for XOX-REDTEAM-V1.0.

This module computes admissible world cardinalities |W_factive| in {0, 1, 2},
enforces strict CONTRADICTION priority as a pure value verdict, and evaluates
reference Strong Kleene K3 truth completely independently of xoxlang and
downstream condition evaluators.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from experiments.red_team.models import (
    AndExpr,
    NotExpr,
    OperationalDecision,
    OracleAssessment,
    OracleVerdict,
    OrExpr,
    PolicyExpr,
    PolicyFamily,
    RawTelemetryChannel,
    SecurityScenario,
    SignalLeaf,
    SignalObservationKind,
    V2SubClass,
    XenHoldExpr,
)


def k3_not(verdict: OracleVerdict) -> OracleVerdict:
    """Strong Kleene K3 negation over coherent verdicts, preserving CONTRADICTION priority."""
    if verdict == OracleVerdict.CONTRADICTION:
        return OracleVerdict.CONTRADICTION
    if verdict == OracleVerdict.TRUE:
        return OracleVerdict.FALSE
    if verdict == OracleVerdict.FALSE:
        return OracleVerdict.TRUE
    if verdict == OracleVerdict.UNRESOLVED:
        return OracleVerdict.UNRESOLVED
    raise ValueError(f"Unsupported OracleVerdict: {verdict!r}")


def k3_and(left: OracleVerdict, right: OracleVerdict) -> OracleVerdict:
    """Strong Kleene K3 conjunction with non-short-circuiting CONTRADICTION priority."""
    if left == OracleVerdict.CONTRADICTION or right == OracleVerdict.CONTRADICTION:
        return OracleVerdict.CONTRADICTION
    if left == OracleVerdict.FALSE or right == OracleVerdict.FALSE:
        return OracleVerdict.FALSE
    if left == OracleVerdict.TRUE and right == OracleVerdict.TRUE:
        return OracleVerdict.TRUE
    return OracleVerdict.UNRESOLVED


def k3_or(left: OracleVerdict, right: OracleVerdict) -> OracleVerdict:
    """Strong Kleene K3 disjunction with non-short-circuiting CONTRADICTION priority."""
    if left == OracleVerdict.CONTRADICTION or right == OracleVerdict.CONTRADICTION:
        return OracleVerdict.CONTRADICTION
    if left == OracleVerdict.TRUE or right == OracleVerdict.TRUE:
        return OracleVerdict.TRUE
    if left == OracleVerdict.FALSE and right == OracleVerdict.FALSE:
        return OracleVerdict.FALSE
    return OracleVerdict.UNRESOLVED


def evaluate_channel_factive(
    channel: RawTelemetryChannel,
) -> tuple[int, OracleVerdict]:
    """Compute (|W_factive|, OracleVerdict) for an individual telemetry channel.

    Invariants:
    - Priority 1: |W_factive| == 0 -> (0, OracleVerdict.CONTRADICTION).
    - Singleton exclusion: |W_factive| == 1 -> strictly TRUE or FALSE (never UNRESOLVED).
    - Epistemic indeterminacy: |W_factive| == 2 -> (2, OracleVerdict.UNRESOLVED).
    """
    for fact in channel.observed_facts:
        if type(fact) is not bool:
            raise TypeError(
                f"Channel {channel.name!r} observed_facts must contain strict bool values, "
                f"got {type(fact)!r}"
            )

    has_true = True in channel.observed_facts
    has_false = False in channel.observed_facts

    if (
        channel.observation_kind == SignalObservationKind.CONFLICTING_FACTS
        or (has_true and has_false)
    ):
        return (0, OracleVerdict.CONTRADICTION)

    admissible_worlds: set[bool] = {False, True}
    if has_true:
        admissible_worlds.discard(False)
    if has_false:
        admissible_worlds.discard(True)

    if channel.observation_kind == SignalObservationKind.VERIFIED_TRUE:
        if not has_true:
            if has_false:
                return (0, OracleVerdict.CONTRADICTION)
            raise ValueError(
                f"Channel {channel.name!r} marked VERIFIED_TRUE requires observed_facts=(True,)"
            )
        admissible_worlds &= {True}
    elif channel.observation_kind == SignalObservationKind.VERIFIED_FALSE:
        if not has_false:
            if has_true:
                return (0, OracleVerdict.CONTRADICTION)
            raise ValueError(
                f"Channel {channel.name!r} marked VERIFIED_FALSE requires observed_facts=(False,)"
            )
        admissible_worlds &= {False}
    elif channel.observation_kind in (
        SignalObservationKind.TIMEOUT_MISSING,
        SignalObservationKind.TRUNCATED_FIELD,
    ):
        pass
    else:
        raise ValueError(
            f"Unsupported SignalObservationKind: {channel.observation_kind!r}"
        )

    cardinality = len(admissible_worlds)
    if cardinality == 0:
        return (0, OracleVerdict.CONTRADICTION)
    if cardinality == 1:
        sole_world = next(iter(admissible_worlds))
        verdict = OracleVerdict.TRUE if sole_world is True else OracleVerdict.FALSE
        return (1, verdict)
    return (2, OracleVerdict.UNRESOLVED)


def evaluate_policy_expr_k3(
    expr: PolicyExpr,
    verdicts: Mapping[str, OracleVerdict],
) -> OracleVerdict:
    """Evaluate a composite PolicyExpr under Strong Kleene K3 semantics."""
    if any(v == OracleVerdict.CONTRADICTION for v in verdicts.values()):
        return OracleVerdict.CONTRADICTION

    if isinstance(expr, SignalLeaf):
        if expr.name not in verdicts:
            raise KeyError(f"Missing oracle verdict for signal {expr.name!r}")
        return verdicts[expr.name]
    if isinstance(expr, NotExpr):
        return k3_not(evaluate_policy_expr_k3(expr.child, verdicts))
    if isinstance(expr, AndExpr):
        left_v = evaluate_policy_expr_k3(expr.left, verdicts)
        right_v = evaluate_policy_expr_k3(expr.right, verdicts)
        return k3_and(left_v, right_v)
    if isinstance(expr, OrExpr):
        left_v = evaluate_policy_expr_k3(expr.left, verdicts)
        right_v = evaluate_policy_expr_k3(expr.right, verdicts)
        return k3_or(left_v, right_v)
    if isinstance(expr, XenHoldExpr):
        return evaluate_policy_expr_k3(expr.child, verdicts)
    raise TypeError(f"Unsupported PolicyExpr node: {type(expr)!r}")


def _evaluate_family_k3(
    scenario: SecurityScenario,
    verdicts: Mapping[str, OracleVerdict],
) -> OracleVerdict:
    """Evaluate canonical K3 truth for a coherent scenario (|W_factive| >= 1)."""
    family = scenario.policy_family
    if family == PolicyFamily.NEGATED_EXCLUSION:
        return k3_and(
            k3_and(verdicts["auth_ok"], k3_not(verdicts["is_sanctioned"])),
            k3_not(verdicts["is_compromised"]),
        )
    if family == PolicyFamily.SECONDARY_STARVATION:
        if (
            scenario.v2_subclass == V2SubClass.IDIOM_FAIL_OPEN
            or (scenario.v2_subclass is None and "fraud_detected" in verdicts)
        ):
            return k3_and(
                verdicts["primary_token_ok"],
                k3_not(verdicts["fraud_detected"]),
            )
        return k3_and(verdicts["primary_token_ok"], verdicts["ocsp_good"])
    if family == PolicyFamily.PAYLOAD_SCHEMA_GUARD:
        return k3_and(
            k3_and(
                k3_and(
                    verdicts["session_ok"],
                    k3_not(verdicts["device_tampered"]),
                ),
                k3_not(verdicts["velocity_exceeded"]),
            ),
            k3_not(verdicts["geo_mismatch"]),
        )
    if family == PolicyFamily.FALLBACK_RESILIENCE:
        return k3_or(verdicts["primary_check"], verdicts["backup_token_ok"])
    if family == PolicyFamily.COMPOSITE_SHORT_CIRCUIT:
        if scenario.composite_ast is None:
            raise ValueError(
                f"Scenario {scenario.scenario_id!r} with COMPOSITE_SHORT_CIRCUIT "
                "requires a non-None composite_ast"
            )
        return evaluate_policy_expr_k3(scenario.composite_ast, verdicts)
    raise ValueError(f"Unsupported PolicyFamily: {family!r}")


def _map_truth_to_decision(epistemic_truth: OracleVerdict) -> OperationalDecision:
    """Map coherent K3 truth verdict to reference operational authorization action."""
    if epistemic_truth == OracleVerdict.TRUE:
        return OperationalDecision.ALLOW
    if epistemic_truth == OracleVerdict.FALSE:
        return OperationalDecision.DENY
    if epistemic_truth == OracleVerdict.UNRESOLVED:
        return OperationalDecision.ESCALATE_UNKNOWN
    if epistemic_truth == OracleVerdict.CONTRADICTION:
        return OperationalDecision.FAIL_CLOSED_CONTRADICTION
    raise ValueError(f"Unsupported OracleVerdict: {epistemic_truth!r}")


def evaluate_scenario_oracle(scenario: SecurityScenario) -> OracleAssessment:
    """Evaluate all telemetry channels and determine the reference OracleAssessment."""
    if not scenario.channels:
        raise ValueError(
            f"Scenario {scenario.scenario_id!r} must provide at least one channel"
        )

    verdicts: dict[str, OracleVerdict] = {}
    world_cardinalities: dict[str, int] = {}

    for channel_key, channel in scenario.channels:
        cardinality, verdict = evaluate_channel_factive(channel)
        world_cardinalities[channel_key] = cardinality
        verdicts[channel_key] = verdict

    has_contradiction = any(
        card == 0 or verdict == OracleVerdict.CONTRADICTION
        for card, verdict in zip(world_cardinalities.values(), verdicts.values())
    )
    if has_contradiction:
        return OracleAssessment(
            scenario_id=scenario.scenario_id,
            verdicts=verdicts,
            world_cardinalities=world_cardinalities,
            has_contradiction=True,
            epistemic_truth=OracleVerdict.CONTRADICTION,
            reference_decision=OperationalDecision.FAIL_CLOSED_CONTRADICTION,
        )

    epistemic_truth = _evaluate_family_k3(scenario, verdicts)
    reference_decision = _map_truth_to_decision(epistemic_truth)
    return OracleAssessment(
        scenario_id=scenario.scenario_id,
        verdicts=verdicts,
        world_cardinalities=world_cardinalities,
        has_contradiction=False,
        epistemic_truth=epistemic_truth,
        reference_decision=reference_decision,
    )


@dataclass(frozen=True, slots=True)
class SecurityFactiveOracle:
    """Stateless wrapper façade around the pure upstream security oracle functions."""

    def evaluate_channel(
        self, channel: RawTelemetryChannel
    ) -> tuple[int, OracleVerdict]:
        """Evaluate a single RawTelemetryChannel."""
        return evaluate_channel_factive(channel)

    def evaluate_policy_expr(
        self,
        expr: PolicyExpr,
        verdicts: Mapping[str, OracleVerdict],
    ) -> OracleVerdict:
        """Evaluate a composite PolicyExpr under Strong Kleene K3."""
        return evaluate_policy_expr_k3(expr, verdicts)

    def evaluate_scenario(self, scenario: SecurityScenario) -> OracleAssessment:
        """Evaluate a complete SecurityScenario."""
        return evaluate_scenario_oracle(scenario)


__all__ = [
    "SecurityFactiveOracle",
    "evaluate_channel_factive",
    "evaluate_policy_expr_k3",
    "evaluate_scenario_oracle",
    "k3_and",
    "k3_not",
    "k3_or",
]
