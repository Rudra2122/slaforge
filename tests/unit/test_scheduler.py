import asyncio

import pytest

from app.scheduler.scheduler import Expired, ModelScheduler, QueueFull, SchedulerClosed
from app.sla.deadline import Deadline


async def hold(s, tier, dl_ms, est, hold_s, log, tag):
    slot = await s.acquire(tier, Deadline(dl_ms), est)
    log.append(tag)
    await asyncio.sleep(hold_s)
    slot.release()


async def test_bounded_concurrency():
    s = ModelScheduler("m", slots=3, reserved_realtime=1, queue_capacity=100)
    peak = 0

    async def job():
        nonlocal peak
        async with await s.acquire("realtime", Deadline(5000), 1):
            peak = max(peak, s.running)
            await asyncio.sleep(0.01)

    await asyncio.gather(*[job() for _ in range(30)])
    assert peak == 3 and s.running == 0


async def test_reserved_slots_protect_realtime_from_batch_flood():
    s = ModelScheduler("m", slots=4, reserved_realtime=2, queue_capacity=1000)
    log = []
    batch = [asyncio.create_task(hold(s, "batch", 10_000, 1, 0.05, log, "b")) for _ in range(50)]
    await asyncio.sleep(0.005)
    assert s.running_nonrt == 2  # batch capped at slots - reserved
    t0 = asyncio.get_running_loop().time()
    await hold(s, "realtime", 1000, 1, 0, log, "rt")
    waited = asyncio.get_running_loop().time() - t0
    assert waited < 0.01, "realtime must get a reserved slot immediately"
    for t in batch:
        t.cancel()
    await asyncio.gather(*batch, return_exceptions=True)


async def test_realtime_served_before_queued_batch():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=100)
    log = []
    first = asyncio.create_task(hold(s, "batch", 10_000, 1, 0.02, log, "b0"))
    await asyncio.sleep(0.001)
    waiters = [asyncio.create_task(hold(s, "batch", 10_000, 1, 0, log, f"b{i}")) for i in range(1, 4)]
    await asyncio.sleep(0.001)
    rt = asyncio.create_task(hold(s, "realtime", 10_000, 1, 0, log, "rt"))
    await asyncio.gather(first, rt, *waiters)
    assert log.index("rt") == 1


async def test_drr_weights_standard_over_batch():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=1000)
    log = []
    blocker = asyncio.create_task(hold(s, "standard", 60_000, 50, 0.01, log, "x"))
    await asyncio.sleep(0.001)
    tasks = [asyncio.create_task(hold(s, "batch", 60_000, 50, 0, log, "b")) for _ in range(40)]
    tasks += [asyncio.create_task(hold(s, "standard", 60_000, 50, 0, log, "s")) for _ in range(40)]
    await asyncio.gather(blocker, *tasks)
    window = log[1:41]
    ratio = window.count("s") / max(1, window.count("b"))
    assert 2.0 <= ratio <= 4.0, (ratio, window)  # weights 3:1


async def test_queue_full_rejects():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=2)
    log = []
    t = [asyncio.create_task(hold(s, "batch", 10_000, 1, 0.05, log, i)) for i in range(3)]
    await asyncio.sleep(0.005)
    with pytest.raises(QueueFull):
        await s.acquire("batch", Deadline(10_000), 1)
    await asyncio.gather(*t)


async def test_deadline_expires_in_queue_and_frees_nothing():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=10)
    log = []
    t = asyncio.create_task(hold(s, "standard", 10_000, 1, 0.1, log, "long"))
    await asyncio.sleep(0.001)
    with pytest.raises(Expired):
        await s.acquire("standard", Deadline(20), 1)
    assert s.depth() == 0
    await t
    assert s.running == 0


async def test_infeasible_job_expired_at_dispatch_not_run():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=10)
    log = []
    t = asyncio.create_task(hold(s, "standard", 10_000, 1, 0.05, log, "a"))
    await asyncio.sleep(0.001)
    # est 80 ms but only 100 ms deadline and 50 ms wait => infeasible when dispatched
    with pytest.raises(Expired):
        await s.acquire("standard", Deadline(100), 80)
    await t
    assert s.stats["expired_in_queue"] == 1


async def test_cancellation_while_queued_and_after_grant():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=10)
    slot = await s.acquire("standard", Deadline(10_000), 1)
    w = asyncio.create_task(s.acquire("standard", Deadline(10_000), 1))
    await asyncio.sleep(0.001)
    w.cancel()
    with pytest.raises(asyncio.CancelledError):
        await w
    assert s.depth() == 0
    slot.release()
    assert s.running == 0


async def test_close_cancels_queued():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=10)
    slot = await s.acquire("batch", Deadline(10_000), 1)
    w = asyncio.create_task(s.acquire("batch", Deadline(10_000), 1))
    await asyncio.sleep(0.001)
    assert s.close() == 1
    with pytest.raises(SchedulerClosed):
        await w
    slot.release()
    with pytest.raises(SchedulerClosed):
        await s.acquire("batch", Deadline(10_000), 1)


async def test_release_idempotent():
    s = ModelScheduler("m", slots=2, reserved_realtime=0, queue_capacity=10)
    slot = await s.acquire("batch", Deadline(1000), 1)
    slot.release()
    slot.release()
    assert s.running == 0


async def test_fifo_ablation_has_no_priority():
    s = ModelScheduler("m", slots=1, reserved_realtime=0, queue_capacity=100, fifo=True)
    log = []
    first = asyncio.create_task(hold(s, "batch", 10_000, 1, 0.02, log, "b0"))
    await asyncio.sleep(0.001)
    waiters = [asyncio.create_task(hold(s, "batch", 10_000, 1, 0, log, f"b{i}")) for i in range(1, 4)]
    await asyncio.sleep(0.001)
    rt = asyncio.create_task(hold(s, "realtime", 10_000, 1, 0, log, "rt"))
    await asyncio.gather(first, rt, *waiters)
    assert log[-1] == "rt"
