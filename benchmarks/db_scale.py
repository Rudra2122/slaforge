"""Query performance vs table size (plan item 23): EXPLAIN (ANALYZE, BUFFERS) of the queries
SLAForge actually issues, at 100k / 1M / 10M request_events (+ matching outbox, ledger,
reservations). Synthetic data: 1,000 tenants, 30 days, tier mix 20/50/30, 98% COMPLETED.

Usage: python benchmarks/db_scale.py --sizes 100000 1000000 10000000 --out results/db_scale/<label>
Each size gets a fresh database migrated to head, so index changes in migrations are
measured exactly as deployed.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

import sqlalchemy as sa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PG = "postgresql+psycopg2://slaforge:slaforge@localhost:5432"

GEN = """
INSERT INTO tenants_v2 (id, name, sla_tier, requests_per_minute, burst, max_tokens_per_request, max_concurrent)
SELECT 't' || g, 'tenant' || g, (ARRAY['realtime','standard','batch'])[1 + g % 3], 600, 600, 512, 8
FROM generate_series(1, 1000) g;
INSERT INTO tenant_billing_periods (tenant_id, period_start, period_end, budget_micros, settled_micros)
SELECT 't' || g, date_trunc('month', now())::date, (date_trunc('month', now()) + interval '1 month')::date,
       10000000000, 0 FROM generate_series(1, 1000) g;
INSERT INTO request_events (request_id, tenant_id, idempotency_key, payload_hash, tier, model, routing_reason,
    state, deadline_ms, received_at, admitted_at, persisted_at, e2e_ms, prompt_tokens, completion_tokens, charge_micros)
SELECT 'r' || g, 't' || (1 + (g * 7919) % 1000), CASE WHEN g % 4 = 0 THEN 'k' || g END, 'h',
       (ARRAY['realtime','standard','standard','standard','standard','batch','batch','batch','realtime','standard'])[1 + g % 10],
       CASE WHEN g % 3 = 0 THEN 'large' ELSE 'small' END, 'within_deadline',
       CASE WHEN g % 50 = 0 THEN 'FAILED' WHEN g % 997 = 0 THEN 'ADMITTED' ELSE 'COMPLETED' END,
       2000, now() - (g::float / :n) * interval '30 days', now() - (g::float / :n) * interval '30 days',
       now() - (g::float / :n) * interval '30 days', 5 + (g % 200), 20, 60, 16
FROM generate_series(1::bigint, :n) g;
INSERT INTO request_ledger (request_id, tenant_id, period_id, charge_micros, prompt_tokens, completion_tokens, model, pricing_version)
SELECT e.request_id, e.tenant_id, p.id, 16, 20, 60, e.model, 'v'
FROM request_events e JOIN tenant_billing_periods p USING (tenant_id) WHERE e.state = 'COMPLETED';
INSERT INTO budget_reservations (request_id, tenant_id, period_id, amount_micros, status, expires_at)
SELECT e.request_id, e.tenant_id, p.id, 20, CASE WHEN e.state='ADMITTED' THEN 'ACTIVE' WHEN e.state='COMPLETED' THEN 'SETTLED' ELSE 'RELEASED' END,
       e.received_at + interval '32 seconds'
FROM request_events e JOIN tenant_billing_periods p USING (tenant_id);
INSERT INTO outbox_events (event_id, event_type, payload, published_at)
SELECT 'e' || e.request_id, 'request.terminal', jsonb_build_object('request_id', e.request_id, 'tenant_id', e.tenant_id),
       e.persisted_at FROM request_events e WHERE e.state <> 'ADMITTED';
