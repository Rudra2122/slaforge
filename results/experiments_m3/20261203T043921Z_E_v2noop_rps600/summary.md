# Run 20261203T043921Z_E_v2noop_rps600

- target: **v2**, backend_mode: **noop**, commit `37f4509887`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '120', 'standard': '300', 'batch': '180'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 116.9 | 300.5 | 183.9 | 601.3 |
| success_rps | 116.9 | 300.5 | 183.9 | 601.3 |
| sla_compliant_goodput_rps | 116.9 | 300.5 | 183.9 | 601.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.3 | 4.4 | 4.3 | 4.3 |
| p95_ms | 6.0 | 6.5 | 6.2 | 6.3 |
| p99_ms | 7.8 | 9.8 | 9.2 | 9.2 |
| p999_ms | 58.4 | 66.9 | 54.3 | 61.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.1 | 1.1 | 1.1 | 1.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 18039}
