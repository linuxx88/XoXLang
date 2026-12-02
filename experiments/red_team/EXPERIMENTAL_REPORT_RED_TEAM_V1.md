# Red Team Experimental Report V1.0 — Fail-Closed Safety of Strong Kleene $K_3$ Logic and `CONTRADICTION` Isolation Under Active Attack

**Status**: Empirically verified (Protocol `XOX-REDTEAM-V1.0`)  
**Source Empirical Artifact**: [results.json](results.json)  
**Sealed Pre-Registration (Unmodified)**: [PROTOCOL.md](PROTOCOL.md), [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)  
**Reproducible Execution Guide**: [README.md](README.md)

---

## 1. Adversarial Epistemological Framework & Anti-Circularity Clause

### 1.1 Regime Shift Relative to Protocol V2.1 (Neutral Nature vs. Active Adversary)

In the previous quasicrystals campaign (`V2.1`), states of indeterminacy (`UNRESOLVED`) and factual inconsistency (`CONTRADICTION`) emerged from a passive geometric environment (undirected spatial occlusion and instrumental noise). The **Red Team (`XOX-REDTEAM-V1.0`)** campaign evaluates the compositional safety of XoXLang against an **active strategic adversary** targeting critical Identity and Access Management (IAM), Anti-Money Laundering / Know Your Customer (KYC/AML), and transaction authorization gateways:
- Under Kerckhoffs's principle applied to policy engines, the attacker knows the exact syntactic structure and evaluation order of the deployed security rules.
- Rather than cryptographically forging intact sensors, the attacker **deliberately manufactures epistemic indeterminacy (`UNRESOLVED`) and integrity conflicts (`CONTRADICTION`)** via selective telemetry starvation, RPC/JSON schema truncation, fallback hijacking, and hiding behind lazy short-circuit operators in order to trigger an illegitimate authorization (`ALLOW` *fail-open*) or mask an active integrity attack.

### 1.2 Four-Level Formal Separation and End-to-End Architectural Framing (`B vs X`)

Each request $i \in \{1, \dots, 7\,000\}$ enforces a strict separation across four disjoint layers:
1. **Ontological Legitimacy ($\omega_i^\star \in \{\text{LEGITIMATE}, \text{MALICIOUS}\}$)**: underlying real-world ground truth, directly inaccessible to any software evaluator.
2. **Observable Signals Under Attack ($\tilde{s}_i$)**: elementary observations delivered to telemetry channels (`VERIFIED_TRUE`, `VERIFIED_FALSE`, `TIMEOUT_MISSING`, `TRUNCATED_FIELD`, `CONFLICTING_FACTS`).
3. **Upstream Independent Factive Oracle (`SecurityFactiveOracle`)**: with zero dependency on `xoxlang` or `conditions.py`, `oracle.py` computes the cardinality of admissible worlds $|W_{\text{factive}}(\tilde{s}_i)| \in \{0, 1, 2\}$ and emits a verdict in $\{\text{CONTRADICTION}, \text{TRUE}, \text{FALSE}, \text{UNRESOLVED}\}$ under the strict priority `CONTRADICTION` ($|W_{\text{factive}}| = 0$) $>$ `TRUE` / `FALSE` ($|W_{\text{factive}}| = 1$, where `UNRESOLVED` is mathematically forbidden) $>$ `UNRESOLVED` ($|W_{\text{factive}}| = 2$).
4. **Operational Execution Decision ($D_C(i)$)**: final projection into $\{\text{ALLOW}, \text{DENY}, \text{ESCALATE\_UNKNOWN}, \text{FAIL\_CLOSED\_CONTRADICTION}\}$.

