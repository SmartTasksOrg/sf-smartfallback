import os, random, sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sf_smartfallback import (Policy, Target, AllowedSet, Signal, Proposal, Orchestrator,
                              AllowEnforcer, DenyEnforcer, AuditLog, eligible)

SECRET = b"test-secret-key"

def make():
    targets = (
        Target("p",    consent_level=2, attested=True,  region="eu"),
        Target("f1",   consent_level=2, attested=True,  region="eu"),   # eligible
        Target("f_weak", consent_level=1, attested=True, region="eu"),  # weaker consent
        Target("f_unatt", consent_level=3, attested=False, region="eu"),# not attested
        Target("f_us", consent_level=2, attested=True,  region="us"),   # region violation
    )
    aset = AllowedSet("aset", "payments", targets)
    pol = Policy("pol", version=1, domain="payments", primary="p", fallbacks=("f1",),
                 allowed_set_id="aset", dwell_s=30.0, cooldown_s=120.0)
    return pol, aset

def orch(enforcer=None, pol=None, aset=None, audit=True):
    pol = pol or make()[0]; aset = aset or make()[1]
    a = AuditLog(SECRET) if audit else None
    return Orchestrator([pol], [aset], enforcer or AllowEnforcer(), a), a

def down(src, target=""):   # a firing (unhealthy) signal
    return Signal(src, "payments", "success_rate", 0.5, target=target)
def up(src, target=""):     # a healthy signal
    return Signal(src, "payments", "success_rate", 0.99, target=target)
def upp(src):               # primary-targeted healthy signal (for failback)
    return Signal(src, "payments", "success_rate", 0.99, target="p")


def test_policy_hash_stable_and_frozen():
    pol, _ = make()
    assert pol.hash == make()[0].hash and len(pol.hash) == 16
    with pytest.raises(Exception):
        pol.threshold = 0.1

def test_policy_rejects_primary_in_fallbacks():
    with pytest.raises(ValueError):
        Policy("x", 1, "d", "p", ("p",), "a")

def test_eligibility_rules():
    pol, aset = make()
    p = aset.by_id("p")
    assert eligible(aset.by_id("f1"), p, pol)[0] is True
    assert eligible(aset.by_id("f_weak"), p, pol)[1] == "weaker_consent"
    assert eligible(aset.by_id("f_unatt"), p, pol)[1] == "not_attested"
    assert eligible(aset.by_id("f_us"), p, pol)[1] == "region_violation"
    assert eligible(None, p, pol)[1] == "unknown_target"

def test_failover_on_corroborated_trigger():
    o, a = orch()
    res = o.step([down("smartfeed"), down("smartsim")], now=100.0)
    assert "failover" in res
    assert o.status()["pol"] == {"state": "fallback", "active": "f1"}
    assert o.metrics.failovers == 1
    assert "intent" in a.kinds() and "failover" in a.kinds()
    assert a.verify() is True

def test_single_source_does_not_fail_over():
    o, _ = orch()
    o.step([down("smartfeed")], now=100.0)   # only one source fires; corroboration required
    assert o.metrics.failovers == 0
    assert o.status()["pol"]["state"] == "primary"

def test_hysteresis_blocks_flap():
    o, _ = orch()
    o.step([down("smartfeed"), down("smartsim")], now=100.0)     # failover
    o.step([up("smartfeed"), up("smartsim")], now=105.0)         # within dwell -> no failback
    assert o.metrics.failbacks == 0
    assert o.status()["pol"]["active"] == "f1"

def test_idempotent_action():
    o, _ = orch()
    o.step([down("smartfeed"), down("smartsim")], now=100.0)     # active=f1
    pr = Proposal("pol", make()[0].hash, "payments", "p", "f1", "degraded_primary", "cid", "eu")
    assert o.act(pr, now=100.0) == "noop"                        # to == active
    assert o.metrics.failovers == 1

def test_failback_after_cooldown():
    o, _ = orch()
    o.step([down("smartfeed"), down("smartsim")], now=100.0)     # failover at 100
    o.step([upp("smartfeed"), upp("smartsim")], now=140.0)       # PRIMARY healthy_since=140, cooldown not met
    assert o.metrics.failbacks == 0
    r = o.step([upp("smartfeed"), upp("smartsim")], now=260.0)   # 260-140 >= 120 -> failback
    assert "failback" in r
    assert o.status()["pol"] == {"state": "primary", "active": "p"}

def test_no_eligible_fallback_blocks_failover():
    pol = Policy("pol", 1, "payments", "p", ("f_weak", "f_unatt", "f_us"), "aset")
    o, a = orch(pol=pol)
    o.step([down("smartfeed"), down("smartsim")], now=100.0)
    assert o.metrics.failovers == 0
    assert o.status()["pol"]["state"] == "primary"
    assert "failover_blocked" in a.kinds()

