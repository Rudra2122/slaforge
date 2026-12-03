# Run 20261203T043954Z_E_v0recon_rps600

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '120', 'standard': '300', 'batch': '180'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: True** 

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 116.9 | 300.5 | 183.9 | 601.3 |
| success_rps | 116.9 | 300.5 | 183.9 | 601.3 |
| sla_compliant_goodput_rps | 116.9 | 300.5 | 183.9 | 601.3 |
| success_rate | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| p50_ms | 4.5 | 4.5 | 4.6 | 4.5 |
| p95_ms | 12.2 | 12.0 | 12.0 | 12.0 |
| p99_ms | 38.4 | 39.1 | 33.5 | 37.6 |
| p999_ms | 145.4 | 140.5 | 135.5 | 141.6 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 0 | 0 | 0 | 0 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 1.2 | 1.2 | 1.2 | 1.2 |