ANALYZE;
"""

QUERIES = {
    "tenant_usage_month": ("""
        SELECT count(*), count(*) FILTER (WHERE state='COMPLETED'),
               percentile_cont(0.95) WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED')
        FROM request_events WHERE tenant_id = 't42' AND received_at >= date_trunc('month', now())"""),
    "tenant_recent_100": ("""
        SELECT request_id, state, e2e_ms FROM request_events WHERE tenant_id = 't42'
        ORDER BY received_at DESC LIMIT 100"""),
    "idempotency_lookup": ("""
        SELECT request_id, state FROM request_events WHERE tenant_id = 't4' AND idempotency_key = 'k4000'"""),
    "slo_last_hour_by_tier": ("""
        SELECT tier, count(*), percentile_cont(0.99) WITHIN GROUP (ORDER BY e2e_ms)
        FROM request_events WHERE received_at >= now() - interval '1 hour' GROUP BY tier"""),
    "nonterminal_requests": ("""
        SELECT count(*) FROM request_events WHERE state IN ('ADMITTED','QUEUED','RUNNING')"""),
    "reconciler_expired_reservations": ("""
        SELECT request_id FROM budget_reservations WHERE status='ACTIVE' AND expires_at < now()
        ORDER BY expires_at LIMIT 500"""),
    "outbox_unpublished": ("""
        SELECT id FROM outbox_events WHERE published_at IS NULL ORDER BY id LIMIT 500"""),
    "recon_terminal_missing_outbox": ("""
        SELECT count(*) FROM request_events e
        WHERE e.state IN ('COMPLETED','FAILED','TIMED_OUT','CANCELLED','EXPIRED','REJECTED')
          AND NOT EXISTS (SELECT 1 FROM outbox_events o WHERE o.payload->>'request_id' = e.request_id)"""),
    "recon_missing_outbox_last_hour": ("""
        SELECT count(*) FROM request_events e
        WHERE e.received_at >= now() - interval '1 hour'
          AND e.state IN ('COMPLETED','FAILED','TIMED_OUT','CANCELLED','EXPIRED','REJECTED')
          AND NOT EXISTS (SELECT 1 FROM outbox_events o WHERE o.payload->>'request_id' = e.request_id)"""),
    "recon_settled_vs_ledger": ("""
        SELECT count(*) FROM tenant_billing_periods p LEFT JOIN
          (SELECT period_id, sum(charge_micros) c FROM request_ledger GROUP BY period_id) l ON l.period_id = p.id
        WHERE p.settled_micros <> COALESCE(l.c, 0)"""),
}


def nodes(plan: dict) -> list[str]:
    out = [plan["Node Type"] + (f" on {plan['Relation Name']}" if "Relation Name" in plan else "")
           + (f" using {plan['Index Name']}" if "Index Name" in plan else "")]
    for p in plan.get("Plans", []):
        out += nodes(p)
    return out


def run_size(n: int, label: str) -> dict:
    db = f"slaforge_scale_{n}"
    admin = sa.create_engine(f"{PG}/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(sa.text(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)"))
        c.execute(sa.text(f"CREATE DATABASE {db} OWNER slaforge"))
    admin.dispose()
    env = dict(os.environ, ALEMBIC_DATABASE_URL=f"{PG}/{db}")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True,
                   capture_output=True)
    eng = sa.create_engine(f"{PG}/{db}")
    t0 = time.time()
    with eng.begin() as c:
        c.execute(sa.text("SET LOCAL statement_timeout = 0"))
        for stmt in [s for s in GEN.split(";") if s.strip()]:
            c.execute(sa.text(stmt), {"n": n})
    gen_s = time.time() - t0
    res = {"rows": n, "generate_s": round(gen_s, 1), "queries": {}}
    with eng.connect() as c:
        c.execute(sa.text("SET statement_timeout = 0"))
        res["table_mb"] = {t: round(c.execute(sa.text(f"SELECT pg_total_relation_size('{t}')")).scalar() / 2**20, 1)
                           for t in ("request_events", "outbox_events", "request_ledger", "budget_reservations")}
        for name, q in QUERIES.items():
            times = []
            plan = None
            for _ in range(3):  # first run warms the cache; report median of 3
                r = c.execute(sa.text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + q)).scalar()
                plan = r[0]
                times.append(plan["Execution Time"])
            times.sort()
            res["queries"][name] = {"exec_ms_median": round(times[1], 3), "exec_ms_all": times,
                                    "plan": nodes(plan["Plan"]),
                                    "shared_hit": plan["Plan"].get("Shared Hit Blocks"),
                                    "shared_read": plan["Plan"].get("Shared Read Blocks")}
    eng.dispose()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", nargs="+", type=int, default=[100_000, 1_000_000, 10_000_000])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    rev = subprocess.run([sys.executable, "-m", "alembic", "heads"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    allres = {"git_commit": commit, "schema_head": rev, "sizes": []}
    for n in a.sizes:
        r = run_size(n, a.out)
        allres["sizes"].append(r)
        print(n, {k: v["exec_ms_median"] for k, v in r["queries"].items()}, flush=True)
        json.dump(allres, open(os.path.join(a.out, "db_scale.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
