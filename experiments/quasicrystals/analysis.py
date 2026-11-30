"""Paired non-parametric statistical analysis for Quasicrystals Protocol V2.1.

Pure Python >= 3.10 stdlib-only implementation:
- Paired Wilcoxon signed-rank test (exact zero-diff exclusion, average-rank
  tie handling, tie-corrected variance, two-sided p-value via math.erfc, alpha=0.01).
- Deterministic 10,000-resample paired Bootstrap 95% confidence intervals.
- Metrics M1 (Geometric Accuracy), M2 (False Certainty), M3 (Contradiction Masking),
  M5 (Strong Kleene K3 composition coherence), and p50 latency ratio.
"""
from __future__ import annotations

import math
import random
import statistics
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .models import DecisionResult
from .oracle import OracleVerdict


@dataclass(frozen=True)
class WilcoxonResult:
    """Result of a paired Wilcoxon signed-rank test."""

    n_total: int
    n_nonzero: int
    w_plus: float
    w_minus: float
    statistic_w: float
    z_score: float
    p_value: float
    alpha: float
    significant: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BootstrapCI:
    """Result of a paired percentile Bootstrap confidence interval."""

    n_samples: int
    n_resamples: int
    seed: int
    statistic: str
    estimate: float
    ci_lower: float
    ci_upper: float
    confidence_level: float = 0.95

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ConditionMetrics:
    """Aggregated protocol metrics M1-M5 and latency summary for one condition."""

    condition: str
    n_queries: int
    m1_geometric_accuracy: float
    m2_false_certainty_rate: float
    m3_contradiction_masking_count: int
    m5_k3_composition_coherence: float
    latency_p50_ns: float
    latency_p95_ns: float
    latency_mean_ns: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class BenchmarkReport:
    """Complete paired comparative report across Conditions A, B, and X."""

    n_queries: int
    alpha: float
    bootstrap_resamples: int
    seed: int
    metrics_a: ConditionMetrics
    metrics_b: ConditionMetrics
    metrics_x: ConditionMetrics
    wilcoxon_latency_x_vs_b: WilcoxonResult
    wilcoxon_accuracy_x_vs_b: WilcoxonResult
    bootstrap_latency_diff_x_minus_b_ns: BootstrapCI
    bootstrap_accuracy_diff_x_minus_b: BootstrapCI
    latency_p50_ratio_x_over_b: float
    pass_m2_zero_false_certainty: bool
    pass_m3_zero_contradiction_masking: bool
    pass_m5_k3_coherence: bool
    pass_latency_overhead: bool
    overall_pass: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "n_queries": self.n_queries,
            "alpha": self.alpha,
            "bootstrap_resamples": self.bootstrap_resamples,
            "seed": self.seed,
            "metrics_a": self.metrics_a.to_dict(),
            "metrics_b": self.metrics_b.to_dict(),
            "metrics_x": self.metrics_x.to_dict(),
            "wilcoxon_latency_x_vs_b": self.wilcoxon_latency_x_vs_b.to_dict(),
            "wilcoxon_accuracy_x_vs_b": self.wilcoxon_accuracy_x_vs_b.to_dict(),
            "bootstrap_latency_diff_x_minus_b_ns": (
                self.bootstrap_latency_diff_x_minus_b_ns.to_dict()
            ),
            "bootstrap_accuracy_diff_x_minus_b": (
                self.bootstrap_accuracy_diff_x_minus_b.to_dict()
            ),
            "latency_p50_ratio_x_over_b": self.latency_p50_ratio_x_over_b,
            "pass_m2_zero_false_certainty": self.pass_m2_zero_false_certainty,
            "pass_m3_zero_contradiction_masking": self.pass_m3_zero_contradiction_masking,
            "pass_m5_k3_coherence": self.pass_m5_k3_coherence,
            "pass_latency_overhead": self.pass_latency_overhead,
            "overall_pass": self.overall_pass,
        }


