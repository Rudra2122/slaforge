# Run 20261203T044145Z_E_v0recon_rps800

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '160', 'standard': '400', 'batch': '240'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 158.0 | 403.4 | 243.8 | 805.3 |
| success_rps | 158.0 | 403.4 | 243.8 | 805.3 |
| sla_compliant_goodput_rps | 155.9 | 403.4 | 243.8 | 803.2 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.5 | 4.6 | 4.6 | 4.6 |
| p95_ms | 83.3 | 76.8 | 54.4 | 68.5 |
| p99_ms | 562.8 | 600.3 | 539.1 | 568.2 |
| p999_ms | 1,476.8 | 1,543.9 | 1,370.7 | 1,511.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 23.1 | 24.0 | 24.3 | 24.2 |

