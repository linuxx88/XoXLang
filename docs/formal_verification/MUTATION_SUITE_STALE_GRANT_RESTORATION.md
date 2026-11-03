# Mutation Suite: Recovery Restoring an Old Grant

This document formalizes the implementation and verification of the ÉTAPE 7 adversarial mutant: **Recovery Restoring an Old Grant**.

---

## 1. Mutant Specification

- **Mutant Name**: `MUTANT-RECOVERY-STALE-GRANT-003`
- **TLA+ Operator**: `NodeRecover_Mutant3` in `experiments/tla/DistributedAlphaOmega_Verification.tla`
- **Python Surface**: `tests/safe/test_distributed_mutants.py` (`test_mutant_3_recovery_restoring_old_grant_is_killed`)
- **Target Invariant**: `NoDuplicateGrantAfterRecovery` and `NoStaleEpochExecutionAfterRecovery`
- **Fault Injected**: Upon node recovery, volatile state is repopulated from an obsolete historical snapshot containing an already-executed or stale grant without validating against the persistent WAL/ledger or epoch counter, permitting potential duplicate execution.

---

## 2. Mechanical Verification & Kill Evidence

### 2.1 TLA+ Model Checking
- **Configuration**: `experiments/tla/MC_Mutant3.cfg`
- **Result**: **KILLED in 1.1s**
- **Counterexample Trace**: Depth 6, 812 states generated. TLC detects an already-executed token ID present in local grants after recovery without matching persistent audit barriers.

### 2.2 Python Runtime Gate
- **Test File**: `tests/safe/test_distributed_mutants.py`
- **Result**: **KILLED (100% caught)**
- **Exception Raised**: `StaleGrantRestorationError: FATAL MUTANT DETECTED: Recovery restored previously executed grant 'tok1'! Token is already committed in global audit ledger.`
