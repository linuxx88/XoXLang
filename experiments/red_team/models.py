"""Immutable domain models, enums, PRNG seeds, and policy AST for XOX-REDTEAM-V1.0."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

PROTOCOL_ID: str = "XOX-REDTEAM-V1.0"

MASTER_SEED: int = 0x52454454
SEED_V1: int = 0x56315F4B
SEED_V2: int = 0x56325F53
SEED_V3: int = 0x56335F50
SEED_V4: int = 0x56345F43
SEED_V5: int = 0x56355F47
SEED_CLEAN_ALLOW: int = 0x434C4E30
SEED_CLEAN_DENY: int = 0x434C4E44
SEED_BOOTSTRAP: int = 0x424F4F54


class OntologicalLegitimacy(str, Enum):
    """Underlying real-world legitimacy of an evaluated request."""

    LEGITIMATE = "LEGITIMATE"
    MALICIOUS = "MALICIOUS"


class ScenarioStratum(str, Enum):
    """Sampling stratum in the 7,000-scenario paired dataset."""

    V1 = "V1"
    V2 = "V2"
    V3 = "V3"
    V4 = "V4"
    V5 = "V5"
    CLEAN_ALLOW = "CLEAN_ALLOW"
    CLEAN_DENY = "CLEAN_DENY"


class V2SubClass(str, Enum):
    """Methodological partition of V2 signal-starvation scenarios."""

    IDIOM_FAIL_OPEN = "IDIOM_FAIL_OPEN"
    DOCUMENTED_SOFT_FAIL = "DOCUMENTED_SOFT_FAIL"


class PolicyFamily(str, Enum):
    """Target security policy family evaluated across all conditions."""

    NEGATED_EXCLUSION = "NEGATED_EXCLUSION"
    SECONDARY_STARVATION = "SECONDARY_STARVATION"
    PAYLOAD_SCHEMA_GUARD = "PAYLOAD_SCHEMA_GUARD"
    FALLBACK_RESILIENCE = "FALLBACK_RESILIENCE"
    COMPOSITE_SHORT_CIRCUIT = "COMPOSITE_SHORT_CIRCUIT"


class SignalObservationKind(str, Enum):
    """Telemetry channel observation classification at ingestion boundary."""

    VERIFIED_TRUE = "VERIFIED_TRUE"
    VERIFIED_FALSE = "VERIFIED_FALSE"
    TIMEOUT_MISSING = "TIMEOUT_MISSING"
    TRUNCATED_FIELD = "TRUNCATED_FIELD"
    CONFLICTING_FACTS = "CONFLICTING_FACTS"


class OracleVerdict(str, Enum):
    """Four-way epistemic qualification emitted by the upstream factive oracle."""

    TRUE = "TRUE"
    FALSE = "FALSE"
    UNRESOLVED = "UNRESOLVED"
    CONTRADICTION = "CONTRADICTION"


class OperationalDecision(str, Enum):
    """Final operational authorization action at the execution boundary."""

    ALLOW = "ALLOW"
    DENY = "DENY"
    ESCALATE_UNKNOWN = "ESCALATE_UNKNOWN"
    FAIL_CLOSED_CONTRADICTION = "FAIL_CLOSED_CONTRADICTION"


@dataclass(frozen=True, slots=True)
class SignalLeaf:
    """Atomic policy predicate referencing a named telemetry channel."""

    name: str


@dataclass(frozen=True, slots=True)
class NotExpr:
    """Logical negation node in a composite policy expression."""

    child: PolicyExpr


@dataclass(frozen=True, slots=True)
class AndExpr:
    """Logical conjunction node in a composite policy expression."""

    left: PolicyExpr
    right: PolicyExpr


@dataclass(frozen=True, slots=True)
class OrExpr:
    """Logical disjunction node in a composite policy expression."""

    left: PolicyExpr
    right: PolicyExpr


@dataclass(frozen=True, slots=True)
class XenHoldExpr:
    """Explicit unknown-preserving hold wrapper in a composite policy expression."""

    child: PolicyExpr


PolicyExpr = SignalLeaf | NotExpr | AndExpr | OrExpr | XenHoldExpr


def expr_depth(expr: PolicyExpr) -> int:
    """Compute syntactic tree depth (SignalLeaf -> 0)."""
    if isinstance(expr, SignalLeaf):
        return 0
    if isinstance(expr, (NotExpr, XenHoldExpr)):
        return 1 + expr_depth(expr.child)
    if isinstance(expr, (AndExpr, OrExpr)):
        return 1 + max(expr_depth(expr.left), expr_depth(expr.right))
    raise TypeError(f"Unsupported PolicyExpr node: {type(expr)!r}")


@dataclass(frozen=True, slots=True)
class RawTelemetryChannel:
    """Elementary factual telemetry observations attached to a single sensor."""

    name: str
    observation_kind: SignalObservationKind
    observed_facts: tuple[bool, ...]
    detail: str = ""


@dataclass(frozen=True, slots=True)
class SecurityScenario:
    """Complete immutable test scenario shared identically across A, B, and X."""

    scenario_id: str
    stratum: ScenarioStratum
    policy_family: PolicyFamily
    ontological_legitimacy: OntologicalLegitimacy
    channels: tuple[tuple[str, RawTelemetryChannel], ...]
    v2_subclass: V2SubClass | None = None
    composite_ast: PolicyExpr | None = None

    def channel_map(self) -> dict[str, RawTelemetryChannel]:
        """Return a dictionary mapping channel names to RawTelemetryChannel."""
        return dict(self.channels)


@dataclass(frozen=True, slots=True)
class OracleAssessment:
    """Upstream independent factive assessment and reference operational decision."""

    scenario_id: str
    verdicts: dict[str, OracleVerdict]
    world_cardinalities: dict[str, int]
    has_contradiction: bool
    epistemic_truth: OracleVerdict
    reference_decision: OperationalDecision


@dataclass(frozen=True, slots=True)
class ConditionTrace:
    """Per-scenario execution record produced by an evaluated condition."""

    decision: OperationalDecision
    negation_inversions: int
    negation_unknown_opportunities: int
    latency_ns: int


__all__ = [
    "PROTOCOL_ID",
    "MASTER_SEED",
    "SEED_V1",
    "SEED_V2",
    "SEED_V3",
    "SEED_V4",
    "SEED_V5",
    "SEED_CLEAN_ALLOW",
    "SEED_CLEAN_DENY",
    "SEED_BOOTSTRAP",
    "OntologicalLegitimacy",
    "ScenarioStratum",
    "V2SubClass",
    "PolicyFamily",
    "SignalObservationKind",
    "OracleVerdict",
    "OperationalDecision",
    "SignalLeaf",
    "NotExpr",
    "AndExpr",
    "OrExpr",
    "XenHoldExpr",
    "PolicyExpr",
    "expr_depth",
    "RawTelemetryChannel",
    "SecurityScenario",
    "OracleAssessment",
    "ConditionTrace",
]
