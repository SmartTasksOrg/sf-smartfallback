"""Immutable, hash-referenced failover policies and the target/allowed-set model.

A policy is data: a trigger (signal+metric crossing a threshold), an ordered list of fallback target ids,
dwell/cooldown for hysteresis, and the allowed-set it draws targets from. Policies are frozen and carry a
content hash so every audited action can reference exactly which policy produced it.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, asdict


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def content_hash(obj) -> str:
    return hashlib.sha256(_canon(obj).encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class Target:
    """A primary or fallback endpoint. consent_level = the authority tier it carries (higher = stronger)."""
    id: str
    consent_level: int
    attested: bool
    region: str

    def __post_init__(self):
        if not self.id or not isinstance(self.id, str):
            raise ValueError("target id must be a non-empty string")
        if not isinstance(self.consent_level, int) or self.consent_level < 0:
            raise ValueError("consent_level must be a non-negative integer")


@dataclass(frozen=True)
class AllowedSet:
    """A change-controlled registry of eligible targets for a data domain. Unknown target => deny."""
    id: str
    domain: str
    targets: tuple  # tuple[Target, ...]

    def by_id(self, tid: str):
        for t in self.targets:
            if t.id == tid:
                return t
        return None

    @property
    def hash(self) -> str:
        return content_hash({"id": self.id, "domain": self.domain,
                             "targets": [asdict(t) for t in self.targets]})


@dataclass(frozen=True)
class Policy:
    """A declarative failover policy. Frozen + hash-referenced."""
    id: str
    version: int
    domain: str
    primary: str                 # target id
    fallbacks: tuple             # ordered tuple[str] of target ids
    allowed_set_id: str
    metric: str = "success_rate" # e.g. success_rate | latency_p95_ms
    op: str = "lt"               # trigger fires when metric <op> threshold  (lt|gt)
    threshold: float = 0.95
    dwell_s: float = 30.0        # min time in a state before another action (anti-flap)
    cooldown_s: float = 120.0    # primary must be healthy this long before failback
    require_corroboration: bool = True  # a downgrade needs >=2 agreeing TRUSTED signals
    region_locked: bool = True   # fallbacks must match the primary's region
    signal_max_age_s: float = 0.0  # ignore signals older than this (0 = disabled)

    def __post_init__(self):
        if self.op not in ("lt", "gt"):
            raise ValueError("op must be 'lt' or 'gt'")
        if not self.fallbacks:
            raise ValueError("a policy needs at least one fallback")
        if self.primary in self.fallbacks:
            raise ValueError("primary must not appear in fallbacks")
        if self.dwell_s < 0 or self.cooldown_s < 0:
            raise ValueError("dwell_s and cooldown_s must be non-negative")

    def fired(self, value: float) -> bool:
        return value < self.threshold if self.op == "lt" else value > self.threshold

    @property
    def hash(self) -> str:
        d = asdict(self)
        d["fallbacks"] = list(self.fallbacks)
        return content_hash(d)


def load_policy(d: dict) -> Policy:
    d = dict(d)
    d["fallbacks"] = tuple(d["fallbacks"])
    return Policy(**d)


def load_allowed_set(d: dict) -> AllowedSet:
    return AllowedSet(id=d["id"], domain=d["domain"],
                      targets=tuple(Target(**t) for t in d["targets"]))
