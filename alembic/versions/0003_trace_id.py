"""request_events.trace_id for trace <-> request correlation

Revision ID: 0003_trace
Revises: 0002_v2
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_trace"
down_revision = "0002_v2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("request_events", sa.Column("trace_id", sa.String(32), nullable=True))
    op.create_index("ix_req_trace", "request_events", ["trace_id"], postgresql_where=sa.text("trace_id IS NOT NULL"))


def downgrade() -> None:
    op.drop_index("ix_req_trace", table_name="request_events")
    op.drop_column("request_events", "trace_id")
