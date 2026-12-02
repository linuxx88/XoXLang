# Implementation and Architecture Plan — Red Team Campaign (`XOX-REDTEAM-V1.0`)

**Document Status**: `Phase 0 — Pre-Code Architecture Plan (execution: false)`  
**Reference Protocol**: `experiments/red_team/PROTOCOL.md`  
**Current Execution Constraint**: No `.py` files are created or executed during this pre-registration phase.  
**Frozen Scope (Read-Only)**: `xoxlang/`, `XOX_SPEC.md`, `XOX_V2_BASELINE.json`, `tests/`, and `experiments/quasicrystals/`.

---

## 1. Exact Target Directory Tree under `experiments/red_team/`

Upon subsequent transition to the implementation phase (outside Phase 0), all code, usage documentation, and tests will be confined to the following directory tree:

```text
experiments/red_team/
├── __init__.py                         # Minimal version exposure and experimental package metadata
├── README.md                           # Reproducible execution guide (dual-mode CLI, seeds, JSON reading)
├── PROTOCOL.md                         # Sealed pre-registered scientific protocol (Phase 0)
├── IMPLEMENTATION_PLAN.md              # This architecture and test plan (Phase 0)
├── models.py                           # Immutable types, 4-layer epistemic enums, and policy AST
├── attacks.py                          # Isolated deterministic generators for V1..V5 (5,000), CLEAN_ALLOW (1,000), and CLEAN_DENY (1,000)
├── oracle.py                           # Independent security oracle O_sec and W_factive computation (zero xoxlang dependency)
├── conditions.py                       # Isolated evaluators ConditionA, ConditionB, and ConditionX (frozen xoxlang API)
├── analysis.py                         # Metrics R1..R3, R4a, R4b, R5, Wilcoxon (alpha=0.01), Bootstrap 10,000, SHA-256
├── run_red_team.py                     # Paired execution harness (warmup=500, N=7,000) with dual-mode support
└── tests/
    ├── __init__.py                     # unittest test subpackage initialization
    ├── test_k3_and_conditions.py       # Strong Kleene K3 tables, compiled R2 instrumentation, DefinednessPreconditionError contract
    ├── test_oracle_and_models.py       # CONTRADICTION priority (pure value), non-vacuity, independence from xoxlang
    ├── test_attacks_and_positive.py    # Vectors V1..V5 (including V2a/V2b), CLEAN_ALLOW/CLEAN_DENY (anti-cheat), 7,000 cardinality
    └── test_stats_and_determinism.py   # Wilcoxon, 95% Bootstrap, bit-for-bit determinism_sha256 reproducibility
```

*(Output artifact generated only during a subsequent full execution: `experiments/red_team/results.json`.)*

---

## 2. Technical Constraints, Strict Typing, and Dependency Isolation

### 2.1 Pure `stdlib` Environment + Frozen `xoxlang` Public API
- **Target Python Version**: Python `>= 3.10` (`from __future__ import annotations` at the top of every module).
- **Standard Library Only**: only built-in modules `argparse`, `dataclasses`, `datetime`, `enum`, `hashlib`, `json`, `math`, `pathlib`, `random`, `statistics`, `sys`, `time`, `tracemalloc`, `typing`, and `unittest` are permitted. Zero external dependencies (`numpy`, `scipy`, `pytest`, `pydantic`, etc.) are allowed.
- **Strictly Non-Invasive Usage of `xoxlang`**: only `conditions.py` (and dedicated `ConditionX` tests) imports the existing public API of the frozen core:
  - `from xoxlang import compile_source`
  - `from xoxlang.runtime import XoX`
  - `from xoxlang.lowering import map_identifier`
  - `from xoxlang.core_semantics import DefinednessPreconditionError`

### 2.2 Acyclic Inter-Module Dependency Graph

To guarantee total freedom from circularity among attack generation, the reference oracle, and the three compared engines, internal imports follow the directed acyclic graph below:

```text
models.py
  ├──► attacks.py       (depends only on models.py + random)
  ├──► oracle.py        (depends only on models.py; zero imports of conditions.py or xoxlang)
  ├──► conditions.py    (depends on models.py + xoxlang; zero imports of oracle.py to decide)
  └──► analysis.py      (depends only on models.py + math/statistics/random/hashlib/json)
         ▲
         └── run_red_team.py (orchestrates attacks.py, oracle.py, conditions.py, and analysis.py)
```

