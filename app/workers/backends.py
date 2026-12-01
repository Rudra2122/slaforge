"""Model backends with three explicitly separated benchmark modes.

V1 mocks *returned* latency_ms=5.0 / 15.0 and completion_tokens=max_tokens//4,
and prompt_tokens=len(prompt.split()). Every latency, SLA and cost number built on
those values was synthetic.

V2 rules:
  * A backend NEVER reports its own latency. The caller measures elapsed time with
    perf_counter_ns around the call (app/workers/pool.py).
  * NOOP: no inference work; isolates API/auth/admission/accounting overhead.
  * SIMULATED: sleeps for a duration drawn from a configured distribution. The
    parameters are *configuration*, recorded in the run manifest; the observed
    elapsed time is still measured independently and will include event-loop
    and scheduling overhead.
  * REAL: Hugging Face transformers. Token counts come from actual input_ids and
    generated ids. (Not exercised in the Linux CI sandbox — needs model weights.)
"""
from __future__ import annotations

import asyncio
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from app.config import BackendMode, settings


class BackendError(Exception):
    pass


class BackendQueueFull(Exception):
    """Model server rejected: its bounded queue for this tier is full."""


class BackendQueueExpired(Exception):
    """Model server expired the request in its queue (deadline infeasible)."""


@dataclass
class GenResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    ttft_ms: float | None = None
    finish_reason: str = "length"


# ── tokenizers ───────────────────────────────────────────────────────────────
class SimTokenizer:
    """Deterministic stand-in for NOOP/SIMULATED modes. NOT a model tokenizer:
    splits into <=4-char word pieces and single punctuation/symbol chars, which is
    closer to BPE counts than whitespace splitting but still an approximation.
    Billing in REAL mode uses the model tokenizer instead."""
    name = "sim-wordpiece4-v1"
    _re = re.compile(r"\w{1,4}|[^\w\s]", re.UNICODE)

    def count(self, text: str) -> int:
        return len(self._re.findall(text))


# ── fault injection (tests + failure experiments) ────────────────────────────
@dataclass
class Faults:
    fail_next: int = 0             # fail the next N calls
    fail_rate: float = 0.0
    delay_multiplier: float = 1.0  # model slowdown experiment
    hang: bool = False             # never return (tests cancellation/timeout)

    def reset(self) -> None:
        self.fail_next, self.fail_rate, self.delay_multiplier, self.hang = 0, 0.0, 1.0, False


FAULTS: dict[str, Faults] = {"small": Faults(), "large": Faults()}


def _maybe_fail(name: str, rng: random.Random) -> None:
    f = FAULTS[name]
    if f.fail_next > 0:
        f.fail_next -= 1
        raise BackendError(f"injected failure ({name})")
    if f.fail_rate and rng.random() < f.fail_rate:
        raise BackendError(f"injected random failure ({name})")


# ── backends ─────────────────────────────────────────────────────────────────
class NoopBackend:
    mode = BackendMode.NOOP

    def __init__(self, name: str):
        self.name = name
        self.tokenizer = SimTokenizer()
        self._rng = random.Random(settings.sim_seed)

    async def generate(self, prompt: str, max_tokens: int, stop: threading.Event, ctx: dict | None = None) -> GenResult:
        _maybe_fail(self.name, self._rng)
        return GenResult(text="", prompt_tokens=self.tokenizer.count(prompt),
                         completion_tokens=1, finish_reason="noop")


@dataclass
class SimParams:
    prefill_ms_per_tok: float
    decode_ms_per_tok: float
    base_ms: float
    sigma: float