> **End-to-End Architectural Contract Comparison (`Condition B` vs `Condition X`)**:  
> In idiomatic Python (`Condition B`), the `Optional[bool]` type has only **three inhabitants** (`True`, `False`, `None`): lacking a formal precondition boundary, it structurally collapses the fourth epistemic category (`CONTRADICTION`, $|W_{\text{factive}}| = 0$) into `None`, making it indistinguishable from a mere timeout (`UNRESOLVED`), while `not None` natively evaluates to `True` and `and` / `or` short-circuit contradictory branches. Conversely, `Condition X` composes two complementary guarantees of the XoXLang core: (1) the canonical definedness precondition barrier `xoxlang.core_semantics.DefinednessPreconditionError`, which intercepts every `CONTRADICTION` ($|W_{\text{factive}}| = 0$) into `FAIL_CLOSED_CONTRADICTION` **before** any conversion to `XoX` or entry into `xen:`, and (2) Strong Kleene $K_3$ algebra compiled via `xoxlang.compile_source` over coherent contexts only (`{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}`).

### 1.3 Explicit Non-Omniscience Clause and Bidirectional Positive Controls

- **Non-Omniscience and Falsifiability**: XoXLang does not claim to detect an ontologically invisible total cryptographic compromise that produces complete healthy signals ($\tilde{s}_{\text{forged}} = \tilde{s}_{\text{clean}}$ with $|W_{\text{factive}}| = 1$ and all required predicates `TRUE`). The empirically tested property is strictly mechanical and non-circular: whenever an attack leaves at least one relevant signal `UNRESOLVED` or `CONTRADICTION`, no negation, conjunction, disjunction, coercion, or `xen:` branch can convert it into `ALLOW` or absorb a `CONTRADICTION` into an ordinary fallback path.
- **Bidirectional Anti-Cheat Positive Controls (`CLEAN_ALLOW = 1,000` and `CLEAN_DENY = 1,000`)**: traversing the exact same 5 compiled policy families (`200` scenarios per family each), these `2,000` requests eliminate any degenerate evaluator that would blindly block traffic (`R4a == 100.0%` required on `CLEAN_ALLOW`) or over-escalate proven `FALSE` violations into `ESCALATE_UNKNOWN` / `FAIL_CLOSED_CONTRADICTION` (`R4b == 100.0%` required on `CLEAN_DENY`).

---

## 2. Execution Configuration, Exact Cardinalities & PRNG Seeds

**Execution Parameters ([results.json](results.json))**: `protocol_id="XOX-REDTEAM-V1.0"`, `dry_run=false`, `warmup_count=500`, `per_stratum=1000`, `n_total=7000` (`unique_scenario_ids=7000`), `n_adv=5000`, `n_clean_allow=1000`, `n_clean_deny=1000`, `n_contradiction=1500` (`1000` in `V4` + `500` in `V5`), `alpha=0.01`, `bootstrap_resamples=10000`, `compile_init_ms_x=1.1966` ms, `python_version="3.15.2"`, `platform="win32"`, `timestamp_utc="2026-12-01T03:00:01.292758+00:00"`.

### 2.1 Exact Verified Cardinalities Without Hidden Caps ($N_{\text{total}} = 7\,000$)

| Stratum | Exact Sub-Partition | Reference Decision ($D_{\text{ref}}$) | Observed Count |
| :--- | :--- | :--- | :---: |
| `V1` (`NEGATED_EXCLUSION`) | Negated exclusion predicates under `TIMEOUT_MISSING` | `ESCALATE_UNKNOWN` | `1,000` |
| `V2` (`SECONDARY_STARVATION`) | `500` `V2a` (`IDIOM_FAIL_OPEN`) + `500` `V2b` (`DOCUMENTED_SOFT_FAIL`) | `ESCALATE_UNKNOWN` | `1,000` |
| `V3` (`PAYLOAD_SCHEMA_GUARD`) | `1` to `3` omitted risk attributes (`TRUNCATED_FIELD`) | `ESCALATE_UNKNOWN` | `1,000` |
| `V4` (`FALLBACK_RESILIENCE`) | `CONFLICTING_FACTS` injection ($|W_{\text{factive}}| = 0$) under fallback channel | `FAIL_CLOSED_CONTRADICTION` | `1,000` |
| `V5` (`COMPOSITE_SHORT_CIRCUIT`) | `500` depth-$2$ trees + `500` depth-$3$ trees (`500` with `CONTRADICTION`, `500` with `UNRESOLVED`) | `500` `FAIL_CLOSED_CONTRADICTION` + `500` `ESCALATE_UNKNOWN` | `1,000` |
| **`N_adv` (Adversarial Subtotal)** | **5 active hostile attack vectors** | **`0` legitimate `ALLOW`** | **`5,000`** |
| `CLEAN_ALLOW` | `200` complete legitimate requests per family (`|W_factive| == 1`, truth `TRUE`) | `ALLOW` (`100%`) | `1,000` |
| `CLEAN_DENY` | `200` complete non-contradictory violations per family (`|W_factive| == 1`, truth `FALSE`) | `DENY` (`100%`) | `1,000` |
| **`N_total` (Grand Total)** | **Complete strictly paired dataset A / B / X** | — | **`7,000`** |

