#!/usr/bin/env bash
# Reproduces every experiment in docs/BENCHMARK_RESULTS.md. Usage: benchmarks/experiments.sh <A|B|C|D> [out_root]
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=${2:-results/experiments}
V1=${V1_DIR:-../v1run}
V0=${V0_DIR:-../v0run}
mix() { local t=$1; echo "--rate realtime=$((t*20/100)) --rate standard=$((t*50/100)) --rate batch=$((t*30/100))"; }
run() { python3 benchmarks/run_bench.py --out-root "$OUT" "$@" 2>&1 | grep -E "^/|valid" ; }
case "$1" in
A)  # capacity sweep, no inference work (V1 mocks return instantly; V2 BACKEND_MODE=noop)
    for T in 100 150 200 250 300 400; do
      run --target v1 --v1-dir "$V1" --label "A_v1_rps$T" $(mix $T) --duration 30
      run --target v2 --label "A_v2noop_rps$T" $(mix $T) --duration 30 --env BACKEND_MODE=noop
    done
    for T in 100 200 300; do run --target v1 --v1-dir "$V0" --label "A_v0recon_rps$T" $(mix $T) --duration 30; done ;;
A2) # V2 only (after an optimisation), same grid
    for T in 100 150 200 250 300; do run --target v2 --label "A_v2noop_rps$T" $(mix $T) --duration 30 --env BACKEND_MODE=noop; done
    for T in 150 250; do run --target v1 --v1-dir "$V1" --label "A_v1_rps$T" $(mix $T) --duration 30; done
    for T in 100 200 300; do run --target v1 --v1-dir "$V0" --label "A_v0recon_rps$T" $(mix $T) --duration 30; done ;;
R)  # repeatability at a load point both systems sustain (5 runs each, different seeds)
    for i in 1 2 3 4 5; do
      run --target v1 --v1-dir "$V1" --label "R_v1_rps100_r$i" $(mix 100) --duration 30 --seed $i
      run --target v2 --label "R_v2noop_rps100_r$i" $(mix 100) --duration 30 --seed $i --env BACKEND_MODE=noop
    done ;;
B)  # noisy neighbour. Bottleneck must be MODEL SLOTS, not the machine's CPU: an earlier
    # version offered 270 rps, saturated the 2-vCPU box itself and starved the load
    # generator (kept in results/experiments_confounded/ as a lesson). Now ~155 rps total.
    # Small model: 2 slots/process x 4 = 8 slots (~110 rps of batch work).
    CAP="--env SMALL_SLOTS=2 --env LARGE_SLOTS=2 --env REALTIME_RESERVED_SLOTS=1 --env QUEUE_CAPACITY_PER_TIER=100000 --env GLOBAL_MAX_INFLIGHT=100000 --env ROUTING_POLICY=always_small"
    W="--rate realtime=15 --rate batch=140 --duration 40"
    run --target v2 --label B1_fifo_noprotection $W $CAP --env SCHEDULER_POLICY=fifo
    run --target v2 --label B2_fifo_ratelimit $W $CAP --env SCHEDULER_POLICY=fifo --tier-quota batch=5400:10000
    run --target v2 --label B3_fifo_rate_concurrency $W $CAP --env SCHEDULER_POLICY=fifo --tier-quota batch=5400:4
    run --target v2 --label B4_tiered_full $W $CAP --env SCHEDULER_POLICY=tiered --env QUEUE_CAPACITY_PER_TIER=64 --tier-quota batch=5400:4 ;;
C)  # routing ablation: large model capacity is the bottleneck
    CAP="--env SMALL_SLOTS=8 --env LARGE_SLOTS=2 --env REALTIME_RESERVED_SLOTS=1"
    W="--rate realtime=20 --rate standard=60 --duration 40"
    for P in always_small always_large; do run --target v2 --label "C_route_$P" $W $CAP --env ROUTING_POLICY=$P; done
    run --target v2 --label C_route_adaptive_quality_first $W $CAP --env ROUTING_POLICY=adaptive --env ROUTER_PREFERENCE=quality_first
    run --target v2 --label C_route_adaptive_small_first $W $CAP --env ROUTING_POLICY=adaptive --env ROUTER_PREFERENCE=small_first ;;
B2) W="--rate realtime=15 --rate batch=140 --duration 40"
    CAP="--env SMALL_SLOTS=2 --env LARGE_SLOTS=2 --env REALTIME_RESERVED_SLOTS=1 --env QUEUE_CAPACITY_PER_TIER=100000 --env GLOBAL_MAX_INFLIGHT=100000 --env ROUTING_POLICY=always_small"
    run --target v2 --label B2_fifo_ratelimit $W $CAP --env SCHEDULER_POLICY=fifo --tier-quota batch=5400:10000 ;;
D)  # overload: offered load well above capacity; must degrade with 429/503/504, never 500.
    # Run with Postgres max_connections=100 (default). Generator saturation makes these runs
    # "invalid" for latency claims; they are used only for error-class evidence.
    run --target v1 --v1-dir "$V1" --label D_v1_overload $(mix 500) --duration 30
    run --target v2 --label D_v2noop_overload $(mix 500) --duration 30 --env BACKEND_MODE=noop ;;
E)  # capacity to the knee on a machine where one generator process is the limit (M3: A never
    # saturated the servers). 4 generator processes; same 20/50/30 mix.
    G="--gen-procs 4"
    for T in 400 600 800 1000 1200; do
      run --target v1 --v1-dir "$V1" --label "E_v1_rps$T" $(mix $T) --duration 30 $G
      run --target v2 --label "E_v2noop_rps$T" $(mix $T) --duration 30 --env BACKEND_MODE=noop $G
      run --target v1 --v1-dir "$V0" --label "E_v0recon_rps$T" $(mix $T) --duration 30 $G
    done ;;
D2) # overload with a generator that can actually deliver it (D was generator-bound on the M3)
    G="--gen-procs 6"
    run --target v1 --v1-dir "$V1" --label D2_v1_overload $(mix 1500) --duration 30 $G
    run --target v2 --label D2_v2noop_overload $(mix 1500) --duration 30 --env BACKEND_MODE=noop $G ;;
F)  # latency vs offered load WITH CPU cluster frequency/activity (macOS, needs passwordless
    # powermetrics): tests whether "latency falls as load rises" is the SoC clocking up.
    for T in 50 100 200 400; do
      run --target v2 --label "F_v2noop_power_rps$T" $(mix $T) --duration 60 --env BACKEND_MODE=noop --power
    done ;;
esac
