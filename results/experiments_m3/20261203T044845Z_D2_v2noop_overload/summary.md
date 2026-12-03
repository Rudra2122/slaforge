# Run 20261203T044845Z_D2_v2noop_overload

- target: **v2**, backend_mode: **noop**, commit `37f4509887`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '300', 'standard': '750', 'batch': '450'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 6}
- **valid: False** generator loop lag p99 1628.7 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 77098 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 297.0 | 758.5 | 447.6 | 1,503.1 |
| success_rps | 231.9 | 607.0 | 356.9 | 1,195.8 |
| sla_compliant_goodput_rps | 8.9 | 44.1 | 356.9 | 409.8 |
| success_rate | 0.7809 | 0.8003 | 0.7973 | 0.7956 |
| p50_ms | 40,919.7 | 37,656.6 | 38,188.6 | 38,605.0 |
| p95_ms | 77,853.8 | 77,324.2 | 77,438.8 | 77,478.4 |
| p99_ms | 80,421.5 | 80,093.6 | 80,195.6 | 80,222.0 |
| p999_ms | 83,740.5 | 82,469.9 | 83,017.3 | 83,061.8 |
| admission_rejections | 790 | 2,074 | 1,259 | 4,123 |
| server_errors_5xx | 206 | 0 | 0 | 206 |
| connection_errors | 956 | 2,471 | 1,463 | 4,890 |
| dispatch_lag_p99_ms | 77,118.0 | 77,109.8 | 77,559.4 | 77,121.6 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 206, 'COMPLETED': 35873}
