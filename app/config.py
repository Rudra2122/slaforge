"""Central configuration. Every value that changes measured behaviour is recorded
in benchmark manifests (see benchmarks/manifest.py), so keep names stable."""
from __future__ import annotations

from enum import Enum
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BackendMode(str, Enum):
    NOOP = "noop"            # no inference work: measures API/auth/admission/persistence overhead
    SIMULATED = "simulated"  # configurable delays + failure injection; timing still measured
    REAL = "real"            # actual HF transformers models


class RoutingPolicy(str, Enum):
    ADAPTIVE = "adaptive"          # deadline-feasibility router (V2)
    ALWAYS_SMALL = "always_small"
    ALWAYS_LARGE = "always_large"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ── dependencies ────────────────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://slaforge:slaforge@localhost:5432/slaforge"
    redis_url: str = "redis://localhost:6379/0"

    # Per-process pool. Budget: api_workers*(pool_size+max_overflow) + persistence
    # worker + reserve must be < Postgres max_connections. Checked at startup.
    db_pool_size: int = Field(5, ge=1, le=50)
    db_max_overflow: int = Field(0, ge=0, le=50)
    db_pool_timeout_s: float = 2.0
    db_statement_timeout_ms: int = 2000
    api_workers: int = Field(4, ge=1)
    db_connection_reserve: int = 10

    redis_max_connections: int = 50
    redis_socket_timeout_s: float = 0.5

    # ── security ────────────────────────────────────────────────────────────
    # Pepper for HMAC-SHA256 key digests. Must be set in production.
    api_key_pepper: str = "dev-only-pepper-change-me"
    admin_api_key: str = ""  # empty => admin endpoints disabled
    auth_cache_ttl_s: int = 30
    strict_revocation: bool = False  # True => bypass auth cache, always check Postgres

    # ── request validation ─────────────────────────────────────────────────
    max_body_bytes: int = 64 * 1024
    max_prompt_chars: int = 32_000
    max_output_tokens_hard_cap: int = 4096

    # ── backends ────────────────────────────────────────────────────────────
    backend_mode: BackendMode = BackendMode.SIMULATED
    small_model_id: str = "Qwen/Qwen2.5-0.5B-Instruct"
    large_model_id: str = "Qwen/Qwen2.5-1.5B-Instruct"
    # If set, API workers call a separate model-server process (app/model_server.py) for that
    # model; the server owns the model and the per-model scheduler.
    model_server_small_url: str = ""
    model_server_large_url: str = ""
    small_context_tokens: int = 4096
    large_context_tokens: int = 4096
    # Per-process execution slots per model (bounded concurrency)
    small_slots: int = 8
    large_slots: int = 4
    realtime_reserved_slots: int = 2  # per model, only realtime may use these
    # REAL backend, single accelerator: 'token' = a lower-tier generation hands the GPU to a
    # waiting higher-tier request at the next decode step (token-level preemption);
    # 'none' = run-to-completion (the pre-fix behaviour; ablation baseline).
    preempt_policy: str = Field("token", pattern="^(token|none)$")
    queue_capacity_per_tier: int = 64
    global_max_inflight: int = 256
    # 'tiered' = reserved realtime slots + strict realtime priority + DRR(standard, batch)
    # 'fifo'   = one shared FIFO queue, no reservation (ablation baseline ONLY)
    scheduler_policy: str = Field("tiered", pattern="^(tiered|fifo)$")  # cluster-wide admitted-but-unfinished cap (Redis)

    # Simulation parameters — CONFIGURATION, not measurements.
    sim_small_prefill_ms_per_tok: float = 0.05
    sim_small_decode_ms_per_tok: float = 0.4
    sim_large_prefill_ms_per_tok: float = 0.12
    sim_large_decode_ms_per_tok: float = 1.0
    sim_base_overhead_ms: float = 2.0
    sim_jitter_sigma: float = 0.25          # lognormal sigma
    sim_failure_rate: float = 0.0           # injected backend failure probability
    sim_seed: int | None = None

    # ── pricing (integer micro-dollars per 1k tokens; avoids float money) ───
    small_price_micros_per_1k: int = 200     # $0.0002 / 1k
    large_price_micros_per_1k: int = 800     # $0.0008 / 1k
    pricing_version: str = "2026-12-v1"

    # ── routing ────────────────────────────────────────────────────────────
    routing_policy: RoutingPolicy = RoutingPolicy.ADAPTIVE
    # small_first: cheapest/fastest feasible model; large only as deadline/health fallback.
    # quality_first: prefer large when feasible. Default is small_first because experiment C
    # showed no measured benefit for quality_first (model quality is NOT evaluated yet).
    router_preference: str = Field("small_first", pattern="^(small_first|quality_first)$")
    router_min_samples: int = 20
    router_window_s: float = 60.0
    router_safety_margin: float = 1.2
    router_hysteresis: float = 0.10
    # CompilerBench priors: run dir (runs/llm/<run_id>) + model ids for "small"/"large"
    compilerbench_run_dir: str = ""
    compilerbench_small_id: str = ""
    compilerbench_large_id: str = ""
    compilerbench_backend: str = "transformers"
    router_refresh_s: float = 1.0
    cold_start_small_ms: float = 150.0   # conservative until min_samples reached
    cold_start_large_ms: float = 400.0

    # ── resilience ─────────────────────────────────────────────────────────
    breaker_failure_threshold: int = 5
    breaker_window_s: float = 10.0
    breaker_open_s: float = 5.0
    breaker_half_open_probes: int = 2

    # ── persistence ────────────────────────────────────────────────────────
    events_stream: str = "slaforge:events"
    events_group: str = "analytics"
    events_stream_maxlen: int = 1_000_000
    consumer_batch: int = 200
    consumer_claim_idle_ms: int = 30_000
    consumer_max_deliveries: int = 5
    reservation_grace_s: int = 30  # reservation lease = deadline + grace

    # ── FAULT INJECTION (evaluation of the investigator only; must be 0 in production) ──
    fault_redis_delay_ms: float = 0.0   # added before each admission Lua call (slow Redis RTT)
    fault_db_delay_ms: float = 0.0      # pg_sleep inside reserve/complete txns (slow DB, holds the connection)

    # ── lifecycle ──────────────────────────────────────────────────────────
    shutdown_grace_s: float = 20.0

    # ── telemetry ──────────────────────────────────────────────────────────
    log_level: str = "INFO"

    @field_validator("sim_failure_rate")
    @classmethod
    def _rate(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("sim_failure_rate must be in [0,1]")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
