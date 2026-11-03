#!/usr/bin/env python3
"""
Example: IAM Access Control Under Epistemic Uncertainty
======================================================
This example demonstrates evaluating an identity and access management (IAM)
security policy when some factors (e.g. MFA status or IP reputation) are
indeterminate (Unknown).

In classical binary logic, Unknown is either coerced to False (causing false rejections)
or True (causing security vulnerabilities). In XoXLang:
1. Unknown is a first-class state under Strong Kleene logic (K3).
2. The 'xen:' branch deterministically handles indeterminate evaluation.
3. Explicit collapse via 'unwrap_or(False)' guarantees fail-closed safety.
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


# XoXLang IAM Policy Source Code
IAM_POLICY_XOX = """
# Pure tri-valued policy: computes K3 logical decision
fn evaluate_raw_policy(has_admin: XoX, mfa_valid: XoX, ip_trusted: XoX) -> XoX:
    return has_admin AND (mfa_valid OR ip_trusted)

# Enforced decision: applies fail-closed resolution with explicit xen branch
fn enforce_access(has_admin: XoX, mfa_valid: XoX, ip_trusted: XoX) -> Bool:
    decision: XoX = has_admin AND (mfa_valid OR ip_trusted)
    if decision:
        return True
    xen:
        # Indeterminate: step-up required, access denied by default
        return xox(False).unwrap_or(False)
    else:
        return False
"""


class IAMController:
    def __init__(self):
        py_code = compile_source(IAM_POLICY_XOX)
        self.scope = {}
        exec(py_code, self.scope)
        self.raw_eval = self.scope[map_identifier("evaluate_raw_policy")]
        self.enforce = self.scope[map_identifier("enforce_access")]

    def check(self, has_admin: XoX, mfa_valid: XoX, ip_trusted: XoX) -> dict:
        raw_decision = self.raw_eval(has_admin, mfa_valid, ip_trusted)
        granted = self.enforce(has_admin, mfa_valid, ip_trusted)
        return {
            "raw_decision": raw_decision,
            "access_granted": granted,
            "requires_step_up": (raw_decision is XoX.UNKNOWN),
        }


def main():
    print("=== XoXLang Example: IAM Access Control ===")
    iam = IAMController()

    # Scenario 1: Admin user with valid MFA -> Definitive ALLOW
    s1 = iam.check(XoX.TRUE, XoX.TRUE, XoX.UNKNOWN)
    print(f"\nScenario 1 (Admin=True, MFA=True, IP=Unknown):")
    print(f"  Raw: {s1['raw_decision']}, Granted: {s1['access_granted']}, StepUp: {s1['requires_step_up']}")
    assert s1["raw_decision"] is XoX.TRUE
    assert s1["access_granted"] is True
    assert s1["requires_step_up"] is False

    # Scenario 2: Non-admin user -> Definitive DENY (even if MFA/IP unknown)
    s2 = iam.check(XoX.FALSE, XoX.UNKNOWN, XoX.UNKNOWN)
    print(f"\nScenario 2 (Admin=False, MFA=Unknown, IP=Unknown):")
    print(f"  Raw: {s2['raw_decision']}, Granted: {s2['access_granted']}, StepUp: {s2['requires_step_up']}")
    assert s2["raw_decision"] is XoX.FALSE
    assert s2["access_granted"] is False
    assert s2["requires_step_up"] is False

    # Scenario 3: Admin user with indeterminate MFA and IP -> STEP-UP REQUIRED (xen branch)
    s3 = iam.check(XoX.TRUE, XoX.UNKNOWN, XoX.UNKNOWN)
    print(f"\nScenario 3 (Admin=True, MFA=Unknown, IP=Unknown):")
    print(f"  Raw: {s3['raw_decision']}, Granted: {s3['access_granted']}, StepUp: {s3['requires_step_up']}")
    assert s3["raw_decision"] is XoX.UNKNOWN
    assert s3["access_granted"] is False
    assert s3["requires_step_up"] is True

    print("\nAll IAM Access Control scenarios executed successfully!")


if __name__ == "__main__":
    main()
