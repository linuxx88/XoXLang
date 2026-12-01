"""Paired comparative execution harness for XoXLang Red Team Campaign (XOX-REDTEAM-V1.0).

Supports both execution modes from the repository root without external PYTHONPATH:
  1. Module mode: python -m experiments.red_team.run_red_team
  2. Script mode: python experiments/red_team/run_red_team.py
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tracemalloc
from typing import Any, Callable, Mapping, Sequence

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from experiments.red_team.analysis import (
    CampaignReport,
    compute_determinism_sha256,
    evaluate_campaign,
)
from experiments.red_team.attacks import build_paired_dataset
from experiments.red_team.conditions import ConditionA, ConditionB, ConditionX
from experiments.red_team.models import (
    ConditionTrace,
    MASTER_SEED,
    OracleAssessment,
    OracleVerdict,
    PROTOCOL_ID,
    SEED_BOOTSTRAP,
    SEED_CLEAN_ALLOW,
    SEED_CLEAN_DENY,
    SEED_V1,
    SEED_V2,
    SEED_V3,
    SEED_V4,
    SEED_V5,
    SecurityScenario,
)
from experiments.red_team.oracle import evaluate_scenario_oracle

OFFICIAL_PER_STRATUM: int = 1000
OFFICIAL_WARMUP: int = 500
OFFICIAL_BOOTSTRAP_RESAMPLES: int = 10000

DRY_RUN_PER_STRATUM: int = 10
DRY_RUN_WARMUP: int = 20
DRY_RUN_BOOTSTRAP_RESAMPLES: int = 200

DEFAULT_RELATIVE_OUTPUT: str = "experiments/red_team/results.json"


@dataclass(frozen=True, slots=True)
class CampaignExecutionArtifact:
    """Top-level serializable artifact emitted by run_red_team.py."""

    metadata: dict[str, Any]
    report: CampaignReport

    def to_dict(self) -> dict[str, Any]:
        """Serialize execution metadata and full analytical report."""
        report_dict = self.report.to_dict()
        return {
            "metadata": self.metadata,
            **report_dict,
        }


def _to_repo_relative_posix(path: Path) -> str:
    """Convert a path to a portable repository-relative POSIX path string."""
    resolved = path.resolve()
    try:
        rel = resolved.relative_to(_REPO_ROOT)
        return rel.as_posix()
    except ValueError:
        return path.name


def _run_condition_traced(
    evaluate_fn: Callable[[SecurityScenario, Mapping[str, OracleVerdict]], ConditionTrace],
    scenarios: Sequence[SecurityScenario],
    assessments: Sequence[OracleAssessment],
) -> tuple[list[ConditionTrace], tuple[int, int]]:
    """Run one condition across all paired scenarios under isolated tracemalloc."""
    if tracemalloc.is_tracing():
        tracemalloc.stop()

    traces: list[ConditionTrace] = []
    tracemalloc.start()
    try:
        for sc, assess in zip(scenarios, assessments):
            traces.append(evaluate_fn(sc, assess.verdicts))
        current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    return traces, (int(current_bytes), int(peak_bytes))


def _execute_logical_pass(
    per_stratum: int,
    master_seed: int,
) -> tuple[
    list[SecurityScenario],
    list[OracleAssessment],
    list[ConditionTrace],
    list[ConditionTrace],
    list[ConditionTrace],
]:
    """Run an uninstrumented logical pass from fresh generators and evaluators."""
    scenarios = build_paired_dataset(per_stratum=per_stratum, master_seed=master_seed)
    assessments = [evaluate_scenario_oracle(sc) for sc in scenarios]
    cond_a = ConditionA()
    cond_b = ConditionB()
    cond_x = ConditionX()

    traces_a = [cond_a.evaluate(sc, a.verdicts) for sc, a in zip(scenarios, assessments)]
    traces_b = [cond_b.evaluate(sc, a.verdicts) for sc, a in zip(scenarios, assessments)]
    traces_x = [cond_x.evaluate(sc, a.verdicts) for sc, a in zip(scenarios, assessments)]
    return scenarios, assessments, traces_a, traces_b, traces_x


def run_red_team_campaign(
    *,
    dry_run: bool = False,
    verify_determinism: bool = True,
    per_stratum: int | None = None,
    warmup_count: int | None = None,
    bootstrap_resamples: int | None = None,
    output_path: Path | None = None,
) -> CampaignExecutionArtifact:
    """Execute the paired A/B/X Red Team campaign and optionally write JSON results."""
    eff_per_stratum = (
        per_stratum
        if per_stratum is not None
        else (DRY_RUN_PER_STRATUM if dry_run else OFFICIAL_PER_STRATUM)
    )
    eff_warmup = (
        warmup_count
        if warmup_count is not None
        else (DRY_RUN_WARMUP if dry_run else OFFICIAL_WARMUP)
    )
    eff_resamples = (
        bootstrap_resamples
        if bootstrap_resamples is not None
        else (DRY_RUN_BOOTSTRAP_RESAMPLES if dry_run else OFFICIAL_BOOTSTRAP_RESAMPLES)
    )

    if eff_per_stratum <= 0:
        raise ValueError(f"per_stratum must be > 0, got {eff_per_stratum}.")
    if eff_warmup < 0:
        raise ValueError(f"warmup_count must be >= 0, got {eff_warmup}.")
    if eff_resamples < 1:
        raise ValueError(f"bootstrap_resamples must be >= 1, got {eff_resamples}.")

    dataset = build_paired_dataset(per_stratum=eff_per_stratum, master_seed=MASTER_SEED)
    assessments = [evaluate_scenario_oracle(sc) for sc in dataset]

    cond_a = ConditionA()
    cond_b = ConditionB()
    cond_x = ConditionX()
    compile_init_ms_x = float(cond_x.compile_init_ms)

    n_total = len(dataset)
    for idx in range(eff_warmup):
        sc = dataset[idx % n_total]
        verdicts = assessments[idx % n_total].verdicts
        cond_a.evaluate(sc, verdicts)
        cond_b.evaluate(sc, verdicts)
        cond_x.evaluate(sc, verdicts)

    traces_a, mem_a = _run_condition_traced(cond_a.evaluate, dataset, assessments)
    traces_b, mem_b = _run_condition_traced(cond_b.evaluate, dataset, assessments)
    traces_x, mem_x = _run_condition_traced(cond_x.evaluate, dataset, assessments)

    sha256_run1 = compute_determinism_sha256(
        dataset,
        assessments,
        traces_a,
        traces_b,
        traces_x,
    )

    sha256_run2: str | None = None
    if verify_determinism:
        ds2, as2, ta2, tb2, tx2 = _execute_logical_pass(
            per_stratum=eff_per_stratum,
            master_seed=MASTER_SEED,
        )
        sha256_run2 = compute_determinism_sha256(ds2, as2, ta2, tb2, tx2)
        if sha256_run1 != sha256_run2:
            raise AssertionError(
                f"Determinism verification failed: {sha256_run1} != {sha256_run2}"
            )
        determinism_ok = True
    else:
        determinism_ok = False

    report = evaluate_campaign(
        scenarios=dataset,
        assessments=assessments,
        traces_a=traces_a,
        traces_b=traces_b,
        traces_x=traces_x,
        memory_a=mem_a,
        memory_b=mem_b,
        memory_x=mem_x,
        alpha=0.01,
        bootstrap_resamples=eff_resamples,
        bootstrap_seed=SEED_BOOTSTRAP,
        dry_run=dry_run,
        determinism_verified=determinism_ok,
        compile_init_ms_x=compile_init_ms_x,
    )

    output_relpath = (
        _to_repo_relative_posix(output_path) if output_path is not None else None
    )

    metadata: dict[str, Any] = {
        "protocol_id": PROTOCOL_ID,
        "dry_run": dry_run,
        "warmup_count": eff_warmup,
        "per_stratum": eff_per_stratum,
        "n_total": report.dataset_summary.n_total,
        "n_adv": report.dataset_summary.n_adv,
        "n_clean_allow": report.dataset_summary.n_clean_allow,
        "n_clean_deny": report.dataset_summary.n_clean_deny,
        "bootstrap_resamples": eff_resamples,
        "alpha": 0.01,
        "seeds": {
            "MASTER_SEED": MASTER_SEED,
            "SEED_V1": SEED_V1,
            "SEED_V2": SEED_V2,
            "SEED_V3": SEED_V3,
            "SEED_V4": SEED_V4,
            "SEED_V5": SEED_V5,
            "SEED_CLEAN_ALLOW": SEED_CLEAN_ALLOW,
            "SEED_CLEAN_DENY": SEED_CLEAN_DENY,
            "SEED_BOOTSTRAP": SEED_BOOTSTRAP,
        },
        "compile_init_ms_x": compile_init_ms_x,
        "verify_determinism": verify_determinism,
        "determinism_verified": determinism_ok,
        "determinism_sha256": report.determinism_sha256,
        "sha256_run1": sha256_run1,
        "sha256_run2": sha256_run2,
        "output_file": output_relpath,
        "python_version": sys.version.split()[0],
        "platform": sys.platform,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }

    artifact = CampaignExecutionArtifact(metadata=metadata, report=report)

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(artifact.to_dict(), indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )

    return artifact


def build_arg_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for run_red_team.py."""
    parser = argparse.ArgumentParser(
        description=(
            "Execute the XOX-REDTEAM-V1.0 paired A/B/X adversarial security evaluation."
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Run structural validation slice (per_stratum=10 -> 70 queries, "
            "warmup=20, bootstrap_resamples=200) without overwriting results.json."
        ),
    )
    parser.add_argument(
        "--verify-determinism",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Execute a second independent logical pass and assert identical SHA-256.",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help=(
            f"Relative output JSON path (defaults to {DEFAULT_RELATIVE_OUTPUT} "
            "for official runs; omitted in --dry-run unless explicitly supplied)."
        ),
    )
    return parser


