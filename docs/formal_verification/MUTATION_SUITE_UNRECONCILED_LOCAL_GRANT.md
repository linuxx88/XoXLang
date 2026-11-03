# Mutation Suite: Local Grant Accepted Without Reconciliation

This document formalizes the implementation and verification of the ÉTAPE 7 adversarial mutant: **Local Grant Accepted Without Reconciliation**.

---

## 1. Mutant Specification

- **Mutant Name**: `MUTANT-UNRECONCILED-LOCAL-GRANT-002`
- **TLA+ Operator**: `NodeExecuteGrant_Mutant2` in `DistributedAlphaOmega_Verification.tla`
- **Python Surface**: `tests/safe/test_distributed_mutants.py` (`test_mutant_local_grant_accepted_without_reconciliation_is_killed`)
- **Target Invariant**: `NoExecutionUnderUnreconciledPartition`
- **Fault Injected**: A node accepts and executes a locally valid grant while the network is partitioned and evidence across partitions has diverged ($\text{LocalFingerprint}(N_1) \neq \text{LocalFingerprint}(N_2)$), bypassing cross-node reconciliation.

---

## 2. Mechanical Verification & Kill Evidence

### 2.1 TLA+ Model Checking
- **Configuration**: `experiments/tla/MC_Mutant2.cfg`
- **Result**: **KILLED in 1.0s**
- **Counterexample Trace**: Depth 5, 595 states generated. TLC detects execution occurred while `partitioned = TRUE` and evidence fingerprints diverged between $N_1$ and $N_2$.

### 2.2 Python Runtime Gate
- **Test File**: `tests/safe/test_distributed_mutants.py`
- **Result**: **KILLED (100% caught)**
- **Exception Raised**: `UnreconciledPartitionExecutionError: FATAL MUTANT DETECTED: Local grant 'tok1' executed under unreconciled partition!`