def test_direct_ineligible_proposal_is_blocked():
    o, _ = orch()
    bad = Proposal("pol", make()[0].hash, "payments", "p", "f_weak", "degraded_primary", "cid", "eu")
    assert o.act(bad, now=100.0) == "ineligible"
    assert o.metrics.ineligible_blocked == 1
    assert o.status()["pol"]["active"] == "p"

def test_fail_closed_on_denied_authorization():
    o, a = orch(enforcer=DenyEnforcer("pressure:cpu"))
    r = o.step([down("smartfeed"), down("smartsim")], now=100.0)
    assert r == ["denied"]
    assert o.metrics.failovers == 0 and o.metrics.denied == 1
    assert o.status()["pol"]["state"] == "primary"       # stays on failing primary, never an unauthorized target
    assert "denied" in a.kinds()

def test_audit_tamper_detected():
    o, a = orch()
    o.step([down("smartfeed"), down("smartsim")], now=100.0)
    assert a.verify() is True
    a.events[0]["data"]["to"] = "attacker"               # tamper
    assert a.verify() is False

def test_safety_invariant_fuzz():
    # ineligible targets come FIRST in policy order; they must NEVER become active.
    pol = Policy("pol", 1, "payments", "p", ("f_weak", "f_unatt", "f_us", "f1"), "aset",
                 dwell_s=0.0, cooldown_s=0.0)
    o, _ = orch(pol=pol)
    rng = random.Random(0); t = 0.0
    for _ in range(500):
        t += 1.0
        srcs = ["smartfeed", "smartsim"]
        sigs = [Signal(s, "payments", "success_rate", rng.choice([0.4, 0.99])) for s in srcs]
        o.step(sigs, now=t)
        assert o.status()["pol"]["active"] in ("p", "f1")   # never an ineligible target
    assert o.metrics.ineligible_blocked == 0                # never even proposed one


# ---- Round-1 hardening: fail-before/pass-after for the four defects ----

def test_trusted_sources_block_source_spoofing():
    # one attacker emitting two fake source names must NOT reach corroboration
    o, _ = orch()
    o.orchestrator_trusted = None
    o = Orchestrator([make()[0]], [make()[1]], AllowEnforcer(), AuditLog(SECRET),
                     trusted_sources={"smartfeed", "smartsim"})
    o.step([Signal("attacker-1", "payments", "success_rate", 0.1),
            Signal("attacker-2", "payments", "success_rate", 0.1)], now=100.0)
    assert o.metrics.failovers == 0 and o.status()["pol"]["state"] == "primary"
    # the two REAL trusted sources still trigger it
    o.step([down("smartfeed"), down("smartsim")], now=200.0)
    assert o.metrics.failovers == 1

def test_stale_signals_are_dropped():
    pol = Policy("pol", 1, "payments", "p", ("f1",), "aset", signal_max_age_s=10.0)
    o, _ = orch(pol=pol)
    o.step([down("smartfeed", ), down("smartsim")], now=100.0)   # ts=0 -> not aged, would fire...
    # resend as genuinely stale (ts far in the past) and confirm they are ignored
    o2, _ = orch(pol=pol)
    stale = [Signal("smartfeed", "payments", "success_rate", 0.4, ts=50.0),
             Signal("smartsim", "payments", "success_rate", 0.4, ts=50.0)]
    o2.step(stale, now=100.0)                                    # age 50 > 10 -> dropped
    assert o2.metrics.failovers == 0 and o2.metrics.stale_dropped >= 2

def test_cascading_failover_to_next_fallback():
    pol = Policy("pol", 1, "payments", "p", ("f1", "f_us"), "aset", region_locked=False,
                 dwell_s=0.0, cooldown_s=0.0)   # f_us eligible once region lock is off
    o, _ = orch(pol=pol)
    o.step([down("smartfeed"), down("smartsim")], now=100.0)     # p degraded -> failover to f1
    assert o.status()["pol"]["active"] == "f1"
    # now f1 (the active route) degrades -> cascade to f_us
    o.step([down("smartfeed", "f1"), down("smartsim", "f1")], now=101.0)
    assert o.status()["pol"]["active"] == "f_us" and o.metrics.cascades == 1

def test_failback_requires_primary_health_not_active_health():
    o, _ = orch()
    o.step([down("smartfeed"), down("smartsim")], now=100.0)     # on f1
    # healthy signals about the ACTIVE route (f1) must NOT cause a failback
    o.step([up("smartfeed", "f1"), up("smartsim", "f1")], now=300.0)
    assert o.metrics.failbacks == 0 and o.status()["pol"]["active"] == "f1"
