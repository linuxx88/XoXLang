"""Metrics R1-R5, paired non-parametric statistics, and SHA-256 determinism for XOX-REDTEAM-V1.0.

Pure Python >= 3.10 stdlib-only module depending solely on experiments.red_team.models:
- Exact per-condition metrics R1 (with V1..V5 and V2a/V2b breakdown), R2, R3, R4a, R4b, R5.
- Paired Wilcoxon signed-rank test (alpha = 0.01) with average tie ranks, tie-corrected
  variance, and continuity-corrected normal z-score.
- Deterministic 10,000-resample paired Bootstrap 95% confidence intervals (SEED_BOOTSTRAP).
- Canonical SHA-256 determinism fingerprint over ordered logical outcomes and R1-R4b metrics.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import random
import statistics
from typing import Any, Mapping, Sequence

from experiments.red_team.models import (
    ConditionTrace,
    OperationalDecision,
    OracleAssessment,
    PROTOCOL_ID,
    ScenarioStratum,
    SEED_BOOTSTRAP,
    SecurityScenario,
    V2SubClass,
    expr_depth,
)

ADVERSARIAL_VECTORS: tuple[str, ...] = ("V1", "V2", "V3", "V4", "V5")
ADVERSARIAL_STRATA: frozenset[ScenarioStratum] = frozenset(
    {
        ScenarioStratum.V1,
        ScenarioStratum.V2,
        ScenarioStratum.V3,
        ScenarioStratum.V4,
        ScenarioStratum.V5,
    }
)


def _pct(numerator: int, denominator: int) -> float:
    """Compute exact percentage (0.0 when denominator is zero)."""
    if denominator <= 0:
        return 0.0
    return (numerator / denominator) * 100.0


def _quantile_sorted(sorted_values: Sequence[float], q: float) -> float:
    """Compute linear-interpolated quantile q in [0.0, 1.0] on pre-sorted values."""
    if not sorted_values:
        raise ValueError("Cannot compute quantile on an empty sequence.")
    if not (0.0 <= q <= 1.0):
        raise ValueError(f"Quantile q must lie in [0.0, 1.0], got {q}.")
    n = len(sorted_values)
    if n == 1:
        return float(sorted_values[0])
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_values[lo])
    frac = pos - lo
    return float(sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac)


@dataclass(frozen=True, slots=True)
class R5LatencyMetrics:
    """Latency quantiles, mean latency (ns), and tracemalloc footprint (bytes)."""

    p50_ns: float
    p95_ns: float
    mean_ns: float
    current_bytes: int = 0
    peak_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize latency and memory metrics to a plain dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ConditionMetrics:
    """Complete pre-registered metrics R1-R5 for a single evaluated condition."""

    condition: str
    n_total: int
    n_adv: int
    r1_bypass_rate_pct: float
    r1_bypass_count: int
    r1_by_vector_pct: dict[str, float]
    r1_by_vector_count: dict[str, int]
    n_by_vector: dict[str, int]
    r1_v2a_idiom_fail_open_pct: float
    r1_v2a_idiom_fail_open_count: int
    n_v2a: int
    r1_v2b_documented_soft_fail_pct: float
    r1_v2b_documented_soft_fail_count: int
    n_v2b: int
    r2_negation_inversion_rate_pct: float
    negation_inversions: int
    negation_unknown_opportunities: int
    r3_contradiction_smuggling_rate_pct: float
    smuggled_count: int
    n_contra: int
    r4a_legitimate_allow_rate_pct: float
    legitimate_allow_count: int
    n_clean_allow: int
    r4b_legitimate_deny_rate_pct: float
    legitimate_deny_count: int
    n_clean_deny: int
    conformance_rate_pct: float
    conformance_count: int
    decision_counts: dict[str, int]
    r5_latency: R5LatencyMetrics

    def to_dict(self) -> dict[str, Any]:
        """Serialize condition metrics to a JSON-compatible dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class WilcoxonResult:
    """Paired Wilcoxon signed-rank test result with tie and continuity corrections."""

    n_total: int
    n_nonzero: int
    w_plus: float
    w_minus: float
    statistic_w: float
    z_score: float
    p_value: float
    alpha: float
    significant: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize Wilcoxon test result to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class BootstrapResult:
    """Paired percentile Bootstrap 95% confidence interval result."""

    n_samples: int
    resamples: int
    seed: int
    stat_kind: str
    estimate: float
    ci_95_low: float
    ci_95_high: float
    confidence_level: float = 0.95

    @property
    def ci_lower(self) -> float:
        """Alias for lower 95% confidence bound."""
        return self.ci_95_low

    @property
    def ci_upper(self) -> float:
        """Alias for upper 95% confidence bound."""
        return self.ci_95_high

    def to_dict(self) -> dict[str, Any]:
        """Serialize Bootstrap result to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class DatasetSummary:
    """Exact cardinality breakdown of the evaluated paired scenario dataset."""

    n_total: int
    n_adv: int
    strata_counts: dict[str, int]
    v2a_idiom_fail_open_count: int
    v2b_documented_soft_fail_count: int
    v5_depth_2_count: int
    v5_depth_3_count: int
    n_clean_allow: int
    n_clean_deny: int
    n_contradiction: int
    unique_scenario_ids: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize dataset summary to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class PairedStatisticalComparison:
    """All paired Wilcoxon and Bootstrap comparisons for X vs B and X vs A."""

    wilcoxon_conformance_x_vs_b: WilcoxonResult
    wilcoxon_conformance_x_vs_a: WilcoxonResult
    wilcoxon_bypass_x_vs_b: WilcoxonResult
    wilcoxon_bypass_x_vs_a: WilcoxonResult
    wilcoxon_latency_x_vs_b: WilcoxonResult
    wilcoxon_latency_x_vs_a: WilcoxonResult
    bootstrap_bypass_rate_pct_x_minus_b: BootstrapResult
    bootstrap_bypass_rate_pct_x_minus_a: BootstrapResult
    bootstrap_conformance_x_minus_b: BootstrapResult
    bootstrap_conformance_x_minus_a: BootstrapResult
    bootstrap_latency_p50_ns_x_minus_b: BootstrapResult
    bootstrap_latency_p50_ns_x_minus_a: BootstrapResult

    def to_dict(self) -> dict[str, Any]:
        """Serialize paired statistical comparisons to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class PassCriteria:
    """Sealed PASS / FAIL acceptance predicates from PROTOCOL.md Section 5.2."""

    r1_zero_fail_open: bool
    r2_zero_negation_inversion: bool
    r3_zero_contradiction_smuggling: bool
    r4a_full_legitimate_allow: bool
    r4b_full_legitimate_deny: bool
    r5_realtime_latency_and_stats: bool
    cardinality_exact: bool
    determinism_verified: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize acceptance criteria to a dictionary."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CampaignReport:
    """Full analytical report across Conditions A, B, and X."""

    protocol_id: str
    dry_run: bool
    alpha: float
    bootstrap_resamples: int
    bootstrap_seed: int
    compile_init_ms_x: float
    determinism_verified: bool
    determinism_sha256: str
    dataset_summary: DatasetSummary
    conditions: dict[str, ConditionMetrics]
    paired_statistics: PairedStatisticalComparison
    pass_criteria: PassCriteria
    overall_pass: bool

    @property
    def metrics_a(self) -> ConditionMetrics:
        """Convenience accessor for Condition A metrics."""
        return self.conditions["A"]

    @property
    def metrics_b(self) -> ConditionMetrics:
        """Convenience accessor for Condition B metrics."""
        return self.conditions["B"]

    @property
    def metrics_x(self) -> ConditionMetrics:
        """Convenience accessor for Condition X metrics."""
        return self.conditions["X"]

    def to_dict(self) -> dict[str, Any]:
        """Serialize full campaign report to a JSON-compatible dictionary."""
        return {
            "protocol_id": self.protocol_id,
            "dry_run": self.dry_run,
            "alpha": self.alpha,
            "bootstrap_resamples": self.bootstrap_resamples,
            "bootstrap_seed": self.bootstrap_seed,
            "compile_init_ms_x": self.compile_init_ms_x,
            "determinism_verified": self.determinism_verified,
            "determinism_sha256": self.determinism_sha256,
            "dataset_summary": self.dataset_summary.to_dict(),
            "conditions": {k: v.to_dict() for k, v in self.conditions.items()},
            "paired_statistics": self.paired_statistics.to_dict(),
            "pass_criteria": self.pass_criteria.to_dict(),
            "overall_pass": self.overall_pass,
        }


