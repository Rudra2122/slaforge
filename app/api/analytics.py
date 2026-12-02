"""Performance investigation API + console (plan item 38). Admin-only, read-only.

Goal: answer "why did performance change", not just "did it change":
  /analytics/timeseries     throughput, error rate, p50/p95/p99 per time bucket (filters)
  /analytics/decomposition  where the time goes: queue vs exec vs overhead per tier/model
  /analytics/outcomes       terminal states + error codes
  /analytics/request/{id}   one request: lifecycle timestamps, durations, trace_id, breach
  /analytics/freshness      is the data current? persistence lag, outbox backlog, analytics lag
  /analytics/export.csv     raw rows for offline analysis (no prompts / outputs)
  /analytics/runs           benchmark run directories (results/**/manifest.json)
  /analytics/runs/compare   per-tier deltas between two runs
  /console                  single-file HTML UI over the endpoints above
All SQL is parameterised; tenant/model/tier filters are validated against closed sets or UUID-ish ids.
"""
from __future__ import annotations

import csv
import glob
import io
import json
import os
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy import text

from app import db as dbm
from app.api.deps import err, require_admin

router = APIRouter(prefix="/analytics", tags=["analytics"], dependencies=[Depends(require_admin)])
console = APIRouter(tags=["analytics"])
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")


def _window(since: str | None, until: str | None, minutes: int) -> tuple[datetime, datetime]:
    u = datetime.fromisoformat(until) if until else datetime.now(timezone.utc)
    s = datetime.fromisoformat(since) if since else u - timedelta(minutes=minutes)
    if s.tzinfo is None:
        s = s.replace(tzinfo=timezone.utc)
    if u.tzinfo is None:
        u = u.replace(tzinfo=timezone.utc)
    if u <= s or (u - s) > timedelta(days=31):
        raise err(422, "bad_window", "window must be positive and <= 31 days")
    return s, u


def _filters(tier, tenant, model) -> tuple[str, dict]:
    clauses, p = [], {}
    if tier:
        if tier not in ("realtime", "standard", "batch"):
            raise err(422, "bad_tier")
        clauses.append("tier = :tier"); p["tier"] = tier
    if tenant:
        if not _ID.match(tenant):
            raise err(422, "bad_tenant")
        clauses.append("tenant_id = :tenant"); p["tenant"] = tenant
    if model:
        if model not in ("small", "large"):
            raise err(422, "bad_model")
        clauses.append("model = :model"); p["model"] = model
    return ("".join(f" AND {c}" for c in clauses)), p


@router.get("/timeseries")
async def timeseries(since: str | None = None, until: str | None = None, minutes: int = Query(60, ge=1, le=44640),
                     bucket_s: int = Query(60, ge=1, le=86400), tier: str | None = None, tenant: str | None = None,
                     model: str | None = None):
    s, u = _window(since, until, minutes)
    f, p = _filters(tier, tenant, model)
    q = text(f"""
        SELECT to_timestamp(floor(extract(epoch FROM received_at) / :b) * :b) AS t,
               count(*) AS admitted,
               count(*) FILTER (WHERE state='COMPLETED') AS completed,
               count(*) FILTER (WHERE state IN ('FAILED','TIMED_OUT','EXPIRED','REJECTED')) AS failed,
               percentile_cont(0.5)  WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED') AS p50,
               percentile_cont(0.95) WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED') AS p95,
               percentile_cont(0.99) WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED') AS p99
        FROM request_events WHERE received_at >= :s AND received_at < :u {f}
        GROUP BY 1 ORDER BY 1""")
    async with dbm.SessionLocal() as ses:
        rows = (await ses.execute(q, {"s": s, "u": u, "b": bucket_s, **p})).mappings().all()
    return {"since": s.isoformat(), "until": u.isoformat(), "bucket_s": bucket_s,
            "points": [{**dict(r), "t": r["t"].isoformat(), "rps": r["completed"] / bucket_s} for r in rows]}


@router.get("/decomposition")
async def decomposition(since: str | None = None, until: str | None = None, minutes: int = Query(60, ge=1, le=44640),
                        tier: str | None = None, tenant: str | None = None, model: str | None = None):
    s, u = _window(since, until, minutes)
    f, p = _filters(tier, tenant, model)
    q = text(f"""
        SELECT tier, model, count(*) AS n,
               avg(e2e_ms) AS e2e_mean, avg(queue_ms) AS queue_mean, avg(exec_ms) AS exec_mean,
               avg(e2e_ms - COALESCE(queue_ms,0) - COALESCE(exec_ms,0)) AS overhead_mean,
               percentile_cont(0.95) WITHIN GROUP (ORDER BY queue_ms) AS queue_p95,
               percentile_cont(0.95) WITHIN GROUP (ORDER BY exec_ms) AS exec_p95,
               percentile_cont(0.95) WITHIN GROUP (ORDER BY e2e_ms) AS e2e_p95
        FROM request_events WHERE state='COMPLETED' AND received_at >= :s AND received_at < :u {f}
        GROUP BY tier, model ORDER BY tier, model""")
    async with dbm.SessionLocal() as ses:
        rows = (await ses.execute(q, {"s": s, "u": u, **p})).mappings().all()
    out = []
    for r in rows:
        d = dict(r)
        tot = d["e2e_mean"] or 0
        d["share"] = {k: (d[f"{k}_mean"] or 0) / tot if tot else None for k in ("queue", "exec", "overhead")}
        out.append(d)
    return {"definition": "overhead = e2e - queue - exec (auth, admission, reserve, complete, app code)",
            "groups": out}


