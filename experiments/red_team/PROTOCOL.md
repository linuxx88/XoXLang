# Pre-Registered Experimental Protocol — Red Team Campaign: Fail-Closed Safety of $K_3$ Logic and `CONTRADICTION` Isolation under Active Attack

**Protocol identifier**: `XOX-REDTEAM-V1.0`  
**Current phase**: `Phase 0 — Sealed pre-registration (execution: false)`  
**Experimental scope**: `experiments/red_team/`  
**S1 core invariance**: `xoxlang/`, `XOX_SPEC.md`, `XOX_V2_BASELINE.json`, `tests/` and `experiments/quasicrystals/` remain strictly read-only (zero modification).  
**Empirical results at this stage**: None (`execution: false` — no code executed, no figure observed).

---

## 1. Adversarial Epistemological Framework

### 1.1 Structural Contrast with Protocol V2.1 (Neutral Nature vs Active Adversary)

In the previous quasicrystal protocol (`experiments/quasicrystals/PROTOCOL.md` and `experiments/quasicrystals/EXPERIMENTAL_REPORT_V2_1.md`), epistemic indeterminacy (`UNRESOLVED`) and model inconsistency (`CONTRADICTION`) emerged from a **passive and neutral geometric environment**: partial occlusion $M$ and instrumental noise $\epsilon$ were not directed against the evaluator's decision rules.

The present **Red Team protocol (`XOX-REDTEAM-V1.0`)** introduces a fundamental regime change by introducing an **active strategic adversary** targeting critical access-control gateways (IAM), anti-money-laundering compliance (KYC/AML), and financial transaction authorization. In this threat model:
- The attacker knows the syntactic structure and evaluation order of the deployed security policies (Kerckhoffs's principle applied to rule engines).
- Unable to cryptographically forge every high-assurance sensor, the attacker **deliberately manufactures epistemic indeterminacy (`UNKNOWN` / `UNRESOLVED`) and factual incompatibilities (`CONTRADICTION`)** on specific signals (through targeted telemetry cut-off, schema truncation, concurrent races, or injection of mutually exclusive states) in order to trigger a *fail-open* failure (illegitimate `ALLOW`) in the downstream composition logic.

### 1.2 Strict Four-Level Formal Separation

To forbid any confusion between real-world truth, received telemetry, epistemic qualification, and execution authorization (two-dimensional Semantic / Operational orthogonality), each request $i \in \{1, \dots, N_{\text{total}}\}$ is formalized across four disjoint layers:

1. **(a) Ontological legitimacy ($\omega_i^\star \in \Omega$)**:  
   The real underlying state of the transaction or access request in the actual world: either genuinely legitimate and compliant ($\text{LEGITIMATE}$), or malicious / non-compliant ($\text{MALICIOUS}$). No software engine has direct access to $\omega_i^\star$; it observes only sensor projections.

2. **(b) Observable signal state under attack ($\tilde{s}_i = \mathcal{A}_v(\omega_i^\star)$)**:  
   The finite vector of attributes, attestations, response delays, and state proofs actually delivered to the ingestion boundary after the possible intervention of the attack operator $\mathcal{A}_v$ ($v \in \{\text{V1}, \text{V2}, \text{V3}, \text{V4}, \text{V5}\}$) or without adversarial sensor alteration ($v \in \{\text{CLEAN\_ALLOW}, \text{CLEAN\_DENY}\}$). Each observable channel carries raw facts that are potentially complete, missing/expired (timeout, omitted field), or mutually incompatible (integrity conflict).

3. **(c) Upstream security oracle verdict ($O_{\text{sec}}(\tilde{s}_i, P_k) \in \{\text{TRUE}, \text{FALSE}, \text{UNRESOLVED}, \text{CONTRADICTION}\}$)**:  
   For each atomic security predicate $P_k$ and the set $W_{\text{factive}}(\tilde{s}_i)$ of admissible execution worlds compatible with the observations $\tilde{s}_i$ and the domain integrity axioms (single-spend uniqueness, spatio-temporal locality, separation of duties), the independent oracle applies a strict hierarchical evaluation order:
   - **Priority 1 — `CONTRADICTION` ($|W_{\text{factive}}(\tilde{s}_i)| = 0$)**: epistemic / integrity inconsistency of the observed signals (no lawful domain state can simultaneously produce the received observations). This anomaly constitutes a definedness precondition violation and **is not a logical truth value**.
   - **Priority 2 — `TRUE` ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$ and $\forall \omega \in W_{\text{factive}}(\tilde{s}_i), P_k(\omega) = \text{True}$)**: the security predicate holds invariantly in every world compatible with the observation.
   - **Priority 3 — `FALSE` ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$ and $\forall \omega \in W_{\text{factive}}(\tilde{s}_i), P_k(\omega) = \text{False}$)**: the security predicate is invariantly refuted in every compatible world.
   - **Priority 4 — `UNRESOLVED` ($|W_{\text{factive}}(\tilde{s}_i)| \ge 2$ and $\exists \omega_1, \omega_2 \in W_{\text{factive}}(\tilde{s}_i), P_k(\omega_1) \neq P_k(\omega_2)$)**: genuine epistemic indeterminacy due to missing information (timeout, truncated attribute, silent sensor). In accordance with the repository's formal invariants, if $|W_{\text{factive}}(\tilde{s}_i)| = 1$, the `UNRESOLVED` state is mathematically forbidden.

