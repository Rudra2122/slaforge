# V1 failure reproduction (Linux sandbox, 2 vCPU, PG16 max_connections=100, Redis 7)

NOT the same hardware as the original M3 run. Purpose: find candidate root causes
for the 482 HTTP 500s + 7 connection resets in results/load_test_failures.csv.

| Run | Users | Requests | 500s | Resets/disconnects |
|-----|-------|----------|------|--------------------|
| A   | 300   | 19,321   | 0    | 4 RemoteDisconnected |
| B   | 900   | 20,954   | 5,507| 199 resets + 33 disconnects |

Every 500 in run B maps to one server-side exception class (run_b_server_error_classes.txt):
psycopg2.OperationalError "FATAL: sorry, too many clients already".

Mechanism: app/database.py allows pool_size=20 + max_overflow=40 per process;
4 Gunicorn workers => up to 240 connections vs Postgres max_connections=100.
Connections are taken even on auth "cache hits", because app/api/auth.py still
runs db.query(Tenant) after a Redis hit.

Status for the ORIGINAL M3 run: strong candidate, NOT confirmed (no server logs
from that run exist). Confirmed on this sandbox.

Resets/disconnects: candidate = keep-alive race. uvicorn default keep-alive is
5 s; BatchTenant waits between(2, 5) s, so the server can close an idle
connection just as the client reuses it. Reproduced at low rate in run A;
not proven to be the only cause.

Also found while setting up: on an empty database, the 4 workers race in
import-time Base.metadata.create_all() and crash on CREATE TYPE slatier
(UniqueViolation), so the server fails to boot.
