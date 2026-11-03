# Formal Translation Matrix: SAFE Alpha-Omega Distributed Adversarial Tests

This document formalizes the mapping between the Python distributed test suite (`tests/safe/test_distributed_adversarial_matrix.py`) and the TLA+ formal specification (`experiments/tla/MC.tla` and `experiments/tla/DistributedAlphaOmega_Verification.tla`).

---

## Micro 1.1 — The 21 Adversarial Scenarios

1. `test_simultaneous_multi_authority_resolution_conflict`: Concurrent resolution by two authorities on the same event.
2. `test_desynchronized_epochs_rejection`: Application of a token whose authority epoch is superseded.
3. `test_revocation_during_or_before_apply`: Immediate invalidation if authority is revoked prior to or during `apply`.
4. `test_evidence_change_between_resolution_and_grant`: TOCTOU invalidation due to evidence shift between issuance and grant.
5. `test_concurrent_dual_node_single_grant_consumption`: Race condition across two nodes consuming the same grant.
6. `test_split_brain_reconciliation_no_double_grant`: Divergent resolutions under network partition and post-partition reconciliation without double grants.
7. `test_stale_epoch_received_after_fresh_epoch`: Asynchronous out-of-order delivery of a stale epoch token after a newer epoch.
8. `test_fingerprint_mismatch_without_global_clock`: Causal invalidation via structural digest without physical clocks.
9. `test_crash_after_token_emission`: Crash post-token emission, restart without safety violation.
10. `test_crash_after_grant_creation_before_consumption`: Crash post-grant creation, restart and single-shot execution guarantee.
11. `test_recovery_replay_and_double_execution_protection`: Replay protection against stale state snapshots via monotonic `consumed_resolutions`.
12. `test_authority_equivocation_double_sign_rejected`: Rejection of contradictory double-signing by a Byzantine authority.
13. `test_revoked_authority_cannot_issue`: Strict rejection of token issuance by a revoked authority.
14. `test_neighbor_context_forgery_rejected`: Rejection of token forged across adjacent context boundaries ($C_1 \to C_2$).
15. `test_carrier_poisoning_purges_grant`: Immediate synchronous purge upon malicious carrier injection.
16. `test_rapid_oscillation_denial_of_execution`: Fail-closed denial of execution induced by rapid evidence oscillation.
17. `test_starvation_under_continuous_authority_churn`: Deterministic starvation under continuous authority epoch churn.
18. `test_liveness_recovery_under_stabilized_evidence`: Guaranteed execution progress once evidence and authority stabilize.
19. `test_property_at_most_one_executable_resolution_per_event`: Invariant guaranteeing at most one active grant per event.
20. `test_property_revocation_eventually_dominates`: Invariant establishing immediate and permanent dominance of revocation.
21. `test_property_execution_requires_causally_current_grant`: Strict requirement for an active, unconsumed grant for execution.

---

## Micro 1.2 — Grouping by Family

| Family | Associated Python Tests |
| :--- | :--- |
| **Network Partition** | `test_split_brain_reconciliation_no_double_grant` |
| **Crash & Recovery** | `test_crash_after_token_emission`, `test_crash_after_grant_creation_before_consumption`, `test_recovery_replay_and_double_execution_protection` |
| **Causality & Concurrency** | `test_simultaneous_multi_authority_resolution_conflict`, `test_desynchronized_epochs_rejection`, `test_concurrent_dual_node_single_grant_consumption`, `test_stale_epoch_received_after_fresh_epoch`, `test_fingerprint_mismatch_without_global_clock`, `test_property_execution_requires_causally_current_grant` |
| **Malicious Authority & Revocation** | `test_revocation_during_or_before_apply`, `test_authority_equivocation_double_sign_rejected`, `test_revoked_authority_cannot_issue`, `test_neighbor_context_forgery_rejected`, `test_property_revocation_eventually_dominates`, `test_property_at_most_one_executable_resolution_per_event` |
| **Evidence Poisoning & TOCTOU** | `test_evidence_change_between_resolution_and_grant`, `test_carrier_poisoning_purges_grant`, `test_rapid_oscillation_denial_of_execution` |
| **Liveness & Starvation** | `test_starvation_under_continuous_authority_churn`, `test_liveness_recovery_under_stabilized_evidence` |

