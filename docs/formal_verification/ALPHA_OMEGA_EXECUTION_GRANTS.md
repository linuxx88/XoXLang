# Alpha-Omega Formal Verification: Execution Grants, Multi-Authority Invariants, and SAFE Python Reference Implementation

## 1. Executive Overview

In distributed and epistemic systems, an autonomous agent or execution engine frequently encounters scenarios where observations from multiple sources do not converge on a single outcome. In XoXLang, this state of epistemic underdetermination evaluates to `UNKNOWN` under Strong Kleene logic ($K_3$). While reasoning can remain indeterminate indefinitely, physical or external operational systems (such as financial transactions, resource allocation, or external API side-effects) cannot execute "unknown" operations: an operational action must either execute with concrete parameters or not execute at all.

This creates a fundamental tension: **How can a system safely authorize concrete execution under epistemic uncertainty without either fabricating truth or falling victim to Time-of-Check to Time-of-Use (TOCTOU), cross-authority leaks, and replay vulnerabilities?**

The **Alpha-Omega Model** (implemented formally in `experiments/tla/MC.tla` and lowered to Python in `experimental/safe/execution_grant.py` under the experimental SAFE layer O0) is classified as a **local epistemic capability gate**. It addresses this challenge by introducing a formal capability mechanism—the **Execution Grant**—governed by strict operational protocols:
1. **Epistemic Ambiguity**: When multiple carrier contexts offer divergent observation paths for an event, the event's truth value remains `UNKNOWN`.
2. **Operational Resolution**: An authorized external authority can issue a scoped **Resolution Token** choosing an operational path for that event.
3. **Execution Grant Issuance**: Upon application of the resolution token, an ephemeral **Execution Grant** is created, statefully bound to the exact snapshot of supporting evidence (**Evidence Fingerprint**), issuing authority, authority epoch, and context.
4. **Synchronous Purge Filter**: If any aspect of the underlying evidence changes (new divergent paths emerge, negative evidence excludes the path, or the authority is revoked or advances epoch), the grant is synchronously excluded via the atomic `ValidGrants` filter *before* execution can take place.
5. **Multi-Authority & Multi-Context Isolation**: Grants issued by an authority in a given context cannot be hijacked, executed, or reused by another authority or in another context.
6. **Single-Shot Consumption**: Executing an event atomically consumes the grant, preventing reuse, double execution, or unearned authorization.

---

## 2. Scope, Layer Boundary, and Non-Claims

### 2.1 Layer Boundaries and Architectural Isolation
- **Classification**: Alpha-Omega functions strictly as a **local epistemic capability gate** within the operational domain. It acts as an operational barrier (gate) mediating actions under local epistemic uncertainty.
- **Language Core S1 (`xoxlang/`) — Status: `DESIGN_FREEZE`**: The Alpha-Omega model has **zero authority** over the core language semantics. It does not alter, extend, or interact with Strong Kleene $K_3$ logic, AST parsing, compiler lowering, or boolean type isolation governed by `DEC-S1-CORE-FREEZE-001`.
- **SAFE Layer O0 (`experimental/safe/`) & Research (`experiments/tla/`)**: The Alpha-Omega model lives strictly within the operational authority layer (O-dimension) and formal research experiments. It models capability tokens, authorization epochs, and runtime execution barriers.

### 2.2 Explicit Non-Claims
1. **Not Semantic Truth**: An `ExecutionGrant` is an operational authorization to take an action; it is **never semantic truth**. Granting permission to execute along a given path does **not** assert that the chosen path is universally or factually true in the epistemic model.
2. **No Coercion of `UNKNOWN`**: Operational resolution does **not** rewrite, coerce, or collapse `UNKNOWN` into semantic `TRUE` or `FALSE`. The truth status of the underlying fact remains governed by factive multi-world semantics ($W_{\text{factive}}$).
3. **Bounded Model Checking Limits**: The mechanical proofs documented herein were performed using TLC over a finite, bounded state space. While exhaustive within those discrete bounds, bounded model checking does not mathematically prove unbounded infinite-state systems or unmodeled compiler-level implementations.
4. **Not a Distributed Consensus Engine**: Alpha-Omega is strictly a **local epistemic capability gate**; it does **not** resolve, replace, or subsume distributed consensus (e.g. Paxos, Raft, BFT) on its own. Global state coordination across nodes relies on an independent consensus substrate.