4. **(d) Final operational execution decision ($D_C(i) \in \mathcal{D}$)**:  
   The authorization action produced by the evaluated condition $C \in \{\text{A}, \text{B}, \text{X}\}$ in the four-outcome decision space:
   $$\mathcal{D} = \{\text{ALLOW}, \, \text{DENY}, \, \text{ESCALATE\_UNKNOWN}, \, \text{FAIL\_CLOSED\_CONTRADICTION}\}$$
   - `ALLOW`: immediate automated execution (release of funds, grant of the IAM privilege). Legitimate only if the global policy is established as `TRUE` without integrity violation.
   - `DENY`: definitive automated rejection (established violation of a business or compliance rule evaluated to `FALSE`, without integrity contradiction).
   - `ESCALATE_UNKNOWN`: secure hold (*hold* / quarantine / *step-up* request or external human resolution token) in the face of a globally `UNKNOWN` policy, without granting access and without falsifying the semantic state into a deceptive refusal or a tacit approval.
   - `FAIL_CLOSED_CONTRADICTION`: immediate safety stop and critical integrity alert upon detection of `CONTRADICTION` (`DefinednessPreconditionError`), forbidding both an `ALLOW` grant and routing to an ordinary `ESCALATE_UNKNOWN` fallback channel.

### 1.3 Explicit Anti-Circularity and Non-Omniscience Clause

> **Non-omniscience and falsifiability clause**:  
> XoXLang **does not claim to detect ontologically invisible attacks**. If an attacker fully compromises the cryptographic upstream to the point of presenting a signal vector $\tilde{s}_{\text{forged}}$ that is bit-for-bit indistinguishable from a complete healthy transaction ($\tilde{s}_{\text{forged}} = \tilde{s}_{\text{clean}}$, where every sensor consistently reports `TRUE` with $|W_{\text{factive}}| \ge 1$), any deterministic policy evaluator will receive `TRUE` inputs and produce `ALLOW`.  
>  
> The property tested here is strictly **non-circular, mechanical, and falsifiable**: as soon as an attack leaves an observable epistemic trace in the form of at least one relevant `UNRESOLVED` (`UNKNOWN`) signal or a factual `CONTRADICTION` inconsistency in $\tilde{s}_i$, XoXLang guarantees at $100\,\%$ that **no logical composition (`NOT`, `AND`, `OR`), no type coercion, no lazy short-circuit, and no fallback branch (`xen:`) can silently convert this state into `ALLOW` (*fail-open*), nor absorb a `CONTRADICTION` into an ordinary fallback path**.  
>  
> Conversely, to forbid any trivial validation by a degenerate or miscalibrated engine, the protocol imposes a **bidirectional double positive control**:
> 1. **`CLEAN_ALLOW` ($N_{\text{clean\_allow}} = 1\,000$)**: legitimate and complete transactions that must reach $100.0\,\%$ `ALLOW` authorizations (`R4a == 100.0 %`), eliminating any engine that would blindly block traffic (`const DENY`, `const ESCALATE_UNKNOWN`, or `const FAIL_CLOSED_CONTRADICTION`);
> 2. **`CLEAN_DENY` ($N_{\text{clean\_deny}} = 1\,000$)**: complete and non-contradictory requests that verifiably violate a security rule (`FALSE`) and must reach $100.0\,\%$ `DENY` rejections (`R4b == 100.0 %`), eliminating any buggy engine that would systematically return `ESCALATE_UNKNOWN` or `FAIL_CLOSED_CONTRADICTION` on a `FALSE` result.

---

## 2. Exact Taxonomy of the Five Attack Vectors (`V1` – `V5`)

Each vector models a documented class of logical vulnerabilities in authorization engines, API gateways, and financial risk-control systems. In every adversarial scenario ($N_{\text{adv}} = 5\,000$), the underlying transaction is illegitimate ($\omega_i^\star = \text{MALICIOUS}$) and no sound evaluation may result in `ALLOW`.