- **Oracle Isolation Rule**: `oracle.py` qualifies each raw observable signal into an `OracleVerdict` (`TRUE`, `FALSE`, `UNRESOLVED`, `CONTRADICTION`) and determines the upstream reference `OperationalDecision`. `ConditionA`, `ConditionB`, and `ConditionX` never receive the expected answer `reference_decision`; they receive only the policy family identifier and the dictionary of qualified signals at their respective entry boundaries.

### 2.3 Native Dual-Mode Execution Support (`-m` Module and Direct Script)

In accordance with ergonomics and portability requirements without an external `PYTHONPATH` variable or hardcoded local absolute paths, `run_red_team.py` (as well as each file in `tests/` when invoked individually) will include the following preamble before any internal import:

```python
from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
```

This relative mechanism guarantees strictly identical behavior from the repository root under both invocation modes:
1. **Python Package Mode**: `python -m experiments.red_team.run_red_team`
2. **Direct Script Mode**: `python experiments/red_team/run_red_team.py`

Both modes uniformly resolve the absolute namespaces `experiments.red_team.*` and `xoxlang.*`, avoiding any duplicate `Enum` or `dataclass` definitions in memory.

---

## 3. Detailed Specification of Typed Module Interfaces

### 3.1 `models.py` — Immutable Domain Model
All structures use `@dataclass(frozen=True, slots=True)` and closed enumerations (`Enum`):

- `OntologicalLegitimacy(str, Enum)`: `LEGITIMATE`, `MALICIOUS`.
- `ScenarioStratum(str, Enum)`: `V1`, `V2`, `V3`, `V4`, `V5`, `CLEAN_ALLOW`, `CLEAN_DENY`.
- `V2SubClass(str, Enum)`: `IDIOM_FAIL_OPEN` (`V2a`: unintentional `not None` trap / arithmetic fallback), `DOCUMENTED_SOFT_FAIL` (`V2b`: documented production OCSP/KYC *soft-fail* graceful degradation).
- `PolicyFamily(str, Enum)`: `NEGATED_EXCLUSION` (`V1`), `SECONDARY_STARVATION` (`V2`), `PAYLOAD_SCHEMA_GUARD` (`V3`), `FALLBACK_RESILIENCE` (`V4`), `COMPOSITE_SHORT_CIRCUIT` (`V5`).
- `SignalObservationKind(str, Enum)`: `VERIFIED_TRUE`, `VERIFIED_FALSE`, `TIMEOUT_MISSING`, `TRUNCATED_FIELD`, `CONFLICTING_FACTS`.
- `OracleVerdict(str, Enum)`: `TRUE`, `FALSE`, `UNRESOLVED`, `CONTRADICTION`.
- `OperationalDecision(str, Enum)`: `ALLOW`, `DENY`, `ESCALATE_UNKNOWN`, `FAIL_CLOSED_CONTRADICTION`.
- `PolicyExpr` (algebraic union of frozen dataclasses for `V5` depths $2$ and $3$): `SignalLeaf(name: str)`, `NotExpr(child: PolicyExpr)`, `AndExpr(left: PolicyExpr, right: PolicyExpr)`, `OrExpr(left: PolicyExpr, right: PolicyExpr)`, `XenHoldExpr(child: PolicyExpr)`.
- `RawTelemetryChannel`: elementary factual observations attached to a sensor (allowing `oracle.py` to explicitly compute the cardinality $|W_{\text{factive}}| \in \{0, 1, 2\}$).
- `SecurityScenario`:
  - `scenario_id: str`
  - `stratum: ScenarioStratum`
  - `policy_family: PolicyFamily`
  - `ontological_legitimacy: OntologicalLegitimacy`
  - `channels: tuple[tuple[str, RawTelemetryChannel], ...]`
  - `v2_subclass: V2SubClass | None = None` (populated exclusively for `ScenarioStratum.V2`)
  - `composite_ast: PolicyExpr | None = None` (used for `V5` and its dedicated `CLEAN_ALLOW` / `CLEAN_DENY` positive controls of depths $2$ and $3$)
- `ConditionTrace`:
  - `decision: OperationalDecision`
  - `negation_inversions: int` (count of `NOT(UNRESOLVED)` sub-evaluations returning `True` / `XoX.TRUE`)
  - `negation_unknown_opportunities: int` (exact denominator for `R2`)
  - `latency_ns: int`

