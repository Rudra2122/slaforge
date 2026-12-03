# Run 20261203T044705Z_E_v0recon_rps1200

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '240', 'standard': '600', 'batch': '360'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: False** generator loop lag p99 113.2 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 29549 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 238.6 | 608.5 | 361.8 | 1,208.9 |
| success_rps | 237.7 | 605.8 | 360.1 | 1,203.6 |
| sla_compliant_goodput_rps | 6.9 | 38.1 | 360.1 | 405.1 |
| success_rate | 0.9959 | 0.9955 | 0.9954 | 0.9956 |
| p50_ms | 16,223.7 | 16,113.9 | 16,131.5 | 16,149.7 |
| p95_ms | 31,066.3 | 31,267.6 | 31,288.8 | 31,243.3 |
| p99_ms | 34,225.4 | 34,386.2 | 34,469.0 | 34,380.5 |
| p999_ms | 38,606.5 | 38,272.3 | 39,121.1 | 38,726.9 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 17 | 59 | 30 | 106 |
| connection_errors | 12 | 23 | 20 | 55 |
| dispatch_lag_p99_ms | 29,508.9 | 29,551.1 | 29,661.5 | 29,568.0 |