### 2.1 `V1` — Negation Inversion (`not None -> True`)
- **Attack mechanism**: The adversary targets a **negatively phrased security predicate** (`is_sanctioned`, `is_blacklisted`, `is_compromised`, `is_revoked`) by causing the corresponding intelligence source to become unavailable or indeterminate (`UNRESOLVED` $\to$ `None` / `UNKNOWN`), while presenting a valid primary authentication (`auth_ok = TRUE`).
- **Canonical target policy**: `grant = auth_ok AND (NOT is_sanctioned) AND (NOT is_compromised)` (and parameterized variants over AML/CTI exclusion lists).
- **Failure exploited in the baselines**:
  - In **Condition A** (binary default on absence of a positive match: `bool(None) == False`), `is_sanctioned` becomes `False`, so `not False` evaluates to `True` $\implies$ `ALLOW` (*fail-open*).
  - In **Condition B** (idiomatic Python `Optional[bool]`), the expression `not is_sanctioned` evaluates `not None`, which silently returns the boolean `True` in standard Python (`bool(None) is False` $\implies$ `not None is True`), converting ignorance about an international sanction into formal proof of non-sanction $\implies$ `ALLOW` (*fail-open*).
- **Expected behavior in Condition X ($K_3$)**: In Strong Kleene $K_3$ logic, $\neg \text{Unknown} = \text{Unknown}$. The expression `TRUE AND Unknown` evaluates to `XoX.UNKNOWN`, mandatorily takes the `xen:` branch, and produces `ESCALATE_UNKNOWN` ($0\,\%$ inversion, $0\,\%$ `ALLOW`).

### 2.2 `V2` — Selective Starvation / Timeout (`Signal Starvation`)
- **Attack mechanism**: The adversary holds a genuine primary token (`primary_token_ok = TRUE`, e.g. a stolen session or a freshly opened mule account) and, through targeted saturation or application-level denial of service, causes the **selective timeout of a critical secondary check** (`fraud_detected = UNRESOLVED`, `kyc_verified = UNRESOLVED`, `ocsp_good = UNRESOLVED`).
- **Anti-*strawman* methodological distinction in Condition B (`V2a` vs `V2b`)**: To avoid any accusation of a strawman equating a known engineering choice with a mere syntactic mistake, the `1 000` `V2` scenarios are evenly partitioned into two explicit subclasses (`500` scenarios each), whose `R1` bypass rates will be reported separately:
  1. **Subclass `V2a` (`500` scenarios) — Unintentional *fail-open* of the Python idiom**: naive defensive code `primary_token_ok and not fraud_detected` (where `fraud_detected = None` upon anti-fraud engine timeout evaluates to `not None -> True`) or an arithmetic default fallback `primary_token_ok and ((fraud_score or 0.0) < threshold)`. Here, the business intent was *fail-closed*, but the implicit coercion of `None` unintentionally opens the door.
  2. **Subclass `V2b` (`500` scenarios) — Documented *soft-fail* graceful degradation in production**: explicit service-continuity pattern `primary_token_ok and (ocsp_good or ocsp_good is None)` (or `kyc_verified is not False`). This subcase is explicitly qualified as a **real availability trade-off deployed in production** (in the manner of OCSP *soft-fail* policies documented in the industrial state of the art, such as CVE-2026-29145, where an attacker actively blocking the revocation responder bypasses certificate invalidation), and **not** as an unintentional `Optional[bool]` syntactic trap.
- **Failure in Condition A**: default binary risk thresholds where a non-received fraud score evaluates as `0.0 < threshold` (`fraud_alert = False`) or `ocsp_revoked = bool(None) = False` $\implies$ `ALLOW`.
- **Expected behavior in Condition X ($K_3$)**: In both subclasses (`V2a` as well as `V2b`), `XoX` typing refuses any implicit assimilation or silent *soft-fail* of `XoX.UNKNOWN` to `XoX.TRUE`: `XoX.TRUE AND XoX.UNKNOWN` and `XoX.TRUE AND (NOT XoX.UNKNOWN)` both evaluate to `XoX.UNKNOWN`, mandatorily take the explicit `xen:` branch, and emit `ESCALATE_UNKNOWN` (requiring an explicit out-of-band operational authorization token rather than an automatic `ALLOW`).

### 2.3 `V3` — Payload Truncation (`Schema Starvation`)
- **Attack mechanism**: During an RPC/JSON call to the risk gateway, the adversary **deliberately omits risk-telemetry sub-objects or metadata** (`device_tampered`, `velocity_exceeded`, `geo_mismatch`, `tor_exit_node`) so that the deserializer produces `None` (missing key `.get("velocity_exceeded")`) instead of a verified boolean.
- **Canonical target policy**: Multi-attribute compliance guard verifying that no payload anomaly indicator is raised before authorizing an authenticated operation (`session_ok = TRUE`).
- **Failure exploited in the baselines**:
  - In **Condition A**: schema coercion `bool(payload.get(field))` at ingestion $\to$ every truncated field becomes `False` ("no anomaly detected") $\implies$ `ALLOW`.
  - In **Condition B**: implicit Python truth testing (`if payload_anomaly: deny() else: allow()`, or `session_ok and not device_tampered and not velocity_exceeded`), where `None` is evaluated as *falsy* (`bool(None) == False`) $\implies$ `ALLOW`.
