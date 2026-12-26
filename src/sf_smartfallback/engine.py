"""The orchestrator control loop: observe signals -> propose failover/failback -> enforcer authorizes ->
apply -> audit. Hardened (battle round 1):

  * corroboration counts only TRUSTED sources (spoofed source names can't manufacture agreement);
  * health is tracked PER TARGET, so 'primary recovered' checks the primary, not whatever route is active;
  * stale signals (older than policy.signal_max_age_s) are ignored;
  * CASCADING failover: if the active fallback also degrades, move to the next eligible fallback.

Hysteresis (dwell/cooldown) prevents flap; actions are idempotent; the orchestrator only PROPOSES and an
Enforcer authorizes - a refusal is honoured (fail-closed), never overridden.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from .policy import Policy, AllowedSet
from .adapters import Signal, Proposal, Enforcer, AllowEnforcer
from .eligibility import eligible, first_eligible
from .audit import AuditLog


@dataclass
class PolicyState:
    policy_id: str
    state: str = "primary"            # "primary" | "fallback"
    active: str = ""                  # current target id
    last_action_ts: float = -1e9
    primary_healthy_since: float | None = None
    active_degraded: bool = False
    last_value: float = 1.0


@dataclass
class Metrics:
    failovers: int = 0
    failbacks: int = 0
    cascades: int = 0
    denied: int = 0
    noops: int = 0
    ineligible_blocked: int = 0  # MUST stay 0: a failover to an ineligible target was prevented
    stale_dropped: int = 0


class Orchestrator:
    def __init__(self, policies, allowed_sets, enforcer: Enforcer | None = None,
                 audit: AuditLog | None = None, trusted_sources=None):
        self.policies = {p.id: p for p in policies}
        self.allowed = {a.id: a for a in allowed_sets}
        self.enforcer = enforcer or AllowEnforcer()
        self.audit = audit
        self.trusted = set(trusted_sources) if trusted_sources is not None else None
        self.metrics = Metrics()
        self.st = {p.id: PolicyState(policy_id=p.id, active=p.primary) for p in policies}

    def _trusted(self, source: str) -> bool:
        return True if self.trusted is None else source in self.trusted

    def _fresh(self, s: Signal, p: Policy, now: float) -> bool:
        if p.signal_max_age_s > 0 and s.ts > 0 and (now - s.ts) > p.signal_max_age_s:
            self.metrics.stale_dropped += 1
            return False
        return True

    def _order(self, p: Policy):
        return [p.primary, *p.fallbacks]

    # ---- observe: per-target health from trusted, fresh signals ----
    def observe(self, signals, now: float):
        for p in self.policies.values():
            s = self.st[p.id]
            sigs = [x for x in signals if x.domain == p.domain and x.metric == p.metric
                    and self._trusted(x.source) and self._fresh(x, p, now)]

            def resolve(x):
                return x.target or s.active

            active_fire = {x.source for x in sigs if resolve(x) == s.active and p.fired(x.value)}
            s.active_degraded = (len(active_fire) >= 2) if p.require_corroboration else (len(active_fire) >= 1)
            av = [x.value for x in sigs if resolve(x) == s.active]
            if av:
                s.last_value = min(av) if p.op == "lt" else max(av)

            prim = [x for x in sigs if resolve(x) == p.primary]
            prim_fired = any(p.fired(x.value) for x in prim)
            prim_healthy = bool(prim) and not prim_fired           # positive evidence required
            if prim_healthy:
                if s.primary_healthy_since is None:
                    s.primary_healthy_since = now
            else:
                s.primary_healthy_since = None

    # ---- propose: failback (preferred) or cascade/failover ----
    def propose(self, now: float):
        out = []
        for p in self.policies.values():
            s = self.st[p.id]
            allowed = self.allowed.get(p.allowed_set_id)
            if allowed is None or (now - s.last_action_ts) < p.dwell_s:
                continue
            cid = uuid.uuid4().hex[:12]
            # failback to primary takes priority once the PRIMARY itself is healthy for cooldown
            if s.state == "fallback" and s.primary_healthy_since is not None \
                    and (now - s.primary_healthy_since) >= p.cooldown_s:
                out.append(Proposal(p.id, p.hash, p.domain, s.active, p.primary,
                                    "primary_recovered", cid, allowed.by_id(p.primary).region
                                    if allowed.by_id(p.primary) else ""))
                continue
            # otherwise, if the ACTIVE target is degraded, move to the next eligible target
            if s.active_degraded:
                order = self._order(p)
                start = order.index(s.active) + 1 if s.active in order else 1
                primary_t = allowed.by_id(p.primary)
                chosen, reason = None, "no_eligible_target"
                for tid in order[start:]:
                    cand = allowed.by_id(tid)
                    ok, why = eligible(cand, primary_t, p)
                    if ok:
                        chosen = cand; break
                    reason = why
                if chosen is None:
                    if self.audit:
                        self.audit.append("failover_blocked", cid, {"policy": p.id, "reason": reason},
                                          p.hash, p.domain, now)
                    continue
                rc = "degraded_primary" if s.active == p.primary else "degraded_fallback"
                out.append(Proposal(p.id, p.hash, p.domain, s.active, chosen.id, rc, cid, chosen.region))
        return out

    # ---- act: write-ahead, authorize, apply, audit (idempotent, fail-closed) ----
    def act(self, proposal: Proposal, now: float):
        p = self.policies[proposal.policy_id]
        s = self.st[p.id]
        allowed = self.allowed[p.allowed_set_id]
        if proposal.to == s.active:
            self.metrics.noops += 1
            return "noop"
        if proposal.reason_class.startswith("degraded"):   # defence in depth
            ok, reason = eligible(allowed.by_id(proposal.to), allowed.by_id(p.primary), p)
            if not ok:
                self.metrics.ineligible_blocked += 1
                if self.audit:
                    self.audit.append("ineligible_blocked", proposal.correlation_id,
                                      {"to": proposal.to, "reason": reason}, p.hash, p.domain, now)
                return "ineligible"
        if self.audit:
            self.audit.append("intent", proposal.correlation_id,
                              {"from": proposal.frm, "to": proposal.to, "reason": proposal.reason_class},
                              p.hash, proposal.region, now)
        authorized, why = self.enforcer.authorize(proposal)
        if not authorized:
            self.metrics.denied += 1
            if self.audit:
                self.audit.append("denied", proposal.correlation_id, {"reason": why}, p.hash,
                                  proposal.region, now)
            return "denied"
        self.enforcer.apply(proposal)
        prev_state = s.state
        s.active = proposal.to
        s.last_action_ts = now
        if proposal.reason_class == "primary_recovered":
            s.state = "primary"; s.primary_healthy_since = None
            self.metrics.failbacks += 1
            kind = "failback"
        else:
            s.state = "fallback"
            if prev_state == "fallback":
                self.metrics.cascades += 1
                kind = "cascade"
            else:
                self.metrics.failovers += 1
                kind = "failover"
        if self.audit:
            self.audit.append(kind, proposal.correlation_id,
                              {"from": proposal.frm, "to": proposal.to}, p.hash, proposal.region, now)
        return kind

    def step(self, signals, now: float):
        self.observe(signals, now)
        return [self.act(pr, now) for pr in self.propose(now)]

    def status(self):
        return {pid: {"state": s.state, "active": s.active} for pid, s in self.st.items()}
