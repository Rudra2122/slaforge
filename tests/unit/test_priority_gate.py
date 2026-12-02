"""PriorityGate: token-level handover of one accelerator (found on the M3; see backends.py)."""
import threading
import time

from app.workers.backends import PriorityGate

STEP = 0.01


def _run_holder(gate, prio, steps, log, name):
    gate.acquire(prio)
    try:
        for i in range(steps):
            time.sleep(STEP)                     # one "decode step" on the device
            log.append((name, i))
            if gate.should_yield(prio):
                gate.yield_to_higher(prio)
    finally:
        gate.release()
    log.append((name, "done"))


def _scenario(policy):
    gate, log = PriorityGate(policy), []
    std = threading.Thread(target=_run_holder, args=(gate, 1, 60, log, "std"))
    std.start()
    while not gate._held:
        time.sleep(0.001)
    time.sleep(5 * STEP)                         # standard is mid-generation
    t0 = time.perf_counter()
    rt = threading.Thread(target=_run_holder, args=(gate, 0, 3, log, "rt"))
    rt.start(); rt.join()
    rt_ms = (time.perf_counter() - t0) * 1000
    std.join()
    return gate, log, rt_ms


def test_realtime_preempts_standard_at_step_boundary():
    gate, log, rt_ms = _scenario("token")
    assert log.index(("rt", "done")) < log.index(("std", "done"))
    assert gate.yields == 1
    assert rt_ms < 3 * STEP * 1000 + 2 * STEP * 1000 + 50   # its own 3 steps + <=1 step wait + slack
    # standard still completes every step, it just pauses once
    assert [x for x in log if x[0] == "std" and x[1] != "done"] == [("std", i) for i in range(60)]


def test_policy_none_is_run_to_completion_baseline():
    gate, log, rt_ms = _scenario("none")
    assert log.index(("std", "done")) < log.index(("rt", "done"))
    assert gate.yields == 0
    assert rt_ms > 40 * STEP * 1000               # waited for the rest of the standard request


def test_equal_priority_never_preempts():
    gate, log = PriorityGate("token"), []
    a = threading.Thread(target=_run_holder, args=(gate, 1, 20, log, "a"))
    a.start()
    while not gate._held:
        time.sleep(0.001)
    b = threading.Thread(target=_run_holder, args=(gate, 1, 3, log, "b"))
    b.start(); a.join(); b.join()
    assert gate.yields == 0 and log.index(("a", "done")) < log.index(("b", 0))


def test_mutual_exclusion_under_contention():
    gate, inside, violations = PriorityGate("token"), [0], [0]
    lock = threading.Lock()

    def worker(prio):
        for _ in range(30):
            gate.acquire(prio)
            with lock:
                inside[0] += 1
                violations[0] += inside[0] > 1
            time.sleep(0.0005)
            with lock:
                inside[0] -= 1
            gate.release()

    ts = [threading.Thread(target=worker, args=(p % 3,)) for p in range(6)]
    [t.start() for t in ts]; [t.join(timeout=30) for t in ts]
    assert violations[0] == 0 and not gate._held and gate._waiting == [0, 0, 0]
