# Formal Liveness and Starvation Analysis: SAFE Distributed Alpha-Omega

This document formalizes the temporal liveness properties, fairness hypotheses, and model checking counterexamples under `experiments/tla/DistributedAlphaOmega_Liveness.tla`.

---

## Micro 4.1 — Definition of a Stabilized System

In the SAFE Alpha-Omega operational model, execution progress under epistemic underdetermination cannot be guaranteed while external factors continuously invalidate grants. A **Stabilized System** is formally defined by three conditions:

1. **Topological Quiescence**: Network partitions cease permanently ($\Box \neg \text{partitioned}$).
2. **Evidence Invariance**: Supporting carrier paths and negative exclusions remain static across all nodes:
   $$\Box \left( \forall n_1, n_2 \in \text{Nodes} : \text{LocalFingerprint}(n_1, e) = \text{LocalFingerprint}(n_2, e) \right)$$
3. **Authority Epoch Stability**: The active issuing authority maintains a valid, unincremented epoch coordinate ($\Box (\text{authorityStatus} = \text{KNOWN\_VALID} \land \text{UNCHANGED}(\text{authorityEpoch}))$.
4. **Fresh Token Re-issuance Capability**: If previous tokens were invalidated during past churn, the authority can emit a fresh `ResolutionToken` matching the stabilized evidence snapshot.

---

## Micro 4.2 — Minimal Fairness Assumptions

To avoid artificial progress guarantees, fairness is restricted strictly to internal protocol steps and environment stabilization:

- **Weak Fairness on Stabilization**: $WF_{\text{vars}}(\text{StabilizeEnvironment})$ ensures that adversarial network and evidence churn eventually subsides.
- **Weak Fairness on Message Processing**: $WF_{\text{vars}}(\text{NodeReceiveMessageSound})$ ensures in-flight network packets are eventually drained and processed.
- **Weak Fairness on Execution**: $WF_{\text{vars}}(\text{NodeExecuteGrantSound})$ ensures an active, validated grant is eventually consumed.
- **Zero Fairness on Adversarial Actions**: No fairness is placed on `TogglePartition`, `NodeMutateEvidence`, or `AdvanceEpochSound`. Churn can be bursty, erratic, or absent without violating the specification.

---

## Micro 4.3 — Verified Liveness Property

$$\text{StableEvidenceEventuallyRestoresProgress} \equiv \Diamond \text{HasExecuted}$$

Under `FairSpec` and stabilized conditions with fresh token issuance, TLC verifies that an execution grant is derived and executed without permanent deadlock.

---

## Micro 4.4 — Starvation and Livelock Counterexamples Discovered

TLC model checking discovered two fundamental distributed failure modes:

### 1. Token Exhaustion Starvation
- **Mechanism**: Adversarial churn (epoch advancement or evidence mutation) purges active grants *after* bounded tokens (`tok1`, `tok2`) have already been registered in `consumedTokens`.
- **TLC Trace**: TLC identified a stuttering lasso where the environment stabilizes, but because token IDs are strictly single-shot and finite, no node can issue a grant under the new epoch/fingerprint, permanently stalling the system.
- **Resolution**: The protocol requires dynamic token minting: an authority must have the capacity to issue a fresh token whenever state changes invalidate prior resolutions.

### 2. Dual-Node Mutual Conflict Livelock
- **Mechanism**: Under concurrent resolution without a tie-breaker, Node 1 issues a grant for $P_1$ while Node 2 concurrently issues a grant for $P_2$. When they exchange sync messages, both nodes detect a conflict ($P_1 \neq P_2$) and symmetrically purge both grants.
- **TLC Trace**: Repeated concurrent issuance and mutual purge creates a cyclic livelock loop without ever reaching `ExecuteEvent`.
- **Resolution**: Enforcing a deterministic tie-breaker priority (e.g., lexicographic path ordering $P_1 < P_2$ or lowest token ID) breaks the symmetry and guarantees that exactly one grant survives across both nodes.

---

## Micro 4.5 — Sanity Check: Avoiding Overly Strong Assumptions

To prove that liveness is not established trivially:
1. **Unconditional Liveness Fails**: Running TLC without $WF(\text{StabilizeEnvironment})$ immediately produces a counterexample showing that continuous epoch churn or perpetual network partitions safely deny execution indefinitely (preserving fail-closed safety over liveness).
2. **Bounded Token Liveness Fails**: TLC successfully catches token exhaustion, demonstrating that the specification does not artificially assume an infinite sequence of actions when preconditions are unmet.
3. **Safety-Liveness Orthogonality**: All 15 baseline safety invariants and the 4 priority distributed invariants remain strictly satisfied throughout the entire state space of the liveness model.