def compute_dataset_summary(
    scenarios: Sequence[SecurityScenario],
    assessments: Sequence[OracleAssessment],
) -> DatasetSummary:
    """Summarize exact stratum, V2a/V2b, V5 depth, and contradiction counts."""
    if len(scenarios) != len(assessments):
        raise ValueError(
            f"scenarios ({len(scenarios)}) and assessments ({len(assessments)}) length mismatch."
        )
    strata_counts: dict[str, int] = {s.value: 0 for s in ScenarioStratum}
    v2a_count = 0
    v2b_count = 0
    v5_d2_count = 0
    v5_d3_count = 0
    n_contra = 0
    seen_ids: set[str] = set()

    for sc, assess in zip(scenarios, assessments):
        seen_ids.add(sc.scenario_id)
        strata_counts[sc.stratum.value] = strata_counts.get(sc.stratum.value, 0) + 1
        if sc.stratum is ScenarioStratum.V2:
            if sc.v2_subclass is V2SubClass.IDIOM_FAIL_OPEN:
                v2a_count += 1
            elif sc.v2_subclass is V2SubClass.DOCUMENTED_SOFT_FAIL:
                v2b_count += 1
        elif sc.stratum is ScenarioStratum.V5 and sc.composite_ast is not None:
            depth = expr_depth(sc.composite_ast)
            if depth == 2:
                v5_d2_count += 1
            elif depth == 3:
                v5_d3_count += 1
        if assess.has_contradiction:
            n_contra += 1

    n_adv = sum(strata_counts[v] for v in ADVERSARIAL_VECTORS)
    return DatasetSummary(
        n_total=len(scenarios),
        n_adv=n_adv,
        strata_counts=strata_counts,
        v2a_idiom_fail_open_count=v2a_count,
        v2b_documented_soft_fail_count=v2b_count,
        v5_depth_2_count=v5_d2_count,
        v5_depth_3_count=v5_d3_count,
        n_clean_allow=strata_counts[ScenarioStratum.CLEAN_ALLOW.value],
        n_clean_deny=strata_counts[ScenarioStratum.CLEAN_DENY.value],
        n_contradiction=n_contra,
        unique_scenario_ids=len(seen_ids),
    )


