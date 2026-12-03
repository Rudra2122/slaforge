# Run 20261202T171526Z_m3_sustained_30min

- target: **v2**, backend_mode: **real**, commit `3be222e333`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '0.3', 'standard': '0.3'}, 'duration_s': 1800.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'max_tokens': {'realtime': '16', 'standard': '64'}}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | ALL |
|---|---|---|---|
| offered_rps | 0.3 | 0.3 | 0.6 |
| success_rps | 0.3 | 0.3 | 0.6 |
| sla_compliant_goodput_rps | 0.3 | 0.3 | 0.6 |
| success_rate | 0.9462 | 0.9609 | 0.9533 |
| p50_ms | 278.7 | 943.9 | 369.4 |
| p95_ms | 346.7 | 1,679.2 | 1,520.3 |
| p99_ms | 380.6 | 1,895.7 | 1,861.1 |
| p999_ms | 422.2 | 2,019.7 | 1,977.8 |
| admission_rejections | 0 | 0 | 0 |
| server_errors_5xx | 29 | 20 | 49 |
| connection_errors | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.4 | 2.4 | 2.4 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - conn_errors <= prometheus_received <= client_offered
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 3, 'TIMED_OUT': 45, 'COMPLETED': 1001}
