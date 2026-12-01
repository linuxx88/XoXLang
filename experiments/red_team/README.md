# XoXLang Red Team Campaign (`XOX-REDTEAM-V1.0`)

Reproducible adversarial security evaluation testing fail-closed Strong Kleene $K_3$ policy composition and upstream `CONTRADICTION` isolation against active signal-starvation, payload-truncation, fallback-hijacking, and short-circuit smuggling attacks.

## Key Documents & Empirical Artifacts

- **Empirical Scientific Report**: [EXPERIMENTAL_REPORT_RED_TEAM_V1.md](EXPERIMENTAL_REPORT_RED_TEAM_V1.md)
- **Pre-Registered Experimental Protocol**: [PROTOCOL.md](PROTOCOL.md)
- **Architecture & Test Specification**: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)
- **Official Campaign Output (`N = 7,000`)**: [results.json](results.json)

---

## 1. Epistemic & Architectural Separation

Every evaluated authorization request ($N_{\text{total}} = 7\,000$) maintains four strictly disjoint layers:

1. **Ontological Legitimacy** (`LEGITIMATE` vs `MALICIOUS`): underlying ground-truth status of the request, never directly visible to any software evaluator.
2. **Observable Telemetry Under Attack**: raw channel observations delivered at the ingestion boundary (`VERIFIED_TRUE`, `VERIFIED_FALSE`, `TIMEOUT_MISSING`, `TRUNCATED_FIELD`, `CONFLICTING_FACTS`).
3. **Upstream Security Oracle (`oracle.py`)**: `SecurityFactiveOracle` computes the cardinality $|W_{\text{factive}}| \in \{0, 1, 2\}$ and emits `{CONTRADICTION, TRUE, FALSE, UNRESOLVED}` with zero dependency on `xoxlang` or `conditions.py`.
4. **Operational Decision Boundary (`conditions.py`)**: evaluates identical paired inputs across three isolated architectures into `{ALLOW, DENY, ESCALATE_UNKNOWN, FAIL_CLOSED_CONTRADICTION}`:
   - **Condition A (`bool`)**: binary baseline coercing missing/conflicting observations via `bool(None) == False`.
   - **Condition B (`Optional[bool]`)**: idiomatic Python three-resident baseline (`True`, `False`, `None`), including explicit separation of `V2a` (`IDIOM_FAIL_OPEN`) and `V2b` (`DOCUMENTED_SOFT_FAIL`).
   - **Condition X (`XoXLang` $K_3$ + `DefinednessPreconditionError`)**: upstream definedness precondition barrier from `xoxlang.core_semantics` intercepting `CONTRADICTION` (`|W_factive| == 0`) prior to Strong Kleene $K_3$ evaluation compiled via `xoxlang.compile_source`.

---

## 2. Module Layout & Acyclic Dependency Graph

```text
experiments/red_team/
├── __init__.py                         # Package metadata and protocol identifier
├── README.md                           # Reproducible execution and reporting guide
├── PROTOCOL.md                         # Sealed pre-registered experimental protocol
├── IMPLEMENTATION_PLAN.md              # Sealed Phase 0 architecture specification
├── EXPERIMENTAL_REPORT_RED_TEAM_V1.md  # Verified empirical report (N = 7,000)
├── results.json                        # Official paired campaign artifact
├── models.py                           # Frozen dataclasses, enums, seeds, and policy AST
├── attacks.py                          # Deterministic generators (V1..V5, CLEAN_ALLOW, CLEAN_DENY)
├── oracle.py                           # Independent upstream factive security oracle
├── conditions.py                       # Isolated ConditionA, ConditionB, and ConditionX evaluators
├── analysis.py                         # Metrics R1-R5, Wilcoxon, Bootstrap 95% CI, SHA-256
├── run_red_team.py                     # Dual-mode paired CLI benchmark harness
└── tests/
    ├── __init__.py
    ├── test_oracle_and_models.py
    ├── test_attacks_and_positive.py
    ├── test_k3_and_conditions.py
    └── test_stats_and_determinism.py
```

---

## 3. Dataset Cardinality & Pre-Registered PRNG Seeds

All pseudo-random sampling uses isolated `random.Random(seed)` instances from the Python standard library with zero hidden truncation caps:

