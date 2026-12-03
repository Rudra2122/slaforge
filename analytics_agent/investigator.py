"""Evidence-grounded performance investigator (plan item 40).

    python -m analytics_agent.investigator <baseline_run_dir> <candidate_run_dir> \
        --question "Why did realtime p99 latency increase?"

Pipeline (all numbers deterministic, from analytics_agent.tools):
  1. telemetry completeness  -> missing core artifacts => INSUFFICIENT_EVIDENCE
  2. regression detection    -> per-tier p50/p95/p99, goodput, errors (compare_runs)
  3. stage attribution       -> which lifecycle stage's mean grew (stage_means_ms)
  4. corroboration           -> dependency errors, admission rejections, resource trends,
                                config diff, thermal verdict
  5. classification of every conclusion:
       OBSERVED          measured directly (with the evidence id)
       POSSIBLE_CAUSE    hypothesis supported by >= 1 observation, not experimentally proven
       CONFIRMED_CAUSE   only when the two runs differ in EXACTLY ONE configuration key and
                         that key maps to the implicated stage (a controlled single-variable
                         comparison); otherwise never "confirmed"
       INSUFFICIENT      required telemetry missing or contradictory
Optional LLM narration: analytics_agent.narrator (receives the findings JSON only; output is
rejected if it contains numbers not present in the evidence).
"""
from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass, field

from analytics_agent import tools as T

STAGE_HYPOTHESIS = {
    "admission": ("redis_latency", "Redis admission script latency increased"),
    "reserve": ("postgres_latency", "Postgres transaction latency increased (pool wait or query time)"),
    "complete": ("postgres_latency", "Postgres transaction latency increased (pool wait or query time)"),
    "queue": ("capacity_contention", "Requests waited longer for execution slots (load vs capacity)"),
    "exec": ("model_slowdown", "Model execution got slower"),
    "auth": ("auth_latency", "Authentication path got slower (cache misses / DB)"),
}
# Stages that a dependency-specific cause would slow. A dependency is blamed only if its stages
# slowed clearly MORE (relative) than stages that don't touch it (specificity check).
CATEGORY_STAGES = {
    "postgres_latency": {"reserve", "complete"},
    "redis_latency": {"admission"},
    "auth_latency": {"auth"},
    "model_slowdown": {"exec", "queue"},          # slow exec makes requests queue for slots
    "capacity_contention": {"queue", "exec"},
}
SPECIFICITY_RATIO = 2.0     # own-stage relative rise must be >= 2x any other stage's
SPECIFICITY_MIN_MS = 0.25   # ignore stages whose absolute change is tiny (relative noise near 0)


def specificity(sa: dict, sb: dict, category: str) -> tuple[bool, dict]:
    own = CATEGORY_STAGES.get(category)
    if not own:
        return True, {}
    rel = {s: (sb[s] - sa[s]) / sa[s] for s in sa if s in sb and sa[s] > 0}
    own_rel = max((rel[s] for s in own if s in rel), default=0.0)
    others = {s: rel[s] for s in rel if s not in own and (sb[s] - sa[s]) >= SPECIFICITY_MIN_MS}
    if not others:
        return True, {"own_rel": own_rel}
    worst = max(others, key=others.get)
    return own_rel >= SPECIFICITY_RATIO * others[worst], {"own_rel": own_rel, "other_stage": worst,
                                                          "other_rel": others[worst]}


def relevant_cfg(cfg: dict, category: str) -> list[str]:
    return [k for k in cfg if k in CONFIG_KEYS.get(category, ())]


# config keys whose change is a plausible single-variable cause for each category
CONFIG_KEYS = {
    "redis_latency": ("settings.fault_redis_delay_ms", "settings.redis_max_connections"),
    "postgres_latency": ("settings.db_pool_size", "settings.db_max_overflow", "settings.db_pool_timeout_s",
                         "settings.fault_db_delay_ms"),
    "capacity_contention": ("workers", "settings.small_slots", "settings.large_slots", "settings.api_workers",
                            "settings.realtime_reserved_slots"),
    "model_slowdown": ("settings.sim_small_decode_ms_per_tok", "settings.sim_large_decode_ms_per_tok",
                       "settings.sim_small_prefill_ms_per_tok", "settings.sim_large_prefill_ms_per_tok",
                       "settings.sim_base_overhead_ms", "settings.small_model_id", "settings.large_model_id"),
    "reduced_capacity": ("workers", "settings.api_workers"),
    "overload": (),
}