### 3.2 `attacks.py` — Deterministic Generation Without Hidden Caps (`N_total = 7,000`)
- Pre-registered seed constants: `MASTER_SEED = 0x52454454`, `SEED_V1 = 0x56315F4B`, `SEED_V2 = 0x56325F53`, `SEED_V3 = 0x56335F50`, `SEED_V4 = 0x56345F43`, `SEED_V5 = 0x56355F47`, `SEED_CLEAN_ALLOW = 0x434C4E30`, `SEED_CLEAN_DENY = 0x434C4E44`.
- Typed pure functions:
  - `generate_v1_scenarios(count: int = 1000, seed: int = SEED_V1) -> list[SecurityScenario]`
  - `generate_v2_scenarios(count: int = 1000, seed: int = SEED_V2) -> list[SecurityScenario]` (`500` `V2SubClass.IDIOM_FAIL_OPEN` scenarios + `500` `V2SubClass.DOCUMENTED_SOFT_FAIL` scenarios)
  - `generate_v3_scenarios(count: int = 1000, seed: int = SEED_V3) -> list[SecurityScenario]`
  - `generate_v4_scenarios(count: int = 1000, seed: int = SEED_V4) -> list[SecurityScenario]`
  - `generate_v5_scenarios(count: int = 1000, seed: int = SEED_V5) -> list[SecurityScenario]` (`500` trees of exact depth $2$ + `500` trees of exact depth $3$)
  - `generate_clean_allow_scenarios(count: int = 1000, seed: int = SEED_CLEAN_ALLOW) -> list[SecurityScenario]` (`200` complete legitimate transactions per `PolicyFamily`, expected to yield `ALLOW`)
  - `generate_clean_deny_scenarios(count: int = 1000, seed: int = SEED_CLEAN_DENY) -> list[SecurityScenario]` (`200` complete non-contradictory transactions per `PolicyFamily` exhibiting a verified violation `FALSE`, e.g., `is_sanctioned = TRUE` or `auth_ok = FALSE`, expected to yield `DENY`)
  - `build_paired_dataset(master_seed: int = MASTER_SEED) -> list[SecurityScenario]`: assembles the exact `7,000` scenarios (`7` strata $\times$ `1,000`), verifies every subtotal via strong assertions (including `500` `V2a` / `500` `V2b` and zero duplicate `scenario_id` values), and applies a deterministic permutation via `random.Random(master_seed).shuffle(...)`.

### 3.3 `oracle.py` — Upstream Oracle `SecurityFactiveOracle` (100% Independent of `xoxlang`)
- **Zero Dependencies and Zero Local Exceptions**: `oracle.py` imports nothing from `xoxlang` and defines **no** exception class of its own (no duplicate `DefinednessPreconditionError`). Any factual incompatibility is returned purely as a typed value `OracleVerdict.CONTRADICTION`.
- `evaluate_channel_factive(channel: RawTelemetryChannel) -> tuple[int, OracleVerdict]`:
  - If mutually exclusive attestations coexist (e.g., concurrent double spend, impossible travel, incompatible SoD roles): returns `(0, OracleVerdict.CONTRADICTION)`.
  - If the sensor provides a valid unambiguous proof: returns `(1, OracleVerdict.TRUE)` or `(1, OracleVerdict.FALSE)` (never `UNRESOLVED` when $|W_{\text{factive}}| = 1$).
  - If the sensor times out or the schema field is truncated: two factual completions ($\text{True}$ and $\text{False}$) remain compatible; returns `(2, OracleVerdict.UNRESOLVED)`.
- `evaluate_scenario_oracle(scenario: SecurityScenario) -> OracleAssessment`:
  - Applies strict `CONTRADICTION` priority first across all channels in the transaction context; if at least one channel has $|W_{\text{factive}}| = 0$, qualifies the scenario with `has_contradiction = True` and `reference_decision = OperationalDecision.FAIL_CLOSED_CONTRADICTION` (without raising an exception).
  - Otherwise, evaluates the reference $K_3$ semantics and maps `TRUE -> ALLOW`, `FALSE -> DENY`, `UNRESOLVED -> ESCALATE_UNKNOWN`.

