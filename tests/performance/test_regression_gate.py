"""The gate must FAIL on each deliberately injected problem (plan item 39)."""
import copy
import json
import os

import pytest

from benchmarks.regression_gate import GateError, compare


def tier(n=1000, p50=10.0, p95=30.0, p99=60.0, sr=1.0, rps=100.0, err5=0):
    return {"offered": n, "success_rate": sr, "p50_ms": p50, "p95_ms": p95, "p99_ms": p99,
            "success_rps": rps, "sla_compliant_goodput_rps": rps, "server_errors_5xx": err5}


BASE = {
    "manifest": {"valid": True, "invalid_reasons": [], "workload_hash": "w", "config_hash": "c", "backend_mode": "simulated",
                 "target": "v2", "hardware": {"fingerprint": "hw"}},
    "summary": {"ALL": tier(), "realtime": tier(p95=20.0)},
    "recon": {"all_ok": True, "checks": {}},
}


def write(tmp, name, run):
    d = os.path.join(tmp, name)
    os.makedirs(d)
    json.dump(run["manifest"], open(os.path.join(d, "manifest.json"), "w"))
    json.dump({"summary": run["summary"], "generator": {}}, open(os.path.join(d, "load_summary.json"), "w"))
    if run.get("recon") is not None:
        json.dump(run["recon"], open(os.path.join(d, "reconciliation.json"), "w"))
    return d


def gate(tmp_path, mutate, mode="strict"):
    import tempfile
    cand = copy.deepcopy(BASE)
    mutate(cand)
    d = tempfile.mkdtemp(dir=str(tmp_path))
    return compare(write(d, "b", BASE), write(d, "c", cand), mode)


def test_identical_runs_pass(tmp_path):
    assert gate(tmp_path, lambda c: None) == []


def test_injected_latency_regression_fails(tmp_path):
    f = gate(tmp_path, lambda c: c["summary"]["realtime"].update(p95_ms=25.0))
    assert any("realtime" in x and "p95_ms" in x for x in f)


def test_reduced_capacity_fails(tmp_path):
    f = gate(tmp_path, lambda c: c["summary"]["ALL"].update(success_rps=80.0, sla_compliant_goodput_rps=80.0))
    assert any("success_rps" in x for x in f)


def test_fast_http_errors_fail_even_though_latency_improves(tmp_path):
    def m(c):
        c["summary"]["ALL"].update(p50_ms=2.0, p95_ms=5.0, p99_ms=9.0, success_rate=0.99, server_errors_5xx=10)
    f = gate(tmp_path, m)
    assert any("error rate" in x for x in f) and any("5xx" in x for x in f)


def test_missing_percentile_is_an_error_not_zero(tmp_path):
    with pytest.raises(GateError):
        gate(tmp_path, lambda c: c["summary"]["ALL"].pop("p95_ms"))


def test_nan_metric_is_an_error(tmp_path):
    with pytest.raises(GateError):
        gate(tmp_path, lambda c: c["summary"]["ALL"].update(p99_ms=float("nan")))


def test_corrupt_artifact_is_an_error(tmp_path):
    b = write(str(tmp_path), "b", BASE)
    c = write(str(tmp_path), "c", BASE)
    open(os.path.join(c, "load_summary.json"), "w").write('{"summary": {"ALL": {"p95')
    with pytest.raises(GateError):
        compare(b, c)


def test_insufficient_samples_fail(tmp_path):
    f = gate(tmp_path, lambda c: c["summary"]["realtime"].update(offered=40))
    assert any("insufficient samples" in x for x in f)


def test_incompatible_baseline_rejected(tmp_path):
    with pytest.raises(GateError):
        gate(tmp_path, lambda c: c["manifest"].update(backend_mode="noop"))
    with pytest.raises(GateError):
        gate(tmp_path, lambda c: c["manifest"].update(workload_hash="other"))
    with pytest.raises(GateError):
        gate(tmp_path, lambda c: c["manifest"]["hardware"].update(fingerprint="ci-runner"))


def test_smoke_mode_allows_other_hardware_but_still_checks_errors(tmp_path):
    def m(c):
        c["manifest"]["hardware"]["fingerprint"] = "ci"
        c["summary"]["ALL"]["p95_ms"] = 300.0
    assert gate(tmp_path, m, mode="smoke") == []
    f = gate(tmp_path, lambda c: (c["manifest"]["hardware"].update(fingerprint="ci"),
                                  c["summary"]["ALL"].update(server_errors_5xx=3)), mode="smoke")
    assert f


def test_invalid_run_or_reconciliation_mismatch_fails(tmp_path):
    assert gate(tmp_path, lambda c: c["manifest"].update(valid=False, invalid_reasons=["lag"]))
    assert gate(tmp_path, lambda c: c["recon"].update(all_ok=False))
