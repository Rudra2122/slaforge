"""Indexes + query changes justified by results/db_scale (plan item 23).

Before (results/db_scale/before_indexes), at 1M / 10M request_events:
  slo_last_hour_by_tier          69 ms / 514 ms   Seq Scan (no time index)
  recon_terminal_missing_outbox 467 ms / 4.8 s    full anti-join, request_events x outbox
  recon_settled_vs_ledger       117 ms / 937 ms   sums the whole ledger

First attempt (measured, rejected):
  * BRIN(received_at) made the SLO query SLOWER (69 -> 159 ms at 1M). BRIN ranges are only
    summarized by VACUUM; ranges written after the last summarisation are always scanned.
    In production the newest rows are exactly the unsummarised ones, and SLO windows query
    the newest rows. -> use a b-tree.
  * expression index on outbox payload->>'request_id' was NOT used by the full anti-join (a
    hash anti-join over all rows is the right plan for an O(n) audit). The fix is algorithmic:
    reconcile a recent WINDOW incrementally (index lookups), run the full audit periodically.
  * covering index on request_ledger(period_id) INCLUDE (charge_micros) was never chosen -> dropped.

Revision ID: 0004_scale
Revises: 0003_trace
"""
from alembic import op

revision = "0004_scale"
down_revision = "0003_trace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_req_received ON request_events (received_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_outbox_request_id ON outbox_events ((payload->>'request_id'))")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_outbox_request_id")
    op.execute("DROP INDEX IF EXISTS ix_req_received")
