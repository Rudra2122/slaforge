"""Apple Silicon power/thermal collector built on `powermetrics`.

STATUS: the parser is unit-tested against a SYNTHETIC fixture shaped like
`powermetrics -f plist` output (tests/performance/fixtures). It has NOT been run on
Rudra's M3 from this repo's CI. Before trusting numbers:
  1. run `sudo powermetrics --samplers cpu_power,gpu_power,thermal -i 500 -n 2 -f plist`
     on the target Mac and confirm the keys below exist for that macOS version;
  2. keep the machine on AC power, lid open, fixed ambient, background apps closed;
  3. record those conditions in the run manifest.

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
    return PowerSample(mono_s=mono_s, elapsed_ns=d.get("elapsed_ns"),
                       cpu_mw=p.get("cpu_power"), gpu_mw=gpu, ane_mw=p.get("ane_power"),
                       combined_mw=combined, thermal_pressure=d.get("thermal_pressure"))


def split_stream(buf: bytes) -> tuple[list[bytes], bytes]:
    """powermetrics separates plist documents with NUL bytes."""
    parts = buf.split(b"\x00")
    return [p for p in parts[:-1] if p.strip()], parts[-1]


@dataclass
class PowerCollector:
    interval_ms: int = 500
    samples: list[PowerSample] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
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