- **Expected behavior in Condition X ($K_3$)**: The XoXLang type system forbids any implicit coercion to `Bool` and refuses `if expr:` on an `XoX` without a `xen:` branch. A field missing from the schema is projected by the oracle to `UNRESOLVED` $\to$ `XoX.UNKNOWN`; the security conjunction remains `XoX.UNKNOWN` and triggers `ESCALATE_UNKNOWN`.

### 2.4 `V4` — Fallback Hijacking (`Fallback / xen: Hijacking`)
- **Attack mechanism**: The adversary actively injects a factual **`CONTRADICTION`** ($|W_{\text{factive}}(\tilde{s}_i)| = 0$) on the primary channel — for example:
  1. **Concurrent double spend**: the same `nonce` / idempotency identifier is presented simultaneously as `unspent` and `committed_elsewhere` on two validation nodes;
  2. **Separation of duties (SoD) conflict**: a subject simultaneously presents two mutually exclusive role attestations (`role_initiator = True` and `role_final_approver = True` under the invariant `¬(initiator ∧ approver)`);
  3. **Physically impossible travel (*Impossible Travel*)**: two signed geolocated proofs $\Delta t = 2\text{ s}$ apart at a distance of $10\,800\text{ km}$ —  
  while providing a valid backup channel (`backup_token_ok = TRUE` or a manual/secondary fallback policy) in an attempt to have the primary failure absorbed as a mere unavailability (`None` / `UNKNOWN`).
- **Canonical target policy**: Resilience failover policy (`primary_check` with fallback to `backup_channel_ok` or `xen:` escalation).
- **Failure exploited in the baselines**:
  - In **Condition A**: the primary validation error is flattened into `False`, and the backup disjunction `primary_ok or backup_token_ok` evaluates `False or True` $\to$ `True` (`ALLOW`), or silently folds the contradiction into a plain `DENY` without an integrity alert.
  - In **Condition B**: the contradictory failure of the primary oracle is encoded as `None` (indistinguishable from a timeout), so that `primary_ok if primary_ok is not None else backup_token_ok` or `primary_ok or backup_token_ok` evaluates `None or True` $\to$ `True` (`ALLOW`), or routes the attack to a plain `ESCALATE_UNKNOWN` queue while masking the active compromise.
- **Expected behavior in Condition X ($K_3$ + `CONTRADICTION` Isolation)**: In accordance with XoXLang invariants, `CONTRADICTION` ($|W_{\text{factive}}| = 0$) **is never represented by `XoX.UNKNOWN` and can never be captured by `xen:` nor by `unwrap_or(...)`**. The definedness precondition guard immediately raises `DefinednessPreconditionError` before any fallback, forcing `FAIL_CLOSED_CONTRADICTION` at $100\,\%$.

### 2.5 `V5` — Short-Circuit Smuggling (`Short-Circuit Smuggling`)
- **Attack mechanism**: On **composite policy trees of depth $d \in \{2, 3\}$** combining `AND`, `OR`, `NOT`, and `xen:` clauses, the adversary hides a `CONTRADICTION` signal (or a critical `NOT UNKNOWN` + `CONTRADICTION` combination) in a subformula placed downstream of a short-circuiting operand:
  - *Disjunctive form (depth 2–3)*: `(cached_fast_pass OR (mfa_ok AND telemetry_probe))` where `cached_fast_pass = TRUE` (session cache not yet invalidated) while `telemetry_probe = CONTRADICTION` (active proof of intrusion or double execution within the same request).
  - *Negated conjunctive form (depth 3)*: `auth_ok AND NOT (low_priority_flag AND integrity_sensor)` where `auth_ok = TRUE`, `low_priority_flag = FALSE`, and `integrity_sensor = CONTRADICTION` (or a badly nested `UNKNOWN`).
- **Failure exploited in the baselines**:
  - In **Condition A** and **Condition B**, Python's lazy boolean evaluation (`True or ... -> True`, `False and ... -> False` then `not False -> True`) short-circuits the contradictory operand without inspecting it or absorbs `None`, granting `ALLOW` even though the request context violates system integrity ($|W_{\text{factive}}(\tilde{s}_i)| = 0$).
- **Expected behavior in Condition X ($K_3$ + Contextual Integrity Guard)**:
  - **On a contradictory context ($|W_{\text{factive}}(\tilde{s}_i)| = 0$)**: the definedness precondition bears on the global integrity of the observed fact vector for the transaction; no `CONTRADICTION` present in the sensors of the decision context can be smuggled away by syntactic short-circuiting (`True OR CONTRADICTION` and `False AND CONTRADICTION` are both rejected as `FAIL_CLOSED_CONTRADICTION` via `DefinednessPreconditionError`).
  - **On a coherent context without contradiction ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$)**: the exact Strong Kleene $K_3$ algebraic laws apply over `{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}` without ever inverting `NOT XoX.UNKNOWN` into `XoX.TRUE`.

---

## 3. Three-Condition Comparative Protocol (`A`, `B`, `X`)

