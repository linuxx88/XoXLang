"""Experimental SAFE Layer O0: Alpha-Omega Execution Grant & Synchronous Purge Protocol.

Provides the reference implementation of the mechanically verified Alpha-Omega
formal model from experiments/tla/MC.tla:
- Deterministic structural EvidenceFingerprint
- ResolutionToken and ExecutionGrant immutable capability types
- Synchronous grant validation filter (valid_grants)
- Atomic single-shot event execution with execution trace provenance
- Full support for multi-authority, multi-context, and multi-epoch lifecycles
"""
from dataclasses import dataclass
from enum import Enum
from typing import Dict, FrozenSet, List, Optional, Set, Tuple, Union


class AuthorityStatus(Enum):
    KNOWN_VALID = "KNOWN_VALID"
    KNOWN_REVOKED = "KNOWN_REVOKED"
    UNKNOWN = "UNKNOWN"


class PathStatus(Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"
    CONTRADICTION = "CONTRADICTION"


@dataclass(frozen=True)
class EvidenceFingerprint:
    r"""Deterministic structural snapshot of event evidence.
    
    TLA+ definition:
    <<CarriersOf(e), [s \in CarriersOf(e) |-> surEventPaths[s]], {p \in Paths : <<e, p>> \in excludedEventPaths}>>

    DECISION DOMAIN SPECIFICATION:
    - IN-DOMAIN (Canonical Basis):
      1. carriers: Authentic carrier entities defined by carries_mapping.
      2. sur_event_paths: Positive evidence offered through valid carriers.
      3. excluded_paths: Negative evidence explicitly disproving an event-path association.
    - OUT-OF-DOMAIN (Strictly Excluded):
      1. claimed_event_paths: Unbacked direct assertions (Micro 4.1 in MC.tla).
      2. synthesized_paths: Cross-event multi-hop combinatorial syntheses (Micro 4.2 in MC.tla).
      RATIONALE:
      Unbacked claims and syntheses are adversarial mutation surfaces. Incorporating them
      into EvidenceFingerprint would allow an attacker to trigger malicious TOCTOU grant purges
      (fingerprint poisoning DoS) without holding authentic carrier evidence.
      Formal invariants ClaimsNeverCreateGrant and SynthesisNeverCreatesGrant mechanically
      guarantee that out-of-domain assertions cannot manufacture or invalidate execution grants.
    """
    carriers: Tuple[str, ...]
    sur_event_paths: Tuple[Tuple[str, Tuple[str, ...]], ...]
    excluded_paths: Tuple[str, ...]

    @classmethod
    def compute(
        cls,
        event: str,
        carriers: Set[str],
        sur_event_paths: Dict[str, Set[str]],
        excluded_event_paths: Set[Tuple[str, str]],
    ) -> "EvidenceFingerprint":
        sorted_carriers = tuple(sorted(carriers))
        sorted_sur_paths = tuple(
            (s, tuple(sorted(sur_event_paths.get(s, set()))))
            for s in sorted_carriers
        )
        sorted_excluded = tuple(sorted(
            p for (e, p) in excluded_event_paths if e == event
        ))
        return cls(
            carriers=sorted_carriers,
            sur_event_paths=sorted_sur_paths,
            excluded_paths=sorted_excluded,
        )


@dataclass(frozen=True)
class ResolutionToken:
    """Scoped operational resolution artifact issued by an authority.
    
    TLA+ definition:
    <<tokenId, e, selectedPath, fp, auth, authEp, ctx>>
    """
    token_id: str
    event: str
    selected_path: str
    evidence_fingerprint: EvidenceFingerprint
    authority: str
    authority_epoch: int
    context: str


@dataclass(frozen=True)
class ExecutionGrant:
    """Ephemeral, single-shot capability token authorizing concrete execution.
    
    TLA+ definition:
    <<tokenId, e, p, fp, auth, authEp, ctx>>
    """
    token_id: str
    event: str
    path: str
    evidence_fingerprint: EvidenceFingerprint
    authority: str
    authority_epoch: int
    context: str


@dataclass(frozen=True)
class CommittedExecution:
    """Capability proof witnessing that an execution grant has achieved distributed commit and lease."""
    grant: ExecutionGrant
    executor_node_id: str
    is_committed: bool = True


@dataclass(frozen=True)
class ActiveResolution:
    """Record of an applied resolution in the active registry.
    
    TLA+ definition:
    <<e, selectedPath, sealedFp, auth, authEp, ctx>>
    """
    event: str
    selected_path: str
    sealed_fingerprint: EvidenceFingerprint
    authority: str
    authority_epoch: int
    context: str


@dataclass(frozen=True)
class ExecutionTraceRecord:
    """Immutable audit log entry of an executed event.
    
    TLA+ definition:
    <<tokenId, e, p, fp, auth, authEp, ctx, execTime>>
    """
    token_id: str
    event: str
    path: str
    evidence_fingerprint: EvidenceFingerprint
    authority: str
    authority_epoch: int
    context: str
    execution_time: int


class AlphaOmegaState:
    """In-memory state machine implementing the Alpha-Omega operational protocol."""

    def __init__(
        self,
        events: Set[str],
        sur_events: Set[str],
        paths: Set[str],
        authorities: Set[str],
        contexts: Set[str],
        carries_mapping: Dict[str, Set[str]],
        max_auth_epoch: int = 2,
    ) -> None:
        self.events = set(events)
        self.sur_events = set(sur_events)
        self.paths = set(paths)
        self.authorities = set(authorities)
        self.contexts = set(contexts)
        self.carries_mapping = {s: set(es) for s, es in carries_mapping.items()}
        self.max_auth_epoch = max_auth_epoch

        # State variables matching AoVars
        self.sur_event_paths: Dict[str, Set[str]] = {s: set() for s in self.sur_events}
        self.excluded_event_paths: Set[Tuple[str, str]] = set()
        self.claimed_event_paths: Set[Tuple[str, str]] = set()
        self.synthesized_paths: Set[Tuple[FrozenSet[str], str]] = set()

        self.authority_status: Dict[Tuple[str, str], AuthorityStatus] = {
            (auth, ctx): AuthorityStatus.KNOWN_VALID
            for auth in self.authorities
            for ctx in self.contexts
        }
        self.authority_epoch: Dict[Tuple[str, str], int] = {
            (auth, ctx): 1
            for auth in self.authorities
            for ctx in self.contexts
        }

        self.pending_resolution_tokens: Dict[str, ResolutionToken] = {}
        self.consumed_resolutions: Set[str] = set()
        self.active_resolutions: Set[ActiveResolution] = set()
        self.resolution_trace: List[Tuple[ResolutionToken, str, int]] = []

        self.event_execution_grants: Set[ExecutionGrant] = set()
        self.execution_trace: List[ExecutionTraceRecord] = []
        self.current_time: int = 0

    def carriers_of(self, event: str) -> Set[str]:
        return {s for s, es in self.carries_mapping.items() if event in es}

    def offered_paths(self, event: str) -> Set[str]:
        res: Set[str] = set()
        for s in self.carriers_of(event):
            res.update(self.sur_event_paths.get(s, set()))
        return res

    def has_divergent_paths(self, event: str) -> bool:
        return len(self.offered_paths(event)) >= 2

    def has_concordant_paths(self, event: str) -> bool:
        carriers = self.carriers_of(event)
        offered = self.offered_paths(event)
        if not carriers or len(offered) != 1:
            return False
        return all(self.sur_event_paths.get(s) == offered for s in carriers)

    def has_negative_evidence(self, event: str, path: str) -> bool:
        return (event, path) in self.excluded_event_paths

    def path_for_event(self, event: str, path: str) -> PathStatus:
        pos = path in self.offered_paths(event) and self.has_concordant_paths(event)
        neg = self.has_negative_evidence(event, path)
        if pos and neg:
            return PathStatus.CONTRADICTION
        if self.has_divergent_paths(event):
            return PathStatus.UNKNOWN
        if pos and not neg:
            return PathStatus.TRUE
        if neg and not pos:
            return PathStatus.FALSE
        return PathStatus.UNKNOWN

    def evidence_fingerprint(self, event: str) -> EvidenceFingerprint:
        return EvidenceFingerprint.compute(
            event=event,
            carriers=self.carriers_of(event),
            sur_event_paths=self.sur_event_paths,
            excluded_event_paths=self.excluded_event_paths,
        )

    def is_live_resolution(self, res: ActiveResolution) -> bool:
        return (
            res in self.active_resolutions
            and res.sealed_fingerprint == self.evidence_fingerprint(res.event)
            and not self.has_negative_evidence(res.event, res.selected_path)
            and self.authority_status.get((res.authority, res.context)) == AuthorityStatus.KNOWN_VALID
            and self.authority_epoch.get((res.authority, res.context)) == res.authority_epoch
            and self.path_for_event(res.event, res.selected_path) != PathStatus.CONTRADICTION
        )

    def valid_grants(self, candidate_grants: Set[ExecutionGrant]) -> Set[ExecutionGrant]:
        """Pure synchronous filter reproducing ValidGrants from MC.tla."""
        valid: Set[ExecutionGrant] = set()
        for g in candidate_grants:
            if g.token_id not in self.consumed_resolutions:
                continue
            # Anti-replay / ExecutionConsumesExactGrant: already executed tokens cannot be valid grants
            if any(rec.token_id == g.token_id for rec in self.execution_trace):
                continue
            # Fingerprint freshness check
            if g.evidence_fingerprint != self.evidence_fingerprint(g.event):
                continue
            # Negative evidence check
            if (g.event, g.path) in self.excluded_event_paths:
                continue
            # Authority validity & epoch freshness check
            if self.authority_status.get((g.authority, g.context)) != AuthorityStatus.KNOWN_VALID:
                continue
            if self.authority_epoch.get((g.authority, g.context)) != g.authority_epoch:
                continue
            # Must match an active resolution record
            matched = any(
                r.event == g.event
                and r.selected_path == g.path
                and r.sealed_fingerprint == g.evidence_fingerprint
                and r.authority == g.authority
                and r.authority_epoch == g.authority_epoch
                and r.context == g.context
                for r in self.active_resolutions
            )
            if matched:
                valid.add(g)
        return valid

    def _sync_purge_grants(self) -> None:
        """Atomic post-transition re-filtering."""
        self.event_execution_grants = self.valid_grants(self.event_execution_grants)

    # --- Actions ---

    def bind_sur_event_path(self, sur_event: str, path: str) -> None:
        self.sur_event_paths[sur_event].add(path)
        self._sync_purge_grants()

    def exclude_path(self, event: str, path: str) -> None:
        self.excluded_event_paths.add((event, path))
        self._sync_purge_grants()

    def exclude_event_path(self, event: str, path: str) -> None:
        """Alias for exclude_path adhering to TLA+ excludedEventPaths naming."""
        self.exclude_path(event, path)

    def claim_event_path(self, event: str, path: str) -> None:
        """Models unbacked adversarial path claim (MC.tla: AdversarialInheritPathBase).
        
        Strictly has NO influence on EvidenceFingerprint, OfferedPaths, or Resolution.
        Formal invariant ClaimsNeverCreateGrant ensures claimed paths never leak grants.
        """
        self.claimed_event_paths.add((event, path))

    def synthesize_path(self, events: Set[str], path: str) -> None:
        """Models unbacked adversarial multi-event path synthesis (MC.tla: AdversarialSynthesizePathBase).
        
        Strictly has NO influence on EvidenceFingerprint, OfferedPaths, or Resolution.
        Formal invariant SynthesisNeverCreatesGrant ensures synthesized paths never leak grants.
        """
        self.synthesized_paths.add((frozenset(events), path))

    def advance_authority_epoch(self, authority: str, context: str) -> None:
        key = (authority, context)
        current = self.authority_epoch.get(key, 1)
        if current < self.max_auth_epoch and self.authority_status.get(key) == AuthorityStatus.KNOWN_VALID:
            self.authority_epoch[key] = current + 1
            self._sync_purge_grants()

    def revoke_authority(self, authority: str, context: str) -> None:
        self.authority_status[(authority, context)] = AuthorityStatus.KNOWN_REVOKED
        self._sync_purge_grants()

    def issue_resolution_token(
        self,
        token_id: str,
        event: str,
        selected_path: str,
        authority: str,
        context: str,
    ) -> ResolutionToken:
        if token_id in self.consumed_resolutions or token_id in self.pending_resolution_tokens:
            raise ValueError(f"Token {token_id} already exists or consumed")
        if selected_path not in self.offered_paths(event):
            raise ValueError(f"Path {selected_path} not offered by event {event}")
        if not self.has_divergent_paths(event):
            raise ValueError(f"Event {event} does not have divergent paths")
        if self.has_negative_evidence(event, selected_path):
            raise ValueError(f"Path {selected_path} has negative evidence")
        if self.authority_status.get((authority, context)) != AuthorityStatus.KNOWN_VALID:
            raise ValueError(f"Authority {authority} not KNOWN_VALID in {context}")

        epoch = self.authority_epoch[(authority, context)]
        fp = self.evidence_fingerprint(event)
        token = ResolutionToken(
            token_id=token_id,
            event=event,
            selected_path=selected_path,
            evidence_fingerprint=fp,
            authority=authority,
            authority_epoch=epoch,
            context=context,
        )
        self.pending_resolution_tokens[token_id] = token
        return token

    def apply_resolution(self, token_id: str) -> ExecutionGrant:
        token = self.pending_resolution_tokens.get(token_id)
        if token is None:
            raise ValueError(f"Unknown pending token {token_id}")

        # Freshness verification at application time
        current_fp = self.evidence_fingerprint(token.event)
        if token.evidence_fingerprint != current_fp:
            raise ValueError("Stale evidence fingerprint at resolution application")
        if self.has_negative_evidence(token.event, token.selected_path):
            raise ValueError("Negative evidence exists for selected path")
        key = (token.authority, token.context)
        if self.authority_status.get(key) != AuthorityStatus.KNOWN_VALID:
            raise ValueError("Authority revoked")
        if self.authority_epoch.get(key) != token.authority_epoch:
            raise ValueError("Authority epoch mismatch")
        if self.path_for_event(token.event, token.selected_path) == PathStatus.CONTRADICTION:
            raise ValueError("Path is in contradiction")

        # Conflict check: no live conflicting active resolution for same event
        for r in self.active_resolutions:
            if r.event == token.event and self.is_live_resolution(r) and r.selected_path != token.selected_path:
                raise ValueError(f"Live conflicting resolution exists for {token.event}")

        # Apply
        del self.pending_resolution_tokens[token_id]
        self.consumed_resolutions.add(token_id)

        # Replace active resolution for this event
        self.active_resolutions = {
            r for r in self.active_resolutions if r.event != token.event
        }
        active_rec = ActiveResolution(
            event=token.event,
            selected_path=token.selected_path,
            sealed_fingerprint=token.evidence_fingerprint,
            authority=token.authority,
            authority_epoch=token.authority_epoch,
            context=token.context,
        )
        self.active_resolutions.add(active_rec)
        self.resolution_trace.append((token, "APPLIED", self.current_time))

        grant = ExecutionGrant(
            token_id=token.token_id,
            event=token.event,
            path=token.selected_path,
            evidence_fingerprint=token.evidence_fingerprint,
            authority=token.authority,
            authority_epoch=token.authority_epoch,
            context=token.context,
        )
        # Add to grants and re-filter
        self.event_execution_grants.add(grant)
        self._sync_purge_grants()
        return grant

    def execute_event(
        self,
        target: Union[ExecutionGrant, CommittedExecution],
        enforce_committed_proof: bool = False,
    ) -> ExecutionTraceRecord:
        """Executes an event using an active execution grant or committed execution capability token.
        
        If target is a CommittedExecution, validates local commitment without reading global oracles.
        """
        if isinstance(target, CommittedExecution):
            if not target.is_committed:
                raise ValueError("Cannot execute: execution is not committed")
            grant = target.grant
        else:
            if enforce_committed_proof:
                raise ValueError("ExecuteEvent strictly requires a CommittedExecution capability proof")
            grant = target

        if grant not in self.valid_grants(self.event_execution_grants):
            raise ValueError("Execution grant is invalid, stale, or already consumed")

        # Atomic consumption
        self.event_execution_grants.remove(grant)
        record = ExecutionTraceRecord(
            token_id=grant.token_id,
            event=grant.event,
            path=grant.path,
            evidence_fingerprint=grant.evidence_fingerprint,
            authority=grant.authority,
            authority_epoch=grant.authority_epoch,
            context=grant.context,
            execution_time=self.current_time,
        )
        self.execution_trace.append(record)
        return record
