"""Investigation console API (plan item 38)."""
import asyncio

from tests.conftest import ADMIN, infer
from app.workers.backends import FAULTS


async def _traffic(client, make_tenant):
    tid, key = await make_tenant("standard")
    for _ in range(8):
        assert (await infer(client, key)).status_code == 200
    FAULTS["small"].fail_next = 2
    FAULTS["large"].fail_next = 2
    await infer(client, key)
    await infer(client, key)
    return tid, key


async def test_console_requires_admin(client):
    assert (await client.get("/analytics/timeseries")).status_code == 403
    assert (await client.get("/analytics/freshness", headers={"X-Admin-Key": "nope"})).status_code == 403
    r = await client.get("/console")
    assert r.status_code == 200 and "Performance Console" in r.text   # page itself holds no data


async def test_timeseries_decomposition_outcomes(client, make_tenant):
    tid, _ = await _traffic(client, make_tenant)
    ts = (await client.get("/analytics/timeseries?minutes=10&bucket_s=60", headers=ADMIN)).json()
    assert sum(p["completed"] for p in ts["points"]) >= 8
    assert all(p["p99"] >= p["p50"] for p in ts["points"] if p["p50"] is not None)
    dc = (await client.get("/analytics/decomposition?minutes=10", headers=ADMIN)).json()
    g = dc["groups"][0]
    assert abs(sum(v for v in g["share"].values()) - 1.0) < 1e-6
    oc = (await client.get(f"/analytics/outcomes?minutes=10&tenant={tid}", headers=ADMIN)).json()
    states = {o["state"] for o in oc["outcomes"]}
    assert "COMPLETED" in states and "FAILED" in states


async def test_filters_validate_input(client):
    for q in ("tier=platinum", "model=huge", "tenant=x';drop table x;--", "minutes=0"):
        assert (await client.get(f"/analytics/timeseries?{q}", headers=ADMIN)).status_code == 422, q


async def test_request_lookup_and_export(client, make_tenant):
    _, key = await make_tenant()
    rid = (await infer(client, key, "do not export me", 8)).json()["request_id"]
    d = (await client.get(f"/analytics/request/{rid}", headers=ADMIN)).json()
    assert d["state"] == "COMPLETED" and d["e2e_ms"] >= d["exec_ms"]
    csv_ = (await client.get("/analytics/export.csv?minutes=10", headers=ADMIN)).text
    assert rid in csv_ and "do not export me" not in csv_          # no prompts in exports
    assert (await client.get("/analytics/request/does-not-exist", headers=ADMIN)).status_code == 404


async def test_freshness_reports_backlog(client, make_tenant):
    _, key = await make_tenant()
    await infer(client, key)
    f = (await client.get("/analytics/freshness", headers=ADMIN)).json()
    assert f["outbox_backlog"] >= 1 and f["last_persisted"] is not None