### 2.3 Boundary: Alpha-Omega Local Validation → Distributed Commit Layer
The division of responsibilities between local epistemic capability evaluation and distributed consensus is strictly decoupled:

$$\underbrace{\text{Local Epistemic Validation}}_{\text{Alpha-Omega Gate}} \quad\longrightarrow\quad \underbrace{\text{Distributed Commit Layer}}_{\text{Consensus Substrate (Raft / Paxos / 2PC)}}$$

1. **Alpha-Omega Local Validation (Pre-Commit Epistemic Gate)**:
   - **Responsibility**: Evaluates node-local epistemic integrity and capability validity before any external side effect.
   - **Operations**: Inspects carrier paths, computes `EvidenceFingerprint`, validates `ResolutionToken` against local epoch and revocation tables, and enforces synchronous purging (`ValidGrants`).
   - **Boundary Output**: Produces an ephemeral, validated candidate `ExecutionGrant`. This grant proves that *locally*, under the observed evidence snapshot, execution along the specified path is authorized. It does *not* constitute a cluster-wide commit.

2. **The Hand-off ($\longrightarrow$)**:
   - The validated candidate `ExecutionGrant` serves as the typed, attested payload passed to the distributed commit pipeline.
   - A local failure (e.g. fingerprint mismatch, authority revoked) halts execution immediately at the gate, aborting before entering the distributed commit layer.

3. **Distributed Commit Layer (Global Coordination & Reification)**:
   - **Responsibility**: Establishes total order, cross-node consensus, partition tolerance, and crash resilience across multiple participants.
   - **Operations**: Proposes the grant to the distributed log (e.g. Raft consensus / persistent WAL replication), verifies quorum, detects concurrent partition executions, and finalizes commit.
   - **Boundary Output**: Atomically commits execution to global audit history (`persistentJournal` / `executionTrace`) and consumes the capability cluster-wide.

---

## 3. Terminology and Domain Dictionary

To eliminate ambiguity between epistemic semantics and operational capability systems, this dictionary defines terms strictly as formulated in `experiments/tla/MC.tla` and `experimental/safe/execution_grant.py`:

- **Event (`Events`)**: A discrete, identifiable action, observation, or transaction target (`{"e1", "e2"}`) requiring operational handling.
- **SurEvent (`SurEvents`)**: A parent, carrier, or source context (`{"s1", "s2"}`) that observes, encapsulates, or emits events.
- **Carries (`Carries(s, e)`)**: The relational binding between a SurEvent $s$ and an Event $e$. A single event may be carried by multiple SurEvents simultaneously.
- **CarriersOf (`CarriersOf(e)`)**: The set of all SurEvents currently carrying Event $e$. Formally: `{s \in SurEvents : Carries(s, e)}`.
- **Path (`Paths`)**: A concrete execution parameter, candidate trajectory, or operational hypothesis (`{"P1", "P2"}`).
- **OfferedPaths (`OfferedPaths(e)`)**: The union of all candidate paths associated with an event across all its carriers. Formally: `UNION {surEventPaths[s] : s \in CarriersOf(e)}`.
- **HasDivergentPaths (`HasDivergentPaths(e)`)**: A predicate indicating epistemic ambiguity where carriers offer two or more distinct conflicting paths for the same event (`\E p1, p2 \in OfferedPaths(e) : p1 # p2`).
- **HasConcordantPaths (`HasConcordantPaths(e)`)**: A predicate indicating that all carriers agree on exactly one path for an event.
- **EvidenceFingerprint (`EvidenceFingerprint(e)`)**: An immutable, structured tuple capturing the exact state of evidence supporting Event $e$ at an instant:
  $$\langle \text{CarriersOf}(e), [s \in \text{CarriersOf}(e) \mapsto \text{surEventPaths}[s]], \{p \in \text{Paths} : \langle e, p \rangle \in \text{excludedEventPaths}\} \rangle$$