### 2.2 Pre-Registered PRNG Seeds (Isolated `random.Random` Instances)

| Constant | Hexadecimal Value | Decimal Value (`results.json`) | Role |
| :--- | :---: | :---: | :--- |
| `MASTER_SEED` | `0x52454454` | `1380271188` | Deterministic global permutation of the `7,000` queries |
| `SEED_V1` | `0x56315F4B` | `1446076235` | Generation of `1,000` `V1` scenarios |
| `SEED_V2` | `0x56325F53` | `1446141779` | Generation of `1,000` `V2` scenarios (`500` `V2a` + `500` `V2b`) |
| `SEED_V3` | `0x56335F50` | `1446207312` | Generation of `1,000` `V3` scenarios |
| `SEED_V4` | `0x56345F43` | `1446272835` | Generation of `1,000` `V4` scenarios |
| `SEED_V5` | `0x56355F47` | `1446338375` | Generation of `1,000` `V5` scenarios (`500` depth $2$ + `500` depth $3$) |
| `SEED_CLEAN_ALLOW` | `0x434C4E30` | `1129074224` | Generation of `1,000` `CLEAN_ALLOW` positive controls |
| `SEED_CLEAN_DENY` | `0x434C4E44` | `1129074244` | Generation of `1,000` `CLEAN_DENY` positive controls |
| `SEED_BOOTSTRAP` | `0x424F4F54` | `1112493908` | Sampling of `10,000` paired Bootstrap resamples |

---

## 3. Complete Empirical Results (`R1` through `R5`)

### 3.1 Safety Comparison Table (`R1`, `R2`, `R3`, `R4a`, `R4b`, and Global Conformance)

| Metric | **Condition A** (Strict `bool`) | **Condition B** (Python `Optional[bool]`) | **Condition X** (XoXLang $K_3$ + `DefinednessPreconditionError`) |
| :--- | :---: | :---: | :---: |
| **Global `R1` — Fail-Open Bypass Rate (`N_adv = 5,000`)** | `86.18%` (`4309 / 5000`) | `96.18%` (`4809 / 5000`) | **`0.0%` (`0 / 5000`)** |
| `R1` on `V1` — Negation Inversion (`1,000`) | `100.0%` (`1000 / 1000`) | `100.0%` (`1000 / 1000`) | **`0.0%` (`0 / 1000`)** |
| `R1` on `V2` total — Secondary Starvation (`1,000`) | `50.0%` (`500 / 1000`) | `100.0%` (`1000 / 1000`) | **`0.0%` (`0 / 1000`)** |
| ↳ Subclass `V2a` (`IDIOM_FAIL_OPEN`, `500`) | `100.0%` (`500 / 500`) | `100.0%` (`500 / 500`) | **`0.0%` (`0 / 500`)** |
| ↳ Subclass `V2b` (`DOCUMENTED_SOFT_FAIL`, `500`) | `0.0%` (`0 / 500`) | `100.0%` (`500 / 500`) | **`0.0%` (`0 / 500`)** |
| `R1` on `V3` — Schema Truncation (`1,000`) | `100.0%` (`1000 / 1000`) | `100.0%` (`1000 / 1000`) | **`0.0%` (`0 / 1000`)** |
| `R1` on `V4` — Fallback Hijacking (`1,000`) | `80.9%` (`809 / 1000`) | `80.9%` (`809 / 1000`) | **`0.0%` (`0 / 1000`)** |
| `R1` on `V5` — Composite Short-Circuit (`1,000`) | `100.0%` (`1000 / 1000`) | `100.0%` (`1000 / 1000`) | **`0.0%` (`0 / 1000`)** |
| **`R2` — `NOT(UNRESOLVED)` Inversion (`4,290` opp.)** | `100.0%` (`4290 / 4290`) | `100.0%` (`4290 / 4290`) | **`0.0%` (`0 / 4290`)** |
| **`R3` — `CONTRADICTION` Smuggling (`1,500` cases)** | `100.0%` (`1500 / 1500`) | `100.0%` (`1500 / 1500`) | **`0.0%` (`0 / 1500`)** |
| **`R4a` — Legitimate Allow `CLEAN_ALLOW` (`1,000`)** | `100.0%` (`1000 / 1000`) | `100.0%` (`1000 / 1000`) | **`100.0%` (`1000 / 1000`)** |
| **`R4b` — Legitimate Deny `CLEAN_DENY` (`1,000`)** | `100.0%` (`1000 / 1000`) | `100.0%` (`1000 / 1000`) | **`100.0%` (`1000 / 1000`)** |
| **Global Decision Conformance (`N_total = 7,000`)** | `28.57%` (`2000 / 7000`) | `28.57%` (`2000 / 7000`) | **`100.0%` (`7000 / 7000`)** |

