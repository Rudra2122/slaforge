# Run 20261201T184953Z_A_v2noop_rps300

- target: **v2**, backend_mode: **noop**, commit `0e3f556e51` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '60', 'standard': '150', 'batch': '90'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 50627.0 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rps | 51.7 | 141.2 | 84.7 | 277.6 |
| sla_compliant_goodput_rps | 1.8 | 13.0 | 84.7 | 99.5 |
| success_rate | 0.8674 | 0.9437 | 0.9397 | 0.9273 |
| p50_ms | 43,897.7 | 41,330.6 | 41,795.3 | 41,883.6 |
| p95_ms | 70,527.7 | 69,441.7 | 70,873.0 | 69,928.4 |
| p99_ms | 80,252.4 | 78,898.2 | 79,615.0 | 79,500.5 |
| p999_ms | 85,366.4 | 85,861.0 | 85,235.4 | 86,153.0 |
| admission_rejections | 101 | 244 | 159 | 504 |
| server_errors_5xx | 136 | 9 | 4 | 149 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 50,696.5 | 50,629.4 | 50,608.1 | 50,627.0 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 135, 'COMPLETED': 8328}