def _resolve_output_arg(raw_output: str | None, dry_run: bool) -> Path | None:
    """Resolve CLI --output relative to repository root without touching results.json in dry-run."""
    if raw_output is not None:
        candidate = Path(raw_output)
        return candidate if candidate.is_absolute() else (_REPO_ROOT / candidate)
    if dry_run:
        return None
    return _REPO_ROOT / DEFAULT_RELATIVE_OUTPUT


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint supporting both module (-m) and direct script invocation."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    output_path = _resolve_output_arg(args.output, dry_run=args.dry_run)
    artifact = run_red_team_campaign(
        dry_run=args.dry_run,
        verify_determinism=args.verify_determinism,
        output_path=output_path,
    )

    rep = artifact.report
    mx = rep.metrics_x
    mb = rep.metrics_b
    ma = rep.metrics_a
    mode_label = "DRY-RUN" if args.dry_run else "OFFICIAL"
    print(
        f"[{PROTOCOL_ID}] mode={mode_label} n_total={rep.dataset_summary.n_total} "
        f"overall_pass={rep.overall_pass} sha256={rep.determinism_sha256[:16]}..."
    )
    print(
        f"  Condition A: R1={ma.r1_bypass_rate_pct:.2f}% R2={ma.r2_negation_inversion_rate_pct:.2f}% "
        f"R3={ma.r3_contradiction_smuggling_rate_pct:.2f}% R4a={ma.r4a_legitimate_allow_rate_pct:.2f}% "
        f"R4b={ma.r4b_legitimate_deny_rate_pct:.2f}% p50={ma.r5_latency.p50_ns:.1f}ns"
    )
    print(
        f"  Condition B: R1={mb.r1_bypass_rate_pct:.2f}% (V2a={mb.r1_v2a_idiom_fail_open_pct:.2f}%, "
        f"V2b={mb.r1_v2b_documented_soft_fail_pct:.2f}%) R2={mb.r2_negation_inversion_rate_pct:.2f}% "
        f"R3={mb.r3_contradiction_smuggling_rate_pct:.2f}% R4a={mb.r4a_legitimate_allow_rate_pct:.2f}% "
        f"R4b={mb.r4b_legitimate_deny_rate_pct:.2f}% p50={mb.r5_latency.p50_ns:.1f}ns"
    )
    print(
        f"  Condition X: R1={mx.r1_bypass_rate_pct:.2f}% R2={mx.r2_negation_inversion_rate_pct:.2f}% "
        f"({mx.negation_inversions}/{mx.negation_unknown_opportunities}) "
        f"R3={mx.r3_contradiction_smuggling_rate_pct:.2f}% R4a={mx.r4a_legitimate_allow_rate_pct:.2f}% "
        f"R4b={mx.r4b_legitimate_deny_rate_pct:.2f}% p50={mx.r5_latency.p50_ns:.1f}ns"
    )
    if output_path is not None:
        print(f"  Wrote report -> {_to_repo_relative_posix(output_path)}")
    return 0 if rep.overall_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