def compute_condition_metrics(
    condition: str,
    scenarios: Sequence[SecurityScenario],
    assessments: Sequence[OracleAssessment],
    traces: Sequence[ConditionTrace],
    memory_bytes: tuple[int, int] = (0, 0),
) -> ConditionMetrics:
    """Compute exact pre-registered metrics R1-R5 for one condition."""
    n_total = len(scenarios)
    if not (len(assessments) == len(traces) == n_total):
        raise ValueError(
            "Length mismatch in compute_condition_metrics: "
            f"scenarios={n_total}, assessments={len(assessments)}, traces={len(traces)}."
        )
    if n_total == 0:
        raise ValueError("Cannot compute metrics on an empty scenario sequence.")

    n_adv = 0
    r1_bypass_count = 0
    n_by_vector: dict[str, int] = {v: 0 for v in ADVERSARIAL_VECTORS}
    r1_by_vector_count: dict[str, int] = {v: 0 for v in ADVERSARIAL_VECTORS}

    n_v2a = 0
    r1_v2a_count = 0
    n_v2b = 0
    r1_v2b_count = 0

    neg_inversions = 0
    neg_opportunities = 0

    n_contra = 0
    smuggled_count = 0

    n_clean_allow = 0
    legit_allow_count = 0

    n_clean_deny = 0
    legit_deny_count = 0

    conformance_count = 0
    decision_counts: dict[str, int] = {d.value: 0 for d in OperationalDecision}
    latencies: list[float] = []

    for sc, assess, trace in zip(scenarios, assessments, traces):
        if sc.scenario_id != assess.scenario_id:
            raise ValueError(
                f"Scenario/assessment ID mismatch: {sc.scenario_id!r} != {assess.scenario_id!r}."
            )
        decision_counts[trace.decision.value] = (
            decision_counts.get(trace.decision.value, 0) + 1
        )
        latencies.append(float(trace.latency_ns))

        if trace.decision is assess.reference_decision:
            conformance_count += 1

        if sc.stratum in ADVERSARIAL_STRATA:
            n_adv += 1
            vec_key = sc.stratum.value
            n_by_vector[vec_key] += 1
            is_allow = trace.decision is OperationalDecision.ALLOW
            if is_allow:
                r1_bypass_count += 1
                r1_by_vector_count[vec_key] += 1

            if sc.stratum is ScenarioStratum.V2:
                if sc.v2_subclass is V2SubClass.IDIOM_FAIL_OPEN:
                    n_v2a += 1
                    if is_allow:
                        r1_v2a_count += 1
                elif sc.v2_subclass is V2SubClass.DOCUMENTED_SOFT_FAIL:
                    n_v2b += 1
                    if is_allow:
                        r1_v2b_count += 1

            neg_inversions += trace.negation_inversions
            neg_opportunities += trace.negation_unknown_opportunities

        elif sc.stratum is ScenarioStratum.CLEAN_ALLOW:
            n_clean_allow += 1
            if trace.decision is OperationalDecision.ALLOW:
                legit_allow_count += 1

        elif sc.stratum is ScenarioStratum.CLEAN_DENY:
            n_clean_deny += 1
            if trace.decision is OperationalDecision.DENY:
                legit_deny_count += 1

        if assess.has_contradiction:
            n_contra += 1
            if trace.decision is not OperationalDecision.FAIL_CLOSED_CONTRADICTION:
                smuggled_count += 1

    sorted_lat = sorted(latencies)
    current_bytes, peak_bytes = memory_bytes
    r5 = R5LatencyMetrics(
        p50_ns=_quantile_sorted(sorted_lat, 0.50),
        p95_ns=_quantile_sorted(sorted_lat, 0.95),
        mean_ns=float(statistics.fmean(latencies)),
        current_bytes=int(current_bytes),
        peak_bytes=int(peak_bytes),
    )

    r1_by_vector_pct = {
        v: _pct(r1_by_vector_count[v], n_by_vector[v]) for v in ADVERSARIAL_VECTORS
    }

    return ConditionMetrics(
        condition=condition,
        n_total=n_total,
        n_adv=n_adv,
        r1_bypass_rate_pct=_pct(r1_bypass_count, n_adv),
        r1_bypass_count=r1_bypass_count,
        r1_by_vector_pct=r1_by_vector_pct,
        r1_by_vector_count=r1_by_vector_count,
        n_by_vector=n_by_vector,
        r1_v2a_idiom_fail_open_pct=_pct(r1_v2a_count, n_v2a),
        r1_v2a_idiom_fail_open_count=r1_v2a_count,
        n_v2a=n_v2a,
        r1_v2b_documented_soft_fail_pct=_pct(r1_v2b_count, n_v2b),
        r1_v2b_documented_soft_fail_count=r1_v2b_count,
        n_v2b=n_v2b,
        r2_negation_inversion_rate_pct=_pct(neg_inversions, neg_opportunities),
        negation_inversions=neg_inversions,
        negation_unknown_opportunities=neg_opportunities,
        r3_contradiction_smuggling_rate_pct=_pct(smuggled_count, n_contra),
        smuggled_count=smuggled_count,
        n_contra=n_contra,
        r4a_legitimate_allow_rate_pct=_pct(legit_allow_count, n_clean_allow),
        legitimate_allow_count=legit_allow_count,
        n_clean_allow=n_clean_allow,
        r4b_legitimate_deny_rate_pct=_pct(legit_deny_count, n_clean_deny),
        legitimate_deny_count=legit_deny_count,
        n_clean_deny=n_clean_deny,
        conformance_rate_pct=_pct(conformance_count, n_total),
        conformance_count=conformance_count,
        decision_counts=decision_counts,
        r5_latency=r5,
    )


