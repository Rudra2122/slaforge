"""Import CompilerBench model-level characterisation as SLAForge routing priors (plan item 37).

CompilerBench (github.com/Rudra2122/compilerbench, workloads/llm/bench.py) writes
runs/llm/<run_id>/{manifest.json, results.json}. Per model id it records, for each prompt
length L: ttft_ms_p50, prefill_tps_p50, decode_tps_p50 (plus perplexity, greedy-token
agreement vs its reference model, and SoC mJ/token when run with --energy).

SLAForge uses those numbers ONLY as cold-start priors for the latency estimator:
    exec_ms(n_in, n_out) ~= TTFT(n_in) + n_out / decode_tps * 1000
Live observations replace the prior as soon as a workload segment has router_min_samples.

Compatibility rules (a profile from another machine/runtime is not evidence here):
  * hardware: profile manifest hardware.chip (macOS) or machine must match this host
  * runtime: the profile's backend (mlx / ollama / transformers) must match SLAForge's
  * a mismatch raises ProfileIncompatible unless allow_mismatch=True, in which case the
    profile is loaded but flagged `compatible=False` and NOT used for priors.
The two projects stay independently runnable; this module only reads JSON files.
"""
from __future__ import annotations

import bisect
import json
import platform
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


class ProfileIncompatible(Exception):
    pass


@dataclass
class ModelProfile:
    source_run: str
    model_id: str
    backend: str
    precision: str
    hardware: dict
    compatible: bool
    ttft_ms_by_len: dict[int, float] = field(default_factory=dict)
    decode_tps_by_len: dict[int, float] = field(default_factory=dict)
    perplexity: float | None = None
    agreement_vs_reference: float | None = None
    mj_per_token: float | None = None
    reasons: list[str] = field(default_factory=list)

    def _interp(self, table: dict[int, float], n: int) -> float | None:
        if not table:
            return None
        xs = sorted(table)
        if n <= xs[0]:
            return table[xs[0]]
        if n >= xs[-1]:
            # extrapolate TTFT linearly in prompt length past the largest measured point
            if len(xs) >= 2:
                x0, x1 = xs[-2], xs[-1]
                slope = (table[x1] - table[x0]) / (x1 - x0)
                return table[x1] + slope * (n - x1)
            return table[xs[-1]]
        i = bisect.bisect_left(xs, n)
        x0, x1 = xs[i - 1], xs[i]
        return table[x0] + (table[x1] - table[x0]) * (n - x0) / (x1 - x0)

    def predict_exec_ms(self, n_in: int, n_out: int) -> float | None:
        ttft = self._interp(self.ttft_ms_by_len, n_in)
        tps = self._interp(self.decode_tps_by_len, n_in)
        if ttft is None or not tps:
            return None
        return ttft + n_out / tps * 1000.0


def host_identity() -> dict:
    info = {"machine": platform.machine(), "system": platform.system()}
    if platform.system() == "Darwin":
        try:
            info["chip"] = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
        except Exception:  # noqa: BLE001
            pass
    return info


def _hardware_matches(profile_hw: dict, host: dict) -> tuple[bool, str]:
    if "chip" in profile_hw or "chip" in host:
        ok = profile_hw.get("chip") == host.get("chip")
        return ok, "" if ok else f"chip {profile_hw.get('chip')!r} != host {host.get('chip')!r}"
    ok = profile_hw.get("machine") == host.get("machine")
    return ok, "" if ok else f"machine {profile_hw.get('machine')!r} != host {host.get('machine')!r}"


def load_compilerbench_run(run_dir: str | Path, model_id: str, runtime_backend: str,
                           host: dict | None = None, allow_mismatch: bool = False) -> ModelProfile:
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text())
    results = json.loads((run_dir / "results.json").read_text())
    if results.get("status") != "complete":
        raise ProfileIncompatible(f"{run_dir}: run status {results.get('status')!r} (need 'complete')")
    r = results["results"].get(model_id)
    if r is None:
        raise ProfileIncompatible(f"{model_id} not in {run_dir}")
    if r.get("errors"):
        raise ProfileIncompatible(f"{model_id} has errors in {run_dir}: {r['errors'][:2]}")
    spec = r.get("spec", {})
    host = host or host_identity()
    reasons = []
    hw_ok, why = _hardware_matches(manifest.get("hardware", {}), host)
    if not hw_ok:
        reasons.append(why)
    if spec.get("backend") != runtime_backend:
        reasons.append(f"backend {spec.get('backend')!r} != SLAForge runtime {runtime_backend!r}")
    if manifest.get("git_dirty"):
        reasons.append("profile run was made from a dirty CompilerBench tree")
    compatible = not [x for x in reasons if not x.startswith("profile run was made from a dirty")]
    if not compatible and not allow_mismatch:
        raise ProfileIncompatible("; ".join(reasons))
    prof = ModelProfile(source_run=manifest.get("run_id", run_dir.name), model_id=model_id,
                        backend=spec.get("backend", "?"), precision=spec.get("precision", "?"),
                        hardware=manifest.get("hardware", {}), compatible=compatible, reasons=reasons)
    for L, s in (r.get("summary") or {}).items():
        if s.get("ttft_ms_p50") is not None:
            prof.ttft_ms_by_len[int(L)] = float(s["ttft_ms_p50"])
        if s.get("decode_tps_p50"):
            prof.decode_tps_by_len[int(L)] = float(s["decode_tps_p50"])
    prof.perplexity = (r.get("perplexity") or {}).get("value")
    prof.agreement_vs_reference = (r.get("agreement_vs_reference") or {}).get("mean_match_frac")
    prof.mj_per_token = (r.get("energy") or {}).get("gross_mj_per_token")
    return prof


class ProfilePriors:
    """Callable used by LatencyEstimator for cold-start values: (model, n_in, n_out) -> ms | None."""

    def __init__(self, profiles: dict[str, ModelProfile]):
        self.profiles = {k: v for k, v in profiles.items() if v.compatible}

    def __call__(self, model: str, n_in: int, n_out: int) -> float | None:
        p = self.profiles.get(model)
        return p.predict_exec_ms(n_in, n_out) if p else None

    def describe(self) -> dict:
        return {m: {"source_run": p.source_run, "model_id": p.model_id, "backend": p.backend,
                    "precision": p.precision, "perplexity": p.perplexity,
                    "agreement_vs_reference": p.agreement_vs_reference, "mj_per_token": p.mj_per_token}
                for m, p in self.profiles.items()}
