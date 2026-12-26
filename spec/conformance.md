# Conformance
The reference is `sf_smartfallback` (Python). A port conforms if it reproduces: eligibility outcomes, corroboration (>=2 trusted sources), hysteresis (dwell/cooldown), cascading failover order, fail-closed on refusal, and a verifiable hash-chained audit. Run `python -m pytest tests/` as the vector set. Ports (node/go/java/rust/…) are a documented follow-up, not yet shipped.
