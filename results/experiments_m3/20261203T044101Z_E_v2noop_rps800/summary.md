# Run 20261203T044101Z_E_v2noop_rps800

- target: **v2**, backend_mode: **noop**, commit `37f4509887`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '160', 'standard': '400', 'batch': '240'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: False** generator loop lag p99 311.9 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 8691 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 158.0 | 403.4 | 243.8 | 805.3 |
| success_rps | 156.6 | 400.1 | 241.9 | 798.5 |
| sla_compliant_goodput_rps | 6.5 | 35.0 | 241.9 | 283.3 |
| success_rate | 0.9907 | 0.9917 | 0.9919 | 0.9916 |
| p50_ms | 7,762.5 | 7,767.3 | 7,732.9 | 7,758.4 |
| p95_ms | 13,576.1 | 13,905.2 | 13,748.9 | 13,795.3 |
| p99_ms | 17,003.6 | 17,706.1 | 17,224.5 | 17,486.3 |
| p999_ms | 22,568.2 | 23,152.8 | 21,968.9 | 22,666.2 |
| admission_rejections | 44 | 101 | 59 | 204 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 8,703.6 | 8,707.8 | 8,700.5 | 8,704.2 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 23955}
