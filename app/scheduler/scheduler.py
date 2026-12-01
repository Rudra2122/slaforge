"""Per-model bounded execution scheduler (one instance per model per process).

V1 had no queue at all: router.py read LLEN queue:small / queue:large, but nothing
ever pushed to those keys, so 'queue depth' was always 0 and the endpoint called
the model directly with unbounded concurrency.

Policy:
  * S execution slots. R of them are reserved: non-realtime work may occupy at
    most S-R slots, so batch floods cannot take the last slots from realtime.
  * Realtime queue is served first (strict priority).
  * Standard and batch share the remaining capacity via Deficit Round Robin with
    cost = estimated execution ms (weights: standard 3, batch 1).
  * Each tier queue is bounded; a full queue rejects immediately (backpressure).
  * At dispatch time a job whose remaining deadline is below its estimated
    execution time is EXPIRED instead of run (do not waste capacity on work that
    will miss anyway).
  * Waiting is bounded by the request deadline.
"""
from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field

from app.sla.deadline import Deadline, now_ns

WEIGHTS = {"standard": 3, "batch": 1}
QUANTUM_MS = 50.0


class QueueFull(Exception):
    pass


class Expired(Exception):
    """Deadline passed (or became infeasible) before a slot was granted."""


class SchedulerClosed(Exception):
    pass


@dataclass
class Job:
    tier: str
    deadline: Deadline
    est_exec_ms: float
    fut: asyncio.Future = field(default_factory=lambda: asyncio.get_running_loop().create_future())
    enq_ns: int = field(default_factory=now_ns)


class Slot:
    """Async context manager returned by acquire(); releasing is idempotent."""
    def __init__(self, sched: "ModelScheduler", tier: str):
        self._s, self.tier, self._released = sched, tier, False

    def release(self) -> None:
        if not self._released:
            self._released = True
            self._s._on_release(self.tier)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.release()


