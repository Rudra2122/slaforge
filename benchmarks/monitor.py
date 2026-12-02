"""Time-series monitor for sustained/soak runs (plan items 33, 36).

Every `interval` seconds records: RSS + CPU per process group (api, persistence, postgres,
redis, model servers), Postgres connections, outbox backlog, ACTIVE reservations,
non-terminal requests, stream pending, DB size, host CPU/mem/temperature; and, if a power
collector is attached, SoC power + thermal pressure.

A run is only "stable" if these stay bounded: an API that answers quickly while the
outbox backlog or RSS climbs forever is a failing system (plan item 33).
"""
from __future__ import annotations

import csv
import threading
import time

import psutil
import sqlalchemy as sa

FIELDS = ["t_s", "api_rss_mb", "api_cpu_s", "api_procs", "persistence_rss_mb", "postgres_rss_mb", "redis_rss_mb",
          "model_rss_mb", "pg_connections", "outbox_backlog", "active_reservations", "nonterminal_requests",
          "completed_total", "stream_pending", "db_size_mb", "host_cpu", "host_mem_avail_mb", "temp_c",
          "soc_power_w", "thermal_pressure", "pg_lock_waits", "pg_io_waits", "wal_sync_ms_total", "wal_syncs"]


def _group(p: psutil.Process) -> str | None:
    try:
        cmd = " ".join(p.cmdline())
    except psutil.Error:
        return None
    if "postgres" in cmd:
        return "postgres"
    if "redis-server" in cmd:
        return "redis"
    if "app.persistence" in cmd:
        return "persistence"
    if "app.model_server" in cmd:
        return "model"
    if "gunicorn" in cmd and "app.main:app" in cmd:
        return "api"
    return None


