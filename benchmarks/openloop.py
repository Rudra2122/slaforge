"""Open-loop (constant/Poisson arrival-rate) load generator.

Why not only Locust: V1's Locust users wait for a response before sending the next
request (closed loop). When the server slows down, offered load silently drops and
queueing delay is hidden ("coordinated omission").

Here arrivals are scheduled in advance from a seeded process, independent of
responses. For every request we record:
  intended_s  when it SHOULD have been sent (schedule)
  sent_s      when it actually left the generator
  done_s      when the response arrived
Latency is reported from intended_s (CO-corrected) and from sent_s. A large
intended->sent gap means the GENERATOR is the bottleneck and the run is flagged
invalid instead of being reported as server latency.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import gzip
import json
import os
import random
import resource
import time
from dataclasses import dataclass

import httpx

PROMPTS = [
    "Explain the concept of neural networks in simple terms.",
    "What are the key differences between REST and GraphQL?",
    "Summarize the main causes of the 2008 financial crisis.",
    "Write a Python function to check if a string is a palindrome.",
    "What is the capital of France and why is it historically significant? " * 10,
]
MAX_TOKENS = {"realtime": 64, "standard": 128, "batch": 256}


@dataclass
class Rec:
    tier: str
    intended_s: float
    sent_s: float = 0.0
    done_s: float = 0.0
    status: int = 0
    error: str = ""
    model: str = ""
    server_e2e_ms: float = -1.0
    deadline_met: int = -1
    created_s: float = -1.0   # when the dispatch loop created the request (before the in-flight cap)


def schedule(rates: dict[str, float], duration: float, seed: int, poisson: bool) -> list[tuple[float, str]]:
    rng = random.Random(seed)
    out = []
    for tier, rate in rates.items():
        if rate <= 0:
            continue
        t = 0.0
        while True:
            t += rng.expovariate(rate) if poisson else 1.0 / rate
            if t >= duration:
                break
            out.append((t, tier))
    out.sort()
    return out


async def run(host: str, path: str, keys: dict[str, str], rates: dict[str, float], duration: float,
              seed: int, poisson: bool, timeout_s: float, max_inflight: int,
              start_at: float | None = None) -> tuple[list[Rec], dict]:
    plan = schedule(rates, duration, seed, poisson)
    rng = random.Random(seed + 1)
    recs: list[Rec] = []
    sem = asyncio.Semaphore(max_inflight)
    limits = httpx.Limits(max_connections=max_inflight, max_keepalive_connections=max_inflight)
    ru0 = resource.getrusage(resource.RUSAGE_SELF)
    async with httpx.AsyncClient(base_url=host, timeout=timeout_s, limits=limits) as client:
        # start_at (wall clock) aligns several generator processes on one shared timeline
        t0 = time.perf_counter() + (max(0.0, start_at - time.time()) if start_at else 0.5)
        tasks = []

        async def fire(rec: Rec, body: dict, headers: dict):
            async with sem:
                rec.sent_s = time.perf_counter() - t0
                try:
                    r = await client.post(path, json=body, headers=headers)
                    rec.status = r.status_code
                    try:
                        d = r.json()
                    except ValueError:
                        d = {}
                    if r.status_code == 200:
                        rec.model = d.get("model_used", "")
                        lat = d.get("latency")
                        rec.server_e2e_ms = (lat or {}).get("e2e_ms", d.get("latency_ms", -1.0)) if lat else d.get("latency_ms", -1.0)
                        if "deadline_met" in d:
                            rec.deadline_met = int(bool(d["deadline_met"]))
                    else:
                        det = d.get("detail") if isinstance(d, dict) else None
                        rec.error = (det.get("error") if isinstance(det, dict) else str(det))[:60] if det else f"http_{r.status_code}"
                except httpx.HTTPError as e:
                    rec.status = -1
                    rec.error = type(e).__name__
                rec.done_s = time.perf_counter() - t0

        for at, tier in plan:
            now = time.perf_counter() - t0
            if at > now:
                await asyncio.sleep(at - now)
            rec = Rec(tier=tier, intended_s=at, created_s=time.perf_counter() - t0)
            recs.append(rec)
            body = {"prompt": rng.choice(PROMPTS), "max_tokens": MAX_TOKENS[tier]}
            tasks.append(asyncio.create_task(fire(rec, body, {"X-API-Key": keys[tier]})))
        await asyncio.gather(*tasks)
    ru1 = resource.getrusage(resource.RUSAGE_SELF)
    gen = {"generator_cpu_s": (ru1.ru_utime - ru0.ru_utime) + (ru1.ru_stime - ru0.ru_stime),
           "planned": len(plan), "duration_s": duration}
    return recs, gen


def pct(vals: list[float], p: float) -> float | None:
    if not vals:
        return None
    v = sorted(vals)
    k = (len(v) - 1) * p
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


ADMISSION_CODES = {429, 402}


def summarize(recs: list[Rec], duration: float, deadlines: dict[str, int]) -> dict:
    out = {}
    for tier in ["ALL"] + sorted({r.tier for r in recs}):
        rs = [r for r in recs if tier == "ALL" or r.tier == tier]
        ok = [r for r in rs if r.status == 200]
        lat_co = [(r.done_s - r.intended_s) * 1000 for r in ok]
        lat_sent = [(r.done_s - r.sent_s) * 1000 for r in ok]
        lag = [(r.sent_s - r.intended_s) * 1000 for r in rs]
        # split the lag: the generator's own loop falling behind (harness problem -> invalid run)
        # vs. waiting for an in-flight slot because responses aren't coming back (the SERVER is
        # saturated; CO-corrected latency still counts this wait, so the run stays valid)
        has_c = [r for r in rs if r.created_s >= 0]
        loop_lag = [(r.created_s - r.intended_s) * 1000 for r in has_c]
        cap_wait = [(r.sent_s - r.created_s) * 1000 for r in has_c]
        # client-observed, CO-corrected latency vs the tier deadline (batch: no latency objective)
        dl = deadlines.get(tier)
        compliant = [r for r in ok if (r.done_s - r.intended_s) * 1000 <= dl] if dl else ok
        errs: dict[str, int] = {}
        for r in rs:
            if r.status != 200:
                k = f"{r.status}:{r.error}"
                errs[k] = errs.get(k, 0) + 1
        n_admission = sum(1 for r in rs if r.status in ADMISSION_CODES)
        n_5xx = sum(1 for r in rs if r.status >= 500)
        n_conn = sum(1 for r in rs if r.status == -1)
        out[tier] = {
            "offered": len(rs), "offered_rps": len(rs) / duration,
            "success": len(ok), "success_rps": len(ok) / duration,
            "sla_compliant_goodput_rps": len(compliant) / duration,
            "success_rate": len(ok) / len(rs) if rs else None,
            "admission_rejections": n_admission, "server_errors_5xx": n_5xx, "connection_errors": n_conn,
            "p50_ms": pct(lat_co, .5), "p95_ms": pct(lat_co, .95), "p99_ms": pct(lat_co, .99),
            "p999_ms": pct(lat_co, .999),
            "p95_ms_from_send": pct(lat_sent, .95), "p99_ms_from_send": pct(lat_sent, .99),
            "dispatch_lag_p99_ms": pct(lag, .99), "dispatch_lag_max_ms": max(lag) if lag else None,
            "loop_lag_p99_ms": pct(loop_lag, .99), "inflight_cap_wait_p99_ms": pct(cap_wait, .99),
            "server_e2e_p95_ms": pct([r.server_e2e_ms for r in ok if r.server_e2e_ms >= 0], .95),
            "models": {m: sum(1 for r in ok if r.model == m) for m in sorted({r.model for r in ok})},
            "errors": errs,
        }
    tiers = [t for t in out if t != "ALL"]
    out["ALL"]["sla_compliant_goodput_rps"] = sum(out[t]["sla_compliant_goodput_rps"] for t in tiers)
    return out


def write_raw(recs: list[Rec], path: str) -> None:
    with gzip.open(path, "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tier", "intended_s", "sent_s", "done_s", "status", "error", "model", "server_e2e_ms",
                    "deadline_met", "created_s"])
        for r in recs:
            w.writerow([r.tier, f"{r.intended_s:.6f}", f"{r.sent_s:.6f}", f"{r.done_s:.6f}", r.status, r.error,
                        r.model, f"{r.server_e2e_ms:.3f}", r.deadline_met, f"{r.created_s:.6f}"])


def read_raw(path: str) -> list[Rec]:
    with gzip.open(path, "rt", newline="") as f:
        return [Rec(tier=r["tier"], intended_s=float(r["intended_s"]), sent_s=float(r["sent_s"]),
                    done_s=float(r["done_s"]), status=int(r["status"]), error=r["error"], model=r["model"],
                    server_e2e_ms=float(r["server_e2e_ms"]), deadline_met=int(r["deadline_met"]),
                    created_s=float(r.get("created_s") or -1.0))
                for r in csv.DictReader(f)]


def run_sharded(a, rates: dict[str, float]) -> tuple[list[Rec], dict]:
    """--procs N: N generator processes, each with rate/N per tier and its own seed, all on one
    shared start time. A sum of independent Poisson processes is Poisson at the full rate, so the
    offered workload is the same shape; only the generator's CPU ceiling moves. Each shard does its
    own dispatch-lag accounting; the merged run is valid only if the merged lag is."""
    import subprocess
    import sys
    go = os.path.join(a.out, "_go")
    if os.path.exists(go):
        os.remove(go)
    procs, outs = [], []
    for i in range(a.procs):
        out_i = os.path.join(a.out, f"shard_{i}")
        cmd = [sys.executable, os.path.abspath(__file__), "--host", a.host, "--path", a.path, "--keys", a.keys,
               "--duration", str(a.duration), "--seed", str(a.seed * 1000 + i), "--timeout", str(a.timeout),
               "--max-inflight", str(max(1, a.max_inflight // a.procs)), "--out", out_i,
               "--go-file", go, "--procs", "1"]
        cmd += [x for t, r in rates.items() for x in ("--rate", f"{t}={r / a.procs}")]
        cmd += [x for m in a.max_tokens for x in ("--max-tokens", m)]
        if a.constant:
            cmd.append("--constant")
        os.makedirs(out_i, exist_ok=True)
        procs.append(subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=open(out_i + ".log", "w")))
        outs.append(out_i)
    # barrier: every shard has imported everything and built its schedule before the clock starts
    deadline = time.time() + 120
    while not all(os.path.exists(os.path.join(o, "_ready")) for o in outs):
        if any(pr.poll() not in (None, 0) for pr in procs) or time.time() > deadline:
            for pr in procs:
                pr.kill()
            raise SystemExit(f"generator shards did not become ready; see {a.out}/shard_*.log")
        time.sleep(0.05)
    with open(go + ".tmp", "w") as f:
        f.write(repr(time.time() + 1.0))
    os.replace(go + ".tmp", go)               # atomic: shards never read a half-written file
    codes = [pr.wait() for pr in procs]
    os.remove(go)
    if any(codes):
        raise SystemExit(f"generator shard failed: exit codes {codes}; see {a.out}/shard_*.log")
    import shutil
    recs, cpu, planned, shards = [], 0.0, 0, []
    for o in outs:
        recs += read_raw(os.path.join(o, "raw_requests.csv.gz"))
        g = json.load(open(os.path.join(o, "load_summary.json")))["generator"]
        cpu += g["generator_cpu_s"]
        planned += g["planned"]
        shards.append({k: g.get(k) for k in ("planned", "generator_cpu_s", "valid", "invalid_reason")})
        shutil.rmtree(o)          # the merged raw_requests.csv.gz holds every record
    recs.sort(key=lambda r: r.intended_s)
    return recs, {"generator_cpu_s": cpu, "planned": planned, "duration_s": a.duration, "procs": a.procs,
                  "shards": shards}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="http://127.0.0.1:8000")
    ap.add_argument("--path", default="/v2/inference")
    ap.add_argument("--keys", required=True, help="JSON file {tier: api_key}")
    ap.add_argument("--rate", action="append", default=[], help="tier=rps (repeatable)")
    ap.add_argument("--duration", type=float, default=60)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--constant", action="store_true", help="constant spacing instead of Poisson")
    ap.add_argument("--timeout", type=float, default=30)
    ap.add_argument("--max-inflight", type=int, default=2000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-tokens", action="append", default=[],
                    help="tier=N override of tokens requested per tier (default realtime=64 standard=128 batch=256)")
    ap.add_argument("--procs", type=int, default=1, help="generator processes (raise when one process can't keep up)")
    ap.add_argument("--go-file", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args()
    rates = {k: float(v) for k, v in (x.split("=") for x in a.rate)}
    for x in a.max_tokens:
        t, n = x.split("=")
        if t not in MAX_TOKENS or int(n) < 1:
            ap.error(f"bad --max-tokens {x}")
        MAX_TOKENS[t] = int(n)
    keys = json.load(open(a.keys))
    os.makedirs(a.out, exist_ok=True)
    start_at = None
    if a.go_file:                                 # shard: report ready, wait for the shared start time
        from app.sla.contracts import CONTRACTS  # noqa: F401  (import cost paid before the clock starts)
        open(os.path.join(a.out, "_ready"), "w").close()
        while not os.path.exists(a.go_file):
            time.sleep(0.01)
        start_at = float(open(a.go_file).read())
        os.remove(os.path.join(a.out, "_ready"))
    if a.procs > 1:
        recs, gen = run_sharded(a, rates)
    else:
        recs, gen = asyncio.run(run(a.host, a.path, keys, rates, a.duration, a.seed, not a.constant, a.timeout,
                                    a.max_inflight, start_at))
    from app.sla.contracts import CONTRACTS
    deadlines = {t.value: c.deadline_ms for t, c in CONTRACTS.items() if t.value != "batch"}
    summ = summarize(recs, a.duration, deadlines)
    allm = summ["ALL"]
    loop99 = allm["loop_lag_p99_ms"] if allm["loop_lag_p99_ms"] is not None else (allm["dispatch_lag_p99_ms"] or 0)
    cap99 = allm["inflight_cap_wait_p99_ms"] or 0
    gen["generator_cpu_util"] = gen["generator_cpu_s"] / a.duration
    gen.setdefault("procs", 1)
    gen["valid"] = loop99 < 50.0
    gen["invalid_reason"] = "" if gen["valid"] else f"generator loop lag p99 {loop99:.1f} ms >= 50 ms (add --gen-procs)"
    gen["saturated"] = cap99 >= 50.0
    gen["saturation_note"] = (f"server saturated: requests waited up to p99 {cap99:.0f} ms for one of "
                              f"{a.max_inflight} in-flight slots (latency still counted from intended send)"
                              if gen["saturated"] else "")
    write_raw(recs, os.path.join(a.out, "raw_requests.csv.gz"))
    json.dump({"summary": summ, "generator": gen, "rates": rates, "seed": a.seed, "duration_s": a.duration,
               "max_tokens": MAX_TOKENS, "procs": a.procs,
               "arrival": "constant" if a.constant else "poisson"},
              open(os.path.join(a.out, "load_summary.json"), "w"), indent=2)
    print(json.dumps({"ALL": summ["ALL"], "generator": gen}, indent=2))


if __name__ == "__main__":
    main()