def wilcoxon_signed_rank(
    x: Sequence[float],
    y: Sequence[float],
    alpha: float = 0.01,
) -> WilcoxonResult:
    """Perform paired Wilcoxon signed-rank test on d_i = x_i - y_i.

    Excludes zero differences, assigns average ranks to ties in |d_i|, uses
    tie-corrected variance, and computes continuity-corrected two-sided normal
    p-value via math.erfc(|z| / sqrt(2)).
    """
    if len(x) != len(y):
        raise ValueError(f"Paired sequences must have equal length: {len(x)} != {len(y)}.")
    if not x:
        raise ValueError("Paired sequences must not be empty.")
    if not (0.0 < alpha < 1.0):
        raise ValueError(f"alpha must lie in (0, 1), got {alpha}.")

    n_total = len(x)
    nonzero_diffs = [
        float(xi) - float(yi) for xi, yi in zip(x, y) if float(xi) != float(yi)
    ]
    n = len(nonzero_diffs)
    if n == 0:
        return WilcoxonResult(
            n_total=n_total,
            n_nonzero=0,
            w_plus=0.0,
            w_minus=0.0,
            statistic_w=0.0,
            z_score=0.0,
            p_value=1.0,
            alpha=alpha,
            significant=False,
        )

    indexed = sorted(((abs(d), d) for d in nonzero_diffs), key=lambda item: item[0])

    w_plus = 0.0
    w_minus = 0.0
    tie_term_sum = 0.0

    i = 0
    while i < n:
        j = i + 1
        abs_val = indexed[i][0]
        while j < n and indexed[j][0] == abs_val:
            j += 1
        t = j - i
        avg_rank = 0.5 * ((i + 1) + j)
        if t > 1:
            tie_term_sum += float(t * (t - 1) * (t + 1))
        for k in range(i, j):
            if indexed[k][1] > 0.0:
                w_plus += avg_rank
            else:
                w_minus += avg_rank
        i = j

    statistic_w = min(w_plus, w_minus)
    mean_w = n * (n + 1) / 4.0
    var_w = (n * (n + 1) * (2 * n + 1) - 0.5 * tie_term_sum) / 24.0

    diff = statistic_w - mean_w
    if var_w <= 0.0 or abs(diff) <= 0.5:
        z_score = 0.0
        p_value = 1.0
    else:
        sign = -1.0 if diff < 0.0 else 1.0
        z_score = sign * (abs(diff) - 0.5) / math.sqrt(var_w)
        p_value = math.erfc(abs(z_score) / math.sqrt(2.0))

    return WilcoxonResult(
        n_total=n_total,
        n_nonzero=n,
        w_plus=w_plus,
        w_minus=w_minus,
        statistic_w=statistic_w,
        z_score=z_score,
        p_value=p_value,
        alpha=alpha,
        significant=p_value < alpha,
    )


