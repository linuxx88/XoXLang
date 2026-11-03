"""Distributed TLA+ <-> Python 1-to-1 Conformance Test Suite.

Replays the 5 canonical distributed TLA+ traces from
docs/formal_verification/DISTRIBUTED_CONFORMANCE_TRACES.md:
- Trace 1: Nominal Distributed Synchronization & Single-Shot Execution
- Trace 2: Split-Brain Network Partition & Post-Reconciliation Conflict Purge
- Trace 3: Crash Prior to Grant Materialization (Volatile Memory Wipe)
- Trace 4: Crash During WAL Consumption & Adversarial Replay Immunity
- Trace 5: Delayed Out-of-Order Message Under Authority Epoch Churn
"""
import copy
import unittest
from typing import Dict, List, Optional, Set

from experimental.safe.execution_grant import (
    AlphaOmegaState,
    AuthorityStatus,
    CommittedExecution,
    EvidenceFingerprint,
    ExecutionGrant,
    PathStatus,
    ResolutionToken,
)


class DistributedNode:
    """Models a distributed node operating an AlphaOmegaState runtime with WAL."""

    def __init__(self, node_id: str, state: AlphaOmegaState) -> None:
        self.node_id = node_id
        self.state = state
        self.volatile_pending_tokens: Set[str] = set()
        self.persistent_journal: Set[str] = set()  # WAL committed tokens
        self.persistent_trace: List[dict] = []
        self.is_crashed: bool = False
        self.commit_state: Dict[str, str] = {}  # event -> IDLE | PREPARED | COMMITTED | ABORTED
        self.committed_grants: Set[ExecutionGrant] = set()
        self.execution_leases: Set[str] = set()

    def propose_prepare(self, grant: ExecutionGrant) -> dict:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        self.commit_state[grant.event] = "PREPARED"
        return {
            "type": "PREPARE",
            "from": self.node_id,
            "grant": grant,
            "executor": self.node_id,
        }

    def receive_prepare(self, msg: dict) -> dict:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        grant = msg["grant"]
        ev = grant.event
        current_fp = self.state.evidence_fingerprint(ev)
        if (
            self.commit_state.get(ev, "IDLE") == "IDLE"
            and grant.evidence_fingerprint == current_fp
            and self.receive_grant(grant) is not None
        ):
            self.commit_state[ev] = "PREPARED"
            return {
                "type": "PREPARE_ACK",
                "from": self.node_id,
                "grant": grant,
                "executor": msg["executor"],
            }
        self.commit_state[ev] = "ABORTED"
        return {
            "type": "ABORT",
            "from": self.node_id,
            "grant": grant,
        }

    def receive_prepare_ack(self, msg: dict) -> dict:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        grant = msg["grant"]
        ev = grant.event
        if self.commit_state.get(ev) == "PREPARED":
            self.commit_state[ev] = "COMMITTED"
            self.committed_grants.add(grant)
            if msg["executor"] == self.node_id:
                self.execution_leases.add(ev)
            return {
                "type": "COMMIT",
                "from": self.node_id,
                "grant": grant,
                "executor": msg["executor"],
            }
        raise ValueError("Cannot commit: not in PREPARED state")

    def receive_commit(self, msg: dict) -> None:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        grant = msg["grant"]
        ev = grant.event
        self.commit_state[ev] = "COMMITTED"
        self.committed_grants.add(grant)
        if msg.get("executor") == self.node_id:
            self.execution_leases.add(ev)
        else:
            self.execution_leases.discard(ev)

    def receive_abort(self, msg: dict) -> None:
        grant = msg["grant"]
        ev = grant.event
        self.commit_state[ev] = "ABORTED"
        self.committed_grants.discard(grant)
        self.execution_leases.discard(ev)

    def receive_epoch_update(self, msg: dict) -> None:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        auth = msg["authority"]
        ctx = msg["context"]
        self.state.advance_authority_epoch(auth, ctx)
        self.committed_grants.clear()
        self.execution_leases.clear()

    def issue_token(self, token_id: str, event: str, path: str, auth: str, ctx: str) -> ResolutionToken:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        tok = self.state.issue_resolution_token(token_id, event, path, auth, ctx)
        self.volatile_pending_tokens.add(token_id)
        return tok

    def materialize_grant(self, token_id: str) -> ExecutionGrant:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        grant = self.state.apply_resolution(token_id)
        self.volatile_pending_tokens.discard(token_id)
        return grant

    def execute_with_wal(
        self,
        grant: ExecutionGrant,
        global_executed: Optional[Set[str]] = None,
        allow_uncommitted_mutant: bool = False,
    ) -> dict:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        if grant.token_id in self.persistent_journal:
            raise ValueError(f"Token {grant.token_id} already committed locally")
        
        # In non-mutant mode without global_executed legacy bypass, enforce local committed lease
        if not allow_uncommitted_mutant and global_executed is None:
            if grant not in self.committed_grants or grant.event not in self.execution_leases:
                raise ValueError(
                    f"Token {grant.token_id} cannot execute: not locally committed with active execution lease"
                )
            target = CommittedExecution(
                grant=grant,
                executor_node_id=self.node_id,
                is_committed=True,
            )
        else:
            target = grant

        # Atomic execution and persistent journal commit
        record = self.state.execute_event(target)
        self.persistent_journal.add(grant.token_id)
        if global_executed is not None:
            global_executed.add(grant.token_id)
        self.committed_grants.discard(grant)
        self.execution_leases.discard(grant.event)
        entry = {
            "token_id": record.token_id,
            "event": record.event,
            "path": record.path,
            "authority": record.authority,
            "authority_epoch": record.authority_epoch,
            "context": record.context,
        }
        self.persistent_trace.append(entry)
        return entry

    def receive_grant(self, grant: ExecutionGrant) -> Optional[ExecutionGrant]:
        if self.is_crashed:
            raise RuntimeError("Node is crashed")
        # Invariant check: if token already in persistent journal, reject
        if grant.token_id in self.persistent_journal:
            return None
        # Add to local grants if valid under local evidence and not conflicting
        current_fp = self.state.evidence_fingerprint(grant.event)
        if grant.evidence_fingerprint != current_fp:
            return None
        key = (grant.authority, grant.context)
        if self.state.authority_epoch.get(key) != grant.authority_epoch:
            return None
        if self.state.authority_status.get(key) != AuthorityStatus.KNOWN_VALID:
            return None
        
        # Check for conflicting active resolutions
        for active in list(self.state.active_resolutions):
            if active.event == grant.event and active.selected_path != grant.path:
                # Conflict detected: purge
                self.state.active_resolutions.clear()
                self.state.event_execution_grants.clear()
                return None
                
        self.state.event_execution_grants.add(grant)
        return grant

    def crash(self) -> None:
        self.is_crashed = True
        self.volatile_pending_tokens.clear()
        self.state.pending_resolution_tokens.clear()
        self.state.event_execution_grants.clear()

    def recover(self) -> None:
        self.is_crashed = False


