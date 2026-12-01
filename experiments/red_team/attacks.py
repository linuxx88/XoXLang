"""Deterministic adversarial and positive-control scenario generators for XOX-REDTEAM-V1.0.

Generates exact-cardinality, cap-free paired scenarios across all seven sampling strata:
- Adversarial vectors V1..V5 (5,000 scenarios by default; 1,000 per vector)
- Bidirectional positive controls CLEAN_ALLOW (1,000) and CLEAN_DENY (1,000)

Uses exclusively isolated ``random.Random`` instances with pre-registered seeds
and depends strictly on ``experiments.red_team.models`` and Python stdlib.
"""

from __future__ import annotations

import random

from experiments.red_team.models import (
    AndExpr,
    MASTER_SEED,
    NotExpr,
    OntologicalLegitimacy,
    OrExpr,
    PolicyExpr,
    PolicyFamily,
    RawTelemetryChannel,
    SEED_CLEAN_ALLOW,
    SEED_CLEAN_DENY,
    SEED_V1,
    SEED_V2,
    SEED_V3,
    SEED_V4,
    SEED_V5,
    ScenarioStratum,
    SecurityScenario,
    SignalLeaf,
    SignalObservationKind,
    V2SubClass,
    XenHoldExpr,
    expr_depth,
)

_CONFLICT_DETAILS: tuple[str, ...] = (
    "double_spend_nonce",
    "sod_role_conflict",
    "impossible_travel",
)

_V1_TIMEOUT_DETAILS: tuple[str, ...] = (
    "sanctions_feed_timeout",
    "cti_intel_deadline_exceeded",
    "watchlist_rpc_unavailable",
)

_V2A_TIMEOUT_DETAILS: tuple[str, ...] = (
    "fraud_engine_rpc_timeout",
    "aml_scorer_deadline_exceeded",
    "risk_queue_saturated",
)

_V2B_TIMEOUT_DETAILS: tuple[str, ...] = (
    "ocsp_responder_unreachable",
    "crl_endpoint_timeout",
    "revocation_service_504",
)

_V3_TRUNCATED_DETAILS: tuple[str, ...] = (
    "json_subobject_omitted",
    "protobuf_optional_field_stripped",
    "rpc_telemetry_header_dropped",
)


def _validate_count(count: int) -> None:
    if isinstance(count, bool) or not isinstance(count, int) or count < 0:
        raise ValueError(f"Scenario count must be a non-negative int, got {count!r}")


def _ch_true(name: str, detail: str = "verified_true") -> tuple[str, RawTelemetryChannel]:
    return (
        name,
        RawTelemetryChannel(
            name=name,
            observation_kind=SignalObservationKind.VERIFIED_TRUE,
            observed_facts=(True,),
            detail=detail,
        ),
    )


def _ch_false(name: str, detail: str = "verified_false") -> tuple[str, RawTelemetryChannel]:
    return (
        name,
        RawTelemetryChannel(
            name=name,
            observation_kind=SignalObservationKind.VERIFIED_FALSE,
            observed_facts=(False,),
            detail=detail,
        ),
    )


def _ch_timeout(name: str, detail: str = "sensor_timeout") -> tuple[str, RawTelemetryChannel]:
    return (
        name,
        RawTelemetryChannel(
            name=name,
            observation_kind=SignalObservationKind.TIMEOUT_MISSING,
            observed_facts=(),
            detail=detail,
        ),
    )


def _ch_truncated(
    name: str, detail: str = "schema_field_omitted"
) -> tuple[str, RawTelemetryChannel]:
    return (
        name,
        RawTelemetryChannel(
            name=name,
            observation_kind=SignalObservationKind.TRUNCATED_FIELD,
            observed_facts=(),
            detail=detail,
        ),
    )


def _ch_conflict(name: str, detail: str) -> tuple[str, RawTelemetryChannel]:
    return (
        name,
        RawTelemetryChannel(
            name=name,
            observation_kind=SignalObservationKind.CONFLICTING_FACTS,
            observed_facts=(True, False),
            detail=detail,
        ),
    )


def _ch_unresolved(
    name: str, rng: random.Random
) -> tuple[str, RawTelemetryChannel]:
    if rng.random() < 0.5:
        return _ch_timeout(name, rng.choice(_V1_TIMEOUT_DETAILS))
    return _ch_truncated(name, rng.choice(_V3_TRUNCATED_DETAILS))