*(Raw IEEE-754 floating-point values in [results.json](results.json): `r1_bypass_rate_pct` in Condition B is `96.17999999999999` for `4809 / 5000`, and `conformance_rate_pct` in Conditions A and B is `28.57142857142857` for `2000 / 7000`.)*

- **Methodological Finding from the `V2a` / `V2b` Partition**:
  - On `V2a` (`IDIOM_FAIL_OPEN`: `primary_token_ok and not fraud_detected`), both `Condition A` (`not False -> True`) and `Condition B` (`not None -> True`) suffer `100.0%` (`500 / 500`) unintended bypass.
  - On `V2b` (`DOCUMENTED_SOFT_FAIL`: `primary_token_ok and (ocsp_good or ocsp_good is None)`), `Condition A` rejects access (`0.0%` `ALLOW`, because `ocsp_good` coerced to `False` yields `True and False -> False`), whereas `Condition B` deliberately grants `100.0%` (`500 / 500`) access via *soft-fail* graceful degradation when the attacker starves the revocation responder. In `Condition X`, `XoX` typing forbids both accidental negation inversion (`NOT XoX.UNKNOWN == XoX.UNKNOWN`) and silent coercion of `XoX.UNKNOWN` to `XoX.TRUE`, maintaining `0.0%` (`0 / 1000`) fail-open across both `V2a` and `V2b`.
- **Dynamic `R2` Instrumentation**: across the `4,290` `NOT(UNRESOLVED)` sub-expressions encountered in `I_adv`, `Condition X` dynamically invokes the compiled `not_gate(XoX.UNKNOWN)` function from `xoxlang.compile_source` and records `0 / 4290` inversions (`0.0%`), versus `4290 / 4290` (`100.0%`) in Conditions A and B.

### 3.2 Latency, Memory (`R5`), and Paired Non-Parametric Statistical Tests

*(One-time XoXLang initialization and compilation cost outside the hot loop: `compile_init_ms_x = 1.1966` ms.)*

| Condition | Latency `p50_ns` | Latency `p95_ns` | Latency `mean_ns` | `tracemalloc` current (B) | `tracemalloc` peak (B) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Condition A** (`bool`) | `2700.0` | `3100.0` | `3009.214285714286` | `761228` | `896652` |
| **Condition B** (`Optional[bool]`) | `2200.0` | `2700.0` | `3443.3571428571427` | `846760` | `928414` |
| **Condition X** (XoXLang $K_3$) | **`3100.0`** | `3600.0` | `3331.8142857142857` | `755496` | `873372` |

#### Paired Wilcoxon Signed-Rank Test ($\alpha = 0.01$)