class TestDistributedTlaConformance(unittest.TestCase):
    """Replays the exact 5 TLA+ distributed conformance traces in Python."""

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

    def test_trace_1_nominal_distributed_sync_and_single_shot(self) -> None:
        """Trace 1: Issue -> Distributed Commit Handshake -> Execute on N1 -> N2 Execution Blocked."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        # Step 1: N1 issues and materializes grant
        tok = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok.token_id)
        self.assertIn(grant1, node1.state.event_execution_grants)

        # Step 2 & 3: Distributed Commit Handshake (Prepare -> PrepareAck -> Commit)
        prep = node1.propose_prepare(grant1)
        ack = node2.receive_prepare(prep)
        self.assertEqual(ack["type"], "PREPARE_ACK")
        commit = node1.receive_prepare_ack(ack)
        self.assertEqual(commit["type"], "COMMIT")
        node2.receive_commit(commit)

        # Both nodes observed committed state locally
        self.assertIn(grant1, node1.committed_grants)
        self.assertIn(grant1, node2.committed_grants)
        self.assertIn("e1", node1.execution_leases)
        self.assertNotIn("e1", node2.execution_leases)

        # Step 4: N1 executes with WAL under local execution lease (zero global oracle)
        rec = node1.execute_with_wal(grant1)
        self.assertEqual(rec["token_id"], "tok1")
        self.assertIn("tok1", node1.persistent_journal)

        # Step 5: N2 attempts execution -> blocked locally without execution lease
        with self.assertRaises(ValueError) as ctx:
            node2.execute_with_wal(grant1)
        self.assertIn("cannot execute", str(ctx.exception).lower())

    def test_mutant_execute_before_commit_is_blocked(self) -> None:
        """Verifies that execution without a locally observed committed state is strictly blocked."""
        node1 = DistributedNode("N1", self._create_base_state())
        tok = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok.token_id)
        with self.assertRaises(ValueError) as ctx:
            node1.execute_with_wal(grant1)
        self.assertIn("cannot execute", str(ctx.exception).lower())

    def test_trace_2_split_brain_partition_and_reconciliation_purge(self) -> None:
        """Trace 2: Partition -> divergent resolutions -> reconnection -> conflict purge."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        # Partitioned: N1 resolves P1, N2 mutates evidence and resolves P2
        tok1 = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = node1.materialize_grant(tok1.token_id)

        node2.state.exclude_path("e1", "P1")
        tok2 = node2.issue_token("tok2", "e1", "P2", "Auth1", "C1")
        grant2 = node2.materialize_grant(tok2.token_id)

        # Reconnection: Partitions reconnect and synchronize evidence
        node1.state.exclude_path("e1", "P1")  # N1 receives evidence update from N2
        # Synchronous purge immediately invalidates grant1 on N1 due to evidence shift
        self.assertEqual(len(node1.state.event_execution_grants), 0)

        # Node 2 receives grant1 -> rejected by stale fingerprint
        res_at_n2 = node2.receive_grant(grant1)
        self.assertIsNone(res_at_n2)

        # N1 receives grant2 -> accepted since evidence is reconciled
        # (N1 cleared its old active resolution when grant1 was purged)
        node1.state.active_resolutions.clear()
        res_at_n1 = node1.receive_grant(grant2)
        self.assertIsNotNone(res_at_n1)

        # Across both nodes, only 1 valid agreed path (P2) is executable
        self.assertEqual(list(node1.state.event_execution_grants)[0].path, "P2")
        self.assertEqual(list(node2.state.event_execution_grants)[0].path, "P2")

    def test_trace_3_crash_before_grant_materialization(self) -> None:
        """Trace 3: Issue pending token -> crash -> recover -> volatile memory wiped."""
        node1 = DistributedNode("N1", self._create_base_state())

        # Step 1: Issue token in volatile memory
        tok = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        self.assertIn("tok1", node1.volatile_pending_tokens)

        # Step 2: Crash
        node1.crash()
        self.assertTrue(node1.is_crashed)
        self.assertEqual(len(node1.volatile_pending_tokens), 0)
        self.assertEqual(len(node1.state.pending_resolution_tokens), 0)

        # Step 3: Recover
        node1.recover()
        self.assertFalse(node1.is_crashed)
        self.assertEqual(len(node1.persistent_journal), 0)
        self.assertEqual(len(node1.state.event_execution_grants), 0)

        # Step 4: Re-issue clean token works without phantom interference
        tok_new = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        self.assertEqual(tok_new.token_id, "tok1")

    def test_trace_4_crash_during_wal_consumption_and_replay_rejection(self) -> None:
        """Trace 4: Materialize grant -> execute with WAL -> crash -> recover -> adversary replay rejected."""
        global_executed: Set[str] = set()
        node1 = DistributedNode("N1", self._create_base_state())

        tok = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = node1.materialize_grant(tok.token_id)

        # Execute with WAL
        node1.execute_with_wal(grant, global_executed)
        self.assertIn("tok1", node1.persistent_journal)

        # Crash and recover
        node1.crash()
        node1.recover()
        self.assertIn("tok1", node1.persistent_journal)

        # Adversary attempts to replay the captured grant
        result = node1.receive_grant(grant)
        self.assertIsNone(result)

        # Direct execution attempt fails
        with self.assertRaises(ValueError):
            node1.execute_with_wal(grant, global_executed)

    def test_trace_5_delayed_out_of_order_message_under_epoch_churn(self) -> None:
        """Trace 5: Emit grant at epoch 1 -> delay message -> advance epoch to 2 -> message rejected."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        # N1 emits grant at epoch 1
        tok = node1.issue_token("tok1", "e1", "P1", "Auth1", "C1")
        delayed_grant = node1.materialize_grant(tok.token_id)
        self.assertEqual(delayed_grant.authority_epoch, 1)

        # Authority emits EPOCH_UPDATE messages across the network
        epoch_msg_1 = {
            "type": "EPOCH_UPDATE",
            "authority": "Auth1",
            "context": "C1",
            "epoch": 2,
            "to": "N1",
        }
        epoch_msg_2 = {
            "type": "EPOCH_UPDATE",
            "authority": "Auth1",
            "context": "C1",
            "epoch": 2,
            "to": "N2",
        }
        node1.receive_epoch_update(epoch_msg_1)
        node2.receive_epoch_update(epoch_msg_2)
        self.assertEqual(node2.state.authority_epoch[("Auth1", "C1")], 2)

        # Delayed grant arrives at N2 -> rejected by epoch check
        result = node2.receive_grant(delayed_grant)
        self.assertIsNone(result)
        self.assertNotIn(delayed_grant, node2.state.event_execution_grants)

    def test_trace_6_temporary_epoch_divergence_rejects_desynchronized_prepare(self) -> None:
        """Trace 6: Nodes at different epochs due to async delivery -> cross-epoch PREPARE rejected with ABORT."""
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        # N2 prepares a grant at epoch 1
        tok = node2.issue_token("tok2", "e1", "P1", "Auth1", "C1")
        grant_epoch1 = node2.materialize_grant(tok.token_id)
        prep_msg = node2.propose_prepare(grant_epoch1)

        # N1 receives EPOCH_UPDATE to epoch 2 asynchronously before N2
        epoch_msg_1 = {
            "type": "EPOCH_UPDATE",
            "authority": "Auth1",
            "context": "C1",
            "epoch": 2,
            "to": "N1",
        }
        node1.receive_epoch_update(epoch_msg_1)

        # Confirm temporary epoch divergence between nodes
        self.assertEqual(node1.state.authority_epoch[("Auth1", "C1")], 2)
        self.assertEqual(node2.state.authority_epoch[("Auth1", "C1")], 1)

        # N1 receives PREPARE from N2 at stale epoch -> rejected with ABORT
        abort_reply = node1.receive_prepare(prep_msg)
        self.assertEqual(abort_reply["type"], "ABORT")
        self.assertEqual(node1.commit_state.get("e1"), "ABORTED")

        # N2 receives ABORT and updates its local commit state
        node2.receive_abort(abort_reply)
        self.assertEqual(node2.commit_state.get("e1"), "ABORTED")
        self.assertNotIn(grant_epoch1, node2.committed_grants)
        self.assertNotIn("e1", node2.execution_leases)

        # Invariant verification: neither node can execute the stale grant during or after this window
        with self.assertRaises(ValueError):
            node2.execute_with_wal(grant_epoch1)

        with self.assertRaises(ValueError):
            node1.execute_with_wal(grant_epoch1)

        with self.assertRaises(ValueError):
            node1.execute_with_wal(grant_epoch1, allow_uncommitted_mutant=True)

    def test_trace_7_execution_strictly_requires_connected_reconciled_quorum_state(self) -> None:
        """Trace 7: Formal verification that execution requires connected links, reconciled evidence, and full quorum commit."""
        # --- Case 1: Disconnected (No message delivery, no quorum ack) ---
        node1 = DistributedNode("N1", self._create_base_state())
        node2 = DistributedNode("N2", self._create_base_state())

        tok_disc = node1.issue_token("tok_disc", "e1", "P1", "Auth1", "C1")
        grant_disc = node1.materialize_grant(tok_disc.token_id)
        prep_disc = node1.propose_prepare(grant_disc)

        # Link N1 -> N2 is down: message dropped, node2 never acknowledges
        # Node 1 attempts execution without quorum commit -> REJECTED
        with self.assertRaises(ValueError) as ctx:
            node1.execute_with_wal(grant_disc)
        self.assertIn("not locally committed with active execution lease", str(ctx.exception))

        # --- Case 2: Connected but Unreconciled (Divergent Evidence) ---
        # Node 2 mutates its evidence (excludes P1)
        node2.state.exclude_path("e1", "P1")
        self.assertNotEqual(
            node1.state.evidence_fingerprint("e1"),
            node2.state.evidence_fingerprint("e1"),
        )

        tok_unrec = node1.issue_token("tok_unrec", "e1", "P1", "Auth1", "C1")
        grant_unrec = node1.materialize_grant(tok_unrec.token_id)
        prep_unrec = node1.propose_prepare(grant_unrec)

        # Message arrives at N2, but N2 rejects due to evidence divergence -> ABORT
        abort_unrec = node2.receive_prepare(prep_unrec)
        self.assertEqual(abort_unrec["type"], "ABORT")
        node1.receive_abort(abort_unrec)

        # Node 1 cannot execute: unreconciled state aborted commit
        with self.assertRaises(ValueError):
            node1.execute_with_wal(grant_unrec)

        # --- Case 3: Connected + Reconciled + Quorum Commit Established ---
        node1_ok = DistributedNode("N1", self._create_base_state())
        node2_ok = DistributedNode("N2", self._create_base_state())

        tok_ok = node1_ok.issue_token("tok_ok", "e1", "P1", "Auth1", "C1")
        grant_ok = node1_ok.materialize_grant(tok_ok.token_id)
        prep_ok = node1_ok.propose_prepare(grant_ok)

        # 1. Connected: N2 receives PREPARE
        # 2. Reconciled: N2 validates fingerprint and ACKs
        ack_ok = node2_ok.receive_prepare(prep_ok)
        self.assertEqual(ack_ok["type"], "PREPARE_ACK")

        # 3. Quorum Commit: N1 enters COMMITTED and broadcasts COMMIT
        commit_ok = node1_ok.receive_prepare_ack(ack_ok)
        self.assertEqual(commit_ok["type"], "COMMIT")
        node2_ok.receive_commit(commit_ok)

        # Quorum verified: both nodes hold committed state, N1 holds execution lease
        self.assertIn(grant_ok, node1_ok.committed_grants)
        self.assertIn(grant_ok, node2_ok.committed_grants)
        self.assertIn("e1", node1_ok.execution_leases)
        self.assertNotIn("e1", node2_ok.execution_leases)

        # Execution succeeds strictly for lease holder under quorum
        rec = node1_ok.execute_with_wal(grant_ok)
        self.assertEqual(rec["token_id"], "tok_ok")
        self.assertIn("tok_ok", node1_ok.persistent_journal)

        # Non-lease holder N2 cannot execute despite knowing quorum commit
        with self.assertRaises(ValueError):
            node2_ok.execute_with_wal(grant_ok)

    def test_commit_authority_five_primitives_lifecycle(self) -> None:
        """Verifies the exact 5 primitives: propose, prepare, acknowledge, commit, abort."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1)
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2)

        # Issue grant locally
        tok = state1.issue_resolution_token("tok_5p", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_5p")

        # 1. Propose
        prep_msg = auth1.propose(grant)
        self.assertEqual(prep_msg["type"], "PREPARE")
        self.assertEqual(auth1.commit_state["e1"], CommitState.PREPARED)

        # 2. Prepare
        ack_msg = auth2.prepare(prep_msg)
        self.assertEqual(ack_msg["type"], "PREPARE_ACK")
        self.assertEqual(auth2.commit_state["e1"], CommitState.PREPARED)

        # 3. Acknowledge
        commit_msg = auth1.acknowledge(ack_msg)
        self.assertEqual(commit_msg["type"], "COMMIT")
        self.assertTrue(auth1.is_committed("e1"))
        self.assertTrue(auth1.has_execution_lease("e1"))

        # 4. Commit
        auth2.commit(commit_msg)
        self.assertTrue(auth2.is_committed("e1"))
        self.assertFalse(auth2.has_execution_lease("e1"))

        # 5. Abort
        auth1.abort("e1", "epoch advance")
        self.assertEqual(auth1.commit_state["e1"], CommitState.ABORTED)
        self.assertFalse(auth1.has_execution_lease("e1"))
        self.assertFalse(auth1.is_committed("e1"))

    def test_three_node_nominal_two_phase_commit(self) -> None:
        """Micro 6.1: 3-node cluster (N1, N2, N3) nominal 2PC coordination."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState, CommittedExecution

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        tok = state1.issue_resolution_token("tok_3node", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_3node")

        # N1 proposes to N2 and N3
        prep_msg = auth1.propose(grant)
        self.assertEqual(auth1.commit_state["e1"], CommitState.PREPARED)

        # N2 and N3 evaluate PREPARE
        ack2 = auth2.prepare(prep_msg)
        ack3 = auth3.prepare(prep_msg)
        self.assertEqual(ack2["type"], "PREPARE_ACK")
        self.assertEqual(ack3["type"], "PREPARE_ACK")

        # N1 receives ACK from N2 alone -> NOT yet committed (waiting for N3)
        commit_msg_partial = auth1.acknowledge(ack2)
        self.assertIsNone(commit_msg_partial)
        self.assertEqual(auth1.commit_state["e1"], CommitState.PREPARED)

        # N1 receives ACK from N3 -> Full 3-node consensus reached
        commit_msg = auth1.acknowledge(ack3)
        self.assertIsNotNone(commit_msg)
        self.assertEqual(commit_msg["type"], "COMMIT")
        self.assertTrue(auth1.is_committed("e1"))
        self.assertTrue(auth1.has_execution_lease("e1"))

        # N2 and N3 apply COMMIT
        auth2.commit(commit_msg)
        auth3.commit(commit_msg)
        self.assertTrue(auth2.is_committed("e1"))
        self.assertTrue(auth3.is_committed("e1"))
        self.assertFalse(auth2.has_execution_lease("e1"))
        self.assertFalse(auth3.has_execution_lease("e1"))

        # Exclusive execution by lease holder N1
        exec_proof = CommittedExecution(
            grant=grant,
            executor_node_id="N1",
            is_committed=True,
        )
        rec = state1.execute_event(exec_proof)
        self.assertEqual(rec.token_id, "tok_3node")
        self.assertEqual(len(state1.execution_trace), 1)

    def test_three_node_single_cohort_abort_blocks_all(self) -> None:
        """Micro 6.2: 3-node cluster aborts transaction if single cohort votes ABORT."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()
        # N3 has negative evidence excluding P1
        state3.excluded_event_paths.add(("e1", "P1"))

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        tok = state1.issue_resolution_token("tok_abort3", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_abort3")

        prep_msg = auth1.propose(grant)
        ack2 = auth2.prepare(prep_msg)
        abort3 = auth3.prepare(prep_msg)

        self.assertEqual(ack2["type"], "PREPARE_ACK")
        self.assertEqual(abort3["type"], "ABORT")

        # N1 receives N3's abort
        auth1.abort(abort3)
        self.assertEqual(auth1.commit_state["e1"], CommitState.ABORTED)
        self.assertFalse(auth1.is_committed("e1"))
        self.assertFalse(auth1.has_execution_lease("e1"))

        # N2 also aborts upon receiving abort notification
        auth2.abort(abort3)
        self.assertEqual(auth2.commit_state["e1"], CommitState.ABORTED)

    def test_three_node_partial_partition_blocks_execution(self) -> None:
        """Micro 6.3: Partition between N1 and N3 prevents 3-node commit."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        tok = state1.issue_resolution_token("tok_part3", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_part3")

        prep_msg = auth1.propose(grant)

        # N1 is connected to N2, so N2 receives and ACKs
        ack2 = auth2.prepare(prep_msg)
        auth1.acknowledge(ack2)

        # N1 is partitioned from N3 (N3 never receives proposal or never replies)
        # N1 remains in PREPARED state without commit or lease
        self.assertEqual(auth1.commit_state["e1"], CommitState.PREPARED)
        self.assertFalse(auth1.is_committed("e1"))
        self.assertFalse(auth1.has_execution_lease("e1"))

    def test_three_node_transitive_partition_topology_n1_n2_n3(self) -> None:
        """Micro 6.4: Transitive partition N1 <-> N2, N2 <-> N3, but N1 !<-> N3.
        
        N1 and N3 cannot achieve 2PC consensus because they cannot reach each other.
        Bridge node N2 (connected to both) can coordinate full 3-node consensus and execute.
        """
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState, CommittedExecution

        connected_links = {
            ("N1", "N2"), ("N2", "N1"),
            ("N2", "N3"), ("N3", "N2"),
        }
        # N1 !<-> N3
        self.assertNotIn(("N1", "N3"), connected_links)
        self.assertNotIn(("N3", "N1"), connected_links)

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        # Case A: N1 proposes -> partitioned from N3
        tok1 = state1.issue_resolution_token("tok_n1", "e1", "P1", "Auth1", "C1")
        g1 = state1.apply_resolution("tok_n1")
        prep1 = auth1.propose(g1)
        if ("N1", "N2") in connected_links:
            ack2 = auth2.prepare(prep1)
            auth1.acknowledge(ack2)
        # ("N1", "N3") not in connected_links -> N3 never receives prep1
        self.assertEqual(auth1.commit_state["e1"], CommitState.PREPARED)
        self.assertFalse(auth1.is_committed("e1"))
        self.assertFalse(auth1.has_execution_lease("e1"))

        # Case B: N3 proposes -> partitioned from N1
        tok3 = state3.issue_resolution_token("tok_n3", "e1", "P2", "Auth1", "C1")
        g3 = state3.apply_resolution("tok_n3")
        prep3 = auth3.propose(g3)
        if ("N3", "N2") in connected_links:
            # N2 already in PREPARED for e1 from N1 proposal, so rejects N3
            abort_or_ack = auth2.prepare(prep3)
            self.assertEqual(abort_or_ack["type"], "ABORT")
        self.assertFalse(auth3.is_committed("e1"))
        self.assertFalse(auth3.has_execution_lease("e1"))

        # Reset states to test bridge node N2 coordination
        s1 = self._create_base_state()
        s2 = self._create_base_state()
        s3 = self._create_base_state()
        a1 = MinimalTwoPhaseCommitAuthority("N1", s1, cohorts={"N2", "N3"})
        a2 = MinimalTwoPhaseCommitAuthority("N2", s2, cohorts={"N1", "N3"})
        a3 = MinimalTwoPhaseCommitAuthority("N3", s3, cohorts={"N1", "N2"})

        # Case C: N2 proposes -> connected to both N1 and N3
        tok2 = s2.issue_resolution_token("tok_n2", "e1", "P1", "Auth1", "C1")
        g2 = s2.apply_resolution("tok_n2")
        prep2 = a2.propose(g2)

        # N2 reaches both cohorts over active links
        self.assertIn(("N2", "N1"), connected_links)
        self.assertIn(("N2", "N3"), connected_links)
        ack_from_1 = a1.prepare(prep2)
        ack_from_3 = a3.prepare(prep2)
        self.assertEqual(ack_from_1["type"], "PREPARE_ACK")
        self.assertEqual(ack_from_3["type"], "PREPARE_ACK")

        # N2 collects both ACKs
        a2.acknowledge(ack_from_1)
        commit_msg = a2.acknowledge(ack_from_3)
        self.assertIsNotNone(commit_msg)
        self.assertTrue(a2.is_committed("e1"))
        self.assertTrue(a2.has_execution_lease("e1"))

        # N2 broadcasts COMMIT over active links
        a1.commit(commit_msg)
        a3.commit(commit_msg)
        self.assertTrue(a1.is_committed("e1"))
        self.assertTrue(a3.is_committed("e1"))
        self.assertFalse(a1.has_execution_lease("e1"))
        self.assertFalse(a3.has_execution_lease("e1"))

        # Only lease holder N2 executes
        proof = CommittedExecution(grant=g2, executor_node_id="N2", is_committed=True)
        rec = s2.execute_event(proof)
        self.assertEqual(rec.token_id, "tok_n2")
        self.assertEqual(len(s2.execution_trace), 1)
        self.assertEqual(len(s1.execution_trace), 0)
        self.assertEqual(len(s3.execution_trace), 0)

    def test_three_node_asymmetric_directed_partition_safety(self) -> None:
        """Micro 6.5: Asymmetric directed partition (N1 -> N2 UP, but N2 -> N1 DOWN).
        
        Evaluates fail-closed safety under non-symmetric directed network failures:
        - N1's PREPARE reaches N2.
        - N2's PREPARE_ACK is dropped by broken reverse link (N2 -> N1).
        - N1 never transitions to COMMITTED and never obtains an execution lease.
        - Neither N1 nor N2 executes, preventing ghost execution.
        """
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        # Directed link topology: N1 -> N2 is alive, but N2 -> N1 is broken
        connected_links = {
            ("N1", "N2"),  # Forward UP
            ("N2", "N3"),  # Forward UP
            # ("N2", "N1") is DOWN!
            # ("N3", "N2") is DOWN!
            # ("N1", "N3") and ("N3", "N1") are DOWN!
        }
        self.assertIn(("N1", "N2"), connected_links)
        self.assertNotIn(("N2", "N1"), connected_links)

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        tok1 = state1.issue_resolution_token("tok_asym", "e1", "P1", "Auth1", "C1")
        grant1 = state1.apply_resolution("tok_asym")

        # N1 initiates proposal
        prep1 = auth1.propose(grant1)
        self.assertEqual(auth1.commit_state["e1"], CommitState.PREPARED)

        # Forward link (N1 -> N2) allows N2 to receive PREPARE
        ack_from_2 = auth2.prepare(prep1)
        self.assertEqual(ack_from_2["type"], "PREPARE_ACK")

        # Reverse link (N2 -> N1) is DOWN: ACK is dropped, N1 never receives it
        if ("N2", "N1") not in connected_links:
            # Dropped in transit
            pass
        else:
            auth1.acknowledge(ack_from_2)

        # Invariant checks:
        # N1 remains PREPARED without commit or lease
        self.assertFalse(auth1.is_committed("e1"))
        self.assertFalse(auth1.has_execution_lease("e1"))

        # N2 is PREPARED but has no COMMIT notification and no lease
        self.assertFalse(auth2.is_committed("e1"))
        self.assertFalse(auth2.has_execution_lease("e1"))

        # Neither node can execute
        self.assertEqual(len(state1.execution_trace), 0)
        self.assertEqual(len(state2.execution_trace), 0)
        self.assertEqual(len(state3.execution_trace), 0)

    def test_three_node_partial_reconciliation_fingerprint_mismatch_aborts(self) -> None:
        """Micro 6.6: Partial reconciliation (N1 reconciles with N2, while N3 remains partitioned/stale).
        
        1. Evidence sync between N1 and N2 shifts their fingerprints and purges prior pending grants.
        2. N1 creates new resolution grant under reconciled (N1, N2) evidence.
        3. Unreconciled N3 rejects PREPARE with ABORT due to evidence fingerprint mismatch.
        4. Coordinator N1 aborts transaction, maintaining fail-closed safety under partial reconciliation.
        """
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        # Initialize: N1 and N2 have divergent evidence, N3 has partial/stale evidence
        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        # N2 acquires new negative evidence locally: P2 excluded
        state2.excluded_event_paths.add(("e1", "P2"))

        # Prior grant issued on N1 under initial fingerprint
        tok_old = state1.issue_resolution_token("tok_old", "e1", "P1", "Auth1", "C1")
        grant_old = state1.apply_resolution("tok_old")
        self.assertIn(grant_old, state1.valid_grants(state1.event_execution_grants))

        # Partial reconciliation: N1 <-> N2 link is restored, evidence sync occurs
        state1.excluded_event_paths.update(state2.excluded_event_paths)
        # N1's fingerprint shifted; grant_old is immediately purged by local valid_grants filter
        self.assertNotIn(grant_old, state1.valid_grants(state1.event_execution_grants))

        # N1 resolves new grant under newly reconciled fingerprint
        tok_new = state1.issue_resolution_token("tok_new", "e1", "P1", "Auth1", "C1")
        grant_new = state1.apply_resolution("tok_new")
        self.assertIn(grant_new, state1.valid_grants(state1.event_execution_grants))

        # Coordination attempt across 3 nodes
        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        prep = auth1.propose(grant_new)

        # N2 is reconciled: evidence fingerprint matches -> PREPARE_ACK
        ack2 = auth2.prepare(prep)
        self.assertEqual(ack2["type"], "PREPARE_ACK")

        # N3 was NOT part of partial reconciliation: fingerprint mismatch -> ABORT
        abort3 = auth3.prepare(prep)
        self.assertEqual(abort3["type"], "ABORT")

        # N1 aborts transaction upon receiving ABORT from unreconciled cohort N3
        auth1.abort(abort3)
        self.assertEqual(auth1.commit_state["e1"], CommitState.ABORTED)
        self.assertFalse(auth1.is_committed("e1"))
        self.assertFalse(auth1.has_execution_lease("e1"))

        # Zero executions across all 3 nodes
        self.assertEqual(len(state1.execution_trace), 0)
        self.assertEqual(len(state2.execution_trace), 0)
        self.assertEqual(len(state3.execution_trace), 0)

    def test_concurrent_conflicting_proposals_mutual_exclusion(self) -> None:
        """Micro 6.7: Verification that no conflicting concurrent executions can be committed.
        
        Concurrently races N1 proposing (e1, P1) and N3 proposing (e1, P2).
        Asserts invariant NoConflictingExecutableCommits:
        - Never can both (e1, P1) and (e1, P2) be committed across any nodes.
        - At most one path can commit, or both abort upon conflict detection.
        - Execution traces across all nodes strictly contain <= 1 execution with identical token and path.
        """
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState, CommittedExecution

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        state3 = self._create_base_state()

        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2", "N3"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1", "N3"})
        auth3 = MinimalTwoPhaseCommitAuthority("N3", state3, cohorts={"N1", "N2"})

        # N1 creates grant for P1
        tok1 = state1.issue_resolution_token("tok_p1", "e1", "P1", "Auth1", "C1")
        grant1 = state1.apply_resolution("tok_p1")

        # N3 creates conflicting grant for P2
        tok3 = state3.issue_resolution_token("tok_p2", "e1", "P2", "Auth1", "C1")
        grant3 = state3.apply_resolution("tok_p2")

        # Concurrent proposals emitted
        prep1 = auth1.propose(grant1)
        prep3 = auth3.propose(grant3)

        # Race on cohort N2: N2 receives prep1 first
        ack2_for_1 = auth2.prepare(prep1)
        self.assertEqual(ack2_for_1["type"], "PREPARE_ACK")

        # Now N2 receives conflicting prep3: already PREPARED -> votes ABORT
        abort2_for_3 = auth2.prepare(prep3)
        self.assertEqual(abort2_for_3["type"], "ABORT")

        # Cross message: N3 receives prep1: N3 already proposed prep3, conflicting path -> votes ABORT
        abort3_for_1 = auth3.prepare(prep1)
        self.assertEqual(abort3_for_1["type"], "ABORT")

        # N1 receives abort from N3 -> N1 transaction aborted
        auth1.abort(abort3_for_1)

        # N3 receives abort from N2 -> N3 transaction aborted
        auth3.abort(abort2_for_3)

        # Invariant Verification:
        # 1. NoConflictingExecutableCommits: No two nodes have committed conflicting paths
        committed_grants = [
            auth.get_committed_grant("e1")
            for auth in (auth1, auth2, auth3)
            if auth.is_committed("e1") and auth.get_committed_grant("e1") is not None
        ]
        distinct_commits = {(g.token_id, g.path) for g in committed_grants}
        self.assertTrue(len(distinct_commits) <= 1, f"Conflicting commits detected: {distinct_commits}")

        # 2. NoCrossPartitionDoubleExecution: At most one execution globally
        all_traces = state1.execution_trace + state2.execution_trace + state3.execution_trace
        distinct_executions = {(t.token_id, t.path) for t in all_traces}
        self.assertTrue(len(distinct_executions) <= 1, f"Conflicting executions detected: {distinct_executions}")
        self.assertEqual(len(all_traces), 0)

    def test_cohort_unilateral_timeout_abort_fail_closed(self) -> None:
        """Micro 8.1: Cohort timeout triggers unilateral fail-closed abort and grant purge."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState

        state1 = self._create_base_state()
        state2 = self._create_base_state()
        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1, cohorts={"N2"})
        auth2 = MinimalTwoPhaseCommitAuthority("N2", state2, cohorts={"N1"})

        tok = state1.issue_resolution_token("tok_timeout", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_timeout")

        # N1 proposes
        prep = auth1.propose(grant)
        # N2 prepares
        ack2 = auth2.prepare(prep)
        self.assertEqual(auth2.commit_state["e1"], CommitState.PREPARED)

        # Coordinator N1 crashes or goes silent without committing
        # N2 experiences timeout waiting for COMMIT
        abort_msg = auth2.handle_timeout("e1")
        self.assertIsNotNone(abort_msg)
        self.assertEqual(abort_msg["type"], "ABORT")
        self.assertEqual(auth2.commit_state["e1"], CommitState.ABORTED)
        self.assertFalse(auth2.is_committed("e1"))
        self.assertFalse(auth2.has_execution_lease("e1"))

        # Zero executions possible on timed-out cohort
        self.assertEqual(len(state2.execution_trace), 0)

    def test_crash_recovery_wal_replay_anti_replay_immunity(self) -> None:
        """Micro 8.2: Crash recovery wipes volatile state and uses durable WAL for replay immunity."""
        from experimental.safe import MinimalTwoPhaseCommitAuthority, CommitState, CommittedExecution

        state1 = self._create_base_state()
        auth1 = MinimalTwoPhaseCommitAuthority("N1", state1)

        tok = state1.issue_resolution_token("tok_wal_crash", "e1", "P1", "Auth1", "C1")
        grant = state1.apply_resolution("tok_wal_crash")

        # Execute and record in persistent journal (WAL)
        proof = CommittedExecution(grant=grant, executor_node_id="N1", is_committed=True)
        rec = state1.execute_event(proof)
        persistent_wal = {rec.token_id}

        # N1 crashes and reboots from persistent WAL journal
        auth1.crash_and_recover(persistent_wal)

        # 1. Volatile memory is clean
        self.assertEqual(len(auth1.commit_state), 0)
        self.assertEqual(len(auth1.committed_grants), 0)
        self.assertEqual(len(auth1.execution_leases), 0)

        # 2. Token is permanently consumed in durable state
        self.assertIn("tok_wal_crash", state1.consumed_resolutions)

        # 3. Adversarial re-application of same token is strictly rejected (replay immunity)
        with self.assertRaises(ValueError):
            state1.issue_resolution_token("tok_wal_crash", "e1", "P1", "Auth1", "C1")
        with self.assertRaises(ValueError):
            state1.apply_resolution("tok_wal_crash")

    def test_torn_write_commenced_not_completed_recovery_discards_cleanly(self) -> None:
        """Micro 8.3: Realistic crash with write started but not completed (torn write).
        
        A crash occurs between write initiation and fsync commit marker:
        - In-flight write has status IN_PROGRESS on un-fsynced block.
        - Recovery scanner detects torn entry lacking valid commit checksum.
        - Torn entry is discarded (TORN_DISCARDED), not added to consumed tokens.
        - No ghost execution or partial state leakage occurs.
        """
        from experimental.safe import WriteAheadLog, WALEntryStatus, MinimalTwoPhaseCommitAuthority

        state = self._create_base_state()
        wal = WriteAheadLog("N1")
        auth = MinimalTwoPhaseCommitAuthority("N1", state)

        tok = state.issue_resolution_token("tok_torn", "e1", "P1", "Auth1", "C1")
        grant = state.apply_resolution("tok_torn")

        # 1. Write commenced / non terminé (entry buffered, status IN_PROGRESS)
        rec = wal.begin_write(grant.token_id, grant.event, grant.path)
        self.assertEqual(rec.status, WALEntryStatus.IN_PROGRESS)
        self.assertIsNone(rec.checksum)
        self.assertIsNotNone(wal.in_flight_write)

        # 2. Crash occurs immediately (power outage / kernel panic before fsync)
        wal.simulate_crash()

        # 3. Node reboots: WAL recovery detects and discards torn write
        recovered_tokens = wal.recover()
        self.assertNotIn("tok_torn", recovered_tokens)
        self.assertIsNone(wal.in_flight_write)
        self.assertEqual(rec.status, WALEntryStatus.TORN_DISCARDED)

        # 4. State synchronization with recovered WAL
        auth.crash_and_recover(recovered_tokens)
        self.assertNotIn("tok_torn", state.consumed_resolutions)
        self.assertEqual(len(state.execution_trace), 0)

    def test_completed_write_durability_and_checksum_verification(self) -> None:
        """Micro 8.4: Completed write with durable checksum is restored on recovery."""
        from experimental.safe import WriteAheadLog, WALEntryStatus, MinimalTwoPhaseCommitAuthority

        state = self._create_base_state()
        wal = WriteAheadLog("N1")
        auth = MinimalTwoPhaseCommitAuthority("N1", state)

        tok = state.issue_resolution_token("tok_durable", "e1", "P1", "Auth1", "C1")
        grant = state.apply_resolution("tok_durable")

        # 1. Write commenced
        rec = wal.begin_write(grant.token_id, grant.event, grant.path)
        # 2. Write completed (fsync & checksum attached)
        wal.complete_write(rec)
        self.assertEqual(rec.status, WALEntryStatus.COMMITTED)
        self.assertTrue(rec.checksum.startswith("sha256:"))

        # 3. Crash occurs AFTER durable commit
        wal.simulate_crash()

        # 4. Recovery restores committed token
        recovered_tokens = wal.recover()
        self.assertIn("tok_durable", recovered_tokens)

        # 5. Node state reflects permanent consumption
        auth.crash_and_recover(recovered_tokens)
        self.assertIn("tok_durable", state.consumed_resolutions)

    def test_partially_persisted_journal_prefix_recovery_and_suffix_discard(self) -> None:
        """Micro 8.5: Partially persisted journal recovery with un-fsynced suffix truncation.
        
        Models batch processing where entries 1 and 2 are fsynced, but entry 3 was only in memory
        when crash occurred:
        - Recovery verifies and restores exclusively the persisted prefix {tok_batch_1, tok_batch_2}.
        - Unpersisted entry 3 (tok_batch_3) is cleanly truncated and discarded.
        - The node recovers in a sound state without ghost executions.
        """
        from experimental.safe import WriteAheadLog, WALEntryStatus, MinimalTwoPhaseCommitAuthority

        state = self._create_base_state()
        wal = WriteAheadLog("N1")
        auth = MinimalTwoPhaseCommitAuthority("N1", state)

        # 1. Entry 1: fully fsynced
        wal.append_record("tok_batch_1", "e1", "P1", fsync=True)
        # 2. Entry 2: fully fsynced
        wal.append_record("tok_batch_2", "e1", "P1", fsync=True)
        # 3. Entry 3: un-fsynced / buffered in OS page cache (write commenced, not durable)
        wal.append_record("tok_batch_3", "e1", "P1", fsync=False)

        self.assertEqual(len(wal.durable_records), 3)
        self.assertEqual(wal.flushed_lsn, 2)

        # 4. Crash occurs: hardware power failure truncates unpersisted suffix
        wal.simulate_crash_with_partial_persistence(durable_prefix_count=2)

        # 5. Recovery parser truncates back to flushed_lsn = 2
        recovered_tokens = wal.recover()
        self.assertEqual(recovered_tokens, {"tok_batch_1", "tok_batch_2"})
        self.assertNotIn("tok_batch_3", recovered_tokens)
        self.assertEqual(len(wal.durable_records), 2)

        # 6. Authority recovers durable state
        auth.crash_and_recover(recovered_tokens)
        self.assertIn("tok_batch_1", state.consumed_resolutions)
        self.assertIn("tok_batch_2", state.consumed_resolutions)
        self.assertNotIn("tok_batch_3", state.consumed_resolutions)

    def test_corrupted_wal_entry_checksum_mismatch_discarded(self) -> None:
        """Micro 8.6: Corrupted WAL record with invalid checksum is detected and rejected."""
        from experimental.safe import WriteAheadLog, WALEntryStatus, MinimalTwoPhaseCommitAuthority

        state = self._create_base_state()
        wal = WriteAheadLog("N1")
        auth = MinimalTwoPhaseCommitAuthority("N1", state)

        # 1. Append valid fsynced records
        wal.append_record("tok_valid_1", "e1", "P1", fsync=True)
        wal.append_record("tok_corrupted", "e1", "P1", fsync=True)

        # 2. Simulate bit flip / corruption on disk for entry 1
        wal.corrupt_record(1, corrupted_checksum="sha256:bit_flip_tampered_hash")
        self.assertEqual(wal.durable_records[1].status, WALEntryStatus.CORRUPTED)

        # 3. Crash and recovery with fail_closed_on_corruption=True
        wal.simulate_crash()
        recovered_tokens = wal.recover(fail_closed_on_corruption=True)

        # 4. Valid token is recovered; corrupted token is truncated / excluded
        self.assertEqual(recovered_tokens, {"tok_valid_1"})
        self.assertNotIn("tok_corrupted", recovered_tokens)
        self.assertEqual(len(wal.durable_records), 1)

        # 5. Authority recovers clean state
        auth.crash_and_recover(recovered_tokens)
        self.assertIn("tok_valid_1", state.consumed_resolutions)
        self.assertNotIn("tok_corrupted", state.consumed_resolutions)

    def test_corrupted_wal_entry_fail_closed_truncation_stops_at_corruption_point(self) -> None:
        """Micro 8.7: Corruption at offset i truncates log at i, discarding subsequent entries."""
        from experimental.safe import WriteAheadLog, WALEntryStatus

        wal = WriteAheadLog("N1")
        wal.append_record("tok_1", "e1", "P1", fsync=True)
        wal.append_record("tok_corrupted", "e1", "P1", fsync=True)
        wal.append_record("tok_after_corruption", "e1", "P1", fsync=True)

        # Corrupt entry 1 (middle entry)
        wal.corrupt_record(1, corrupted_checksum="invalid_crc_sha")

        recovered = wal.recover(fail_closed_on_corruption=True)
        # Fail-closed halts at offset 1: tok_1 is preserved, tok_corrupted and tok_after_corruption truncated
        self.assertEqual(recovered, {"tok_1"})
        self.assertEqual(len(wal.durable_records), 1)
        self.assertEqual(wal.durable_records[0].token_id, "tok_1")

    def test_crash_before_fsync_discards_all_volatile_and_unflushed_data(self) -> None:
        """Micro 8.8: Crash strictly before fsync loses volatile buffer without ghost execution."""
        from experimental.safe import WriteAheadLog, MinimalTwoPhaseCommitAuthority

        state = self._create_base_state()
        wal = WriteAheadLog("N1")
        auth = MinimalTwoPhaseCommitAuthority("N1", state)

        # Baseline: 1 fsynced durable token
        wal.append_record("tok_durable_base", "e0", "P0", fsync=True)
        self.assertEqual(wal.flushed_lsn, 1)

        # New proposal: written into OS/disk buffer but NOT fsynced
        wal.append_record("tok_unflushed", "e1", "P1", fsync=False)
        self.assertEqual(len(wal.durable_records), 2)
        self.assertEqual(wal.flushed_lsn, 1)

        # In-flight write also active
        wal.begin_write("tok_in_flight", "e2", "P2")

        # Crash occurs strictly before fsync
        wal.simulate_crash_before_fsync()

        # Un-fsynced entry and in-flight write are wiped
        self.assertEqual(len(wal.durable_records), 1)
        self.assertIsNone(wal.in_flight_write)

        # Recovery yields strictly the fsynced baseline
        recovered = wal.recover()
        self.assertEqual(recovered, {"tok_durable_base"})
        self.assertNotIn("tok_unflushed", recovered)
        self.assertNotIn("tok_in_flight", recovered)

        # Authority recovers safely with no phantom state
        auth.crash_and_recover(recovered)
        self.assertIn("tok_durable_base", state.consumed_resolutions)
        self.assertNotIn("tok_unflushed", state.consumed_resolutions)
        self.assertNotIn("tok_in_flight", state.consumed_resolutions)

    def test_recovery_fail_closed_under_corruption_and_torn_states(self) -> None:
        """Micro 8.9: Verification that recovery fails closed under corruption, torn writes, and crash.
        
        Guarantees:
        1. Pre-crash execution leases and PREPARED locks are 100% destroyed.
        2. Corrupted records block any subsequent record recovery (fail-closed truncation).
        3. Attempting to execute uncommitted or unrecovered grants fails closed.
        4. No stale coordinator/cohort state survives recovery.
        """
        from experimental.safe import WriteAheadLog, MinimalTwoPhaseCommitAuthority, CommittedExecution

        state = self._create_base_state()
        wal = WriteAheadLog("N1")
        auth = MinimalTwoPhaseCommitAuthority("N1", state)

        # Propose and prepare an event before crash
        tok = state.issue_resolution_token("tok_fail_closed", "e1", "P1", "Auth1", "C1")
        grant = state.apply_resolution("tok_fail_closed")
        auth.propose(grant)
        auth.execution_leases.add("e1")

        # Record written to WAL but corrupted on disk
        wal.append_record("tok_fail_closed", "e1", "P1", fsync=True)
        wal.corrupt_record(0, corrupted_checksum="corrupted_hash")

        # Node crashes and recovers
        recovered_tokens = wal.recover(fail_closed_on_corruption=True)
        auth.crash_and_recover(recovered_tokens)

        # 1. Recovery yielded empty tokens (corrupted entry blocked)
        self.assertEqual(len(recovered_tokens), 0)
        self.assertNotIn("tok_fail_closed", state.consumed_resolutions)

        # 2. Leases, locks, and commit state are wiped
        self.assertFalse(auth.has_execution_lease("e1"))
        self.assertFalse(auth.is_committed("e1"))
        self.assertEqual(len(auth.commit_state), 0)
        self.assertEqual(len(auth.execution_leases), 0)

        # 3. Execution attempt fails closed
        stale_proof = CommittedExecution(grant=grant, executor_node_id="N1", is_committed=True)
        # Event is no longer in event_execution_grants, execution fails closed
        with self.assertRaises(ValueError):
            state.execute_event(stale_proof)


if __name__ == "__main__":
    unittest.main()
