"""docs/BENCHMARK_RESULTS.md = hand-written interpretation (docs/_results_notes.md) +
tables generated from artifacts. Re-run after any experiment."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from benchmarks.aggregate import main as agg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")

parts = ["# Benchmark results", "",
         open(os.path.join(ROOT, "docs", "_results_notes.md")).read(), "",
         "## Current V2 (results/experiments)", "", agg(os.path.join(R, "experiments")), ""]
for d, title in (("experiments_opt1", "V2 after one-round-trip transactions, before pre-ping/middleware fix"),
                 ("experiments_pre_opt", "V2 first version (before profiling-driven changes)"),
                 ("experiments_confounded", "Discarded: noisy-neighbour v1 design saturated the whole machine")):
    p = os.path.join(R, d)
    if os.path.isdir(p) and os.listdir(p):
        parts += [f"## {title} (results/{d})", "", agg(p), ""]
import glob  # noqa: E402
import json  # noqa: E402

# ── database scale (item 23) ──
if os.path.exists(os.path.join(R, "db_scale", "after_indexes", "db_scale.json")):
    from benchmarks.db_scale_report import table as dbt
    parts += ["## Query performance vs table size (results/db_scale)", "",
              "EXPLAIN (ANALYZE, BUFFERS), median of 3, synthetic data (1,000 tenants, 30 days).", "", dbt(), ""]
# ── histogram error (item 25) ──
hp = os.path.join(R, "histogram_error", "histogram_error.json")
if os.path.exists(hp):
    rows = ["| run | n | p50 exact / V2 err / V1 err | p95 exact / V2 err / V1 err | p99 exact / V2 err / V1 err |",
            "|---|---|---|---|---|"]
    for r in json.load(open(hp)):
        cell = lambda q: f"{r[q]['exact_ms']} ms / {r[q]['v2_rel_err']:+.1%} / {r[q]['v1_rel_err']:+.1%}"
        rows.append(f"| {r['run']} | {r['n']} | {cell('p50')} | {cell('p95')} | {cell('p99')} |")
    parts += ["## Histogram-estimated vs exact percentiles (results/histogram_error)", "",
              "Same observations bucketed with V2's buckets and with V1's [50, 100, 200, …] ms buckets.", ""] + rows + [""]
# ── investigator evaluation (item 40) ──
for d, title in (("investigator_eval_heldout", "held-out (seeds 21/22, generated AFTER the fixes)"),
                 ("investigator_eval", "development set (after fixes; eval v1 on this set scored 9/11)")):
    ep = os.path.join(R, d, "evaluation.json") if d.endswith("heldout") else os.path.join(R, d, "evaluation_dev_after_fixes.json")
    if os.path.exists(ep):
        e = json.load(open(ep))
        rows = ["| scenario | expected | got | classes | pass |", "|---|---|---|---|---|"]
        for n, x in e["scenarios"].items():
            rows.append(f"| {n} | {x['expected'][0]} / {x['expected'][1]} | {x['top_cause']} ({x['status']}) | "
                        f"{', '.join(x['classes'])} | {'✅' if x['pass'] else '❌'} |")
        parts += [f"## Investigator evaluation — {title}", "", f"**{e['passed']}/{e['total']}**", ""] + rows + [""]
# ── drills ──
for d, title in (("crash_drill", "Crash drill (SIGKILL one API worker mid-load)"), ("soak", "Soak attempt 2 (valid)"),
                 ("soak_attempt1", "Soak attempt 1 (invalid; found 2 bugs)")):
    p = os.path.join(R, d)
    if os.path.isdir(p) and os.listdir(p):
        parts += [f"## {title} (results/{d})", "", agg(p), ""]
        for run in sorted(glob.glob(os.path.join(p, "*"))):
            for extra in ("crash_drill.json", "stability.json"):
                f = os.path.join(run, extra)
                if os.path.exists(f):
                    parts += [f"`{os.path.basename(run)}/{extra}`:", "```json", open(f).read().strip()[:3000], "```", ""]
for rp in sorted(glob.glob(os.path.join(R, "restore_drill", "*", "report.json"))):
    rr = json.load(open(rp))
    parts += ["## Disaster-recovery drill (results/restore_drill)", "",
              f"passed: **{rr['passed']}** · backup {rr['steps']['backup']['seconds']} s "
              f"({rr['steps']['backup']['bytes']:,} bytes) · restore (measured RTO) {rr['steps']['restore']['seconds_rto_measured']} s "
              f"· rows: {sum(rr['before']['counts'].values()):,}", ""] + \
             [f"- {'✅' if v is True else 'ℹ️'} {k}: {v}" for k, v in rr["checks"].items()] + ["", f"RPO: {rr['rpo']}", ""]
for qp in sorted(glob.glob(os.path.join(R, "quality", "*", "scores.json"))):
    q = json.load(open(qp))
    parts += [f"## Quality evaluation ({os.path.relpath(os.path.dirname(qp), ROOT)})", "", f"> {q['note']}", "",
              f"suite {q['suite']} ({q['items']} items, sha256 `{q['suite_sha256'][:12]}`) · decision: `{q['decision']}`", ""]
open(os.path.join(ROOT, "docs", "BENCHMARK_RESULTS.md"), "w").write("\n".join(parts))
print("wrote docs/BENCHMARK_RESULTS.md")
