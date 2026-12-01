"""Apple Silicon power/thermal Prometheus exporter (plan item 27 "Hardware", items 35/36).

powermetrics needs root and the API must not run as root, so this is its own process:
    sudo python -m app.telemetry.power_exporter --port 9101
Prometheus scrapes it next to the API. Metrics:
    slaforge_soc_power_watts{component=cpu|gpu|ane|combined}
    slaforge_thermal_pressure{level=Nominal|Fair|Serious|Critical|...}   one-hot
    slaforge_power_sample_age_seconds                                    freshness
Scope: SoC energy-model estimates from powermetrics; not wall power, not per process.
Verified here only against synthetic samples; run it on the M3 before trusting it.
"""
from __future__ import annotations

import argparse
import time

from prometheus_client import CollectorRegistry, Gauge, start_http_server

from app.telemetry.collectors.macos_power import PowerCollector, PowerSample

LEVELS = ("Nominal", "Fair", "Serious", "Critical", "Trapping", "Sleeping")


class PowerGauges:
    def __init__(self, registry: CollectorRegistry | None = None):
        kw = {"registry": registry} if registry is not None else {}
        self.power = Gauge("slaforge_soc_power_watts", "SoC power (powermetrics)", ["component"], **kw)
        self.thermal = Gauge("slaforge_thermal_pressure", "Thermal pressure level (one-hot)", ["level"], **kw)
        self.age = Gauge("slaforge_power_sample_age_seconds", "Seconds since last power sample", **kw)
        self.last = None

    def update(self, s: PowerSample) -> None:
        for comp, mw in (("cpu", s.cpu_mw), ("gpu", s.gpu_mw), ("ane", s.ane_mw), ("combined", s.combined_mw)):
            if mw is not None:
                self.power.labels(comp).set(mw / 1000.0)
        if s.thermal_pressure:
            for lv in set(LEVELS) | {s.thermal_pressure}:
                self.thermal.labels(lv).set(1.0 if lv == s.thermal_pressure else 0.0)
        self.last = s.mono_s

    def tick(self, now: float) -> None:
        if self.last is not None:
            self.age.set(now - self.last)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9101)
    ap.add_argument("--interval-ms", type=int, default=1000)
    a = ap.parse_args()
    g = PowerGauges()
    start_http_server(a.port)
    c = PowerCollector(interval_ms=a.interval_ms)
    c.start()
    seen = 0
    while True:
        while seen < len(c.samples):
            g.update(c.samples[seen])
            seen += 1
        g.tick(time.monotonic())
        time.sleep(a.interval_ms / 1000.0)


if __name__ == "__main__":
    main()