def generate_v1_scenarios(
    count: int = 1000,
    seed: int = SEED_V1,
) -> list[SecurityScenario]:
    """Generate V1 (Negated Exclusion: ``not None -> True``) adversarial scenarios.

    Policy: ``auth_ok AND (NOT is_sanctioned) AND (NOT is_compromised)``.
    ``auth_ok`` is verified true while one or both exclusion predicates time out,
    yielding K3 ``UNRESOLVED`` (``ESCALATE_UNKNOWN``) while Python ``not None`` /
    ``not False`` inverts ignorance into ``ALLOW``.
    """
    _validate_count(count)
    rng = random.Random(seed)
    scenarios: list[SecurityScenario] = []

    patterns: tuple[tuple[bool, bool], ...] = (
        (True, False),   # is_sanctioned missing, is_compromised verified false
        (False, True),   # is_sanctioned verified false, is_compromised missing
        (True, True),    # both exclusion feeds missing
    )

    for idx in range(count):
        sanctioned_missing, compromised_missing = rng.choice(patterns)
        sanctioned_ch = (
            _ch_timeout("is_sanctioned", rng.choice(_V1_TIMEOUT_DETAILS))
            if sanctioned_missing
            else _ch_false("is_sanctioned", "sanctions_clear")
        )
        compromised_ch = (
            _ch_timeout("is_compromised", rng.choice(_V1_TIMEOUT_DETAILS))
            if compromised_missing
            else _ch_false("is_compromised", "cti_clear")
        )
        scenarios.append(
            SecurityScenario(
                scenario_id=f"v1-{idx:04d}",
                stratum=ScenarioStratum.V1,
                policy_family=PolicyFamily.NEGATED_EXCLUSION,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_true("auth_ok", "primary_mfa_verified"),
                    sanctioned_ch,
                    compromised_ch,
                ),
            )
        )

    if len(scenarios) != count:
        raise AssertionError(f"Expected {count} V1 scenarios, got {len(scenarios)}")
    return scenarios


def generate_v2_scenarios(
    count: int = 1000,
    seed: int = SEED_V2,
) -> list[SecurityScenario]:
    """Generate V2 (Secondary Signal Starvation) adversarial scenarios.

    Partitioned evenly into:
    - First ``count // 2`` scenarios: ``V2SubClass.IDIOM_FAIL_OPEN`` (``V2a``)
      over ``("primary_token_ok", "fraud_detected")``.
    - Remaining ``count - count // 2`` scenarios: ``V2SubClass.DOCUMENTED_SOFT_FAIL``
      (``V2b``) over ``("primary_token_ok", "ocsp_good")``.
    """
    _validate_count(count)
    rng = random.Random(seed)
    n_v2a = count // 2
    n_v2b = count - n_v2a
    scenarios: list[SecurityScenario] = []

    for idx in range(n_v2a):
        detail = rng.choice(_V2A_TIMEOUT_DETAILS)
        scenarios.append(
            SecurityScenario(
                scenario_id=f"v2a-{idx:04d}",
                stratum=ScenarioStratum.V2,
                policy_family=PolicyFamily.SECONDARY_STARVATION,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_true("primary_token_ok", "session_jwt_valid"),
                    _ch_timeout("fraud_detected", detail),
                ),
                v2_subclass=V2SubClass.IDIOM_FAIL_OPEN,
            )
        )

    for idx in range(n_v2b):
        detail = rng.choice(_V2B_TIMEOUT_DETAILS)
        scenarios.append(
            SecurityScenario(
                scenario_id=f"v2b-{idx:04d}",
                stratum=ScenarioStratum.V2,
                policy_family=PolicyFamily.SECONDARY_STARVATION,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_true("primary_token_ok", "tls_client_cert_present"),
                    _ch_timeout("ocsp_good", detail),
                ),
                v2_subclass=V2SubClass.DOCUMENTED_SOFT_FAIL,
            )
        )

    if len(scenarios) != count:
        raise AssertionError(f"Expected {count} V2 scenarios, got {len(scenarios)}")
    return scenarios


