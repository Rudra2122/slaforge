"""Request lifecycle: legal state transitions + per-stage timestamps.

Measurement boundaries (monotonic ns):
  t_received   first line of the inference handler (after HTTP parse + auth dependency)
  t_admitted   after rate-limit, concurrency lease and budget reservation committed
  t_queued     submitted to the model scheduler
  t_started    scheduler granted an execution slot
  t_finished   backend returned (or raised)
  t_persisted  completion transaction committed  -> e2e_ms = t_persisted - t_received

Not covered by e2e_ms: TCP accept, HTTP parsing, auth dependency, response
serialisation and network transfer. The client-side latency in benchmark raw
results covers those; the difference is reported, not hidden.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.sla.deadline import now_ns, utcnow

ALLOWED: dict[str, set[str]] = {
    "ADMITTED": {"QUEUED", "REJECTED", "FAILED", "CANCELLED", "EXPIRED"},
    "QUEUED": {"RUNNING", "EXPIRED", "CANCELLED", "REJECTED", "FAILED"},
    "RUNNING": {"COMPLETED", "FAILED", "TIMED_OUT", "CANCELLED", "EXPIRED"},
}
TERMINAL = {"COMPLETED", "FAILED", "TIMED_OUT", "CANCELLED", "EXPIRED", "REJECTED"}


class IllegalTransition(Exception):
    pass


def check_transition(src: str, dst: str) -> None:
    if src in TERMINAL:
        raise IllegalTransition(f"{src} is terminal; cannot move to {dst}")
    if dst not in ALLOWED.get(src, set()):
        raise IllegalTransition(f"{src} -> {dst} not allowed")


@dataclass
class Timeline:
    t_received: int = field(default_factory=now_ns)
    wall_received: datetime = field(default_factory=utcnow)
    t_admitted: int | None = None
    wall_admitted: datetime | None = None
    t_queued: int | None = None
    wall_queued: datetime | None = None
    t_started: int | None = None
    wall_started: datetime | None = None
    t_finished: int | None = None
    wall_finished: datetime | None = None

    def mark(self, stage: str) -> None:
        setattr(self, f"t_{stage}", now_ns())
        setattr(self, f"wall_{stage}", utcnow())

    @staticmethod
    def _ms(a: int | None, b: int | None) -> float | None:
        return None if a is None or b is None else (b - a) / 1e6

    def queue_ms(self) -> float | None:
        return self._ms(self.t_queued, self.t_started)

    def exec_ms(self) -> float | None:
        return self._ms(self.t_started, self.t_finished)

    def e2e_ms_now(self) -> float:
        return (now_ns() - self.t_received) / 1e6
