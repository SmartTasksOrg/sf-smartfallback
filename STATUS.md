# STATUS — honest build state

**What this is:** a working, tested **prototype** of sf-smartfallback, built in a sandbox from the
sf-smartsavant design-council draft, and verified against the real IAIso Layer 0 governor.

**Verified here (reproducible):**
- `python -m pytest tests/` — 13/13 pass (failover, corroboration, hysteresis, idempotency, eligibility
  deny, fail-closed, audit integrity, and a 500-tick zero-ineligible-failover fuzz).
- `python -m sf_smartfallback selftest` — ALL ENFORCED.
- `python integration_demo.py` — live against `iaiso-layer0-governor`: authorizes a failover when healthy
  (`layer0.grant`), refuses it under CPU pressure (`layer0.deny pressure:cpu`), orchestrator fails closed.
- `python -m build --wheel` — builds clean.

**What this is NOT (and what it would take):**
- It has **not** been through the governed sprint-battle. That requires the private stack
  (sprintcouncil, SmartForge/smart_dev, gravitywell, atlasforge, smartgate, smartllmcost, the LLM router)
  and a model backend — none of which are installed in this sandbox. The skill forbids stubbing them.
- The sf-smartsavant council draft it was built from is audit-flagged `not build-ready` (AUDIT-SYNTHETIC:
  composed by one model, not your live multi-model council).
- No real-systems test, no calibration artifact, no security review, no load test.

**To make it enterprise-ready / certified:** attach the stack kits + a model backend and run the governed
sprint-battle (SprintCouncil vs SmartSavant, STAPP-applied changes, hash-chained evidence, cost metering),
then the real-systems and calibration gates. This prototype is the clean starting point for that, not a
substitute for it.