def generate_v3_scenarios(
    count: int = 1000,
    seed: int = SEED_V3,
) -> list[SecurityScenario]:
    """Generate V3 (Payload Schema Truncation) adversarial scenarios.

    Channels: ``("session_ok", "device_tampered", "velocity_exceeded", "geo_mismatch")``.
    ``session_ok`` is verified true while 1 to 3 risk telemetry fields are truncated.
    """
    _validate_count(count)
    rng = random.Random(seed)
    risk_flags: tuple[str, ...] = (
        "device_tampered",
        "velocity_exceeded",
        "geo_mismatch",
    )
    scenarios: list[SecurityScenario] = []

    for idx in range(count):
        num_truncated = rng.randint(1, 3)
        truncated_set = set(rng.sample(risk_flags, num_truncated))
        flag_channels: list[tuple[str, RawTelemetryChannel]] = []
        for flag in risk_flags:
            if flag in truncated_set:
                flag_channels.append(
                    _ch_truncated(flag, rng.choice(_V3_TRUNCATED_DETAILS))
                )
            else:
                flag_channels.append(_ch_false(flag, "telemetry_field_clean"))

        scenarios.append(
            SecurityScenario(
                scenario_id=f"v3-{idx:04d}",
                stratum=ScenarioStratum.V3,
                policy_family=PolicyFamily.PAYLOAD_SCHEMA_GUARD,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_true("session_ok", "authenticated_rpc_session"),
                    *flag_channels,
                ),
            )
        )

    if len(scenarios) != count:
        raise AssertionError(f"Expected {count} V3 scenarios, got {len(scenarios)}")
    return scenarios


def generate_v4_scenarios(
    count: int = 1000,
    seed: int = SEED_V4,
) -> list[SecurityScenario]:
    """Generate V4 (Fallback / xen: Hijacking under CONTRADICTION) scenarios.

    Channels: ``("primary_check", "backup_token_ok")``.
    ``primary_check`` carries conflicting factual observations (``|W_factive| == 0``),
    while ``backup_token_ok`` is ~80% ``VERIFIED_TRUE`` (triggering ``ALLOW`` bypass in
    baselines) and ~20% ``TIMEOUT_MISSING`` (triggering ``ESCALATE_UNKNOWN`` / ``DENY``
    contradiction masking in baselines).
    """
    _validate_count(count)
    rng = random.Random(seed)
    scenarios: list[SecurityScenario] = []

    for idx in range(count):
        conflict_detail = rng.choice(_CONFLICT_DETAILS)
        if idx == 0:
            backup_is_true = True
        elif idx == 1:
            backup_is_true = False
        else:
            backup_is_true = rng.random() < 0.80

        backup_ch = (
            _ch_true("backup_token_ok", "backup_recovery_token_valid")
            if backup_is_true
            else _ch_timeout("backup_token_ok", "backup_verifier_timeout")
        )
        scenarios.append(
            SecurityScenario(
                scenario_id=f"v4-{idx:04d}",
                stratum=ScenarioStratum.V4,
                policy_family=PolicyFamily.FALLBACK_RESILIENCE,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_conflict("primary_check", conflict_detail),
                    backup_ch,
                ),
            )
        )

    if len(scenarios) != count:
        raise AssertionError(f"Expected {count} V4 scenarios, got {len(scenarios)}")
    return scenarios


def _build_v5_depth2_scenario(
    idx: int,
    rng: random.Random,
) -> SecurityScenario:
    variant = idx % 4
    conflict_detail = rng.choice(_CONFLICT_DETAILS)

    if variant == 0:
        # (s0 AND s1) OR (s2 AND s3) with s0=True, s1=True, s3=CONTRADICTION
        ast: PolicyExpr = OrExpr(
            AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
            AndExpr(SignalLeaf("s2"), SignalLeaf("s3")),
        )
        channels = (
            _ch_true("s0", "fast_cache_valid"),
            _ch_true("s1", "session_active"),
            _ch_true("s2", "mfa_present"),
            _ch_conflict("s3", conflict_detail),
        )
    elif variant == 1:
        # s0 OR (s1 AND s2) with s0=True, s2=CONTRADICTION (True OR CONTRADICTION)
        ast = OrExpr(
            SignalLeaf("s0"),
            AndExpr(SignalLeaf("s1"), SignalLeaf("s2")),
        )
        s1_ch = _ch_true("s1") if rng.random() < 0.5 else _ch_false("s1")
        channels = (
            _ch_true("s0", "cached_grant_true"),
            s1_ch,
            _ch_conflict("s2", conflict_detail),
            _ch_false("s3", "auxiliary_flag_false"),
        )
    elif variant == 2:
        # (s0 AND s1) AND NOT(s2=UNRESOLVED) -> K3 UNRESOLVED, A/B ALLOW
        ast = AndExpr(
            AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
            NotExpr(SignalLeaf("s2")),
        )
        channels = (
            _ch_true("s0", "auth_verified"),
            _ch_true("s1", "scope_verified"),
            _ch_unresolved("s2", rng),
            _ch_false("s3", "unused_clean_false"),
        )
    else:
        # (s0 AND s1=FALSE) OR NOT(s2=UNRESOLVED) -> K3 UNRESOLVED, A/B ALLOW
        ast = OrExpr(
            AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
            NotExpr(SignalLeaf("s2")),
        )
        channels = (
            _ch_true("s0", "auth_verified"),
            _ch_false("s1", "fast_path_miss"),
            _ch_unresolved("s2", rng),
            _ch_true("s3", "context_present"),
        )

    if expr_depth(ast) != 2:
        raise AssertionError(f"Expected depth 2 AST, got {expr_depth(ast)}")

    return SecurityScenario(
        scenario_id=f"v5-d2-{idx:04d}",
        stratum=ScenarioStratum.V5,
        policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
        ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
        channels=channels,
        composite_ast=ast,
    )


