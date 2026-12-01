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
R)  # repeatability at one load point (5 runs each)
    for i in 1 2 3 4 5; do
      run --target v1 --v1-dir "$V1" --label "R_v1_rps300_r$i" $(mix 300) --duration 30 --seed $i
      run --target v2 --label "R_v2noop_rps300_r$i" $(mix 300) --duration 30 --seed $i --env BACKEND_MODE=noop
    done ;;
B)  # noisy neighbour: realtime constant 20 rps, batch overload 250 rps; model capacity deliberately small
    CAP="--env SMALL_SLOTS=4 --env LARGE_SLOTS=2 --env REALTIME_RESERVED_SLOTS=1 --env QUEUE_CAPACITY_PER_TIER=100000 --env GLOBAL_MAX_INFLIGHT=100000"
    W="--rate realtime=20 --rate batch=250 --duration 40"
    run --target v2 --label B1_fifo_noprotection $W $CAP --env SCHEDULER_POLICY=fifo
    run --target v2 --label B2_fifo_ratelimit $W $CAP --env SCHEDULER_POLICY=fifo --tier-quota batch=9000:100000
    run --target v2 --label B3_fifo_rate_concurrency $W $CAP --env SCHEDULER_POLICY=fifo --tier-quota batch=9000:40
    run --target v2 --label B4_tiered_full $W $CAP --env SCHEDULER_POLICY=tiered --env QUEUE_CAPACITY_PER_TIER=64 --tier-quota batch=9000:40 ;;
C)  # routing ablation: large model capacity is the bottleneck
    CAP="--env SMALL_SLOTS=8 --env LARGE_SLOTS=2 --env REALTIME_RESERVED_SLOTS=1"
    W="--rate realtime=20 --rate standard=60 --duration 40"
    for P in always_small always_large adaptive; do run --target v2 --label "C_route_$P" $W $CAP --env ROUTING_POLICY=$P; done ;;
D)  # overload behaviour: offered load far above capacity; must degrade with 429/503, never 500
    run --target v1 --v1-dir "$V1" --label D_v1_overload $(mix 900) --duration 30
    run --target v2 --label D_v2noop_overload $(mix 900) --duration 30 --env BACKEND_MODE=noop ;;
esac