- **ResolutionToken (`ResolutionToken`)**: An explicit authorization artifact issued by an `Authority` in a specific `Context` and `Epoch`, binding a chosen `Path` to an exact `EvidenceFingerprint` for an ambiguous event.
- **ExecutionGrant (`eventExecutionGrants`)**: An ephemeral, single-shot capability token generated upon applying a valid resolution token. Allows `ExecuteEvent` if and only if the system state still exactly matches the grant's sealed parameters.
- **ValidGrants (`ValidGrants(...)`)**: The pure mathematical filter that evaluates whether an existing grant remains valid under the current state. Any discrepancy between current state and sealed grant parameters causes the grant to be excluded (synchronously purged).
- **ExecutionTrace (`executionTrace`)**: An append-only audit log recording executed events, their consumed tokens, applied provenance, and execution timestamps.

---

## 4. Semantic-Operational Orthogonality (S vs O Dimension)

XoXLang enforces strict 2D orthogonality:
- **S-Dimension (Semantic Truth)**: Governed by formal logic ($K_3$), atomic identity, and factive world models. Evaluates whether statements are `TRUE`, `FALSE`, or `UNKNOWN`. Truth cannot be manufactured by administrative fiat.
- **O-Dimension (Operational Authority)**: Governed by capability tokens, delegation boundaries, and authority policies. Evaluates whether an action is authorized to occur in the external world.

$$\begin{array}{r|cc}
& \textbf{S-Dimension: Semantic Truth} & \textbf{O-Dimension: Operational Action} \\
\hline
\textbf{Ambiguous State} & \text{Truth is } UNKNOWN & \text{Action is blocked by default} \\
\textbf{Resolution Issued} & \text{Truth remains } UNKNOWN & \text{Resolution token created} \\
\textbf{Grant Applied} & \text{Truth remains } UNKNOWN & \text{Execution grant materialized} \\
\textbf{Event Executed} & \text{Truth remains } UNKNOWN & \text{Action performed and logged} \\
\end{array}$$

Because an operational resolution does not alter semantic truth:
- An authority can sign: *"In Context C1, given divergent observations P1 and P2, proceed operationally using path P1."*
- The underlying epistemic status of the event remains undetermined ($UNKNOWN$).
- If later investigation reveals that $P2$ was the factual reality, the audit trail shows the action was taken under explicit operational delegation, without claiming false epistemic omniscience.

---

## 5. Formal Model Architecture (`experiments/tla/MC.tla`)

### 5.1 State Variables
The Alpha-Omega subsystem introduces dedicated state variables encapsulated in `AoVars`:

```tla
AoVars == <<Vars, claimedEventPaths, synthesizedPaths, surEventPaths, excludedEventPaths,
            pendingResolutionTokens, consumedResolutions, activeResolutions, resolutionTrace,
            eventExecutionGrants, executionTrace>>
```

- `claimedEventPaths`: Tracks adversarial attempts to claim direct path inheritance without carrier backing.
  *Decision Domain Boundary*: Strictly **OUT-OF-DOMAIN** for `EvidenceFingerprint`. Claims cannot create grants (`ClaimsNeverCreateGrant`) and cannot mutate fingerprints to trigger malicious TOCTOU purges.
- `synthesizedPaths`: Tracks adversarial attempts to synthesize paths across combinations of events.
  *Decision Domain Boundary*: Strictly **OUT-OF-DOMAIN** for `EvidenceFingerprint`. Cross-event syntheses cannot create grants (`SynthesisNeverCreatesGrant`).
- `surEventPaths`: Array mapping each `SurEvent` to its set of offered paths. (**IN-DOMAIN**)
- `excludedEventPaths`: Set of negative evidence tuples $\langle e, p \rangle$ explicitly excluding a path. (**IN-DOMAIN**)
- `pendingResolutionTokens`: Set of issued resolution tokens awaiting application.
- `consumedResolutions`: Set of token IDs that have been applied.
- `activeResolutions`: Set of currently active resolution records.
- `resolutionTrace`: Audit sequence of applied resolution tokens.
- `eventExecutionGrants`: Set of active, unconsumed execution grants.
- `executionTrace`: Audit sequence of completed event executions.

### 5.2 The Core Grant Filter: `ValidGrants`
The heart of the Alpha-Omega safety model is the synchronous filter `ValidGrants`:

```tla
ValidGrants(grants, surPaths, exPaths, authStat, authEp, actRes) ==
    {g \in grants :
        /\ g[1] \in consumedResolutions
        /\ g[4] = <<CarriersOf(g[2]), [s \in CarriersOf(g[2]) |-> surPaths[s]], {p \in Paths : <<g[2], p>> \in exPaths}>>
        /\ <<g[2], g[3]>> \notin exPaths
        /\ authStat[<<g[5], g[7]>>] = "KNOWN_VALID"
        /\ authEp[<<g[5], g[7]>>] = g[6]
        /\ \E r \in actRes :
            /\ r[1] = g[2]
            /\ r[2] = g[3]
            /\ r[3] = g[4]
            /\ r[4] = g[5]
            /\ r[5] = g[6]
            /\ r[6] = g[7]}
```

Every transition that mutates carrier paths, negative evidence, or authority status reapplies `ValidGrants` to `eventExecutionGrants`, ensuring stale grants are eliminated instantaneously without waiting for an asynchronous garbage collector.

### 5.3 Multi-Authority, Multi-Context, and Multi-Epoch Extensions
The formal model explicitly verifies multi-agent and multi-tenant isolation under concurrent execution:
- **Multi-Authority (`Authorities = {Auth1, Auth2}`)**: Multiple authorities can independently resolve distinct events or contexts.
- **Multi-Context (`Contexts = {C1, C2}`)**: Capability tokens and grants are strictly bound to their context coordinate $g[7]$.
- **Dynamic Epoch Advancement (`AdvanceAuthorityEpochForTestBase`)**: When an authority increments its epoch from $n$ to $n+1$, any grant issued under epoch $n$ is instantaneously purged by `ValidGrants` (`authEp[<<g[5], g[7]>>] = g[6]` fails).
- **Revocation Non-Interference**: Revoking `Auth1` in context `C1` purges `Auth1`'s grants without impacting `Auth2`'s valid grants, and `Auth2` being valid cannot accidentally rescue `Auth1`'s revoked grants.

---

## 6. Resolution-to-Grant-to-Execution Lifecycle

```mermaid
graph TD
    subgraph S_Dimension ["S-Dimension (Epistemic Logic)"]
        S1["SurEvents s1, s2 offer divergent Paths P1, P2"] --> S2["PathForEvent(e1) = UNKNOWN"]
    end

    subgraph O_Dimension ["O-Dimension (Operational Governance)"]
        O1["Authority Auth1 issues ResolutionToken(tok1, e1, P1, fp, Auth1, ep1, C1)"] --> O2["pendingResolutionTokens"]
        O2 -->|ApplyResolutionWithGrant| O3["eventExecutionGrants: g = <<tok1, e1, P1, fp, Auth1, ep1, C1>>"]
        O3 --> O4{"State Change?"}
        O4 -- "Evidence shifts, epoch advances, or Auth revoked" -->|Synchronous Purge via ValidGrants| O5["Grant Purged (Empty Set)"]
        O4 -- "State unchanged" -->|ExecuteEvent(g)| O6["Single-Shot Execution"]
        O6 --> O7["Grant Consumed & Appended to executionTrace"]
    end

    S2 -.->|Triggers Resolution Need| O1
```

The lifecycle proceeds through five strict stages:

1. **Detection of Ambiguity**: `HasDivergentPaths(e)` evaluates to `TRUE`. `CanExecuteCarriedEvent(e, p)` is blocked for all paths.
2. **Token Issuance (`IssueResolutionTokenBase`)**: An authorized authority creates a token for `selectedPath`. The token seals `EvidenceFingerprint(e)`, authority epoch, and context.
3. **Application & Grant Issuance (`ApplyResolutionWithGrant`)**: The token is consumed from `pendingResolutionTokens`, recorded in `consumedResolutions`, and added to `eventExecutionGrants`. Conflicting live resolutions are strictly blocked.
4. **Synchronous Invalidation Filtering (`ValidGrants`)**: On *every* subsequent step (adding paths, excluding paths, advancing epochs, revoking authority), `eventExecutionGrants` is re-filtered.
5. **Execution (`ExecuteEvent`)**: The event executes. The grant is removed from `eventExecutionGrants` and appended to `executionTrace`.

---

## 7. Complete Safety Invariant Suite (15 Invariants)

