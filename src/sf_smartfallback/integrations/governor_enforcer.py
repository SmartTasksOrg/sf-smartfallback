"""GovernorEnforcer - defers failover authorization to the IAIso Layer 0 governor.

The orchestrator PROPOSES a failover; this enforcer asks the governor to grant a governed capability for the
target domain. If the governor grants it, the failover is authorized; if the governor refuses (fail-closed
under pressure, budget, consent or attestation), the failover is refused and the orchestrator honours that -
it never routes to an unauthorized target. Decoupled by duck-typing: pass any object exposing
request_environment(principal, domain) -> lease (raises on refusal) and release(env_id).
"""
from __future__ import annotations

from ..adapters import Enforcer, Proposal


class GovernorEnforcer(Enforcer):
    name = "iaiso-governor"

    def __init__(self, governor, principal_prefix="sf-fallback"):
        self.g = governor
        self.prefix = principal_prefix
        self.leases = {}  # policy_id -> lease (the governed capability backing the active target)

    def authorize(self, proposal: Proposal):
        try:
            lease = self.g.request_environment(f"{self.prefix}:{proposal.policy_id}", proposal.domain)
        except Exception as e:                      # Denied or any governor refusal => fail-closed
            return False, f"governor:{type(e).__name__}:{e}"
        self._pending = (proposal.policy_id, lease)
        return True, "governor_authorized"

    def apply(self, proposal: Proposal):
        pid, lease = getattr(self, "_pending", (None, None))
        if pid == proposal.policy_id and lease is not None:
            old = self.leases.pop(pid, None)
            if old is not None:
                self._release(old)
            self.leases[pid] = lease
        self._pending = (None, None)

    def revert(self, policy_id: str, to: str, correlation_id: str):
        lease = self.leases.pop(policy_id, None)
        if lease is not None:
            self._release(lease)

    def _release(self, lease):
        try:
            env_id = getattr(lease, "env_id", None) or (lease.get("env_id") if isinstance(lease, dict) else None)
            if env_id is not None:
                self.g.release(env_id)
        except Exception:
            pass
