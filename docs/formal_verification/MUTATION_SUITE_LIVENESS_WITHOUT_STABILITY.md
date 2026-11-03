# Mutation Suite: Suppression of the Stability Condition for Liveness

This document formalizes the implementation and verification of the ÉTAPE 7 adversarial mutant: **Suppression of the Stability Condition for Liveness**.

---

## 1. Mutant Specification

- **Mutant Name**: `MUTANT-UNCONDITIONAL-LIVENESS-006`
- **TLA+ Operator**: `UnstableSpec` in `experiments/tla/DistributedAlphaOmega_Liveness.tla`
- **Python Surface**: `tests/safe/test_distributed_mutants.py` (`test_mutant_6_suppression_of_stability_condition_causes_starvation`)
- **Target Invariant / Property**: `StableEvidenceEventuallyRestoresProgress` ($\Diamond \text{HasExecuted}$)
- **Fault Injected**: The stability precondition ($\Box \neg \text{partitioned} \land \text{evidence invariance} \land \text{epoch stability}$) is suppressed from the liveness specification. The system is required to guarantee execution under unbounded, perpetual adversarial churn and network instability.

---

## 2. Mechanical Verification & Kill Evidence

### 2.1 TLA+ Model Checking
- **Configuration**: `experiments/tla/MC_Liveness_NoStabilization.cfg`
- **Specification**: `UnstableSpec` (omits $WF_{\text{vars}}(\text{StabilizeEnvironment})$)
- **Result**: **KILLED (Starvation / Livelock Counterexample)**
- **Verification Evidence**: TLC proves that without stabilization fairness, an infinite lasso exists where perpetual partition toggling and evidence mutations continuously invalidate grants prior to execution. The system safely stalls rather than executing illegally, demonstrating that the stability assumption is strictly necessary to guarantee liveness.

### 2.2 Python Runtime Gate
- **Test File**: `tests/safe/test_distributed_mutants.py`
- **Result**: **KILLED (100% caught)**
- **Exception Raised**: `UnstabilizedLivenessStarvationError: FATAL MUTANT DETECTED: System starved under perpetual churn! Liveness is impossible without the environment stabilization condition.`
