"""One benchmark run = one immutable directory: results/<run_id>/

  manifest.json         git commit, dirty flag, hardware, OS, python, deps, full config,
                        workload, seed, artifact sha256s
  config.json           effective SLAForge settings for the run
  raw_requests.csv.gz   one row per request (client side)
  load_summary.json     per-tier + global summary
  reconciliation.json   client vs Postgres vs Prometheus vs ledger cross-check (V2 only)
  metrics_scrape.txt    final /metrics scrape
  summary.md            human-readable table generated from the above

Refuses to overwrite an existing run directory. README tables must be generated
from these files (benchmarks/report.py), never typed by hand.

Targets:
  --target v2  (this tree; starts gunicorn + persistence worker on a fresh DB)
  --target v1  (a checkout of v1-baseline at --v1-dir; same workload, path /inference/)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

import httpx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sh(cmd: list[str], **kw) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, **kw).stdout.strip()


def hardware() -> dict:
    info = {"machine": platform.machine(), "processor": platform.processor(), "cpu_count": os.cpu_count(),
            "system": platform.system(), "release": platform.release(), "python": sys.version.split()[0]}
    if platform.system() == "Darwin":
        info["model"] = sh(["sysctl", "-n", "hw.model"])
        info["cpu_brand"] = sh(["sysctl", "-n", "machdep.cpu.brand_string"])
        info["mem_bytes"] = sh(["sysctl", "-n", "hw.memsize"])
        info["on_ac_power"] = "AC Power" in sh(["pmset", "-g", "batt"])
    elif os.path.exists("/proc/meminfo"):
        info["mem_kb"] = open("/proc/meminfo").readline().split()[1]
        try:
            info["cpu_brand"] = [l for l in open("/proc/cpuinfo") if l.startswith("model name")][0].split(":")[1].strip()
        except IndexError:
            pass
    info["fingerprint"] = hashlib.sha256(json.dumps(
        {k: info.get(k) for k in ("machine", "cpu_count", "cpu_brand", "system", "model")}, sort_keys=True
    ).encode()).hexdigest()[:16]
    return info


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wait_http(url: str, timeout: float = 30, proc=None, log: str | None = None) -> None:
    end = time.time() + timeout
    while time.time() < end:
        if proc is not None and proc.poll() is not None:   # died: say why instead of waiting it out
            tail = open(log).read()[-3000:] if log and os.path.exists(log) else ""
            raise RuntimeError(f"{url}: process exited with code {proc.returncode}. Last log lines ({log}):\n{tail}")
        try:
            if httpx.get(url, timeout=1).status_code < 500:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.3)
    tail = open(log).read()[-2000:] if log and os.path.exists(log) else ""
    raise RuntimeError(f"{url} not ready after {timeout:.0f}s. Last log lines ({log}):\n{tail}")


def reset_db(db_sync_url: str, admin_url: str, dbname: str) -> None:
    import sqlalchemy as sa
    eng = sa.create_engine(admin_url.replace("postgresql://", "postgresql+psycopg2://"), isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        c.execute(sa.text(f"DROP DATABASE IF EXISTS {dbname} WITH (FORCE)"))
        c.execute(sa.text(f"CREATE DATABASE {dbname} OWNER slaforge"))
    eng.dispose()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=["v1", "v2"], default="v2")
    ap.add_argument("--v1-dir", default="")
    ap.add_argument("--label", required=True)
    ap.add_argument("--rate", action="append", default=[], help="tier=rps")
    ap.add_argument("--duration", type=float, default=60)
    ap.add_argument("--gen-procs", type=int, default=1,
                    help="load-generator processes; raise it when the run is invalid for dispatch lag")
    ap.add_argument("--max-tokens", action="append", default=[],
                    help="tier=N tokens requested per tier (passed to openloop; part of the workload identity)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--env", action="append", default=[], help="KEY=VALUE passed to the server")
    ap.add_argument("--quota-rpm", type=int, default=1_000_000)
    ap.add_argument("--quota-concurrency", type=int, default=10_000)
    ap.add_argument("--tier-quota", action="append", default=[], help="tier=rpm:concurrency override (v2)")
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--db", default="slaforge_bench")
    ap.add_argument("--pg", default="postgresql://slaforge:slaforge@localhost:5432")
    ap.add_argument("--redis", default="redis://localhost:6379/3")
    ap.add_argument("--out-root", default=os.path.join(ROOT, "results"))
    ap.add_argument("--kill-worker-at", type=float, default=0,
                    help="v2: SIGKILL one API worker process this many seconds into the load (crash drill)")
    ap.add_argument("--monitor", type=float, default=0, help="seconds between resource samples (0=off)")
    ap.add_argument("--model-servers", action="store_true", help="v2: run small/large in separate model-server processes")
    ap.add_argument("--power", action="store_true", help="macOS: sample powermetrics during the load phase "
                                                          "(needs passwordless sudo for powermetrics)")
    a = ap.parse_args()

    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{a.label}"
    out = os.path.join(a.out_root, run_id)
    if os.path.exists(out):
        sys.exit(f"refusing to overwrite {out}")
    os.makedirs(out)
    host = f"http://127.0.0.1:{a.port}"
    srv_dir = ROOT if a.target == "v2" else a.v1_dir
    reset_db("", f"{a.pg}/postgres", a.db)
    subprocess.run(["redis-cli", "-u", a.redis, "flushdb"], capture_output=True)

    env = dict(os.environ)
    env.pop("PROMETHEUS_MULTIPROC_DIR", None)
    extra = dict(x.split("=", 1) for x in a.env)
    procs = []
    if a.target == "v2":
        env.update({"DATABASE_URL": f"{a.pg.replace('postgresql://', 'postgresql+asyncpg://')}/{a.db}",
                    "REDIS_URL": a.redis, "API_WORKERS": str(a.workers),
                    "ADMIN_API_KEY": "bench-admin-key", "API_KEY_PEPPER": "bench-pepper",
                    "PROMETHEUS_MULTIPROC_DIR": f"/tmp/sf_prom_{a.port}", "LOG_LEVEL": "WARNING", **extra})
        env["ALEMBIC_DATABASE_URL"] = f"{a.pg.replace('postgresql://', 'postgresql+psycopg2://')}/{a.db}"
        if a.model_servers:
            for i, m in enumerate(("small", "large")):
                port = a.port + 50 + i
                # Model servers are single-process: they must NOT use the API's Prometheus multiprocess
                # dir. It doesn't exist yet (gunicorn creates and wipes it later), which crashed startup
                # on a clean machine; and gunicorn's wipe would delete the model servers' files anyway.
                ms_env = {k: v for k, v in env.items() if k != "PROMETHEUS_MULTIPROC_DIR"}
                procs.append(subprocess.Popen([sys.executable, "-m", "app.model_server", "--model", m, "--port", str(port)],
                                              cwd=ROOT, env=ms_env, stdout=open(os.path.join(out, f"model_{m}.log"), "w"),
                                              stderr=subprocess.STDOUT, start_new_session=True))
                env[f"MODEL_SERVER_{m.upper()}_URL"] = f"http://127.0.0.1:{port}"
            # Real models need torch import + weight load + MPS warm-up: far more than 30 s on a laptop.
            ms_timeout = 600 if extra.get("BACKEND_MODE", env.get("BACKEND_MODE")) == "real" else 60
            try:
                for i, (m, port) in enumerate((("small", a.port + 50), ("large", a.port + 51))):
                    wait_http(f"http://127.0.0.1:{port}/health", ms_timeout, procs[i],
                              os.path.join(out, f"model_{m}.log"))
            except RuntimeError:
                for pr in procs:
                    try:
                        os.killpg(pr.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                raise
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True,
                       capture_output=True)
        srv_log = open(os.path.join(out, "server.log"), "w")
        procs.append(subprocess.Popen(["gunicorn", "-c", "gunicorn.conf.py", "app.main:app", "-b",
                                       f"127.0.0.1:{a.port}"], cwd=ROOT, env=env, stdout=srv_log,
                                      stderr=subprocess.STDOUT, start_new_session=True))
        procs.append(subprocess.Popen([sys.executable, "-m", "app.persistence"], cwd=ROOT, env=env,
                                      stdout=open(os.path.join(out, "persistence.log"), "w"),
                                      stderr=subprocess.STDOUT, start_new_session=True))
        wait_http(f"{host}/health/ready", 60, procs[-2], os.path.join(out, "server.log"))
    else:
        env.update({"DATABASE_URL": f"{a.pg.replace('postgresql://', 'postgresql+psycopg2://')}/{a.db}",
                    "REDIS_URL": a.redis, "SECRET_KEY": "x", "USE_MOCK_MODELS": "true", **extra})
        # V1 creates its schema at import time and races across workers: pre-create once.
        subprocess.run([sys.executable, "-c", "import app.main"], cwd=srv_dir, env=env, capture_output=True)
        srv_log = open(os.path.join(out, "server.log"), "w")
        procs.append(subprocess.Popen(["gunicorn", "app.main:app", "-w", str(a.workers), "-k",
                                       "uvicorn.workers.UvicornWorker", "-b", f"127.0.0.1:{a.port}"],
                                      cwd=srv_dir, env=env, stdout=srv_log, stderr=subprocess.STDOUT,
                                      start_new_session=True))
        wait_http(f"{host}/health", 60, procs[-1], os.path.join(out, "server.log"))

    keys = {}
    try:
        tiers = sorted({x.split("=")[0] for x in a.rate})
        tq = {k: v.split(":") for k, v in (x.split("=") for x in a.tier_quota)}
        for t in tiers:
            rpm, conc = (int(tq[t][0]), int(tq[t][1])) if t in tq else (a.quota_rpm, a.quota_concurrency)
            if a.target == "v2":
                r = httpx.post(f"{host}/admin/tenants", headers={"X-Admin-Key": "bench-admin-key"}, json={
                    "name": t, "sla_tier": t, "requests_per_minute": rpm, "burst": max(1, rpm // 60),
                    "tokens_per_minute": 100_000_000, "max_concurrent": conc,
                    "monthly_budget_usd": "1000000"})
            else:
                r = httpx.post(f"{host}/tenants/", json={"name": t, "sla_tier": t, "requests_per_minute": a.quota_rpm,
                                                       "monthly_budget_usd": 1_000_000})
            if r.status_code >= 400:
                raise SystemExit(f"tenant creation failed for {t}: {r.status_code} {r.text[:300]}")
            keys[t] = r.json()["api_key"]
        kf = os.path.join("/tmp", f"keys_{run_id}.json")  # keys never written into results/
        json.dump(keys, open(kf, "w"))
        cmd = [sys.executable, os.path.join(ROOT, "benchmarks", "openloop.py"), "--host", host, "--keys", kf,
               "--duration", str(a.duration), "--seed", str(a.seed), "--out", out,
               "--path", "/v2/inference" if a.target == "v2" else "/inference/"]
        for r_ in a.rate:
            cmd += ["--rate", r_]
        for m_ in a.max_tokens:
            cmd += ["--max-tokens", m_]
        if a.gen_procs > 1:
            cmd += ["--procs", str(a.gen_procs)]
        collector = None
        if a.power:
            from app.telemetry.collectors.macos_power import PowerCollector
            collector = PowerCollector(interval_ms=500)
            collector.start()
            time.sleep(2)  # idle baseline before load
        mon = None
        if a.monitor and a.target == "v2":
            from benchmarks.monitor import Monitor
            mon = Monitor(env["ALEMBIC_DATABASE_URL"], a.redis.replace("/3", "/3"), os.path.join(out, "timeseries.csv"),
                          interval=a.monitor, power=collector).start()
        t_load0 = time.monotonic() + 0.5  # openloop starts its schedule 0.5 s after launch
        killer = None
        if a.kill_worker_at and a.target == "v2":
            import threading

            def _kill():
                import psutil
                master = psutil.Process(procs[0].pid)
                kids = master.children()
                if kids:
                    victim = kids[0]
                    victim.kill()  # SIGKILL: no shutdown hook, no terminal writes, in-flight work abandoned
                    json.dump({"killed_pid": victim.pid, "at_s": a.kill_worker_at, "workers_before": len(kids)},
                              open(os.path.join(out, "crash_drill.json"), "w"))
            killer = threading.Timer(a.kill_worker_at + 0.5, _kill)
            killer.start()
        subprocess.run(cmd, check=True, cwd=ROOT, env=dict(os.environ, PYTHONPATH=ROOT),
                       stdout=open(os.path.join(out, "loadgen.log"), "w"), stderr=subprocess.STDOUT)
        t_load1 = t_load0 + a.duration
        if mon:
            time.sleep(min(30, a.monitor * 3))  # observe drain after load stops
            mon.stop()
            from benchmarks.monitor import stability_verdict
            json.dump(stability_verdict(mon.rows), open(os.path.join(out, "stability.json"), "w"), indent=1)
        if collector:
            time.sleep(1)
            collector.stop()
            from app.telemetry.energy import cluster_summary, collector_health, efficiency, integrate_joules
            pts = [(x.mono_s, x.combined_mw) for x in collector.samples]
            j = integrate_joules(pts, t_load0, t_load1)
            ls = json.load(open(os.path.join(out, "load_summary.json")))["summary"]["ALL"]
            power = {"scope": "system-level SoC CPU+GPU+ANE (powermetrics); not wall power; not per tenant",
                     "health": collector_health([x.mono_s for x in collector.samples], t_load0, t_load1, 0.5),
                     "collector_errors": collector.errors[:20],
                     "thermal_pressure_seen": sorted({x.thermal_pressure for x in collector.samples if x.thermal_pressure}),
                     **efficiency(j, a.duration, ls["success"], int(ls["sla_compliant_goodput_rps"] * a.duration), 0),
                     "cpu_clusters": cluster_summary(collector.samples, t_load0, t_load1),
                     "plist_keys_seen": collector.keys,
                     "samples": [[x.mono_s - t_load0, x.cpu_mw, x.gpu_mw, x.combined_mw, x.thermal_pressure]
                                 for x in collector.samples]}
            json.dump(power, open(os.path.join(out, "power.json"), "w"))
        os.remove(kf)
        load = json.load(open(os.path.join(out, "load_summary.json")))

        recon = {}
        if a.target == "v2":
            # let the persistence worker drain, then cross-check every source of truth
            end = time.time() + (120 if a.kill_worker_at else 60)
            import sqlalchemy as sa
            eng = sa.create_engine(env["ALEMBIC_DATABASE_URL"])
            while time.time() < end:
                with eng.connect() as c:
                    backlog = c.execute(sa.text("SELECT count(*) FROM outbox_events WHERE published_at IS NULL")).scalar()
                    terminal = c.execute(sa.text("SELECT count(*) FROM request_events")).scalar()
                    analytics = c.execute(sa.text("SELECT count(*) FROM request_analytics")).scalar()
                with eng.connect() as c:
                    nonterm = c.execute(sa.text(
                        "SELECT count(*) FROM request_events WHERE state IN ('ADMITTED','QUEUED','RUNNING')")).scalar()
                if backlog == 0 and analytics >= terminal and nonterm == 0:
                    break
                time.sleep(0.5)
            with eng.connect() as c:
                db = dict(c.execute(sa.text("SELECT state, count(*) FROM request_events GROUP BY state")).all())
                analytics = c.execute(sa.text("SELECT count(*) FROM request_analytics")).scalar()
                ledger_rows = c.execute(sa.text("SELECT count(*) FROM request_ledger")).scalar()
                dead = c.execute(sa.text("SELECT count(*) FROM dead_letter_events")).scalar()
            eng.dispose()
            rep = httpx.get(f"{host}/admin/reconciliation", headers={"X-Admin-Key": "bench-admin-key"}).json()
            scrape = httpx.get(f"{host}/metrics").text
            open(os.path.join(out, "metrics_scrape.txt"), "w").write(scrape)
            prom_completed = sum(float(l.rsplit(" ", 1)[1]) for l in scrape.splitlines()
                                 if l.startswith("slaforge_requests_terminal_total{") and 'outcome="COMPLETED"' in l)
            prom_received = sum(float(l.rsplit(" ", 1)[1]) for l in scrape.splitlines()
                                if l.startswith("slaforge_requests_received_total{"))
            client_ok = load["summary"]["ALL"]["success"]
            client_offered = load["summary"]["ALL"]["offered"]
            client_conn_err = load["summary"]["ALL"]["connection_errors"]
            # requests rejected by authentication (401, or 503 auth_unavailable when the credential
            # store is unreachable under overload) never reach the handler that counts "received"
            client_auth_rej = sum(v for k, v in (load["summary"]["ALL"].get("errors") or {}).items()
                                  if k.startswith("401:") or ":auth_" in k)
            recon = {
                "client_success": client_ok, "db_completed": db.get("COMPLETED", 0),
                "prometheus_completed": prom_completed, "ledger_rows": ledger_rows,
                "client_offered": client_offered, "prometheus_received": prom_received,
                "client_auth_rejected": client_auth_rej,
                "db_states": db, "analytics_rows": analytics, "dead_letters": dead,
                "db_nonterminal": sum(v for k, v in db.items() if k in ("ADMITTED", "QUEUED", "RUNNING")),
                "ledger_reconciliation": rep,
                "checks": {
                    "client_success == db_completed": client_ok == db.get("COMPLETED", 0),
                    "db_completed == prometheus_completed": db.get("COMPLETED", 0) == prom_completed,
                    "db_completed == ledger_rows": db.get("COMPLETED", 0) == ledger_rows,
                    "analytics_rows == terminal_rows": analytics == sum(db.values()),
                    # a connection error may happen before OR after the server received the request
                    # (e.g. the worker was SIGKILLed mid-request), so received is a range, not a point.
                    # Auth rejections are excluded: "received" counts authenticated requests.
                    "client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected":
                        client_offered - client_auth_rej - client_conn_err <= prom_received
                        <= client_offered - client_auth_rej,
                    "no_nonterminal_requests": all(k not in db for k in ("ADMITTED", "QUEUED", "RUNNING")),
                    "ledger_ok": rep.get("ok", False),
                },
            }
            recon["all_ok"] = all(recon["checks"].values())
            json.dump(recon, open(os.path.join(out, "reconciliation.json"), "w"), indent=2)
            if collector:
                # Tokens are only known once the worker has drained, so patch them in here.
                # Delivered tokens of COMPLETED requests only: energy spent on timed-out work counts
                # against the useful output (that is the honest cost per delivered token).
                with eng.connect() as c:
                    toks = c.execute(sa.text("SELECT coalesce(sum(completion_tokens),0) FROM request_events "
                                             "WHERE state='COMPLETED'")).scalar() or 0
                pj = json.load(open(os.path.join(out, "power.json")))
                pj["delivered_completion_tokens"] = int(toks)
                pj["j_per_generated_token"] = pj["energy_j"] / toks if toks else None
                json.dump(pj, open(os.path.join(out, "power.json"), "w"))
    finally:
        for p in procs:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for p in procs:
            try:
                p.wait(timeout=40)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)

    commit = sh(["git", "rev-parse", "HEAD"], cwd=srv_dir)
    dirty = bool(sh(["git", "status", "--porcelain", "--", "app", "alembic", "benchmarks"], cwd=srv_dir))
    cfg = {"target": a.target, "workers": a.workers, "env_overrides": extra, "quota_rpm": a.quota_rpm,
           "quota_concurrency": a.quota_concurrency, "tier_quotas": a.tier_quota}
    if a.target == "v2":
        sys.path.insert(0, ROOT)
        os.environ.update({k: v for k, v in env.items() if k.isupper()})
        from app.config import Settings
        cfg["settings"] = json.loads(Settings().model_dump_json(exclude={"api_key_pepper", "admin_api_key"}))
    json.dump(cfg, open(os.path.join(out, "config.json"), "w"), indent=2, default=str)
    manifest = {
        "run_id": run_id, "label": a.label, "created_utc": datetime.now(timezone.utc).isoformat(),
        "git_commit": commit, "git_dirty": dirty, "target": a.target,
        "backend_mode": (cfg.get("settings") or {}).get("backend_mode", "v1-mock-instant"),
        "hardware": hardware(),
        "deps": sh([sys.executable, "-m", "pip", "freeze"]).splitlines(),
        "workload": {"rates": dict(x.split("=") for x in a.rate), "duration_s": a.duration, "seed": a.seed,
                     "arrival": "poisson", "generator": "benchmarks/openloop.py",
                     **({"max_tokens": dict(x.split("=") for x in a.max_tokens)} if a.max_tokens else {}),
                     **({"generator_procs": a.gen_procs} if a.gen_procs > 1 else {})},
        "workload_hash": hashlib.sha256(json.dumps([sorted(a.rate), a.duration, a.seed]
                                                 + ([sorted(a.max_tokens)] if a.max_tokens else [])
                                                 + ([f"procs={a.gen_procs}"] if a.gen_procs > 1 else [])).encode()).hexdigest()[:16],
        "config_hash": hashlib.sha256(json.dumps([sorted(a.env), sorted(a.tier_quota), a.workers,
                                                  a.quota_rpm, a.quota_concurrency]).encode()).hexdigest()[:16],
        "valid": load["generator"]["valid"] and (recon.get("all_ok", True)),
        "saturated": bool(load["generator"].get("saturated")),
        "saturation_note": load["generator"].get("saturation_note", ""),
        "invalid_reasons": [r for r in [load["generator"]["invalid_reason"],
                                        "" if recon.get("all_ok", True) else "reconciliation mismatch"] if r],
        "artifacts": {},
    }
    for f in sorted(os.listdir(out)):
        if os.path.isfile(os.path.join(out, f)):
            manifest["artifacts"][f] = sha256(os.path.join(out, f))
    json.dump(manifest, open(os.path.join(out, "manifest.json"), "w"), indent=2)
    from benchmarks.report import write_summary_md
    write_summary_md(out)
    print(out)
    print(open(os.path.join(out, "summary.md")).read())


if __name__ == "__main__":
    sys.path.insert(0, ROOT)
    main()
