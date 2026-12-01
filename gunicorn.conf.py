"""Gunicorn config for the API.

* keepalive: V1 used uvicorn's default 5 s keep-alive while BatchTenant users idle
  2-5 s between requests -> the server closed connections the client was about to
  reuse (RemoteDisconnected / ConnectionReset in results/v1_failure_repro). Server
  keep-alive is now well above client idle time.
* Prometheus multiprocess: shared dir, wiped at master start, dead workers marked.
"""
import os
import shutil

workers = int(os.environ.get("API_WORKERS", "4"))
worker_class = "uvicorn.workers.UvicornWorker"
bind = os.environ.get("BIND", "0.0.0.0:8000")
keepalive = 75
graceful_timeout = 30
timeout = 60

_PROM = os.environ.setdefault("PROMETHEUS_MULTIPROC_DIR", "/tmp/slaforge_prom")


def on_starting(server):
    shutil.rmtree(_PROM, ignore_errors=True)
    os.makedirs(_PROM, exist_ok=True)


def child_exit(server, worker):
    from prometheus_client import multiprocess
    multiprocess.mark_process_dead(worker.pid)
