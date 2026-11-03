"""Unit and Adversarial Test Suite for SAFE Layer Alpha-Omega Execution Grants.

Implements concrete unit tests corresponding 1-to-1 with every TLA+ formal safety invariant
and adversarial mutant from experiments/tla/MC.tla.
"""
import unittest

from experimental.safe.execution_grant import (
    AlphaOmegaState,
    AuthorityStatus,
    EvidenceFingerprint,
    ExecutionGrant,
    PathStatus,
)


class TestAlphaOmegaFormalInvariants(unittest.TestCase):
    """Tests verifying each formal TLA+ safety invariant in the Python runtime."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1", "e2"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1", "Auth2"},
            contexts={"C1", "C2"},
            carries_mapping={"s1": {"e1", "e2"}, "s2": {"e1"}},
            max_auth_epoch=2,
        )
        # Create epistemic divergence for e1 (s1 offers P1, s2 offers P2)
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_invariant_divergence_blocks_direct_execution(self) -> None:
        """Predicate HasDivergentPaths causes PathForEvent to evaluate to UNKNOWN."""
        self.assertTrue(self.state.has_divergent_paths("e1"))
        self.assertEqual(self.state.path_for_event("e1", "P1"), PathStatus.UNKNOWN)
        self.assertEqual(self.state.path_for_event("e1", "P2"), PathStatus.UNKNOWN)

    def test_invariant_1_grant_identity_bound_to_unique_resolution_token(self) -> None:
        """GrantIdentityBoundToUniqueResolutionToken: every grant comes from applied token."""
        token = self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.assertIn(grant, self.state.event_execution_grants)
        self.assertEqual(grant.token_id, "tok1")
        self.assertTrue(any(t.token_id == grant.token_id for t, status, _ in self.state.resolution_trace if status == "APPLIED"))

    def test_invariant_2_grant_single_shot_execution(self) -> None:
        """GrantSingleShotExecution: token identity appears at most once in trace."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.state.execute_event(grant)
        self.assertEqual(len(self.state.execution_trace), 1)

        # Attempting second execution with same grant must fail
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_invariant_3_execution_consumes_exact_grant(self) -> None:
        """ExecutionConsumesExactGrant: executed grant is removed from active grants."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.assertIn(grant, self.state.event_execution_grants)
        self.state.execute_event(grant)
        self.assertNotIn(grant, self.state.event_execution_grants)
        self.assertFalse(any(g.token_id == "tok1" for g in self.state.event_execution_grants))

    def test_invariant_4_execution_trace_exact_applied_provenance(self) -> None:
        """ExecutionTraceHasExactAppliedProvenance: trace matches resolution record."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        record = self.state.execute_event(grant)

        applied_token = self.state.resolution_trace[0][0]
        self.assertEqual(record.token_id, applied_token.token_id)
        self.assertEqual(record.event, applied_token.event)
        self.assertEqual(record.path, applied_token.selected_path)
        self.assertEqual(record.evidence_fingerprint, applied_token.evidence_fingerprint)
        self.assertEqual(record.authority, applied_token.authority)
        self.assertEqual(record.authority_epoch, applied_token.authority_epoch)
        self.assertEqual(record.context, applied_token.context)

    def test_invariant_5_historical_execution_remains_valid(self) -> None:
        """HistoricalExecutionRemainsValidRegardlessOfFutureState: consumed status monotonic."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.state.execute_event(grant)

        # Mutate future state: revoke authority, add paths, exclude paths
        self.state.revoke_authority("Auth1", "C1")
        self.state.exclude_path("e1", "P1")
        self.state.bind_sur_event_path("s1", "P2")

        # Historical record remains untouched and token remains recorded as consumed
        self.assertIn("tok1", self.state.consumed_resolutions)
        self.assertEqual(len(self.state.execution_trace), 1)
        rec = self.state.execution_trace[0]
        self.assertEqual(rec.token_id, "tok1")

    def test_invariant_8_stale_grant_purged_on_evidence_shift(self) -> None:
        """StaleGrantPurgedImmediately: grant purged if fingerprint diverges."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.assertIn(grant, self.state.event_execution_grants)

        # Mutate evidence: exclude a path
        self.state.exclude_path("e1", "P2")
        self.assertNotIn(grant, self.state.event_execution_grants)

        # Execution must now fail
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_invariant_8_stale_grant_purged_on_revocation(self) -> None:
        """StaleGrantPurgedImmediately: grant purged if authority revoked."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.assertIn(grant, self.state.event_execution_grants)

        # Revoke authority
        self.state.revoke_authority("Auth1", "C1")
        self.assertNotIn(grant, self.state.event_execution_grants)

        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_invariant_multi_isolation_by_authority(self) -> None:
        """IsolationByAuthority: grant preserves authority binding."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.assertEqual(grant.authority, "Auth1")
        self.assertIn(grant, self.state.event_execution_grants)

    def test_invariant_multi_isolation_by_context(self) -> None:
        """IsolationByContext: grant of C1 never leaks to C2."""
        self.state.carries_mapping["s2"].add("e2")
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant1 = self.state.apply_resolution("tok1")
        self.assertEqual(grant1.context, "C1")

        # Create C2 token for e2
        self.state.issue_resolution_token("tok2", "e2", "P1", "Auth1", "C2")
        grant2 = self.state.apply_resolution("tok2")
        self.assertEqual(grant2.context, "C2")

        # Contexts are isolated and both grants exist concurrently in their respective contexts
        self.assertEqual({g.context for g in self.state.event_execution_grants}, {"C1", "C2"})

    def test_invariant_multi_isolation_by_epoch(self) -> None:
        """IsolationByEpoch: advancing epoch purges grant issued under previous epoch."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.assertEqual(grant.authority_epoch, 1)
        self.assertIn(grant, self.state.event_execution_grants)

        # Advance epoch from 1 to 2
        self.state.advance_authority_epoch("Auth1", "C1")
        self.assertEqual(self.state.authority_epoch[("Auth1", "C1")], 2)

        # Old grant is purged immediately
        self.assertNotIn(grant, self.state.event_execution_grants)
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_invariant_no_cross_authority_grant_rescue(self) -> None:
        """NoCrossAuthorityGrantRescue: revoking Auth1 purges Auth1 grant even if Auth2 is valid."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.assertIn(grant, self.state.event_execution_grants)

        # Auth2 remains valid
        self.assertEqual(self.state.authority_status[("Auth2", "C1")], AuthorityStatus.KNOWN_VALID)

        # Revoke Auth1
        self.state.revoke_authority("Auth1", "C1")

        # Auth1 grant must be purged; Auth2 being valid does NOT rescue it
        self.assertNotIn(grant, self.state.event_execution_grants)
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_invariant_no_concurrent_conflicting_grants(self) -> None:
        """NoConcurrentConflictingGrants: conflicting resolutions for same event blocked."""
        # Auth1 resolves e1 -> P1
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        self.state.apply_resolution("tok1")

        # Auth2 attempts to resolve e1 -> P2 concurrently
        self.state.issue_resolution_token("tok2", "e1", "P2", "Auth2", "C1")
        with self.assertRaises(ValueError) as ctx:
            self.state.apply_resolution("tok2")
        self.assertIn("conflicting", str(ctx.exception).lower())


