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
              seed: int, poisson: bool, timeout_s: float, max_inflight: int) -> tuple[list[Rec], dict]:
    plan = schedule(rates, duration, seed, poisson)
    rng = random.Random(seed + 1)
    recs: list[Rec] = []
    sem = asyncio.Semaphore(max_inflight)
    limits = httpx.Limits(max_connections=max_inflight, max_keepalive_connections=max_inflight)
    ru0 = resource.getrusage(resource.RUSAGE_SELF)
    async with httpx.AsyncClient(base_url=host, timeout=timeout_s, limits=limits) as client:
        t0 = time.perf_counter() + 0.5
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
            rec = Rec(tier=tier, intended_s=at)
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
                    "deadline_met"])
        for r in recs:
            w.writerow([r.tier, f"{r.intended_s:.6f}", f"{r.sent_s:.6f}", f"{r.done_s:.6f}", r.status, r.error,
                        r.model, f"{r.server_e2e_ms:.3f}", r.deadline_met])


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
    a = ap.parse_args()
    rates = {k: float(v) for k, v in (x.split("=") for x in a.rate)}
    for x in a.max_tokens:
        t, n = x.split("=")
        if t not in MAX_TOKENS or int(n) < 1:
            ap.error(f"bad --max-tokens {x}")
        MAX_TOKENS[t] = int(n)
    keys = json.load(open(a.keys))
    os.makedirs(a.out, exist_ok=True)
    recs, gen = asyncio.run(run(a.host, a.path, keys, rates, a.duration, a.seed, not a.constant, a.timeout,
                                a.max_inflight))
    from app.sla.contracts import CONTRACTS
    deadlines = {t.value: c.deadline_ms for t, c in CONTRACTS.items() if t.value != "batch"}
    summ = summarize(recs, a.duration, deadlines)
    lag99 = summ["ALL"]["dispatch_lag_p99_ms"] or 0
    gen["generator_cpu_util"] = gen["generator_cpu_s"] / a.duration
    gen["valid"] = lag99 < 50.0
    gen["invalid_reason"] = "" if gen["valid"] else f"generator dispatch lag p99 {lag99:.1f} ms >= 50 ms"
    write_raw(recs, os.path.join(a.out, "raw_requests.csv.gz"))
    json.dump({"summary": summ, "generator": gen, "rates": rates, "seed": a.seed, "duration_s": a.duration,
               "max_tokens": MAX_TOKENS,
               "arrival": "constant" if a.constant else "poisson"},
              open(os.path.join(a.out, "load_summary.json"), "w"), indent=2)
    print(json.dumps({"ALL": summ["ALL"], "generator": gen}, indent=2))


if __name__ == "__main__":
    main()