class SimulatedBackend:
    mode = BackendMode.SIMULATED

    def __init__(self, name: str, params: SimParams, failure_rate: float, seed: int | None):
        self.name = name
        self.p = params
        self.tokenizer = SimTokenizer()
        self.failure_rate = failure_rate
        self._rng = random.Random(seed)

    async def generate(self, prompt: str, max_tokens: int, stop: threading.Event, ctx: dict | None = None) -> GenResult:
        f = FAULTS[self.name]
        _maybe_fail(self.name, self._rng)
        if self.failure_rate and self._rng.random() < self.failure_rate:
            raise BackendError(f"simulated failure ({self.name})")
        n_in = self.tokenizer.count(prompt)
        # emulate early EOS: generated length uniform in [30%, 100%] of max_tokens
        n_out = max(1, int(max_tokens * self._rng.uniform(0.3, 1.0)))
        mean = self.p.base_ms + self.p.prefill_ms_per_tok * n_in + self.p.decode_ms_per_tok * n_out
        target_ms = mean * self._rng.lognormvariate(0.0, self.p.sigma) * f.delay_multiplier
        if f.hang:
            while not stop.is_set():
                await asyncio.sleep(0.01)
            raise asyncio.CancelledError()
        ttft = self.p.base_ms + self.p.prefill_ms_per_tok * n_in
        await asyncio.sleep(target_ms / 1000.0)
        return GenResult(text=f"[{self.name}-sim {n_out} tokens]", prompt_tokens=n_in,
                         completion_tokens=n_out, ttft_ms=ttft,
                         finish_reason="stop" if n_out < max_tokens else "length")


class RealBackend:
    """HF transformers backend. One dedicated thread per model so generation never
    blocks the event loop and concurrency is bounded by the scheduler, not by a
    shared default executor. Cancellation: a StoppingCriteria polls `stop` between
    decode steps, so a cancelled/timed-out request actually stops consuming compute
    (at token granularity)."""
    mode = BackendMode.REAL

    def __init__(self, name: str, model_id: str, context_tokens: int):
        from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore
        import torch  # type: ignore

        self.name = name
        self.model_id = model_id
        self.context_tokens = context_tokens
        t0 = time.perf_counter()
        self._tok = AutoTokenizer.from_pretrained(model_id)
        device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
        dtype = torch.float16 if device != "cpu" else torch.float32
        self._model = AutoModelForCausalLM.from_pretrained(model_id, dtype=dtype).to(device).eval()
        self._device = device
        self.load_seconds = time.perf_counter() - t0
        self.eos_id = self._tok.eos_token_id
        self.weight_bytes = sum(p.numel() * p.element_size() for p in self._model.parameters())
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"gen-{name}")
        self.tokenizer = self

    def count(self, text: str) -> int:
        return len(self._tok(text, add_special_tokens=True)["input_ids"])

    def _generate_sync(self, prompt: str, max_tokens: int, stop: threading.Event) -> GenResult:
        import torch  # type: ignore
        from transformers import StoppingCriteria, StoppingCriteriaList  # type: ignore

        enc = self._tok(prompt, return_tensors="pt", add_special_tokens=True)  # no truncation
        n_in = int(enc["input_ids"].shape[1])
        if n_in + max_tokens > self.context_tokens:
            raise BackendError("context_overflow")  # validated earlier; defence in depth
        first = {}
        t0 = time.perf_counter()

        class _Stop(StoppingCriteria):
            def __call__(self, input_ids, scores, **kw):
                if "t" not in first:
                    first["t"] = time.perf_counter()
                return stop.is_set()

        with torch.inference_mode():
            out = self._model.generate(**{k: v.to(self._device) for k, v in enc.items()},
                                       max_new_tokens=max_tokens, do_sample=False,
                                       stopping_criteria=StoppingCriteriaList([_Stop()]),
                                       eos_token_id=self.eos_id,
                                       pad_token_id=self._tok.pad_token_id if self._tok.pad_token_id is not None
                                       else self.eos_id)
        gen_ids = out[0][n_in:].tolist()
        # billable completion tokens = generated ids (EOS included if produced; padding excluded)
        pad = self._tok.pad_token_id
        while gen_ids and pad is not None and pad != self.eos_id and gen_ids[-1] == pad:
            gen_ids.pop()
        text = self._tok.decode(gen_ids, skip_special_tokens=True)
        finish = "cancelled" if stop.is_set() else (
            "stop" if gen_ids and gen_ids[-1] == self.eos_id else "length")
        ttft = (first["t"] - t0) * 1000 if "t" in first else None
        return GenResult(text=text, prompt_tokens=n_in, completion_tokens=len(gen_ids),
                         ttft_ms=ttft, finish_reason=finish)

    async def generate(self, prompt: str, max_tokens: int, stop: threading.Event, ctx: dict | None = None) -> GenResult:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._pool, self._generate_sync, prompt, max_tokens, stop)


