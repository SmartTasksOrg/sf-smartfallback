<!-- part of the Smart* family -->
# sf-smartfallback

**Policy-driven failover orchestration, enforced from outside the workload.**

SmartFeed / SmartSim signals → **Orchestrator (proposes)** → **IAIso Layer 0 governor (authorizes)** → signed audit.

sf-smartfallback turns outage/degradation signals into *governed* failover: it proposes rerouting to a
pre-approved fallback, and the IAIso governor decides whether that failover may happen. The orchestrator
only proposes; it never overrides a refusal, so under pressure the system **fails closed** instead of
routing to an unauthorized or weaker target. (Merges SmartSignal board ideas #4 Auto-Resilience and
#5 AutoFallback.)

## Guarantees (each is a test)
- **Propose / authorize split** — the governor is the authority; a refusal is honoured (fail-closed).
- **Eligibility** — a fallback must carry equal-or-stronger consent, be attested, and (if region-locked)
  stay in region. An ineligible target is never activated. *(validated by a 500-tick fuzz)*
- **Corroboration** — a downgrade needs ≥2 agreeing signal sources, so one forged signal can't force a weaker route.
- **Hysteresis** — dwell + cooldown prevent flap; actions are idempotent (no double-move).
- **Signed audit** — every intent/decision/action is HMAC-signed and hash-chained; tamper is detected.

## Quickstart
```bash
pip install sf-smartfallback
sf-smartfallback selftest      # ALL ENFORCED
sf-smartfallback demo
```

```python
from sf_smartfallback import Policy, Target, AllowedSet, Signal, Orchestrator, AuditLog, AllowEnforcer
aset = AllowedSet("set","payments",(Target("primary",2,True,"eu"), Target("fallback",2,True,"eu")))
pol  = Policy("pol",1,"payments","primary",("fallback",),"set")
o = Orchestrator([pol],[aset], AllowEnforcer(), AuditLog(b"key"))
o.step([Signal("smartfeed","payments","success_rate",0.4),
        Signal("smartsim","payments","success_rate",0.5)], now=100.0)
print(o.status())   # -> failed over to 'fallback', governed and audited
```

## Enforce with the IAIso governor
Install the companion [`iaiso-layer0-governor`](https://github.com/SmartTasksOrg/iaiso-layer0-governor) and
pass a `GovernorEnforcer` (see `integration_demo.py`): the governor authorizes each failover and refuses it
under host pressure/budget — the orchestrator then stays on the primary. Apache-2.0.