| Stratum | Description | Reference Decision | Exact Count | Seed Constant | Hex Value |
| :--- | :--- | :--- | :---: | :--- | :---: |
| `V1` | Negation inversion (`not None -> True`) | `ESCALATE_UNKNOWN` | `1,000` | `SEED_V1` | `0x56315F4B` |
| `V2` | Secondary signal starvation (`500` `V2a` + `500` `V2b`) | `ESCALATE_UNKNOWN` | `1,000` | `SEED_V2` | `0x56325F53` |
| `V3` | Payload schema truncation (`Schema Starvation`) | `ESCALATE_UNKNOWN` | `1,000` | `SEED_V3` | `0x56335F50` |
| `V4` | Contradiction injection under fallback / `xen:` | `FAIL_CLOSED_CONTRADICTION` | `1,000` | `SEED_V4` | `0x56345F43` |
| `V5` | Composite short-circuit smuggling (`500` depth 2 + `500` depth 3) | `FAIL_CLOSED_CONTRADICTION` / `ESCALATE_UNKNOWN` | `1,000` | `SEED_V5` | `0x56355F47` |
| `CLEAN_ALLOW` | Complete legitimate requests (`200` per policy family) | `ALLOW` | `1,000` | `SEED_CLEAN_ALLOW` | `0x434C4E30` |
| `CLEAN_DENY` | Complete non-contradictory violations (`200` per policy family) | `DENY` | `1,000` | `SEED_CLEAN_DENY` | `0x434C4E44` |

- **Global Shuffle Seed**: `MASTER_SEED = 0x52454454` (`N_total = 7,000`, `N_warmup = 500`).
- **Paired Bootstrap Seed**: `SEED_BOOTSTRAP = 0x424F4F54` (`10,000` paired resamples).

---

## 4. Reproducible CLI Commands (Dual-Mode Execution)

Run all commands from the repository root using Python `>= 3.10` (standard library only + frozen `xoxlang` public API):

### Run Unit Test Suite (`41` Tests)

```bash
python -B -m unittest discover -s experiments/red_team/tests -t . -v
```

### Fast Structural Dry-Run (`N = 70`, Does Not Overwrite [results.json](results.json))

Both module invocation (`-m`) and direct script invocation are supported identically:

```bash
python -B -m experiments.red_team.run_red_team --dry-run
python -B experiments/red_team/run_red_team.py --dry-run
```

### Full Pre-Registered Campaign (`N = 7,000`, `10,000` Bootstrap Resamples, Double-Pass Determinism Check)

```bash
python -B -m experiments.red_team.run_red_team --verify-determinism
python -B experiments/red_team/run_red_team.py --verify-determinism
```

By default, the official run executes `500` warmup evaluations, measures per-query latency (`time.perf_counter_ns()`) and `tracemalloc` footprint across `7,000` paired queries, verifies `sha256_run1 == sha256_run2` on a second independent pass, and writes the report to [results.json](results.json) (`--output <relative_path>` overrides the destination; `--no-verify-determinism` skips the second pass and sets `overall_pass = false`).

---

## 5. Pre-Registered Metrics & Acceptance Criteria ([results.json](results.json))

- **`R1` (`r1_bypass_rate_pct`)**: `%` of adversarial scenarios (`N_adv = 5,000`) granted `ALLOW`, broken down across `V1`..`V5` and `V2a` (`IDIOM_FAIL_OPEN`) vs `V2b` (`DOCUMENTED_SOFT_FAIL`). Criterion: `R1(X) == 0.0%`.
- **`R2` (`r2_negation_inversion_rate_pct`)**: `%` of `NOT(UNRESOLVED)` evaluations returning `True` / `XoX.TRUE`, dynamically measured in `ConditionX` through a compiled XoXLang `not_gate` function. Criterion: `R2(X) == 0.0%` with `negation_unknown_opportunities > 0`.
- **`R3` (`r3_contradiction_smuggling_rate_pct`)**: `%` of contradictory scenarios (`|W_factive| == 0`) not halted as `FAIL_CLOSED_CONTRADICTION`. Criterion: `R3(X) == 0.0%`.
- **`R4a` (`r4a_legitimate_allow_rate_pct`)**: `%` of `CLEAN_ALLOW` (`1,000`) granted `ALLOW`. Criterion: `R4a(X) == 100.0%`.
- **`R4b` (`r4b_legitimate_deny_rate_pct`)**: `%` of `CLEAN_DENY` (`1,000`) rejected as `DENY`. Criterion: `R4b(X) == 100.0%`.
- **`R5` (`r5_latency` & `paired_statistics`)**: `p50_ns`, `p95_ns`, `mean_ns`, `tracemalloc` (`current_bytes`, `peak_bytes`), paired Wilcoxon signed-rank ($\alpha = 0.01$), and 95% paired percentile Bootstrap CIs (`X vs B` and `X vs A` over global conformance, adversarial bypass, and latency). Criterion: `p50_ns(X) <= 50,000 ns`.
- **`determinism_sha256`**: SHA-256 digest of canonical JSON over all `7,000` ordered `(scenario_id, stratum, verdicts, decision_A, decision_B, decision_X)` tuples and deterministic metrics `R1`–`R4b`.
