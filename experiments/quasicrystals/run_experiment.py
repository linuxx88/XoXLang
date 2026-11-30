"""Comparative experiment harness for XoXLang Quasicrystals (Protocol V2.1).

Executes paired Conditions A, B, and X over identical deterministic 1D Fibonacci
and 2D Penrose P3 spatial queries, capturing per-query latency (ns), tracemalloc
memory overhead, and paired non-parametric statistical analysis via analysis.py.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import random
import sys
import tracemalloc
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

if __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parents[2])
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)
    __package__ = "experiments.quasicrystals"

from xoxlang.core_semantics import DefinednessPreconditionError

from .analysis import BenchmarkReport, StatisticalAnalysis
from .baselines.baseline_a_classic import ConditionA
from .baselines.baseline_b_structured import ConditionB
from .baselines.condition_x_xox import ConditionX
from .generators.fibonacci import FibonacciGenerator
from .generators.penrose_p3 import PenroseP3Generator
from .models import DecisionResult, SpatialQuery
from .oracle import FactiveOracle, OracleVerdict

CANONICAL_FIB_SEED = 0x5F3759DF
CANONICAL_P3_SEED = 0x1337C0DE
DEFAULT_WARMUP = 500
DEFAULT_QUERIES = 5000


@dataclass(frozen=True)
class MemoryStats:
    """Memory allocation snapshot from tracemalloc (in bytes)."""

    current_bytes: int
    peak_bytes: int

    def to_dict(self) -> Dict[str, int]:
        return {
            "current_bytes": self.current_bytes,
            "peak_bytes": self.peak_bytes,
        }


@dataclass(frozen=True)
class CampaignResult:
    """Complete output of a paired A/B/X experimental campaign."""

    metadata: Dict[str, Any]
    memory: Dict[str, MemoryStats]
    report: BenchmarkReport

    def to_dict(self) -> Dict[str, Any]:
        return {
            "metadata": self.metadata,
            "memory": {k: v.to_dict() for k, v in self.memory.items()},
            "report": self.report.to_dict(),
        }


def build_paired_query_suite(
    total_queries: int,
    seed: int = 0,
) -> List[SpatialQuery]:
    """Build a deterministic paired list of 1D Fibonacci and 2D Penrose P3 queries."""
    if total_queries <= 0:
        return []

    fib_count = (total_queries * 2) // 3
    p3_count = total_queries - fib_count

    fib_seed = CANONICAL_FIB_SEED ^ seed
    p3_seed = CANONICAL_P3_SEED ^ seed

    queries: List[SpatialQuery] = []
    if fib_count > 0:
        fib_gen = FibonacciGenerator(seed=fib_seed)
        queries.extend(fib_gen.sample_windows(count=fib_count))
    if p3_count > 0:
        p3_gen = PenroseP3Generator(seed=p3_seed)
        queries.extend(p3_gen.sample_patches(count=p3_count))

    rng = random.Random(seed)
    rng.shuffle(queries)
    return queries


def _run_condition_isolated(
    classify_fn: Callable[[SpatialQuery], DecisionResult],
    queries: Sequence[SpatialQuery],
) -> Tuple[List[DecisionResult], MemoryStats]:
    """Execute one condition over all paired queries with tracemalloc isolation."""
    results: List[DecisionResult] = []
    was_tracing = tracemalloc.is_tracing()
    if was_tracing:
        tracemalloc.stop()

    tracemalloc.start()
    try:
        for query in queries:
            results.append(classify_fn(query))
        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    return results, MemoryStats(current_bytes=current_bytes, peak_bytes=peak_bytes)


def _classify_x_safe(condition_x: ConditionX, query: SpatialQuery) -> DecisionResult:
    """Invoke ConditionX without allowing fail-closed exceptions to abort the loop."""
    try:
        return condition_x.classify(query, raise_on_contradiction=False)
    except DefinednessPreconditionError as exc:
        return DecisionResult(
            condition="X",
            query_id=query.query_id,
            decision=None,
            status="CONTRADICTION_FAIL_CLOSED",
            latency_ns=0,
            error=str(exc),
        )


def run_campaign(
    warmup: int = DEFAULT_WARMUP,
    queries: int = DEFAULT_QUERIES,
    seed: int = 0,
    dry_run: bool = False,
    output_path: Optional[Path] = None,
) -> CampaignResult:
    """Execute the paired A/B/X comparative benchmark and return CampaignResult."""
    if warmup < 0:
        raise ValueError("warmup must be >= 0")
    if queries <= 0:
        raise ValueError("queries must be > 0")

    warmup_queries = build_paired_query_suite(total_queries=warmup, seed=seed ^ 0xA5A5A5A5) if warmup > 0 else []
    paired_queries = build_paired_query_suite(total_queries=queries, seed=seed)

    oracle = FactiveOracle()
    oracle_verdicts: List[OracleVerdict] = [oracle.evaluate_query(q) for q in paired_queries]

    cond_a = ConditionA()
    cond_b = ConditionB(oracle=oracle)
    cond_x = ConditionX(oracle=oracle)

    for wq in warmup_queries:
        cond_a.classify(wq)
        cond_b.classify(wq)
        _classify_x_safe(cond_x, wq)

    results_a, mem_a = _run_condition_isolated(cond_a.classify, paired_queries)
    results_b, mem_b = _run_condition_isolated(cond_b.classify, paired_queries)
    results_x, mem_x = _run_condition_isolated(
        lambda q: _classify_x_safe(cond_x, q),
        paired_queries,
    )

    analyzer = StatisticalAnalysis(seed=seed)
    report = analyzer.compute_paired_metrics(
        results_a=results_a,
        results_b=results_b,
        results_x=results_x,
        oracle=oracle_verdicts,
    )

    metadata: Dict[str, Any] = {
        "protocol_version": "V2.1",
        "dry_run": dry_run,
        "warmup_count": len(warmup_queries),
        "query_count": len(paired_queries),
        "seed": seed,
        "fib_seed": CANONICAL_FIB_SEED ^ seed,
        "p3_seed": CANONICAL_P3_SEED ^ seed,
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }

    campaign_result = CampaignResult(
        metadata=metadata,
        memory={"A": mem_a, "B": mem_b, "X": mem_x},
        report=report,
    )

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(campaign_result.to_dict(), indent=2),
            encoding="utf-8",
        )

    return campaign_result


def build_arg_parser() -> argparse.ArgumentParser:
    """Create CLI argument parser for the quasicrystals comparative harness."""
    parser = argparse.ArgumentParser(
        description="Run paired A/B/X quasicrystals comparative experiment (Protocol V2.1).",
    )
    parser.add_argument(
        "--warmup",
        type=int,
        default=DEFAULT_WARMUP,
        help=f"Number of warmup queries before timing (default: {DEFAULT_WARMUP}).",
    )
    parser.add_argument(
        "--queries",
        type=int,
        default=DEFAULT_QUERIES,
        help=f"Number of paired spatial queries (default: {DEFAULT_QUERIES}).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=0,
        help="Deterministic campaign seed offset (default: 0 -> canonical V2.1 seeds).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write JSON benchmark report.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run a small deterministic slice (caps warmup<=10, queries<=30) for harness verification.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entrypoint for run_experiment.py."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    warmup = min(args.warmup, 10) if args.dry_run else args.warmup
    queries = min(args.queries, 30) if args.dry_run else args.queries

    result = run_campaign(
        warmup=warmup,
        queries=queries,
        seed=args.seed,
        dry_run=args.dry_run,
        output_path=args.output,
    )
    print(json.dumps(result.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
