# Run 20261201T184831Z_A_v2noop_rps250

- target: **v2**, backend_mode: **noop**, commit `0e3f556e51` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '50', 'standard': '125', 'batch': '75'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 27255.5 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 48.8 | 124.9 | 75.0 | 248.7 |
| success_rps | 44.0 | 121.1 | 72.9 | 238.1 |
| sla_compliant_goodput_rps | 1.0 | 8.4 | 72.9 | 82.4 |
| success_rate | 0.9023 | 0.9698 | 0.9720 | 0.9573 |
| p50_ms | 27,275.2 | 25,150.6 | 25,337.7 | 25,491.5 |
| p95_ms | 56,981.2 | 54,782.9 | 56,249.7 | 55,605.3 |
| p99_ms | 66,301.8 | 64,789.0 | 67,201.9 | 65,819.4 |
| p999_ms | 70,907.6 | 71,229.4 | 71,224.9 | 71,227.1 |
| admission_rejections | 48 | 113 | 63 | 224 |
| server_errors_5xx | 95 | 0 | 0 | 95 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 27,524.5 | 27,250.4 | 27,249.6 | 27,255.5 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 95, 'COMPLETED': 7143}