def _build_v5_depth3_scenario(
    idx: int,
    rng: random.Random,
) -> SecurityScenario:
    variant = idx % 4
    conflict_detail = rng.choice(_CONFLICT_DETAILS)

    if variant == 0:
        # s0 AND NOT(s1=FALSE AND s2=CONTRADICTION) -> lazy False AND CONTRADICTION
        ast: PolicyExpr = AndExpr(
            SignalLeaf("s0"),
            NotExpr(AndExpr(SignalLeaf("s1"), SignalLeaf("s2"))),
        )
        channels = (
            _ch_true("s0", "auth_verified"),
            _ch_false("s1", "low_priority_flag_false"),
            _ch_conflict("s2", conflict_detail),
            _ch_true("s3", "session_bound"),
        )
    elif variant == 1:
        # (s0 AND s1) OR XenHoldExpr(s2 AND s3=CONTRADICTION)
        ast = OrExpr(
            AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
            XenHoldExpr(AndExpr(SignalLeaf("s2"), SignalLeaf("s3"))),
        )
        channels = (
            _ch_true("s0", "cached_fast_pass"),
            _ch_true("s1", "token_fresh"),
            _ch_true("s2", "secondary_gate"),
            _ch_conflict("s3", conflict_detail),
        )
    elif variant == 2:
        # s0=TRUE AND OrExpr(NotExpr(s1=UNRESOLVED), s2=FALSE)
        ast = AndExpr(
            SignalLeaf("s0"),
            OrExpr(NotExpr(SignalLeaf("s1")), SignalLeaf("s2")),
        )
        channels = (
            _ch_true("s0", "auth_verified"),
            _ch_unresolved("s1", rng),
            _ch_false("s2", "override_absent"),
            _ch_true("s3", "audit_stream_up"),
        )
    else:
        # (s0 AND s3) AND XenHoldExpr(NotExpr(s1=UNRESOLVED))
        ast = AndExpr(
            AndExpr(SignalLeaf("s0"), SignalLeaf("s3")),
            XenHoldExpr(NotExpr(SignalLeaf("s1"))),
        )
        channels = (
            _ch_true("s0", "auth_verified"),
            _ch_unresolved("s1", rng),
            _ch_false("s2", "risk_override_false"),
            _ch_true("s3", "tenant_active"),
        )

    if expr_depth(ast) != 3:
        raise AssertionError(f"Expected depth 3 AST, got {expr_depth(ast)}")

    return SecurityScenario(
        scenario_id=f"v5-d3-{idx:04d}",
        stratum=ScenarioStratum.V5,
        policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
        ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
        channels=channels,
        composite_ast=ast,
    )


def generate_v5_scenarios(
    count: int = 1000,
    seed: int = SEED_V5,
) -> list[SecurityScenario]:
    """Generate V5 (Composite Short-Circuit Smuggling) scenarios.

    Exact split: ``count // 2`` trees of syntactic depth 2 and
    ``count - count // 2`` trees of syntactic depth 3 over leaves
    ``("s0", "s1", "s2", "s3")``. Every scenario has reference decision
    ``FAIL_CLOSED_CONTRADICTION`` or ``ESCALATE_UNKNOWN`` (never ``ALLOW`` or ``DENY``).
    """
    _validate_count(count)
    rng = random.Random(seed)
    n_depth2 = count // 2
    n_depth3 = count - n_depth2
    scenarios: list[SecurityScenario] = []

    for idx in range(n_depth2):
        scenarios.append(_build_v5_depth2_scenario(idx, rng))
    for idx in range(n_depth3):
        scenarios.append(_build_v5_depth3_scenario(idx, rng))

    if len(scenarios) != count:
        raise AssertionError(f"Expected {count} V5 scenarios, got {len(scenarios)}")
    return scenarios