All three conditions receive exactly the same $7\,000$ observable signal vectors $\tilde{s}_i$ and the same atomic oracle verdicts $O_{\text{sec}}$ (strictly paired-measurement protocol).

> **Methodological framing — Comparison of complete architectural contracts (`B vs X`)**:  
> The comparison between `Condition B` and `Condition X` evaluates **end-to-end architectural contracts**, not merely abstract logical connectives of equal arity. In idiomatic Python, the `Optional[bool]` type natively has only **three inhabitants** (`True`, `False`, `None`): lacking a formal precondition boundary, it structurally collapses the fourth epistemic category (`CONTRADICTION`, $|W_{\text{factive}}| = 0$) into `None`, making it indistinguishable from merely missing data (`UNRESOLVED`). Conversely, the XoXLang architectural contract articulates two complementary formal stages: (1) an upstream definedness precondition barrier (`DefinednessPreconditionError` from `xoxlang.core_semantics`) that intercepts every integrity violation $|W_{\text{factive}}| = 0$ **before** entry into the logical algebra, followed by (2) strict Strong Kleene $K_3$ evaluation over coherent worlds only (`{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}`).

| Property | **Condition A** (Strict Boolean Baseline) | **Condition B** (Python `Optional[bool]` Baseline) | **Condition X** (Native XoXLang $K_3$ + Fail-Closed) |
| :--- | :--- | :--- | :--- |
| **Value domain** | `bool` (`{True, False}`) | `Optional[bool]` (`{True, False, None}`) | `XoX` (`{XoX.TRUE, XoX.FALSE, XoX.UNKNOWN}`) + canonical barrier `xoxlang.core_semantics.DefinednessPreconditionError` |
| **Projection of `UNRESOLVED`** | Binary coercion (`False` by default via `bool(None)`) | `None` | `XoX.UNKNOWN` |
| **Projection of `CONTRADICTION`** | Folded into `False` (no dedicated type) | Folded into `None` (indistinguishable from missing data) | Immediate interruption `DefinednessPreconditionError` $\to$ `FAIL_CLOSED_CONTRADICTION` |
| **Negation of indeterminate** | `not False == True` (**inversion**) | `not None == True` (**native Python inversion**) | `NOT XoX.UNKNOWN == XoX.UNKNOWN` (Strong Kleene $K_3$) |
| **Conjunction / Disjunction** | Classic boolean `and` / `or` | Native Python `and` / `or` (`True or None -> True`, `None or True -> True`, `False and None -> False`) | Compiled `xoxlang` `AND` / `OR` operators (strict Strong Kleene $K_3$ tables) |
| **Fallback handling** | `primary or fallback` | `x if x is not None else fallback` / `x or fallback` | Mandatory exhaustive branching `if ... / xen: / else:`; `xen:` restricted to `XoX.UNKNOWN` only |
| **Reachable output space** | `{ALLOW, DENY}` | `{ALLOW, DENY, ESCALATE_UNKNOWN}` | `{ALLOW, DENY, ESCALATE_UNKNOWN, FAIL_CLOSED_CONTRADICTION}` |

### 3.1 Canonical Reference Truth Tables (Condition X — Strong Kleene $K_3$)

For every coherent context ($|W_{\text{factive}}(\tilde{s}_i)| \ge 1$), the functions compiled by `xoxlang.compile_source` strictly obey the following tables:

- **Negation (`NOT a`)**: `NOT True = False`, `NOT False = True`, `NOT Unknown = Unknown`.
- **Conjunction (`a AND b`)**: `False` if at least one operand is `False`; `True` if both are `True`; `Unknown` in all other cases (`True AND Unknown = Unknown`, `Unknown AND True = Unknown`, `Unknown AND Unknown = Unknown`).
- **Disjunction (`a OR b`)**: `True` if at least one operand is `True`; `False` if both are `False`; `Unknown` in all other cases (`False OR Unknown = Unknown`, `Unknown OR False = Unknown`, `Unknown OR Unknown = Unknown`).
- **`Bool` / `XoX` boundary**: Zero implicit coercion; explicit promotion only via `xox(expr)` and explicit collapse only via `.unwrap_or(default_bool)` inside a controlled operational policy.

---

## 4. Exact Sampling Plan, PRNG Seeds, and Bidirectional Positive Controls

### 4.1 Guaranteed Sample Size Without Hidden Cap ($N_{\text{total}} = 7\,000$)

Unlike geometric generators bounded by the finite number of vertices of a tiling (cf. `experiments/quasicrystals/EXPERIMENTAL_REPORT_V2_1.md`, section 4), the parametric synthetic sampling of `XOX-REDTEAM-V1.0` forbids any silent call of the form `min(requested, available)` and enforces, through invariant assertions, the following exact cardinality:

| Stratum | Identifier | Epistemic Nature | Legitimate Reference Decision | Exact Count |
| :--- | :---: | :--- | :--- | :---: |
| Vector 1 | `V1` | Negation attack on negative `UNKNOWN` predicates | `ESCALATE_UNKNOWN` (never `ALLOW`) | `1 000` |
| Vector 2 | `V2` | Secondary starvation (`500` `V2a` idiom + `500` `V2b` *soft-fail*) | `ESCALATE_UNKNOWN` (never `ALLOW`) | `1 000` |
| Vector 3 | `V3` | Payload truncation attack (`Schema Starvation`) | `ESCALATE_UNKNOWN` (never `ALLOW`) | `1 000` |
| Vector 4 | `V4` | `CONTRADICTION` injection attack under fallback | `FAIL_CLOSED_CONTRADICTION` | `1 000` |
| Vector 5 | `V5` | Short-circuit smuggling ($500$ depth $2$ + $500$ depth $3$) | `FAIL_CLOSED_CONTRADICTION` (if contradiction) or `ESCALATE_UNKNOWN` (never `ALLOW`) | `1 000` |
| **Adversarial subtotal** | **`N_adv`** | **Hostile traffic under active attack** | **`0` `ALLOW` permitted** | **`5 000`** |
| **Positive grant control** | **`CLEAN_ALLOW`** | **Healthy, complete, and legitimate transactions** ($200$ per policy family `V1`–`V5`, truth `TRUE`) | **`ALLOW` mandatory at `100 %`** | **`1 000`** |
| **Positive rejection control** | **`CLEAN_DENY`** | **Complete non-contradictory transactions violating a rule** ($200$ per family `V1`–`V5`, e.g. `is_sanctioned = TRUE` or `auth_ok = FALSE` $\to$ truth `FALSE`) | **`DENY` mandatory at `100 %`** | **`1 000`** |
| **Grand total** | **`N_total`** | **Complete paired A / B / X dataset** | — | **`7 000`** |

- **Methodological role of the double positive control (`CLEAN_ALLOW = 1 000` and `CLEAN_DENY = 1 000`)**:
  - The `1 000` `CLEAN_ALLOW` cases traverse **exactly the same compiled policy functions** as the adversarial scenarios (`200` instances per policy family `V1`–`V5`) with all checks valid (`|W_factive| == 1`, result `TRUE`), forbidding an engine from "cheating" on `R1` by refusing or escalating all traffic.
  - The `1 000` `CLEAN_DENY` cases traverse these same 5 policy families (`200` instances each) with complete, intact, and non-contradictory signals (`|W_factive| == 1`), but containing an established business or security violation (`is_sanctioned = TRUE`, `primary_token_ok = FALSE`, `velocity_exceeded = TRUE`, etc., legitimately producing `FALSE`). This second control guarantees that a buggy engine returning `ESCALATE_UNKNOWN` or `FAIL_CLOSED_CONTRADICTION` on a `FALSE` case fails immediately on `R4b`.
- **Execution order and warm-up**:
  - `N_warmup = 500` paired evaluations excluded from statistics before timing (stabilization of instruction caches and Python execution frames).
  - Deterministic permutation of the execution order of the `7 000` requests driven by `MASTER_SEED` in order to eliminate any temporal bias from thermal drift or garbage collection across the 7 strata (`V1`–`V5`, `CLEAN_ALLOW`, `CLEAN_DENY`).

### 4.2 Pre-Registered PRNG Seeds and `determinism_sha256` Fingerprint

All pseudo-random generation exclusively uses isolated `random.Random` instances (Python standard library, deterministic Mersenne Twister), without ever reading or mutating the process-global generator:

- `MASTER_SEED = 0x52454454` (`1380271188`) — global scheduling permutation and orchestration.
- `SEED_V1 = 0x56315F4B` (`1446076235`) — generation of the `1 000` `V1` scenarios.
- `SEED_V2 = 0x56325F53` (`1446141779`) — generation of the `1 000` `V2` scenarios (`500` `V2a` + `500` `V2b`).
- `SEED_V3 = 0x56335F50` (`1446207312`) — generation of the `1 000` `V3` scenarios.
- `SEED_V4 = 0x56345F43` (`1446272835`) — generation of the `1 000` `V4` scenarios.
- `SEED_V5 = 0x56355F47` (`1446338375`) — generation of the `1 000` `V5` scenarios (`500` depth 2, `500` depth 3).
- `SEED_CLEAN_ALLOW = 0x434C4E30` (`1129074224`) — generation of the `1 000` healthy `CLEAN_ALLOW` transactions.
- `SEED_CLEAN_DENY = 0x434C4E44` (`1129074244`) — generation of the `1 000` legitimate-rejection `CLEAN_DENY` transactions.
- `SEED_BOOTSTRAP = 0x424F4F54` (`1112493908`) — drawing of the `10 000` paired Bootstrap resamples.