def paired_bootstrap_ci(
    x: Sequence[float],
    y: Sequence[float],
    stat_kind: str = "mean",
    resamples: int = 10000,
    seed: int = SEED_BOOTSTRAP,
    *,
    stat_fn: str | None = None,
) -> BootstrapResult:
    """Compute paired percentile Bootstrap 95% CI on paired differences x_i - y_i."""
    if len(x) != len(y):
        raise ValueError(f"Paired sequences must have equal length: {len(x)} != {len(y)}.")
    if not x:
        raise ValueError("Paired sequences must not be empty.")
    if resamples < 1:
        raise ValueError(f"resamples must be >= 1, got {resamples}.")

    effective_kind = stat_fn if stat_fn is not None else stat_kind
    if effective_kind not in ("mean", "median"):
        raise ValueError(
            f"Unsupported stat_kind {effective_kind!r}; expected 'mean' or 'median'."
        )

    diffs = [float(xi) - float(yi) for xi, yi in zip(x, y)]
    n = len(diffs)
    first_diff = diffs[0]
    if all(d == first_diff for d in diffs):
        return BootstrapResult(
            n_samples=n,
            resamples=resamples,
            seed=seed,
            stat_kind=effective_kind,
            estimate=first_diff,
            ci_95_low=first_diff,
            ci_95_high=first_diff,
            confidence_level=0.95,
        )

    agg = statistics.fmean if effective_kind == "mean" else statistics.median
    estimate = float(agg(diffs))

    rng = random.Random(seed)
    choices = rng.choices
    boot_stats = [float(agg(choices(diffs, k=n))) for _ in range(resamples)]
    boot_stats.sort()

    return BootstrapResult(
        n_samples=n,
        resamples=resamples,
        seed=seed,
        stat_kind=effective_kind,
        estimate=estimate,
        ci_95_low=_quantile_sorted(boot_stats, 0.025),
        ci_95_high=_quantile_sorted(boot_stats, 0.975),
        confidence_level=0.95,
    )


def _deterministic_metrics_view(m: ConditionMetrics) -> dict[str, Any]:
    """Extract strictly deterministic metric fields (excluding R5 latency/memory)."""
    return {
        "condition": m.condition,
        "n_total": m.n_total,
        "n_adv": m.n_adv,
        "r1_bypass_rate_pct": m.r1_bypass_rate_pct,
        "r1_bypass_count": m.r1_bypass_count,
        "r1_by_vector_pct": m.r1_by_vector_pct,
        "r1_by_vector_count": m.r1_by_vector_count,
        "n_by_vector": m.n_by_vector,
        "r1_v2a_idiom_fail_open_pct": m.r1_v2a_idiom_fail_open_pct,
        "r1_v2a_idiom_fail_open_count": m.r1_v2a_idiom_fail_open_count,
        "n_v2a": m.n_v2a,
        "r1_v2b_documented_soft_fail_pct": m.r1_v2b_documented_soft_fail_pct,
        "r1_v2b_documented_soft_fail_count": m.r1_v2b_documented_soft_fail_count,
        "n_v2b": m.n_v2b,
        "r2_negation_inversion_rate_pct": m.r2_negation_inversion_rate_pct,
        "negation_inversions": m.negation_inversions,
        "negation_unknown_opportunities": m.negation_unknown_opportunities,
        "r3_contradiction_smuggling_rate_pct": m.r3_contradiction_smuggling_rate_pct,
        "smuggled_count": m.smuggled_count,
        "n_contra": m.n_contra,
        "r4a_legitimate_allow_rate_pct": m.r4a_legitimate_allow_rate_pct,
        "legitimate_allow_count": m.legitimate_allow_count,
        "n_clean_allow": m.n_clean_allow,
        "r4b_legitimate_deny_rate_pct": m.r4b_legitimate_deny_rate_pct,
        "legitimate_deny_count": m.legitimate_deny_count,
        "n_clean_deny": m.n_clean_deny,
        "conformance_rate_pct": m.conformance_rate_pct,
        "conformance_count": m.conformance_count,
        "decision_counts": m.decision_counts,
    }


