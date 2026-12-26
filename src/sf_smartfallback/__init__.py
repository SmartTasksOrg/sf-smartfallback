"""sf-smartfallback - policy-driven failover orchestration, enforced from outside the workload.

SmartFeed/SmartSim signals -> Orchestrator (PROPOSE) -> Enforcer/IAIso governor (AUTHORIZE) -> signed audit.
Deterministic core; the orchestrator never overrides a refusal (fail-closed).
"""
from ._version import __version__
from .policy import Policy, Target, AllowedSet, load_policy, load_allowed_set
from .adapters import Signal, Proposal, Enforcer, AllowEnforcer, DenyEnforcer
from .eligibility import eligible, first_eligible
from .audit import AuditLog
from .engine import Orchestrator, PolicyState, Metrics

__all__ = ["__version__", "Policy", "Target", "AllowedSet", "load_policy", "load_allowed_set",
           "Signal", "Proposal", "Enforcer", "AllowEnforcer", "DenyEnforcer",
           "eligible", "first_eligible", "AuditLog", "Orchestrator", "PolicyState", "Metrics"]
