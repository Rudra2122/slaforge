# Run 20261203T030947Z_A_v1_rps200

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '40', 'standard': '100', 'batch': '60'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| sla_compliant_goodput_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.5 | 5.6 | 5.5 | 5.6 |
| p95_ms | 11.5 | 10.9 | 10.8 | 11.0 |
| p99_ms | 18.1 | 16.5 | 16.6 | 17.0 |
| p999_ms | 113.6 | 102.6 | 80.6 | 102.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.9 | 2.1 | 2.0 | 2.1 |

