"""Energy integration and per-work-unit attribution.

E = integral P(t) dt, trapezoidal over (monotonic time, mW) samples clipped to
the measurement window. Collector health is reported alongside, so a run with
gaps is flagged rather than silently under-counting energy.
"""
from __future__ import annotations


def integrate_joules(samples: list[tuple[float, float]], t0: float, t1: float) -> float:
    """samples: (t_seconds, power_mW) sorted by t. Linear interpolation at the window edges."""
    pts = [(t, p) for t, p in samples if p is not None]
    if len(pts) < 2 or t1 <= t0:
        return 0.0

    def interp(t):
        for (ta, pa), (tb, pb) in zip(pts, pts[1:]):
            if ta <= t <= tb:
                return pa + (pb - pa) * (t - ta) / (tb - ta) if tb > ta else pa
        return pts[0][1] if t < pts[0][0] else pts[-1][1]

    inner = [(t, p) for t, p in pts if t0 < t < t1]
    seq = [(t0, interp(t0))] + inner + [(t1, interp(t1))]
    mj = sum((tb - ta) * (pa + pb) / 2 for (ta, pa), (tb, pb) in zip(seq, seq[1:]))
    return mj / 1000.0


def collector_health(sample_times: list[float], t0: float, t1: float, interval_s: float) -> dict:
    inside = sorted(t for t in sample_times if t0 <= t <= t1)
    expected = max(1, int((t1 - t0) / interval_s))
    gaps = [b - a for a, b in zip(inside, inside[1:])]
    max_gap = max(gaps) if gaps else (t1 - t0)
    return {"samples": len(inside), "expected": expected, "coverage": len(inside) / expected,
            "max_gap_s": max_gap, "ok": len(inside) / expected >= 0.9 and max_gap <= 3 * interval_s}


def efficiency(joules: float, duration_s: float, successes: int, compliant: int, tokens: int) -> dict:
    return {
        "energy_j": joules,
        "avg_power_w": joules / duration_s if duration_s else None,
        "j_per_successful_request": joules / successes if successes else None,
        "j_per_sla_compliant_request": joules / compliant if compliant else None,
        "j_per_generated_token": joules / tokens if tokens else None,
        "compliant_requests_per_joule": compliant / joules if joules else None,
    }


def cluster_summary(samples, t0: float, t1: float) -> dict:
    """Mean frequency and activity per CPU cluster over the load window. Used to test whether
    latency changes with load are explained by the SoC's clock/core behaviour."""
    acc: dict[str, dict[str, list[float]]] = {}
    for x in samples:
        if not (t0 <= x.mono_s <= t1):
            continue
        for name, v in (x.clusters or {}).items():
            a = acc.setdefault(name, {"mhz": [], "active": []})
            for k in ("mhz", "active"):
                if v.get(k) is not None:
                    a[k].append(v[k])
    return {n: {"mean_mhz": (sum(a["mhz"]) / len(a["mhz"])) if a["mhz"] else None,
                "mean_active": (sum(a["active"]) / len(a["active"])) if a["active"] else None,
                "samples": max(len(a["mhz"]), len(a["active"]))} for n, a in sorted(acc.items())}
