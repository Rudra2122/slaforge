"""Attribute CPU time to process groups over a window (Linux /proc). Used to find WHERE
the capacity goes instead of guessing. Usage: python cpu_attribution.py <seconds>"""
from __future__ import annotations

import json
import os
import sys
import time

TICK = os.sysconf("SC_CLK_TCK")


def snap() -> dict[int, tuple[str, float]]:
    out = {}
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            stat = open(f"/proc/{pid}/stat").read()
            cmd = open(f"/proc/{pid}/cmdline").read().replace("\x00", " ").strip()
        except OSError:
            continue
        f = stat.rsplit(")", 1)[1].split()
        out[int(pid)] = (cmd, (int(f[11]) + int(f[12])) / TICK)
    return out


def group(cmd: str) -> str:
    if "postgres" in cmd:
        return "postgres"
    if "redis-server" in cmd:
        return "redis"
    if "openloop" in cmd:
        return "load_generator"
    if "app.persistence" in cmd:
        return "persistence_worker"
    if "gunicorn" in cmd:
        return "api_workers"
    if "run_bench" in cmd:
        return "harness"
    return "other"


def main(sec: float) -> dict:
    a = snap()
    time.sleep(sec)
    b = snap()
    g: dict[str, float] = {}
    for pid, (cmd, t1) in b.items():
        t0 = a.get(pid, (cmd, t1))[1] if pid in a else 0.0
        g[group(cmd)] = g.get(group(cmd), 0.0) + max(0.0, t1 - t0)
    total = sum(g.values())
    return {"window_s": sec, "cpu_s": {k: round(v, 2) for k, v in sorted(g.items(), key=lambda kv: -kv[1])},
            "cores_used": round(total / sec, 2), "share": {k: round(v / total, 3) for k, v in g.items()} if total else {}}


if __name__ == "__main__":
    print(json.dumps(main(float(sys.argv[1]) if len(sys.argv) > 1 else 15), indent=1))