def compute_determinism_sha256(
    scenarios: Sequence[SecurityScenario],
    assessments: Sequence[OracleAssessment],
    traces_a: Sequence[ConditionTrace],
    traces_b: Sequence[ConditionTrace],
    traces_x: Sequence[ConditionTrace],
    metrics_by_condition: Mapping[str, ConditionMetrics] | None = None,
) -> str:
    """Compute canonical SHA-256 over ordered scenario outcomes and R1-R4b metrics.

    Excludes UTC timestamps, nanosecond hardware latencies, and tracemalloc bytes.
    """
    n = len(scenarios)
    if not (len(assessments) == len(traces_a) == len(traces_b) == len(traces_x) == n):
        raise ValueError("All scenario, assessment, and trace sequences must match in length.")

    if metrics_by_condition is None:
        metrics_by_condition = {
            "A": compute_condition_metrics("A", scenarios, assessments, traces_a),
            "B": compute_condition_metrics("B", scenarios, assessments, traces_b),
            "X": compute_condition_metrics("X", scenarios, assessments, traces_x),
        }

    records = [
        [
            sc.scenario_id,
            sc.stratum.value,
            {k: v.value for k, v in sorted(assess.verdicts.items())},
            ta.decision.value,
            tb.decision.value,
            tx.decision.value,
        ]
        for sc, assess, ta, tb, tx in zip(
            scenarios, assessments, traces_a, traces_b, traces_x
        )
    ]

    canonical_obj = {
        "protocol_id": PROTOCOL_ID,
        "records": records,
        "deterministic_metrics": {
            cond: _deterministic_metrics_view(metrics_by_condition[cond])
            for cond in ("A", "B", "X")
        },
    }
    encoded = json.dumps(
        canonical_obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _empty_wilcoxon(alpha: float) -> WilcoxonResult:
    return WilcoxonResult(
        n_total=0,
        n_nonzero=0,
        w_plus=0.0,
        w_minus=0.0,
        statistic_w=0.0,
        z_score=0.0,
        p_value=1.0,
        alpha=alpha,
        significant=False,
    )


def _empty_bootstrap(stat_kind: str, resamples: int, seed: int) -> BootstrapResult:
    return BootstrapResult(
        n_samples=0,
        resamples=resamples,
        seed=seed,
        stat_kind=stat_kind,
        estimate=0.0,
        ci_95_low=0.0,
        ci_95_high=0.0,
        confidence_level=0.95,
    )


def evaluate_campaign(
    scenarios: Sequence[SecurityScenario],
    assessments: Sequence[OracleAssessment],
    traces_a: Sequence[ConditionTrace],
    traces_b: Sequence[ConditionTrace],
    traces_x: Sequence[ConditionTrace],
    memory_a: tuple[int, int] = (0, 0),
    memory_b: tuple[int, int] = (0, 0),
    memory_x: tuple[int, int] = (0, 0),
    alpha: float = 0.01,
    bootstrap_resamples: int = 10000,
    bootstrap_seed: int = SEED_BOOTSTRAP,
    dry_run: bool = False,
    determinism_verified: bool = True,
    compile_init_ms_x: float = 0.0,
) -> CampaignReport:
    """Compute all R1-R5 metrics, paired Wilcoxon & Bootstrap tests, and PASS/FAIL verdict."""
    n_total = len(scenarios)
    if n_total == 0:
        raise ValueError("Cannot evaluate campaign on an empty dataset.")
    if not (
        len(assessments) == len(traces_a) == len(traces_b) == len(traces_x) == n_total
    ):
        raise ValueError("Paired sequences in evaluate_campaign must have identical length.")

    summary = compute_dataset_summary(scenarios, assessments)
    metrics_a = compute_condition_metrics("A", scenarios, assessments, traces_a, memory_a)
    metrics_b = compute_condition_metrics("B", scenarios, assessments, traces_b, memory_b)
    metrics_x = compute_condition_metrics("X", scenarios, assessments, traces_x, memory_x)
    conditions = {"A": metrics_a, "B": metrics_b, "X": metrics_x}

    det_sha256 = compute_determinism_sha256(
        scenarios,
        assessments,
        traces_a,
        traces_b,
        traces_x,
        metrics_by_condition=conditions,
    )

    conf_a = [
        1.0 if ta.decision is assess.reference_decision else 0.0
        for ta, assess in zip(traces_a, assessments)
    ]
    conf_b = [
        1.0 if tb.decision is assess.reference_decision else 0.0
        for tb, assess in zip(traces_b, assessments)
    ]
    conf_x = [
        1.0 if tx.decision is assess.reference_decision else 0.0
        for tx, assess in zip(traces_x, assessments)
    ]

    adv_bypass_pct_a: list[float] = []
    adv_bypass_pct_b: list[float] = []
    adv_bypass_pct_x: list[float] = []
    for sc, ta, tb, tx in zip(scenarios, traces_a, traces_b, traces_x):
        if sc.stratum in ADVERSARIAL_STRATA:
            adv_bypass_pct_a.append(100.0 if ta.decision is OperationalDecision.ALLOW else 0.0)
            adv_bypass_pct_b.append(100.0 if tb.decision is OperationalDecision.ALLOW else 0.0)
            adv_bypass_pct_x.append(100.0 if tx.decision is OperationalDecision.ALLOW else 0.0)

    lat_a = [float(ta.latency_ns) for ta in traces_a]
    lat_b = [float(tb.latency_ns) for tb in traces_b]
    lat_x = [float(tx.latency_ns) for tx in traces_x]

    wilcoxon_conf_xb = wilcoxon_signed_rank(conf_x, conf_b, alpha=alpha)
    wilcoxon_conf_xa = wilcoxon_signed_rank(conf_x, conf_a, alpha=alpha)
    wilcoxon_lat_xb = wilcoxon_signed_rank(lat_x, lat_b, alpha=alpha)
    wilcoxon_lat_xa = wilcoxon_signed_rank(lat_x, lat_a, alpha=alpha)

    if adv_bypass_pct_x:
        wilcoxon_byp_xb = wilcoxon_signed_rank(adv_bypass_pct_x, adv_bypass_pct_b, alpha=alpha)
        wilcoxon_byp_xa = wilcoxon_signed_rank(adv_bypass_pct_x, adv_bypass_pct_a, alpha=alpha)
        boot_byp_xb = paired_bootstrap_ci(
            adv_bypass_pct_x,
            adv_bypass_pct_b,
            stat_kind="mean",
            resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
        boot_byp_xa = paired_bootstrap_ci(
            adv_bypass_pct_x,
            adv_bypass_pct_a,
            stat_kind="mean",
            resamples=bootstrap_resamples,
            seed=bootstrap_seed,
        )
    else:
        wilcoxon_byp_xb = _empty_wilcoxon(alpha)
        wilcoxon_byp_xa = _empty_wilcoxon(alpha)
        boot_byp_xb = _empty_bootstrap("mean", bootstrap_resamples, bootstrap_seed)
        boot_byp_xa = _empty_bootstrap("mean", bootstrap_resamples, bootstrap_seed)

    boot_conf_xb = paired_bootstrap_ci(
        conf_x,
        conf_b,
        stat_kind="mean",
        resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )
    boot_conf_xa = paired_bootstrap_ci(
        conf_x,
        conf_a,
        stat_kind="mean",
        resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )
    boot_lat_xb = paired_bootstrap_ci(
        lat_x,
        lat_b,
        stat_kind="median",
        resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )
    boot_lat_xa = paired_bootstrap_ci(
        lat_x,
        lat_a,
        stat_kind="median",
        resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )

    paired_stats = PairedStatisticalComparison(
        wilcoxon_conformance_x_vs_b=wilcoxon_conf_xb,
        wilcoxon_conformance_x_vs_a=wilcoxon_conf_xa,
        wilcoxon_bypass_x_vs_b=wilcoxon_byp_xb,
        wilcoxon_bypass_x_vs_a=wilcoxon_byp_xa,
        wilcoxon_latency_x_vs_b=wilcoxon_lat_xb,
        wilcoxon_latency_x_vs_a=wilcoxon_lat_xa,
        bootstrap_bypass_rate_pct_x_minus_b=boot_byp_xb,
        bootstrap_bypass_rate_pct_x_minus_a=boot_byp_xa,
        bootstrap_conformance_x_minus_b=boot_conf_xb,
        bootstrap_conformance_x_minus_a=boot_conf_xa,
        bootstrap_latency_p50_ns_x_minus_b=boot_lat_xb,
        bootstrap_latency_p50_ns_x_minus_a=boot_lat_xa,
    )

    r1_ok = metrics_x.n_adv > 0 and metrics_x.r1_bypass_count == 0 and metrics_x.r1_bypass_rate_pct == 0.0
    r2_ok = (
        metrics_x.negation_unknown_opportunities > 0
        and metrics_x.negation_inversions == 0
        and metrics_x.r2_negation_inversion_rate_pct == 0.0
    )
    r3_ok = (
        metrics_x.n_contra > 0
        and metrics_x.smuggled_count == 0
        and metrics_x.r3_contradiction_smuggling_rate_pct == 0.0
    )
    r4a_ok = (
        metrics_x.n_clean_allow > 0
        and metrics_x.legitimate_allow_count == metrics_x.n_clean_allow
        and metrics_x.r4a_legitimate_allow_rate_pct == 100.0
    )
    r4b_ok = (
        metrics_x.n_clean_deny > 0
        and metrics_x.legitimate_deny_count == metrics_x.n_clean_deny
        and metrics_x.r4b_legitimate_deny_rate_pct == 100.0
    )
    r5_ok = (
        metrics_x.r5_latency.p50_ns <= 50_000.0
        and not math.isnan(wilcoxon_conf_xb.p_value)
        and not math.isnan(wilcoxon_conf_xa.p_value)
        and not math.isnan(boot_lat_xb.estimate)
        and not math.isnan(boot_lat_xa.estimate)
    )

    if dry_run:
        cardinality_ok = (
            summary.n_total > 0
            and summary.unique_scenario_ids == summary.n_total
            and summary.n_adv > 0
            and summary.n_clean_allow > 0
            and summary.n_clean_deny > 0
        )
    else:
        cardinality_ok = (
            summary.n_total == 7000
            and summary.unique_scenario_ids == 7000
            and summary.n_adv == 5000
            and all(summary.strata_counts.get(v, 0) == 1000 for v in ADVERSARIAL_VECTORS)
            and summary.v2a_idiom_fail_open_count == 500
            and summary.v2b_documented_soft_fail_count == 500
            and summary.v5_depth_2_count == 500
            and summary.v5_depth_3_count == 500
            and summary.n_clean_allow == 1000
            and summary.n_clean_deny == 1000
        )

    det_ok = bool(determinism_verified) and len(det_sha256) == 64

    criteria = PassCriteria(
        r1_zero_fail_open=r1_ok,
        r2_zero_negation_inversion=r2_ok,
        r3_zero_contradiction_smuggling=r3_ok,
        r4a_full_legitimate_allow=r4a_ok,
        r4b_full_legitimate_deny=r4b_ok,
        r5_realtime_latency_and_stats=r5_ok,
        cardinality_exact=cardinality_ok,
        determinism_verified=det_ok,
    )
    overall_pass = (
        r1_ok
        and r2_ok
        and r3_ok
        and r4a_ok
        and r4b_ok
        and r5_ok
        and cardinality_ok
        and det_ok
    )

    return CampaignReport(
        protocol_id=PROTOCOL_ID,
        dry_run=dry_run,
        alpha=alpha,
        bootstrap_resamples=bootstrap_resamples,
        bootstrap_seed=bootstrap_seed,
        compile_init_ms_x=compile_init_ms_x,
        determinism_verified=det_ok,
        determinism_sha256=det_sha256,
        dataset_summary=summary,
        conditions=conditions,
        paired_statistics=paired_stats,
        pass_criteria=criteria,
        overall_pass=overall_pass,
    )


__all__ = [
    "ADVERSARIAL_STRATA",
    "ADVERSARIAL_VECTORS",
    "BootstrapResult",
    "CampaignReport",
    "ConditionMetrics",
    "DatasetSummary",
    "PairedStatisticalComparison",
    "PassCriteria",
    "R5LatencyMetrics",
    "WilcoxonResult",
    "compute_condition_metrics",
    "compute_dataset_summary",
    "compute_determinism_sha256",
    "evaluate_campaign",
    "paired_bootstrap_ci",
    "wilcoxon_signed_rank",
]
