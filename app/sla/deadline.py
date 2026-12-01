from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone


def now_ns() -> int:
    return time.perf_counter_ns()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Deadline:
    """Monotonic per-request deadline. Wall-clock time is never used for durations."""
    budget_ms: int
    start_ns: int = field(default_factory=now_ns)

    @property
    def elapsed_ms(self) -> float:
        return (now_ns() - self.start_ns) / 1e6

    @property
    def remaining_ms(self) -> float:
        return self.budget_ms - self.elapsed_ms

    @property
    def remaining_s(self) -> float:
        return max(0.0, self.remaining_ms / 1000.0)

    def expired(self) -> bool:
        return self.remaining_ms <= 0
