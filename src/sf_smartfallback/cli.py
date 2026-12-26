"""sf-smartfallback CLI: `python -m sf_smartfallback <selftest|demo|version>`.

selftest runs the enforcement checks in-process (no pytest, no network); demo runs one failover end-to-end.
"""
import sys

from ._version import __version__
from .policy import Policy, Target, AllowedSet
from .adapters import Signal, DenyEnforcer, AllowEnforcer
from .engine import Orchestrator
from .audit import AuditLog


def _fixture(enforcer=None):
    targets = (Target("primary", 2, True, "eu"), Target("fallback", 2, True, "eu"),
               Target("weak", 1, True, "eu"))
    aset = AllowedSet("set", "payments", targets)
    pol = Policy("pol", 1, "payments", "primary", ("weak", "fallback"), "set", dwell_s=0, cooldown_s=0)
    return Orchestrator([pol], [aset], enforcer or AllowEnforcer(), AuditLog(b"cli"))


def selftest():
    checks = []
    o = _fixture()
    o.step([Signal("smartfeed", "payments", "success_rate", 0.4),
            Signal("smartsim", "payments", "success_rate", 0.5)], 100.0)
    checks.append(("failover skips ineligible 'weak' and lands on 'fallback'",
                   o.status()["pol"]["active"] == "fallback"))
    checks.append(("audit chain verifies", o.audit.verify()))

    o2 = _fixture()
    o2.step([Signal("smartfeed", "payments", "success_rate", 0.4)], 100.0)  # one source only
    checks.append(("single-source signal does not fail over (corroboration)",
                   o2.metrics.failovers == 0))

    o3 = _fixture(DenyEnforcer("pressure:cpu"))
    o3.step([Signal("smartfeed", "payments", "success_rate", 0.4),
             Signal("smartsim", "payments", "success_rate", 0.5)], 100.0)
    checks.append(("fail-closed: a refused failover does not route to an unauthorized target",
                   o3.status()["pol"]["state"] == "primary" and o3.metrics.denied == 1))

    ok = all(v for _, v in checks)
    for name, v in checks:
        print(f"  {'PASS' if v else 'FAIL'}  {name}")
    print("ALL ENFORCED" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


def demo():
    o = _fixture()
    print("idea: policy-driven failover, enforced from outside the workload")
    r = o.step([Signal("smartfeed", "payments", "success_rate", 0.4),
                Signal("smartsim", "payments", "success_rate", 0.5)], 100.0)
    print("step:", r, "->", o.status())
    print("audit:", o.audit.kinds(), "verify:", o.audit.verify())
    return 0


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    cmd = argv[0] if argv else "selftest"
    if cmd == "version":
        print(f"sf-smartfallback {__version__}"); return 0
    if cmd == "demo":
        return demo()
    return selftest()


if __name__ == "__main__":
    sys.exit(main())
