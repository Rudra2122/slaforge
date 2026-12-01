"""Multiprocess telemetry reconciliation: 4 Gunicorn workers + persistence worker.
Client successes must equal Postgres COMPLETED, the aggregated Prometheus counter,
ledger rows and analytics rows delivered through the Redis stream."""
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.mark.slow
def test_four_worker_counters_reconcile(tmp_path):
    r = subprocess.run([sys.executable, "benchmarks/run_bench.py", "--target", "v2", "--label", "pytest_recon",
                        "--rate", "standard=40", "--rate", "batch=20", "--duration", "6", "--port", "8177",
                        "--db", "slaforge_bench_test", "--redis", "redis://localhost:6379/4",
                        "--out-root", str(tmp_path)], cwd=ROOT, capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    run = [d for d in os.listdir(tmp_path)][0]
    rec = json.load(open(tmp_path / run / "reconciliation.json"))
    assert rec["all_ok"], rec["checks"]
    m = json.load(open(tmp_path / run / "manifest.json"))
    assert all(len(v) == 64 for v in m["artifacts"].values())