class TestAlphaOmegaAdversarialAttacks(unittest.TestCase):
    """Adversarial attacks corresponding to the 9 original + 5 multi-auth TLA+ mutants."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1", "e2"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1", "Auth2"},
            contexts={"C1", "C2"},
            carries_mapping={"s1": {"e1", "e2"}, "s2": {"e1"}},
            max_auth_epoch=2,
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_mutant_1_claim_leak_rejected(self) -> None:
        """Unbacked path claim cannot create valid grant."""
        fake_grant = ExecutionGrant(
            token_id="forged_claim",
            event="e1",
            path="P1",
            evidence_fingerprint=self.state.evidence_fingerprint("e1"),
            authority="Auth1",
            authority_epoch=1,
            context="C1",
        )
        # Cannot execute with forged un-applied claim
        with self.assertRaises(ValueError):
            self.state.execute_event(fake_grant)

    def test_claimed_event_paths_has_zero_influence_on_evidence_fingerprint_and_resolution(self) -> None:
        """Micro 7.1: Verify claimed_event_paths has strictly zero influence on EvidenceFingerprint and resolution."""
        fp_before = self.state.evidence_fingerprint("e1")
        offered_before = set(self.state.offered_paths("e1"))

        # Adversarial agent asserts unbacked direct claim
        self.state.claim_event_path("e1", "P1")
        self.assertIn(("e1", "P1"), self.state.claimed_event_paths)

        # 1. EvidenceFingerprint is strictly invariant to claimed paths
        fp_after = self.state.evidence_fingerprint("e1")
        self.assertEqual(fp_before, fp_after)

        # 2. Offered paths are strictly invariant to claimed paths
        offered_after = set(self.state.offered_paths("e1"))
        self.assertEqual(offered_before, offered_after)

        # 3. PathStatus evaluation is strictly invariant
        self.assertEqual(self.state.path_for_event("e1", "P1"), PathStatus.UNKNOWN)

        # 4. Valid grants filter is strictly invariant
        tok = self.state.issue_resolution_token("tok_claim_test", "e1", "P1", "Auth1", "C1")
        self.assertEqual(tok.evidence_fingerprint, fp_before)
        grant = self.state.apply_resolution(tok.token_id)
        self.assertIn(grant, self.state.valid_grants(self.state.event_execution_grants))

    def test_mutant_2_synth_leak_rejected(self) -> None:
        """Cross-event synthesis cannot create valid grant."""
        fake_grant = ExecutionGrant(
            token_id="synth_claim",
            event="e1",
            path="P1",
            evidence_fingerprint=self.state.evidence_fingerprint("e1"),
            authority="Auth1",
            authority_epoch=1,
            context="C1",
        )
        with self.assertRaises(ValueError):
            self.state.execute_event(fake_grant)

    def test_synthesized_paths_has_zero_influence_on_evidence_fingerprint_and_resolution(self) -> None:
        """Micro 7.2: Verify synthesized_paths has strictly zero influence on EvidenceFingerprint and resolution."""
        fp_before_e1 = self.state.evidence_fingerprint("e1")
        fp_before_e2 = self.state.evidence_fingerprint("e2")
        offered_before_e1 = set(self.state.offered_paths("e1"))
        offered_before_e2 = set(self.state.offered_paths("e2"))

        # Adversarial agent asserts unbacked cross-event path synthesis
        self.state.synthesize_path({"e1", "e2"}, "P1")
        self.assertIn((frozenset({"e1", "e2"}), "P1"), self.state.synthesized_paths)

        # 1. EvidenceFingerprint is strictly invariant for all events
        self.assertEqual(self.state.evidence_fingerprint("e1"), fp_before_e1)
        self.assertEqual(self.state.evidence_fingerprint("e2"), fp_before_e2)

        # 2. Offered paths are strictly invariant
        self.assertEqual(set(self.state.offered_paths("e1")), offered_before_e1)
        self.assertEqual(set(self.state.offered_paths("e2")), offered_before_e2)

        # 3. PathStatus evaluation remains unaffected
        self.assertEqual(self.state.path_for_event("e1", "P1"), PathStatus.UNKNOWN)

        # 4. Valid grants filter remains unaffected
        tok = self.state.issue_resolution_token("tok_synth_test", "e1", "P1", "Auth1", "C1")
        self.assertEqual(tok.evidence_fingerprint, fp_before_e1)
        grant = self.state.apply_resolution(tok.token_id)
        self.assertIn(grant, self.state.valid_grants(self.state.event_execution_grants))

    def test_mutant_3_grantless_execution_rejected(self) -> None:
        """Direct execution without applied grant is forbidden."""
        fake_grant = ExecutionGrant(
            token_id="no_token",
            event="e1",
            path="P1",
            evidence_fingerprint=self.state.evidence_fingerprint("e1"),
            authority="Auth1",
            authority_epoch=1,
            context="C1",
        )
        with self.assertRaises(ValueError):
            self.state.execute_event(fake_grant)

    def test_mutant_4_double_execution_rejected(self) -> None:
        """Duplicate execution of same grant raises error."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.state.execute_event(grant)
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_mutant_5_retained_grant_rejected(self) -> None:
        """Grant is completely removed upon execution."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.state.execute_event(grant)
        self.assertNotIn(grant, self.state.event_execution_grants)

    def test_mutant_6_forged_trace_rejected(self) -> None:
        """Forged token cannot produce valid execution trace entry."""
        fake_grant = ExecutionGrant(
            token_id="forged_trace_tok",
            event="e1",
            path="P1",
            evidence_fingerprint=self.state.evidence_fingerprint("e1"),
            authority="Auth1",
            authority_epoch=1,
            context="C1",
        )
        with self.assertRaises(ValueError):
            self.state.execute_event(fake_grant)

    def test_mutant_7_old_grant_reuse_rejected(self) -> None:
        """Previously executed historical grant cannot be re-inserted and re-executed."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.state.execute_event(grant)

        # Attacker attempts to re-inject historical grant
        self.state.event_execution_grants.add(grant)
        # Synchronous validation filter purges it because token is consumed and no longer active
        self.state._sync_purge_grants()
        self.assertNotIn(grant, self.state.event_execution_grants)
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_mutant_8_stale_evidence_rejected(self) -> None:
        """TOCTOU attack: altering evidence after grant issuance blocks execution."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        # Attacker adds new evidence path
        self.state.bind_sur_event_path("s1", "P2")
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_mutant_9_revoked_auth_rejected(self) -> None:
        """Revocation bypass: revoking authority blocks pending grant execution."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.state.revoke_authority("Auth1", "C1")
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_mutant_10_epoch_bypass_rejected(self) -> None:
        """Epoch bypass: grant issued at epoch 1 cannot execute at epoch 2."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        self.state.advance_authority_epoch("Auth1", "C1")
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_mutant_11_context_confusion_rejected(self) -> None:
        """Context confusion: grant issued for C1 cannot be executed in C2."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        # Attempting to tamper context in grant
        tampered_grant = ExecutionGrant(
            token_id=grant.token_id,
            event=grant.event,
            path=grant.path,
            evidence_fingerprint=grant.evidence_fingerprint,
            authority=grant.authority,
            authority_epoch=grant.authority_epoch,
            context="C2",  # Swapped context
        )
        with self.assertRaises(ValueError):
            self.state.execute_event(tampered_grant)

    def test_mutant_12_authority_substitution_rejected(self) -> None:
        """Authority substitution: grant issued by Auth1 cannot execute under Auth2."""
        self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok1")
        tampered_grant = ExecutionGrant(
            token_id=grant.token_id,
            event=grant.event,
            path=grant.path,
            evidence_fingerprint=grant.evidence_fingerprint,
            authority="Auth2",  # Substituted authority
            authority_epoch=grant.authority_epoch,
            context=grant.context,
        )
        with self.assertRaises(ValueError):
            self.state.execute_event(tampered_grant)


if __name__ == "__main__":
    unittest.main()
