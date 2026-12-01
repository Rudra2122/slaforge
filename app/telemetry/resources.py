"""Runtime + host resource metrics (plan item 27, "Runtime" and "Hardware" rows).

Every process (API worker, persistence worker, model server) runs `ResourceSampler` as a
background task. Labels: role ∈ {api, persistence, model_small, model_large} only.
Prometheus multiprocess mode: process gauges use livesum (cluster total per role),
host gauges use livemax (same value seen by every process).
"""
from __future__ import annotations

import asyncio
import os

import psutil
from prometheus_client import Counter, Gauge

PROC_RSS = Gauge("slaforge_process_rss_bytes", "Resident memory", ["role"], multiprocess_mode="livesum")
PROC_CPU = Counter("slaforge_process_cpu_seconds_total", "Process CPU time", ["role"])
PROC_FDS = Gauge("slaforge_process_open_fds", "Open file descriptors", ["role"], multiprocess_mode="livesum")
PROC_N = Gauge("slaforge_processes", "Live processes", ["role"], multiprocess_mode="livesum")
DB_POOL_OUT = Gauge("slaforge_db_pool_checked_out", "DB connections checked out", ["role"], multiprocess_mode="livesum")
HOST_CPU = Gauge("slaforge_host_cpu_utilization", "Host CPU utilisation 0..1", multiprocess_mode="livemax")
HOST_MEM_AVAIL = Gauge("slaforge_host_memory_available_bytes", "Host available memory", multiprocess_mode="livemin")
HOST_TEMP = Gauge("slaforge_host_temperature_celsius", "Max sensor temperature if exposed by the OS",
                  multiprocess_mode="livemax")


class ResourceSampler:
    def __init__(self, role: str, interval_s: float = 5.0, engine=None):
        self.role = role
        self.interval = interval_s
        self.engine = engine
        self.proc = psutil.Process(os.getpid())
        self._last_cpu = sum(self.proc.cpu_times()[:2])
        PROC_N.labels(role).set(1)

    def sample_once(self) -> dict:
        mem = self.proc.memory_info().rss
        cpu = sum(self.proc.cpu_times()[:2])
        PROC_RSS.labels(self.role).set(mem)
        PROC_CPU.labels(self.role).inc(max(0.0, cpu - self._last_cpu))
        self._last_cpu = cpu
        try:
            PROC_FDS.labels(self.role).set(self.proc.num_fds())
        except (AttributeError, psutil.Error):
            pass
        if self.engine is not None:
            try:
                DB_POOL_OUT.labels(self.role).set(self.engine.sync_engine.pool.checkedout())
            except Exception:  # noqa: BLE001
                pass
        HOST_CPU.set(psutil.cpu_percent(interval=None) / 100.0)
        HOST_MEM_AVAIL.set(psutil.virtual_memory().available)
        temps = getattr(psutil, "sensors_temperatures", lambda: {})() or {}
        vals = [t.current for ts in temps.values() for t in ts if t.current]
        if vals:
            HOST_TEMP.set(max(vals))
        return {"rss": mem, "cpu_s": cpu, "temp_max": max(vals) if vals else None}

    async def run(self) -> None:
        while True:
            try:
                self.sample_once()
            except Exception:  # noqa: BLE001 - telemetry must never take the process down
                pass
            await asyncio.sleep(self.interval)