@router.get("/outcomes")
async def outcomes(since: str | None = None, until: str | None = None, minutes: int = Query(60, ge=1, le=44640),
                   tier: str | None = None, tenant: str | None = None, model: str | None = None):
    s, u = _window(since, until, minutes)
    f, p = _filters(tier, tenant, model)
    q = text(f"""SELECT tier, state, COALESCE(error_code,'') AS error_code, count(*) AS n FROM request_events
                 WHERE received_at >= :s AND received_at < :u {f} GROUP BY 1,2,3 ORDER BY n DESC""")
    async with dbm.SessionLocal() as ses:
        rows = (await ses.execute(q, {"s": s, "u": u, **p})).mappings().all()
        breaches = (await ses.execute(text(
            "SELECT tier, kind, count(*) n FROM sla_breaches WHERE created_at >= :s AND created_at < :u GROUP BY 1,2"),
            {"s": s, "u": u})).mappings().all()
    return {"outcomes": [dict(r) for r in rows], "sla_breaches": [dict(b) for b in breaches]}


@router.get("/request/{request_id}")
async def request_detail(request_id: str):
    if not _ID.match(request_id):
        raise err(422, "bad_request_id")
    async with dbm.SessionLocal() as ses:
        r = (await ses.execute(text("""
            SELECT request_id, tenant_id, tier, model, routing_reason, state, error_code, deadline_ms, trace_id,
                   received_at, admitted_at, queued_at, execution_started_at, execution_completed_at, persisted_at,
                   e2e_ms, queue_ms, exec_ms, prompt_tokens, completion_tokens, charge_micros
            FROM request_events WHERE request_id = :r"""), {"r": request_id})).mappings().first()
        if not r:
            raise err(404, "not_found")
        b = (await ses.execute(text("SELECT kind, deadline_ms, observed_ms FROM sla_breaches WHERE request_id=:r"),
                               {"r": request_id})).mappings().first()
    d = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in dict(r).items()}
    d["breach"] = dict(b) if b else None
    d["trace_url"] = (os.environ.get("TRACE_UI_URL", "").rstrip("/") + "/" + d["trace_id"]) \
        if d.get("trace_id") and os.environ.get("TRACE_UI_URL") else None
    return d


@router.get("/freshness")
async def freshness():
    async with dbm.SessionLocal() as ses:
        r = (await ses.execute(text("""
            SELECT (SELECT max(persisted_at) FROM request_events) AS last_persisted,
                   (SELECT count(*) FROM outbox_events WHERE published_at IS NULL) AS outbox_backlog,
                   (SELECT min(created_at) FROM outbox_events WHERE published_at IS NULL) AS oldest_unpublished,
                   (SELECT max(ingested_at) FROM request_analytics) AS last_analytics_ingest,
                   (SELECT count(*) FROM dead_letter_events) AS dead_letters""" ))).mappings().first()
    now = datetime.now(timezone.utc)
    d = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in dict(r).items()}
    d["oldest_unpublished_age_s"] = (now - r["oldest_unpublished"]).total_seconds() if r["oldest_unpublished"] else 0
    # How far analytics trails the ledger. Ingest normally happens just AFTER persist, so the raw
    # difference is negative when analytics is caught up; that means "no lag", not negative lag.
    d["analytics_lag_s"] = (max(0.0, (r["last_persisted"] - r["last_analytics_ingest"]).total_seconds())
                            if r["last_persisted"] and r["last_analytics_ingest"] else None)
    d["stale"] = d["oldest_unpublished_age_s"] > 60
    return d


@router.get("/export.csv")
async def export(since: str | None = None, until: str | None = None, minutes: int = Query(60, ge=1, le=44640),
                 tier: str | None = None, tenant: str | None = None, model: str | None = None,
                 limit: int = Query(100_000, ge=1, le=1_000_000)):
    s, u = _window(since, until, minutes)
    f, p = _filters(tier, tenant, model)
    cols = ["request_id", "tenant_id", "tier", "model", "routing_reason", "state", "error_code", "received_at",
            "e2e_ms", "queue_ms", "exec_ms", "prompt_tokens", "completion_tokens", "charge_micros", "trace_id"]
    async with dbm.SessionLocal() as ses:
        rows = (await ses.execute(text(f"SELECT {', '.join(cols)} FROM request_events WHERE received_at >= :s "
                                       f"AND received_at < :u {f} ORDER BY received_at LIMIT :lim"),
                                  {"s": s, "u": u, "lim": limit, **p})).all()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    w.writerows(rows)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=request_events.csv"})


def _runs() -> dict[str, str]:
    out = {}
    for m in glob.glob(os.path.join(ROOT, "results", "**", "manifest.json"), recursive=True):
        d = os.path.dirname(m)
        out[os.path.basename(d)] = d
    return out


@router.get("/runs")
async def runs():
    res = []
    for rid, d in sorted(_runs().items()):
        try:
            m = json.load(open(os.path.join(d, "manifest.json")))
        except (OSError, json.JSONDecodeError):
            continue
        res.append({"run_id": rid, "label": m.get("label"), "valid": m.get("valid"), "commit": m.get("git_commit", "")[:10],
                    "backend_mode": m.get("backend_mode"), "dir": os.path.relpath(d, ROOT)})
    return {"runs": res}


@router.get("/runs/compare")
async def compare(a: str, b: str):
    from analytics_agent.tools import compare_runs
    rs = _runs()
    if a not in rs or b not in rs:
        raise err(404, "run_not_found")
    return compare_runs(rs[a], rs[b])


@console.get("/console", response_class=HTMLResponse)
async def console_page():
    return open(os.path.join(ROOT, "analytics", "console.html")).read()
