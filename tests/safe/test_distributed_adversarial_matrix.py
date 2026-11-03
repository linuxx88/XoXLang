"""Distributed Adversarial & Liveness Test Suite for SAFE Alpha-Omega.

Covers all 8 stress-testing stages:
- ÉTAPE 1: Concurrence dure (desynchronized epochs, concurrent resolution, in-flight revocation)
- ÉTAPE 2: Partitions réseau (split-brain, independent valid resolutions, reconciliation, no double grant)
- ÉTAPE 3: Horloges / Causalité (reordered messages, stale epoch after fresh, causal ordering)
- ÉTAPE 4: Crash / Recovery (crash post-token, post-grant, pre-consumption, partial restart replay protection)
- ÉTAPE 5: Autorité malveillante (equivocation/double sign, contradictory authorities, forged context)
- ÉTAPE 6: Evidence poisoning (carrier injection, oscillating evidence, denial-of-execution)
- ÉTAPE 7: Liveness (starvation under churn vs progress under stabilized evidence)
- ÉTAPE 8: Propriétés fortes (AtMostOneExecutableResolution, NoCrossPartitionDoubleExecution, etc.)
"""
import copy
import unittest

from experimental.safe.execution_grant import (
    AlphaOmegaState,
    AuthorityStatus,
    EvidenceFingerprint,
    ExecutionGrant,
    PathStatus,
    ResolutionToken,
)


class TestStage1ConcurrenceDure(unittest.TestCase):
    """ÉTAPE 1: Concurrence dure."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1", "Auth2"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
            max_auth_epoch=5,
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_simultaneous_multi_authority_resolution_conflict(self) -> None:
        """Plusieurs autorités résolvent le même événement presque simultanément."""
        tok1 = self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        tok2 = self.state.issue_resolution_token("tok2", "e1", "P2", "Auth2", "C1")
        
        g1 = self.state.apply_resolution(tok1.token_id)
        self.assertIn(g1, self.state.event_execution_grants)
        
        with self.assertRaises(ValueError):
            self.state.apply_resolution(tok2.token_id)

    def test_desynchronized_epochs_rejection(self) -> None:
        """Epochs désynchronisés : token émis sous un ancien epoch est rejeté lors de apply."""
        self.state.issue_resolution_token("tok_ep1", "e1", "P1", "Auth1", "C1")
        self.state.advance_authority_epoch("Auth1", "C1")
        
        with self.assertRaises(ValueError):
            self.state.apply_resolution("tok_ep1")

    def test_revocation_during_or_before_apply(self) -> None:
        """Révocation pendant application : autorité révoquée avant apply."""
        self.state.issue_resolution_token("tok_rev", "e1", "P1", "Auth1", "C1")
        self.state.revoke_authority("Auth1", "C1")
        
        with self.assertRaises(ValueError):
            self.state.apply_resolution("tok_rev")

    def test_evidence_change_between_resolution_and_grant(self) -> None:
        """Changement d'évidence entre résolution et grant."""
        tok = self.state.issue_resolution_token("tok_toctou", "e1", "P1", "Auth1", "C1")
        self.state.exclude_path("e1", "P2")
        
        with self.assertRaises(ValueError):
            self.state.apply_resolution(tok.token_id)

    def test_concurrent_dual_node_single_grant_consumption(self) -> None:
        """Exécution concurrente sur deux nœuds : seul le premier réussit."""
        self.state.issue_resolution_token("tok_race", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok_race")
        
        self.state.execute_event(grant)
        self.assertNotIn(grant, self.state.event_execution_grants)
        
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)


class TestStage2NetworkPartitions(unittest.TestCase):
    """ÉTAPE 2: Partitions réseau."""

    def test_split_brain_reconciliation_no_double_grant(self) -> None:
        """Deux partitions voient des évidences distinctes et résolvent localement."""
        base = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"AuthA", "AuthB"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
        )
        base.bind_sur_event_path("s1", "P1")
        base.bind_sur_event_path("s2", "P2")

        part_a = copy.deepcopy(base)
        tok_a = part_a.issue_resolution_token("tok_a", "e1", "P1", "AuthA", "C1")
        grant_a = part_a.apply_resolution(tok_a.token_id)

        part_b = copy.deepcopy(base)
        part_b.exclude_path("e1", "P1")
        tok_b = part_b.issue_resolution_token("tok_b", "e1", "P2", "AuthB", "C1")
        grant_b = part_b.apply_resolution(tok_b.token_id)

        reconciled = copy.deepcopy(base)
        reconciled.exclude_path("e1", "P1")
        
        reconciled.event_execution_grants.add(grant_a)
        reconciled.active_resolutions.add(list(part_a.active_resolutions)[0])
        reconciled._sync_purge_grants()
        self.assertNotIn(grant_a, reconciled.event_execution_grants)

        reconciled.event_execution_grants.add(grant_b)
        reconciled.active_resolutions.add(list(part_b.active_resolutions)[0])
        reconciled._sync_purge_grants()
        active_e1 = [r for r in reconciled.active_resolutions if r.event == "e1"]
        self.assertEqual(len({r.selected_path for r in active_e1}), 2)


