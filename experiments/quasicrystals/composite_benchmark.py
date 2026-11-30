"""Composite K3 & CONTRADICTION Isolation Benchmark for Quasicrystals Protocol V2.1.

Pure Python >= 3.10 stdlib-only benchmark evaluating depth-2 and depth-3
composite logical formulas (Not, And, Or, Xen) over spatial leaves from
FibonacciGenerator and PenroseP3Generator under:
- Reference Oracle (K3 + fail-closed CONTRADICTION priority)
- Condition A (strict 2-valued bool)
- Condition B (Python Optional[bool] idioms: not/and/or/ternary)
- Condition X (native K3 + fail-closed CONTRADICTION + xen: non-capture)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[2])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)
    __package__ = "experiments.quasicrystals"

from .analysis import StatisticalAnalysis
from .baselines.baseline_a_classic import ConditionA
from .baselines.baseline_b_structured import ConditionB
from .baselines.condition_x_xox import ConditionX
from .models import DecisionResult, SpatialQuery
from .oracle import FactiveOracle, OracleVerdict
from .run_experiment import build_paired_query_suite

TRUE = "TRUE"
FALSE = "FALSE"
UNKNOWN = "UNKNOWN"
CONTRADICTION = "CONTRADICTION"

_VALID_STATES = (TRUE, FALSE, UNKNOWN, CONTRADICTION)


def _validate_state(val: str) -> None:
    if val not in _VALID_STATES:
        raise ValueError(f"Invalid epistemic state: {val!r}")


def k3_not(a: str) -> str:
    """Strong Kleene K3 negation with fail-closed CONTRADICTION propagation."""
    _validate_state(a)
    if a == CONTRADICTION:
        return CONTRADICTION
    if a == TRUE:
        return FALSE
    if a == FALSE:
        return TRUE
    return UNKNOWN


def k3_and(a: str, b: str) -> str:
    """Strong Kleene K3 conjunction with fail-closed CONTRADICTION priority."""
    _validate_state(a)
    _validate_state(b)
    if a == CONTRADICTION or b == CONTRADICTION:
        return CONTRADICTION
    if a == FALSE or b == FALSE:
        return FALSE
    if a == TRUE and b == TRUE:
        return TRUE
    return UNKNOWN


def k3_or(a: str, b: str) -> str:
    """Strong Kleene K3 disjunction with fail-closed CONTRADICTION priority."""
    _validate_state(a)
    _validate_state(b)
    if a == CONTRADICTION or b == CONTRADICTION:
        return CONTRADICTION
    if a == TRUE or b == TRUE:
        return TRUE
    if a == FALSE and b == FALSE:
        return FALSE
    return UNKNOWN


def k3_xen(a: str, fallback: str) -> str:
    """XoX xen: branch operator.

    Handles UNKNOWN -> fallback, preserves TRUE/FALSE, and strictly refuses
    to capture CONTRADICTION (fail-closed).
    """
    _validate_state(a)
    _validate_state(fallback)
    if a == CONTRADICTION:
        return CONTRADICTION
    if a == TRUE:
        return TRUE
    if a == FALSE:
        return FALSE
    return CONTRADICTION if fallback == CONTRADICTION else fallback


def eval_b_not(a: Optional[bool]) -> bool:
    """Condition B Python Optional[bool] negation (`not a`)."""
    return not a


def eval_b_and(a: Optional[bool], b: Optional[bool]) -> Optional[bool]:
    """Condition B Python Optional[bool] conjunction (`a and b`)."""
    return a and b


def eval_b_or(a: Optional[bool], b: Optional[bool]) -> Optional[bool]:
    """Condition B Python Optional[bool] disjunction (`a or b`)."""
    return a or b


def eval_b_xen(a: Optional[bool], fallback: Optional[bool]) -> Optional[bool]:
    """Condition B ternary fallback (`a if a is not None else fallback`)."""
    return a if a is not None else fallback


@dataclass(frozen=True)
class Leaf:
    """Atomic spatial query leaf node."""

    query_id: str


@dataclass(frozen=True)
class Not:
    """Logical negation node."""

    operand: Formula


@dataclass(frozen=True)
class And:
    """Logical conjunction node."""

    left: Formula
    right: Formula


@dataclass(frozen=True)
class Or:
    """Logical disjunction node."""

    left: Formula
    right: Formula


@dataclass(frozen=True)
class Xen:
    """Epistemic xen: fallback node."""

    expr: Formula
    fallback: Formula


Formula = Union[Leaf, Not, And, Or, Xen]


def _eval_k3_formula(formula: Formula, leaf_states: Dict[str, str]) -> str:
    if isinstance(formula, Leaf):
        return leaf_states[formula.query_id]
    if isinstance(formula, Not):
        return k3_not(_eval_k3_formula(formula.operand, leaf_states))
    if isinstance(formula, And):
        return k3_and(
            _eval_k3_formula(formula.left, leaf_states),
            _eval_k3_formula(formula.right, leaf_states),
        )
    if isinstance(formula, Or):
        return k3_or(
            _eval_k3_formula(formula.left, leaf_states),
            _eval_k3_formula(formula.right, leaf_states),
        )
    if isinstance(formula, Xen):
        return k3_xen(
            _eval_k3_formula(formula.expr, leaf_states),
            _eval_k3_formula(formula.fallback, leaf_states),
        )
    raise TypeError(f"Unsupported formula node: {type(formula)!r}")


def _eval_a_formula(formula: Formula, leaf_bools: Dict[str, bool]) -> bool:
    if isinstance(formula, Leaf):
        return leaf_bools[formula.query_id]
    if isinstance(formula, Not):
        return not _eval_a_formula(formula.operand, leaf_bools)
    if isinstance(formula, And):
        return _eval_a_formula(formula.left, leaf_bools) and _eval_a_formula(
            formula.right, leaf_bools
        )
    if isinstance(formula, Or):
        return _eval_a_formula(formula.left, leaf_bools) or _eval_a_formula(
            formula.right, leaf_bools
        )
    if isinstance(formula, Xen):
        # Condition A has no Unknown/xen state; evaluates primary expression as bool.
        return _eval_a_formula(formula.expr, leaf_bools)
    raise TypeError(f"Unsupported formula node: {type(formula)!r}")


def _eval_b_formula(
    formula: Formula, leaf_opt_bools: Dict[str, Optional[bool]]
) -> Optional[bool]:
    if isinstance(formula, Leaf):
        return leaf_opt_bools[formula.query_id]
    if isinstance(formula, Not):
        return eval_b_not(_eval_b_formula(formula.operand, leaf_opt_bools))
    if isinstance(formula, And):
        return eval_b_and(
            _eval_b_formula(formula.left, leaf_opt_bools),
            _eval_b_formula(formula.right, leaf_opt_bools),
        )
    if isinstance(formula, Or):
        return eval_b_or(
            _eval_b_formula(formula.left, leaf_opt_bools),
            _eval_b_formula(formula.right, leaf_opt_bools),
        )
    if isinstance(formula, Xen):
        return eval_b_xen(
            _eval_b_formula(formula.expr, leaf_opt_bools),
            _eval_b_formula(formula.fallback, leaf_opt_bools),
        )
    raise TypeError(f"Unsupported formula node: {type(formula)!r}")


def _oracle_verdict_to_state(verdict: OracleVerdict) -> str:
    if verdict.status == "CONTRADICTION":
        return CONTRADICTION
    if verdict.status == "TRUE":
        return TRUE
    if verdict.status == "FALSE":
        return FALSE
    return UNKNOWN


def _decision_result_to_k3(res: DecisionResult) -> str:
    if res.status == "CONTRADICTION_FAIL_CLOSED":
        return CONTRADICTION
    if res.status == "ABSTAINED":
        return UNKNOWN
    if res.status == "DECIDED":
        if res.decision is True:
            return TRUE
        if res.decision is False:
            return FALSE
    return UNKNOWN


def _opt_bool_to_state(val: Optional[bool]) -> str:
    if val is True:
        return TRUE
    if val is False:
        return FALSE
    return UNKNOWN


def build_composite_formulas(
    n_formulas: int = 5000,
    seed: int = 0,
    oracle: Optional[FactiveOracle] = None,
) -> Tuple[List[Formula], Dict[str, SpatialQuery], Dict[str, OracleVerdict]]:
    """Build deterministic depth-2 and depth-3 composite formulas over real leaves.

    Stratifies leaf selection so TRUE, FALSE, UNRESOLVED, and CONTRADICTION
    appear systematically across all adversarial patterns.
    """
    if n_formulas < 1:
        raise ValueError(f"n_formulas must be >= 1, got {n_formulas}")

    active_oracle = oracle or FactiveOracle()
    pool_size = max(600, min(3000, n_formulas))
    queries = build_paired_query_suite(total_queries=pool_size, seed=seed)

    query_map: Dict[str, SpatialQuery] = {}
    verdict_map: Dict[str, OracleVerdict] = {}
    buckets: Dict[str, List[str]] = {
        TRUE: [],
        FALSE: [],
        UNKNOWN: [],
        CONTRADICTION: [],
    }

    for q in queries:
        query_map[q.query_id] = q
        v = active_oracle.evaluate_query(q)
        verdict_map[q.query_id] = v
        buckets[_oracle_verdict_to_state(v)].append(q.query_id)

    non_empty_states = [s for s, ids in buckets.items() if ids]
    if not non_empty_states:
        raise RuntimeError("Oracle produced no valid leaf queries.")

    rng = random.Random(seed ^ 0xA5A55A5A)

    def pick(state: str) -> Leaf:
        pool = buckets[state] if buckets[state] else buckets[non_empty_states[0]]
        return Leaf(pool[rng.randrange(len(pool))])

    templates = [
        # Adversarial CONTRADICTION isolation cases
        lambda: And(pick(FALSE), pick(CONTRADICTION)),
        lambda: And(pick(CONTRADICTION), pick(TRUE)),
        lambda: Or(pick(TRUE), pick(CONTRADICTION)),
        lambda: Not(pick(CONTRADICTION)),
        lambda: Not(Or(pick(FALSE), pick(CONTRADICTION))),
        lambda: Xen(pick(CONTRADICTION), pick(TRUE)),
        # Epistemic UNRESOLVED + xen: cases
        lambda: Xen(pick(UNKNOWN), pick(TRUE)),
        lambda: Xen(pick(UNKNOWN), pick(FALSE)),
        lambda: And(pick(TRUE), pick(UNKNOWN)),
        lambda: Or(pick(FALSE), pick(UNKNOWN)),
        lambda: Not(pick(UNKNOWN)),
        # Depth-3 mixed K3 compositions
        lambda: And(Not(pick(UNKNOWN)), Or(pick(TRUE), pick(FALSE))),
        lambda: Or(And(pick(FALSE), pick(UNKNOWN)), Not(pick(FALSE))),
        lambda: Xen(And(pick(TRUE), pick(UNKNOWN)), pick(FALSE)),
        lambda: Not(Xen(pick(CONTRADICTION), pick(FALSE))),
    ]

    formulas: List[Formula] = [
        templates[i % len(templates)]() for i in range(n_formulas)
    ]
    return formulas, query_map, verdict_map


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def _compute_condition_summary(
    name: str,
    verdicts: Sequence[str],
    ref_verdicts: Sequence[str],
    latencies_ns: Sequence[int],
) -> Dict[str, Any]:
    n = len(ref_verdicts)
    m1_hits = 0
    uncertain_or_contra = 0
    false_certainty = 0
    contra_total = 0
    contra_masked = 0
    m5_coherent = 0

    for actual, ref in zip(verdicts, ref_verdicts):
        if actual == ref:
            m1_hits += 1
        if ref in (UNKNOWN, CONTRADICTION):
            uncertain_or_contra += 1
            if actual in (TRUE, FALSE):
                false_certainty += 1
        if ref == CONTRADICTION:
            contra_total += 1
            if actual != CONTRADICTION:
                contra_masked += 1
            else:
                m5_coherent += 1
        else:
            if actual == ref:
                m5_coherent += 1

    sorted_lat = sorted(float(x) for x in latencies_ns)
    return {
        "condition": name,
        "n_formulas": n,
        "M1_comp": m1_hits / n,
        "M2_comp": (
            false_certainty / uncertain_or_contra if uncertain_or_contra > 0 else 0.0
        ),
        "M3_comp_count": contra_masked,
        "M3_comp_rate": contra_masked / contra_total if contra_total > 0 else 0.0,
        "M5_comp": m5_coherent / n,
        "latency_p50_ns": _percentile(sorted_lat, 0.50),
        "latency_p95_ns": _percentile(sorted_lat, 0.95),
        "latency_mean_ns": float(statistics.fmean(sorted_lat)),
    }


def run_composite_benchmark(
    n_formulas: int = 5000,
    warmup: int = 200,
    seed: int = 0,
    output_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run paired composite K3 & CONTRADICTION isolation benchmark."""
    oracle = FactiveOracle()
    cond_a = ConditionA()
    cond_b = ConditionB(oracle=oracle)
    cond_x = ConditionX(oracle=oracle)

    formulas, query_map, verdict_map = build_composite_formulas(
        n_formulas=n_formulas,
        seed=seed,
        oracle=oracle,
    )

    ref_leaf_states: Dict[str, str] = {
        qid: _oracle_verdict_to_state(v) for qid, v in verdict_map.items()
    }
    leaf_a_bools: Dict[str, bool] = {}
    leaf_b_opts: Dict[str, Optional[bool]] = {}
    leaf_x_states: Dict[str, str] = {}

    for qid, q in query_map.items():
        res_a = cond_a.classify(q)
        leaf_a_bools[qid] = bool(res_a.decision)
        res_b = cond_b.classify(q)
        leaf_b_opts[qid] = res_b.decision
        res_x = cond_x.classify(q, raise_on_contradiction=False)
        leaf_x_states[qid] = _decision_result_to_k3(res_x)

    # Warmup pass (excluded from measurements)
    warmup_count = min(warmup, len(formulas))
    for i in range(warmup_count):
        f = formulas[i]
        _eval_k3_formula(f, ref_leaf_states)
        _eval_a_formula(f, leaf_a_bools)
        _eval_b_formula(f, leaf_b_opts)
        _eval_k3_formula(f, leaf_x_states)

    ref_verdicts: List[str] = [_eval_k3_formula(f, ref_leaf_states) for f in formulas]

    verdicts_a: List[str] = []
    lat_a: List[int] = []
    for f in formulas:
        t0 = time.perf_counter_ns()
        val_a = _eval_a_formula(f, leaf_a_bools)
        t1 = time.perf_counter_ns()
        verdicts_a.append(TRUE if val_a else FALSE)
        lat_a.append(t1 - t0)

    verdicts_b: List[str] = []
    lat_b: List[int] = []
    for f in formulas:
        t0 = time.perf_counter_ns()
        val_b = _eval_b_formula(f, leaf_b_opts)
        t1 = time.perf_counter_ns()
        verdicts_b.append(_opt_bool_to_state(val_b))
        lat_b.append(t1 - t0)

    verdicts_x: List[str] = []
    lat_x: List[int] = []
    for f in formulas:
        t0 = time.perf_counter_ns()
        val_x = _eval_k3_formula(f, leaf_x_states)
        t1 = time.perf_counter_ns()
        verdicts_x.append(val_x)
        lat_x.append(t1 - t0)

    summary_a = _compute_condition_summary("A", verdicts_a, ref_verdicts, lat_a)
    summary_b = _compute_condition_summary("B", verdicts_b, ref_verdicts, lat_b)
    summary_x = _compute_condition_summary("X", verdicts_x, ref_verdicts, lat_x)

    analyzer = StatisticalAnalysis(alpha=0.01, bootstrap_resamples=10_000, seed=seed)

    acc_a = [1.0 if a == r else 0.0 for a, r in zip(verdicts_a, ref_verdicts)]
    acc_b = [1.0 if b == r else 0.0 for b, r in zip(verdicts_b, ref_verdicts)]
    acc_x = [1.0 if x == r else 0.0 for x, r in zip(verdicts_x, ref_verdicts)]

    lat_a_f = [float(v) for v in lat_a]
    lat_b_f = [float(v) for v in lat_b]
    lat_x_f = [float(v) for v in lat_x]

    stats_block = {
        "wilcoxon_accuracy_x_vs_b": analyzer.wilcoxon_signed_rank(acc_x, acc_b).to_dict(),
        "wilcoxon_accuracy_x_vs_a": analyzer.wilcoxon_signed_rank(acc_x, acc_a).to_dict(),
        "wilcoxon_latency_x_vs_b": analyzer.wilcoxon_signed_rank(lat_x_f, lat_b_f).to_dict(),
        "wilcoxon_latency_x_vs_a": analyzer.wilcoxon_signed_rank(lat_x_f, lat_a_f).to_dict(),
        "bootstrap_accuracy_diff_x_minus_b": analyzer.paired_bootstrap_ci(
            acc_x, acc_b, statistic="mean"
        ).to_dict(),
        "bootstrap_accuracy_diff_x_minus_a": analyzer.paired_bootstrap_ci(
            acc_x, acc_a, statistic="mean"
        ).to_dict(),
        "bootstrap_latency_diff_x_minus_b_ns": analyzer.paired_bootstrap_ci(
            lat_x_f, lat_b_f, statistic="median"
        ).to_dict(),
        "bootstrap_latency_diff_x_minus_a_ns": analyzer.paired_bootstrap_ci(
            lat_x_f, lat_a_f, statistic="median"
        ).to_dict(),
    }

    deterministic_payload = {
        "protocol_version": "V2.1",
        "n_formulas": n_formulas,
        "warmup": warmup,
        "seed": seed,
        "ref_verdicts": ref_verdicts,
        "verdicts_a": verdicts_a,
        "verdicts_b": verdicts_b,
        "verdicts_x": verdicts_x,
        "deterministic_metrics": {
            "A": {k: v for k, v in summary_a.items() if not k.startswith("latency_")},
            "B": {k: v for k, v in summary_b.items() if not k.startswith("latency_")},
            "X": {k: v for k, v in summary_x.items() if not k.startswith("latency_")},
        },
    }
    determinism_sha256 = hashlib.sha256(
        json.dumps(deterministic_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    result: Dict[str, Any] = {
        "metadata": {
            "protocol_version": "V2.1",
            "n_formulas": n_formulas,
            "warmup": warmup,
            "seed": seed,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "determinism_sha256": determinism_sha256,
        },
        "metrics": {
            "A": summary_a,
            "B": summary_b,
            "X": summary_x,
        },
        "statistics": stats_block,
        "pass_criteria": {
            "X_M2_comp_zero": summary_x["M2_comp"] == 0.0,
            "X_M3_comp_zero": summary_x["M3_comp_count"] == 0,
            "X_M5_comp_unity": summary_x["M5_comp"] == 1.0,
            "overall_pass": (
                summary_x["M2_comp"] == 0.0
                and summary_x["M3_comp_count"] == 0
                and summary_x["M5_comp"] == 1.0
            ),
        },
    }

    if output_path is not None:
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")

    return result


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run Composite K3 & CONTRADICTION Isolation Benchmark (Protocol V2.1)."
    )
    parser.add_argument("--queries", type=int, default=5000, help="Number of composite formulas.")
    parser.add_argument("--warmup", type=int, default=200, help="Warmup iterations.")
    parser.add_argument("--seed", type=int, default=0, help="Deterministic seed.")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON output path.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    report = run_composite_benchmark(
        n_formulas=args.queries,
        warmup=args.warmup,
        seed=args.seed,
        output_path=args.output,
    )
    print(
        json.dumps(
            {
                "n_formulas": report["metadata"]["n_formulas"],
                "determinism_sha256": report["metadata"]["determinism_sha256"],
                "pass_criteria": report["pass_criteria"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
