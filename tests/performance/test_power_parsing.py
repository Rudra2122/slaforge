"""Parser + integrator tests. The plist below is SYNTHETIC (hand-built to the
documented powermetrics plist shape); it is not a capture from real hardware."""
import plistlib

import pytest

from app.telemetry.collectors.macos_power import parse_plist_sample, split_stream
from app.telemetry.energy import collector_health, efficiency, integrate_joules


def synthetic(cpu=4000.0, gpu=1000.0, ane=0.0, thermal="Nominal", combined=True):
    proc = {"cpu_power": cpu, "gpu_power": gpu, "ane_power": ane}
    if combined:
        proc["combined_power"] = cpu + gpu + ane
    return plistlib.dumps({"elapsed_ns": 500_000_000, "processor": proc, "thermal_pressure": thermal})


def test_parse_sample():
    s = parse_plist_sample(synthetic(), 1.0)
    assert s.cpu_mw == 4000 and s.gpu_mw == 1000 and s.combined_mw == 5000 and s.thermal_pressure == "Nominal"


def test_combined_derived_when_missing():
    assert parse_plist_sample(synthetic(combined=False), 0).combined_mw == 5000


def test_stream_split_handles_partial_documents():
    a, b = synthetic(), synthetic(cpu=1)
    docs, rest = split_stream(a + b"\x00" + b[:20])
    assert len(docs) == 1 and rest == b[:20]


def test_integrate_constant_power():
    # 15 W for 120 s = 1800 J (the plan's illustrative example)
    pts = [(t * 0.5, 15_000.0) for t in range(0, 250)]
    assert integrate_joules(pts, 0, 120) == pytest.approx(1800, rel=1e-9)


def test_integrate_ramp_and_window_clipping():
    pts = [(0, 0.0), (10, 10_000.0)]   # 0 -> 10 W linearly over 10 s
    assert integrate_joules(pts, 0, 10) == pytest.approx(50)
    assert integrate_joules(pts, 5, 10) == pytest.approx(37.5)


def test_collector_health_flags_gaps():
    ok = collector_health([i * 0.5 for i in range(41)], 0, 20, 0.5)
    bad = collector_health([0, 0.5, 1.0, 15.0, 20.0], 0, 20, 0.5)
    assert ok["ok"] and not bad["ok"]


def test_efficiency_matches_plan_example():
    e = efficiency(1800, 120, successes=36_000, compliant=35_640, tokens=0)
    assert e["j_per_successful_request"] == pytest.approx(0.05)
    assert e["j_per_sla_compliant_request"] == pytest.approx(0.0505, rel=1e-3)
    assert e["compliant_requests_per_joule"] == pytest.approx(19.8)
