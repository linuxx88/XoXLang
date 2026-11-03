# Mutation Suite: Partition Allowing Double Execution

This document formalizes the implementation and verification of the ÉTAPE 7 adversarial mutant: **Partition Permitting Two Executions**.

---

## 1. Mutant Specification

- **Mutant Name**: `MUTANT-PARTITION-DOUBLE-EXEC-001`
- **TLA+ Operator**: `NodeExecuteGrant_Mutant1` in `DistributedAlphaOmega_Verification.tla`
- **Python Surface**: `tests/safe/test_distributed_mutants.py`
- **Target Invariant**: `NoCrossPartitionDoubleExecution`
- **Fault Injected**: Removes the cross-partition coordination check and global execution consensus requirement from the execution transition, allowing two network-isolated nodes to execute divergent operational paths ($P_1$ vs $P_2$) for the same event $e_1$.

---

## 2. Mechanical Verification & Kill Evidence

### 2.1 TLA+ Model Checking
- **Configuration**: `experiments/tla/MC_Mutant1.cfg`
- **Result**: **KILLED in 2.0s**
- **Counterexample Trace**: Depth 6, 8,065 states generated. TLC detects:
  - State 5: $N_1$ executes $\langle \text{"tok1"}, e_1, P_1 \rangle$
  - State 6: $N_2$ executes $\langle \text{"tok1"}, e_1, P_2 \rangle$
  - Invariant violation: $P_1 \neq P_2$ for the same event $e_1$.

### 2.2 Python Runtime Gate
- **Test File**: `tests/safe/test_distributed_mutants.py`
- **Result**: **KILLED (100% caught)**
- **Exception Raised**: `CrossPartitionDoubleExecutionError: FATAL MUTANT DETECTED: Cross-partition double execution on event 'e1'!`
