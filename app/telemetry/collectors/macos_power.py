"""Apple Silicon power/thermal collector built on `powermetrics`.

STATUS: power/thermal keys verified on Rudra's M3 (macOS 26, 2026-12-02 runs: 98 % sample
coverage). Per-cluster CPU frequency/activity (`clusters`) is parsed defensively: the first
sample's key names are recorded in `keys_seen` so a run shows whether they were present.
Keep the machine on AC power, lid open, background apps closed.

Scope of the numbers: SYSTEM-level CPU/GPU/ANE package power as reported by the
SoC's energy model. They are not wall power, not per-process, and not per-tenant.
Per-request energy = system energy over the window / completed requests, i.e. an
average attribution, not a measurement of any single request.
"""
from __future__ import annotations

import plistlib
import subprocess
import threading
import time
from dataclasses import dataclass, field


@dataclass
class PowerSample:
    mono_s: float           # monotonic time of receipt (clock-aligned with the load generator)
    elapsed_ns: int | None  # powermetrics' own sample interval
    cpu_mw: float | None
    gpu_mw: float | None
    ane_mw: float | None
    combined_mw: float | None
    thermal_pressure: str | None
    clusters: dict = field(default_factory=dict)   # name -> {"mhz": float|None, "active": float|None}


def parse_plist_sample(raw: bytes, mono_s: float) -> PowerSample:
    d = plistlib.loads(raw)
    p = d.get("processor", {}) or {}
    gpu = p.get("gpu_power")
    if gpu is None:
        gpu = (d.get("gpu") or {}).get("gpu_power")
    combined = p.get("combined_power")
    parts = [p.get("cpu_power"), gpu, p.get("ane_power")]
    if combined is None and all(x is not None for x in parts):
        combined = sum(parts)
    clusters = {}
    for c in p.get("clusters") or []:
        if not isinstance(c, dict) or "name" not in c:
            continue
        hz, idle = c.get("freq_hz"), c.get("idle_ratio")
        clusters[str(c["name"])] = {"mhz": hz / 1e6 if isinstance(hz, (int, float)) else None,
                                    "active": 1.0 - idle if isinstance(idle, (int, float)) else None}
    return PowerSample(mono_s=mono_s, elapsed_ns=d.get("elapsed_ns"),
                       cpu_mw=p.get("cpu_power"), gpu_mw=gpu, ane_mw=p.get("ane_power"),
                       combined_mw=combined, thermal_pressure=d.get("thermal_pressure"), clusters=clusters)


def keys_seen(raw: bytes) -> dict:
    d = plistlib.loads(raw)
    p = d.get("processor", {}) or {}
    cl = [c for c in (p.get("clusters") or []) if isinstance(c, dict)]
    return {"top": sorted(d), "processor": sorted(p), "cluster": sorted(cl[0]) if cl else [],
            "cluster_names": [c.get("name") for c in cl]}


def split_stream(buf: bytes) -> tuple[list[bytes], bytes]:
    """powermetrics separates plist documents with NUL bytes."""
    parts = buf.split(b"\x00")
    return [p for p in parts[:-1] if p.strip()], parts[-1]


@dataclass
class PowerCollector:
    interval_ms: int = 500
    samples: list[PowerSample] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    keys: dict = field(default_factory=dict)
    _proc: subprocess.Popen | None = None
    _thread: threading.Thread | None = None

    def start(self) -> None:
        cmd = ["sudo", "-n", "powermetrics", "--samplers", "cpu_power,gpu_power,thermal",
               "-i", str(self.interval_ms), "-f", "plist"]
        self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self._thread = threading.Thread(target=self._read, daemon=True)
        self._thread.start()

    def _read(self) -> None:
        buf = b""
        assert self._proc and self._proc.stdout
        while True:
            chunk = self._proc.stdout.read1(65536) if hasattr(self._proc.stdout, "read1") else self._proc.stdout.read(4096)
            if not chunk:
                break
            buf += chunk
            docs, buf = split_stream(buf)
            for doc in docs:
                try:
                    if not self.keys:
                        self.keys = keys_seen(doc)
                    self.samples.append(parse_plist_sample(doc, time.monotonic()))
                except Exception as e:  # noqa: BLE001 — collector must not die on one bad sample
                    self.errors.append(f"{type(e).__name__}: {e}")

    def stop(self) -> None:
        if self._proc:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        if self._thread:
            self._thread.join(timeout=5)
