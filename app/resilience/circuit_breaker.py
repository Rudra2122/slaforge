"""Per-process, per-dependency circuit breaker.

Decision: breaker state is LOCAL to each API process (not shared via Redis).
Each process observes its own failures; this avoids a Redis round trip per call
and keeps the breaker working when Redis is the thing that is failing. Cost: with
W workers, up to W*threshold failures are needed to open all breakers.
"""
from __future__ import annotations

import time
from collections import deque
from enum import Enum


class State(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int, window_s: float, open_s: float,
                 half_open_probes: int, clock=time.monotonic):
        self.name = name
        self.threshold = failure_threshold
        self.window_s = window_s
        self.open_s = open_s
        self.max_probes = half_open_probes
        self.clock = clock
        self.state = State.CLOSED
        self._failures: deque[float] = deque()
        self._opened_at = 0.0
        self._probes_in_flight = 0
        self.transitions: list[tuple[float, str]] = []

    def _set(self, s: State) -> None:
        if s != self.state:
            self.state = s
            self.transitions.append((self.clock(), s.value))

    def peek(self) -> bool:
        """Would a call be allowed right now? (no side effects; used by the router)"""
        if self.state == State.OPEN:
            return self.clock() - self._opened_at >= self.open_s
        if self.state == State.HALF_OPEN:
            return self._probes_in_flight < self.max_probes
        return True

    def allow(self) -> bool:
        now = self.clock()
        if self.state == State.OPEN:
            if now - self._opened_at < self.open_s:
                return False
            self._set(State.HALF_OPEN)
            self._probes_in_flight = 0
        if self.state == State.HALF_OPEN:
            if self._probes_in_flight >= self.max_probes:
                return False
            self._probes_in_flight += 1
        return True

    def record_success(self) -> None:
        if self.state == State.HALF_OPEN:
            self._probes_in_flight = max(0, self._probes_in_flight - 1)
            self._failures.clear()
            self._set(State.CLOSED)

    def record_failure(self) -> None:
        now = self.clock()
        if self.state == State.HALF_OPEN:
            self._probes_in_flight = max(0, self._probes_in_flight - 1)
            self._opened_at = now
            self._set(State.OPEN)
            return
        self._failures.append(now)
        while self._failures and now - self._failures[0] > self.window_s:
            self._failures.popleft()
        if len(self._failures) >= self.threshold:
            self._opened_at = now
            self._set(State.OPEN)

    def release_probe(self) -> None:
        """Call was allowed but neither succeeded nor failed (e.g. cancelled)."""
        if self.state == State.HALF_OPEN:
            self._probes_in_flight = max(0, self._probes_in_flight - 1)