---

## Micro 1.3 — Coverage by the 15 Baseline TLA+ Invariants

| Python Test | Covering TLA+ Invariant | Status |
| :--- | :--- | :--- |
| `test_simultaneous_multi_authority_resolution_conflict` | Invariant 15 (`NoConcurrentConflictingGrants`) | Covered |
| `test_desynchronized_epochs_rejection` | Invariant 11 (`IsolationByEpoch`) & Invariant 8 (`StaleGrantPurgedImmediately`) | Covered |
| `test_revocation_during_or_before_apply` | Invariant 8 (`StaleGrantPurgedImmediately`) & Invariant 14 (`NoCrossAuthorityGrantRescue`) | Covered |
| `test_evidence_change_between_resolution_and_grant` | Invariant 8 (`StaleGrantPurgedImmediately`) | Covered |
| `test_concurrent_dual_node_single_grant_consumption` | Invariant 2 (`GrantSingleShotExecution`) & Invariant 3 (`ExecutionConsumesExactGrant`) | Covered |
| `test_stale_epoch_received_after_fresh_epoch` | Invariant 11 (`IsolationByEpoch`) | Covered |
| `test_recovery_replay_and_double_execution_protection` | Invariant 2 (`GrantSingleShotExecution`) & Invariant 5 (`HistoricalExecutionRemainsValidRegardlessOfFutureState`) | Covered |
| `test_authority_equivocation_double_sign_rejected` | Invariant 15 (`NoConcurrentConflictingGrants`) | Covered |
| `test_revoked_authority_cannot_issue` | TLA+ precondition on `IssueResolutionToken` (`authStat = KNOWN_VALID`) | Covered |
| `test_neighbor_context_forgery_rejected` | Invariant 10 (`IsolationByContext`) & Invariant 13 (`NoCrossContextReplay`) | Covered |
| `test_carrier_poisoning_purges_grant` | Invariant 8 (`StaleGrantPurgedImmediately`) | Covered |
| `test_property_at_most_one_executable_resolution_per_event` | Invariant 15 (`NoConcurrentConflictingGrants`) | Covered |
| `test_property_revocation_eventually_dominates` | Invariant 8 (`StaleGrantPurgedImmediately`) | Covered |
| `test_property_execution_requires_causally_current_grant` | Invariant 1 (`GrantIdentityBoundToUniqueResolutionToken`) & Invariant 3 (`ExecutionConsumesExactGrant`) | Covered |

Total: **14 out of 21 tests** map directly to the 15 baseline safety invariants.

---

## Micro 1.4 — Behaviors Verified via Distributed Extensions

The remaining 7 critical behaviors are now formalized in `experiments/tla/DistributedAlphaOmega_Verification.tla`:

1. **Network Partitions & Reconciliation (`test_split_brain_reconciliation_no_double_grant`)**: Formalized as `NoCrossPartitionDoubleExecution`.
2. **Crash & Partial State Recovery (`test_crash_after_token_emission`, `test_crash_after_grant_creation_before_consumption`)**: Formalized via atomic consumption journals and persistent logs.
3. **Pure Causality Without Global Clock (`test_fingerprint_mismatch_without_global_clock`)**: Enforced by structural `EvidenceFingerprint` comparison.
4. **Denial-of-Execution via Rapid Oscillation (`test_rapid_oscillation_denial_of_execution`)**: Governed by the fail-closed synchronous purge filter.
5. **Starvation under Epoch Churn (`test_starvation_under_continuous_authority_churn`)**: Verified as safety preservation over unearned progress.
6. **Liveness Recovery under Stable Evidence (`test_liveness_recovery_under_stabilized_evidence`)**: Temporal property $\Box (\text{Stable}(\text{evidence}) \implies \Diamond \text{Executed})$ under weak/strong fairness ($WF/SF$).
