"""Does this match what you're seeing?  —  sf-smartfallback symptom reproduction.

    python -m pytest tests/test_symptoms.py -q
    python tests/test_symptoms.py

Uses the real public API on small example inputs you can edit to match your own case.
"""
import sf_smartfallback as fb

def _policy():
    return fb.Policy(id="p", version=1, domain="pay", primary="primary",
                     fallbacks=["backup-eu","backup-us"], allowed_set_id="a",
                     metric="err", op="gt", threshold=0.5, dwell_s=0, cooldown_s=0,
                     require_corroboration=False, region_locked=True, signal_max_age_s=60)

def check_symptom_unvetted_fallback_is_refused():
    """SYMPTOM: failover picked an unattested / wrong-region target."""
    primary = fb.Target(id="primary", consent_level=2, attested=True, region="eu")
    bad     = fb.Target(id="backup-us", consent_level=0, attested=False, region="us")
    ok, reason = fb.eligible(bad, primary, _policy())
    assert ok is False
    return ok, reason

def check_symptom_a_vetted_fallback_is_allowed():
    """SYMPTOM: safe failover is blocked too."""
    primary = fb.Target(id="primary", consent_level=2, attested=True, region="eu")
    good    = fb.Target(id="backup-eu", consent_level=2, attested=True, region="eu")
    ok, reason = fb.eligible(good, primary, _policy())
    assert ok is True
    return ok, reason


# --- pytest entry points (assertions live in the check_* functions above) ---
def test_symptom_unvetted_fallback_is_refused():
    check_symptom_unvetted_fallback_is_refused()
def test_symptom_a_vetted_fallback_is_allowed():
    check_symptom_a_vetted_fallback_is_allowed()


if __name__ == "__main__":
    print("=" * 72)
    print("sf-smartfallback — do these symptoms match yours?")
    print("=" * 72)
    ok, reason = check_symptom_unvetted_fallback_is_refused()
    print("\n[1] 'Failover picked an unattested / wrong-region target.'")
    print(f"    unattested US target -> ({ok}, {reason!r})  -> REFUSED")
    ok2, reason2 = check_symptom_a_vetted_fallback_is_allowed()
    print("\n[2] 'Safe failover is blocked too.'")
    print(f"    attested EU target -> ({ok2}, {reason2!r})  -> allowed")
    print("\nEdit the inputs above to match your own case and re-run.")
    print("ALL CHECKS PASSED - demonstrated on these example inputs.")
    print("(The control fired on these cases; engineering validity, not a field-efficacy claim.)")
