# Running the hardware-dependent experiments on the M3

Everything below is implemented and tested in CI against fixtures. What's missing is the
*measurements*, which need your MacBook Air M3 (Apple GPU via MPS, `powermetrics`, real model
weights). Run these in order. Each writes an immutable run directory under `results/`.

## 0. Setup (once)
```bash
brew install postgresql@16 redis && brew services start postgresql@16 && brew services start redis
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-real.txt      # torch (MPS), transformers
createuser -s slaforge; psql -c "alter user slaforge password 'slaforge'" postgres
createdb -O slaforge slaforge && createdb -O slaforge slaforge_test
make test                                                    # 180+ tests must pass first
# powermetrics without a password prompt (needed for --power and the power exporter):
echo "$USER ALL=(root) NOPASSWD: /usr/bin/powermetrics" | sudo tee /etc/sudoers.d/powermetrics
```
Conditions to record (and keep fixed): AC power, lid open, Low Power Mode off, other apps closed,
room temperature noted, machine idle for 5 min before each run.

## 1. Real models: latency, token accounting, cancellation (plan items 3, 16, 17)
```bash
python - <<'EOF'
from huggingface_hub import snapshot_download
for m in ("Qwen/Qwen2.5-0.5B-Instruct", "Qwen/Qwen2.5-1.5B-Instruct"): print(snapshot_download(m))
EOF
export BACKEND_MODE=real SMALL_MODEL_ID=Qwen/Qwen2.5-0.5B-Instruct LARGE_MODEL_ID=Qwen/Qwen2.5-1.5B-Instruct
TINY_MODEL_DIR=~/.cache/huggingface/hub/models--Qwen--Qwen2.5-0.5B-Instruct/snapshots/* \
  pytest tests/integration/test_real_backend.py -q     # same tests, a real 0.5B model
python benchmarks/run_bench.py --target v2 --label m3_real_qwen --model-servers --workers 2 \
  --rate realtime=1 --rate standard=2 --duration 300 --monitor 5 --power \
  --env BACKEND_MODE=real --env SMALL_SLOTS=1 --env LARGE_SLOTS=1 --env REALTIME_RESERVED_SLOTS=0
```
Start with tiny rates: a 1.5B model on an M3 runs only a few requests per second. Increase the rate until
`summary.md` shows deadline misses; that is the real capacity envelope.


### 1b. Token-level preemption A/B (ROOT_CAUSE_ANALYSIS Finding 4)
Same workload, only `PREEMPT_POLICY` differs:
```bash
for P in none token; do
python benchmarks/run_bench.py --target v2 --label m3_real_preempt_$P --model-servers --workers 2 \
  --rate realtime=0.3 --rate standard=0.3 --max-tokens realtime=16 --max-tokens standard=64 \
  --duration 180 --monitor 5 --power \
  --env BACKEND_MODE=real --env SMALL_MODEL_ID=Qwen/Qwen2.5-0.5B-Instruct \
  --env LARGE_MODEL_ID=Qwen/Qwen2.5-1.5B-Instruct \
  --env SMALL_SLOTS=2 --env LARGE_SLOTS=1 --env REALTIME_RESERVED_SLOTS=1 --env PREEMPT_POLICY=$P
done
```

### 1c. Capacity, overload and core scheduling (M3_RESULTS §6)
```bash
for E in E D2 F; do benchmarks/experiments.sh $E results/experiments_m3; done
python benchmarks/aggregate.py results/experiments_m3
# intervention for F: same 400 rps run with everything pinned to efficiency cores
taskpolicy -b python benchmarks/run_bench.py --target v2 --label F_v2noop_power_rps400_ecore \
  --out-root results/experiments_m3 --rate realtime=80 --rate standard=200 --rate batch=120 \
  --duration 60 --env BACKEND_MODE=noop --power
# investigator: fresh held-out set (new seeds)
python analytics_agent/evaluation/evaluate.py --generate --seed 23 --repeat-seed 5 --root results/investigator_eval_m3_heldout
```

## 2. Model quality vs latency/cost (item 18)
```bash
python -m app.model_server --model small --port 8201 &   # with the env from step 1
python -m app.model_server --model large --port 8202 &
python -m benchmarks.quality.evaluate --small http://127.0.0.1:8201 --large http://127.0.0.1:8202 \
  --out results/quality/m3_qwen05_vs_15
```
Then have someone else fill in `human_score` in `review_sheet.csv` for a sample of rows (the plan asks
for independently reviewed examples). If `decision` is `prefer_large_justified`, set
`ROUTER_PREFERENCE=quality_first`; otherwise keep the current default `small_first`.

## 3. CompilerBench priors (item 37)
Run CompilerBench's LLM workload on the same M3 with the same backend SLAForge uses, then:
```bash
export COMPILERBENCH_RUN_DIR=../compilerbench/runs/llm/<run_id> COMPILERBENCH_BACKEND=transformers \
       COMPILERBENCH_SMALL_ID=<id in results.json> COMPILERBENCH_LARGE_ID=<id>
```
SLAForge refuses to start if the profile was measured on other hardware or another backend.

## 4. Power, energy per request, thermal (items 27, 35, 36)
```bash
sudo python -m app.telemetry.power_exporter --port 9101 &     # Prometheus: slaforge_soc_power_watts
python benchmarks/run_bench.py --target v2 --label m3_sustained_30min --model-servers --power \
  --monitor 5 --duration 1800 --rate realtime=1 --rate standard=2 --env BACKEND_MODE=real
python benchmarks/thermal_analysis.py results/<run_id>          # verdict + competing explanations
```
`power.json` gives J/request and J/SLA-compliant request (SoC estimate, not wall power).
If the verdict is `consistent_with_thermal`, confirm it: repeat once from a pre-heated machine
and once from a cooled one (same seed). Throttling predicts the pre-heated run degrades sooner.

## 5. Long soak (item 33)
```bash
python benchmarks/run_bench.py --target v2 --label m3_soak_3h --model-servers --monitor 10 \
  --duration 10800 --rate realtime=15 --rate standard=40 --rate batch=25
cat results/<run_id>/stability.json      # "stable": true needs bounded RSS, backlog, reservations
```

## 6. Re-run the sandbox experiments on the M3 (all numbers in the README)

First: `pip install -r requirements-baselines.txt` (two packages the V1/V0 checkouts import).
```bash
git worktree add ../v1run v1-baseline && git worktree add ../v0run v0-reconstructed
for E in A R B C D; do benchmarks/experiments.sh $E; done
python benchmarks/build_results_doc.py
python analytics_agent/evaluation/evaluate.py --generate --root results/investigator_eval_m3
```
