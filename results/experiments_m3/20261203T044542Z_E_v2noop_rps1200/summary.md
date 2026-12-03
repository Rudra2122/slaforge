# Run 20261203T044542Z_E_v2noop_rps1200

- target: **v2**, backend_mode: **noop**, commit `37f4509887`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '240', 'standard': '600', 'batch': '360'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: False** generator loop lag p99 334.0 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 46448 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 238.6 | 608.5 | 361.8 | 1,208.9 |
| success_rps | 234.3 | 600.3 | 356.5 | 1,191.0 |
| sla_compliant_goodput_rps | 5.9 | 30.6 | 356.5 | 392.9 |
| success_rate | 0.9817 | 0.9864 | 0.9853 | 0.9852 |
| p50_ms | 27,974.6 | 27,663.6 | 27,868.7 | 27,762.9 |
| p95_ms | 47,682.0 | 47,560.5 | 47,719.9 | 47,635.6 |
| p99_ms | 50,367.7 | 50,531.1 | 51,011.6 | 50,580.3 |
| p999_ms | 54,341.0 | 54,366.2 | 55,180.2 | 54,621.8 |
| admission_rejections | 73 | 165 | 109 | 347 |
| server_errors_5xx | 38 | 21 | 8 | 67 |
| connection_errors | 20 | 62 | 42 | 124 |
| dispatch_lag_p99_ms | 46,468.8 | 46,483.4 | 46,412.9 | 46,463.9 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 33, 'COMPLETED': 35730}