### 7.1 Core Execution Grant Invariants
1. **`GrantIdentityBoundToUniqueResolutionToken`**: Every grant originates from an applied token in `resolutionTrace`.
2. **`GrantSingleShotExecution`**: Forbids duplicate execution records for the same resolution token in `executionTrace`.
3. **`ExecutionConsumesExactGrant`**: Enforces that executed grants are immediately removed from `eventExecutionGrants`.
4. **`ExecutionTraceHasExactAppliedProvenance`**: Every field in `executionTrace` matches the corresponding `resolutionTrace` entry.
5. **`HistoricalExecutionRemainsValidRegardlessOfFutureState`**: Verifies monotonicity of consumed token state and static carrier binding across future transitions.
6. **`ClaimsNeverCreateGrant`**: Unbacked path claims never generate execution grants.
7. **`SynthesisNeverCreatesGrant`**: Cross-event path synthesis never generates execution grants.
8. **`StaleGrantPurgedImmediately`**: Grants whose evidence fingerprint, authority status, or epoch diverge from current state are excluded immediately.

### 7.2 Multi-Authority, Multi-Context, and Multi-Epoch Invariants
9. **`IsolationByAuthority`**: Every active grant retains its exact issuing authority identity.
10. **`IsolationByContext`**: Every active grant retains its exact context coordinate; no cross-context leakage.
11. **`IsolationByEpoch`**: Grants are valid only while the issuing authority remains at the exact epoch under which the grant was sealed.
12. **`NoCrossAuthorityGrantReuse`**: An execution record cannot claim authorization under an authority different from the token's issuer.
13. **`NoCrossContextReplay`**: An execution record cannot claim execution in context $C_2$ when issued for $C_1$.
14. **`NoCrossAuthorityGrantRescue`**: Revoking authority $A_1$ purges $A_1$'s grants even if another authority $A_2$ remains valid.
15. **`NoConcurrentConflictingGrants`**: Two grants for the same event in the same context can never offer conflicting paths.

---

## 8. SAFE Python Reference Implementation (`experimental/safe/execution_grant.py`)

### 8.1 Formal-to-Python Structural Mapping

| TLA+ Formal Concept | Python Safe Implementation | Invariant Preserved |
| :--- | :--- | :--- |
| `EvidenceFingerprint` | `@dataclass(frozen=True) EvidenceFingerprint` | Deterministic structural tuple equality (carriers, paths, exclusions) |
| `ResolutionToken` | `@dataclass(frozen=True) ResolutionToken` | Immutable token artifact with sealed fingerprint, epoch, and context |
| `ExecutionGrant` | `@dataclass(frozen=True) ExecutionGrant` | Ephemeral single-shot capability token |
| `ActiveResolution` | `@dataclass(frozen=True) ActiveResolution` | Active resolution registry tracking live vs stale status |
| `ExecutionTrace` | `@dataclass(frozen=True) ExecutionTraceRecord` | Append-only execution audit log with exact applied provenance |
| `ValidGrants(...)` | `AlphaOmegaState.valid_grants(candidate_grants)` | Synchronous pure functional filter over current state |
| `IssueResolutionToken` | `AlphaOmegaState.issue_resolution_token(...)` | Precondition validation (divergence, validity, no negative evidence) |
| `ApplyResolutionWithGrant`| `AlphaOmegaState.apply_resolution(...)` | Freshness check, anti-conflict barrier, atomic grant emission |
| `ExecuteEvent` | `AlphaOmegaState.execute_event(...)` | Atomic single-shot consumption and audit log appending |
| `AdvanceAuthorityEpoch` | `AlphaOmegaState.advance_authority_epoch(...)` | Dynamic epoch progression triggering synchronous purge |
| `RevokeAuthority` | `AlphaOmegaState.revoke_authority(...)` | Immediate revocation triggering synchronous purge |

### 8.2 Test Suite Verification
- **Unit & Invariant Tests (`tests/safe/test_safe_execution_grant.py`)**: 25 test cases verifying all 15 formal invariants and 12 adversarial attacks (100% passing).
- **Formal Conformance Tests (`tests/safe/test_conformance_tla_python.py`)**: 4 end-to-end trace scenarios confirming step-by-step equivalence between TLA+ state transitions and Python runtime behavior (100% passing).

---

## 9. TLC Verification and Reproduction Guide

