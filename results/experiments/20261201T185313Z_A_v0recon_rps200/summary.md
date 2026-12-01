# Run 20261201T185313Z_A_v0recon_rps200

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Intel(R) Xeon(R) Processor @ 2.30GHz, 2 CPUs, Linux (fingerprint 8513ff5e9621b88c)
- workload: {'rates': {'realtime': '40', 'standard': '100', 'batch': '60'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py'}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| sla_compliant_goodput_rps | 39.3 | 99.1 | 60.7 | 199.1 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 16.0 | 16.2 | 15.7 | 16.0 |
| p95_ms | 48.9 | 51.4 | 51.0 | 50.8 |
| p99_ms | 86.5 | 87.8 | 76.0 | 85.2 |
| p999_ms | 126.7 | 142.6 | 122.1 | 134.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 4.5 | 3.8 | 3.6 | 3.8 |

