"""Strict benchmark regression gate.

V1 CI gate:  p95 = float(rows[0].get("95%", 0)); assert p95 < 500
  - a missing column became 0 => PASS
  - read only the first CSV row (one endpoint, all tiers mixed)
  - no sample-size, error-rate, throughput or per-tier checks
  - fast HTTP errors *lower* latency and therefore helped you pass

This gate FAILS (exit 1) on: incompatible baseline, invalid/missing data,
insufficient samples, reconciliation mismatch, or any threshold breach.
Thresholds are starting points; calibrate them with repeated-run variance
(benchmarks/variance.py) on controlled hardware. Shared CI runners: use
--mode smoke (sanity + correctness only, no relative latency gates).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

THRESHOLDS = {  # relative change that counts as a regression
    "p50_ms": +0.05, "p95_ms": +0.10, "p99_ms": +0.15,
    "success_rps": -0.05, "sla_compliant_goodput_rps": -0.05,
}
MIN_SAMPLES = 500
MAX_ERROR_RATE_INCREASE = 0.001  # absolute (0.1 percentage point)


class GateError(Exception):
    pass


def load(run_dir: str) -> dict:
    try:
        m = json.load(open(os.path.join(run_dir, "manifest.json")))
        s = json.load(open(os.path.join(run_dir, "load_summary.json")))
    except (OSError, json.JSONDecodeError) as e:
        raise GateError(f"{run_dir}: unreadable artifacts ({type(e).__name__}: {e})")
    r = None
    rp = os.path.join(run_dir, "reconciliation.json")
    if os.path.exists(rp):
        r = json.load(open(rp))
    return {"manifest": m, "summary": s.get("summary"), "generator": s.get("generator"), "recon": r}


def _num(d: dict, k: str, where: str) -> float:
    v = d.get(k)
    if v is None or not isinstance(v, (int, float)) or (isinstance(v, float) and not math.isfinite(v)):
        raise GateError(f"{where}: metric '{k}' missing or non-finite ({v!r})")
    return float(v)


def compare(base_dir: str, cand_dir: str, mode: str = "strict") -> list[str]:
    b, c = load(base_dir), load(cand_dir)
    failures: list[str] = []
    for name, run in (("baseline", b), ("candidate", c)):
        if not run["manifest"].get("valid", False):
            failures.append(f"{name} run marked invalid: {run['manifest'].get('invalid_reasons')}")
        if not run["summary"] or "ALL" not in run["summary"]:
            raise GateError(f"{name}: summary missing")
        if run["recon"] is not None and not run["recon"].get("all_ok", False):
            failures.append(f"{name}: reconciliation mismatch {run['recon'].get('checks')}")
    bm, cm = b["manifest"], c["manifest"]
    for k in ("workload_hash", "backend_mode", "target", "config_hash"):
        if bm.get(k) != cm.get(k):
            raise GateError(f"incompatible baseline: {k} {bm.get(k)!r} != {cm.get(k)!r}")
    if mode == "strict" and bm["hardware"]["fingerprint"] != cm["hardware"]["fingerprint"]:
        raise GateError("incompatible baseline: different hardware fingerprint (use --mode smoke)")

    for tier, cs in c["summary"].items():
        bs = b["summary"].get(tier)
        if bs is None:
            raise GateError(f"tier {tier} missing from baseline")
        where = f"candidate[{tier}]"
        n = _num(cs, "offered", where)
        if n < MIN_SAMPLES:
            failures.append(f"{where}: insufficient samples ({int(n)} < {MIN_SAMPLES})")
            continue
        b_err = 1 - _num(bs, "success_rate", f"baseline[{tier}]")
        c_err = 1 - _num(cs, "success_rate", where)
        if c_err - b_err > MAX_ERROR_RATE_INCREASE:
            failures.append(f"{where}: error rate {c_err:.4%} vs {b_err:.4%}")
        if _num(cs, "server_errors_5xx", where) > _num(bs, "server_errors_5xx", f"baseline[{tier}]"):
            failures.append(f"{where}: more 5xx ({int(cs['server_errors_5xx'])} vs {int(bs['server_errors_5xx'])})")
        if mode != "strict":
            continue
        for k, thr in THRESHOLDS.items():
            bv, cv = _num(bs, k, f"baseline[{tier}]"), _num(cs, k, where)
            if bv == 0:
                continue
            rel = (cv - bv) / bv
            if (thr > 0 and rel > thr) or (thr < 0 and rel < thr):
                failures.append(f"{where}: {k} {bv:.2f} -> {cv:.2f} ({rel:+.1%}, limit {thr:+.0%})")
    return failures


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("--mode", choices=["strict", "smoke"], default="strict")
    a = ap.parse_args()
    try:
        f = compare(a.baseline, a.candidate, a.mode)
    except GateError as e:
        print(f"GATE ERROR: {e}")
        return 1
    if f:
        print("REGRESSION GATE FAILED:\n  " + "\n  ".join(f))
        return 1
    print("regression gate passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
