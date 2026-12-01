"""V2 schema. Money is integer micro-dollars (BIGINT). States are VARCHAR + CHECK
(not PG ENUM types — V1's CREATE TYPE raced across workers at import time)."""
from __future__ import annotations

from sqlalchemy import (
    BigInteger, Boolean, CheckConstraint, Column, Date, DateTime, Float, ForeignKey,
    Index, Integer, String, Text, UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB

from app.db import Base

TIERS = ("realtime", "standard", "batch")
REQUEST_STATES = (
    "ADMITTED", "QUEUED", "RUNNING",
    "COMPLETED", "FAILED", "TIMED_OUT", "CANCELLED", "EXPIRED", "REJECTED",
)
TERMINAL_STATES = ("COMPLETED", "FAILED", "TIMED_OUT", "CANCELLED", "EXPIRED", "REJECTED")
RESERVATION_STATES = ("ACTIVE", "SETTLED", "RELEASED")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


class Tenant(Base):
    __tablename__ = "tenants_v2"
    id = Column(String(36), primary_key=True)
    name = Column(String(200), nullable=False)
    sla_tier = Column(String(16), nullable=False)
    requests_per_minute = Column(Integer, nullable=False)
    burst = Column(Integer, nullable=False)
    tokens_per_minute = Column(Integer, nullable=False, server_default=text("100000"))
    max_tokens_per_request = Column(Integer, nullable=False)
    max_concurrent = Column(Integer, nullable=False)
    is_active = Column(Boolean, nullable=False, server_default=text("true"))
    credential_version = Column(Integer, nullable=False, server_default=text("1"))
    policy_version = Column(Integer, nullable=False, server_default=text("1"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (
        CheckConstraint(_in("sla_tier", TIERS), name="ck_tenant_tier"),
        CheckConstraint("requests_per_minute > 0 AND burst > 0 AND tokens_per_minute > 0", name="ck_tenant_rate"),
        CheckConstraint("max_tokens_per_request > 0", name="ck_tenant_tokens"),
        CheckConstraint("max_concurrent > 0", name="ck_tenant_conc"),
    )


class ApiKey(Base):
    __tablename__ = "api_keys"
    id = Column(String(36), primary_key=True)
    tenant_id = Column(String(36), ForeignKey("tenants_v2.id", ondelete="CASCADE"), nullable=False)
    key_digest = Column(String(64), nullable=False, unique=True)  # HMAC-SHA256 hex
    key_prefix = Column(String(12), nullable=False)               # for humans; not secret
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expires_at = Column(DateTime(timezone=True))
    revoked_at = Column(DateTime(timezone=True))
    __table_args__ = (Index("ix_api_keys_tenant", "tenant_id"),)


class BillingPeriod(Base):
    __tablename__ = "tenant_billing_periods"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id = Column(String(36), ForeignKey("tenants_v2.id", ondelete="CASCADE"), nullable=False)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)  # exclusive
    budget_micros = Column(BigInteger, nullable=False)
    settled_micros = Column(BigInteger, nullable=False, server_default=text("0"))
    reserved_micros = Column(BigInteger, nullable=False, server_default=text("0"))
    __table_args__ = (
        UniqueConstraint("tenant_id", "period_start", name="uq_period_tenant_start"),
        CheckConstraint("budget_micros > 0", name="ck_period_budget"),
        CheckConstraint("settled_micros >= 0 AND reserved_micros >= 0", name="ck_period_nonneg"),
        # THE financial invariant, enforced by the database itself:
        CheckConstraint("settled_micros + reserved_micros <= budget_micros", name="ck_period_invariant"),
        CheckConstraint("period_end > period_start", name="ck_period_range"),
    )


class BudgetReservation(Base):
    __tablename__ = "budget_reservations"
    request_id = Column(String(36), primary_key=True)
    tenant_id = Column(String(36), ForeignKey("tenants_v2.id"), nullable=False)
    period_id = Column(BigInteger, ForeignKey("tenant_billing_periods.id"), nullable=False)
    amount_micros = Column(BigInteger, nullable=False)
    status = Column(String(10), nullable=False, server_default=text("'ACTIVE'"))
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    resolved_at = Column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("amount_micros > 0", name="ck_resv_amount"),
        CheckConstraint(_in("status", RESERVATION_STATES), name="ck_resv_status"),
        Index("ix_resv_active_expiry", "expires_at", postgresql_where=text("status = 'ACTIVE'")),
    )


class RequestEvent(Base):
    """One row per ADMITTED request: lifecycle state + terminal outcome."""
    __tablename__ = "request_events"
    request_id = Column(String(36), primary_key=True)
    tenant_id = Column(String(36), ForeignKey("tenants_v2.id"), nullable=False)
    idempotency_key = Column(String(128))
    payload_hash = Column(String(64), nullable=False)
    tier = Column(String(16), nullable=False)
    model = Column(String(16))
    routing_reason = Column(String(32))
    state = Column(String(12), nullable=False)
    lease_token = Column(Integer, nullable=False, server_default=text("1"))  # fencing token
    deadline_ms = Column(Integer)
    error_code = Column(String(48))
    # lifecycle timestamps (UTC wall clock, for analytics)
    received_at = Column(DateTime(timezone=True), nullable=False)
    admitted_at = Column(DateTime(timezone=True))
    queued_at = Column(DateTime(timezone=True))
    execution_started_at = Column(DateTime(timezone=True))
    execution_completed_at = Column(DateTime(timezone=True))
    persisted_at = Column(DateTime(timezone=True))
    # durations (monotonic clock, ms) — boundaries documented in docs/SLA_CONTRACTS.md
    e2e_ms = Column(Float)
    queue_ms = Column(Float)
    exec_ms = Column(Float)
    prompt_tokens = Column(Integer)
    completion_tokens = Column(Integer)
    charge_micros = Column(BigInteger)
    pricing_version = Column(String(32))
    response_json = Column(JSONB)  # stored for idempotent replay
    trace_id = Column(String(32))  # OpenTelemetry trace id (when tracing enabled)
    __table_args__ = (
        CheckConstraint(_in("state", REQUEST_STATES), name="ck_req_state"),
        CheckConstraint(_in("tier", TIERS), name="ck_req_tier"),
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_req_idem"),
        Index("ix_req_tenant_received", "tenant_id", text("received_at DESC")),
        Index("ix_req_nonterminal", "state",
              postgresql_where=text("state IN ('ADMITTED','QUEUED','RUNNING')")),
    )


class LedgerEntry(Base):
    """Immutable financial events. UNIQUE(request_id) => a request is charged at most once."""
    __tablename__ = "request_ledger"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    request_id = Column(String(36), nullable=False, unique=True)
    tenant_id = Column(String(36), ForeignKey("tenants_v2.id"), nullable=False)
    period_id = Column(BigInteger, ForeignKey("tenant_billing_periods.id"), nullable=False)
    charge_micros = Column(BigInteger, nullable=False)
    overage_micros = Column(BigInteger, nullable=False, server_default=text("0"))
    prompt_tokens = Column(Integer, nullable=False)
    completion_tokens = Column(Integer, nullable=False)
    model = Column(String(16), nullable=False)
    pricing_version = Column(String(32), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (
        CheckConstraint("charge_micros >= 0 AND overage_micros >= 0", name="ck_ledger_nonneg"),
        Index("ix_ledger_tenant_period", "tenant_id", "period_id"),
    )


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    event_id = Column(String(36), nullable=False, unique=True)
    event_type = Column(String(48), nullable=False)
    payload = Column(JSONB, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    published_at = Column(DateTime(timezone=True))
    __table_args__ = (
        Index("ix_outbox_unpublished", "id", postgresql_where=text("published_at IS NULL")),
    )


class RequestAnalytics(Base):
    """Written by the persistence consumer from the Redis stream. PK = event_id => idempotent."""
    __tablename__ = "request_analytics"
    event_id = Column(String(36), primary_key=True)
    request_id = Column(String(36), nullable=False)
    tenant_id = Column(String(36), nullable=False)
    tier = Column(String(16), nullable=False)
    model = Column(String(16))
    outcome = Column(String(12), nullable=False)
    e2e_ms = Column(Float)
    queue_ms = Column(Float)
    exec_ms = Column(Float)
    prompt_tokens = Column(Integer)
    completion_tokens = Column(Integer)
    charge_micros = Column(BigInteger)
    occurred_at = Column(DateTime(timezone=True), nullable=False)
    ingested_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (Index("ix_analytics_tenant_time", "tenant_id", text("occurred_at DESC")),)


class DeadLetterEvent(Base):
    __tablename__ = "dead_letter_events"
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    stream_id = Column(String(64), nullable=False, unique=True)
    raw = Column(Text, nullable=False)
    reason = Column(String(200), nullable=False)
    deliveries = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SLABreach(Base):
    __tablename__ = "sla_breaches"
    request_id = Column(String(36), primary_key=True)
    tenant_id = Column(String(36), ForeignKey("tenants_v2.id"), nullable=False)
    tier = Column(String(16), nullable=False)
    kind = Column(String(24), nullable=False)  # deadline_miss | timeout | predicted_infeasible
    deadline_ms = Column(Integer, nullable=False)
    observed_ms = Column(Float)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (Index("ix_breach_tenant_time", "tenant_id", text("created_at DESC")),)
