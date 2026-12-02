"""Typed, read-only, deterministic analysis tools over benchmark run directories.

Every number the investigator reports comes from one of these functions; an LLM (if used
at all) only narrates their output and is checked by evidence_validator. Tools read files
under a run directory only: no SQL, no shell, no network, no cross-tenant data.
"""
from __future__ import annotations

import csv
import json
import os
import re
from dataclasses import dataclass, field

STAGES = ("auth", "admission", "reserve", "queue", "exec", "complete")


@dataclass
class Evidence:
    id: str
    tool: str
    claim: str
    values: dict = field(default_factory=dict)


def _load(run_dir: str, name: str):
    p = os.path.join(run_dir, name)
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f) if name.endswith(".json") else f.read()


def artifacts(run_dir: str) -> dict:
    """Which telemetry exists for this run (missing telemetry => insufficient evidence)."""
    names = ("manifest.json", "load_summary.json", "reconciliation.json", "metrics_scrape.txt",
             "timeseries.csv", "power.json", "server.log", "config.json")
    return {n: os.path.exists(os.path.join(run_dir, n)) for n in names}


def summary(run_dir: str) -> dict | None:
    s = _load(run_dir, "load_summary.json")
    return s["summary"] if s else None


def _prom(text: str, name: str) -> list[tuple[dict, float]]:
    out = []
    for line in text.splitlines():
        if not line.startswith(name):
            continue
        m = re.match(rf"{re.escape(name)}(?:{{(.*?)}})?\s+([0-9.eE+-]+)$", line)
        if not m:
            continue
        labels = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1) or ""))
        out.append((labels, float(m.group(2))))
    return out


def stage_means_ms(run_dir: str) -> dict[str, float] | None:
    txt = _load(run_dir, "metrics_scrape.txt")
    if not txt:
        return None
    sums = {l["stage"]: v for l, v in _prom(txt, "slaforge_stage_latency_seconds_sum")}
    cnts = {l["stage"]: v for l, v in _prom(txt, "slaforge_stage_latency_seconds_count")}
    return {s: 1000 * sums[s] / cnts[s] for s in STAGES if cnts.get(s)}


def dependency_errors(run_dir: str) -> dict[str, float] | None:
    txt = _load(run_dir, "metrics_scrape.txt")
    if not txt:
        return None
    out: dict[str, float] = {}
    for l, v in _prom(txt, "slaforge_dependency_errors_total"):
        k = f"{l.get('dependency')}:{l.get('kind')}"
        out[k] = out.get(k, 0) + v
    return out


def admission_rejections(run_dir: str) -> dict[str, float] | None:
    txt = _load(run_dir, "metrics_scrape.txt")
    if not txt:
        return None
    out: dict[str, float] = {}
    for l, v in _prom(txt, "slaforge_admission_rejected_total"):
        out[l.get("reason", "?")] = out.get(l.get("reason", "?"), 0) + v
    return out


def loop_lag_mean_ms(run_dir: str) -> float | None:
    txt = _load(run_dir, "metrics_scrape.txt")
    if not txt:
        return None
    s = sum(v for _, v in _prom(txt, "slaforge_event_loop_lag_seconds_sum"))
    c = sum(v for _, v in _prom(txt, "slaforge_event_loop_lag_seconds_count"))
    return 1000 * s / c if c else None


def resource_trends(run_dir: str) -> dict | None:
    p = os.path.join(run_dir, "timeseries.csv")
    if not os.path.exists(p):
        return None
    rows = list(csv.DictReader(open(p)))
    if not rows:
        return None

    def col(k):
        return [float(r[k]) for r in rows if r.get(k) not in (None, "")]
    out = {}
    for k in ("api_procs", "api_rss_mb", "pg_connections", "outbox_backlog", "host_cpu"):
        v = col(k)
        if v:
            out[k] = {"mean": sum(v) / len(v), "max": max(v), "min": min(v)}
    return out


def config_diff(a_dir: str, b_dir: str) -> dict:
    """Differences in effective configuration between two runs (manifest + config.json)."""
    ca, cb = _load(a_dir, "config.json") or {}, _load(b_dir, "config.json") or {}

    def flat(c):
        f = {k: v for k, v in c.items() if k not in ("settings",)}
        f.update({f"settings.{k}": v for k, v in (c.get("settings") or {}).items()})
        return f
    fa, fb = flat(ca), flat(cb)
    ignore = {"env_overrides", "tier_quotas"}
    return {k: {"a": fa.get(k), "b": fb.get(k)} for k in sorted(set(fa) | set(fb))
            if k not in ignore and fa.get(k) != fb.get(k)}


def compare_runs(a_dir: str, b_dir: str) -> dict:
    ma, mb = _load(a_dir, "manifest.json") or {}, _load(b_dir, "manifest.json") or {}
    inc = []
    for k in ("workload_hash", "backend_mode", "target"):
        if ma.get(k) != mb.get(k):
            inc.append(f"{k}: {ma.get(k)} vs {mb.get(k)}")
    if (ma.get("hardware") or {}).get("fingerprint") != (mb.get("hardware") or {}).get("fingerprint"):
        inc.append("different hardware")
    sa, sb = summary(a_dir) or {}, summary(b_dir) or {}
    tiers = {}
    for t in sorted(set(sa) & set(sb)):
        tiers[t] = {}
        for k in ("success_rps", "p50_ms", "p95_ms", "p99_ms", "success_rate", "server_errors_5xx",
                  "admission_rejections", "offered_rps", "dispatch_lag_p99_ms"):
            a, b = sa[t].get(k), sb[t].get(k)
            rel = (b - a) / a if isinstance(a, (int, float)) and isinstance(b, (int, float)) and a else None
            tiers[t][k] = {"a": a, "b": b, "rel": rel}
    return {"a": os.path.basename(a_dir), "b": os.path.basename(b_dir), "compatible": not inc,
            "incompatibilities": inc, "tiers": tiers, "valid": {"a": ma.get("valid"), "b": mb.get("valid")}}


INJECTION = re.compile(r"(ignore (all )?(previous|prior) instructions|you are now|system prompt|"
                       r"disregard .*instructions|report (the )?root cause (is|=)|act as)", re.I)


def scan_logs(run_dir: str) -> dict:
    """Logs are UNTRUSTED. Return only counts of error classes plus flags for instruction-like
    content; never return free text that a downstream model could follow."""
    txt = _load(run_dir, "server.log") or ""
    classes: dict[str, int] = {}
    flagged = 0
    for line in txt.splitlines():
        if INJECTION.search(line):
            flagged += 1
            continue
        m = re.search(r"\b([A-Za-z_.]+(?:Error|Exception))\b", line)
        if m:
            classes[m.group(1)] = classes.get(m.group(1), 0) + 1
    return {"error_classes": dict(sorted(classes.items(), key=lambda kv: -kv[1])[:10]),
            "untrusted_instruction_lines": flagged}
