#!/usr/bin/env python3
"""
Example: Financial Risk Gate & Operational Authorization
========================================================
This example demonstrates a financial transaction approval engine operating
under partial information (e.g., AML compliance service slow or temporarily
unreachable).

It highlights 2D Orthogonality:
- Semantic Dimension (S): The factual viability of the transaction remains UNKNOWN.
  The system never hallucinates or fabricates 'True' for unknown compliance.
- Operational Dimension (O): The financial action is placed on HOLD, requiring
  an explicit human review / resolution token before dispatching funds.
"""
from pathlib import Path
import sys

# Ensure repo root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from xoxlang import compile_source
from xoxlang.runtime import XoX
from xoxlang.lowering import map_identifier
from experimental.safe.authority import WorldStateAuthority, FallbackPolicyIdentity
from xoxlang.identity import ProvenanceSet, AtomicFact


FINANCIAL_GATE_XOX = """
# Pure semantic risk evaluation under Strong Kleene K3 logic
fn evaluate_transaction_viability(funds_ok: XoX, aml_cleared: XoX, velocity_safe: XoX) -> XoX:
    return funds_ok AND aml_cleared AND velocity_safe

# Automated operational gate:
#   Auto-approves ONLY if viability is definitively True
#   Auto-rejects if definitively False
#   Blocks automated dispatch on Unknown (xen: hold for manual resolution)
fn automated_clearance(funds_ok: XoX, aml_cleared: XoX, velocity_safe: XoX) -> Bool:
    viable: XoX = funds_ok AND aml_cleared AND velocity_safe
    if viable:
        return True
    xen:
        # Indeterminate: fail-closed default, funds not released automatically
        return xox(False).unwrap_or(False)
    else:
        return False
"""


class FinancialRiskEngine:
    def __init__(self):
        py_code = compile_source(FINANCIAL_GATE_XOX)
        self.scope = {}
        exec(py_code, self.scope)
        self.eval_fn = self.scope[map_identifier("evaluate_transaction_viability")]
        self.auto_fn = self.scope[map_identifier("automated_clearance")]

    def process_transaction(
        self,
        tx_id: str,
        funds_ok: XoX,
        aml_cleared: XoX,
        velocity_safe: XoX,
        manual_override_token=None
    ) -> dict:
        viability = self.eval_fn(funds_ok, aml_cleared, velocity_safe)
        auto_approved = self.auto_fn(funds_ok, aml_cleared, velocity_safe)

        # Operational decision logic
        if auto_approved:
            status = "EXECUTED_AUTOMATED"
            reason = "Full compliance verified."
        elif viability is XoX.FALSE:
            status = "REJECTED_DEFINITIVE"
            reason = "Hard risk or compliance check failed."
        else:
            # Semantic state is UNKNOWN -> evaluate Operational Authorization
            if manual_override_token is not None:
                # Validated via SAFE operational token
                status = "EXECUTED_MANUAL_RESOLUTION"
                reason = f"Authorized via SAFE token #{manual_override_token.token_id}"
            else:
                status = "QUEUED_MANUAL_REVIEW"
                reason = "Indeterminate compliance; held pending human risk officer review."

        return {
            "tx_id": tx_id,
            "epistemic_truth": viability,
            "operational_status": status,
            "reason": reason,
        }


def main():
    print("=== XoXLang Example: Financial Risk Gate ===")
    engine = FinancialRiskEngine()

    # Case 1: All checks verified -> Immediate execution
    t1 = engine.process_transaction("TX-101", XoX.TRUE, XoX.TRUE, XoX.TRUE)
    print("\nCase 1 (All checks passed):")
    print(f"  Truth: {t1['epistemic_truth']}, Status: {t1['operational_status']} ({t1['reason']})")
    assert t1["epistemic_truth"] is XoX.TRUE
    assert t1["operational_status"] == "EXECUTED_AUTOMATED"

    # Case 2: Insufficient funds -> Immediate rejection
    t2 = engine.process_transaction("TX-102", XoX.FALSE, XoX.UNKNOWN, XoX.TRUE)
    print("\nCase 2 (Insufficient funds, AML unknown):")
    print(f"  Truth: {t2['epistemic_truth']}, Status: {t2['operational_status']} ({t2['reason']})")
    assert t2["epistemic_truth"] is XoX.FALSE
    assert t2["operational_status"] == "REJECTED_DEFINITIVE"

    # Case 3: AML check timeout (Unknown) -> Placed on manual review hold (xen clause)
    t3 = engine.process_transaction("TX-103", XoX.TRUE, XoX.UNKNOWN, XoX.TRUE)
    print("\nCase 3 (AML timeout / Unknown):")
    print(f"  Truth: {t3['epistemic_truth']}, Status: {t3['operational_status']} ({t3['reason']})")
    assert t3["epistemic_truth"] is XoX.UNKNOWN
    assert t3["operational_status"] == "QUEUED_MANUAL_REVIEW"

    # Case 4: Manual authorization of held transaction via SAFE authority token
    pset = ProvenanceSet([AtomicFact()])
    pol = FallbackPolicyIdentity("manual_officer_override")
    authority = WorldStateAuthority(authorized_resolutions=[(pset, "unwrap_or", pol)])
    ws = authority.create_world_state()
    token = authority.authorize_resolution(pset, "unwrap_or", ws, pol)

    t4 = engine.process_transaction("TX-103", XoX.TRUE, XoX.UNKNOWN, XoX.TRUE, manual_override_token=token)
    print("\nCase 4 (Held transaction resolved via SAFE token):")
    print(f"  Truth: {t4['epistemic_truth']}, Status: {t4['operational_status']} ({t4['reason']})")
    # Notice: Epistemic truth remains UNKNOWN (no fabrication), but operational status is EXECUTED
    assert t4["epistemic_truth"] is XoX.UNKNOWN
    assert t4["operational_status"] == "EXECUTED_MANUAL_RESOLUTION"

    print("\nAll Financial Risk Gate scenarios executed successfully!")


if __name__ == "__main__":
    main()
