# Formal Mutation Campaign: SAFE Distributed Alpha-Omega

This document formalizes the mechanical verification of the 4 priority safety invariants in `experiments/tla/DistributedAlphaOmega_Verification.tla` verified via TLC.

---

## Mutation Campaign Summary

| Priority Invariant | Micro 3.1 Formal Definition | Micro 3.2 Reachable Exercising State | Micro 3.3 Mutant Definition | Micro 3.4 TLC Result |
| :--- | :--- | :--- | :--- | :--- |
| **`NoCrossPartitionDoubleExecution`** | At most 1 execution record across all distributed nodes per event | State 5: N1 issues and executes a grant locally under network partition | `Mutant1_Spec`: permits uncoordinated local execution without global consensus check | **Killed in 2s** (Trace depth 6, 8,065 states) |
| **`NoExecutionUnderUnreconciledPartition`** | No execution record tagged as executed under an active partition with divergent evidence | State 4: N1 partitioned with mutated evidence issues a grant | `Mutant2_Spec`: forces execution under active partition and fingerprint divergence | **Killed in 1s** (Trace depth 5, 595 states) |
| **`NoDuplicateGrantAfterRecovery`** | Following full reconciliation and message drain, strict uniqueness of active grants per event | State 4: N1 and N2 receive synchronization messages | `Mutant3_Spec`: injects a conflicting grant (`P1`/`P2`) upon network packet reception | **Killed in 2s** (Trace depth 4, 265 states) |
| **`NoStaleEpochExecutionAfterRecovery`** | Every active grant strictly matches the current authority epoch | State 2: N1 holds a grant issued under epoch 1 | `Mutant4_Spec`: increments authority epoch without purging local grants | **Killed in 1s** (Trace depth 4, 271 states) |

---

## Sound Baseline Model (`SoundSpec`)

- **State Space Explored by TLC**: 828,897 states generated, 73,856 distinct states found.
- **Complete State Graph Search Depth**: 15 transitions.
- **Errors / Safety Violations**: 0 errors found.
- **Mutation Score (Kill Rate)**: **100% (4/4)**.
