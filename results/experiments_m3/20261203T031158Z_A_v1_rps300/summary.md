# Run 20261203T031158Z_A_v1_rps300

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '60', 'standard': '150', 'batch': '90'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| sla_compliant_goodput_rps | 59.6 | 149.7 | 90.1 | 299.4 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 3.8 | 3.8 | 3.8 | 3.8 |
| p95_ms | 6.1 | 6.2 | 6.0 | 6.1 |
| p99_ms | 9.5 | 10.9 | 9.2 | 9.9 |
| p999_ms | 33.6 | 48.9 | 40.8 | 48.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.5 | 1.4 | 1.3 | 1.4 |

