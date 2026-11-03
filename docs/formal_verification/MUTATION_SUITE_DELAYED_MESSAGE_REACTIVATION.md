# Mutation Suite: Delayed Message Reactivating a Purged Resolution

This document formalizes the implementation and verification of the ÉTAPE 7 adversarial mutant: **Delayed Message Reactivating a Resolution**.

---

## 1. Mutant Specification

- **Mutant Name**: `MUTANT-DELAYED-MSG-REACTIVATION-005`
- **TLA+ Operator**: `NodeReceiveMessage_MutantStale` / `Trace 5` in `DistributedAlphaOmega_Verification.tla`
- **Python Surface**: `tests/safe/test_distributed_mutants.py` (`test_mutant_5_delayed_message_reactivating_resolution_is_killed`)
- **Target Invariant**: Freshness invariant, negative evidence exclusion barrier, and `NoStaleEpochExecutionAfterRecovery`
- **Fault Injected**: An in-flight network message containing a previously issued grant or resolution is delayed. In the interim, local evidence changes (e.g., path is excluded, or epoch advances). The delayed message arrives late, and the mutant node bypasses validity checks to re-admit and reactivate the invalidated resolution into active grants.

---

## 2. Mechanical Verification & Kill Evidence

### 2.1 TLA+ Model Checking
- **Configuration**: `experiments/tla/MC_Sound.cfg` / `MC_Mutant4.cfg`
- **Result**: **KILLED**
- **Counterexample Trace**: Message receipt without active evidence/epoch guards violates `NoStaleEpochExecutionAfterRecovery` and atomic evidence consistency.

### 2.2 Python Runtime Gate
- **Test File**: `tests/safe/test_distributed_mutants.py`
- **Result**: **KILLED (100% caught)**
- **Exception Raised**: `DelayedMessageReactivationError: FATAL MUTANT DETECTED: Delayed message reactivated invalidated resolution for event 'e1' on excluded path 'P1'!`
