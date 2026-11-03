#!/usr/bin/env python3
"""
Example: Microservice Circuit Breaker Under Partial Observability
================================================================
This example demonstrates a resilient circuit breaker and request router
operating under network partitions, timeouts, and incomplete telemetry.

In distributed microservices:
- A service whose health checks time out is NOT definitively dead, but also NOT healthy.
- Treating a timed-out check as False trips circuit breakers unnecessarily.
- Treating a timed-out check as True sends production traffic to failing nodes.
- XoXLang evaluates the health status as 'Unknown' and routes to a safe 'xen' degraded mode.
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


CIRCUIT_BREAKER_XOX = """
# Compute cluster health: All three indicators must hold for healthy state
fn compute_cluster_health(latency_ok: XoX, error_rate_low: XoX, canary_healthy: XoX) -> XoX:
    return latency_ok AND error_rate_low AND canary_healthy

# Route traffic:
#   Primary cluster allowed ONLY if definitively True
#   Trip circuit breaker if definitively False
#   Safe degraded replica if indeterminate (xen)
fn route_to_primary(latency_ok: XoX, error_rate_low: XoX, canary_healthy: XoX) -> Bool:
    health: XoX = latency_ok AND error_rate_low AND canary_healthy
    if health:
        return True
    xen:
        # Indeterminate health: do not route to primary; fail-safe
        return xox(False).unwrap_or(False)
    else:
        # Known unhealthy: trip breaker
        return False

fn allow_degraded_replica(latency_ok: XoX, error_rate_low: XoX, canary_healthy: XoX) -> Bool:
    health: XoX = latency_ok AND error_rate_low AND canary_healthy
    if health:
        return False
    xen:
        # In degraded/unknown state, allow read-only cache/replica
        return xox(True).unwrap_or(True)
    else:
        # Hard outage: reject all traffic
        return False
"""


class CircuitBreaker:
    def __init__(self):
        py_code = compile_source(CIRCUIT_BREAKER_XOX)
        self.scope = {}
        exec(py_code, self.scope)
        self.health_fn = self.scope[map_identifier("compute_cluster_health")]
        self.primary_fn = self.scope[map_identifier("route_to_primary")]
        self.degraded_fn = self.scope[map_identifier("allow_degraded_replica")]

    def evaluate(self, latency_ok: XoX, error_rate_low: XoX, canary_healthy: XoX) -> dict:
        health = self.health_fn(latency_ok, error_rate_low, canary_healthy)
        to_primary = self.primary_fn(latency_ok, error_rate_low, canary_healthy)
        to_degraded = self.degraded_fn(latency_ok, error_rate_low, canary_healthy)

        if to_primary:
            routing = "PRIMARY_CLUSTER"
        elif to_degraded:
            routing = "DEGRADED_CACHE_REPLICA"
        else:
            routing = "CIRCUIT_TRIPPED_REJECT"

        return {
            "health": health,
            "routing": routing,
            "to_primary": to_primary,
            "to_degraded": to_degraded,
        }


def main():
    print("=== XoXLang Example: Circuit Breaker ===")
    cb = CircuitBreaker()

    # Case 1: All metrics optimal -> Primary cluster
    c1 = cb.evaluate(XoX.TRUE, XoX.TRUE, XoX.TRUE)
    print("\nCase 1 (All metrics OK):")
    print(f"  Health: {c1['health']}, Route: {c1['routing']}")
    assert c1["health"] is XoX.TRUE
    assert c1["routing"] == "PRIMARY_CLUSTER"

    # Case 2: High error rate confirmed -> Circuit tripped immediately
    c2 = cb.evaluate(XoX.TRUE, XoX.FALSE, XoX.UNKNOWN)
    print("\nCase 2 (Error rate confirmed high, Canary unknown):")
    print(f"  Health: {c2['health']}, Route: {c2['routing']}")
    assert c2["health"] is XoX.FALSE
    assert c2["routing"] == "CIRCUIT_TRIPPED_REJECT"

    # Case 3: Canary times out (Unknown), other metrics OK -> Degraded cache mode (xen branch)
    c3 = cb.evaluate(XoX.TRUE, XoX.TRUE, XoX.UNKNOWN)
    print("\nCase 3 (Canary timed out/Unknown, latency & errors OK):")
    print(f"  Health: {c3['health']}, Route: {c3['routing']}")
    assert c3["health"] is XoX.UNKNOWN
    assert c3["routing"] == "DEGRADED_CACHE_REPLICA"

    print("\nAll Circuit Breaker scenarios executed successfully!")


if __name__ == "__main__":
    main()
