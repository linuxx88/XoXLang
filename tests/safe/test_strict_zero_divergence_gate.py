"""Strict Zero-Divergence Gate for SAFE Alpha-Omega.

Enforces fail-closed validation:
ANY divergence between TLA+ formal specification outcomes and Python runtime
state triggers an immediate FAIL with full anomaly attribution.
"""
import unittest
from typing import Any, Dict, List, Tuple

from experimental.safe.execution_grant import (
    AlphaOmegaState,
    AuthorityStatus,
    EvidenceFingerprint,
    ExecutionGrant,
    PathStatus,
    ResolutionToken,
)


class DivergenceAnomalyError(AssertionError):
    """Raised when any structural or behavioral divergence occurs between TLA+ and Python."""
    pass


class TestStrictZeroDivergenceGate(unittest.TestCase):
    """Zero-Tolerance Conformance Gate across all 5 core mechanisms."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
            max_auth_epoch=2,
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def _assert_zero_divergence(self, mechanism: str, expected_tla: Any, actual_py: Any) -> None:
        """Fail-closed assertion: any divergence raises DivergenceAnomalyError."""
        if expected_tla != actual_py:
            raise DivergenceAnomalyError(
                f"FAIL: Divergence detected in mechanism '{mechanism}'!\n"
                f"Expected (TLA+): {expected_tla}\n"
                f"Actual (Python): {actual_py}"
            )

    def test_gate_resolution_tuple_isomorphism(self) -> None:
        """Mechanism 1: Resolution Token 7-tuple exact isomorphism."""
        tok = self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        tla_tuple = (
            "tok1",
            "e1",
            "P1",
            self.state.evidence_fingerprint("e1"),
            "Auth1",
            1,
            "C1",
        )
        py_tuple = (
            tok.token_id,
            tok.event,
            tok.selected_path,
            tok.evidence_fingerprint,
            tok.authority,
            tok.authority_epoch,
            tok.context,
        )
        self._assert_zero_divergence("ResolutionToken", tla_tuple, py_tuple)

    def test_gate_grant_materialization_isomorphism(self) -> None:
        """Mechanism 2: Execution Grant issuance and consumption exact isomorphism."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        
        # In TLA+: consumedResolutions has tok1, pendingResolutionTokens does not
        self._assert_zero_divergence("PendingCleared", False, "tok1" in self.state.pending_resolution_tokens)
        self._assert_zero_divergence("ConsumedMarked", True, "tok1" in self.state.consumed_resolutions)
        self._assert_zero_divergence("GrantActive", True, grant in self.state.event_execution_grants)

    def test_gate_synchronous_purge_isomorphism(self) -> None:
        """Mechanism 3: Synchronous purge upon evidence divergence."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        
        # Mutate evidence
        self.state.exclude_path("e1", "P2")
        # In TLA+: ValidGrants evaluates to empty set immediately
        self._assert_zero_divergence("PurgedGrantsCount", 0, len(self.state.event_execution_grants))

    def test_gate_epoch_barrier_isomorphism(self) -> None:
        """Mechanism 4: Epoch advance synchronously evicts prior epoch grants."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        
        self.state.advance_authority_epoch("Auth1", "C1")
        self._assert_zero_divergence("EpochValue", 2, self.state.authority_epoch[("Auth1", "C1")])
        self._assert_zero_divergence("StaleEpochPurged", False, grant in self.state.event_execution_grants)

    def test_gate_execution_trace_single_shot_provenance(self) -> None:
        """Mechanism 5: Execution trace exact provenance and single-shot enforcement."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        record = self.state.execute_event(grant)
        
        expected_provenance = (grant.token_id, grant.event, grant.path, grant.authority, grant.authority_epoch, grant.context)
        actual_provenance = (record.token_id, record.event, record.path, record.authority, record.authority_epoch, record.context)
        self._assert_zero_divergence("TraceProvenance", expected_provenance, actual_provenance)
        
        # Second execution must fail
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)


if __name__ == "__main__":
    unittest.main()