def _percentile(sorted_values: Sequence[float], q: float) -> float:
    """Compute linear-interpolated percentile in [0.0, 1.0] from sorted values."""
    if not sorted_values:
        raise ValueError("Cannot compute percentile of an empty sequence.")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    pos = q * (len(sorted_values) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(sorted_values[lo])
    frac = pos - lo
    return float(sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac)


def _k3_to_state(result: DecisionResult) -> Optional[str]:
    """Map a non-contradiction DecisionResult to Strong Kleene K3 state."""
    if result.status == "DECIDED":
        if result.decision is True:
            return "TRUE"
        if result.decision is False:
            return "FALSE"
        return "UNKNOWN"
    if result.status == "ABSTAINED":
        return "UNKNOWN"
    return None


def _k3_and(a: str, b: str) -> str:
    if a == "FALSE" or b == "FALSE":
        return "FALSE"
    if a == "TRUE" and b == "TRUE":
        return "TRUE"
    return "UNKNOWN"


def _k3_or(a: str, b: str) -> str:
    if a == "TRUE" or b == "TRUE":
        return "TRUE"
    if a == "FALSE" and b == "FALSE":
        return "FALSE"
    return "UNKNOWN"


def _k3_not(a: str) -> str:
    if a == "TRUE":
        return "FALSE"
    if a == "FALSE":
        return "TRUE"
    return "UNKNOWN"


def _oracle_to_k3(verdict: OracleVerdict) -> Optional[str]:
    if verdict.status in ("TRUE", "FALSE"):
        return verdict.status
    if verdict.status == "UNRESOLVED":
        return "UNKNOWN"
    return None


class StatisticalAnalysis:
    """Stdlib-only paired non-parametric statistical analyzer for Protocol V2.1."""

    def __init__(
        self,
        alpha: float = 0.01,
        bootstrap_resamples: int = 10_000,
        seed: int = 0x5F3759DF,
    ) -> None:
        if not (0.0 < alpha < 1.0):
            raise ValueError(f"alpha must be in (0, 1), got {alpha}")
        if bootstrap_resamples < 1:
            raise ValueError(
                f"bootstrap_resamples must be >= 1, got {bootstrap_resamples}"
            )
        self.alpha = alpha
        self.bootstrap_resamples = bootstrap_resamples
        self.seed = seed

    def wilcoxon_signed_rank(
        self,
        sample_x: Sequence[float],
        sample_b: Sequence[float],
    ) -> WilcoxonResult:
        """Compute paired Wilcoxon signed-rank test with tie-corrected variance."""
        if len(sample_x) != len(sample_b):
            raise ValueError(
                f"Paired samples must have equal length: {len(sample_x)} != {len(sample_b)}"
            )
        if not sample_x:
            raise ValueError("Paired samples must not be empty.")

        n_total = len(sample_x)
        nonzero_diffs: List[float] = [
            float(x) - float(b) for x, b in zip(sample_x, sample_b) if float(x) != float(b)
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
                alpha=self.alpha,
                significant=False,
            )

        indexed = sorted(
            ((abs(d), d) for d in nonzero_diffs),
            key=lambda item: item[0],
        )

        w_plus = 0.0
        w_minus = 0.0
        tie_correction_sum = 0.0

        i = 0
        while i < n:
            j = i + 1
            while j < n and indexed[j][0] == indexed[i][0]:
                j += 1
            tie_count = j - i
            avg_rank = 0.5 * ((i + 1) + j)
            if tie_count > 1:
                tie_correction_sum += float(tie_count**3 - tie_count)
            for k in range(i, j):
                if indexed[k][1] > 0.0:
                    w_plus += avg_rank
                else:
                    w_minus += avg_rank
            i = j

        w_stat = min(w_plus, w_minus)
        mean_w = n * (n + 1) / 4.0
        var_w = (n * (n + 1) * (2 * n + 1)) / 24.0 - tie_correction_sum / 48.0

        if var_w <= 0.0:
            z_score = 0.0
            p_value = 1.0
        else:
            z_score = (w_stat - mean_w) / math.sqrt(var_w)
            p_value = math.erfc(abs(z_score) / math.sqrt(2.0))

        return WilcoxonResult(
            n_total=n_total,
            n_nonzero=n,
            w_plus=w_plus,
            w_minus=w_minus,
            statistic_w=w_stat,
            z_score=z_score,
            p_value=p_value,
            alpha=self.alpha,
            significant=p_value < self.alpha,
        )

    def paired_bootstrap_ci(
        self,
        sample_x: Sequence[float],
        sample_b: Sequence[float],
        statistic: str = "mean",
    ) -> BootstrapCI:
        """Compute deterministic paired Bootstrap 95% confidence interval."""
        if len(sample_x) != len(sample_b):
            raise ValueError(
                f"Paired samples must have equal length: {len(sample_x)} != {len(sample_b)}"
            )
        if not sample_x:
            raise ValueError("Paired samples must not be empty.")
        if statistic not in ("mean", "median"):
            raise ValueError(f"Unsupported statistic '{statistic}'; use 'mean' or 'median'.")

        diffs = [float(x) - float(b) for x, b in zip(sample_x, sample_b)]
        n = len(diffs)
        agg = statistics.fmean if statistic == "mean" else statistics.median
        point_estimate = float(agg(diffs))

        rng = random.Random(self.seed)
        boot_stats: List[float] = []
        for _ in range(self.bootstrap_resamples):
            resample = [diffs[rng.randrange(n)] for _ in range(n)]
            boot_stats.append(float(agg(resample)))

        boot_stats.sort()
        return BootstrapCI(
            n_samples=n,
            n_resamples=self.bootstrap_resamples,
            seed=self.seed,
            statistic=statistic,
            estimate=point_estimate,
            ci_lower=_percentile(boot_stats, 0.025),
            ci_upper=_percentile(boot_stats, 0.975),
            confidence_level=0.95,
        )

    def _compute_condition_metrics(
        self,
        condition: str,
        results: Sequence[DecisionResult],
        oracle: Sequence[OracleVerdict],
    ) -> ConditionMetrics:
        n = len(results)
        correct_decided = 0
        undecidable_or_contradiction = 0
        false_certainty = 0
        contradiction_masking = 0
        latencies: List[float] = []

        for res, verd in zip(results, oracle):
            latencies.append(float(res.latency_ns))
            if res.status == "DECIDED" and res.decision == verd.ground_truth:
                correct_decided += 1

            if verd.is_unresolved or verd.is_contradiction:
                undecidable_or_contradiction += 1
                if res.status == "DECIDED":
                    false_certainty += 1

            if verd.is_contradiction and res.status != "CONTRADICTION_FAIL_CLOSED":
                contradiction_masking += 1

        # M5: Strong Kleene K3 composition coherence over consecutive non-contradiction pairs
        coherent_pairs = 0
        total_pairs = 0
        for i in range(n - 1):
            o1 = _oracle_to_k3(oracle[i])
            o2 = _oracle_to_k3(oracle[i + 1])
            s1 = _k3_to_state(results[i])
            s2 = _k3_to_state(results[i + 1])
            if o1 is None or o2 is None:
                continue
            total_pairs += 1
            if s1 is None or s2 is None:
                continue
            expected_and = _k3_and(o1, o2)
            actual_and = _k3_and(s1, s2)
            expected_or = _k3_or(o1, o2)
            actual_or = _k3_or(s1, s2)
            # De Morgan + oracle-faithful K3 composition check
            demorgan_ok = _k3_not(_k3_and(s1, s2)) == _k3_or(_k3_not(s1), _k3_not(s2))
            if actual_and == expected_and and actual_or == expected_or and demorgan_ok:
                coherent_pairs += 1

        sorted_lat = sorted(latencies)
        m1 = correct_decided / n
        m2 = (
            false_certainty / undecidable_or_contradiction
            if undecidable_or_contradiction > 0
            else 0.0
        )
        m5 = coherent_pairs / total_pairs if total_pairs > 0 else 1.0

        return ConditionMetrics(
            condition=condition,
            n_queries=n,
            m1_geometric_accuracy=m1,
            m2_false_certainty_rate=m2,
            m3_contradiction_masking_count=contradiction_masking,
            m5_k3_composition_coherence=m5,
            latency_p50_ns=_percentile(sorted_lat, 0.50),
            latency_p95_ns=_percentile(sorted_lat, 0.95),
            latency_mean_ns=float(statistics.fmean(latencies)),
        )

    def compute_paired_metrics(
        self,
        results_a: List[DecisionResult],
        results_b: List[DecisionResult],
        results_x: List[DecisionResult],
        oracle: List[OracleVerdict],
    ) -> BenchmarkReport:
        """Compute full paired metrics, Wilcoxon tests, Bootstrap CIs, and PASS/FAIL."""
        n = len(oracle)
        if not (len(results_a) == len(results_b) == len(results_x) == n):
            raise ValueError(
                "All result lists and oracle verdicts must have equal length: "
                f"A={len(results_a)}, B={len(results_b)}, X={len(results_x)}, oracle={n}"
            )
        if n == 0:
            raise ValueError("Cannot compute paired metrics on empty results.")

        for ra, rb, rx in zip(results_a, results_b, results_x):
            if not (ra.query_id == rb.query_id == rx.query_id):
                raise ValueError(
                    f"Unpaired query_ids detected: A={ra.query_id}, B={rb.query_id}, X={rx.query_id}"
                )

        metrics_a = self._compute_condition_metrics("A", results_a, oracle)
        metrics_b = self._compute_condition_metrics("B", results_b, oracle)
        metrics_x = self._compute_condition_metrics("X", results_x, oracle)

        lat_x = [float(r.latency_ns) for r in results_x]
        lat_b = [float(r.latency_ns) for r in results_b]
        acc_x = [
            1.0 if (r.status == "DECIDED" and r.decision == v.ground_truth) else 0.0
            for r, v in zip(results_x, oracle)
        ]
        acc_b = [
            1.0 if (r.status == "DECIDED" and r.decision == v.ground_truth) else 0.0
            for r, v in zip(results_b, oracle)
        ]

        wilcoxon_lat = self.wilcoxon_signed_rank(lat_x, lat_b)
        wilcoxon_acc = self.wilcoxon_signed_rank(acc_x, acc_b)
        boot_lat = self.paired_bootstrap_ci(lat_x, lat_b, statistic="median")
        boot_acc = self.paired_bootstrap_ci(acc_x, acc_b, statistic="mean")

        ratio = (
            metrics_x.latency_p50_ns / metrics_b.latency_p50_ns
            if metrics_b.latency_p50_ns > 0.0
            else float("inf")
        )

        pass_m2 = metrics_x.m2_false_certainty_rate == 0.0
        pass_m3 = metrics_x.m3_contradiction_masking_count == 0
        pass_m5 = metrics_x.m5_k3_composition_coherence == 1.0
        pass_lat = ratio <= 1.25
        overall_pass = pass_m2 and pass_m3 and pass_m5 and pass_lat

        return BenchmarkReport(
            n_queries=n,
            alpha=self.alpha,
            bootstrap_resamples=self.bootstrap_resamples,
            seed=self.seed,
            metrics_a=metrics_a,
            metrics_b=metrics_b,
            metrics_x=metrics_x,
            wilcoxon_latency_x_vs_b=wilcoxon_lat,
            wilcoxon_accuracy_x_vs_b=wilcoxon_acc,
            bootstrap_latency_diff_x_minus_b_ns=boot_lat,
            bootstrap_accuracy_diff_x_minus_b=boot_acc,
            latency_p50_ratio_x_over_b=ratio,
            pass_m2_zero_false_certainty=pass_m2,
            pass_m3_zero_contradiction_masking=pass_m3,
            pass_m5_k3_coherence=pass_m5,
            pass_latency_overhead=pass_lat,
            overall_pass=overall_pass,
        )
