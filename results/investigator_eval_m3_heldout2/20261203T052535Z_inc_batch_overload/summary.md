# Run 20261203T052535Z_inc_batch_overload

- target: **v2**, backend_mode: **simulated**, commit `13d98d62b1`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '15', 'standard': '40', 'batch': '400'}, 'duration_s': 30.0, 'seed': 41, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 2}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 14.4 | 38.1 | 403.5 | 455.9 |
| success_rps | 14.4 | 38.1 | 307.4 | 359.9 |
| sla_compliant_goodput_rps | 14.4 | 38.1 | 307.4 | 359.9 |
| success_rate | 1.0000 | 1.0000 | 0.7619 | 0.7893 |
| p50_ms | 26.2 | 57.4 | 272.0 | 220.2 |
| p95_ms | 45.5 | 111.2 | 991.7 | 984.3 |
| p99_ms | 55.1 | 638.9 | 1,065.6 | 1,060.3 |
| p999_ms | 95.5 | 1,290.1 | 1,110.0 | 1,113.3 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 2,882 | 2,882 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.3 | 3.5 | 3.0 | 3.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 10796, 'REJECTED': 2882}
