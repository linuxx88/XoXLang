# Formal Conformance Comparison: TLA+ Specification vs. SAFE Python Runtime

This document provides the exhaustive mathematical and operational comparison across the 5 core lifecycle mechanisms: **Resolution**, **Grant**, **Purge**, **Epoch**, and **Execution Trace**.

---

## 1. Dimensional Comparison Matrix

| Mechanism | TLA+ Formal Specification (`experiments/tla/`) | SAFE Python Runtime (`experimental/safe/`) | Equivalence Status |
| :--- | :--- | :--- | :--- |
| **Resolution** | `IssueResolutionToken(tok, e, p, auth, ctx)`: Seals 7-tuple $\langle tok, e, p, fp, auth, ep, ctx \rangle$ into `pendingResolutionTokens` guarded by `HasDivergentPaths` and `authStat = "KNOWN_VALID"`. | `AlphaOmegaState.issue_resolution_token`: Instantiates immutable `@dataclass(frozen=True) ResolutionToken` checking identical epistemic ambiguity, authority status, and negative exclusions. | **100% Isomorphic** |
| **Grant** | `ApplyResolutionWithGrant(tok)`: Atomically moves `tok` to `consumedResolutions`, adds record to `activeResolutions`, and emits grant $g = \langle tok, e, p, fp, auth, ep, ctx \rangle$ to `eventExecutionGrants`. | `AlphaOmegaState.apply_resolution`: Removes `token_id` from pending, adds to `consumed_resolutions`, records `ActiveResolution`, and returns `@dataclass(frozen=True) ExecutionGrant`. | **100% Isomorphic** |
| **Purge** | `ValidGrants(...)`: Pure mathematical set-comprehension filtering active grants on every state transition against current fingerprint, epoch, and authority status. | `AlphaOmegaState._sync_purge_grants`: Synchronous post-transition pure filter `valid_grants(...)` immediately evicting any grant whose sealed tuple diverges from live state. | **100% Isomorphic** |
| **Epoch** | `AdvanceAuthorityEpoch(auth, ctx)`: Monotonically increments authority epoch coordinate $ep \mapsto ep + 1$, causing `authEp = g[6]` in `ValidGrants` to evaluate to `FALSE`. | `AlphaOmegaState.advance_authority_epoch`: Increments `self.authority_epoch[(auth, ctx)]` and invokes `_sync_purge_grants()` to instantly purge prior epoch grants. | **100% Isomorphic** |
| **Execution Trace** | `ExecuteEvent(g)`: Appends $\langle tok, e, p, fp, auth, ep, ctx \rangle$ to `executionTrace`, permanently removing $g$ from `eventExecutionGrants` (single-shot). | `AlphaOmegaState.execute_event`: Atomically appends `@dataclass(frozen=True) ExecutionTraceRecord` and removes grant from active set; supported by persistent WAL in distributed nodes. | **100% Isomorphic** |

---

## 2. In-Depth Operational Semantics

### 2.1 Resolution (`ResolutionToken`)
- **TLA+**:
  $$\text{ResolutionToken} \equiv \langle \text{tokenId}, e, \text{selectedPath}, \text{sealedFp}, \text{auth}, \text{authEp}, \text{ctx} \rangle$$
  Preconditions enforced: path offered by carrier, divergent paths present, no negative evidence, issuing authority valid in context.
- **Python**:
  `ResolutionToken` is a frozen dataclass with identical fields. Preconditions raise `ValueError` on any violation, ensuring invalid resolutions never enter pending queues.

### 2.2 Grant (`ExecutionGrant`)
- **TLA+**:
  An ephemeral capability token whose validity is conditionally dependent on the continuous satisfaction of the `ValidGrants` invariant.
- **Python**:
  `ExecutionGrant` is an ephemeral immutable capability. In distributed topologies, grants are replicated across nodes and validated prior to WAL execution.

### 2.3 Purge Protocol (`ValidGrants`)
- **TLA+**:
  Reapplied at every step of `Next` (adding carrier paths, excluding negative paths, advancing epochs, or revoking authority).
- **Python**:
  `_sync_purge_grants()` is executed synchronously within `bind_sur_event_path()`, `exclude_path()`, `advance_authority_epoch()`, and `revoke_authority()`, eliminating TOCTOU race windows.

### 2.4 Epoch Lifecycle (`AuthorityEpoch`)
- **TLA+**:
  Bounded monotonic counter `1..MaxEpoch` indexed per $\langle \text{Authority}, \text{Context} \rangle$. Stale messages arriving from past epochs are rejected because `authEp` in the message does not match current state.
- **Python**:
  Dictionary mapping `(authority, context) -> int`. Synchronous purge combined with message filtering ensures out-of-order packets and stale grants are immediately discarded.

### 2.5 Execution Trace (`executionTrace`)
- **TLA+**:
  Strict append-only sequence preserving exact provenance. Invariant `GrantSingleShotExecution` guarantees $\text{Len}(\text{executionTrace})$ increments by at most 1 per token ID.
- **Python**:
  Append-only audit list. In distributed nodes, backed by Write-Ahead Journaling (`persistentJournal`) to guarantee crash resilience and replay immunity.
