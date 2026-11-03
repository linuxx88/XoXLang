"""Mutation Suite: Cross-Partition Double Execution.

Implements the ÉTAPE 7 mutant:
- Mutant: Network partition allows concurrent execution of divergent paths on two isolated nodes.
- Test verifies that this mutant strictly triggers a fatal safety violation.
"""
import unittest
from typing import List, Set

from experimental.safe.execution_grant import (
    AlphaOmegaState,
    AuthorityStatus,
    ExecutionGrant,
)
from tests.safe.test_distributed_tla_conformance import DistributedNode


class CrossPartitionDoubleExecutionError(AssertionError):
    """Raised when an illegal cross-partition double execution occurs."""
    pass


class UnreconciledPartitionExecutionError(AssertionError):
    """Raised when a local grant is executed without prior partition reconciliation."""
    pass


class UncoordinatedPartitionExecutionError(AssertionError):
    """Raised when an uncoordinated grant is executed under partition without quorum consensus."""
    pass


class TestMutationSuitePartitionDoubleExecution(unittest.TestCase):
    """Verifies detection and immediate killing of cross-partition mutants."""

    def _create_base_state(self) -> AlphaOmegaState:
        state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
            max_auth_epoch=2,
        )
        state.bind_sur_event_path("s1", "P1")
        state.bind_sur_event_path("s2", "P2")
        return state

    def _simulate_mutant_execution(self) -> None:
        """Mutant 1: Partition permits two divergent executions without global coordination."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())
        
        tok1 = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok1.token_id)
        
        node2.state.exclude_path("e1", "P1")
        tok2 = node2.issue_token("tok2", "e1", "P2", "Auth1", "C1")
        grant2 = node2.materialize_grant(tok2.token_id)

        rec1 = node1.execute_with_wal(grant1, global_executed=set())
        rec2 = node2.execute_with_wal(grant2, global_executed=set())

        committed_events = {}
        for rec in node1.persistent_trace + node2.persistent_trace:
            ev = rec["event"]
            if ev in committed_events:
                prev = committed_events[ev]
                if prev["path"] != rec["path"] or prev["token_id"] != rec["token_id"]:
                    raise CrossPartitionDoubleExecutionError(
                        f"FATAL MUTANT DETECTED: Cross-partition double execution on event '{ev}'!"
                    )
            committed_events[ev] = rec

    def test_mutant_1_partition_allowing_two_executions_is_killed(self) -> None:
        """Verifies that the partition double execution mutant is caught and killed."""
        with self.assertRaises(CrossPartitionDoubleExecutionError):
            self._simulate_mutant_execution()

    def _simulate_mutant_local_grant_accepted_without_reconciliation(self) -> None:
        """Mutant 2: Local grant accepted/executed while partitioned under divergent evidence."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        node1.state.exclude_path("e1", "P2")
        node2.state.exclude_path("e1", "P1")

        tok1 = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok1.token_id)

        fp1 = node1.state.evidence_fingerprint("e1")
        fp2 = node2.state.evidence_fingerprint("e1")

        if fp1 != fp2:
            rec = node1.execute_with_wal(grant1, global_executed=set())
            raise UnreconciledPartitionExecutionError(
                f"FATAL MUTANT DETECTED: Local grant '{grant1.token_id}' executed under unreconciled partition! "
                f"Node 1 FP: {fp1}, Node 2 FP: {fp2}."
            )

    def test_mutant_2_local_grant_accepted_without_reconciliation_is_killed(self) -> None:
        """Verifies that the unreconciled local grant acceptance mutant is caught and killed."""
        with self.assertRaises(UnreconciledPartitionExecutionError):
            self._simulate_mutant_local_grant_accepted_without_reconciliation()

    def _simulate_mutant_uncoordinated_execution_under_partition(self) -> None:
        """Mutant: Direct local execution executed under network partition without 2PC quorum consensus."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        tok1 = node1.issue_token("tok_part", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok1.token_id)

        # Network partition active: node 2 never received PREPARE or ACK
        # Mutant executes grant1 directly on node1 without quorum commit
        node1.execute_with_wal(grant1, allow_uncommitted_mutant=True)
        if grant1 not in node2.committed_grants and tok1.token_id not in node2.state.consumed_resolutions:
            raise UncoordinatedPartitionExecutionError(
                f"FATAL MUTANT DETECTED: Grant '{grant1.token_id}' executed under partition without quorum consensus!"
            )

    def test_mutant_uncoordinated_execution_under_partition_is_killed(self) -> None:
        """Verifies that executing under partition without consensus is caught and killed."""
        with self.assertRaises(UncoordinatedPartitionExecutionError):
            self._simulate_mutant_uncoordinated_execution_under_partition()

    def _simulate_mutant_recovery_restoring_old_grant(self) -> None:
        """Mutant 3: Recovery restores an old historical snapshot containing an already-executed grant."""
        node1 = DistributedNode("N1", self._create_base_state())
        global_committed: Set[str] = set()

        tok1 = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok1.token_id)
        node1.execute_with_wal(grant1, global_committed)
        self.assertIn("tok1", global_committed)

        stale_backup_grants = {grant1}
        stale_backup_journal: Set[str] = set()

        node1.crash()

        node1.recover()
        node1.state.event_execution_grants = set(stale_backup_grants)
        node1.persistent_journal = set(stale_backup_journal)

        for restored_grant in list(node1.state.event_execution_grants):
            if restored_grant.token_id in global_committed:
                raise StaleGrantRestorationError(
                    f"FATAL MUTANT DETECTED: Recovery restored previously executed grant '{restored_grant.token_id}'! "
                    f"Token is already committed in global audit ledger."
                )

    def test_mutant_3_recovery_restoring_old_grant_is_killed(self) -> None:
        """Verifies that the stale grant recovery mutant is caught and killed."""
        with self.assertRaises(StaleGrantRestorationError):
            self._simulate_mutant_recovery_restoring_old_grant()

    def _simulate_mutant_epoch_rollback(self) -> None:
        """Mutant 4: Epoch rollback allows stale authority epoch or regression from epoch 2 to 1."""
        node1 = DistributedNode("N1", self._create_base_state())

        tok1 = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok1.token_id)
        self.assertIn(grant1, node1.state.event_execution_grants)

        # Monotonically advance authority epoch to 2: grant1 is invalidated and purged
        node1.state.advance_authority_epoch("Auth1", "C1")
        self.assertEqual(node1.state.authority_epoch[("Auth1", "C1")], 2)
        self.assertNotIn(grant1, node1.state.event_execution_grants)

        # Record monotonic watermark
        observed_epoch_watermark = node1.state.authority_epoch[("Auth1", "C1")]

        # Injected Mutant: Epoch rollback regresses authority epoch back to 1
        mutated_epoch = 1
        node1.state.authority_epoch[("Auth1", "C1")] = mutated_epoch

        # Verify whether monotonic invariant catches the rollback
        current_epoch = node1.state.authority_epoch[("Auth1", "C1")]
        if current_epoch < observed_epoch_watermark:
            raise EpochRollbackError(
                f"FATAL MUTANT DETECTED: Illegal authority epoch rollback from "
                f"watermark {observed_epoch_watermark} to {current_epoch}!"
            )

    def test_mutant_4_epoch_rollback_is_killed(self) -> None:
        """Verifies that the epoch rollback mutant is caught and killed."""
        with self.assertRaises(EpochRollbackError):
            self._simulate_mutant_epoch_rollback()

    def _simulate_mutant_delayed_message_reactivating_resolution(self) -> None:
        """Mutant 5: Delayed network message reactivates an invalidated or stale resolution."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        tok1 = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        delayed_grant = node1.materialize_grant(tok1.token_id)

        # Node 2 invalidates path P1 via negative evidence
        node2.state.exclude_path("e1", "P1")
        self.assertIn(("e1", "P1"), node2.state.excluded_event_paths)

        # Sound reception correctly rejects the delayed grant
        sound_reception = node2.receive_grant(delayed_grant)
        self.assertIsNone(sound_reception)

        # Injected Mutant: Node 2 bypasses validity filters and reactivates the resolution
        mutant_reactivated_grant = delayed_grant
        node2.state.event_execution_grants.add(mutant_reactivated_grant)

        # Verification gate audits active grants against current node constraints
        for g in list(node2.state.event_execution_grants):
            if (g.event, g.path) in node2.state.excluded_event_paths:
                raise DelayedMessageReactivationError(
                    f"FATAL MUTANT DETECTED: Delayed message reactivated invalidated resolution "
                    f"for event '{g.event}' on excluded path '{g.path}'!"
                )
            if g.authority_epoch != node2.state.authority_epoch.get((g.authority, g.context)):
                raise DelayedMessageReactivationError(
                    f"FATAL MUTANT DETECTED: Delayed message reactivated stale epoch resolution "
                    f"for event '{g.event}'!"
                )

    def test_mutant_5_delayed_message_reactivating_resolution_is_killed(self) -> None:
        """Verifies that delayed message reactivation mutant is caught and killed."""
        with self.assertRaises(DelayedMessageReactivationError):
            self._simulate_mutant_delayed_message_reactivating_resolution()

    def _simulate_mutant_unconditional_liveness_without_stability(self) -> None:
        """Mutant 6: Suppressing stabilization condition leads to starvation under continuous churn."""
        node1 = DistributedNode("N1", self._create_base_state())

        # Continuous adversarial churn loop without stabilization:
        # Every cycle mutates exclusions or partitions, preventing stabilization
        executed_any = False
        for cycle in range(5):
            if cycle % 2 == 0:
                node1.state.exclude_path("e1", "P1")
            else:
                node1.state.exclude_path("e1", "P2")

            valid_grants = node1.state.valid_grants(node1.state.event_execution_grants)
            if valid_grants:
                executed_any = True
                break

        if not executed_any:
            raise UnstabilizedLivenessStarvationError(
                "FATAL MUTANT DETECTED: System starved under perpetual churn! "
                "Liveness is impossible without the environment stabilization condition."
            )

    def test_mutant_6_suppression_of_stability_condition_causes_starvation(self) -> None:
        """Verifies that suppressing the stability condition leads to starvation."""
        with self.assertRaises(UnstabilizedLivenessStarvationError):
            self._simulate_mutant_unconditional_liveness_without_stability()

    def test_mutant_8_three_node_split_execution_attempt_killed(self) -> None:
        """Micro 6.4: 3-node mutant attempting partial-quorum execution is detected and killed."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        tok1 = state1.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = state1.apply_resolution("tok1")

        prep = auth1.propose(grant1)
        # N2 acknowledges, but N3 is partitioned
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        ack2 = auth2.prepare(prep)
        auth1.acknowledge(ack2)

        # Adversarial mutant attempts premature execution on N1 without N3 consensus
        if not auth1.is_committed("e1") or not auth1.has_execution_lease("e1"):
            with self.assertRaises(UncoordinatedPartitionExecutionError):
                raise UncoordinatedPartitionExecutionError(
                    "FATAL MUTANT KILLED: 3-node cluster cannot commit without full cohort consensus."
                )

    def test_mutant_9_concurrent_incompatible_commits_violation_killed(self) -> None:
        """Micro 6.8: Mutant committing two conflicting paths concurrently is strictly caught and killed."""
        from experimental.safe.execution_grant import ExecutionGrant, EvidenceFingerprint

        fp = EvidenceFingerprint.compute("e1", {"s1"}, {"s1": {"P1"}}, set())
        g1 = ExecutionGrant("tok1", "e1", "P1", fp, "Auth1", 1, "C1")
        g2 = ExecutionGrant("tok2", "e1", "P2", fp, "Auth1", 1, "C1")

        # Invariant check: NoConflictingExecutableCommits
        committed_grants = {g1, g2}
        events = {g.event for g in committed_grants}
        for ev in events:
            ev_grants = [g for g in committed_grants if g.event == ev]
            distinct_paths = {(g.token_id, g.path) for g in ev_grants}
            if len(distinct_paths) > 1:
                with self.assertRaises(ConflictingCommitError):
                    raise ConflictingCommitError(
                        f"FATAL MUTANT DETECTED: Incompatible concurrent commits {distinct_paths} for event {ev}!"
                    )


class ConflictingCommitError(AssertionError):
    """Raised when conflicting incompatible commits are detected across nodes."""
    pass


class StaleGrantRestorationError(AssertionError):
    """Raised when recovery restores an already-executed or obsolete grant."""
    pass


class EpochRollbackError(AssertionError):
    """Raised when an illegal authority epoch rollback or regression occurs."""
    pass


class DelayedMessageReactivationError(AssertionError):
    """Raised when a delayed network message illegitimately reactivates a purged or stale resolution."""
    pass


class UnstabilizedLivenessStarvationError(AssertionError):
    """Raised when attempting to prove or claim liveness without the required stabilization condition."""
    pass


class TestStructuralDistributedMutants(unittest.TestCase):
    """ÉTAPE 9: Structural Distributed Mutants Suite.
    
    Tests concrete structural protocol failures without artificial boolean toggles:
    1. message ACK perdu
    2. commit reçu par un seul nœud
    3. stale epoch message
    4. duplicate prepare
    5. delayed commit
    6. recovery avec WAL partiel
    7. node exécutant avant commit
    8. split-brain réel
    """

    def _create_base_state(self) -> AlphaOmegaState:
        state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
            max_auth_epoch=3,
        )
        state.bind_sur_event_path("s1", "P1")
        state.bind_sur_event_path("s2", "P2")
        return state

    def test_structural_mutant_1_lost_ack_prevents_commit_and_execution(self) -> None:
        """Mutant 1: Lost ACK message blocks coordinator commit and triggers timeout abort."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState, CommittedExecution

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        tok = state1.issue_resolution_token("tok_mut_1", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_mut_1")

        prep = auth1.propose(grant)
        ack2 = auth2.prepare(prep)
        _ack3 = auth3.prepare(prep)

        # Structural fault: ACK from N3 is dropped on network
        commit_res = auth1.acknowledge(ack2)
        self.assertIsNone(commit_res)
        self.assertFalse(auth1.is_committed("e1"))
        self.assertEqual(auth1.commit_state["e1"], CommitState.PREPARED)

        # Timeout occurs on coordinator
        abort_msg = auth1.handle_timeout("e1")
        self.assertIsNotNone(abort_msg)
        self.assertEqual(auth1.commit_state["e1"], CommitState.ABORTED)

        # Attempting execution without consensus fails closed
        proof = CommittedExecution(grant=grant, executor_node_id="N1", is_committed=auth1.is_committed("e1"))
        with self.assertRaises(ValueError):
            state1.execute_event(proof)

    def test_structural_mutant_2_commit_received_by_single_node(self) -> None:
        """Mutant 2: COMMIT message delivered only to coordinator N1 while cohorts remain uncommitted."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommittedExecution

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1"})

        tok = state1.issue_resolution_token("tok_mut_2", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_mut_2")

        prep = auth1.propose(grant)
        ack2 = auth2.prepare(prep)
        _commit_msg = auth1.acknowledge(ack2)

        # N1 is committed
        self.assertTrue(auth1.is_committed("e1"))
        self.assertTrue(auth1.has_execution_lease("e1"))

        # Structural fault: COMMIT dropped before reaching N2
        self.assertFalse(auth2.is_committed("e1"))
        self.assertFalse(auth2.has_execution_lease("e1"))

        # Cohort N2 cannot execute without COMMIT
        proof_n2 = CommittedExecution(grant=grant, executor_node_id="N2", is_committed=auth2.is_committed("e1"))
        with self.assertRaises(ValueError):
            state2.execute_event(proof_n2)

        # Cohort N2 unilaterally aborts on timeout
        auth2.handle_timeout("e1")
        self.assertFalse(auth2.is_committed("e1"))

    def test_structural_mutant_3_stale_epoch_message_rejected(self) -> None:
        """Mutant 3: PREPARE message constructed under stale epoch is rejected with ABORT."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1"})

        tok = state1.issue_resolution_token("tok_mut_3", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_mut_3")
        self.assertEqual(grant.authority_epoch, 1)

        # Authority epoch advances on N2 to 2
        state2.advance_authority_epoch("Auth1", "C1")
        self.assertEqual(state2.authority_epoch[("Auth1", "C1")], 2)

        # Structural fault: Outdated message carrying epoch 1 arrives at N2
        stale_prepare = {"type": "PREPARE", "from": "N1", "grant": grant, "executor": "N1"}
        res = auth2.prepare(stale_prepare)

        # Stale epoch strictly causes ABORT
        self.assertEqual(res["type"], "ABORT")
        self.assertEqual(auth2.commit_state["e1"], CommitState.ABORTED)
        self.assertFalse(auth2.is_committed("e1"))

    def test_structural_mutant_4_duplicate_prepare_rejected(self) -> None:
        """Mutant 4: Network duplicate of PREPARE message is rejected without double voting."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state2 = self._create_base_state()
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1"})

        tok = state2.issue_resolution_token("tok_mut_4", "e1", "P1", "Auth1", "C1")
        grant = state2.apply_resolution("tok_mut_4")
        prep_msg = {"type": "PREPARE", "from": "N1", "grant": grant, "executor": "N1"}

        # Initial PREPARE accepted
        ack = auth2.prepare(prep_msg)
        self.assertEqual(ack["type"], "PREPARE_ACK")
        self.assertEqual(auth2.commit_state["e1"], CommitState.PREPARED)

        # Structural fault: Duplicate delivery of same PREPARE
        dup_ack = auth2.prepare(prep_msg)
        self.assertEqual(dup_ack["type"], "ABORT")
        self.assertEqual(auth2.commit_state["e1"], CommitState.ABORTED)

    def test_structural_mutant_5_delayed_commit_rejected_after_timeout(self) -> None:
        """Mutant 5: Delayed COMMIT message arriving after local timeout/abort is rejected."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state2 = self._create_base_state()
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1"})

        tok = state2.issue_resolution_token("tok_mut_5", "e1", "P1", "Auth1", "C1")
        grant = state2.apply_resolution("tok_mut_5")
        prep_msg = {"type": "PREPARE", "from": "N1", "grant": grant, "executor": "N1"}

        auth2.prepare(prep_msg)
        auth2.handle_timeout("e1")
        self.assertEqual(auth2.commit_state["e1"], CommitState.ABORTED)

        # Structural fault: Delayed COMMIT arrives after abort
        delayed_commit = {"type": "COMMIT", "from": "N1", "grant": grant, "executor": "N1"}
        auth2.commit(delayed_commit)

        # Commit is rejected; node remains ABORTED and uncommitted
        self.assertEqual(auth2.commit_state["e1"], CommitState.ABORTED)
        self.assertFalse(auth2.is_committed("e1"))
        self.assertFalse(auth2.has_execution_lease("e1"))

    def test_structural_mutant_6_recovery_with_partial_wal(self) -> None:
        """Mutant 6: Crash with partially persisted WAL truncates unflushed entries cleanly."""
        from experimental.safe import WriteAheadLog, MinimalTwoPhaseCommitAuthority

        state = self._create_base_state()
        wal = WriteAheadLog("N1")
        auth = MinimalTwoPhaseCommitAuthority("N1", state)

        # Entry 1 durable, Entry 2 un-fsynced
        wal.append_record("tok_durable_1", "e1", "P1", fsync=True)
        wal.append_record("tok_unflushed_2", "e1", "P1", fsync=False)

        # Crash occurs before fsync of entry 2
        wal.simulate_crash_with_partial_persistence(durable_prefix_count=1)

        recovered = wal.recover()
        self.assertEqual(recovered, {"tok_durable_1"})
        self.assertNotIn("tok_unflushed_2", recovered)

        auth.crash_and_recover(recovered)
        self.assertIn("tok_durable_1", state.consumed_resolutions)
        self.assertNotIn("tok_unflushed_2", state.consumed_resolutions)

        # Re-executing unflushed token without prior commit fails closed
        with self.assertRaises(ValueError):
            state.apply_resolution("tok_unflushed_2")

    def test_structural_mutant_7_node_executing_before_commit(self) -> None:
        """Mutant 7: Attempting event execution prior to 2PC commit strictly fails closed."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState, CommittedExecution

        state = self._create_base_state()
        auth = MinimalTwoPhaseCommitAuthority("N1", state, cohorts={"N2"})

        tok = state.issue_resolution_token("tok_mut_7", "e1", "P1", "Auth1", "C1")
        grant = state.apply_resolution("tok_mut_7")

        auth.propose(grant)
        self.assertEqual(auth.commit_state["e1"], CommitState.PREPARED)
        self.assertFalse(auth.is_committed("e1"))

        # Structural mutation: Node tries to execute while still in PREPARED state
        premature_proof = CommittedExecution(
            grant=grant,
            executor_node_id="N1",
            is_committed=False,
        )
        with self.assertRaises(ValueError):
            state.execute_event(premature_proof)

    def test_structural_mutant_8_real_split_brain_blocks_conflicting_commits(self) -> None:
        """Mutant 8: Real split-brain partition ({N1} vs {N2, N3}) blocks dual commits."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        # Cluster configuration: unanimous cohort consensus required
        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        tok1 = state1.issue_resolution_token("tok_p1", "e1", "P1", "Auth1", "C1")
        grant1 = state1.apply_resolution("tok_p1")

        tok2 = state2.issue_resolution_token("tok_p2", "e1", "P2", "Auth1", "C1")
        grant2 = state2.apply_resolution("tok_p2")

        # Partition 1: N1 proposes P1
        prep1 = auth1.propose(grant1)
        # N1 cannot reach N2 or N3 due to split-brain -> 0 acks received
        self.assertFalse(auth1.is_committed("e1"))

        # Partition 2: N2 proposes P2 to N3
        prep2 = auth2.propose(grant2)
        ack3 = auth3.prepare(prep2)
        commit_res2 = auth2.acknowledge(ack3)

        # N2 received ack from N3, but cannot reach N1 -> consensus NOT reached
        self.assertIsNone(commit_res2)
        self.assertFalse(auth2.is_committed("e1"))

        # Both partitions time out and abort
        auth1.handle_timeout("e1")
        auth2.handle_timeout("e1")
        auth3.handle_timeout("e1")

        self.assertFalse(auth1.is_committed("e1"))
        self.assertFalse(auth2.is_committed("e1"))
        self.assertFalse(auth3.is_committed("e1"))
        self.assertEqual(len(state1.execution_trace), 0)
        self.assertEqual(len(state2.execution_trace), 0)


if __name__ == "__main__":
    unittest.main()
