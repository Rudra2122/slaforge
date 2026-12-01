# Run 20261201T185239Z_A_v0recon_rps100

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '20', 'standard': '50', 'batch': '30'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| success_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| sla_compliant_goodput_rps | 20.0 | 49.9 | 29.2 | 99.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 8.7 | 8.7 | 8.9 | 8.7 |
| p95_ms | 16.3 | 16.6 | 18.1 | 16.9 |
| p99_ms | 25.8 | 25.3 | 25.4 | 25.5 |
| p999_ms | 45.0 | 59.4 | 39.6 | 49.4 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 2.0 | 2.1 | 2.2 | 2.1 |