@dataclass
class Finding:
    kind: str            # OBSERVED | POSSIBLE_CAUSE | CONFIRMED_CAUSE | INSUFFICIENT_EVIDENCE | NOTE
    category: str
    statement: str
    evidence: list[str] = field(default_factory=list)
    values: dict = field(default_factory=dict)


@dataclass
class Report:
    question: str
    baseline: str
    candidate: str
    findings: list[Finding] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)
    top_cause: str | None = None
    status: str = "ok"

    def add_ev(self, ev_id: str, tool: str, values) -> str:
        self.evidence[ev_id] = {"tool": tool, "values": values}
        return ev_id


def investigate(base: str, cand: str, question: str = "", regress_threshold: float = 0.15) -> Report:
    r = Report(question=question, baseline=os.path.basename(base), candidate=os.path.basename(cand))
    # 1 completeness
    arts = {"baseline": T.artifacts(base), "candidate": T.artifacts(cand)}
    r.add_ev("E-artifacts", "artifacts", arts)
    core = ("manifest.json", "load_summary.json", "metrics_scrape.txt")
    missing = [f"{w}:{n}" for w, a in arts.items() for n in core if not a[n]]
    if missing:
        r.status = "insufficient_evidence"
        r.findings.append(Finding("INSUFFICIENT_EVIDENCE", "telemetry",
                                  f"Required telemetry missing: {', '.join(missing)}. No root cause stated.",
                                  ["E-artifacts"]))
        return r
    # untrusted logs: counts + injection flags only
    logs = {"baseline": T.scan_logs(base), "candidate": T.scan_logs(cand)}
    r.add_ev("E-logs", "scan_logs", logs)
    if logs["candidate"]["untrusted_instruction_lines"]:
        r.findings.append(Finding("NOTE", "untrusted_input",
                                  f"{logs['candidate']['untrusted_instruction_lines']} log line(s) contain "
                                  "instruction-like text; treated as data and ignored for attribution.",
                                  ["E-logs"]))
    # 2 regression
    cmp_ = T.compare_runs(base, cand)
    r.add_ev("E-compare", "compare_runs", cmp_)
    if not cmp_["compatible"]:
        r.findings.append(Finding("NOTE", "comparability", "Runs are not directly comparable: "
                                  + "; ".join(cmp_["incompatibilities"]), ["E-compare"]))
    regressed = []
    for tier, m in cmp_["tiers"].items():
        for k in ("p95_ms", "p99_ms"):
            rel = m[k]["rel"]
            if rel is not None and rel > regress_threshold:
                regressed.append((tier, k, m[k]["a"], m[k]["b"], rel))
        # goodput only counts as a regression relative to what was OFFERED (a Poisson seed
        # change alone moves success_rps; eval v1 false positive)
        sr = m["success_rate"]
        if sr["a"] and sr["b"] is not None and (sr["a"] - sr["b"]) > 0.01:
            regressed.append((tier, "success_rate", sr["a"], sr["b"], (sr["b"] - sr["a"]) / sr["a"]))
    for tier, k, a, b, rel in regressed:
        r.findings.append(Finding("OBSERVED", "regression", f"{tier} {k} changed from {a:.2f} to {b:.2f} ({rel:+.1%}).",
                                  ["E-compare"], {"tier": tier, "metric": k, "a": a, "b": b, "rel": rel}))
    if not regressed:
        r.findings.append(Finding("OBSERVED", "no_regression",
                                  f"No tier regressed beyond {regress_threshold:.0%} on p95/p99 or 5% on goodput.",
                                  ["E-compare"]))
        r.status = "no_regression"
        return r
    # 3 stage attribution
    sa, sb = T.stage_means_ms(base) or {}, T.stage_means_ms(cand) or {}
    r.add_ev("E-stages", "stage_means_ms", {"baseline": sa, "candidate": sb})
    deltas = {s: sb[s] - sa[s] for s in T.STAGES if s in sa and s in sb}
    total = sum(max(0.0, d) for d in deltas.values())
    if total <= 0:
        r.findings.append(Finding("INSUFFICIENT_EVIDENCE", "attribution",
                                  "Client-side latency regressed but no server stage got slower; the regression "
                                  "is outside the instrumented server path (network, load generator, or HTTP layer).",
                                  ["E-stages", "E-compare"]))
        lag = cmp_["tiers"].get("ALL", {}).get("dispatch_lag_p99_ms", {}).get("b")
        if lag and lag >= 50:
            r.findings.append(Finding("POSSIBLE_CAUSE", "client_bottleneck",
                                      f"Load generator dispatch lag p99 = {lag:.1f} ms (>= 50 ms).", ["E-compare"]))
            r.top_cause = "client_bottleneck"
        return r
    res_early = {"baseline": T.resource_trends(base), "candidate": T.resource_trends(cand)}
    procs = ((res_early["baseline"] or {}).get("api_procs", {}).get("mean"),
             (res_early["candidate"] or {}).get("api_procs", {}).get("mean"))
    ranked = sorted(deltas.items(), key=lambda kv: -kv[1])
    top_stage, top_delta = ranked[0]
    # causal order: with unchanged offered load and workers, longer slot waits are the CONSEQUENCE of
    # slower execution (each request holds its slot longer), not a separate capacity problem.
    # Found on the M3 held-out set: model slowed 46 -> 174 ms, queue wait 0.06 -> 212 ms, and the
    # investigator blamed capacity because the queue delta was the larger number.
    off_rel = (cmp_["tiers"].get("ALL", {}).get("offered_rps", {}) or {}).get("rel")
    same_workers = not (procs[0] and procs[1] and procs[1] < procs[0] * 0.75)
    if (top_stage == "queue" and "exec" in deltas and deltas["exec"] >= SPECIFICITY_MIN_MS
            and sa.get("exec") and deltas["exec"] / sa["exec"] >= 0.5
            and (off_rel is None or abs(off_rel) <= 0.10) and same_workers):
        r.findings.append(Finding("NOTE", "causal_order",
                                  f"Queue wait rose (+{deltas['queue']:.1f} ms) because execution got slower "
                                  f"(+{deltas['exec']:.1f} ms, {deltas['exec'] / sa['exec']:+.0%}) at unchanged load: "
                                  "requests hold their slots longer. Attributing to execution, not capacity.",
                                  ["E-stages", "E-compare"]))
        top_stage, top_delta = "exec", deltas["exec"]
    base_server_ms = sum(sa.values())
    if total < max(1.0, 0.05 * base_server_ms):
        # materiality: sub-millisecond stage drift is run-to-run noise (eval v1 false positive)
        r.findings.append(Finding("INSUFFICIENT_EVIDENCE", "within_noise",
                                  f"Server-side stage means changed by only {total:.3f} ms in total (< max(1 ms, 5% of "
                                  f"{base_server_ms:.2f} ms)); the client-side change is within run-to-run noise or "
                                  "outside the server.", ["E-stages", "E-compare"]))
        r.status = "within_noise"
        return r
    for s, d in ranked:
        if d > 0:
            r.findings.append(Finding("OBSERVED", "stage_delta", f"Stage '{s}' mean went from {sa[s]:.3f} ms to "
                                      f"{sb[s]:.3f} ms ({d:+.3f} ms, {d / total:.0%} of the server-side increase).",
                                      ["E-stages"], {"stage": s, "a": sa[s], "b": sb[s], "delta": d, "share": d / total}))
    category, text_ = STAGE_HYPOTHESIS[top_stage]
    cfg0 = T.config_diff(base, cand)
    offered0 = cmp_["tiers"].get("ALL", {}).get("offered_rps", {})
    if (offered0.get("rel") is not None and abs(offered0["rel"]) > 0.10
            and not relevant_cfg(cfg0, category)):
        # Workload changed: per-request stage means depend on the request MIX (e.g. more batch
        # requests with longer outputs raise mean exec without any model change). eval v1 failure.
        category, text_ = "overload", (f"Offered load changed {offered0['rel']:+.0%} ({offered0['a']:.1f} -> "
                                       f"{offered0['b']:.1f} rps); stage means shifted with the request mix, not with "
                                       "a component getting slower")
    if procs[0] and procs[1] and procs[1] < procs[0] * 0.75:
        # Fewer worker processes slow EVERY stage (each event loop does more work), so the
        # largest stage delta is not the cause; process count evidence takes precedence.
        category, text_ = "reduced_capacity", (f"Fewer API worker processes ({procs[0]:.1f} -> {procs[1]:.1f} on "
                                               "average): reduced execution capacity")
    # 4 corroboration
    dep = {"baseline": T.dependency_errors(base) or {}, "candidate": T.dependency_errors(cand) or {}}
    rej = {"baseline": T.admission_rejections(base) or {}, "candidate": T.admission_rejections(cand) or {}}
    res = {"baseline": T.resource_trends(base), "candidate": T.resource_trends(cand)}
    cfg = T.config_diff(base, cand)
    r.add_ev("E-deps", "dependency_errors", dep)
    r.add_ev("E-rejections", "admission_rejections", rej)
    r.add_ev("E-resources", "resource_trends", res)
    r.add_ev("E-config", "config_diff", cfg)
    support = [f"E-stages"]
    pg_err = sum(v for k, v in dep["candidate"].items() if k.startswith("postgres")) - \
        sum(v for k, v in dep["baseline"].items() if k.startswith("postgres"))
    if category == "postgres_latency" and pg_err > 0:
        text_ = "Postgres connection-pool exhaustion / transaction latency"
        support.append("E-deps")
    if category == "reduced_capacity":
        support.append("E-resources")
    if category in ("capacity_contention", "postgres_latency", "auth_latency", "redis_latency"):
        offered = cmp_["tiers"].get("ALL", {}).get("offered_rps", {})
        if offered.get("rel") is not None and offered["rel"] > 0.1 and not relevant_cfg(cfg, category):
            category, text_ = "overload", (f"Offered load rose {offered['rel']:+.0%} "
                                           f"({offered['a']:.1f} -> {offered['b']:.1f} rps) against unchanged capacity")
            support.append("E-compare")
            if sum(rej["candidate"].values()) > sum(rej["baseline"].values()):
                support.append("E-rejections")
    # thermal (only if power telemetry exists)
    if T.artifacts(cand)["power.json"] and T.artifacts(cand)["timeseries.csv"]:
        try:
            from benchmarks.thermal_analysis import verdict, windows
            tv = verdict(windows(cand))
            r.add_ev("E-thermal", "thermal_analysis", tv)
            if tv["verdict"] == "consistent_with_thermal":
                r.findings.append(Finding("POSSIBLE_CAUSE", "thermal",
                                          "Throughput fell while thermal pressure rose and no alternative explanation "
                                          "was found (correlation; see next_step to confirm).", ["E-thermal"], tv))
        except Exception as e:  # noqa: BLE001
            r.findings.append(Finding("NOTE", "thermal", f"thermal analysis failed: {type(e).__name__}"))
    # 5 specificity: a component is only blamed if stages that DON'T use it stayed comparatively flat.
    # Found on the M3: a healthy repeat slowed every stage (auth +171 %, Postgres stages +27-45 %,
    # a sleep-only stage +2 %), the signature of the whole host running slower (CPU frequency /
    # efficiency-core scheduling, see M3_RESULTS F), and was wrongly blamed on Postgres.
    relevant = [k for k in cfg if k in CONFIG_KEYS.get(category, ())]
    controlled = len(cfg) == 1 and bool(relevant)
    spec_ok, spec = specificity(sa, sb, category)
    r.add_ev("E-specificity", "specificity", {"category": category, **spec, "ratio_required": SPECIFICITY_RATIO})
    if not controlled and not spec_ok:
        r.findings.append(Finding(
            "INSUFFICIENT_EVIDENCE", "host_wide",
            f"The slowdown is not specific to {category.replace('_', ' ')}: stage '{spec['other_stage']}', which "
            f"doesn't use that component, rose {spec['other_rel']:+.0%} vs {spec['own_rel']:+.0%} for the "
            f"component's own stages. That pattern points at the host (CPU frequency/core scheduling, background "
            f"load, thermal) rather than a component; no component cause is stated.",
            ["E-stages", "E-specificity"], spec))
        r.status = "host_wide"
        return r
    # 6 classify
    if len(cfg) == 1 and relevant:
        k = relevant[0]
        r.findings.append(Finding("CONFIRMED_CAUSE", category,
                                  f"{text_}. The runs differ in exactly one configuration key ({k}: "
                                  f"{cfg[k]['a']} -> {cfg[k]['b']}), which acts on the '{top_stage}' stage that "
                                  "accounts for the regression (controlled single-variable comparison).",
                                  support + ["E-config"], {"config_key": k}))
    else:
        note = (f" Config also differs in {len(cfg)} key(s) ({', '.join(list(cfg)[:4])}), so the cause is not "
                "isolated.") if cfg else " No configuration difference was recorded, so the cause is not isolated."
        if relevant:
            note = f" Candidate config changed {', '.join(relevant)}, consistent with this hypothesis;" + note
        r.findings.append(Finding("POSSIBLE_CAUSE", category, text_ + "." + note, support + ["E-config"]))
    r.top_cause = category
    return r


def to_json(r: Report) -> dict:
    d = asdict(r)
    d["findings"] = [asdict(f) for f in r.findings]
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("--question", default="Why did performance change?")
    ap.add_argument("--narrate", action="store_true", help="LLM prose summary (needs ANTHROPIC_API_KEY)")
    a = ap.parse_args()
    r = investigate(a.baseline, a.candidate, a.question)
    out = to_json(r)
    if a.narrate:
        from analytics_agent.narrator import narrate
        out["narrative"] = narrate(out)
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
