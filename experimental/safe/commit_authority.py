"""Abstract Distributed Commit Authority Interface for SAFE Alpha-Omega.

Formal Boundary:
Alpha-Omega operates strictly as a local epistemic capability gate.
Distributed coordination, consensus, and multi-node mutual exclusion are delegated
exclusively to implementations of CommitAuthority (e.g. 2PC, Raft, Paxos).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Set, Union

from experimental.safe.execution_grant import ExecutionGrant, AlphaOmegaState


class CommitState(str, Enum):
    IDLE = "IDLE"
    PREPARED = "PREPARED"
    COMMITTED = "COMMITTED"
    ABORTED = "ABORTED"


@dataclass(frozen=True)
class CommitOutcome:
    success: bool
    state: CommitState
    grant: Optional[ExecutionGrant] = None
    reason: Optional[str] = None


class CommitAuthority(ABC):
    """Abstract interface governing distributed commit and execution lease allocation.
    
    Models the 5 fundamental distributed consensus primitives:
    - propose: Initiator registers intention and constructs PREPARE message.
    - prepare: Cohort receives proposal, validates local invariants, returns ACK or ABORT.
    - acknowledge: Initiator processes cohort vote, determines commit/abort.
    - commit: Cohort/initiator registers committed state and execution lease.
    - abort: Cohort/initiator revokes pending state and purges uncommitted grants.
    """

    @abstractmethod
    def propose(self, grant: ExecutionGrant) -> Dict[str, Any]:
        """Initiates a distributed commit proposal for the specified grant."""
        pass

    @abstractmethod
    def prepare(self, prepare_msg: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluates an inbound PREPARE proposal against local evidence; returns PREPARE_ACK or ABORT."""
        pass

    @abstractmethod
    def acknowledge(self, ack_msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Processes an inbound PREPARE_ACK; if quorum is reached, commits and emits COMMIT message."""
        pass

    @abstractmethod
    def commit(self, commit_msg: Dict[str, Any]) -> None:
        """Applies a finalized COMMIT message, registering local committed grant and lease."""
        pass

    @abstractmethod
    def abort(self, target: Union[Dict[str, Any], str], reason: str = "") -> None:
        """Aborts a transaction from an inbound ABORT message or local trigger."""
        pass

    @abstractmethod
    def process_message(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Dispatches an inbound protocol message to prepare/acknowledge/commit/abort."""
        pass

    @abstractmethod
    def is_committed(self, event: str) -> bool:
        """Returns True if the event has reached committed consensus locally."""
        pass

    @abstractmethod
    def has_execution_lease(self, event: str) -> bool:
        """Returns True if this node holds the exclusive execution lease for the event."""
        pass

    @abstractmethod
    def get_committed_grant(self, event: str) -> Optional[ExecutionGrant]:
        """Returns the committed execution grant for the event, if committed."""
        pass

    @abstractmethod
    def on_epoch_update(self, authority: str, context: str, new_epoch: int) -> None:
        """Purges committed grants and leases upon authority epoch advancement."""
        pass

    @abstractmethod
    def handle_timeout(self, event: str) -> Optional[Dict[str, Any]]:
        """Unilateral fail-closed abort on coordinator/cohort silence."""
        pass

    @abstractmethod
    def crash_and_recover(self, persistent_wal_tokens: Set[str]) -> None:
        """Wipes volatile state and restores durable WAL tokens for replay immunity."""
        pass


class MinimalTwoPhaseCommitAuthority(CommitAuthority):
    """Minimal reference 2PC implementation of CommitAuthority for multi-node coordination."""

    def __init__(
        self,
        node_id: str,
        state: AlphaOmegaState,
        cohorts: Optional[Set[str]] = None,
    ) -> None:
        self.node_id = node_id
        self.state = state
        self.cohorts: Set[str] = set(cohorts) if cohorts is not None else set()
        self.commit_state: Dict[str, CommitState] = {}
        self.committed_grants: Dict[str, ExecutionGrant] = {}
        self.execution_leases: Set[str] = set()
        self.received_acks: Dict[str, Set[str]] = {}

    def propose(self, grant: ExecutionGrant) -> Dict[str, Any]:
        """1. Propose: Local node marks event PREPARED and constructs PREPARE message."""
        ev = grant.event
        self.commit_state[ev] = CommitState.PREPARED
        self.received_acks[ev] = set()
        return {
            "type": "PREPARE",
            "from": self.node_id,
            "grant": grant,
            "executor": self.node_id,
        }

    def prepare(self, prepare_msg: Dict[str, Any]) -> Dict[str, Any]:
        """2. Prepare: Cohort checks fingerprint freshness and local validity; replies PREPARE_ACK or ABORT."""
        grant: ExecutionGrant = prepare_msg["grant"]
        ev = grant.event
        current_fp = self.state.evidence_fingerprint(ev)
        key = (grant.authority, grant.context)
        from experimental.safe.execution_grant import AuthorityStatus
        if (
            self.commit_state.get(ev, CommitState.IDLE) == CommitState.IDLE
            and grant.evidence_fingerprint == current_fp
            and self.state.authority_epoch.get(key) == grant.authority_epoch
            and self.state.authority_status.get(key) == AuthorityStatus.KNOWN_VALID
            and (grant.event, grant.path) not in self.state.excluded_event_paths
        ):
            self.commit_state[ev] = CommitState.PREPARED
            self.state.event_execution_grants.add(grant)
            return {
                "type": "PREPARE_ACK",
                "from": self.node_id,
                "grant": grant,
                "executor": prepare_msg["executor"],
            }
        self.commit_state[ev] = CommitState.ABORTED
        return {
            "type": "ABORT",
            "from": self.node_id,
            "grant": grant,
        }

    def acknowledge(self, ack_msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """3. Acknowledge: Coordinator receives ACK, validates quorum/all cohorts, and commits locally."""
        grant: ExecutionGrant = ack_msg["grant"]
        ev = grant.event
        sender = ack_msg.get("from")
        if self.commit_state.get(ev) == CommitState.PREPARED:
            if ev not in self.received_acks:
                self.received_acks[ev] = set()
            if sender:
                self.received_acks[ev].add(sender)
            if not self.cohorts or self.cohorts.issubset(self.received_acks[ev]):
                self.commit_state[ev] = CommitState.COMMITTED
                self.committed_grants[ev] = grant
                if ack_msg.get("executor") == self.node_id:
                    self.execution_leases.add(ev)
                return {
                    "type": "COMMIT",
                    "from": self.node_id,
                    "grant": grant,
                    "executor": ack_msg["executor"],
                }
        return None

    def commit(self, commit_msg: Dict[str, Any]) -> None:
        """4. Commit: Cohort receives COMMIT and applies final committed grant and lease."""
        grant: ExecutionGrant = commit_msg["grant"]
        ev = grant.event
        if self.commit_state.get(ev) != CommitState.PREPARED:
            # Rejects delayed/stale commit if node is not in PREPARED state (e.g. already ABORTED)
            return
        self.commit_state[ev] = CommitState.COMMITTED
        self.committed_grants[ev] = grant
        if commit_msg.get("executor") == self.node_id:
            self.execution_leases.add(ev)
        else:
            self.execution_leases.discard(ev)

    def abort(self, target: Union[Dict[str, Any], str], reason: str = "") -> None:
        """5. Abort: Resets commit state and drops any committed grant or active lease."""
        if isinstance(target, dict):
            grant = target.get("grant")
            ev = grant.event if grant else target.get("event")
        else:
            ev = target
        if ev:
            self.commit_state[ev] = CommitState.ABORTED
            self.committed_grants.pop(ev, None)
            self.execution_leases.discard(ev)
            self.received_acks.pop(ev, None)

    def process_message(self, message: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Dispatcher routing network messages to primitive handlers."""
        msg_type = message.get("type")
        if msg_type == "PREPARE":
            return self.prepare(message)
        elif msg_type == "PREPARE_ACK":
            return self.acknowledge(message)
        elif msg_type == "COMMIT":
            self.commit(message)
            return None
        elif msg_type == "ABORT":
            self.abort(message)
            return None
        elif msg_type == "EPOCH_UPDATE":
            self.on_epoch_update(message["authority"], message["context"], message["epoch"])
            return None
        return None

    def is_committed(self, event: str) -> bool:
        return self.commit_state.get(event) == CommitState.COMMITTED

    def has_execution_lease(self, event: str) -> bool:
        return event in self.execution_leases

    def get_committed_grant(self, event: str) -> Optional[ExecutionGrant]:
        return self.committed_grants.get(event)

    def on_epoch_update(self, authority: str, context: str, new_epoch: int) -> None:
        self.committed_grants.clear()
        self.execution_leases.clear()
        self.received_acks.clear()
        for ev in list(self.commit_state.keys()):
            self.commit_state[ev] = CommitState.IDLE

    def handle_timeout(self, event: str) -> Optional[Dict[str, Any]]:
        """Unilateral fail-closed abort on coordinator/cohort silence (Micro 8.1).
        
        If local node is in PREPARED state, timeout immediately purges tentative grant
        and transitions to ABORTED to eliminate ghost execution windows.
        """
        if self.commit_state.get(event) == CommitState.PREPARED:
            self.commit_state[event] = CommitState.ABORTED
            self.committed_grants.pop(event, None)
            self.execution_leases.discard(event)
            self.received_acks.pop(event, None)
            return {
                "type": "ABORT",
                "from": self.node_id,
                "event": event,
                "reason": "TIMEOUT_UNILATERAL_ABORT",
            }
        return None

    def crash_and_recover(self, persistent_wal_tokens: Set[str]) -> None:
        """Crash & Recovery from persistent WAL log (Micro 8.2).
        
        1. Volatile memory (pending grants, PREPARED state, active leases) is wiped to zero.
        2. Persistent WAL tokens are loaded into consumed_resolutions to ensure replay immunity.
        3. Local commit state resets to IDLE.
        """
        self.commit_state.clear()
        self.committed_grants.clear()
        self.execution_leases.clear()
        self.received_acks.clear()
        self.state.consumed_resolutions = set(persistent_wal_tokens)
        self.state.pending_resolution_tokens.clear()
        self.state.event_execution_grants.clear()


class WALEntryStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"          # Write started / un-fsynced (write commencé, non terminé)
    COMMITTED = "COMMITTED"              # Fsynced with valid durable checksum (write terminé)
    TORN_DISCARDED = "TORN_DISCARDED"    # Incomplete/torn entry rolled back on crash recovery
    CORRUPTED = "CORRUPTED"              # Checksum mismatch / corrupted on-disk entry


@dataclass
class WALRecord:
    token_id: str
    event: str
    path: str
    status: WALEntryStatus = WALEntryStatus.IN_PROGRESS
    checksum: Optional[str] = None


class WriteAheadLog:
    """Models a realistic durable Write-Ahead Log handling torn writes, partial persistence, and corruption."""

    def __init__(self, node_id: str) -> None:
        self.node_id = node_id
        self.durable_records: List[WALRecord] = []
        self.in_flight_write: Optional[WALRecord] = None
        self.flushed_lsn: int = 0  # Watermark of physically persisted / fsynced entries

    @classmethod
    def compute_checksum(cls, token_id: str, event: str, path: str) -> str:
        """Deterministic sha256 checksum for durable record verification."""
        return f"sha256:{token_id}:{event}:{path}"

    def begin_write(self, token_id: str, event: str, path: str) -> WALRecord:
        """Step 1: Write commencé / non terminé (entry buffered on disk, pending fsync)."""
        rec = WALRecord(token_id=token_id, event=event, path=path, status=WALEntryStatus.IN_PROGRESS)
        self.in_flight_write = rec
        return rec

    def complete_write(self, rec: WALRecord) -> WALRecord:
        """Step 2: Fsync durable commit marker / valid checksum (write terminé)."""
        if self.in_flight_write != rec:
            raise RuntimeError("Cannot complete write: record does not match in-flight write buffer")
        rec.status = WALEntryStatus.COMMITTED
        rec.checksum = self.compute_checksum(rec.token_id, rec.event, rec.path)
        self.durable_records.append(rec)
        self.flushed_lsn = len(self.durable_records)
        self.in_flight_write = None
        return rec

    def append_record(self, token_id: str, event: str, path: str, fsync: bool = True) -> WALRecord:
        """Appends a new record to the journal buffer. Advances flushed_lsn if fsync=True."""
        rec = WALRecord(
            token_id=token_id,
            event=event,
            path=path,
            status=WALEntryStatus.COMMITTED if fsync else WALEntryStatus.IN_PROGRESS,
            checksum=self.compute_checksum(token_id, event, path) if fsync else None,
        )
        self.durable_records.append(rec)
        if fsync:
            self.flushed_lsn = len(self.durable_records)
        return rec

    def flush(self) -> None:
        """Durably fsyncs all pending buffered records up to the current journal length."""
        for i in range(self.flushed_lsn, len(self.durable_records)):
            rec = self.durable_records[i]
            rec.status = WALEntryStatus.COMMITTED
            rec.checksum = self.compute_checksum(rec.token_id, rec.event, rec.path)
        self.flushed_lsn = len(self.durable_records)

    def corrupt_record(self, index: int, corrupted_checksum: Optional[str] = "sha256:corrupted_invalid_checksum") -> None:
        """Simulates bit-flip or corrupted record on disk."""
        if 0 <= index < len(self.durable_records):
            self.durable_records[index].checksum = corrupted_checksum
            self.durable_records[index].status = WALEntryStatus.CORRUPTED

    def simulate_crash(self) -> None:
        """Crash occurs: in_flight_write remains as uncommitted/torn block on disk."""
        pass

    def simulate_crash_before_fsync(self) -> None:
        """Simulates crash occurring strictly before fsync completion.
        
        All volatile buffers (in-flight write and records beyond flushed_lsn)
        are completely lost due to sudden power failure before fsync.
        """
        self.durable_records = self.durable_records[:self.flushed_lsn]
        if self.in_flight_write is not None:
            self.in_flight_write.status = WALEntryStatus.TORN_DISCARDED
            self.in_flight_write = None

    def simulate_crash_with_partial_persistence(self, durable_prefix_count: Optional[int] = None) -> None:
        """Simulates crash where disk only persisted a prefix up to durable_prefix_count."""
        if durable_prefix_count is not None:
            self.flushed_lsn = min(self.flushed_lsn, durable_prefix_count)
        if self.in_flight_write is not None:
            self.in_flight_write.status = WALEntryStatus.TORN_DISCARDED
            self.in_flight_write = None

    def recover(self, fail_closed_on_corruption: bool = True) -> Set[str]:
        """Crash recovery parser: validates checksums, truncates torn/corrupted entries, returns durable tokens."""
        if self.in_flight_write is not None:
            # Torn write detected: missing commit marker -> discarded/rolled back
            self.in_flight_write.status = WALEntryStatus.TORN_DISCARDED
            self.in_flight_write = None
        # Truncate journal back to physically persisted flush watermark
        self.durable_records = self.durable_records[:self.flushed_lsn]

        valid_records: List[WALRecord] = []
        for rec in self.durable_records:
            if rec.status != WALEntryStatus.COMMITTED:
                if fail_closed_on_corruption:
                    break
                continue
            expected = self.compute_checksum(rec.token_id, rec.event, rec.path)
            if rec.checksum != expected:
                rec.status = WALEntryStatus.CORRUPTED
                if fail_closed_on_corruption:
                    # Fail-closed: truncate WAL at the first corrupted record
                    break
                else:
                    continue
            valid_records.append(rec)
        self.durable_records = valid_records
        return {r.token_id for r in self.durable_records}

