"""Generate human-readable tables strictly from run artifacts (never hand-typed)."""
from __future__ import annotations

import json
import os
import sys


def _f(v, nd=1):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:,.{nd}f}"
    return f"{v:,}" if isinstance(v, int) else str(v)


def table(run_dir: str) -> str:
    m = json.load(open(os.path.join(run_dir, "manifest.json")))
    s = json.load(open(os.path.join(run_dir, "load_summary.json")))["summary"]
    rows = ["offered_rps", "success_rps", "sla_compliant_goodput_rps", "success_rate", "p50_ms", "p95_ms",
            "p99_ms", "p999_ms", "admission_rejections", "server_errors_5xx", "connection_errors",
            "dispatch_lag_p99_ms"]
    cols = [c for c in ("realtime", "standard", "batch", "ALL") if c in s]
    out = [f"| metric | {' | '.join(cols)} |", "|---|" + "---|" * len(cols)]
    for r in rows:
        nd = 4 if r == "success_rate" else 1
        out.append(f"| {r} | " + " | ".join(_f(s[c].get(r), nd) for c in cols) + " |")
    return "\n".join(out)


def write_summary_md(run_dir: str) -> None:
    m = json.load(open(os.path.join(run_dir, "manifest.json")))
    hw = m["hardware"]
    lines = [f"# Run {m['run_id']}", "",
             f"- target: **{m['target']}**, backend_mode: **{m['backend_mode']}**, commit `{m['git_commit'][:10]}`"
             f"{' (DIRTY)' if m['git_dirty'] else ''}",
             f"- hardware: {hw.get('cpu_brand', hw.get('processor'))}, {hw.get('cpu_count')} CPUs, {hw['system']}"
             f" (fingerprint {hw['fingerprint']})",
             f"- workload: {m['workload']}",
             f"- **valid: {m['valid']}** {'; '.join(m['invalid_reasons'])}",
             *([f"- **saturated:** {m['saturation_note']}"] if m.get("saturated") else []), "",
             "Latency percentiles are client-side and measured from the *intended* send time "
             "(coordinated-omission corrected).", "", table(run_dir), ""]
    rp = os.path.join(run_dir, "reconciliation.json")
    if os.path.exists(rp):
        r = json.load(open(rp))
        lines += ["## Reconciliation", ""] + [f"- {'✅' if v else '❌'} {k}" for k, v in r["checks"].items()]
        lines += ["", f"DB states: {r['db_states']}"]
    open(os.path.join(run_dir, "summary.md"), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    for d in sys.argv[1:]:
        write_summary_md(d)
        print(open(os.path.join(d, "summary.md")).read())
