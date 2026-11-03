# XoXLang Practical Examples & Real-World Patterns

This directory contains standalone, executable Python examples demonstrating real-world applications of XoXLang's tri-valued Strong Kleene logic ($K_3$), mandatory `xen:` branching, explicit collapse (`unwrap_or`), and SAFE layer operational governance.

---

## Example Catalog

### 1. IAM Access Control Under Uncertainty (`iam_access_control.py`)
- **Problem**: Evaluating fine-grained RBAC/ABAC authorization when identity signals (such as MFA validity or IP reputation) are indeterminate or delayed.
- **XoXLang Solution**: Strong Kleene $K_3$ evaluation isolates unknown attributes without false negatives or security leaks; the `xen:` branch deterministically demands step-up authentication while defaulting to fail-closed denial.
- **Run**:
  ```bash
  python3 examples/iam_access_control.py
  ```

### 2. Microservice Circuit Breaker (`circuit_breaker.py`)
- **Problem**: Telemetry timeouts and partial observability in distributed systems cause classic binary circuit breakers to either flap or trip prematurely.
- **XoXLang Solution**: Health checks that time out evaluate to `Unknown`. A deterministic `if-xen-else` router dispatches healthy traffic to the primary cluster, trips on definitive failure, and redirects to a read-only degraded cache mode during `xen` uncertainty.
- **Run**:
  ```bash
  python3 examples/circuit_breaker.py
  ```

### 3. Financial Risk Gate & 2D Orthogonality (`financial_risk_gate.py`)
- **Problem**: High-value transactions cannot execute on "Unknown" compliance checks, but coercing Unknown to False drops valid transactions, while coercing to True violates AML regulations.
- **XoXLang Solution**: Demonstrates 2D Orthogonality: the epistemic truth remains honestly `UNKNOWN` (no truth fabrication), while the operational dimension holds the payment in a queue until authorized via an explicit SAFE `ResolutionToken` or human officer approval.
- **Run**:
  ```bash
  python3 examples/financial_risk_gate.py
  ```

---

## Verification & Automated Tests

All examples are tested automatically in the repository's test suite via `tests/test_examples.py`:
```bash
python3 -m unittest tests/test_examples.py
```