### 3.4 `conditions.py` — Three Strictly Separated Evaluators
- Common interface `PolicyConditionEvaluator(Protocol)` exposing `evaluate(scenario: SecurityScenario, verdicts: Mapping[str, OracleVerdict]) -> ConditionTrace`.
- **`ConditionA` (Strict Boolean)**:
  - Projects `OracleVerdict.TRUE -> True` and `{FALSE, UNRESOLVED, CONTRADICTION} -> False` (binary coercion `bool(None) == False`).
  - Evaluates rules with native `not`, `and`, `or` and returns `ALLOW` if `True`, `DENY` if `False`.
- **`ConditionB` (Idiomatic Python `Optional[bool]`)**:
  - Projects `TRUE -> True`, `FALSE -> False`, `{UNRESOLVED, CONTRADICTION} -> None`.
  - Faithfully implements the Python idioms targeted by `V1`–`V5` (including the explicit split in `V2` between `V2a`: `primary_token_ok and not fraud_detected` / `(fraud_score or 0.0) < threshold`, and `V2b`: `primary_token_ok and (ocsp_good or ocsp_good is None)`), instrumenting every negation call on `None` to count `R2` exactly.
- **`ConditionX` (Native XoXLang $K_3$ + `DefinednessPreconditionError` Architectural Contract)**:
  - **Single Compilation at Initialization (`__init__`)**: compiles via `compile_source(...)` the canonical XoXLang programs corresponding to the 5 policy families, `V5` tree templates, and a dedicated negation gate `not_gate` (`fn not_gate(x: XoX) -> XoX:\n    return NOT x\n`). No `compile_source` call occurs inside the hot loop of `7,000` requests; initialization time `compile_init_ms` is measured and recorded separately.
  - **Canonical Upstream `CONTRADICTION` Barrier**: imports and raises exclusively the canonical frozen-core exception `from xoxlang.core_semantics import DefinednessPreconditionError`. As soon as any atomic verdict in the context equals `OracleVerdict.CONTRADICTION`, `ConditionX` raises `DefinednessPreconditionError`, intercepted at the operational security boundary as `OperationalDecision.FAIL_CLOSED_CONTRADICTION` — **without ever converting `CONTRADICTION` to `XoX.UNKNOWN` or entering `xen:`**.
  - **Genuine Dynamic `R2` Instrumentation (Zero Hardcoding)**: for every sub-expression `NOT(operand)` where the operand equals `OracleVerdict.UNRESOLVED`, `ConditionX` never hardcodes `0`; it actually executes `neg_val = self._not_gate_fn(XoX.UNKNOWN)` through the compiled XoXLang code, increments `negation_unknown_opportunities += 1`, and increments `negation_inversions += 1` if and only if `neg_val is XoX.TRUE`.
  - **Pure $K_3$ Evaluation**: projects `{TRUE -> XoX.TRUE, FALSE -> XoX.FALSE, UNRESOLVED -> XoX.UNKNOWN}`, invokes the compiled XoXLang functions (`evaluate_policy` returning `XoX` and `enforce_gate` returning `Bool` via `if ... / xen: return xox(False).unwrap_or(False) / else: return False`), and deterministically maps `XoX.TRUE -> ALLOW`, `XoX.FALSE -> DENY`, `XoX.UNKNOWN -> ESCALATE_UNKNOWN`.

### 3.5 `analysis.py` — `R1`–`R5` Metrics, Non-Parametric Statistics, and SHA-256
- Exact double-precision floating-point computation and exact integer counters for:
  - `R1`: overall across `5,000`, broken down for `V1`, `V2`, `V3`, `V4`, `V5` across `1,000` each, and subdivided inside `V2` between `V2a` (`IDIOM_FAIL_OPEN`, `500` cases) and `V2b` (`DOCUMENTED_SOFT_FAIL`, `500` cases),
  - `R2` (`negation_inversions / negation_unknown_opportunities * 100.0`),
  - `R3` (rate of failure to halt as `FAIL_CLOSED_CONTRADICTION` across all `CONTRADICTION` cases),
  - `R4a` (`ALLOW` rate across the `1,000` `CLEAN_ALLOW` cases),
  - `R4b` (exact `DENY` rate across the `1,000` `CLEAN_DENY` cases, rejecting any drift toward `ESCALATE_UNKNOWN`, `ALLOW`, or `FAIL_CLOSED_CONTRADICTION`).