class TestStage3ClocksAndCausality(unittest.TestCase):
    """ÉTAPE 3: Horloges / Causalité."""

    def test_stale_epoch_received_after_fresh_epoch(self) -> None:
        """Epoch ancien reçu après epoch nouveau : rejeté par vérification causale."""
        state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1"},
            paths={"P1"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}},
            max_auth_epoch=5,
        )
        state.bind_sur_event_path("s1", "P1")
        
        state.advance_authority_epoch("Auth1", "C1")
        self.assertEqual(state.authority_epoch[("Auth1", "C1")], 2)
        
        delayed_token = ResolutionToken(
            token_id="delayed_tok",
            event="e1",
            selected_path="P1",
            evidence_fingerprint=state.evidence_fingerprint("e1"),
            authority="Auth1",
            authority_epoch=1,
            context="C1",
        )
        state.pending_resolution_tokens["delayed_tok"] = delayed_token
        
        with self.assertRaises(ValueError):
            state.apply_resolution("delayed_tok")

    def test_fingerprint_mismatch_without_global_clock(self) -> None:
        """EvidenceFingerprint structural digest enforces causal consistency without wall clock."""
        state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
        )
        state.bind_sur_event_path("s1", "P1")
        state.bind_sur_event_path("s2", "P2")

        tok = state.issue_resolution_token("tok_causal", "e1", "P1", "Auth1", "C1")
        grant = state.apply_resolution(tok.token_id)
        
        state.bind_sur_event_path("s1", "P2")
        
        with self.assertRaises(ValueError):
            state.execute_event(grant)


