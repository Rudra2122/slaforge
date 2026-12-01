# Run 20261201T183350Z_A_v2noop_rps200

- target: **v2**, backend_mode: **noop**, commit `fa286df85a` (DIRTY)
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '40', 'standard': '100', 'batch': '60'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: False** generator dispatch lag p99 16975.5 ms >= 50 ms

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rps | 28.0 | 93.2 | 57.1 | 178.3 |
| sla_compliant_goodput_rps | 5.3 | 26.1 | 57.1 | 88.5 |
| success_rate | 0.7131 | 0.9405 | 0.9402 | 0.8955 |
| p50_ms | 18,276.2 | 16,908.9 | 16,149.2 | 16,976.2 |
| p95_ms | 49,114.4 | 48,177.6 | 47,464.7 | 48,276.0 |
| p99_ms | 57,746.1 | 56,863.6 | 55,960.4 | 56,829.1 |
| p999_ms | 61,466.8 | 62,543.7 | 60,600.1 | 61,478.0 |
| admission_rejections | 68 | 177 | 109 | 354 |
| server_errors_5xx | 270 | 0 | 0 | 270 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 16,955.6 | 16,981.4 | 16,964.3 | 16,975.5 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ prometheus_received == client_offered - conn_errors
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'EXPIRED': 270, 'COMPLETED': 5349}
