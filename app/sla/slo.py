"""Offline SLO evaluation from request_events. Reproducible per tier.

Failed, timed-out, cancelled and expired requests count against availability;
they cannot silently disappear from the denominator.
"""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.sla.contracts import CONTRACTS, Tier

_SQL = text("""
SELECT tier,
       count(*)                                                     AS admitted,
       count(*) FILTER (WHERE state='COMPLETED')                    AS completed,
       count(*) FILTER (WHERE state IN ('FAILED'))                  AS failed,
       count(*) FILTER (WHERE state='TIMED_OUT')                    AS timed_out,
       count(*) FILTER (WHERE state='CANCELLED')                    AS cancelled,
       count(*) FILTER (WHERE state='EXPIRED')                      AS expired,
       count(*) FILTER (WHERE state='REJECTED')                     AS rejected_after_admit,
       count(*) FILTER (WHERE state IN ('ADMITTED','QUEUED','RUNNING')) AS in_flight,
       percentile_cont(0.50) WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED') AS p50,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED') AS p95,
       percentile_cont(0.99) WITHIN GROUP (ORDER BY e2e_ms) FILTER (WHERE state='COMPLETED') AS p99,
       count(*) FILTER (WHERE state='COMPLETED' AND e2e_ms <= deadline_ms) AS within_deadline
FROM request_events
WHERE received_at >= :since AND received_at < :until
  AND (CAST(:tenant AS text) IS NULL OR tenant_id = :tenant)
GROUP BY tier
""")


async def evaluate(session: AsyncSession, since, until, tenant_id: str | None = None) -> dict:
    rows = (await session.execute(_SQL, {"since": since, "until": until, "tenant": tenant_id})).mappings().all()
    out = {}
    for r in rows:
        c = CONTRACTS[Tier(r["tier"])]
        terminal = r["admitted"] - r["in_flight"]
        d = dict(r)
        d["availability"] = (r["completed"] / terminal) if terminal else None
        d["deadline_compliance"] = (r["within_deadline"] / terminal) if terminal else None
        d["slo_target_ms"] = c.slo_target_ms
        d["slo_met"] = (r["p95"] is not None and c.slo_target_ms > 0 and r["p95"] <= c.slo_target_ms)
        out[r["tier"]] = d
    return out
