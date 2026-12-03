"""Disaster-recovery drill (plan item 21). Tests restoration, not just backup config.

  1. populate: real load through the full stack (run_bench, --db slaforge_drill)
  2. fingerprint: per-table counts, ledger sha256 (ordered request_id,charge), period
     balances, reconciliation invariants
  3. backup:  pg_dump -Fc                         (timed; size recorded)
  4. disaster: DROP DATABASE
  5. restore: CREATE DATABASE + pg_restore        (timed = measured RTO for this size)
  6. verify:  fingerprints identical, invariants hold, alembic head, API /health/ready = 200,
              a new tenant + inference succeeds and the ledger still reconciles
  7. Redis loss: FLUSHDB -> API still serves (auth falls back to PG, buckets refill),
              persistence worker recreates its consumer group
  8. Redis restart: XADD N entries, SHUTDOWN, restart with the same AOF config -> XLEN == N
RPO for Postgres = time since the last dump (or last WAL segment with archiving, which this
single-node setup does NOT configure) — stated in the report, not measured.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

import httpx
import sqlalchemy as sa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _pgbin() -> str:
    """PGBIN env > pg_dump on PATH (Homebrew: /opt/homebrew/opt/postgresql@16/bin) > Debian path."""
    import shutil
    if os.environ.get("PGBIN"):
        return os.environ["PGBIN"]
    for cand in (shutil.which("pg_dump"), "/opt/homebrew/opt/postgresql@16/bin/pg_dump",
                 "/usr/local/opt/postgresql@16/bin/pg_dump", "/usr/lib/postgresql/16/bin/pg_dump"):
        if cand and os.path.exists(cand):
            return os.path.dirname(cand)
    raise SystemExit("pg_dump not found: set PGBIN to the directory containing pg_dump/pg_restore")


PGBIN = _pgbin()
PGURL = "postgresql+psycopg2://slaforge:slaforge@localhost:5432"
DB = "slaforge_drill"
REDIS = "redis://localhost:6379/5"

INVARIANTS = {
    "invariant_violations": "SELECT count(*) FROM tenant_billing_periods WHERE settled_micros+reserved_micros>budget_micros",
    "completed_without_ledger": """SELECT count(*) FROM request_events e LEFT JOIN request_ledger l USING (request_id)
                                   WHERE e.state='COMPLETED' AND l.request_id IS NULL""",
    "settled_vs_ledger": """SELECT count(*) FROM tenant_billing_periods p LEFT JOIN (SELECT period_id, sum(charge_micros) c
                            FROM request_ledger GROUP BY period_id) l ON l.period_id=p.id WHERE p.settled_micros<>COALESCE(l.c,0)""",
    "nonterminal": "SELECT count(*) FROM request_events WHERE state IN ('ADMITTED','QUEUED','RUNNING')",
}


def fingerprint(eng) -> dict:
    with eng.connect() as c:
        tables = [r[0] for r in c.execute(sa.text(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1"))]
        counts = {t: c.execute(sa.text(f'SELECT count(*) FROM "{t}"')).scalar() for t in tables}
        h = hashlib.sha256()
        for rid, ch in c.execute(sa.text("SELECT request_id, charge_micros FROM request_ledger ORDER BY request_id")):
            h.update(f"{rid}:{ch}\n".encode())
        periods = [list(r) for r in c.execute(sa.text(
            "SELECT tenant_id, period_start::text, budget_micros, settled_micros, reserved_micros "
            "FROM tenant_billing_periods ORDER BY tenant_id, period_start"))]
        inv = {k: c.execute(sa.text(q)).scalar() for k, q in INVARIANTS.items()}
        ver = c.execute(sa.text("SELECT version_num FROM alembic_version")).scalar()
    return {"counts": counts, "ledger_sha256": h.hexdigest(), "periods_sha256":
            hashlib.sha256(json.dumps(periods).encode()).hexdigest(), "invariants": inv, "alembic": ver}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "restore_drill"))
    ap.add_argument("--populate-seconds", type=int, default=20)
    a = ap.parse_args()
    out = os.path.join(a.out, datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    os.makedirs(out)
    rep = {"started": datetime.now(timezone.utc).isoformat(), "steps": {}}

    # 1 populate
    r = subprocess.run([sys.executable, "benchmarks/run_bench.py", "--target", "v2", "--label", "drill_populate",
                        "--rate", "realtime=20", "--rate", "standard=40", "--rate", "batch=20",
                        "--duration", str(a.populate_seconds), "--db", DB, "--redis", "redis://localhost:6379/5",
                        "--port", "8190", "--out-root", out], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    eng = sa.create_engine(f"{PGURL}/{DB}")
    before = fingerprint(eng)
    eng.dispose()
    rep["steps"]["populate"] = {"rows": before["counts"]}

    # 3 backup
    dump = os.path.join(out, "slaforge.dump")
    t0 = time.monotonic()
    subprocess.run([f"{PGBIN}/pg_dump", "-Fc", "-h", "localhost", "-U", "slaforge", "-f", dump, DB], check=True,
                   env=dict(os.environ, PGPASSWORD="slaforge"))
    rep["steps"]["backup"] = {"seconds": round(time.monotonic() - t0, 3), "bytes": os.path.getsize(dump)}

    # 4 disaster
    admin = sa.create_engine(f"{PGURL}/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(sa.text(f"DROP DATABASE {DB} WITH (FORCE)"))
    rep["steps"]["disaster"] = "DROP DATABASE"

    # 5 restore
    t0 = time.monotonic()
    with admin.connect() as c:
        c.execute(sa.text(f"CREATE DATABASE {DB} OWNER slaforge"))
    subprocess.run([f"{PGBIN}/pg_restore", "-h", "localhost", "-U", "slaforge", "-d", DB, "--no-owner", dump],
                   check=True, env=dict(os.environ, PGPASSWORD="slaforge"))
    rep["steps"]["restore"] = {"seconds_rto_measured": round(time.monotonic() - t0, 3)}
    admin.dispose()

    # 6 verify
    eng = sa.create_engine(f"{PGURL}/{DB}")
    after = fingerprint(eng)
    eng.dispose()
    checks = {"counts_equal": before["counts"] == after["counts"],
              "ledger_hash_equal": before["ledger_sha256"] == after["ledger_sha256"],
              "period_balances_equal": before["periods_sha256"] == after["periods_sha256"],
              "invariants_hold": all(v == 0 for v in after["invariants"].values()),
              "schema_version": after["alembic"]}
    env = dict(os.environ, DATABASE_URL=f"postgresql+asyncpg://slaforge:slaforge@localhost:5432/{DB}",
               REDIS_URL=REDIS, ADMIN_API_KEY="drill-admin", API_KEY_PEPPER="bench-pepper", API_WORKERS="1",
               LOG_LEVEL="WARNING")
    env.pop("PROMETHEUS_MULTIPROC_DIR", None)
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8191"], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try:
                if httpx.get("http://127.0.0.1:8191/health/ready", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        checks["api_ready_on_restored_db"] = httpx.get("http://127.0.0.1:8191/health/ready").status_code == 200
        t = httpx.post("http://127.0.0.1:8191/admin/tenants", headers={"X-Admin-Key": "drill-admin"},
                       json={"name": "post-restore", "sla_tier": "standard"}).json()
        key = t["api_key"]
        ok = httpx.post("http://127.0.0.1:8191/v2/inference", headers={"X-API-Key": key},
                        json={"prompt": "after restore", "max_tokens": 8}).status_code
        checks["inference_after_restore"] = ok == 200
        # 7 Redis loss
        subprocess.run(["redis-cli", "-u", REDIS, "flushdb"], check=True, capture_output=True)
        ok2 = httpx.post("http://127.0.0.1:8191/v2/inference", headers={"X-API-Key": key},
                         json={"prompt": "after redis loss", "max_tokens": 8}).status_code
        checks["inference_after_redis_flush"] = ok2 == 200
        recon = httpx.get("http://127.0.0.1:8191/admin/reconciliation", headers={"X-Admin-Key": "drill-admin"}).json()
        checks["ledger_reconciles_after_restore_and_redis_loss"] = recon.get("ok") is True
    finally:
        api.terminate()
        api.wait(20)
    pr = subprocess.run([sys.executable, "-c", (
        "import asyncio,os;from app.persistence import worker as W\n"
        "async def m():\n await W.ensure_group(); n=await W.publish_outbox(); c=await W.consume_once('drill',10);"
        " print(n, c.get('inserted',0)+c.get('duplicate',0))\nasyncio.run(m())")],
        cwd=ROOT, env=env, capture_output=True, text=True)
    checks["persistence_recovers_after_redis_loss"] = pr.returncode == 0 and pr.stdout.split()[0] == pr.stdout.split()[1]

    # 8 Redis restart durability (AOF)
    r = subprocess.run(["redis-cli", "-u", REDIS, "eval",
                        "for i=1,1000 do redis.call('XADD','drill:aof','*','i',i) end return redis.call('XLEN','drill:aof')",
                        "0"], capture_output=True, text=True)
    cfg = {k: subprocess.run(["redis-cli", "config", "get", k], capture_output=True, text=True).stdout.split()[1]
           for k in ("appendonly", "dir", "appendfsync")}
    t0 = time.monotonic()
    subprocess.run(["redis-cli", "shutdown"], capture_output=True)
    time.sleep(0.5)
    subprocess.run(["redis-server", "--daemonize", "yes", "--port", "6379", "--appendonly", cfg["appendonly"],
                    "--appendfsync", cfg["appendfsync"], "--dir", cfg["dir"]], check=True)
    for _ in range(50):
        if subprocess.run(["redis-cli", "ping"], capture_output=True, text=True).stdout.strip() == "PONG":
            break
        time.sleep(0.1)
    xlen = int(subprocess.run(["redis-cli", "-u", REDIS, "xlen", "drill:aof"], capture_output=True, text=True).stdout)
    checks["redis_restart_stream_preserved"] = xlen == 1000
    rep["steps"]["redis_restart"] = {"config": cfg, "xlen_before": int(r.stdout or 0), "xlen_after": xlen,
                                     "restart_seconds": round(time.monotonic() - t0, 2),
                                     "note": "graceful SHUTDOWN (fsyncs). A kill -9 with appendfsync=everysec can lose up to ~1 s."}
    subprocess.run(["redis-cli", "-u", REDIS, "del", "drill:aof"], capture_output=True)

    rep["before"], rep["after"], rep["checks"] = before, after, checks
    rep["passed"] = all(v is True or k == "schema_version" for k, v in checks.items())
    rep["rpo"] = ("Postgres: data since the last pg_dump (no WAL archiving configured on this single node). "
                  "Redis stream: <=1 s with appendfsync=everysec on crash; outcomes are also in Postgres.")
    os.remove(dump)  # don't ship a database dump in results
    json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1)
    print(json.dumps({"passed": rep["passed"], "checks": checks, "backup": rep["steps"]["backup"],
                      "restore": rep["steps"]["restore"]}, indent=1))
    sys.exit(0 if rep["passed"] else 1)


if __name__ == "__main__":
    main()
