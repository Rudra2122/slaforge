"""Build docs/BENCHMARK_RESULTS.md tables from results/experiments/* artifacts only."""
from __future__ import annotations

import glob
import json
import os
import re
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def runs(root: str) -> list[dict]:
    out = []
    for d in sorted(glob.glob(os.path.join(root, "*"))):
        try:
            m = json.load(open(os.path.join(d, "manifest.json")))
            s = json.load(open(os.path.join(d, "load_summary.json")))
        except OSError:
            continue
        r = None
        if os.path.exists(os.path.join(d, "reconciliation.json")):
            r = json.load(open(os.path.join(d, "reconciliation.json")))
        pw = None
        if os.path.exists(os.path.join(d, "power.json")):
            pw = json.load(open(os.path.join(d, "power.json")))
        out.append({"dir": os.path.basename(d), "label": m["label"], "m": m, "s": s["summary"], "g": s["generator"], "r": r,
                    "p": pw})
    return out


def f(v, nd=1):
    if v is None:
        return "—"
    return f"{v:,.{nd}f}" if isinstance(v, float) else f"{v:,}"


def errs(s):
    e = s["errors"]
    if not e:
        return "—"
    return ", ".join(f"{k}×{v}" for k, v in sorted(e.items(), key=lambda kv: -kv[1])[:3])


def validity(r):
    v = "✅" if r["m"]["valid"] else "❌ " + "; ".join(r["m"]["invalid_reasons"])
    if r["m"].get("saturated"):
        v += " · saturated"
    return v


def table_a(rs, prefix="A_"):
    lines = ["| system | offered rps | success rps | success rate | p50 ms | p95 ms | p99 ms | 5xx | conn err | top errors | gen loop lag p99 | in-flight wait p99 | valid | recon |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = [r for r in rs if r["label"].startswith(prefix)]
    rows.sort(key=lambda r: (r["label"].split("_")[1], int(re.search(r"rps(\d+)", r["label"]).group(1))))
    for r in rows:
        a = r["s"]["ALL"]
        sysname = {"v1": "V1 (Redis-buffered)", "v2noop": "V2 noop", "v0recon": "V0 (reconstructed)"}[r["label"].split("_")[1]]
        recon = "—" if r["r"] is None else ("✅" if r["r"]["all_ok"] else "❌")
        lines.append(f"| {sysname} | {f(a['offered_rps'])} | {f(a['success_rps'])} | {f(a['success_rate'], 4)} | "
                     f"{f(a['p50_ms'])} | {f(a['p95_ms'])} | {f(a['p99_ms'])} | {a['server_errors_5xx']} | "
                     f"{a['connection_errors']} | {errs(a)} | {f(a.get('loop_lag_p99_ms'))} | "
                     f"{f(a.get('inflight_cap_wait_p99_ms'))} | {validity(r)} | {recon} |")
    return "\n".join(lines)


def table_r(rs):
    groups = {}
    for r in rs:
        if r["label"].startswith("R_"):
            groups.setdefault(r["label"].rsplit("_r", 1)[0], []).append(r)
    lines = ["| system | n | success rps mean ± sd | p50 ms mean ± sd | p95 ms mean ± sd | p99 ms mean ± sd | p99 CV | 5xx total |",
             "|---|---|---|---|---|---|---|---|"]
    for k, g in sorted(groups.items()):
        def ms(key):
            v = [x["s"]["ALL"][key] for x in g if x["s"]["ALL"][key] is not None]
            return (st.mean(v), st.stdev(v) if len(v) > 1 else 0.0) if v else (None, None)
        sr, p50, p95, p99 = ms("success_rps"), ms("p50_ms"), ms("p95_ms"), ms("p99_ms")
        cv = p99[1] / p99[0] if p99[0] else None
        e5 = sum(x["s"]["ALL"]["server_errors_5xx"] for x in g)
        lines.append(f"| {k} | {len(g)} | {f(sr[0])} ± {f(sr[1])} | {f(p50[0])} ± {f(p50[1])} | {f(p95[0])} ± {f(p95[1])} | "
                     f"{f(p99[0])} ± {f(p99[1])} | {f(cv, 2)} | {e5} |")
    return "\n".join(lines)


def table_tier(rs, prefix):
    lines = ["| config | tier | offered rps | success rps | goodput rps (≤deadline) | p50 ms | p95 ms | p99 ms | rejected (429/402) | 5xx/503/504 | models | valid | recon |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted([r for r in rs if r["label"].startswith(prefix)], key=lambda r: r["label"]):
        for t in ("realtime", "standard", "batch"):
            if t not in r["s"]:
                continue
            a = r["s"][t]
            recon = "—" if r["r"] is None else ("✅" if r["r"]["all_ok"] else "❌")
            lines.append(f"| {r['label']} | {t} | {f(a['offered_rps'])} | {f(a['success_rps'])} | "
                         f"{f(a['sla_compliant_goodput_rps'])} | {f(a['p50_ms'])} | {f(a['p95_ms'])} | {f(a['p99_ms'])} | "
                         f"{a['admission_rejections']} | {a['server_errors_5xx']} | {a['models']} | "
                         f"{validity(r)} | {recon} |")
    return "\n".join(lines)


def table_f(rs):
    lines = ["| run | offered rps | p50 ms | p95 ms | p99 ms | avg SoC W | CPU clusters (mean MHz, active) |",
             "|---|---|---|---|---|---|---|"]
    rows = [r for r in rs if r["label"].startswith("F_")]
    rows.sort(key=lambda r: int(re.search(r"rps(\d+)", r["label"]).group(1)))
    for r in rows:
        a, pw = r["s"]["ALL"], r["p"] or {}
        cl = pw.get("cpu_clusters") or {}
        cls = "; ".join(f"{n}: {f(v.get('mean_mhz'), 0)} MHz, {f(v.get('mean_active'), 2)}" for n, v in cl.items()) or "—"
        lines.append(f"| {r['label']} | {f(a['offered_rps'])} | {f(a['p50_ms'])} | {f(a['p95_ms'])} | {f(a['p99_ms'])} | "
                     f"{f(pw.get('avg_power_w'), 2)} | {cls} |")
    return "\n".join(lines)


def main(root: str) -> str:
    rs = runs(root)
    hw = rs[0]["m"]["hardware"] if rs else {}
    parts = [f"<!-- generated by benchmarks/aggregate.py from {os.path.relpath(root, ROOT)}; do not edit by hand -->",
             f"Hardware for every run below: {hw.get('cpu_brand')}, {hw.get('cpu_count')} vCPU, {hw.get('system')} "
             f"(fingerprint `{hw.get('fingerprint')}`). Load generator, API, Postgres, Redis and persistence worker "
             f"share the same machine. Not comparable to the V1 README's original 558 req/s, which used a different (closed-loop) harness.", ""]
    for name, fn in (("A — capacity sweep (no inference work)", table_a), ("R — repeatability", table_r),
                     ("E — capacity to the knee (multi-process generator)", lambda x: table_a(x, "E_")),
                     ("F — latency vs load with CPU clusters", table_f)):
        t = fn(rs)
        if t.count("\n") > 1:
            parts += [f"### {name}", "", t, ""]
    for name, p in (("B — noisy neighbour", "B"), ("C — routing ablation", "C_"), ("D — overload", "D_"), ("D2 — overload (multi-process generator)", "D2_")):
        t = table_tier(rs, p)
        if t.count("\n") > 1:
            parts += [f"### {name}", "", t, ""]
    return "\n".join(parts)


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "results", "experiments")))