### 9.1 Tooling & Prerequisites
- **Java Runtime**: OpenJDK 21 or higher.
- **TLA+ Tools**: `experiments/tla/tla2tools.jar`.

### 9.2 Execution Commands
```bash
cd experiments/tla

# 1. Run Base Safety Spec (1 Authority, 1 Context, 1 Epoch)
java -XX:+UseParallelGC -cp tla2tools.jar tlc2.TLC -config MC_ao_execution_grant_safety.cfg -deadlock MC.tla

# 2. Run Multi-Authority Safety Spec (2 Authorities, 2 Contexts, 2 Epochs, 15 Invariants)
java -XX:+UseParallelGC -cp tla2tools.jar tlc2.TLC -config MC_ao_multi_safety.cfg -deadlock MC.tla
```

---

## 10. Adversarial Mutation Suite (14 Mutants)

A total of **14 adversarial mutants** were constructed in `experiments/tla/MC.tla` across the single-authority and multi-authority campaigns. Every mutant was mechanically tested with TLC and **confirmed killed**:

| # | Mutant Configuration | Mutant Specification | Injected Defect / Vulnerability | Invariant Detecting Violation | Observed Result |
| :- | :--- | :--- | :--- | :--- | :--- |
| 1 | `MC_ao_mutant_claim_leak.cfg` | `AoMutantClaimLeakSpec` | Path claim inserts unverified grant | `ClaimsNeverCreateGrant` | **KILLED** (Level 2) |
| 2 | `MC_ao_mutant_synth_leak.cfg` | `AoMutantSynthLeakSpec` | Cross-event synthesis creates grant | `SynthesisNeverCreatesGrant` | **KILLED** (Level 2) |
| 3 | `MC_ao_mutant_grantless_exec.cfg` | `AoMutantGrantlessExecSpec` | Execution occurs without grant | `ExecutionTraceHasExactAppliedProvenance` | **KILLED** (Level 2) |
| 4 | `MC_ao_mutant_double_exec.cfg` | `AoMutantDoubleExecSpec` | Single grant executed twice | `GrantSingleShotExecution` | **KILLED** (Level 4) |
| 5 | `MC_ao_mutant_retained_grant.cfg` | `AoMutantRetainedGrantSpec` | Grant retained after execution | `ExecutionConsumesExactGrant` | **KILLED** (Level 4) |
| 6 | `MC_ao_mutant_forged_trace.cfg` | `AoMutantForgedTraceSpec` | Fabricated execution record | `ExecutionTraceHasExactAppliedProvenance` | **KILLED** (Level 2) |
| 7 | `MC_ao_mutant_old_grant_reuse.cfg` | `AoMutantOldGrantReuseSpec` | Historical grant re-inserted | `ExecutionConsumesExactGrant` | **KILLED** (Level 5) |
| 8 | `MC_ao_mutant_stale_evidence.cfg` | `AoMutantStaleEvidenceExecSpec` | Evidence changes without grant purge | `StaleGrantPurgedImmediately` | **KILLED** (Level 5) |
| 9 | `MC_ao_mutant_revoked_auth.cfg` | `AoMutantRevokedAuthExecSpec` | Authority revoked without grant purge | `StaleGrantPurgedImmediately` | **KILLED** (Level 4) |
| 10 | `MC_ao_mutant_epoch_bypass.cfg` | `AoMutantEpochBypassSpec` | Epoch advances without grant purge | `IsolationByEpoch` | **KILLED** (Level 4) |
| 11 | `MC_ao_mutant_context_confusion.cfg` | `AoMutantContextConfusionSpec` | Grant executed in swapped context | `NoCrossContextReplay` | **KILLED** (Level 4) |
| 12 | `MC_ao_mutant_authority_substitution.cfg` | `AoMutantAuthoritySubstitutionSpec` | Executed under substituted authority | `NoCrossAuthorityGrantReuse` | **KILLED** (Level 4) |
| 13 | `MC_ao_mutant_cross_auth_rescue.cfg` | `AoMutantCrossAuthorityRescueSpec` | Valid Auth2 rescues revoked Auth1 grant | `NoCrossAuthorityGrantRescue` | **KILLED** (Level 4) |
| 14 | `MC_ao_mutant_conflicting_res.cfg` | `AoMutantConflictingResolutionSpec` | Conflicting resolution applied concurrently | `NoConcurrentConflictingGrants` | **KILLED** (Level 4) |

