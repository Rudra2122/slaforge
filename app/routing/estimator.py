"""Time-windowed, workload-segmented latency estimates.

V1 kept the last 200 samples per model in a Redis list, sorted the newest 100 on
*every request* for both models, had no timestamps (a sample from an hour ago
counted the same as one from 1 s ago) and no segmentation by prompt/output size.

V2:
  * observations are (monotonic_time, exec_ms) per (model, input bucket, output bucket)
  * only observations inside `window_s` count
  * p95 snapshots are recomputed at most every `refresh_s` (cached), not per request
  * below `min_samples` the conservative cold-start default is used
  * predicted vs actual is tracked so the router's accuracy is itself measurable
Local to the process: each process schedules its own capacity, so its own
observations are the relevant ones.
"""
from __future__ import annotations

import bisect
import time
from collections import defaultdict, deque

IN_EDGES = [64, 256, 1024]     # -> 4 input buckets
OUT_EDGES = [32, 128, 512]     # -> 4 output buckets


def bucket(n_in: int, n_out: int) -> tuple[int, int]:
    return bisect.bisect_right(IN_EDGES, n_in), bisect.bisect_right(OUT_EDGES, n_out)


class LatencyEstimator:
    def __init__(self, window_s: float, min_samples: int, refresh_s: float,
                 cold_start: dict[str, float], clock=time.monotonic, prior=None):
        # prior(model, n_in, n_out) -> ms | None : e.g. CompilerBench profile (app/routing/profiles.py).
        # Used instead of the flat cold-start constant until a segment has min_samples.
        self.prior = prior
        self.window_s = window_s
        self.min_samples = min_samples
        self.refresh_s = refresh_s
        self.cold = cold_start
        self.clock = clock
        self._obs: dict[tuple, deque] = defaultdict(lambda: deque(maxlen=5000))
        self._cache: dict[tuple, tuple[float, float, int]] = {}  # key -> (computed_at, p95, n)
        self.pred_errors: deque[float] = deque(maxlen=2000)       # (actual-pred)/pred

    def record(self, model: str, n_in: int, n_out_requested: int, exec_ms: float) -> None:
        self._obs[(model, *bucket(n_in, n_out_requested))].append((self.clock(), exec_ms))

    def record_prediction(self, predicted_ms: float, actual_ms: float) -> None:
        if predicted_ms > 0:
            self.pred_errors.append((actual_ms - predicted_ms) / predicted_ms)

    def p95(self, model: str, n_in: int, n_out_requested: int) -> tuple[float, int, bool]:
        """Returns (p95_ms, n_samples, is_cold_start)."""
        key = (model, *bucket(n_in, n_out_requested))
        now = self.clock()
        c = self._cache.get(key)
        if c and now - c[0] < self.refresh_s:
            return c[1], c[2], c[2] < self.min_samples
        obs = self._obs.get(key)
        cutoff = now - self.window_s
        if obs:
            while obs and obs[0][0] < cutoff:
                obs.popleft()
        vals = sorted(v for _, v in obs) if obs else []
        n = len(vals)
        if n < self.min_samples:
            pr = self.prior(model, n_in, n_out_requested) if self.prior else None
            p = pr if pr is not None else self.cold[model]
        else:
            p = vals[min(n - 1, int(round(0.95 * (n - 1))))]
        self._cache[key] = (now, p, n)
        return p, n, n < self.min_samples

    def mean(self, model: str) -> float:
        cutoff = self.clock() - self.window_s
        vals = [v for (m, *_), d in self._obs.items() if m == model for t, v in d if t >= cutoff]
        return sum(vals) / len(vals) if vals else self.cold[model]

    def prediction_error_summary(self) -> dict:
        e = sorted(self.pred_errors)
        if not e:
            return {"n": 0}
        return {"n": len(e), "median": e[len(e) // 2], "p95": e[int(0.95 * (len(e) - 1))],
                "underpredicted_frac": sum(1 for x in e if x > 0) / len(e)}