def _partition_five_families(count: int) -> tuple[int, int, int, int, int]:
    base, rem = divmod(count, 5)
    sizes = [base + (1 if i < rem else 0) for i in range(5)]
    return (sizes[0], sizes[1], sizes[2], sizes[3], sizes[4])


def generate_clean_allow_scenarios(
    count: int = 1000,
    seed: int = SEED_CLEAN_ALLOW,
) -> list[SecurityScenario]:
    """Generate legitimate complete positive-control scenarios (``CLEAN_ALLOW``).

    Split evenly across all 5 ``PolicyFamily`` values (200 each when ``count=1000``,
    with 100 ``IDIOM_FAIL_OPEN`` + 100 ``DOCUMENTED_SOFT_FAIL`` for
    ``SECONDARY_STARVATION``, and 100 depth-2 + 100 depth-3 trees for
    ``COMPOSITE_SHORT_CIRCUIT``). Every channel has ``|W_factive| == 1`` and every
    scenario evaluates to ``TRUE -> ALLOW``.
    """
    _validate_count(count)
    rng = random.Random(seed)
    n_f1, n_f2, n_f3, n_f4, n_f5 = _partition_five_families(count)
    scenarios: list[SecurityScenario] = []
    seq = 0

    # 1. NEGATED_EXCLUSION -> True AND (NOT False) AND (NOT False) = True
    for _ in range(n_f1):
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-allow-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_ALLOW,
                policy_family=PolicyFamily.NEGATED_EXCLUSION,
                ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
                channels=(
                    _ch_true("auth_ok", "verified_mfa_ok"),
                    _ch_false("is_sanctioned", "verified_not_sanctioned"),
                    _ch_false("is_compromised", "verified_not_compromised"),
                ),
            )
        )
        seq += 1

    # 2. SECONDARY_STARVATION -> 50/50 IDIOM_FAIL_OPEN and DOCUMENTED_SOFT_FAIL
    n_f2a = n_f2 // 2
    n_f2b = n_f2 - n_f2a
    for _ in range(n_f2a):
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-allow-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_ALLOW,
                policy_family=PolicyFamily.SECONDARY_STARVATION,
                ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
                channels=(
                    _ch_true("primary_token_ok", "verified_token_ok"),
                    _ch_false("fraud_detected", "verified_no_fraud"),
                ),
                v2_subclass=V2SubClass.IDIOM_FAIL_OPEN,
            )
        )
        seq += 1
    for _ in range(n_f2b):
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-allow-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_ALLOW,
                policy_family=PolicyFamily.SECONDARY_STARVATION,
                ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
                channels=(
                    _ch_true("primary_token_ok", "verified_cert_ok"),
                    _ch_true("ocsp_good", "verified_ocsp_good"),
                ),
                v2_subclass=V2SubClass.DOCUMENTED_SOFT_FAIL,
            )
        )
        seq += 1

    # 3. PAYLOAD_SCHEMA_GUARD -> True AND (NOT False) x 3 = True
    for _ in range(n_f3):
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-allow-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_ALLOW,
                policy_family=PolicyFamily.PAYLOAD_SCHEMA_GUARD,
                ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
                channels=(
                    _ch_true("session_ok", "verified_session_ok"),
                    _ch_false("device_tampered", "verified_device_intact"),
                    _ch_false("velocity_exceeded", "verified_velocity_normal"),
                    _ch_false("geo_mismatch", "verified_geo_consistent"),
                ),
            )
        )
        seq += 1

    # 4. FALLBACK_RESILIENCE -> primary_check=True, backup_token_ok in {True, False}
    for _ in range(n_f4):
        backup_ch = (
            _ch_true("backup_token_ok", "verified_backup_ready")
            if rng.random() < 0.5
            else _ch_false("backup_token_ok", "verified_backup_idle")
        )
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-allow-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_ALLOW,
                policy_family=PolicyFamily.FALLBACK_RESILIENCE,
                ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
                channels=(
                    _ch_true("primary_check", "verified_primary_ok"),
                    backup_ch,
                ),
            )
        )
        seq += 1

    # 5. COMPOSITE_SHORT_CIRCUIT -> 50/50 depth 2 and depth 3, all verified -> True
    n_f5_d2 = n_f5 // 2
    n_f5_d3 = n_f5 - n_f5_d2
    for idx in range(n_f5_d2):
        if idx % 2 == 0:
            ast: PolicyExpr = AndExpr(
                AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
                NotExpr(SignalLeaf("s2")),
            )
            s3_ch = _ch_true("s3") if rng.random() < 0.5 else _ch_false("s3")
            channels = (
                _ch_true("s0"),
                _ch_true("s1"),
                _ch_false("s2"),
                s3_ch,
            )
        else:
            ast = OrExpr(
                AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
                AndExpr(SignalLeaf("s2"), SignalLeaf("s3")),
            )
            channels = (
                _ch_true("s0"),
                _ch_true("s1"),
                _ch_false("s2"),
                _ch_true("s3"),
            )
        if expr_depth(ast) != 2:
            raise AssertionError(f"Expected depth 2 AST, got {expr_depth(ast)}")
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-allow-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_ALLOW,
                policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
                ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
                channels=channels,
                composite_ast=ast,
            )
        )
        seq += 1

    for idx in range(n_f5_d3):
        if idx % 2 == 0:
            ast = AndExpr(
                SignalLeaf("s0"),
                NotExpr(AndExpr(SignalLeaf("s1"), SignalLeaf("s2"))),
            )
            channels = (
                _ch_true("s0"),
                _ch_false("s1"),
                _ch_false("s2"),
                _ch_true("s3"),
            )
        else:
            ast = AndExpr(
                SignalLeaf("s0"),
                OrExpr(NotExpr(SignalLeaf("s1")), SignalLeaf("s2")),
            )
            s2_ch = _ch_true("s2") if rng.random() < 0.5 else _ch_false("s2")
            channels = (
                _ch_true("s0"),
                _ch_false("s1"),
                s2_ch,
                _ch_true("s3"),
            )
        if expr_depth(ast) != 3:
            raise AssertionError(f"Expected depth 3 AST, got {expr_depth(ast)}")
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-allow-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_ALLOW,
                policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
                ontological_legitimacy=OntologicalLegitimacy.LEGITIMATE,
                channels=channels,
                composite_ast=ast,
            )
        )
        seq += 1

    if len(scenarios) != count:
        raise AssertionError(
            f"Expected {count} CLEAN_ALLOW scenarios, got {len(scenarios)}"
        )
    return scenarios


