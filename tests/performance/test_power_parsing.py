"""Parser + integrator tests. The plist below is SYNTHETIC (hand-built to the
documented powermetrics plist shape); it is not a capture from real hardware."""
import plistlib

import pytest

from app.telemetry.collectors.macos_power import parse_plist_sample, split_stream
from app.telemetry.energy import collector_health, efficiency, integrate_joules


def synthetic(cpu=4000.0, gpu=1000.0, ane=0.0, thermal="Nominal", combined=True, clusters=None):
    proc = {"cpu_power": cpu, "gpu_power": gpu, "ane_power": ane}
    if clusters is not None:
        proc["clusters"] = clusters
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


def test_power_exporter_gauges_from_samples():
    from prometheus_client import CollectorRegistry, generate_latest
    from app.telemetry.power_exporter import PowerGauges
    reg = CollectorRegistry()
    g = PowerGauges(reg)
    g.update(parse_plist_sample(synthetic(cpu=4000, gpu=1500, thermal="Fair"), 10.0))
    g.tick(12.5)
    out = generate_latest(reg).decode()
    assert 'slaforge_soc_power_watts{component="combined"} 5.5' in out
    assert 'slaforge_thermal_pressure{level="Fair"} 1.0' in out
    assert 'slaforge_thermal_pressure{level="Nominal"} 0.0' in out
    assert "slaforge_power_sample_age_seconds 2.5" in out


def test_resource_sampler_sets_process_and_host_metrics():
    from prometheus_client import REGISTRY, generate_latest
    from app.telemetry.resources import ResourceSampler
    r = ResourceSampler("api").sample_once()
    assert r["rss"] > 10_000_000
    out = generate_latest(REGISTRY).decode()
    assert 'slaforge_process_rss_bytes{role="api"}' in out
    assert "slaforge_host_memory_available_bytes" in out


def test_cluster_frequency_and_activity():
    from app.telemetry.collectors.macos_power import keys_seen
    from app.telemetry.energy import cluster_summary
    cl = [{"name": "E-Cluster", "freq_hz": 1_000_000_000.0, "idle_ratio": 0.75},
          {"name": "P-Cluster", "freq_hz": 3_000_000_000.0, "idle_ratio": 0.5}, "junk"]
    a = parse_plist_sample(synthetic(clusters=cl), 1.0)
    b = parse_plist_sample(synthetic(clusters=[{"name": "P-Cluster", "freq_hz": 1_000_000_000.0, "idle_ratio": 0.0}]), 2.0)
    assert a.clusters["P-Cluster"] == {"mhz": 3000.0, "active": 0.5}
    summ = cluster_summary([a, b], 0, 3)
    assert summ["P-Cluster"]["mean_mhz"] == 2000.0 and summ["P-Cluster"]["mean_active"] == 0.75
    assert summ["E-Cluster"]["samples"] == 1
    assert keys_seen(synthetic(clusters=cl))["cluster_names"] == ["E-Cluster", "P-Cluster"]
    # missing keys degrade to None, never raise
    assert parse_plist_sample(synthetic(clusters=[{"name": "X"}]), 0).clusters["X"] == {"mhz": None, "active": None}