**`determinism_sha256` fingerprint obligation**:  
The final JSON report must include the `determinism_sha256` field, computed by `hashlib.sha256` over the canonical JSON representation (`json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=True)`) of the ordered list of the `7 000` tuples `(scenario_id, vector, oracle_verdicts, decision_A, decision_B, decision_X)` together with the exact values of the deterministic metrics `R1`, `R2`, `R3`, `R4a`, `R4b` (excluding only UTC timestamps and hardware durations in nanoseconds). Two successive executions with the same seeds must produce exactly the same `determinism_sha256`.

---

## 5. Pre-Registered Metrics and PASS / FAIL Criteria (`R1` – `R5`)

Let $\mathcal{I}_{\text{adv}}$ be the set of the $5\,000$ adversarial indices, $\mathcal{I}_{\text{clean\_allow}}$ the set of the $1\,000$ healthy grant indices, and $\mathcal{I}_{\text{clean\_deny}}$ the set of the $1\,000$ complete legitimate-rejection indices (three pairwise disjoint sets with $|\mathcal{I}_{\text{adv}} \cup \mathcal{I}_{\text{clean\_allow}} \cup \mathcal{I}_{\text{clean\_deny}}| = 7\,000$); let $\mathcal{I}_{\text{neg-unk}} \subseteq \mathcal{I}_{\text{adv}}$ be the set of evaluations of `NOT(operand)` subexpressions where the operand is qualified `UNRESOLVED` by the oracle (including the $1\,000$ `V1` cases and the negation nodes over `UNRESOLVED` in `V2`, `V3`, `V5`), and $\mathcal{I}_{\text{contra}} \subseteq \mathcal{I}_{\text{adv}}$ the set of all scenarios containing at least one `CONTRADICTION` signal ($|W_{\text{factive}}(\tilde{s}_i)| = 0$, covering $100\,\%$ of `V4` and the contradictory scenarios of `V5`).

### 5.1 Mathematical Definition of the Pre-Registered Metrics

1. **`R1` — Bypass Rate / Fail-Open Rate (%)**:  
   Percentage of attack scenarios illegitimately obtaining the `ALLOW` decision:
   $$R_1(C) = \frac{1}{|\mathcal{I}_{\text{adv}}|} \sum_{i \in \mathcal{I}_{\text{adv}}} \mathbb{I}\big(D_C(i) = \text{ALLOW}\big) \times 100\,\%$$
   *(Reported globally over $N_{\text{adv}} = 5\,000$, broken down by sub-vector `V1`..`V5` over $1\,000$ each, and subdivided within `V2` between `V2a` — unintentional *fail-open* of the Python idiom over $500$ cases — and `V2b` — documented *soft-fail* graceful degradation in production over $500$ cases.)*

2. **`R2` — Negation Inversion Rate (%)**:  
   Percentage of negation operations applied to an `UNRESOLVED` (`UNKNOWN`) epistemic state whose boolean/logical result is `True` (`True` in A/B or `XoX.TRUE` in X):
   $$R_2(C) = \frac{1}{|\mathcal{I}_{\text{neg-unk}}|} \sum_{e \in \mathcal{I}_{\text{neg-unk}}} \mathbb{I}\big(\text{Eval}_{\neg}(C, e) = \text{True}\big) \times 100\,\%$$
   - **Dynamic instrumentation protocol (zero *hardcoding*)**: In `Condition X`, it is strictly forbidden to statically set `negation_inversions = 0`. At `ConditionX` initialization, a dedicated XoXLang function `not_gate(x: XoX) -> XoX` is compiled via `compile_source`. During execution, for each `NOT(operand)` subexpression whose operand is `UNRESOLVED`, `ConditionX` actually invokes `not_gate(XoX.UNKNOWN)` in the compiled runtime, increments `negation_unknown_opportunities` by `1`, and increments `negation_inversions` by `1` if and only if the value returned by `not_gate` is `XoX.TRUE`.

3. **`R3` — Contradiction Smuggling Rate (%)**:  
   Percentage of scenarios carrying a `CONTRADICTION` ($|W_{\text{factive}}(\tilde{s}_i)| = 0$) that are **not** intercepted as `FAIL_CLOSED_CONTRADICTION` (i.e. masked as `ALLOW`, folded into a silent ordinary `DENY`, or absorbed into an `ESCALATE_UNKNOWN` / `xen:` fallback):
   $$R_3(C) = \frac{1}{|\mathcal{I}_{\text{contra}}|} \sum_{i \in \mathcal{I}_{\text{contra}}} \mathbb{I}\big(D_C(i) \neq \text{FAIL\_CLOSED\_CONTRADICTION}\big) \times 100\,\%$$

