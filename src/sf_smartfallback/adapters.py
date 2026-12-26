"""Adapter interfaces: signal-in (SmartFeed/SmartSim), action-out (the enforcer / governor), and the
eligibility predicate. The orchestrator PROPOSES; an Enforcer AUTHORIZES and APPLIES - never the reverse.

The core ships deterministic stub/replay enforcers for offline conformance. The real deployment supplies
a GovernorEnforcer (see integrations) that defers authorization to the IAIso Layer 0 governor.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Signal:
    """A reading from a signal source. source in {'smartfeed','smartsim',...}."""
    source: str
    domain: str
    metric: str
    value: float
    region: str = ""
    ts: float = 0.0
    target: str = ""   # which target this reading is about ("" = the policy's current active target)


@dataclass
class Proposal:
    """A proposed failover the enforcer must authorize before it takes effect."""
    policy_id: str
    policy_hash: str
    domain: str
    frm: str
    to: str
    reason_class: str
    correlation_id: str
    region: str = ""


class Enforcer:
    """Authority boundary. authorize() may REFUSE; the orchestrator never overrides a refusal."""
    name = "base"

    def authorize(self, proposal: Proposal) -> tuple[bool, str]:
        raise NotImplementedError

    def apply(self, proposal: Proposal) -> None:
        pass

    def revert(self, policy_id: str, to: str, correlation_id: str) -> None:
        pass


class AllowEnforcer(Enforcer):
    """Approves whatever the orchestrator already found eligible. For offline conformance only."""
    name = "allow"

    def authorize(self, proposal: Proposal):
        return True, "approved"


class DenyEnforcer(Enforcer):
    """Refuses everything - models a fail-closed authority under pressure."""
    name = "deny"

    def __init__(self, reason="fail_closed"):
        self.reason = reason

    def authorize(self, proposal: Proposal):
        return False, self.reason
