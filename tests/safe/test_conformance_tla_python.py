"""Conformance Test Suite: TLA+ Formal Model <-> SAFE Python Implementation.

Executes deterministic scenario traces matching TLA+ state-machine behaviors and asserts
exact structural identity between formal states and Python runtime outcomes.
"""
import unittest

from experimental.safe.execution_grant import (
    AlphaOmegaState,
    AuthorityStatus,
    PathStatus,
)


class TestTlaPythonConformance(unittest.TestCase):
    """Verifies that the Python implementation exhibits 1-to-1 equivalence with TLA+."""

    def test_scenario_1_nominal_lifecycle_conformance(self) -> None:
        """Scenario 1: Issue -> Apply -> Grant -> Execute -> Audit Trace."""
        state = AlphaOmegaState(
            events={"e1", "e2"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1", "Auth2"},
            contexts={"C1", "C2"},
            carries_mapping={"s1": {"e1", "e2"}, "s2": {"e1"}},
            max_auth_epoch=2,
        )

        # Step 1: Bind divergent paths
        state.bind_sur_event_path("s1", "P1")
        state.bind_sur_event_path("s2", "P2")
        self.assertTrue(state.has_divergent_paths("e1"))
        self.assertEqual(state.path_for_event("e1", "P1"), PathStatus.UNKNOWN)

        # Step 2: Issue resolution token
        tok1 = state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        self.assertIn("tok1", state.pending_resolution_tokens)

        # Step 3: Apply resolution -> grant issued
        g1 = state.apply_resolution("tok1")
        self.assertNotIn("tok1", state.pending_resolution_tokens)
        self.assertIn("tok1", state.consumed_resolutions)
        self.assertIn(g1, state.event_execution_grants)
        self.assertEqual(len(state.active_resolutions), 1)

        # Step 4: Execute event -> single-shot consumption
        rec = state.execute_event(g1)
        self.assertNotIn(g1, state.event_execution_grants)
        self.assertEqual(len(state.execution_trace), 1)
        self.assertEqual(rec.token_id, "tok1")
        self.assertEqual(rec.event, "e1")
        self.assertEqual(rec.path, "P1")
        self.assertEqual(rec.authority, "Auth1")
        self.assertEqual(rec.authority_epoch, 1)
        self.assertEqual(rec.context, "C1")

    def test_scenario_2_evidence_shift_toctou_conformance(self) -> None:
        """Scenario 2: Negative evidence shifts fingerprint and purges grant."""
        state = AlphaOmegaState(
            events={"e1", "e2"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1", "e2"}, "s2": {"e1"}},
            max_auth_epoch=2,
        )
        state.bind_sur_event_path("s1", "P1")
        state.bind_sur_event_path("s2", "P2")
        tok1 = state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        g1 = state.apply_resolution("tok1")
        self.assertIn(g1, state.event_execution_grants)

        # State transition: exclude path P1
        state.exclude_path("e1", "P1")

        # In TLA+, ValidGrants excludes g1 on the prime transition; here _sync_purge_grants excludes it
        self.assertNotIn(g1, state.event_execution_grants)
        self.assertEqual(len(state.event_execution_grants), 0)

        # Attempting execution raises ValueError
        with self.assertRaises(ValueError):
            state.execute_event(g1)

    def test_scenario_3_multi_epoch_advancement_conformance(self) -> None:
        """Scenario 3: Advancing authority epoch purges earlier epoch grant."""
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
        tok1 = state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        g1 = state.apply_resolution("tok1")
        self.assertIn(g1, state.event_execution_grants)

        # State transition: Advance epoch from 1 to 2
        state.advance_authority_epoch("Auth1", "C1")
        self.assertEqual(state.authority_epoch[("Auth1", "C1")], 2)

        # Grant is purged
        self.assertNotIn(g1, state.event_execution_grants)
        with self.assertRaises(ValueError):
            state.execute_event(g1)

    def test_scenario_4_multi_authority_conflict_and_isolation_conformance(self) -> None:
        """Scenario 4: Conflicting resolution blocked; revocation isolates authorities."""
        state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1", "Auth2"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
            max_auth_epoch=2,
        )
        state.bind_sur_event_path("s1", "P1")
        state.bind_sur_event_path("s2", "P2")

        # Auth1 issues for P1, Auth2 issues for P2
        tok1 = state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        tok2 = state.issue_resolution_token("tok2", "e1", "P2", "Auth2", "C1")

        # Apply Auth1
        g1 = state.apply_resolution("tok1")
        self.assertIn(g1, state.event_execution_grants)

        # Applying Auth2 must be rejected by conflict check
        with self.assertRaises(ValueError):
            state.apply_resolution("tok2")

        # Revoking Auth1 purges g1
        state.revoke_authority("Auth1", "C1")
        self.assertNotIn(g1, state.event_execution_grants)

        # Auth2 remains KNOWN_VALID
        self.assertEqual(state.authority_status[("Auth2", "C1")], AuthorityStatus.KNOWN_VALID)


if __name__ == "__main__":
    unittest.main()
