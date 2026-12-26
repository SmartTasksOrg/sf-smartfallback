"""Derive policy thresholds from recorded signal history, so thresholds come from measured demand, not guesses.

Given a stream of healthy-baseline readings for a metric, suggest a trigger threshold at a chosen percentile
(below baseline for 'lt' metrics like success_rate, above for 'gt' metrics like latency), plus a dwell that
exceeds the observed noise period. Deterministic; no model.
"""
from __future__ import annotations

import statistics


def suggest_threshold(values, op="lt", pct=0.05, margin=0.5):
    """Return a trigger threshold. For op='lt', threshold = p<pct> of baseline minus a margin of stdev.
    For op='gt', threshold = p<1-pct> plus a margin of stdev."""
    if not values:
        raise ValueError("need at least one baseline value")
    xs = sorted(values)
    sd = statistics.pstdev(xs) if len(xs) > 1 else 0.0
    if op == "lt":
        q = xs[max(0, int(pct * (len(xs) - 1)))]
        return round(q - margin * sd, 6)
    q = xs[min(len(xs) - 1, int((1 - pct) * (len(xs) - 1)))]
    return round(q + margin * sd, 6)


def suggest_dwell(timestamps, floor_s=5.0):
    """Dwell should exceed the typical inter-sample gap so one noisy sample can't flap. Returns max(floor,
    2x median gap)."""
    ts = sorted(t for t in timestamps if t is not None)
    if len(ts) < 2:
        return floor_s
    gaps = [b - a for a, b in zip(ts, ts[1:]) if b > a]
    med = statistics.median(gaps) if gaps else 0.0
    return round(max(floor_s, 2 * med), 3)
