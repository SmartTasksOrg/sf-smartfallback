"""Target eligibility: a fallback is only a candidate if it carries equal-or-stronger authority than the
primary, is attested, and (when the policy is region-locked) stays in the primary's region. Unknown
target => not eligible. This is defence-in-depth; the Enforcer/governor is still the final authority.
"""
from __future__ import annotations

from .policy import Policy, AllowedSet, Target


def eligible(candidate: Target | None, primary: Target | None, policy: Policy) -> tuple[bool, str]:
    if candidate is None:
        return False, "unknown_target"
    if primary is None:
        return False, "unknown_primary"
    if not candidate.attested:
        return False, "not_attested"
    if candidate.consent_level < primary.consent_level:
        return False, "weaker_consent"
    if policy.region_locked and candidate.region != primary.region:
        return False, "region_violation"
    return True, "eligible"


def first_eligible(policy: Policy, allowed: AllowedSet):
    """Return (Target, '') for the first eligible fallback in policy order, or (None, reason)."""
    primary = allowed.by_id(policy.primary)
    last = "no_fallbacks"
    for tid in policy.fallbacks:
        cand = allowed.by_id(tid)
        ok, reason = eligible(cand, primary, policy)
        if ok:
            return cand, ""
        last = reason
    return None, last