class Monitor:
    def __init__(self, db_url_sync: str, redis_url: str, out_csv: str, interval: float = 5.0, power=None):
        self.eng = sa.create_engine(db_url_sync, pool_size=1, max_overflow=0)
        import redis as _r
        self.redis = _r.Redis.from_url(redis_url, decode_responses=True)
        self.out = out_csv
        self.interval = interval
        self.power = power
        self._stop = threading.Event()
        self._t0 = time.monotonic()
        self.rows: list[dict] = []
        self._th = threading.Thread(target=self._loop, daemon=True)

    def start(self):
        psutil.cpu_percent(None)
        self._th.start()
        return self

    def stop(self):
        self._stop.set()
        self._th.join(timeout=10)
        self.eng.dispose()
        with open(self.out, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(self.rows)

    def sample(self) -> dict:
        g = {"api": [0.0, 0.0, 0], "persistence": [0.0, 0.0, 0], "postgres": [0.0, 0.0, 0],
             "redis": [0.0, 0.0, 0], "model": [0.0, 0.0, 0]}
        for p in psutil.process_iter():
            k = _group(p)
            if not k:
                continue
            try:
                g[k][0] += p.memory_info().rss / 2**20
                g[k][1] += sum(p.cpu_times()[:2])
                g[k][2] += 1
            except psutil.Error:
                pass
        row = {"t_s": round(time.monotonic() - self._t0, 1), "api_rss_mb": round(g["api"][0], 1),
               "api_cpu_s": round(g["api"][1], 1), "api_procs": g["api"][2],
               "persistence_rss_mb": round(g["persistence"][0], 1), "postgres_rss_mb": round(g["postgres"][0], 1),
               "redis_rss_mb": round(g["redis"][0], 1), "model_rss_mb": round(g["model"][0], 1),
               "host_cpu": psutil.cpu_percent(None) / 100, "host_mem_avail_mb": psutil.virtual_memory().available // 2**20}
        try:
            with self.eng.connect() as c:
                row["pg_connections"] = c.execute(sa.text("SELECT count(*) FROM pg_stat_activity")).scalar()
                row["outbox_backlog"] = c.execute(sa.text(
                    "SELECT count(*) FROM outbox_events WHERE published_at IS NULL")).scalar()
                row["active_reservations"] = c.execute(sa.text(
                    "SELECT count(*) FROM budget_reservations WHERE status='ACTIVE'")).scalar()
                row["nonterminal_requests"] = c.execute(sa.text(
                    "SELECT count(*) FROM request_events WHERE state IN ('ADMITTED','QUEUED','RUNNING')")).scalar()
                row["completed_total"] = c.execute(sa.text(
                    "SELECT count(*) FROM request_ledger")).scalar()
                w = dict(c.execute(sa.text(
                    "SELECT coalesce(wait_event_type,'none'), count(*) FROM pg_stat_activity "
                    "WHERE state='active' AND pid <> pg_backend_pid() GROUP BY 1")).all())
                row["pg_lock_waits"] = w.get("Lock", 0)
                row["pg_io_waits"] = w.get("IO", 0)
                try:  # needs track_wal_io_timing=on (Postgres 14+; column names per PG16)
                    ws = c.execute(sa.text("SELECT wal_sync_time, wal_sync FROM pg_stat_wal")).one()
                    row["wal_sync_ms_total"], row["wal_syncs"] = round(float(ws[0]), 1), int(ws[1])
                except Exception:  # noqa: BLE001
                    pass
                row["db_size_mb"] = round(c.execute(sa.text("SELECT pg_database_size(current_database())")).scalar() / 2**20, 1)
        except Exception:  # noqa: BLE001
            pass
        try:
            row["stream_pending"] = self.redis.xpending("slaforge:events", "analytics")["pending"]
        except Exception:  # noqa: BLE001
            row["stream_pending"] = None
        temps = getattr(psutil, "sensors_temperatures", lambda: {})() or {}
        vals = [t.current for ts in temps.values() for t in ts if t.current]
        row["temp_c"] = max(vals) if vals else None
        if self.power and self.power.samples:
            s = self.power.samples[-1]
            row["soc_power_w"] = (s.combined_mw or 0) / 1000
            row["thermal_pressure"] = s.thermal_pressure
        return row

    def _loop(self):
        while not self._stop.is_set():
            self.rows.append(self.sample())
            self._stop.wait(self.interval)


def stability_verdict(rows: list[dict], warmup_frac: float = 0.2) -> dict:
    """Bounded = the last third's mean is not far above the post-warmup first third's,
    and backlogs return near zero. Linear slope per hour is reported for RSS."""
    def series(k):
        return [(float(r["t_s"]), float(r[k])) for r in rows if r.get(k) not in (None, "")]

    def slope_per_hour(pts):
        if len(pts) < 3:
            return None
        n = len(pts)
        mx = sum(t for t, _ in pts) / n
        my = sum(v for _, v in pts) / n
        den = sum((t - mx) ** 2 for t, _ in pts)
        return (sum((t - mx) * (v - my) for t, v in pts) / den) * 3600 if den else 0.0

    out = {}
    for k in ("api_rss_mb", "persistence_rss_mb", "postgres_rss_mb", "pg_connections", "outbox_backlog",
              "active_reservations", "nonterminal_requests", "stream_pending"):
        pts = series(k)
        if len(pts) < 6:
            continue
        pts = pts[int(len(pts) * warmup_frac):]
        third = max(1, len(pts) // 3)
        first = sum(v for _, v in pts[:third]) / third
        last = sum(v for _, v in pts[-third:]) / third
        out[k] = {"first_third_mean": round(first, 2), "last_third_mean": round(last, 2),
                  "max": max(v for _, v in pts), "slope_per_hour": round(slope_per_hour(pts) or 0, 2)}
    bounded = []
    for k in ("outbox_backlog", "active_reservations", "nonterminal_requests", "stream_pending"):
        if k in out:
            bounded.append(out[k]["last_third_mean"] <= max(50, 2 * out[k]["first_third_mean"]))
    for k in ("api_rss_mb", "persistence_rss_mb"):
        if k in out:
            bounded.append(out[k]["last_third_mean"] <= out[k]["first_third_mean"] * 1.15 + 20)
    out["stable"] = all(bounded) if bounded else None
    return out
