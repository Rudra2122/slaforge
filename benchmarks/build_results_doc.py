"""docs/BENCHMARK_RESULTS.md = hand-written interpretation (docs/_results_notes.md) +
tables generated from artifacts. Re-run after any experiment."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from benchmarks.aggregate import main as agg  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = os.path.join(ROOT, "results")

parts = ["# Benchmark results", "",
         open(os.path.join(ROOT, "docs", "_results_notes.md")).read(), "",
         "## Current V2 (results/experiments)", "", agg(os.path.join(R, "experiments")), ""]
for d, title in (("experiments_opt1", "V2 after one-round-trip transactions, before pre-ping/middleware fix"),
                 ("experiments_pre_opt", "V2 first version (before profiling-driven changes)"),
                 ("experiments_confounded", "Discarded: noisy-neighbour v1 design saturated the whole machine")):
    p = os.path.join(R, d)
    if os.path.isdir(p) and os.listdir(p):
        parts += [f"## {title} (results/{d})", "", agg(p), ""]
open(os.path.join(ROOT, "docs", "BENCHMARK_RESULTS.md"), "w").write("\n".join(parts))
print("wrote docs/BENCHMARK_RESULTS.md")
