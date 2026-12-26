"""LIVE integration: sf-smartfallback proposals authorized by the REAL iaiso-layer0-governor.

Case 1: governor under normal pressure -> authorizes the failover -> orchestrator applies it.
Case 2: governor under host CPU pressure (fail-closed) -> REFUSES -> orchestrator honours the refusal and
        stays on the (failing) primary; it never routes to an unauthorized target.
"""
import sys
sys.path.insert(0, "/home/the composer/gov_inspect/C/iaiso-governor")
sys.path.insert(0, "/home/the composer/sf-smartfallback-build/sf-smartfallback/src")

from governor.adapters import NullAdapter
from governor.policy import Limits
from governor.pressure import PressureReader
from governor.governor import Governor

from sf_smartfallback import Policy, Target, AllowedSet, Signal, Orchestrator, AuditLog
from sf_smartfallback.integrations.governor_enforcer import GovernorEnforcer


def scenario():
    targets = (Target("primary-eu", 2, True, "eu"), Target("fallback-eu", 2, True, "eu"))
    aset = AllowedSet("payments-set", "payments", targets)
    pol = Policy("payments-failover", 1, "payments", "primary-eu", ("fallback-eu",), "payments-set")
    sigs = [Signal("smartfeed", "payments", "success_rate", 0.4),
            Signal("smartsim", "payments", "success_rate", 0.5)]  # corroborated degradation
    return pol, aset, sigs


def run(label, pressure):
    pol, aset, sigs = scenario()
    gov = Governor(NullAdapter(), Limits(), PressureReader(simulated=pressure))
    orch = Orchestrator([pol], [aset], GovernorEnforcer(gov), AuditLog(b"demo-key"))
    result = orch.step(sigs, now=100.0)
    st = orch.status()["payments-failover"]
    print(f"\n[{label}]  host pressure = {pressure}")
    print(f"  governor decision  : {result}")
    print(f"  orchestrator state : {st}")
    print(f"  metrics            : failovers={orch.metrics.failovers} denied={orch.metrics.denied}")
    print(f"  audit kinds        : {orch.audit.kinds()}  verify={orch.audit.verify()}")
    return result, st


def main():
    print("=== sf-smartfallback  x  iaiso-layer0-governor  (live) ===")
    r1, s1 = run("CASE 1: governor healthy -> AUTHORIZES failover", {"cpu": 2.0, "memory": 2.0, "io": 2.0})
    r2, s2 = run("CASE 2: governor fail-closed (CPU pressure) -> REFUSES", {"cpu": 99.0, "memory": 2.0, "io": 2.0})

    ok = (r1 == ["failover"] and s1 == {"state": "fallback", "active": "fallback-eu"}
          and r2 == ["denied"] and s2 == {"state": "primary", "active": "primary-eu"})
    print("\nRESULT:", "PASS - governor authorizes when safe and the orchestrator fails closed when refused"
          if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
