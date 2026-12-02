"""Negative security tests: every case must fail securely."""
import asyncio

from app import redis_client
from app.auth import service
from tests.conftest import ADMIN, infer


async def test_admin_endpoints_require_admin_key(client, make_tenant):
    tid, key = await make_tenant()
    body = {"name": "evil"}
    assert (await client.post("/admin/tenants", json=body)).status_code == 403
    assert (await client.post("/admin/tenants", json=body, headers={"X-Admin-Key": "wrong"})).status_code == 403
    # a tenant credential is not an admin credential
    assert (await client.post("/admin/tenants", json=body, headers={"X-Admin-Key": key})).status_code == 403
    assert (await client.get(f"/admin/tenants/{tid}", headers={"X-API-Key": key})).status_code == 403
    assert (await client.get(f"/admin/tenants/{tid}/usage")).status_code == 403


async def test_v1_unauthenticated_routes_are_gone(client, make_tenant):
    tid, _ = await make_tenant()
    assert (await client.get(f"/tenants/{tid}")).status_code in (401, 404, 405)
    assert (await client.get(f"/tenants/{tid}/usage")).status_code in (401, 404, 405)
    assert (await client.post("/tenants/", json={"name": "x"})).status_code in (401, 404, 405)


async def test_cross_tenant_access_impossible(client, make_tenant):
    a, ka = await make_tenant()
    b, kb = await make_tenant()
    me = (await client.get("/tenants/me", headers={"X-API-Key": ka})).json()
    assert me["id"] == a
    usage = (await client.get("/tenants/me/usage", headers={"X-API-Key": kb})).json()
    assert usage["tenant_id"] == b


async def test_credentials_never_returned_after_creation(client, make_tenant):
    tid, key = await make_tenant()
    for r in (await client.get("/tenants/me", headers={"X-API-Key": key}),
              await client.get(f"/admin/tenants/{tid}", headers=ADMIN),
              await client.get("/tenants/me/usage", headers={"X-API-Key": key})):
        assert key not in r.text and "api_key" not in r.text and "digest" not in r.text


async def test_plaintext_key_never_stored_in_postgres_or_redis(client, make_tenant):
    from tests.conftest import scalar
    tid, key = await make_tenant()
    await infer(client, key)
    assert await scalar("SELECT count(*) FROM api_keys WHERE key_digest=:k OR key_prefix=:k", k=key) == 0
    r = redis_client.get_redis()
    for k in await r.keys("*"):
        assert key not in k
        if await r.type(k) == "string":
            assert key not in (await r.get(k) or "")


async def test_missing_invalid_keys(client):
    assert (await client.post("/v2/inference", json={"prompt": "x"})).status_code == 401
    r = await client.post("/v2/inference", json={"prompt": "x"}, headers={"X-API-Key": "sf2_nope"})
    assert r.status_code == 401 and r.json()["detail"]["error"] == "invalid_api_key"


async def test_revoked_key_rejected_immediately_even_when_cached(client, make_tenant):
    tid, key = await make_tenant()
    assert (await infer(client, key)).status_code == 200  # populates auth cache
    rot = (await client.post(f"/admin/tenants/{tid}/keys/rotate", headers=ADMIN)).json()
    assert (await infer(client, key)).status_code == 401
    assert (await infer(client, rot["api_key"])).status_code == 200


async def test_inactive_tenant_with_cached_credentials(client, make_tenant):
    tid, key = await make_tenant()
    assert (await infer(client, key)).status_code == 200
    assert (await client.post(f"/admin/tenants/{tid}/deactivate", headers=ADMIN)).status_code == 200
    assert (await infer(client, key)).status_code == 401


async def test_revoke_single_key(client, make_tenant):
    tid, key = await make_tenant()
    r = await client.post(f"/admin/tenants/{tid}/keys/rotate", headers=ADMIN)
    new = r.json()
    assert (await client.post(f"/admin/keys/{new['key_id']}/revoke", headers=ADMIN)).status_code == 200
    assert (await infer(client, new["api_key"])).status_code == 401


async def test_self_rotation_during_concurrent_requests(client, make_tenant):
    tid, key = await make_tenant(max_concurrent=100)
    reqs = [infer(client, key) for _ in range(20)]
    rot = client.post("/tenants/me/keys/rotate", headers={"X-API-Key": key})
    res = await asyncio.gather(rot, *reqs)
    assert res[0].status_code == 200
    assert {r.status_code for r in res[1:]} <= {200, 401}  # each request either old-valid or rejected; never 500
    assert (await infer(client, key)).status_code == 401
    assert (await infer(client, res[0].json()["api_key"])).status_code == 200


async def test_auth_cache_hit_does_zero_db_queries(client, make_tenant):
    _, key = await make_tenant()
    await infer(client, key)
    before = service.DB_LOOKUPS["n"]
    for _ in range(20):
        await infer(client, key)
    assert service.DB_LOOKUPS["n"] == before, "V1 queried Postgres on every cache hit"


async def test_strict_revocation_mode_bypasses_cache(client, make_tenant, monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "strict_revocation", True)
    _, key = await make_tenant()
    before = service.DB_LOOKUPS["n"]
    await infer(client, key)
    await infer(client, key)
    assert service.DB_LOOKUPS["n"] == before + 2


async def test_stale_cache_write_back_after_rotation_is_rejected(client, make_tenant):
    """Deterministic replay of the race seen on the M3: a reader fetched the principal from
    Postgres BEFORE rotation committed and writes it into the cache AFTER invalidation."""
    from app.auth import service
    from app.auth.keys import digest
    tid, key = await make_tenant()
    stale = await service._from_db(digest(key))                    # 1. read before rotation
    rot = await client.post(f"/admin/tenants/{tid}/keys/rotate", headers=ADMIN)   # 2. rotate + invalidate
    assert rot.status_code == 200
    await service._cache_put(redis_client.get_redis(), digest(key), stale)          # 3. stale write-back
    assert (await infer(client, key)).status_code == 401                          # 4. old key still dead
    assert (await infer(client, rot.json()["api_key"])).status_code == 200