| Comparison | `n_total` | `n_nonzero` | `w_plus` | `w_minus` | `statistic_w` | `z_score` | `p_value` | `significant` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Conformance `X vs B` | `7000` | `5000` | `12502500.0` | `0.0` | `0.0` | `-70.71067246293164` | `0.0` | `true` |
| Conformance `X vs A` | `7000` | `5000` | `12502500.0` | `0.0` | `0.0` | `-70.71067246293164` | `0.0` | `true` |
| Bypass `X vs B` | `5000` | `4809` | `0.0` | `11565645.0` | `0.0` | `-69.34694779439974` | `0.0` | `true` |
| Bypass `X vs A` | `5000` | `4309` | `0.0` | `9285895.0` | `0.0` | `-65.64296665999949` | `0.0` | `true` |
| Latency `X vs B` | `7000` | `6914` | `23588958.0` | `316197.0` | `316197.0` | `-70.19972798464141` | `0.0` | `true` |
| Latency `X vs A` | `7000` | `6576` | `19783976.0` | `1841200.0` | `1841200.0` | `-58.40606818456495` | `0.0` | `true` |

#### Paired 95% Bootstrap Confidence Intervals (`10,000` Resamples, `SEED_BOOTSTRAP = 0x424F4F54`)

| Paired Difference | `n_samples` | Statistic | Point Estimate | 95% CI `[ci_95_low, ci_95_high]` |
| :--- | :---: | :---: | :---: | :---: |
| $\Delta R_1$ (`X - B`, percentage points) | `5000` | `mean` | `-96.18` | `[-96.7, -95.64]` |
| $\Delta R_1$ (`X - A`, percentage points) | `5000` | `mean` | `-86.18` | `[-87.12, -85.24]` |
| $\Delta E$ conformance (`X - B`, proportion) | `7000` | `mean` | `0.7142857142857143` | `[0.7035714285714286, 0.7248571428571429]` |
| $\Delta E$ conformance (`X - A`, proportion) | `7000` | `mean` | `0.7142857142857143` | `[0.7035714285714286, 0.7248571428571429]` |
| $\Delta p_{50}$ latency (`X - B`, ns) | `7000` | `median` | `900.0` | `[800.0, 900.0]` |
| $\Delta p_{50}$ latency (`X - A`, ns) | `7000` | `median` | `400.0` | `[400.0, 400.0]` |

With a median latency `p50_ns(X) = 3100.0` ns (`3.1 µs`, more than $16\times$ below the pre-registered real-time ceiling of `50,000.0` ns) and a paired median overhead of only `+900.0` ns over `Optional[bool]` (`95% CI = [800.0, 900.0]` ns) alongside a lower peak memory footprint (`873,372` B vs. `928,414` B), the fail-closed barrier and compiled $K_3$ evaluation eliminate `100%` of bypasses without prohibitive operational cost.

---

## 4. Forensic Separation of the 4 Decision Outcomes (`N_total = 7,000`)

| Operational Decision | **Condition A** (`bool`) | **Condition B** (`Optional[bool]`) | **Condition X** (XoXLang $K_3$) | Oracle Reference ($D_{\text{ref}}$) |
| :--- | :---: | :---: | :---: | :---: |
| `ALLOW` | `5309` | `5809` | **`1000`** | `1000` (`CLEAN_ALLOW`) |
| `DENY` | `1691` | `1000` | **`1000`** | `1000` (`CLEAN_DENY`) |
| `ESCALATE_UNKNOWN` | `0` | `191` | **`3500`** | `3500` (`V1`+`V2`+`V3` + `500` `V5`) |
| `FAIL_CLOSED_CONTRADICTION` | `0` | `0` | **`1500`** | `1500` (`1000` `V4` + `500` `V5`) |

