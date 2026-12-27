# Language ports — conformance

`sf-smartfallback` is written in Python, but the fleet it orchestrates is polyglot. Two surfaces
must be identical across languages or the failover system is unsafe:

1. **Eligibility** — `eligibility.eligible(candidate, primary, policy)`. If a Go agent judges a
   fallback eligible that the Python reference would reject (weaker consent, not attested, wrong
   region), it routes traffic to a target the policy forbids. The decision and its **reason** must
   match exactly.
2. **Signed hash-chained audit** — `audit.AuditLog`. Every failover decision is written to a
   tamper-evident ledger: `sig = HMAC-SHA256(secret, canonical_body)` and
   `hash = SHA-256(prev_hash + sig)`, chained from a 64-zero genesis. An auditor in any language
   must recompute byte-identical signatures and chain hashes, or a ledger written by one agent
   can't be verified by another.

## How it works

`gen_vectors.py` runs the **reference Python implementation** and writes `conformance/vectors.tsv`
(tab-separated — no port needs a JSON parser) plus `conformance/vectors.json`.

- `ELIGIBLE  cand_present cand_attested cand_consent cand_region  prim_present prim_consent prim_region  region_locked  =>  ok  reason`
- `AUDIT     secret_hex  canonical_body  =>  sig  hash`  — rows in order; each port chains `prev`
  from genesis through each row's `hash`, reproducing both the HMAC and the chain.

The canonical body is emitted by the reference (`json.dumps(sort_keys=True, separators=(",",":"))`);
the ports consume it and reproduce the **crypto + chaining**, which is the cross-language risk. The
canonicalization itself is fixed by the reference and documented in `spec/conformance.md`.

## Run

```bash
./run.sh
```

Verified byte/bit-exact (12/12 vectors each): **node, go, java, php, ruby**.
