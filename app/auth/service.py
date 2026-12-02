"""Authentication with a versioned authorization cache.

V1 claimed "a Redis cache hit eliminates PostgreSQL access", but the hit path still
ran `db.query(Tenant).filter(Tenant.id == tenant_id)` — every request touched
Postgres. Under 900 users that, plus 4 x (20+40) pools, produced the
"too many clients" 500s (results/v1_failure_repro). The cache also never checked
whether the key had been revoked or the tenant deactivated.

V2 cache entry, keyed by the key DIGEST (never the raw key):
  {tenant_id, key_id, credential_version, active, tier, quotas..., policy_version}
  * hit  => zero Postgres queries
  * miss => one indexed query, then SETEX with a bounded TTL
  * revoke/rotate/deactivate => DB commit, then explicit DEL of that tenant's
    cached digests. A concurrent miss can re-populate a stale entry in the gap,
    so the worst-case revocation propagation is auth_cache_ttl_s (documented).
  * strict_revocation=True => skip the cache, always authoritative.
Budget is NOT cached here; budget is only ever read inside the reservation txn.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from redis.exceptions import RedisError
from sqlalchemy import text

from app import db as dbm
from app import redis_client
from app.auth.keys import digest
from app.config import settings

CACHE_PREFIX = "{sf}:auth:"


@dataclass
class Principal:
    tenant_id: str
    key_id: str
    credential_version: int
    policy_version: int
    active: bool
    tier: str
    requests_per_minute: int
    burst: int
    tokens_per_minute: int
    max_tokens_per_request: int
    max_concurrent: int


class AuthError(Exception):
    pass


class AuthUnavailable(Exception):
    pass


# Counter for tests/metrics: how many auth lookups hit Postgres in this process.
DB_LOOKUPS = {"n": 0}

_Q = text("""
SELECT k.id AS key_id, t.id AS tenant_id, t.credential_version, t.policy_version, t.is_active,
       t.sla_tier, t.requests_per_minute, t.burst, t.tokens_per_minute, t.max_tokens_per_request,
       t.max_concurrent
FROM api_keys k JOIN tenants_v2 t ON t.id = k.tenant_id
WHERE k.key_digest = :d AND k.revoked_at IS NULL AND (k.expires_at IS NULL OR k.expires_at > now())
""")


async def _from_db(d: str) -> Principal | None:
    DB_LOOKUPS["n"] += 1
    try:
        async with dbm.SessionLocal() as s:
            r = (await s.execute(_Q, {"d": d})).mappings().first()
    except Exception as e:  # noqa: BLE001 - any DB failure => controlled 503
        raise AuthUnavailable(str(e)) from e
    if not r:
        return None
    return Principal(tenant_id=r["tenant_id"], key_id=r["key_id"],
                     credential_version=r["credential_version"], policy_version=r["policy_version"],
                     active=r["is_active"], tier=r["sla_tier"], requests_per_minute=r["requests_per_minute"],
                     burst=r["burst"], tokens_per_minute=r["tokens_per_minute"],
                     max_tokens_per_request=r["max_tokens_per_request"], max_concurrent=r["max_concurrent"])


CREDVER_PREFIX = "{sf}:credver:"

# A cache entry is only valid if its credential_version equals the tenant's CURRENT version,
# checked atomically with the read (one round trip). This closes the race found on the M3:
# a request that read Postgres just BEFORE a rotation committed could write the old (still
# valid) principal back into the cache AFTER invalidation, keeping a revoked key alive for
# up to the TTL. A stale write-back now carries an old version and is ignored.
_LUA_GET = """
local v = redis.call('GET', KEYS[1])
if not v then return false end
local p = cjson.decode(v)
local cur = redis.call('GET', ARGV[1] .. p['tenant_id'])
if (not cur) or tonumber(cur) ~= tonumber(p['credential_version']) then return false end
return v
"""
# credver only ever moves forward: max(existing, new). A stale reader can never lower it.
_LUA_BUMP = """
local cur = tonumber(redis.call('GET', KEYS[1]) or '0')
local new = tonumber(ARGV[1])
if new > cur then redis.call('SET', KEYS[1], new) return new end
return cur
"""


async def _cache_get(r, d: str) -> str | None:
    return await r.eval(_LUA_GET, 1, CACHE_PREFIX + d, CREDVER_PREFIX)


async def _cache_put(r, d: str, p: Principal) -> None:
    await r.eval(_LUA_BUMP, 1, CREDVER_PREFIX + p.tenant_id, p.credential_version)
    await r.set(CACHE_PREFIX + d, json.dumps(asdict(p)), ex=settings.auth_cache_ttl_s)
    await r.sadd(f"{{sf}}:authkeys:{p.tenant_id}", d)
    await r.expire(f"{{sf}}:authkeys:{p.tenant_id}", settings.auth_cache_ttl_s * 4)


async def authenticate(api_key: str) -> Principal:
    if not api_key or len(api_key) > 200:
        raise AuthError("invalid")
    d = digest(api_key)
    r = redis_client.get_redis()
    if not settings.strict_revocation:
        try:
            cached = await _cache_get(r, d)
        except (RedisError, OSError):
            cached = None  # cache is an optimisation; fall through to the authoritative store
        if cached:
            p = Principal(**json.loads(cached))
            if not p.active:
                raise AuthError("inactive")
            return p
    p = await _from_db(d)
    if p is None:
        raise AuthError("invalid")
    if not settings.strict_revocation:
        try:
            await _cache_put(r, d, p)
        except (RedisError, OSError):
            pass
    if not p.active:
        raise AuthError("inactive")
    return p


async def invalidate_tenant(tenant_id: str, new_credential_version: int | None = None) -> None:
    """Call AFTER the DB commit that revoked/rotated/deactivated, with the new version.
    Bumping the version makes every older cache entry (including ones written back later by
    in-flight stale readers) invalid. If Redis is unreachable here, stale entries can live
    until their TTL (documented; STRICT_REVOCATION=true removes the cache)."""
    r = redis_client.get_redis()
    try:
        if new_credential_version is not None:
            await r.eval(_LUA_BUMP, 1, CREDVER_PREFIX + tenant_id, new_credential_version)
        idx = f"{{sf}}:authkeys:{tenant_id}"
        ds = await r.smembers(idx)
        if ds:
            await r.delete(*[CACHE_PREFIX + d for d in ds])
        await r.delete(idx)
    except (RedisError, OSError):
        pass