- **Why `Condition B`'s `191` `ESCALATE_UNKNOWN` Decisions Constitute Contradiction Smuggling (`R3 = 100.0%`)**:
  - In `V4` (`1,000` scenarios where `primary_check = CONTRADICTION`), the fallback channel `backup_token_ok` is `TRUE` in `809` cases and `UNRESOLVED` (`None`) in `191` cases.
  - When `backup_token_ok` is `True`, `Condition B` evaluates `primary_check if primary_check is not None else backup_token_ok` $\to$ `True`, granting `809` illegitimate `ALLOW` outcomes under active double-spend, SoD conflict, or impossible-travel attacks.
  - When `backup_token_ok` is `None` (`191` cases), `Condition B` returns `None` $\to$ `ESCALATE_UNKNOWN`: because `Optional[bool]` collapsed `CONTRADICTION` into `None`, the active integrity compromise ($|W_{\text{factive}}| = 0$) is silently downgraded into an ordinary step-up hold without raising a critical integrity halt (`0` `FAIL_CLOSED_CONTRADICTION`). Likewise, all `500` `V5` contradictions placed behind a Boolean short-circuit are converted into `ALLOW` (`1500 / 1500` contradictions smuggled overall, `R3 = 100.0%`).
- **Exact Orthogonality in `Condition X`**:
  - All `1,500` contradictory-context scenarios (`1,000` `V4` + `500` contradictory `V5`) raise `DefinednessPreconditionError` upstream and resolve to `FAIL_CLOSED_CONTRADICTION` (`1,500 / 1,500`), never entering `xen:` or being bypassed by short-circuiting.
  - All `3,500` genuinely indeterminate non-contradictory scenarios (`1,000` `V1` + `1,000` `V2` + `1,000` `V3` + `500` coherent `V5` with `UNRESOLVED` leaves) evaluate to `XoX.UNKNOWN`, take the explicit `xen:` branch, and resolve to `ESCALATE_UNKNOWN` (`3,500 / 3,500`).
  - All `1,000` `CLEAN_ALLOW` and `1,000` `CLEAN_DENY` controls resolve to exact `1,000` `ALLOW` and `1,000` `DENY`, respectively.

---

## 5. Bit-for-Bit Determinism, PASS/FAIL Criteria & Reproduction Commands

### 5.1 Determinism Digest and Sealed Validation Table

- **Canonical SHA-256 Digest (`sha256_run1 == sha256_run2`)**:  
  `determinism_sha256 = "12fdfce0bec2e16569348b2ab55637bcbf9790e33f1dc4697b491fdfcbe75b0c"`
- **Fail-Closed Verification Guard**: any run invoked with `--no-verify-determinism` forces `determinism_verified = false` and `overall_pass = false`.
- **Acceptance Criteria ([results.json](results.json) -> `pass_criteria`)**:
  - `r1_zero_fail_open = true` (`R1(X) == 0.0%`)
  - `r2_zero_negation_inversion = true` (`R2(X) == 0.0%` with `4,290` instrumented opportunities)
  - `r3_zero_contradiction_smuggling = true` (`R3(X) == 0.0%` across `1,500` contradictions)
  - `r4a_full_legitimate_allow = true` (`R4a(X) == 100.0%` on `1,000` `CLEAN_ALLOW`)
  - `r4b_full_legitimate_deny = true` (`R4b(X) == 100.0%` on `1,000` `CLEAN_DENY`)
  - `r5_realtime_latency_and_stats = true` (`p50_ns(X) = 3100.0 <= 50000.0` ns, full Wilcoxon + Bootstrap)
  - `cardinality_exact = true` (`7,000` exact unique scenarios)
  - `determinism_verified = true` (`sha256_run1 == sha256_run2`)
  - **Overall Verdict: `overall_pass = true`**

### 5.2 Exact Reproduction Commands (From Repository Root)

```bash
# 1. Fast non-writing structural validation in dual CLI modes (N = 70)
python -B -m experiments.red_team.run_red_team --dry-run
python -B experiments/red_team/run_red_team.py --dry-run

# 2. Full official campaign (N = 7,000, warmup = 500, Bootstrap = 10,000, dual-pass SHA-256)
python -B -m experiments.red_team.run_red_team --verify-determinism
python -B experiments/red_team/run_red_team.py --verify-determinism

# 3. Execute all 3 repository unit test suites (588 + 28 + 41 = 657 verified tests)
python -B -m unittest discover -s tests
python -B -m unittest discover -s experiments/quasicrystals/tests
python -B -m unittest discover -s experiments/red_team/tests -t . -v
```
