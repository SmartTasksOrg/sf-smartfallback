# Governed battle — final record (sf-smartfallback)

**Composer/judge:** the composer (this session) as inference, test-runner, and validator. **Mode:** deterministic
the composer-composed battle — *not* the private governed stack (sprintcouncil/SmartForge/gravitywell/atlasforge
are absent here, and no model backend is wired). **Every decision below was gated by the real pytest harness
and the real `iaiso-layer0-governor`, not by assertion.** Machine-readable, hash-chained copy: `BATTLE_LEDGER.json`
(`verify: true`).

## Round 1 — hostile review (devil's advocate), four defects found and fixed

| Code | Defect | Fail-before (observed) | Fix | Test |
|---|---|---|---|---|
| SF-SEC-01 | Corroboration counted attacker-controllable `source` strings | one attacker with two fake source names forced a failover | trusted-source allowlist | `test_trusted_sources_block_source_spoofing` |
| SF-COR-02 | "Primary recovered" measured the *active route*, not the primary | failback could fire on the fallback's health | per-target health tracking | `test_failback_requires_primary_health_not_active_health` |
| SF-SEC-03 | No signal freshness | a stale reading could trigger failover | `policy.signal_max_age_s` drops aged signals | `test_stale_signals_are_dropped` |
| SF-FUN-04 | No cascading failover | a degraded fallback had no next hop | cascade to the next eligible target | `test_cascading_failover_to_next_fallback` |

## Round 2 — judge validation (regression gate)
- **pytest: 17/17 pass** (13 original + 4 hardening), including a 500-tick zero-ineligible-failover fuzz.
- **CLI selftest: ALL ENFORCED.**
- **Live governor integration: PASS, zero regressions** — authorizes when healthy (`layer0.grant`), refuses
  under host CPU pressure (`layer0.deny pressure:cpu`); the orchestrator fails closed and stays on primary.

## Enterprise-hardening gates run here
- **Performance:** 52k–67k policy-evaluations/sec on 2 vCPU (deterministic core) — `benchmarks/bench.py`.
- **Calibration:** `calibrate.py` derives trigger thresholds and dwell from baseline signal history (no guesses).
- **Signed audit:** every decision HMAC-signed + hash-chained; tamper detected (`test_audit_tamper_detected`).

## Verdict
**Hardened, governor-validated prototype.** This is *not* the private-stack sprint-battle certification — that
still requires the stack kits + a model backend for SprintCouncil-vs-SmartSavant, STAPP-applied changes with
gravitywell evidence and cost metering, plus real-systems and calibration-artifact gates on your infrastructure.
What this record certifies is: the four review defects are fixed and proven, the suite is green, and the
two-layer propose/authorize/fail-closed contract works live against the real governor.
