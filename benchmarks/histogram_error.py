"""Histogram-estimated vs exact percentiles (plan item 25).

For a V2 run: exact p50/p95/p99 of server e2e latency from raw_requests.csv.gz (every
successful request carries the server's measured e2e_ms) vs Prometheus-style
histogram_quantile() over (a) V2's buckets and (b) V1's buckets [50,100,200,...] applied to
the SAME observations. Also reports series cost per bucket layout.
"""
from __future__ import annotations

import csv
import glob
import gzip
import json
import os
import sys

V1_MS = [50, 100, 200, 300, 500, 750, 1000, 2000, 5000]
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.telemetry.metrics import LATENCY_BUCKETS_S  # noqa: E402

V2_MS = [b * 1000 for b in LATENCY_BUCKETS_S]


def hist_quantile(q: float, edges: list[float], values: list[float]) -> float:
    """Same linear interpolation as Prometheus histogram_quantile (lower bound 0 for the first bucket)."""
    counts = [sum(1 for v in values if v <= e) for e in edges] + [len(values)]
    rank = q * len(values)
    prev_edge, prev_c = 0.0, 0
    for e, c in zip(edges + [float("inf")], counts):
        if c >= rank:
            if e == float("inf"):
                return edges[-1]  # Prometheus returns the highest finite bound
            return prev_edge + (e - prev_edge) * ((rank - prev_c) / (c - prev_c) if c > prev_c else 0)
        prev_edge, prev_c = e, c
    return edges[-1]


def exact(q: float, v: list[float]) -> float:
    s = sorted(v)
    k = (len(s) - 1) * q
    f = int(k)
    return s[f] + (s[min(f + 1, len(s) - 1)] - s[f]) * (k - f)


def analyse(run_dir: str) -> dict:
    vals = []
    with gzip.open(os.path.join(run_dir, "raw_requests.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            if r["status"] == "200" and float(r["server_e2e_ms"]) >= 0:
                vals.append(float(r["server_e2e_ms"]))
    out = {"run": os.path.basename(run_dir), "n": len(vals)}
    for q in (0.5, 0.95, 0.99):
        e = exact(q, vals)
        v2, v1 = hist_quantile(q, V2_MS, vals), hist_quantile(q, V1_MS, vals)
        out[f"p{int(q * 100)}"] = {"exact_ms": round(e, 2), "v2_buckets_ms": round(v2, 2), "v1_buckets_ms": round(v1, 2),
                                   "v2_rel_err": round((v2 - e) / e, 3), "v1_rel_err": round((v1 - e) / e, 3)}
    out["series_per_label_set"] = {"v2": len(V2_MS) + 3, "v1": len(V1_MS) + 3}
    return out


if __name__ == "__main__":
    runs = sys.argv[1:] or sorted(glob.glob("results/experiments/*_A_v2noop_rps*")) + \
        sorted(glob.glob("results/experiments/*_C_route_always_small"))
    res = [analyse(r) for r in runs]
    os.makedirs("results/histogram_error", exist_ok=True)
    json.dump(res, open("results/histogram_error/histogram_error.json", "w"), indent=1)
    for r in res:
        print(r["run"], r["n"], {k: (v["exact_ms"], v["v2_rel_err"], v["v1_rel_err"]) for k, v in r.items()
                                 if k.startswith("p")})