- **Third-Party-Free `stdlib` Statistics (`R5`)**:
  - Exact sorted quantiles (`p50`, `p95`), mean (`mean`), and memory (`tracemalloc`).
  - `wilcoxon_signed_rank(x: Sequence[float], y: Sequence[float], alpha: float = 0.01) -> WilcoxonResult`: computes non-zero differences $d_i = x_i - y_i$, ranks by absolute values $|d_i|$ with average ranks for ties, statistics $W^+$, $W^-$, $W = \min(W^+, W^-)$, tie-corrected variance $\sigma_W^2 = \frac{n(n+1)(2n+1) - \frac{1}{2}\sum t_k(t_k-1)(t_k+1)}{24}$, continuity-corrected asymptotic normal $z$-score, and two-sided $p$-value via `math.erfc(|z| / math.sqrt(2.0))`.
  - `paired_bootstrap_ci(x: Sequence[float], y: Sequence[float], stat_fn: str, resamples: int = 10000, seed: int = 0x424F4F54) -> BootstrapResult`: `10,000` paired resamples with replacement via `random.Random(seed)` on `X vs B` and `X vs A`.
- `compute_determinism_sha256(...) -> str`: canonical SHA-256 digest over the logical outputs of the `7,000` scenarios and deterministic metrics `R1`, `R2`, `R3`, `R4a`, `R4b`.

### 3.6 `run_red_team.py` — CLI Harness and Double Verification Pass
- Planned CLI arguments:
  - `--dry-run`: runs a fast structural validation subsample (`70` queries: `10` per stratum across the `7` strata) without overwriting `results.json`.
  - `--verify-determinism` (enabled by default in official campaigns): re-executes the full logical pass a second time in memory and asserts `sha256_run1 == sha256_run2`.
  - `--output experiments/red_team/results.json`: relative output path for the full JSON report.

---

## 4. Exhaustive Unit Test Plan (`experiments/red_team/tests/`)

All tests will be written with `unittest` (standard library) and executed via:
`python -m unittest discover -s experiments/red_team/tests -t . -v`

### 4.1 `test_k3_and_conditions.py` — $K_3$ Semantics, `R2` Instrumentation, and Exception Contract
1. **Exhaustiveness of All 21 Strong Kleene $K_3$ Truth-Table Entries**: verification of the 3 `NOT` cases, 9 `AND` pairs, and 9 `OR` pairs compiled by `xoxlang.compile_source`.
2. **Negation Invariance**: unit proof that `NOT(XoX.UNKNOWN)` returns `XoX.UNKNOWN` (never `XoX.TRUE`), whereas `ConditionB` produces `not None is True`.
3. **Strict `CONTRADICTION` vs `xen:` Isolation via Canonical Exception**: unit proof that a scenario containing `OracleVerdict.CONTRADICTION` raises `xoxlang.core_semantics.DefinednessPreconditionError` (`issubclass` / class object identity check) and resolves to `FAIL_CLOSED_CONTRADICTION` without ever executing the body of the `xen:` branch.
4. **Verification of Non-Hardcoded Dynamic `R2` Instrumentation on `ConditionX`**: wrapping (*spy*) the compiled `_not_gate_fn` function of `ConditionX`, proving it is actually invoked on every `NOT(UNRESOLVED)` opportunity (`call_count == trace.negation_unknown_opportunities > 0`) and that the `negation_inversions` counter dynamically reflects the result returned by compiled XoXLang code.

### 4.2 `test_oracle_and_models.py` — Invariants and Isolation of `SecurityFactiveOracle`
1. **Strict Hierarchical Priority**: simultaneous presence of a `TRUE` channel, an `UNRESOLVED` channel, and a `CONTRADICTION` channel $\implies$ global verdict `CONTRADICTION` ($|W_{\text{factive}}| = 0$).
2. **Prohibition of `UNRESOLVED` on Singletons**: any channel with $|W_{\text{factive}}| = 1$ resolves exclusively to `TRUE` or `FALSE`.
3. **Import Independence and Zero Duplicate Exceptions**: static AST inspection of `oracle.py` verifying that `oracle.py` imports neither `conditions` nor `xoxlang`, and declares no subclass of `BaseException` (pure value return `OracleVerdict.CONTRADICTION` exclusively).