class ModelScheduler:
    def __init__(self, name: str, slots: int, reserved_realtime: int, queue_capacity: int, fifo: bool = False):
        if reserved_realtime >= slots:
            raise ValueError("reserved_realtime must be < slots")
        # fifo=True is an ABLATION baseline: every tier shares one FIFO queue, nothing reserved.
        self.fifo = fifo
        if fifo:
            reserved_realtime = 0
        self.name = name
        self.slots = slots
        self.reserved = reserved_realtime
        self.capacity = queue_capacity
        self.running = 0
        self.running_nonrt = 0
        self.queues: dict[str, deque[Job]] = {"realtime": deque(), "standard": deque(), "batch": deque(),
                                              "fifo": deque()}
        self.deficit = {"standard": 0.0, "batch": 0.0}
        self._drr_order = deque(["standard", "batch"])
        self._turn_fresh = True
        self.closed = False
        # counters for telemetry/tests
        self.stats = {"dispatched": 0, "expired_in_queue": 0, "rejected_full": 0, "cancelled": 0}

    # ── introspection (used by router + metrics) ─────────────────────────────
    def depth(self, tier: str | None = None) -> int:
        return len(self.queues[tier]) if tier else sum(len(q) for q in self.queues.values())

    def oldest_age_ms(self) -> float:
        heads = [q[0].enq_ns for q in self.queues.values() if q]
        return (now_ns() - min(heads)) / 1e6 if heads else 0.0

    def queued_work_ahead_ms(self, tier: str) -> float:
        """Estimated work that will be served before a new job of `tier`."""
        if self.fifo:
            return sum(j.est_exec_ms for j in self.queues["fifo"])
        tiers = ["realtime"] if tier == "realtime" else ["realtime", "standard", "batch"]
        return sum(j.est_exec_ms for t in tiers for j in self.queues[t])

    def _can_run(self, tier: str) -> bool:
        if self.running >= self.slots:
            return False
        if tier == "fifo":
            return True
        if tier != "realtime" and self.running_nonrt >= self.slots - self.reserved:
            return False
        return True

    # ── API ──────────────────────────────────────────────────────────────────
    async def acquire(self, tier: str, deadline: Deadline, est_exec_ms: float) -> Slot:
        if self.closed:
            raise SchedulerClosed(self.name)
        if self.fifo:
            tier = "fifo"
        q = self.queues[tier]
        # fast path: nothing of equal/higher priority waiting and capacity free
        ahead = self.depth("realtime") if tier == "realtime" else self.depth()
        if self.fifo:
            ahead = self.depth("fifo")
        if ahead == 0 and self._can_run(tier):
            if deadline.remaining_ms < est_exec_ms:
                raise Expired("infeasible_at_admission")
            self._start(tier)
            return Slot(self, tier)
        if len(q) >= self.capacity:
            self.stats["rejected_full"] += 1
            raise QueueFull(f"{self.name}/{tier}")
        job = Job(tier, deadline, est_exec_ms)
        q.append(job)
        try:
            await asyncio.wait_for(asyncio.shield(job.fut), timeout=deadline.remaining_s)
        except asyncio.TimeoutError:
            if job.fut.done() and not job.fut.cancelled() and job.fut.exception() is None:
                return Slot(self, tier)  # granted at the same instant as the timeout
            self._remove(job)
            self.stats["expired_in_queue"] += 1
            raise Expired("deadline_in_queue")
        except asyncio.CancelledError:
            # client/request cancelled: if a slot was already granted, give it back
            if job.fut.done() and not job.fut.cancelled() and job.fut.exception() is None:
                self._on_release(tier)
            else:
                self._remove(job)
            self.stats["cancelled"] += 1
            raise
        return Slot(self, tier)  # job.fut result True => slot transferred to us; or raises

    # ── internals ────────────────────────────────────────────────────────────
    def _remove(self, job: Job) -> None:
        try:
            self.queues[job.tier].remove(job)
        except ValueError:
            pass
        if not job.fut.done():
            job.fut.cancel()

    def _start(self, tier: str) -> None:
        self.running += 1
        if tier != "realtime":
            self.running_nonrt += 1
        self.stats["dispatched"] += 1

    def _on_release(self, tier: str) -> None:
        self.running -= 1
        if tier != "realtime":
            self.running_nonrt -= 1
        assert self.running >= 0 and self.running_nonrt >= 0
        self._dispatch()

    def _grant(self, job: Job) -> bool:
        if job.fut.done():  # cancelled/timed-out waiter
            return False
        if job.deadline.remaining_ms < job.est_exec_ms:
            job.fut.set_exception(Expired("infeasible_at_dispatch"))
            self.stats["expired_in_queue"] += 1
            return False
        self._start(job.tier)
        job.fut.set_result(True)
        return True

    def _dispatch(self) -> None:
        if self.fifo:
            fq = self.queues["fifo"]
            while fq and self._can_run("fifo"):
                self._grant(fq.popleft())
            return
        # 1) realtime strict priority
        rq = self.queues["realtime"]
        while rq and self._can_run("realtime"):
            self._grant(rq.popleft())
        # 2) DRR between standard and batch: each queue receives one quantum per turn,
        #    serves while its deficit covers the head job's cost, then yields the turn.
        guard = 0
        while self._can_run("standard") and (self.queues["standard"] or self.queues["batch"]):
            guard += 1
            if guard > 10_000:
                break
            tier = self._drr_order[0]
            q = self.queues[tier]
            if not q:
                self.deficit[tier] = 0.0
                self._next_turn()
                continue
            if self._turn_fresh:
                self.deficit[tier] += WEIGHTS[tier] * QUANTUM_MS
                self._turn_fresh = False
            head = q[0]
            if self.deficit[tier] >= head.est_exec_ms:
                q.popleft()
                if self._grant(head):
                    self.deficit[tier] -= head.est_exec_ms
            else:
                self._next_turn()

    def _next_turn(self) -> None:
        self._drr_order.rotate(-1)
        self._turn_fresh = True

    def close(self) -> int:
        """Shutdown: stop accepting, cancel everything queued. Returns cancelled count."""
        self.closed = True
        n = 0
        for q in self.queues.values():
            while q:
                j = q.popleft()
                if not j.fut.done():
                    j.fut.set_exception(SchedulerClosed(self.name))
                    n += 1
        return n
