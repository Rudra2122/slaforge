"""Thermal verdict logic on SYNTHETIC run directories (no real thermal data exists here)."""
import csv
import gzip
import json
import os

from benchmarks.thermal_analysis import verdict, windows


def make_run(tmp, *, minutes=12, rps=50, degrade_after=6, drop=0.3, thermal=True, backlog_grows=False,
             lag=False):
    d = str(tmp)
    with gzip.open(os.path.join(d, "raw_requests.csv.gz"), "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tier", "intended_s", "sent_s", "done_s", "status", "error", "model", "server_e2e_ms", "deadline_met"])
        for m in range(minutes):
            slow = m >= degrade_after
            ok_frac = (1 - drop) if slow else 1.0
            for i in range(rps * 60):
                t = m * 60 + i / rps
                ok = (i % 100) < ok_frac * 100
                lat = 0.08 if slow else 0.02
                sent = t + (0.2 if lag and slow else 0.0)
                w.writerow(["standard", t, sent, sent + lat, 200 if ok else 504, "", "small", lat * 1000, 1])
    with open(os.path.join(d, "timeseries.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["t_s", "outbox_backlog", "api_rss_mb"])
        w.writeheader()
        for s in range(0, minutes * 60, 5):
            w.writerow({"t_s": s, "outbox_backlog": (s * 5 if backlog_grows else 3), "api_rss_mb": 300})
    samples = [[s, 4000, 1000, 9000 if s > degrade_after * 60 else 6000,
                ("Serious" if s > degrade_after * 60 - 30 else "Nominal") if thermal else None]
               for s in range(0, minutes * 60, 1)]
    json.dump({"samples": samples}, open(os.path.join(d, "power.json"), "w"))
    return d


def test_consistent_with_thermal(tmp_path):
    v = verdict(windows(make_run(tmp_path)))
    assert v["verdict"] == "consistent_with_thermal" and v["thermal_rose"]
    assert "pre-heated" in v["next_step"]


def test_backlog_growth_is_an_alternative_explanation(tmp_path):
    v = verdict(windows(make_run(tmp_path, backlog_grows=True)))
    assert v["verdict"] == "alternative_explanation"
    assert any("backlog" in a for a in v["alternatives"])


def test_generator_lag_is_an_alternative_explanation(tmp_path):
    v = verdict(windows(make_run(tmp_path, lag=True)))
    assert any("generator" in a for a in v["alternatives"])


def test_no_thermal_telemetry_is_inconclusive(tmp_path):
    v = verdict(windows(make_run(tmp_path, thermal=False)))
    assert v["verdict"] in ("inconclusive", "degradation_without_thermal_pressure")


def test_stable_run_no_degradation(tmp_path):
    v = verdict(windows(make_run(tmp_path, drop=0.0, degrade_after=99)))
    assert v["verdict"] == "no_degradation"
