# Run 20261203T031443Z_A_v0recon_rps200

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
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
| p50_ms | 4.6 | 4.6 | 4.6 | 4.6 |
| p95_ms | 6.7 | 6.6 | 6.7 | 6.6 |
| p99_ms | 8.2 | 8.6 | 8.1 | 8.4 |
| p999_ms | 45.0 | 91.4 | 33.2 | 52.0 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.1 | 1.1 | 1.1 | 1.1 |

