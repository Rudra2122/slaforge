# Run 20261203T031653Z_R_v1_rps100_r2

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 2, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| sla_compliant_goodput_rps | 19.6 | 50.7 | 29.3 | 99.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.1 | 5.0 | 5.0 | 5.0 |
| p95_ms | 10.7 | 10.4 | 9.9 | 10.4 |
| p99_ms | 13.1 | 14.5 | 13.8 | 14.2 |
| p999_ms | 16.5 | 49.6 | 70.8 | 57.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.6 | 1.6 | 1.8 | 1.7 |

