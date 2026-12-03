# Run 20261203T033008Z_D_v2noop_overload

- target: **v2**, backend_mode: **noop**, commit `ac672e7123`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '100', 'standard': '250', 'batch': '150'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 28438.9 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 99.1 | 250.7 | 151.4 | 501.2 |
| success_rps | 99.1 | 250.7 | 151.4 | 501.2 |
| sla_compliant_goodput_rps | 2.1 | 22.2 | 151.4 | 175.8 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 20,444.3 | 20,237.2 | 20,369.0 | 20,318.1 |
| p95_ms | 38,661.9 | 38,405.1 | 38,007.2 | 38,376.8 |
| p99_ms | 45,638.4 | 45,339.2 | 44,272.1 | 45,086.9 |
| p999_ms | 55,925.1 | 53,380.3 | 51,961.8 | 53,235.7 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 28,426.3 | 28,404.6 | 28,481.3 | 28,438.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 15036}
