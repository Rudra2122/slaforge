"""Sustained-performance / thermal investigation (plan item 36).

Input: a run directory produced with
    run_bench.py --duration 1800 --monitor 5 --power      (on the M3; powermetrics needs sudo)
Uses raw_requests.csv.gz (per-request), timeseries.csv (resources, backlog), power.json.

Per window (default 60 s): offered, completed, p95, SoC power, dominant thermal pressure,
outbox backlog, API RSS, generator dispatch lag.

Verdict rules — "thermal throttling" is a CLAIM that needs to beat the alternatives:
  degradation   = completed/s or p95 in the last windows worse than the first stable
                  windows by > threshold
  thermal       = thermal pressure rose above Nominal before/during the degradation
  alternatives  = backlog growth (persistence), RSS growth (leak), generator lag (client
                  bottleneck), offered-load change (workload), error-rate change (dependency)
  -> "consistent_with_thermal"   degradation AND thermal AND no alternative present
  -> "alternative_explanation"   degradation AND an alternative present (named)
  -> "inconclusive"              degradation but no thermal telemetry
  -> "no_degradation"
Even "consistent_with_thermal" is correlation; confirming it needs a controlled repeat
(e.g. pre-cooled vs pre-heated start, or a fan/clamshell change) — printed in the report.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
from collections import Counter, defaultdict

ORDER = {"Nominal": 0, "Fair": 1, "Serious": 2, "Critical": 3, "Trapping": 4}


def _p(vals, q):
    if not vals:
        return None
    v = sorted(vals)
    return v[min(len(v) - 1, int(q * (len(v) - 1)))]


def windows(run_dir: str, win_s: float = 60.0) -> list[dict]:
    reqs = defaultdict(lambda: {"offered": 0, "ok": 0, "err": 0, "lat": [], "lag": []})
    with gzip.open(os.path.join(run_dir, "raw_requests.csv.gz"), "rt") as f:
        for r in csv.DictReader(f):
            w = int(float(r["intended_s"]) // win_s)
            d = reqs[w]
            d["offered"] += 1
            d["lag"].append((float(r["sent_s"]) - float(r["intended_s"])) * 1000)
            if r["status"] == "200":
                d["ok"] += 1
                d["lat"].append((float(r["done_s"]) - float(r["intended_s"])) * 1000)
            elif r["status"] in ("500", "502", "503", "-1"):
                # dependency/server failures only; 504 deadline misses are a SYMPTOM of slowness
                # (thermal or otherwise) and must not count as a competing explanation
                d["err"] += 1
    ts = defaultdict(list)
    tp = os.path.join(run_dir, "timeseries.csv")
    if os.path.exists(tp):
        for r in csv.DictReader(open(tp)):
            ts[int(float(r["t_s"]) // win_s)].append(r)
    pw = defaultdict(list)
    pp = os.path.join(run_dir, "power.json")
    if os.path.exists(pp):
        for t, cpu, gpu, comb, therm in json.load(open(pp)).get("samples", []):
            if t >= 0:
                pw[int(t // win_s)].append((comb, therm))
    out = []
    for w in sorted(reqs):
        d = reqs[w]
        t_rows = ts.get(w, [])

        def tmean(k):
            v = [float(x[k]) for x in t_rows if x.get(k) not in (None, "")]
            return sum(v) / len(v) if v else None
        therm = Counter(x[1] for x in pw.get(w, []) if x[1])
        powers = [x[0] / 1000 for x in pw.get(w, []) if x[0] is not None]
        out.append({"window": w, "offered_rps": d["offered"] / win_s, "completed_rps": d["ok"] / win_s,
                    "error_rate": d["err"] / d["offered"] if d["offered"] else 0, "p95_ms": _p(d["lat"], .95),
                    "lag_p99_ms": _p(d["lag"], .99), "power_w": sum(powers) / len(powers) if powers else None,
                    "thermal": therm.most_common(1)[0][0] if therm else None,
                    "outbox_backlog": tmean("outbox_backlog"), "api_rss_mb": tmean("api_rss_mb")})
    return out


def verdict(ws: list[dict], threshold: float = 0.10) -> dict:
    full = [w for w in ws if w["offered_rps"] > 0][1:-1]  # drop ramp-up and partial last window
    if len(full) < 6:
        return {"verdict": "insufficient_windows", "windows": len(full)}
    k = max(2, len(full) // 5)
    early, late = full[:k], full[-k:]

    def m(rows, key):
        v = [r[key] for r in rows if r[key] is not None]
        return sum(v) / len(v) if v else None
    e_thr, l_thr = m(early, "completed_rps"), m(late, "completed_rps")
    e_p95, l_p95 = m(early, "p95_ms"), m(late, "p95_ms")
    thr_drop = (e_thr - l_thr) / e_thr if e_thr else 0
    p95_rise = (l_p95 - e_p95) / e_p95 if e_p95 else 0
    degraded = thr_drop > threshold or p95_rise > threshold
    alts = []
    if (m(late, "offered_rps") or 0) < (m(early, "offered_rps") or 0) * (1 - threshold):
        alts.append("offered load changed")
    if (m(late, "lag_p99_ms") or 0) > 50:
        alts.append("load generator fell behind (client bottleneck)")
    eb, lb = m(early, "outbox_backlog"), m(late, "outbox_backlog")
    if lb is not None and lb > max(100, 3 * (eb or 0)):
        alts.append("persistence backlog grew (DB/consumer bottleneck)")
    er, lr = m(early, "api_rss_mb"), m(late, "api_rss_mb")
    if er and lr and lr > er * 1.3:
        alts.append("API memory grew >30% (possible leak / GC pressure)")
    if (m(late, "error_rate") or 0) > (m(early, "error_rate") or 0) + 0.01:
        alts.append("error rate rose (dependency failure)")
    therm = [ORDER.get(w["thermal"], -1) for w in full if w["thermal"]]
    has_thermal = bool(therm)
    rose = has_thermal and max(ORDER.get(w["thermal"], -1) for w in late if w["thermal"]) > 0 \
        if any(w["thermal"] for w in late) else False
    if not degraded:
        v = "no_degradation"
    elif alts:
        v = "alternative_explanation"
    elif not has_thermal:
        v = "inconclusive"
    elif rose:
        v = "consistent_with_thermal"
    else:
        v = "degradation_without_thermal_pressure"
    return {"verdict": v, "throughput_drop": round(thr_drop, 4), "p95_rise": round(p95_rise, 4),
            "early_completed_rps": e_thr, "late_completed_rps": l_thr, "early_p95_ms": e_p95, "late_p95_ms": l_p95,
            "alternatives": alts, "thermal_telemetry": has_thermal, "thermal_rose": rose,
            "power_early_w": m(early, "power_w"), "power_late_w": m(late, "power_w"),
            "next_step": ("Confirm causally: repeat from a pre-heated vs pre-cooled start (same workload, seed); "
                          "throttling predicts the pre-heated run degrades earlier.") if v == "consistent_with_thermal" else ""}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--window", type=float, default=60)
    a = ap.parse_args()
    ws = windows(a.run_dir, a.window)
    v = verdict(ws)
    json.dump({"windows": ws, "verdict": v}, open(os.path.join(a.run_dir, "thermal_analysis.json"), "w"), indent=1)
    print(json.dumps(v, indent=1))


if __name__ == "__main__":
    main()
