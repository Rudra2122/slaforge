from __future__ import annotations

import math
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.config import settings
from app.sla.contracts import Tier


class InferenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=settings.max_prompt_chars)
    max_tokens: int = Field(128, ge=1, le=settings.max_output_tokens_hard_cap)

    @field_validator("prompt")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("prompt must contain non-whitespace characters")
        if "\x00" in v:
            raise ValueError("prompt must not contain NUL characters")
        return v


class Latency(BaseModel):
    e2e_ms: float
    queue_ms: float | None
    exec_ms: float | None


class InferenceResponse(BaseModel):
    request_id: str
    text: str
    model_used: str
    routing_reason: str
    tier: str
    backend_mode: str
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str
    charge_micros: int
    cost_usd: str            # decimal string; never a float
    deadline_ms: int
    deadline_met: bool
    latency: Latency


class TenantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    sla_tier: Tier = Tier.STANDARD
    requests_per_minute: int = Field(60, ge=1, le=1_000_000)
    burst: int | None = Field(None, ge=1, le=1_000_000)
    tokens_per_minute: int = Field(100_000, ge=1, le=100_000_000)
    max_tokens_per_request: int = Field(512, ge=1, le=settings.max_output_tokens_hard_cap)
    max_concurrent: int = Field(8, ge=1, le=10_000)
    monthly_budget_usd: Decimal = Field(Decimal("10"), gt=0, le=Decimal("1000000"))

    @field_validator("monthly_budget_usd")
    @classmethod
    def _finite(cls, v: Decimal) -> Decimal:
        if not v.is_finite():
            raise ValueError("budget must be finite")
        if v.as_tuple().exponent < -6:
            raise ValueError("budget precision is limited to micro-dollars (6 decimals)")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name must not be blank")
        return v.strip()


class TenantView(BaseModel):
    """Never contains credentials."""
    id: str
    name: str
    sla_tier: str
    requests_per_minute: int
    burst: int
    tokens_per_minute: int
    max_tokens_per_request: int
    max_concurrent: int
    is_active: bool
    credential_version: int


class TenantCreated(BaseModel):
    tenant: TenantView
    api_key: str = Field(description="Shown exactly once. Store it now; it cannot be retrieved again.")
    key_id: str


class KeyRotated(BaseModel):
    api_key: str
    key_id: str
    revoked_key_ids: list[str]


def micros_to_usd_str(m: int) -> str:
    return f"{Decimal(m) / Decimal(1_000_000):.6f}"


def usd_to_micros(d: Decimal) -> int:
    v = d * Decimal(1_000_000)
    if v != v.to_integral_value():
        raise ValueError("sub-micro precision")
    i = int(v)
    if i <= 0 or not math.isfinite(i):
        raise ValueError("invalid budget")
    return i