class RemoteBackend:
    """Calls a dedicated model server (app/model_server.py). Token counting happens locally
    with the same tokenizer the server uses (REAL: model tokenizer files only, no weights)."""

    def __init__(self, name: str, url: str):
        import httpx
        self.name = name
        self.url = url.rstrip("/")
        self.mode = settings.backend_mode
        self._client = httpx.AsyncClient(base_url=self.url, timeout=None,
                                         limits=httpx.Limits(max_connections=512, max_keepalive_connections=128))
        if settings.backend_mode == BackendMode.REAL:
            from transformers import AutoTokenizer  # type: ignore
            tok = AutoTokenizer.from_pretrained(settings.small_model_id if name == "small" else settings.large_model_id)
            self.tokenizer = type("Tok", (), {"count": staticmethod(
                lambda text: len(tok(text, add_special_tokens=True)["input_ids"]))})()
        else:
            self.tokenizer = SimTokenizer()

    async def _cancel(self, request_id: str) -> None:
        try:
            await self._client.post(f"/cancel/{request_id}", timeout=1.0)
        except Exception:  # noqa: BLE001 - best effort; server also enforces the deadline
            pass

    async def generate(self, prompt: str, max_tokens: int, stop: threading.Event, ctx: dict | None = None) -> GenResult:
        ctx = ctx or {}
        rid = ctx.get("request_id", "")
        body = {"request_id": rid, "prompt": prompt, "max_tokens": max_tokens, "tier": ctx.get("tier", "standard"),
                "deadline_ms": max(1.0, ctx.get("remaining_ms", 1000.0)), "est_exec_ms": ctx.get("est_exec_ms", 0.0)}
        try:
            r = await self._client.post("/generate", json=body, headers=ctx.get("traceparent") or {})
        except asyncio.CancelledError:
            stop.set()
            asyncio.ensure_future(self._cancel(rid))  # propagate cancellation to the server
            raise
        except Exception as e:  # noqa: BLE001
            raise BackendError(f"model server unreachable: {type(e).__name__}") from e
        if r.status_code == 200:
            d = r.json()
            return GenResult(text=d["text"], prompt_tokens=d["prompt_tokens"],
                             completion_tokens=d["completion_tokens"], ttft_ms=d.get("ttft_ms"),
                             finish_reason=d.get("finish_reason", "stop"))
        code = (r.json() or {}).get("error", "") if r.headers.get("content-type", "").startswith("application/json") else ""
        if r.status_code == 503 and code == "queue_full":
            raise BackendQueueFull(self.name)
        if r.status_code == 504 and code == "deadline_expired_in_queue":
            raise BackendQueueExpired(self.name)
        if r.status_code == 504:
            raise asyncio.TimeoutError()
        raise BackendError(f"model server {r.status_code}: {code}")

    async def aclose(self) -> None:
        await self._client.aclose()


def build_backend(name: str):
    url = settings.model_server_small_url if name == "small" else settings.model_server_large_url
    if url:
        return RemoteBackend(name, url)
    mode = settings.backend_mode
    if mode == BackendMode.NOOP:
        return NoopBackend(name)
    if mode == BackendMode.SIMULATED:
        p = SimParams(
            prefill_ms_per_tok=getattr(settings, f"sim_{name}_prefill_ms_per_tok"),
            decode_ms_per_tok=getattr(settings, f"sim_{name}_decode_ms_per_tok"),
            base_ms=settings.sim_base_overhead_ms, sigma=settings.sim_jitter_sigma)
        seed = None if settings.sim_seed is None else settings.sim_seed + (0 if name == "small" else 1)
        return SimulatedBackend(name, p, settings.sim_failure_rate, seed)
    model_id = settings.small_model_id if name == "small" else settings.large_model_id
    ctx = settings.small_context_tokens if name == "small" else settings.large_context_tokens
    return RealBackend(name, model_id, ctx)
