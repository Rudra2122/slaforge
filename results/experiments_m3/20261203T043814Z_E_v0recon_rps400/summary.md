# Run 20261203T043814Z_E_v0recon_rps400

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '80', 'standard': '200', 'batch': '120'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| success_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| sla_compliant_goodput_rps | 78.4 | 199.2 | 119.2 | 396.9 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.3 | 4.2 | 4.3 | 4.3 |
| p95_ms | 6.7 | 6.7 | 6.6 | 6.7 |
| p99_ms | 8.5 | 8.8 | 8.3 | 8.7 |
| p999_ms | 69.3 | 70.6 | 75.8 | 72.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.1 | 1.1 | 1.1 | 1.1 |