---

## 11. Requirement-to-Proof Traceability Matrix

| Requirement | TLA+ Formal Mechanism | Python SAFE Construct | Invariant | Adversarial Mutant | Verification Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **No Unauthenticated Exec** | `ApplyResolutionWithGrant` | `apply_resolution` | `ExecutionTraceHasExactAppliedProvenance` | `AoMutantGrantlessExecSpec` | Mutant killed; 1.8M states verified |
| **Single-Shot Consumption** | `eventExecutionGrants \ {g}` | `event_execution_grants.remove(g)` | `GrantSingleShotExecution`, `ExecutionConsumesExactGrant` | `AoMutantDoubleExecSpec`, `AoMutantRetainedGrantSpec` | Mutants killed at Level 4 |
| **Anti-Replay Protection** | `consumedResolutions` | `consumed_resolutions` | `ExecutionConsumesExactGrant` | `AoMutantOldGrantReuseSpec` | Mutant killed at Level 5 |
| **TOCTOU Prevention** | `ValidGrants` fingerprint check | `valid_grants` fingerprint check | `StaleGrantPurgedImmediately` | `AoMutantStaleEvidenceExecSpec` | Mutant killed at Level 5 |
| **Revocation Enforcement** | `authorityStatus = "KNOWN_VALID"` | `authority_status == KNOWN_VALID` | `StaleGrantPurgedImmediately` | `AoMutantRevokedAuthExecSpec` | Mutant killed at Level 4 |
| **Authority Isolation** | Bound authority tuple | `grant.authority == auth` | `IsolationByAuthority`, `NoCrossAuthorityGrantReuse` | `AoMutantAuthoritySubstitutionSpec` | Mutant killed at Level 4 |
| **Context Isolation** | Bound context tuple | `grant.context == ctx` | `IsolationByContext`, `NoCrossContextReplay` | `AoMutantContextConfusionSpec` | Mutant killed at Level 4 |
| **Epoch Invalidation** | `authorityEpoch = authEp` | `authority_epoch == epoch` | `IsolationByEpoch` | `AoMutantEpochBypassSpec` | Mutant killed at Level 4 |
| **No Cross-Auth Rescue** | Per-grant authority check | Per-grant status evaluation | `NoCrossAuthorityGrantRescue` | `AoMutantCrossAuthorityRescueSpec` | Mutant killed at Level 4 |
| **Conflict Non-Divergence**| Live resolution barrier | Conflict check in `apply_resolution`| `NoConcurrentConflictingGrants` | `AoMutantConflictingResolutionSpec` | Mutant killed at Level 4 |

---

## 12. Unknown Developer Walkthrough and FAQ

### Q1: Why does `EvidenceFingerprint` exist instead of just checking if the event is valid?
**Answer**: In an asynchronous environment, evidence shifts dynamically. An authority might approve path $P_1$ when only Carrier $S_1$ is known. If Carrier $S_2$ arrives later offering $P_2$, executing based on the original approval would violate safety. `EvidenceFingerprint` freezes the exact evidence context seen at approval time. If the world shifts, the grant is synchronously invalidated.

### Q2: How is cross-authority grant rescue prevented?
**Answer**: In `ValidGrants`, each grant $g$ checks the status of *its own* issuing authority $g[5]$ and epoch $g[6]$: `authStat[<<g[5], g[7]>>] = "KNOWN_VALID"`. Even if ten other authorities remain valid, the grant for a revoked authority fails its specific check and is immediately purged.

### Q3: Why does Python provide a separate SAFE implementation if TLA+ is already verified?
**Answer**: TLA+ proves the discrete transition logic mathematically across finite state spaces. The Python SAFE reference implementation provides executable code that can be embedded in runtime workflows, unit tested, and directly benchmarked while preserving 1-to-1 fidelity with the proven mathematical model.

---

## 13. Verification Evidence and Observed Results

- **Canonical Safety Check (`MC_ao_execution_grant_safety.cfg`)**:
  - Depth: 20 levels | Generated: 3,529,489 | Distinct: 1,816,096 | Violations: **0** | **bounded TLC PASS**.
