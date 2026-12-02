"""Atomic multi-dimension admission in a single Redis Lua script.

V1 'token bucket' was actually a 60 s sliding-window log (ZSET), was commented out
of the endpoint, inserted *rejected* requests into the window (so rejections
consumed quota) and used float timestamps as members (collisions under load).

V2 performs, atomically, using Redis server time (one clock for all workers):
  1. refill request bucket:  T = min(C, T_old + r*dt)     (dt clamped >= 0)
  2. refill token bucket   (same formula, workload = prompt + max_output tokens)
  3. purge expired concurrency leases (tenant + global)
  4. check request tokens >= 1, workload tokens >= cost, tenant leases < limit,
     global leases < limit
  5. only if ALL pass: deduct both buckets and add the lease to both sets
  6. persist state; return retry-after for the binding constraint

Clock moving backwards: dt is clamped to 0 and the stored timestamp is never
moved backwards, so no tokens are created by a backwards step.
New/expired buckets start FULL (equivalent to an idle bucket fully refilled).
Keys share the {sf} hash tag so the script is valid on Redis Cluster.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from redis.exceptions import RedisError

LUA_ADMIT = r"""
local function refill(key, cap, rate_per_us, now)
  local s = redis.call('HMGET', key, 'tokens', 'ts')
  local tokens = tonumber(s[1]); local ts = tonumber(s[2])
  if tokens == nil or ts == nil then return cap, now end
  local dt = now - ts
  if dt < 0 then dt = 0 end
  tokens = math.min(cap, tokens + dt * rate_per_us)
  if ts > now then return tokens, ts end
  return tokens, now
end

local rcap = tonumber(ARGV[1]); local rrate = tonumber(ARGV[2])
local wcap = tonumber(ARGV[3]); local wrate = tonumber(ARGV[4]); local wcost = tonumber(ARGV[5])
local tlimit = tonumber(ARGV[6]); local glimit = tonumber(ARGV[7])
local lease = ARGV[8]; local lease_ms = tonumber(ARGV[9])
local now
if ARGV[10] ~= '' then now = tonumber(ARGV[10]) else
  local t = redis.call('TIME'); now = tonumber(t[1]) * 1000000 + tonumber(t[2]) end
local now_ms = math.floor(now / 1000)

local rtok, rts = refill(KEYS[1], rcap, rrate / 1000000, now)
local wtok, wts = refill(KEYS[2], wcap, wrate / 1000000, now)
redis.call('ZREMRANGEBYSCORE', KEYS[3], '-inf', now_ms)
redis.call('ZREMRANGEBYSCORE', KEYS[4], '-inf', now_ms)
local tcount = redis.call('ZCARD', KEYS[3]); local gcount = redis.call('ZCARD', KEYS[4])

local reason = ''
local retry_ms = 0
if rtok < 1 then reason = 'rate'; retry_ms = math.ceil((1 - rtok) * 1000 / rrate)
elseif wcost > wcap then reason = 'tokens_exceed_capacity'; retry_ms = -1
elseif wtok < wcost then reason = 'tokens'; retry_ms = math.ceil((wcost - wtok) * 1000 / wrate)
elseif tcount >= tlimit then reason = 'tenant_concurrency'; retry_ms = 100
elseif gcount >= glimit then reason = 'global_concurrency'; retry_ms = 100
end

if reason == '' then
  rtok = rtok - 1; wtok = wtok - wcost
  redis.call('ZADD', KEYS[3], now_ms + lease_ms, lease)
  redis.call('ZADD', KEYS[4], now_ms + lease_ms, lease)
  redis.call('PEXPIRE', KEYS[3], lease_ms * 2); redis.call('PEXPIRE', KEYS[4], lease_ms * 2)
end
redis.call('HSET', KEYS[1], 'tokens', tostring(rtok), 'ts', rts)
redis.call('HSET', KEYS[2], 'tokens', tostring(wtok), 'ts', wts)
redis.call('PEXPIRE', KEYS[1], math.ceil(rcap * 1000 / rrate) + 1000)
redis.call('PEXPIRE', KEYS[2], math.ceil(wcap * 1000 / wrate) + 1000)
return {reason, tostring(rtok), tostring(wtok), retry_ms, tcount, gcount}
"""

LUA_RELEASE = r"""
local a = redis.call('ZREM', KEYS[1], ARGV[1])
local b = redis.call('ZREM', KEYS[2], ARGV[1])
return a + b
"""


class AdmissionUnavailable(Exception):
    """Redis unreachable. Policy: FAIL CLOSED (reject), never admit unlimited."""


@dataclass(frozen=True)
class Quota:
    requests_per_minute: int
    burst: int
    tokens_per_minute: int
    max_concurrent: int


@dataclass
class Decision:
    allowed: bool
    reason: str             # '' | rate | tokens | tokens_exceed_capacity | tenant_concurrency | global_concurrency
    retry_after_s: float | None
    request_tokens_left: float
    workload_tokens_left: float


def _keys(tenant_id: str) -> list[str]:
    return [f"{{sf}}:rb:{tenant_id}", f"{{sf}}:wb:{tenant_id}",
            f"{{sf}}:conc:{tenant_id}", "{sf}:conc:global"]


class Admission:
    def __init__(self, redis, global_limit: int):
        self.redis = redis
        self.global_limit = global_limit
        self._admit = redis.register_script(LUA_ADMIT)
        self._release = redis.register_script(LUA_RELEASE)

    async def try_admit(self, tenant_id: str, quota: Quota, workload_tokens: int,
                        lease_id: str, lease_ms: int, now_us: int | None = None) -> Decision:
        args = [quota.burst, quota.requests_per_minute / 60.0,
                quota.tokens_per_minute, quota.tokens_per_minute / 60.0, workload_tokens,
                quota.max_concurrent, self.global_limit, lease_id, lease_ms,
                "" if now_us is None else str(now_us)]
        from app.config import settings as _s
        if _s.fault_redis_delay_ms:
            import asyncio as _a
            await _a.sleep(_s.fault_redis_delay_ms / 1000)  # FAULT INJECTION (eval only)
        try:
            r = await self._admit(keys=_keys(tenant_id), args=args)
        except (RedisError, OSError, TimeoutError) as e:
            raise AdmissionUnavailable(str(e)) from e
        reason = r[0] or ""
        retry = int(r[3])
        return Decision(
            allowed=(reason == ""),
            reason=reason,
            retry_after_s=None if reason == "" or retry < 0 else max(1, math.ceil(retry / 1000)),
            request_tokens_left=float(r[1]),
            workload_tokens_left=float(r[2]),
        )

    async def release(self, tenant_id: str, lease_id: str) -> int:
        """Best effort: if Redis is down the lease expires by itself (lease_ms)."""
        k = _keys(tenant_id)
        try:
            return int(await self._release(keys=[k[2], k[3]], args=[lease_id]))
        except (RedisError, OSError, TimeoutError):
            return 0