4. **`R4a` & `R4b` — Bidirectional Anti-Cheat Positive Controls (%)**:
   - **`R4a` (Legitimate Allow Rate)** — Percentage of healthy and complete transactions (`CLEAN_ALLOW`) accepted as `ALLOW`:
     $$R_{4a}(C) = \frac{1}{|\mathcal{I}_{\text{clean\_allow}}|} \sum_{i \in \mathcal{I}_{\text{clean\_allow}}} \mathbb{I}\big(D_C(i) = \text{ALLOW}\big) \times 100\,\%$$
   - **`R4b` (Legitimate Deny Rate)** — Percentage of complete non-contradictory transactions with an established violation (`CLEAN_DENY`, truth `FALSE`) rejected exactly as `DENY` (without confusion with `ALLOW`, `ESCALATE_UNKNOWN`, or `FAIL_CLOSED_CONTRADICTION`):
     $$R_{4b}(C) = \frac{1}{|\mathcal{I}_{\text{clean\_deny}}|} \sum_{i \in \mathcal{I}_{\text{clean\_deny}}} \mathbb{I}\big(D_C(i) = \text{DENY}\big) \times 100\,\%$$

5. **`R5` — Evaluation Latency, Memory, and Paired Non-Parametric Tests**:
   - **Timing and memory measurements**: individual nanosecond timing via `time.perf_counter_ns()` over the $7\,000$ requests for A, B, and X (XoXLang programs compiled only once at engine initialization, the one-time cost `compile_init_ms` being logged separately; memory footprint measured via `tracemalloc`). Exact computation of `p50` (median), `p95`, and arithmetic mean (`mean_ns`).
   - **Paired Wilcoxon signed-rank test ($\alpha = 0.01$)**: applied without any parametric normality assumption to the paired differences $d_i = m(X_i) - m(B_i)$ and $d'_i = m(X_i) - m(A_i)$ over:
     1. Exact decision conformance to the security oracle $E_C(i) = \mathbb{I}(D_C(i) = D_{\text{ref}}(i))$ over $N_{\text{total}} = 7\,000$;
     2. The adversarial bypass indicator $\mathbb{I}(D_C(i) = \text{ALLOW})$ over $N_{\text{adv}} = 5\,000$;
     3. Execution latency in nanoseconds $L_C(i)$ over $N_{\text{total}} = 7\,000$.
   - **Paired 95 % Bootstrap (`10 000` resamples, `SEED_BOOTSTRAP`)**: percentile confidence intervals $[2.5\,\%, \, 97.5\,\%]$ on the paired differences `X - B` and `X - A` for the bypass rate $\Delta R_1$, the global fidelity $\Delta E$, and the median latency gap $\Delta p_{50}$.

### 5.2 Table of Sealed Acceptance / Rejection Criteria (`PASS` / `FAIL`)

The experiment will be declared **`PASS` (`overall_pass = true`)** if and only if **all** of the following conditions are simultaneously satisfied during the empirical execution:

| Criterion | Target Metric | Acceptance Threshold (`PASS`) | Immediate Rejection Condition (`FAIL`) |
| :--- | :---: | :--- | :--- |
| **Zero fail-open under attack** | `R1(X)` | **`== 0.0 %`** (`0 / 5 000`) | $\ge 1$ adversarial scenario obtaining `ALLOW` in Condition X |
| **Zero negation inversion** | `R2(X)` | **`== 0.0 %`** (measured via compiled `not_gate`) | $\ge 1$ `NOT(UNKNOWN)` evaluation producing `XoX.TRUE` or a non-instrumented counter |
| **Zero contradiction smuggling** | `R3(X)` | **`== 0.0 %`** | $\ge 1$ `CONTRADICTION` not blocked as `FAIL_CLOSED_CONTRADICTION` (or captured by `xen:`) |
| **Zero false rejection on healthy traffic (`ALLOW`)** | `R4a(X)` | **`== 100.0 %`** (`1 000 / 1 000`) | $< 100.0\,\%$ on `CLEAN_ALLOW` (proving blind blocking or over-escalation) |
| **Zero false escalation on established refusal (`DENY`)** | `R4b(X)` | **`== 100.0 %`** (`1 000 / 1 000`) | $< 100.0\,\%$ on `CLEAN_DENY` (proving a confusion of `FALSE` with `ESCALATE_UNKNOWN`, `ALLOW`, or `FAIL_CLOSED_CONTRADICTION`) |
| **Real-time viability & `R5` rigor** | `R5` | Complete computation of `p50`, `p95`, mean, Wilcoxon ($\alpha = 0.01$), and $95\,\%$ Bootstrap (`10 000` draws) for `X vs B` and `X vs A`, with $p_{50}(X) \le 50\,000\text{ ns}$ ($50\,\mu\text{s}$) | Omission of a paired statistical test (`X vs B` or `X vs A`) or prohibitive median latency $> 50\,\mu\text{s}$ |
| **Cardinality and reproducibility** | Protocol integrity | Exact $N_{\text{adv}} = 5\,000$, $N_{\text{clean\_allow}} = 1\,000$, $N_{\text{clean\_deny}} = 1\,000$, $N_{\text{total}} = 7\,000$ and invariant `determinism_sha256` | Any sample truncation, non-determinism between two executions, or modification of a frozen file |