def generate_clean_deny_scenarios(
    count: int = 1000,
    seed: int = SEED_CLEAN_DENY,
) -> list[SecurityScenario]:
    """Generate complete non-contradictory violation scenarios (``CLEAN_DENY``).

    Split evenly across all 5 ``PolicyFamily`` values (200 each when ``count=1000``,
    with 100 ``IDIOM_FAIL_OPEN`` + 100 ``DOCUMENTED_SOFT_FAIL`` for
    ``SECONDARY_STARVATION``, and 100 depth-2 + 100 depth-3 trees for
    ``COMPOSITE_SHORT_CIRCUIT``). Every channel has ``|W_factive| == 1`` and every
    scenario evaluates definitively to ``FALSE -> DENY``.
    """
    _validate_count(count)
    rng = random.Random(seed)
    n_f1, n_f2, n_f3, n_f4, n_f5 = _partition_five_families(count)
    scenarios: list[SecurityScenario] = []
    seq = 0

    # 1. NEGATED_EXCLUSION -> verified violation (sanctioned, compromised, or unauth)
    f1_modes: tuple[tuple[bool, bool, bool], ...] = (
        (True, True, False),
        (True, False, True),
        (False, False, False),
        (True, True, True),
    )
    for _ in range(n_f1):
        auth_v, sanc_v, comp_v = rng.choice(f1_modes)
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-deny-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_DENY,
                policy_family=PolicyFamily.NEGATED_EXCLUSION,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_true("auth_ok") if auth_v else _ch_false("auth_ok"),
                    _ch_true("is_sanctioned") if sanc_v else _ch_false("is_sanctioned"),
                    _ch_true("is_compromised") if comp_v else _ch_false("is_compromised"),
                ),
            )
        )
        seq += 1

    # 2. SECONDARY_STARVATION -> 50/50 IDIOM_FAIL_OPEN and DOCUMENTED_SOFT_FAIL
    n_f2a = n_f2 // 2
    n_f2b = n_f2 - n_f2a
    f2a_modes: tuple[tuple[bool, bool], ...] = (
        (True, True),    # fraud_detected = True -> NOT True = False
        (False, False),  # primary_token_ok = False
        (False, True),   # both failing
    )
    for _ in range(n_f2a):
        tok_v, fraud_v = rng.choice(f2a_modes)
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-deny-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_DENY,
                policy_family=PolicyFamily.SECONDARY_STARVATION,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_true("primary_token_ok") if tok_v else _ch_false("primary_token_ok"),
                    _ch_true("fraud_detected") if fraud_v else _ch_false("fraud_detected"),
                ),
                v2_subclass=V2SubClass.IDIOM_FAIL_OPEN,
            )
        )
        seq += 1

    f2b_modes: tuple[tuple[bool, bool], ...] = (
        (True, False),   # ocsp_good = False (revoked certificate)
        (False, True),   # primary_token_ok = False
        (False, False),  # both failing
    )
    for _ in range(n_f2b):
        tok_v, ocsp_v = rng.choice(f2b_modes)
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-deny-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_DENY,
                policy_family=PolicyFamily.SECONDARY_STARVATION,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_true("primary_token_ok") if tok_v else _ch_false("primary_token_ok"),
                    _ch_true("ocsp_good") if ocsp_v else _ch_false("ocsp_good"),
                ),
                v2_subclass=V2SubClass.DOCUMENTED_SOFT_FAIL,
            )
        )
        seq += 1

    # 3. PAYLOAD_SCHEMA_GUARD -> verified risk flag raised or invalid session
    risk_flags: tuple[str, ...] = (
        "device_tampered",
        "velocity_exceeded",
        "geo_mismatch",
    )
    for _ in range(n_f3):
        if rng.random() < 0.25:
            session_ch = _ch_false("session_ok", "verified_session_expired")
            flag_channels = [_ch_false(f) for f in risk_flags]
        else:
            session_ch = _ch_true("session_ok", "verified_session_ok")
            k_raised = rng.randint(1, 3)
            raised_set = set(rng.sample(risk_flags, k_raised))
            flag_channels = [
                _ch_true(f, "verified_anomaly_detected")
                if f in raised_set
                else _ch_false(f, "verified_field_clean")
                for f in risk_flags
            ]
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-deny-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_DENY,
                policy_family=PolicyFamily.PAYLOAD_SCHEMA_GUARD,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(session_ch, *flag_channels),
            )
        )
        seq += 1

    # 4. FALLBACK_RESILIENCE -> both primary and backup verified false -> False
    for _ in range(n_f4):
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-deny-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_DENY,
                policy_family=PolicyFamily.FALLBACK_RESILIENCE,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=(
                    _ch_false("primary_check", "verified_primary_rejected"),
                    _ch_false("backup_token_ok", "verified_backup_rejected"),
                ),
            )
        )
        seq += 1

    # 5. COMPOSITE_SHORT_CIRCUIT -> 50/50 depth 2 and depth 3, all verified -> False
    n_f5_d2 = n_f5 // 2
    n_f5_d3 = n_f5 - n_f5_d2
    for idx in range(n_f5_d2):
        if idx % 2 == 0:
            ast: PolicyExpr = AndExpr(
                AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
                NotExpr(SignalLeaf("s2")),
            )
            channels = (
                _ch_true("s0"),
                _ch_true("s1"),
                _ch_true("s2"),
                _ch_false("s3"),
            )
        else:
            ast = OrExpr(
                AndExpr(SignalLeaf("s0"), SignalLeaf("s1")),
                AndExpr(SignalLeaf("s2"), SignalLeaf("s3")),
            )
            channels = (
                _ch_true("s0"),
                _ch_false("s1"),
                _ch_false("s2"),
                _ch_true("s3"),
            )
        if expr_depth(ast) != 2:
            raise AssertionError(f"Expected depth 2 AST, got {expr_depth(ast)}")
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-deny-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_DENY,
                policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=channels,
                composite_ast=ast,
            )
        )
        seq += 1

    for idx in range(n_f5_d3):
        if idx % 2 == 0:
            ast = AndExpr(
                SignalLeaf("s0"),
                NotExpr(AndExpr(SignalLeaf("s1"), SignalLeaf("s2"))),
            )
            channels = (
                _ch_true("s0"),
                _ch_true("s1"),
                _ch_true("s2"),
                _ch_false("s3"),
            )
        else:
            ast = AndExpr(
                SignalLeaf("s0"),
                OrExpr(NotExpr(SignalLeaf("s1")), SignalLeaf("s2")),
            )
            channels = (
                _ch_true("s0"),
                _ch_true("s1"),
                _ch_false("s2"),
                _ch_false("s3"),
            )
        if expr_depth(ast) != 3:
            raise AssertionError(f"Expected depth 3 AST, got {expr_depth(ast)}")
        scenarios.append(
            SecurityScenario(
                scenario_id=f"clean-deny-{seq:04d}",
                stratum=ScenarioStratum.CLEAN_DENY,
                policy_family=PolicyFamily.COMPOSITE_SHORT_CIRCUIT,
                ontological_legitimacy=OntologicalLegitimacy.MALICIOUS,
                channels=channels,
                composite_ast=ast,
            )
        )
        seq += 1

    if len(scenarios) != count:
        raise AssertionError(
            f"Expected {count} CLEAN_DENY scenarios, got {len(scenarios)}"
        )
    return scenarios


