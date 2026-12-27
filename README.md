# sf-smartfallback — policy-driven failover that won't fail over to an unvetted target

**Choose a fallback only if it meets your consent, attestation and region rules — enforced from outside the workload.**

```
pip install sf-smartfallback        # one command · imports out of the box
```

Keywords: failover orchestration · safe fallback · region-locked failover · attested target · consent-gated failover · disaster recovery policy · resilient routing.

🏛 **Maps to:** NIST CP/SC · ISO 27001 A.5.23 · EU AI Act Art.15 — supporting technical controls + audit evidence, **not** a compliance product (see COMPLIANCE-CROSSWALK.md; not legal advice).

---

## 🔎 Symptoms you may be seeing

- Under failure you **failed over to an unvetted or wrong-region target**.
- Failover ignores **data residency / attestation / consent** requirements.
- The fallback decision lives **inside the workload**, which can bypass it.
- You can't **audit why a given fallback was chosen**.

## 👥 Who this is for

Platform/SRE teams whose failover must respect residency, attestation and consent — not just pick the next host.

## ⚠️  The problem

Failover under pressure is exactly when corners get cut. A fallback that isn't attested, is out of region, or lacks consent is worse than the outage — and the choice must be enforced from outside the thing that's failing.

## 🔥  The risk

| if this happens … | area | unchecked |
|---|---|:--:|
| unattested fallback | provenance | ✕ trusted |
| out-of-region failover | data residency | ✕ violated |
| under-consented target | authorization | ✕ over-reach |

## ✅  The solution

```python
from sf_smartfallback import eligible, Target, Policy
eligible(Target(id="backup-eu", consent_level=2, attested=True,  region="eu"), primary, policy)  # (True, 'eligible')
eligible(Target(id="backup-us", consent_level=0, attested=False, region="us"), primary, policy)  # (False, 'not_attested')
```

## 🔌  Snaps into your stack

| you have | the one line |
|---|---|
| a candidate + primary | `eligible(candidate, primary, policy)` → (ok, reason) |
| ordered fallbacks | `first_eligible(policy, allowed)` |
| full orchestration | `Orchestrator(policies, allowed_sets, enforcer=…)` |

## ▶  Reproduce *your* symptom in 60 seconds

```
python -m pytest tests/test_symptoms.py -q
python tests/test_symptoms.py
```

## 🔬  Proof

```
 ✓ imports out of the box
 ✓ eligibility gates on attestation, region and consent
 ✓ symptom tests pass — an attested in-region target is eligible, an unattested one is refused
```

## 🧩 The rest of the stack — this is one control; the family is the moat

| the gap this package doesn't close alone | the sibling that does |
|---|---|
| attest the fallback target | **sf-smarthardwareguard** |
| consent / region check | **sf-consentsync** |
| the fleet pressure signal | **sf-smartfabric** |

Closure is a property of the **stack** (24 installable packages + `iaiso-layer0-governor`, the out-of-process Layer-0 enforcer) plus the infra you run (egress proxy, the hypervisor/KVM host) — not of any single package.

Part of the IAIso / Smart family. Apache-2.0.
