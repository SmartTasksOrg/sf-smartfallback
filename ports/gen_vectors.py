#!/usr/bin/env python3
"""Generate cross-language conformance vectors from the REFERENCE Python implementation.

Two interop surfaces every port must reproduce byte/bit-exact:

  ELIGIBLE  the failover eligibility decision `eligibility.eligible(candidate, primary, policy)`.
            A polyglot fleet must agree on which fallback is a legal candidate and WHY, or one
            language admits a target another would reject.

  AUDIT     the signed, hash-chained ledger primitive in `audit.AuditLog`:
              sig  = HMAC-SHA256(secret, canonical_body).hex
              hash = SHA-256(prev_hash + sig).hex   (chained; genesis prev = 64 zeros)
            Any agent, in any language, writing or verifying the shared ledger must produce the
            identical signature and chain hash from the identical canonical bytes.

Output TAB-separated (vectors.tsv) so ports need no JSON parser, plus vectors.json for humans.
  ELIGIBLE  cand_present cand_attested cand_consent cand_region  prim_present prim_consent prim_region  region_locked  =>  ok  reason
  AUDIT     secret_hex  canon_body  =>  sig  hash      (rows in order; each hash chains on the previous)
"""
import hashlib
import hmac
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from sf_smartfallback.policy import Target, Policy, AllowedSet          # noqa: E402
from sf_smartfallback import eligibility as elig                        # noqa: E402
from sf_smartfallback.audit import AuditLog, _canon                     # noqa: E402

SECRET = bytes.fromhex("5f6b6579")  # "_key"

# ---- eligibility cases: hit every branch/reason ---------------------------------------
# (cand_present, cand_attested, cand_consent, cand_region, prim_present, prim_consent, prim_region, region_locked)
ELIG_CASES = [
    (True,  True,  2, "us", True,  2, "us", True),   # eligible
    (False, True,  2, "us", True,  2, "us", True),   # unknown_target
    (True,  True,  2, "us", False, 2, "us", True),   # unknown_primary
    (True,  False, 2, "us", True,  2, "us", True),   # not_attested
    (True,  True,  1, "us", True,  2, "us", True),   # weaker_consent
    (True,  True,  2, "eu", True,  2, "us", True),   # region_violation
    (True,  True,  2, "eu", True,  2, "us", False),  # region differs but not locked -> eligible
    (True,  True,  3, "us", True,  2, "us", True),   # stronger consent ok -> eligible
]


def run_eligibility():
    rows, js = [], []
    base_policy = dict(id="p", version=1, domain="pay", primary="PRI",
                       fallbacks=("CAND",), allowed_set_id="A")
    for (cp, ca, cc, cr, pp, pc, pr, locked) in ELIG_CASES:
        cand = Target("CAND", cc, ca, cr) if cp else None
        prim = Target("PRI", pc, True, pr) if pp else None
        pol = Policy(region_locked=locked, **base_policy)
        ok, reason = elig.eligible(cand, prim, pol)
        rows.append("\t".join(["ELIGIBLE", str(cp), str(ca), str(cc), cr,
                               str(pp), str(pc), pr, str(locked), "=>",
                               "1" if ok else "0", reason]))
        js.append(dict(cand_present=cp, cand_attested=ca, cand_consent=cc, cand_region=cr,
                       prim_present=pp, prim_consent=pc, prim_region=pr, region_locked=locked,
                       ok=ok, reason=reason))
    return rows, js


def run_audit():
    """Drive the real AuditLog, then expose each event's canonical body + sig + hash."""
    log = AuditLog(secret=SECRET)
    log.append("signal",   "corr-1", {"metric": "success_rate", "value": 0.80}, policy_hash="abc123", region="us", now=1000.0)
    log.append("decision", "corr-1", {"action": "failover", "to": "CAND"},       policy_hash="abc123", region="us", now=1000.5)
    log.append("enforce",  "corr-1", {"granted": True, "target": "CAND"},        policy_hash="abc123", region="us", now=1001.0)
    log.append("failback", "corr-2", {"to": "PRI", "healthy_s": 130.0},          policy_hash="abc123", region="us", now=1300.0)
    assert log.verify(), "reference ledger failed self-verify"

    rows, js = [], []
    for e in log.events:
        check = {k: e[k] for k in ("seq", "ts", "kind", "correlation_id",
                                   "policy_hash", "region", "data", "prev_hash")}
        canon = _canon(check)
        rows.append("\t".join(["AUDIT", SECRET.hex(), canon, "=>", e["sig"], e["hash"]]))
        js.append(dict(canon=canon, sig=e["sig"], hash=e["hash"]))
    return rows, js


def main():
    os.makedirs(os.path.join(HERE, "conformance"), exist_ok=True)
    er, ej = run_eligibility()
    ar, aj = run_audit()
    tsv = ["#SECRET\t" + SECRET.hex(), "#GENESIS_PREV\t" + "0" * 64] + er + ar
    with open(os.path.join(HERE, "conformance", "vectors.tsv"), "w") as f:
        f.write("\n".join(tsv) + "\n")
    with open(os.path.join(HERE, "conformance", "vectors.json"), "w") as f:
        json.dump({"secret_hex": SECRET.hex(), "genesis_prev": "0" * 64,
                   "eligible": ej, "audit": aj}, f, indent=2)
    print(f"wrote {len(ej)} eligibility + {len(aj)} audit vectors")


if __name__ == "__main__":
    main()
