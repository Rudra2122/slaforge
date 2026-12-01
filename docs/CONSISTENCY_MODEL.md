# Consistency and failure model

## Sources of truth
| Data | Authority | Notes |
|---|---|---|
| Money (budget, reservations, charges) | **Postgres** (`tenant_billing_periods`, `budget_reservations`, `request_ledger`) | integer micro-USD; invariant `settled + reserved ≤ budget` is a `CHECK` constraint |
| Request lifecycle / terminal outcome | **Postgres** `request_events` | one row per *admitted* request |
| Rate/concurrency admission state | Redis (Lua) | loss of Redis state = quotas reset to full; never affects money |
| Auth cache | Redis | optimisation only; misses go to Postgres |
| Analytics events | Redis Stream → `request_analytics` | transport only; derived from the outbox |

Redis is **never** the source of any amount of money owed (V1 kept unflushed costs in Redis and GETDEL'd them before the DB commit).

## Guarantees (within this failure model)
1. **No overspend.** Reservation is a conditional `UPDATE … WHERE settled+reserved+amt ≤ budget`. Same-tenant writers serialise on the period row; Postgres re-evaluates the predicate after the lock wait. Backed by the CHECK constraint.
2. **Charged at most once.** `request_ledger.request_id` is UNIQUE, and `complete()` is fenced on (non-terminal state, `lease_token`) **and** an ACTIVE reservation.
3. **Every admitted request reaches exactly one terminal state.** Written by the handler; if the handler can't (process died, Postgres down at that moment), the reservation lease (`deadline + RESERVATION_GRACE_S`) expires and the reconciler marks it `EXPIRED`, bumps `lease_token` (fencing out a zombie completion) and releases the funds.
4. **Analytics: at-least-once delivery, idempotent apply** (`ON CONFLICT (event_id) DO NOTHING`). Not "exactly once".
5. **Customer-favourable on ambiguity.** If inference ran but the completion txn could not commit after 3 bounded retries, the result is discarded, the client gets `503 completion_not_persisted`, and nothing is charged.

## Lock order (deadlock freedom)
Every transaction acquires row locks in this order:
`request_events → budget_reservations → tenant_billing_periods`.
An earlier V2 draft locked the period first in `reserve()`; concurrent requests with the same idempotency key then deadlocked against `complete()` (Postgres unique check waits on the in-flight update). Found by `test_concurrent_same_idempotency_key_single_charge`.

## Dependency failure policies
| Failure | Behaviour | Validated by |
|---|---|---|
| Redis down (admission) | **fail closed**: `503 admission_unavailable` | `test_redis_outage_fails_closed` |
| Redis down (auth cache) | fall through to Postgres | code path; covered indirectly |
| Postgres down at reserve | `503 ledger_unavailable`, nothing admitted | `test_postgres_outage_on_reserve_rejects` |
| Postgres down at completion | 3 retries w/ jittered backoff → `503`, not billed, reconciler expires | `test_postgres_outage_at_completion_not_billed_then_reconciled` |
| Persistence worker down | API unaffected; outbox grows (bounded by disk); drains on restart | outbox tests |
| One model failing | breaker opens; router uses the other only if feasible | `test_breaker_opens_then_router_fails_over` |
| Both models failing | `503 no_feasible_model` | `test_both_backends_down_controlled_503` |
| Hung model | cut at deadline → `504`, `TIMED_OUT`, stop signal set | `test_hung_backend_times_out_and_stops` |
| Client disconnect | `CANCELLED` (written by a detached task; see below) | cancel tests |
| SIGTERM | stop admitting, drain in-flight (≤ `SHUTDOWN_GRACE_S`), cancel queued → `CANCELLED` | `test_graceful_shutdown_cancels_queued_and_settles` |
| Metrics scrape fails | serving continues | — |

### Why terminal writes are detached tasks
Starlette runs `@app.middleware("http")` handlers inside an anyio cancel scope. anyio cancellation is level-triggered: after a client disconnect, *every* subsequent `await` in that scope raises again. "Catch `CancelledError`, then `await` the DB write" therefore silently skipped the write and left requests `ADMITTED` (1 in 25 runs). Terminal writes now run in tracked background tasks that outlive the scope and are drained at shutdown. Validated 0/40 failures across cancellation at 10 lifecycle points.

## Revocation
Rotation/revocation/deactivation commit in Postgres, then delete that tenant's cached auth digests. A concurrent cache miss that read the DB *before* the commit can re-populate a stale entry after the delete; worst-case propagation is therefore `AUTH_CACHE_TTL_S` (30 s default). `STRICT_REVOCATION=true` bypasses the cache (one indexed query per request).

## RPO / RTO (single node, docker-compose — **not highly available**)
| Store | RPO | RTO | Basis |
|---|---|---|---|
| Postgres ledger | last committed txn (fsync on) / last backup if the disk is lost | manual restore; **restore drill not performed** | default PG durability |
| Redis stream | ≈1 s (AOF everysec). Entries lost after publish are **not** re-published automatically; `request_events` still holds the terminal outcome, so analytics can be rebuilt from Postgres | Redis restart | AOF config |
| Redis admission state | total loss acceptable; buckets refill to full | Redis restart | by design |