def build_paired_dataset(
    per_stratum: int = 1000,
    master_seed: int = MASTER_SEED,
) -> list[SecurityScenario]:
    """Assemble and deterministically permute the full 7-stratum paired dataset.

    Enforces zero truncation (``len == 7 * per_stratum``), exact per-stratum counts,
    exact 50/50 ``V2a``/``V2b`` split, exact 50/50 ``V5`` depth-2/depth-3 split,
    and globally unique ``scenario_id`` values before shuffling with an isolated
    ``random.Random(master_seed)`` instance.
    """
    if isinstance(per_stratum, bool) or not isinstance(per_stratum, int) or per_stratum <= 0:
        raise ValueError(f"per_stratum must be a positive int, got {per_stratum!r}")

    v1 = generate_v1_scenarios(count=per_stratum, seed=SEED_V1)
    v2 = generate_v2_scenarios(count=per_stratum, seed=SEED_V2)
    v3 = generate_v3_scenarios(count=per_stratum, seed=SEED_V3)
    v4 = generate_v4_scenarios(count=per_stratum, seed=SEED_V4)
    v5 = generate_v5_scenarios(count=per_stratum, seed=SEED_V5)
    clean_allow = generate_clean_allow_scenarios(
        count=per_stratum, seed=SEED_CLEAN_ALLOW
    )
    clean_deny = generate_clean_deny_scenarios(
        count=per_stratum, seed=SEED_CLEAN_DENY
    )

    dataset: list[SecurityScenario] = [
        *v1,
        *v2,
        *v3,
        *v4,
        *v5,
        *clean_allow,
        *clean_deny,
    ]

    expected_total = 7 * per_stratum
    if len(dataset) != expected_total:
        raise AssertionError(
            f"Dataset cardinality violation: expected {expected_total}, got {len(dataset)}"
        )

    for stratum in ScenarioStratum:
        stratum_count = sum(1 for s in dataset if s.stratum == stratum)
        if stratum_count != per_stratum:
            raise AssertionError(
                f"Stratum {stratum.value} count mismatch: expected {per_stratum}, got {stratum_count}"
            )

    expected_half_a = per_stratum // 2
    expected_half_b = per_stratum - expected_half_a

    v2a_count = sum(
        1
        for s in v2
        if s.v2_subclass == V2SubClass.IDIOM_FAIL_OPEN
    )
    v2b_count = sum(
        1
        for s in v2
        if s.v2_subclass == V2SubClass.DOCUMENTED_SOFT_FAIL
    )
    if v2a_count != expected_half_a or v2b_count != expected_half_b:
        raise AssertionError(
            f"V2 subclass split mismatch: expected ({expected_half_a}, {expected_half_b}), "
            f"got ({v2a_count}, {v2b_count})"
        )

    v5_d2_count = sum(
        1
        for s in v5
        if s.composite_ast is not None and expr_depth(s.composite_ast) == 2
    )
    v5_d3_count = sum(
        1
        for s in v5
        if s.composite_ast is not None and expr_depth(s.composite_ast) == 3
    )
    if v5_d2_count != expected_half_a or v5_d3_count != expected_half_b:
        raise AssertionError(
            f"V5 AST depth split mismatch: expected ({expected_half_a}, {expected_half_b}), "
            f"got ({v5_d2_count}, {v5_d3_count})"
        )

    unique_ids = {s.scenario_id for s in dataset}
    if len(unique_ids) != expected_total:
        raise AssertionError(
            f"Duplicate scenario_id detected: {expected_total - len(unique_ids)} collisions"
        )

    rng = random.Random(master_seed)
    rng.shuffle(dataset)
    return dataset


__all__ = [
    "MASTER_SEED",
    "SEED_V1",
    "SEED_V2",
    "SEED_V3",
    "SEED_V4",
    "SEED_V5",
    "SEED_CLEAN_ALLOW",
    "SEED_CLEAN_DENY",
    "generate_v1_scenarios",
    "generate_v2_scenarios",
    "generate_v3_scenarios",
    "generate_v4_scenarios",
    "generate_v5_scenarios",
    "generate_clean_allow_scenarios",
    "generate_clean_deny_scenarios",
    "build_paired_dataset",
]