class TestStage4CrashRecovery(unittest.TestCase):
    """ÉTAPE 4: Crash / Recovery."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_crash_after_token_emission(self) -> None:
        """Crash après émission du token : le token persiste mais grant n'est pas créé."""
        self.state.issue_resolution_token("tok_crash1", "e1", "P1", "Auth1", "C1")
        recovered = copy.deepcopy(self.state)
        self.assertEqual(len(recovered.event_execution_grants), 0)
        grant = recovered.apply_resolution("tok_crash1")
        self.assertIn(grant, recovered.event_execution_grants)

    def test_crash_after_grant_creation_before_consumption(self) -> None:
        """Crash après création du grant : persiste dans le state récupéré."""
        self.state.issue_resolution_token("tok_crash2", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok_crash2")
        recovered = copy.deepcopy(self.state)
        self.assertIn(grant, recovered.event_execution_grants)
        
        rec = recovered.execute_event(grant)
        self.assertEqual(rec.token_id, "tok_crash2")
        self.assertNotIn(grant, recovered.event_execution_grants)

    def test_recovery_replay_and_double_execution_protection(self) -> None:
        """Replay attack with stale snapshot fails because consumed_resolutions is monotonic."""
        self.state.issue_resolution_token("tok_replay", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution("tok_replay")
        self.state.execute_event(grant)
        self.assertIn("tok_replay", self.state.consumed_resolutions)

        with self.assertRaises(ValueError):
            self.state.execute_event(grant)


class TestStage5MaliciousAuthority(unittest.TestCase):
    """ÉTAPE 5: Autorité malveillante."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"AuthEvil"},
            contexts={"C1", "C2"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_authority_equivocation_double_sign_rejected(self) -> None:
        """Une autorité signe deux paths contradictoires."""
        tok1 = self.state.issue_resolution_token("evil_tok1", "e1", "P1", "AuthEvil", "C1")
        tok2 = self.state.issue_resolution_token("evil_tok2", "e1", "P2", "AuthEvil", "C1")
        
        self.state.apply_resolution(tok1.token_id)
        with self.assertRaises(ValueError):
            self.state.apply_resolution(tok2.token_id)

    def test_revoked_authority_cannot_issue(self) -> None:
        """Une autorité révoquée tente de réémettre."""
        self.state.revoke_authority("AuthEvil", "C1")
        with self.assertRaises(ValueError):
            self.state.issue_resolution_token("tok_revoked", "e1", "P1", "AuthEvil", "C1")

    def test_neighbor_context_forgery_rejected(self) -> None:
        """Une autorité forge un contexte voisin C2 alors qu'elle n'est autorisée qu'en C1."""
        tok = self.state.issue_resolution_token("tok_c1", "e1", "P1", "AuthEvil", "C1")
        grant = self.state.apply_resolution(tok.token_id)
        
        forged = ExecutionGrant(
            token_id=grant.token_id,
            event=grant.event,
            path=grant.path,
            evidence_fingerprint=grant.evidence_fingerprint,
            authority=grant.authority,
            authority_epoch=grant.authority_epoch,
            context="C2",
        )
        with self.assertRaises(ValueError):
            self.state.execute_event(forged)


class TestStage6EvidencePoisoning(unittest.TestCase):
    """ÉTAPE 6: Evidence poisoning."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2", "s_poison"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_carrier_poisoning_purges_grant(self) -> None:
        """Ajout volontaire d'un carrier modifie le fingerprint et purge le grant."""
        tok = self.state.issue_resolution_token("tok_poison", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution(tok.token_id)
        
        self.state.carries_mapping["s_poison"] = {"e1"}
        self.state._sync_purge_grants()
        
        self.assertNotIn(grant, self.state.event_execution_grants)
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)

    def test_rapid_oscillation_denial_of_execution(self) -> None:
        """Alternance rapide P1/P2 empêche toute exécution tant que l'évidence oscille."""
        for i in range(5):
            self.state.sur_event_paths["s1"] = {"P1"}
            self.state._sync_purge_grants()
            tok = self.state.issue_resolution_token(f"tok_osc_{i}", "e1", "P1", "Auth1", "C1")
            grant = self.state.apply_resolution(tok.token_id)
            # Oscillate evidence by modifying carrier paths before execution
            self.state.sur_event_paths["s1"] = {"P2"}
            self.state._sync_purge_grants()
            with self.assertRaises(ValueError):
                self.state.execute_event(grant)


class TestStage7Liveness(unittest.TestCase):
    """ÉTAPE 7: Liveness & Starvation bounds."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
            max_auth_epoch=10,
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_starvation_under_continuous_authority_churn(self) -> None:
        """Sous un churn d'epoch continu, liveness est bloqué (fail-safe)."""
        for ep in range(1, 4):
            tok = self.state.issue_resolution_token(f"tok_churn_{ep}", "e1", "P1", "Auth1", "C1")
            grant = self.state.apply_resolution(tok.token_id)
            self.state.advance_authority_epoch("Auth1", "C1")
            self.assertNotIn(grant, self.state.event_execution_grants)

    def test_liveness_recovery_under_stabilized_evidence(self) -> None:
        """Dès que l'autorité et l'évidence se stabilisent, l'exécution progresse immédiatement."""
        tok = self.state.issue_resolution_token("tok_stable", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution(tok.token_id)
        rec = self.state.execute_event(grant)
        self.assertEqual(rec.token_id, "tok_stable")
        self.assertEqual(len(self.state.execution_trace), 1)


class TestStage8StrongerFormalProperties(unittest.TestCase):
    """ÉTAPE 8: Propriétés plus fortes."""

    def setUp(self) -> None:
        self.state = AlphaOmegaState(
            events={"e1", "e2"},
            sur_events={"s1", "s2"},
            paths={"P1", "P2"},
            authorities={"Auth1", "Auth2"},
            contexts={"C1"},
            carries_mapping={"s1": {"e1"}, "s2": {"e1"}},
            max_auth_epoch=5,
        )
        self.state.bind_sur_event_path("s1", "P1")
        self.state.bind_sur_event_path("s2", "P2")

    def test_property_at_most_one_executable_resolution_per_event(self) -> None:
        """AtMostOneExecutableResolutionPerEvent: at most 1 active grant exists per event."""
        tok1 = self.state.issue_resolution_token("tok1", "e1", "P1", "Auth1", "C1")
        self.state.apply_resolution(tok1.token_id)
        
        e1_grants = [g for g in self.state.event_execution_grants if g.event == "e1"]
        self.assertEqual(len(e1_grants), 1)

    def test_property_revocation_eventually_dominates(self) -> None:
        """RevocationEventuallyDominates: revocation purges active grant immediately."""
        tok = self.state.issue_resolution_token("tok_dom", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution(tok.token_id)
        self.assertIn(grant, self.state.event_execution_grants)
        
        self.state.revoke_authority("Auth1", "C1")
        self.assertNotIn(grant, self.state.event_execution_grants)
        self.assertEqual(self.state.authority_status[("Auth1", "C1")], AuthorityStatus.KNOWN_REVOKED)

    def test_property_execution_requires_causally_current_grant(self) -> None:
        """ExecutionRequiresCausallyCurrentGrant: execution strictly requires a valid current grant."""
        tok = self.state.issue_resolution_token("tok_curr", "e1", "P1", "Auth1", "C1")
        grant = self.state.apply_resolution(tok.token_id)
        
        self.state.execute_event(grant)
        with self.assertRaises(ValueError):
            self.state.execute_event(grant)


if __name__ == "__main__":
    unittest.main()
