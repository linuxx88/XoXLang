# Mutation Suite: Epoch Rollback

This document formalizes the implementation and verification of the ÉTAPE 7 adversarial mutant: **Epoch Rollback**.

---

## 1. Mutant Specification

- **Mutant Name**: `MUTANT-EPOCH-ROLLBACK-004`
- **TLA+ Operator**: `AdvanceEpoch_Mutant4` in `experiments/tla/DistributedAlphaOmega_Verification.tla`
- **Python Surface**: `tests/safe/test_distributed_mutants.py` (`test_mutant_4_epoch_rollback_is_killed`)
- **Target Invariant**: `NoStaleEpochExecutionAfterRecovery` and monotonic epoch advancement ($epoch' \ge epoch$)
- **Fault Injected**: An authority epoch is regressed or rolled back to an earlier historical index, or advanced without invalidating and purging previously issued execution grants, allowing obsolete capabilities to re-qualify as live.

---

## 2. Mechanical Verification & Kill Evidence

### 2.1 TLA+ Model Checking
- **Configuration**: `experiments/tla/MC_Mutant4.cfg`
- **Result**: **KILLED in 1.0s**
- **Counterexample Trace**: Depth 3, 163 states generated. TLC detects state where `authorityEpoch = 2` but active grant remains bound to `authorityEpoch = 1`, directly violating `NoStaleEpochExecutionAfterRecovery`.

### 2.2 Python Runtime Gate
- **Test File**: `tests/safe/test_distributed_mutants.py`
- **Result**: **KILLED (100% caught)**
- **Exception Raised**: `EpochRollbackError: FATAL MUTANT DETECTED: Illegal authority epoch rollback from watermark 2 to 1!`
