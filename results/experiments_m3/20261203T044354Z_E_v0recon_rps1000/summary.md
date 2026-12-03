# Run 20261203T044354Z_E_v0recon_rps1000

- target: **v1**, backend_mode: **v1-mock-instant**, commit `042e7273aa`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '200', 'standard': '500', 'batch': '300'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: False** generator loop lag p99 77.9 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 14919 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 198.7 | 506.3 | 301.0 | 1,006.0 |
| success_rps | 198.7 | 506.1 | 301.0 | 1,005.8 |
| sla_compliant_goodput_rps | 6.5 | 58.9 | 301.0 | 366.4 |
| success_rate | 0.9997 | 0.9997 | 0.9999 | 0.9998 |
| p50_ms | 7,779.6 | 7,705.0 | 7,570.9 | 7,671.4 |
| p95_ms | 16,643.4 | 16,484.3 | 16,584.3 | 16,542.3 |
| p99_ms | 20,044.2 | 19,962.8 | 20,177.8 | 20,039.5 |
| p999_ms | 23,964.5 | 24,334.3 | 24,759.1 | 24,371.1 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 2 | 4 | 1 | 7 |
| connection_errors | 0 | 0 | 0 | 0 |
| dispatch_lag_p99_ms | 14,913.7 | 14,960.7 | 14,914.5 | 14,941.4 |

