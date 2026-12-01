"""Model quality vs latency/cost evaluation (plan item 18).

    python -m benchmarks.quality.evaluate --small http://127.0.0.1:8201 --large http://127.0.0.1:8202 \
        --out results/quality/<label>

Talks to the model servers directly (app/model_server.py), so it measures the models, not
admission/queueing. Suite: benchmarks/quality/suite_v1.json (50 items, sha256 recorded):
qa (alias match) · summarization (ROUGE-L F1 vs reference) · structured (JSON keys+types+
values) · code (functions executed against asserts in an isolated subprocess, 5 s timeout)
· reasoning (final number after 'Answer:').

Outputs scores.json (per model/family accuracy, latency p50/p95, tokens, cost) and
review_sheet.csv (every prompt/output/auto-score with an empty `human_score` column) so a
person who did not write the scorers can audit them. Decision rule written to scores.json:
prefer-large is justified only if the large model's paired accuracy gain has a 95%
bootstrap CI entirely above 0.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time

import httpx

HERE = os.path.dirname(os.path.abspath(__file__))


# ── scorers (unit-tested in tests/unit/test_quality_scorers.py) ───────────────
def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower()).strip()


def score_qa(out: str, answers: list[str]) -> float:
    o = f" {norm(out)} "
    return 1.0 if any(f" {norm(a)} " in o for a in answers) else 0.0


def _lcs(a: list[str], b: list[str]) -> int:
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def rouge_l(out: str, ref: str) -> float:
    a, b = norm(out).split(), norm(ref).split()
    if not a or not b:
        return 0.0
    l = _lcs(a, b)
    if l == 0:
        return 0.0
    p, r = l / len(a), l / len(b)
    return 2 * p * r / (p + r)


def score_json(out: str, expected: dict) -> float:
    m = re.search(r"\{.*?\}", out, re.S)
    if not m:
        return 0.0
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return 0.0
    if not isinstance(d, dict) or set(expected) - set(d):
        return 0.0
    for k, v in expected.items():
        if type(d[k]) is not type(v) or (d[k].strip().lower() if isinstance(v, str) else d[k]) != \
                (v.lower() if isinstance(v, str) else v):
            return 0.0
    return 1.0


def extract_code(out: str) -> str:
    m = re.search(r"```(?:python)?\n(.*?)```", out, re.S)
    return (m.group(1) if m else out.split("```")[0]).strip()


def score_code(out: str, tests: list[str], timeout_s: float = 5.0) -> float:
    """Executes model-written code. Isolation: separate interpreter in -I mode, empty temp
    cwd, no inherited env, wall-clock timeout. NOT a security sandbox (no seccomp/network
    namespace) — only run this suite against models you control."""
    src = extract_code(out) + "\n\n" + "\n".join(tests) + "\nprint('ALL_PASSED')\n"
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.py")
        open(p, "w").write(src)
        try:
            r = subprocess.run([sys.executable, "-I", p], cwd=d, env={}, capture_output=True, text=True,
                               timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return 0.0
    return 1.0 if r.returncode == 0 and "ALL_PASSED" in r.stdout else 0.0


def score_math(out: str, answer: float) -> float:
    m = re.findall(r"answer\s*[:=]\s*\$?(-?\d+(?:\.\d+)?)", out, re.I)
    nums = m or re.findall(r"-?\d+(?:\.\d+)?", out)
    if not nums:
        return 0.0
    return 1.0 if abs(float(nums[-1]) - float(answer)) < 1e-6 else 0.0


def score(item: dict, out: str) -> float:
    f = item["family"]
    if f == "qa":
        return score_qa(out, item["answers"])
    if f == "summarization":
        return rouge_l(out, item["reference"])
    if f == "structured":
        return score_json(out, item["expected"])
    if f == "code":
        return score_code(item["prompt"].split("```python\n")[-1] + out if "def " not in out else out, item["tests"])
    if f == "reasoning":
        return score_math(out, item["answer"])
    raise ValueError(f)


def paired_bootstrap(a: list[float], b: list[float], n: int = 5000, seed: int = 0) -> tuple[float, float, float]:
    """95% CI of mean(b - a) over paired items."""
    rng = random.Random(seed)
    diffs = [y - x for x, y in zip(a, b)]
    means = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(n))
    return sum(diffs) / len(diffs), means[int(0.025 * n)], means[int(0.975 * n)]


# ── runner ────────────────────────────────────────────────────────────────────
async def run_model(url: str, items: list[dict], max_tokens: int) -> list[dict]:
    out = []
    async with httpx.AsyncClient(base_url=url, timeout=300) as c:
        for it in items:
            t0 = time.perf_counter()
            r = await c.post("/generate", json={"request_id": f"eval-{it['id']}", "prompt": it["prompt"],
                                                "max_tokens": max_tokens, "tier": "batch", "deadline_ms": 300000})
            ms = (time.perf_counter() - t0) * 1000
            d = r.json() if r.status_code == 200 else {}
            text = d.get("text", "")
            out.append({"id": it["id"], "family": it["family"], "status": r.status_code, "latency_ms": ms,
                        "prompt_tokens": d.get("prompt_tokens"), "completion_tokens": d.get("completion_tokens"),
                        "output": text, "score": score(it, text) if r.status_code == 200 else 0.0})
    return out


def summarize(rows: list[dict], price_per_1k: int) -> dict:
    fam: dict[str, list[float]] = {}
    for r in rows:
        fam.setdefault(r["family"], []).append(r["score"])
    lat = sorted(r["latency_ms"] for r in rows)
    toks = sum((r["prompt_tokens"] or 0) + (r["completion_tokens"] or 0) for r in rows)
    return {"overall": sum(r["score"] for r in rows) / len(rows),
            "by_family": {k: sum(v) / len(v) for k, v in fam.items()},
            "latency_p50_ms": lat[len(lat) // 2], "latency_p95_ms": lat[int(0.95 * (len(lat) - 1))],
            "tokens": toks, "cost_micros": -(-toks * price_per_1k // 1000),
            "errors": sum(1 for r in rows if r["status"] != 200)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--small", required=True)
    ap.add_argument("--large", required=True)
    ap.add_argument("--suite", default=os.path.join(HERE, "suite_v1.json"))
    ap.add_argument("--max-tokens", type=int, default=128)
    ap.add_argument("--out", required=True)
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=False)
    raw = open(a.suite, "rb").read()
    suite = json.loads(raw)
    from app.config import settings
    res = {}
    for name, url in (("small", a.small), ("large", a.large)):
        res[name] = asyncio.run(run_model(url, suite["items"], a.max_tokens))
    sm = {n: summarize(r, settings.small_price_micros_per_1k if n == "small" else settings.large_price_micros_per_1k)
          for n, r in res.items()}
    d, lo, hi = paired_bootstrap([r["score"] for r in res["small"]], [r["score"] for r in res["large"]])
    health = {n: httpx.get(f"{u}/health").json() for n, u in (("small", a.small), ("large", a.large))}
    out = {"suite": suite["version"], "suite_sha256": hashlib.sha256(raw).hexdigest(), "items": len(suite["items"]),
           "models": health, "note": a.note, "summary": sm,
           "large_minus_small": {"mean": d, "ci95": [lo, hi]},
           "decision": ("prefer_large_justified" if lo > 0 else
                        "no_significant_quality_gain__prefer_small" if hi >= 0 else "small_better")}
    json.dump(out, open(os.path.join(a.out, "scores.json"), "w"), indent=1)
    with open(os.path.join(a.out, "review_sheet.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "family", "model", "prompt", "output", "auto_score", "human_score", "reviewer_note"])
        by_id = {it["id"]: it for it in suite["items"]}
        for n, rows in res.items():
            for r in rows:
                w.writerow([r["id"], r["family"], n, by_id[r["id"]]["prompt"], r["output"], r["score"], "", ""])
    print(json.dumps({k: out[k] for k in ("summary", "large_minus_small", "decision")}, indent=1))


if __name__ == "__main__":
    main()