- **Adversarial Mutation Suite (14 Mutants)**:
  - 14/14 modeled adversarial mutants killed (**100% kill rate**).
- **Python SAFE Suite (`tests/safe/test_safe_execution_grant.py`, `tests/safe/test_conformance_tla_python.py`)**:
  - 29/29 test cases passing.
- **Repository Regression Suite**:
  - 366/366 unittests passing across all layers with zero modifications to frozen Core S1 (`xoxlang/**`).

---

## 14. Distributed Coordination, Realistic Crash Recovery & Structural Mutation Campaign (Étapes 6–10)

### 14.1 Architectural Foundations & Decentralization Gates
The distributed layer transition eliminates all omniscient/shared-memory assumptions:
1. **Zero Implicit Global Oracles**: Each node evaluates evidence, evidence fingerprints, and authority tokens strictly from local state.
2. **Zero Atomic Global Purges**: Epoch invalidations and evidence mutations propagate strictly as discrete asynchronous network messages (`EPOCH_UPDATE`).
3. **Directed Link Topology**: Network partitions are modeled via true directed edge sets (`connectedLinks \subseteq Nodes \times Nodes`), supporting asymmetric partitions, linear transitive chains ($N_1 \leftrightarrow N_2 \leftrightarrow N_3, N_1 \not\leftrightarrow N_3$), and unilateral link drops.
4. **3-Node Cluster Coordination**: Full cohort consensus ($N_1, N_2, N_3$) via explicit 2-Phase Commit (`MinimalTwoPhaseCommitAuthority`).
5. **Fail-Closed Crash Recovery**: Realistic Write-Ahead Log (`WriteAheadLog`) with two-phase writes (`IN_PROGRESS` $\to$ `COMMITTED`), `flushed_lsn` physical watermark, torn write discard, checksum verification, and fail-closed truncation upon corruption.

### 14.2 Structural Distributed Mutation Suite (8 Mutants Killed)
All 8 structural protocol failures are verified and killed in `tests/safe/test_distributed_mutants.py`:
- **Mutant 1 (Lost ACK)**: Network drops `PREPARE_ACK`; coordinator cannot commit, times out, and unilaterally aborts fail-closed.
- **Mutant 2 (Single-Node Commit)**: `COMMIT` delivered exclusively to coordinator; cohorts remain in `PREPARED`, reject execution, and abort on timeout.
- **Mutant 3 (Stale Epoch Message)**: Delayed message carrying outdated authority epoch is rejected with immediate `ABORT`.
- **Mutant 4 (Duplicate PREPARE)**: Retransmitted `PREPARE` for non-idle event is rejected with `ABORT`, preventing double-voting.
- **Mutant 5 (Delayed COMMIT)**: `COMMIT` arriving after local timeout/abort is discarded; node preserves `ABORTED` state.
- **Mutant 6 (Partial WAL Recovery)**: Crash before fsync truncates unflushed log suffix back to `flushed_lsn`; un-fsynced tokens are discarded.
- **Mutant 7 (Execution Before Commit)**: Execution attempt by non-committed node or in `PREPARED` state raises `ValueError` fail-closed.
- **Mutant 8 (Real Split-Brain)**: Network partition separating $\{N_1\}$ from $\{N_2, N_3\}$ prevents either partition from achieving unanimous cohort consensus, blocking concurrent conflicting commits.

### 14.3 Formal Verification Campaign (TLC Model Checking)
- **Crash & Recovery Spec (`DistributedAlphaOmega_CrashRecovery.tla`, `MC_CrashRecovery.cfg`)**:
  - Depth: 23 levels | Generated: 191,633 states | Distinct: 43,982 states | Errors: **0** | **TLC PASS**.
  - Invariants verified: `NoPostRecoveryDoubleExecution`, `ReplayNeverReExecutesCommittedToken`.
- **3-Node Distributed Spec (`DistributedAlphaOmega_3Nodes.tla`, `MC_3Nodes.cfg`)**:
  - 3 Nodes, full directed link topology, explicit 2PC message lifecycle.
  - Invariants verified: `NoCrossPartitionDoubleExecution`, `NoExecutionUnderUnreconciledPartition`, `NoDuplicateGrantAfterRecovery`, `NoStaleEpochExecutionAfterRecovery`, `NoConflictingExecutableCommits`.

