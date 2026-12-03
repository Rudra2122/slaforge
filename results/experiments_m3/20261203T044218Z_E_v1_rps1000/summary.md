# Run 20261203T044218Z_E_v1_rps1000

- target: **v1**, backend_mode: **v1-mock-instant**, commit `fa86dcb9e9`
- hardware: Apple M3, 8 CPUs, Darwin (fingerprint 112c89c2c5baeda8)
- workload: {'rates': {'realtime': '200', 'standard': '500', 'batch': '300'}, 'duration_s': 30.0, 'seed': 1, 'arrival': 'poisson', 'generator': 'benchmarks/openloop.py', 'generator_procs': 4}
- **valid: False** generator loop lag p99 54.2 ms >= 50 ms (add --gen-procs)
- **saturated:** server saturated: requests waited up to p99 704 ms for one of 2000 in-flight slots (latency still counted from intended send)

Latency percentiles are client-side and measured from the *intended* send time (coordinated-omission corrected).

| metric | realtime | standard | batch | ALL |
|---|---|---|---|---|
| offered_rps | 198.7 | 506.3 | 301.0 | 1,006.0 |
| success_rps | 198.5 | 506.1 | 300.8 | 1,005.4 |
| sla_compliant_goodput_rps | 150.6 | 462.6 | 300.8 | 914.0 |
| success_rate | 0.9988 | 0.9996 | 0.9994 | 0.9994 |
| p50_ms | 5.9 | 5.9 | 6.0 | 5.9 |
| p95_ms | 3,036.4 | 2,951.3 | 3,054.5 | 3,013.2 |
| p99_ms | 5,663.2 | 5,717.8 | 5,742.8 | 5,729.2 |
| p999_ms | 10,206.1 | 9,301.7 | 9,995.7 | 9,654.8 |
| admission_rejections | 0 | 0 | 0 | 0 |
| server_errors_5xx | 7 | 5 | 5 | 17 |
| connection_errors | 0 | 1 | 0 | 1 |
| dispatch_lag_p99_ms | 737.4 | 737.2 | 736.5 | 737.3 |