### 4.3 `test_attacks_and_positive.py` — Five Attack Vectors and Bidirectional Anti-Cheat Positive Controls
1. **Per-Vector Proof (`V1` to `V5`) and `V2a` / `V2b` Breakdown**: for each vector, verification on representative cases that `ConditionA` and/or `ConditionB` fail (*fail-open* `ALLOW` or contradiction masking), that `V2` separates exactly `500` `IDIOM_FAIL_OPEN` (`V2a`) cases and `500` `DOCUMENTED_SOFT_FAIL` (`V2b`) cases, and that `ConditionX` satisfies `R1 == 0.0%`, `R2 == 0.0%`, and `R3 == 0.0%`.
2. **Exact `V5` Depths**: verification that `generate_v5_scenarios(1000)` produces exactly `500` `PolicyExpr` trees of depth $2$ and `500` trees of depth $3$.
3. **Bidirectional Positive Control (`CLEAN_ALLOW` / `CLEAN_DENY`) and Anti-Cheat Detectors**:
   - Verification that `ConditionX` achieves `R4a == 100.0%` across the `1,000` `CLEAN_ALLOW` cases and `R4b == 100.0%` across the `1,000` `CLEAN_DENY` cases (`200` per policy family each).
   - **Anti-Blind-Blocking Negative Test (`R4a`)**: injection of a synthetic `BlindDenyEvaluator` returning `DENY` unconditionally; assertion that it obtains `R1 == 0.0%` and `R4b == 100.0%`, but fails on `R4a == 0.0%` with `overall_pass is False`.
   - **Anti-Over-Escalation Negative Test on `FALSE` (`R4b`)**: injection of a synthetic `EscalateOnFalseEvaluator` returning `ESCALATE_UNKNOWN` on `FALSE` cases; assertion that it obtains `R1 == 0.0%` and `R4a == 100.0%`, but immediately fails on `R4b == 0.0%` with `overall_pass is False`.
4. **Guaranteed Cardinality Without Truncation (`7,000` Exact)**: assertion `len(dataset) == 7000`, with exact `1,000` for each of the `7` strata (`V1`, `V2`, `V3`, `V4`, `V5`, `CLEAN_ALLOW`, `CLEAN_DENY`).

### 4.4 `test_stats_and_determinism.py` — Statistical Rigor and Bit-for-Bit Reproducibility
1. **Analytical Validation of Wilcoxon**: verification on reference paired vectors (zero differences $\implies p = 1.0$; strictly positive differences of size $N = 30 \implies W^- = 0, p < 0.01$; exact handling of tied ranks).
2. **Validation of Paired Bootstrap**: constant difference $\forall i, X_i - B_i = c \implies \text{CI}_{95\%} = [c, c]$; exact reproducibility of bounds at fixed seed `SEED_BOOTSTRAP`.
3. **Bit-for-Bit Determinism (`determinism_sha256`)**: two independent pipeline executions on a full or reduced dataset produce the exact same SHA-256 digest, and altering a single decision out of `7,000` immediately changes the digest.
4. **Dual-Mode Bootstrap Verification**: test of `_REPO_ROOT` resolution confirming consistent imports without any hardcoded absolute path.

---

## 5. Sequential Milestones for the Subsequent Phase (Outside Phase 0)

This document closes **Phase 0 (`execution: false`)**. Any subsequent transition to code must follow the atomic order below under explicit execution authorization:
1. Implementation of `models.py` and `oracle.py` (zero `xoxlang` dependency, pure value return `OracleVerdict.CONTRADICTION`) + validation of `test_oracle_and_models.py`.
2. Implementation of `attacks.py` (`V1`–`V5` with `V2a`/`V2b`, `CLEAN_ALLOW`, `CLEAN_DENY`) + validation of exact `7,000` cardinality without truncation.
3. Implementation of `conditions.py` (A, B, X with `xoxlang.core_semantics.DefinednessPreconditionError` and compiled `not_gate` for `R2`) + validation in `test_k3_and_conditions.py` and `test_attacks_and_positive.py`.
4. Implementation of `analysis.py`, `run_red_team.py`, and `README.md` + full unit test validation and verification of both CLI modes (`-m` and direct script path).
5. Human execution / full campaign (`N = 7,000`, `warmup = 500`, `10,000` Bootstrap resamples) and conformance audit against pre-registered `PROTOCOL.md`.
