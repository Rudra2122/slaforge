# Run 20261202T155954Z_m3_real_qwen

- target: **v2**, backend_mode: **real**, commit `7b94faa955`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '1', 'standard': '2'}, 'duration_s': 300.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 1.0 | 1.9 | 3.0 |
| success_rps | 0.0 | 0.0 | 0.0 |
| sla_compliant_goodput_rps | 0.0 | 0.0 | 0.0 |
| success_rate | 0.0000 | 0.0223 | 0.0147 |
| p50_ms | — | 1,703.8 | 1,703.8 |
| p95_ms | — | 1,776.1 | 1,776.1 |
| p99_ms | — | 1,798.8 | 1,798.8 |
| p999_ms | — | 1,803.9 | 1,803.9 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 304 | 570 | 874 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.1 | 2.1 | 2.1 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'TIMED_OUT': 273, 'COMPLETED': 13}
