"""Test harness: REAL Postgres + REAL Redis (mocks cannot establish Lua atomicity,
row-lock behaviour or crash recovery). Configure with TEST_DATABASE_URL /
TEST_REDIS_URL; defaults match docker-compose and CircleCI service containers."""
from __future__ import annotations

import os
import subprocess
import sys

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://slaforge:slaforge@localhost:5432/slaforge_test")
TEST_REDIS = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")
os.environ.update({
    "DATABASE_URL": TEST_DB, "REDIS_URL": TEST_REDIS,
    "ADMIN_API_KEY": "test-admin-key-0123456789", "API_KEY_PEPPER": "test-pepper",
    "BACKEND_MODE": "simulated", "SIM_SEED": "7", "API_WORKERS": "1", "DB_POOL_SIZE": "10",
    "DB_MAX_OVERFLOW": "5", "AUTH_CACHE_TTL_S": "30", "ROUTER_MIN_SAMPLES": "5",
    "SIM_SMALL_DECODE_MS_PER_TOK": "0.05", "SIM_LARGE_DECODE_MS_PER_TOK": "0.1",
    "CONSUMER_CLAIM_IDLE_MS": "50", "BREAKER_OPEN_S": "0.3",
})
os.environ.pop("PROMETHEUS_MULTIPROC_DIR", None)

import pytest  # noqa: E402
from sqlalchemy import text  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADMIN = {"X-Admin-Key": "test-admin-key-0123456789"}
TABLES = ("request_analytics", "dead_letter_events", "outbox_events", "request_ledger", "sla_breaches",
          "budget_reservations", "request_events", "tenant_billing_periods", "api_keys", "tenants_v2")


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: spawns processes / long running")
    sync = TEST_DB.replace("+asyncpg", "+psycopg2")
    env = dict(os.environ, ALEMBIC_DATABASE_URL=sync)
    import sqlalchemy as sa
    eng = sa.create_engine(sync)
    with eng.begin() as c:
        c.execute(sa.text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    eng.dispose()
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"alembic failed:\n{r.stderr}")


@pytest.fixture(autouse=True)
async def clean():
    from app import db as dbm
    from app import redis_client
    from app.workers.backends import FAULTS
    for f in FAULTS.values():
        f.reset()
    async with dbm.engine.begin() as c:
        await c.execute(text(f"TRUNCATE {', '.join(TABLES)} CASCADE"))
    await redis_client.get_redis().flushdb()
    yield


@pytest.fixture
async def client():
    import httpx
    from app.main import app
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            yield c


@pytest.fixture
def make_tenant(client):
    async def _make(tier="standard", rpm=6000, budget="100", **kw):
        body = {"name": f"t-{tier}", "sla_tier": tier, "requests_per_minute": rpm,
                "monthly_budget_usd": str(budget), **kw}
        r = await client.post("/admin/tenants", json=body, headers=ADMIN)
        assert r.status_code == 201, r.text
        d = r.json()
        return d["tenant"]["id"], d["api_key"]
    return _make


async def infer(client, key, prompt="hello world", max_tokens=16, idem=None, **kw):
    h = {"X-API-Key": key}
    if idem:
        h["Idempotency-Key"] = idem
    return await client.post("/v2/inference", json={"prompt": prompt, "max_tokens": max_tokens, **kw}, headers=h)


async def recon():
    from app import db as dbm
    from app.accounting.ledger import reconciliation_report
    async with dbm.SessionLocal() as s:
        return await reconciliation_report(s)


async def scalar(sql, **p):
    from app import db as dbm
    async with dbm.SessionLocal() as s:
        return (await s.execute(text(sql), p)).scalar()
