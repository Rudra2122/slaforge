# Run 20261203T031904Z_R_v1_rps100_r4

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 4, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| success_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| sla_compliant_goodput_rps | 18.2 | 50.7 | 31.8 | 100.6 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 5.8 | 5.7 | 5.8 | 5.7 |
| p95_ms | 11.6 | 11.7 | 11.1 | 11.5 |
| p99_ms | 15.3 | 16.1 | 14.4 | 15.7 |
| p999_ms | 95.9 | 64.6 | 18.5 | 67.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.7 | 2.7 | 2.9 | 2.8 |

