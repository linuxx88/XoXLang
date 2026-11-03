# Distributed Conformance: Representative TLA+ Traces for Python Runtime

This document formalizes the selection of 5 representative TLA+ execution traces extracted from `DistributedAlphaOmega_Verification.tla` and `DistributedAlphaOmega_CrashRecovery.tla` for 1-to-1 conformance testing in the SAFE Python implementation.

---

## Selected Representative Traces

### Trace 1: Nominal Distributed Synchronization & Single-Shot Execution
- **Initial State**: Nodes $N_1, N_2$ online, network connected ($\neg \text{partitioned}$), epoch 1.
- **Step 1**: $N_1$ issues and materializes grant $g_1 = \langle \text{"tok1"}, e_1, P_1, \text{fp}, \text{Auth1}, 1, C_1 \rangle$.
- **Step 2**: $N_1$ broadcasts `GRANT_SYNC` message to $N_2$.
- **Step 3**: $N_2$ receives message, validates against local evidence, and replicates $g_1$.
- **Step 4**: $N_1$ executes $g_1$ via Write-Ahead Journaling.
- **Step 5**: $N_2$ attempts execution of $g_1$ and is rejected because $\text{"tok1"}$ is globally committed.
- **Verification Target**: Conformance with `NoCrossPartitionDoubleExecution` and atomic single-shot execution.

---

### Trace 2: Split-Brain Network Partition & Post-Reconciliation Conflict Purge
- **Initial State**: System splits into two isolated partitions ($\text{partitioned} = \text{TRUE}$).
- **Step 1**: $N_1$ observes carrier $s_1$ offering $P_1$, issues local grant for $P_1$.
- **Step 2**: $N_2$ mutates evidence to exclude $P_1$, issues local grant for $P_2$.
- **Step 3**: Partitions reconnect ($\text{partitioned} = \text{FALSE}$).
- **Step 4**: $N_1$ and $N_2$ exchange synchronization messages.
- **Step 5**: Both nodes detect contradictory paths ($P_1 \neq P_2$) and divergent fingerprints; stale and conflicting grants are purged synchronously before execution can occur.
- **Verification Target**: Conformance with `NoExecutionUnderUnreconciledPartition` and `NoDuplicateGrantAfterRecovery`.

---

### Trace 3: Crash Prior to Grant Materialization (Volatile Token Loss)
- **Initial State**: $N_1$ online, pending token set empty.
- **Step 1**: $N_1$ registers $\text{"tok1"}$ into volatile pending memory.
- **Step 2**: $N_1$ experiences sudden hardware failure (`NodeCrash(N1)`).
- **Step 3**: $N_1$ recovers (`NodeRecover(N1)`). Volatile memory is wiped; persistent journal contains no entry.
- **Step 4**: System verifies no phantom grants exist and $\text{"tok1"}$ can be cleanly re-issued if needed.
- **Verification Target**: Clean recovery from volatile crashes without orphan grants.

---

### Trace 4: Crash During WAL Consumption & Adversarial Replay Immunity
- **Initial State**: $N_1$ holds active grant $g_1$ in volatile memory; persistent journal empty.
- **Step 1**: Adversary intercepts network packet containing $g_1$.
- **Step 2**: $N_1$ executes $g_1$ via `ExecuteWithWAL`, committing $\text{"tok1"}$ to non-volatile storage.
- **Step 3**: $N_1$ crashes and restarts from persistent storage.
- **Step 4**: Adversary replays intercepted grant message to $N_1$.
- **Step 5**: $N_1$ checks `persistentJournal`, detects $\text{"tok1"}$ already consumed, and drops the replayed grant.
- **Verification Target**: Conformance with `ReplayNeverReExecutesCommittedToken`.

---

### Trace 5: Delayed Out-of-Order Message Under Authority Epoch Churn
- **Initial State**: $N_1$ issues grant $g_1$ under $\text{authorityEpoch} = 1$. Message to $N_2$ is delayed in transit.
- **Step 1**: Authority advances epoch from 1 to 2 (`AdvanceEpoch`).
- **Step 2**: All active nodes advance local authority epoch table to 2.
- **Step 3**: Delayed network message from epoch 1 arrives at $N_2$.
- **Step 4**: $N_2$ evaluates `IsValidGrant`: detects $g_1.\text{authorityEpoch} = 1 \neq 2$, rejecting the grant immediately.
- **Verification Target**: Conformance with `NoStaleEpochExecutionAfterRecovery`.
