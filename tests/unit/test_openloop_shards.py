"""Multi-process load generator: shard records merge losslessly, and N shards at rate/N
offer the same load as one generator at the full rate."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "benchmarks"))
from openloop import Rec, read_raw, schedule, write_raw  # noqa: E402


def test_raw_roundtrip(tmp_path):
    recs = [Rec("realtime", 0.1, 0.1005, 0.13, 200, "", "small", 29.5, 1),
            Rec("batch", 0.2, 0.2, 0.0, -1, "ConnectError", "", -1.0, -1)]
    p = str(tmp_path / "r.csv.gz")
    write_raw(recs, p)
    back = read_raw(p)
    assert [(r.tier, r.status, r.error, r.model, r.deadline_met) for r in back] == \
           [("realtime", 200, "", "small", 1), ("batch", -1, "ConnectError", "", -1)]
    assert abs(back[0].done_s - 0.13) < 1e-6 and abs(back[0].server_e2e_ms - 29.5) < 1e-3


def test_sharded_schedule_offers_same_rate():
    rate, dur, n = 400.0, 60.0, 4
    single = len(schedule({"standard": rate}, dur, 1, True))
    sharded = sum(len(schedule({"standard": rate / n}, dur, 1000 + i, True)) for i in range(n))
    expected = rate * dur
    # Poisson count sd = sqrt(24000) ~ 155; both within 4 sd of the target
    assert abs(single - expected) < 620 and abs(sharded - expected) < 620
