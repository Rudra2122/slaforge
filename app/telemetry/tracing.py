"""OpenTelemetry tracing across the request lifecycle (plan item 28).

Spans:  inference (root)
          ├─ route
          ├─ admission         (Redis Lua)
          ├─ reserve           (Postgres)
          ├─ queue             (scheduler wait)
          ├─ exec ── model.generate   (in the model-server process; W3C traceparent header)
          └─ complete          (Postgres)
        persist.apply          (persistence worker; parent = traceparent stored in the outbox event)

What is NOT recorded: prompts, generated text, API keys. request_id and tenant_id are
internal UUIDs and are recorded as attributes (never as metric labels).

Sampling: head sampling would throw away the traces we most need, so a tail-sampling
span processor buffers each trace in memory until its root span ends, then exports it if
  * any span has ERROR status, or
  * the root lasted longer than OTEL_SLOW_MS, or
  * a seeded random draw < OTEL_SAMPLE_RATIO.
Buffers are bounded (max traces, max spans per trace); overflow is counted and dropped.

OTEL_EXPORTER: none (default) | console | otlp | memory (tests).
"""
from __future__ import annotations

import os
import random
import threading
from collections import OrderedDict
from contextlib import contextmanager

from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.propagate import extract, inject
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Status, StatusCode

_EXPORTER = None
MEMORY: InMemorySpanExporter | None = None
STATS = {"buffered_traces": 0, "exported_traces": 0, "dropped_traces": 0, "overflow": 0}


class TailSamplingProcessor(SpanProcessor):
    def __init__(self, downstream: SpanProcessor, slow_ms: float, ratio: float, max_traces: int = 5000,
                 max_spans: int = 64, seed: int | None = None):
        self.down = downstream
        self.slow_ns = slow_ms * 1e6
        self.ratio = ratio
        self.max_traces = max_traces
        self.max_spans = max_spans
        self._buf: OrderedDict[int, list[ReadableSpan]] = OrderedDict()
        self._lock = threading.Lock()
        self._rng = random.Random(seed)

    def on_start(self, span, parent_context=None):
        pass

    def on_end(self, span: ReadableSpan) -> None:
        tid = span.context.trace_id
        is_root = span.parent is None or span.parent.is_remote
        with self._lock:
            spans = self._buf.get(tid)
            if spans is None:
                if len(self._buf) >= self.max_traces:
                    self._buf.popitem(last=False)
                    STATS["overflow"] += 1
                spans = self._buf[tid] = []
            if len(spans) < self.max_spans:
                spans.append(span)
            if not is_root:
                return
            spans = self._buf.pop(tid)
        error = any(s.status.status_code == StatusCode.ERROR for s in spans)
        slow = (span.end_time - span.start_time) >= self.slow_ns
        keep = error or slow or self._rng.random() < self.ratio
        if keep:
            STATS["exported_traces"] += 1
            for s in spans:
                self.down.on_end(s)
        else:
            STATS["dropped_traces"] += 1

    def shutdown(self):
        self.down.shutdown()

    def force_flush(self, timeout_millis: int = 30000):
        return self.down.force_flush(timeout_millis)


_PROVIDER: TracerProvider | None = None
_ATTACHED: set[str] = set()
TAIL: TailSamplingProcessor | None = None


def init_tracing(service: str) -> trace.Tracer:
    """Idempotent. The global provider can only be set once per process, so it is created
    once and exporters are attached once per kind; OTEL_EXPORTER=none disables span creation."""
    global _EXPORTER, MEMORY, _PROVIDER, TAIL
    kind = os.environ.get("OTEL_EXPORTER", "none")
    if _PROVIDER is None:
        _PROVIDER = TracerProvider(resource=Resource.create({"service.name": service}))
        try:
            trace.set_tracer_provider(_PROVIDER)
        except Exception:  # noqa: BLE001
            pass
    if kind != "none" and kind not in _ATTACHED:
        if kind == "console":
            down = SimpleSpanProcessor(ConsoleSpanExporter())
        elif kind == "memory":
            MEMORY = MEMORY or InMemorySpanExporter()
            down = SimpleSpanProcessor(MEMORY)
        elif kind == "otlp":  # requires opentelemetry-exporter-otlp
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter  # type: ignore
            down = BatchSpanProcessor(OTLPSpanExporter())
        else:
            raise ValueError(f"OTEL_EXPORTER={kind!r}")
        TAIL = TailSamplingProcessor(down, slow_ms=float(os.environ.get("OTEL_SLOW_MS", "200")),
                                     ratio=float(os.environ.get("OTEL_SAMPLE_RATIO", "0.01")))
        _PROVIDER.add_span_processor(TAIL)
        _ATTACHED.add(kind)
    if TAIL is not None:  # allow tests / reconfig to change thresholds
        TAIL.slow_ns = float(os.environ.get("OTEL_SLOW_MS", "200")) * 1e6
        TAIL.ratio = float(os.environ.get("OTEL_SAMPLE_RATIO", "0.01"))
    _EXPORTER = kind
    return trace.get_tracer("slaforge")


def tracer() -> trace.Tracer:
    return trace.get_tracer("slaforge")


def enabled() -> bool:
    return _EXPORTER not in (None, "none")


@contextmanager
def span(name: str, **attrs):
    """No-op cheap path when tracing is disabled."""
    if not enabled():
        yield None
        return
    with tracer().start_as_current_span(name) as s:
        for k, v in attrs.items():
            if v is not None:
                s.set_attribute(k, v)
        yield s


def mark_error(s, code: str) -> None:
    if s is not None:
        s.set_status(Status(StatusCode.ERROR, code))
        s.set_attribute("error.code", code)


def current_traceparent() -> dict:
    carrier: dict = {}
    if enabled():
        inject(carrier)
    return carrier


def trace_id_hex() -> str | None:
    if not enabled():
        return None
    ctx = trace.get_current_span().get_span_context()
    return format(ctx.trace_id, "032x") if ctx.is_valid else None


@contextmanager
def continued(carrier: dict | None, name: str, **attrs):
    """Continue a trace in another process (model server / persistence worker)."""
    if not enabled():
        yield None
        return
    token = otel_context.attach(extract(carrier or {}))
    try:
        with span(name, **attrs) as s:
            yield s
    finally:
        otel_context.detach(token)
