# Run 20261203T031758Z_R_v1_rps100_r3

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 3, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| sla_compliant_goodput_rps | 21.1 | 49.2 | 29.8 | 100.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 6.4 | 6.3 | 6.5 | 6.4 |
| p95_ms | 13.3 | 13.0 | 13.6 | 13.2 |
| p99_ms | 18.0 | 18.3 | 19.4 | 18.5 |
| p999_ms | 103.6 | 70.9 | 71.2 | 77.1 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.7 | 3.3 | 3.1 | 3.1 |

