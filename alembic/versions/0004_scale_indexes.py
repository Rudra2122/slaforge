"""Indexes justified by results/db_scale/before_indexes (plan item 23).

At 1M request_events (before):
  slo_last_hour_by_tier          69 ms  (Seq Scan: no time index)
  recon_terminal_missing_outbox 467 ms  (anti-join on outbox payload->>'request_id', no index)
  recon_settled_vs_ledger       117 ms  (heap scan of request_ledger to sum per period)
Fixes:
  * BRIN on request_events(received_at): rows arrive in time order, so a BRIN index is
    tiny (KBs vs ~30 MB for a b-tree at 1M rows) and turns time-window scans into block-range scans
  * expression index on outbox_events((payload->>'request_id'))
  * covering index request_ledger(period_id) INCLUDE (charge_micros) -> index-only sum
Measured after: results/db_scale/after_indexes.

Revision ID: 0004_scale
Revises: 0003_trace
"""
import sqlalchemy as sa  # noqa: F401
from alembic import op

revision = "0004_scale"
down_revision = "0003_trace"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE INDEX IF NOT EXISTS ix_req_received_brin ON request_events USING brin (received_at)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_outbox_request_id ON outbox_events ((payload->>'request_id'))")
    op.execute("CREATE INDEX IF NOT EXISTS ix_ledger_period_cover ON request_ledger (period_id) INCLUDE (charge_micros)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_ledger_period_cover")
    op.execute("DROP INDEX IF EXISTS ix_outbox_request_id")
    op.execute("DROP INDEX IF EXISTS ix_req_received_brin")
