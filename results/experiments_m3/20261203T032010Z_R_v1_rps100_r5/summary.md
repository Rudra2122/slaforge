# Run 20261203T032010Z_R_v1_rps100_r5

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 5, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| sla_compliant_goodput_rps | 20.6 | 51.3 | 29.6 | 101.5 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.5 | 5.7 | 5.6 | 5.6 |
| p95_ms | 11.5 | 11.2 | 11.0 | 11.2 |
| p99_ms | 17.7 | 15.8 | 16.3 | 16.6 |
| p999_ms | 37.4 | 22.5 | 69.4 | 55.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 3.0 | 2.6 | 2.4 | 2.7 |

