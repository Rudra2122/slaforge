# Run 20261203T044254Z_E_v2noop_rps1000

- target: **v2**, backend_mode: **noop**, commit `37f4509887`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '200', 'standard': '500', 'batch': '300'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: False** generator loop lag p99 306.9 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 24318 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 198.7 | 506.3 | 301.0 | 1,006.0 |
| success_rps | 198.1 | 504.7 | 299.9 | 1,002.7 |
| sla_compliant_goodput_rps | 17.0 | 67.0 | 299.9 | 383.9 |
| success_rate | 0.9968 | 0.9968 | 0.9965 | 0.9967 |
| p50_ms | 14,045.6 | 14,090.9 | 13,763.4 | 13,993.6 |
| p95_ms | 25,054.9 | 24,771.9 | 24,764.9 | 24,820.5 |
| p99_ms | 28,072.8 | 28,066.1 | 28,213.5 | 28,108.9 |
| p999_ms | 32,865.3 | 32,089.2 | 32,145.5 | 32,333.1 |
| admission_rejections | 19 | 48 | 32 | 99 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 24,331.9 | 24,298.9 | 24,356.3 | 24,331.8 |

## Reconciliation

- ✅ client_success == db_completed
- ✅ db_completed == prometheus_completed
- ✅ db_completed == ledger_rows
- ✅ analytics_rows == terminal_rows
- ✅ client_offered - auth_rejected - conn_errors <= prometheus_received <= client_offered - auth_rejected
- ✅ no_nonterminal_requests
- ✅ ledger_ok

DB states: {'COMPLETED': 30081}
