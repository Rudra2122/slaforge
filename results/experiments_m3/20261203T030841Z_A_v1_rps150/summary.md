# Run 20261203T030841Z_A_v1_rps150

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '30', 'standard': '75', 'batch': '45'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| sla_compliant_goodput_rps | 29.4 | 74.9 | 44.7 | 149.0 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 6.5 | 6.8 | 7.0 | 6.8 |
| p95_ms | 13.3 | 15.0 | 15.0 | 14.7 |
| p99_ms | 23.4 | 20.3 | 23.4 | 21.4 |
| p999_ms | 40.2 | 79.5 | 36.3 | 78.2 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.3 | 2.7 | 3.4 | 2.7 |

