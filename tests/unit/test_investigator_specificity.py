"""Specificity check: a component is blamed only when stages that don't use it stayed flat.
Numbers are the real stage means from the M3 false positive and the sandbox fault runs."""
from analytics_agent.investigator import specificity

M3_HEALTHY_BASE = {"auth": 0.621, "admission": 0.621, "reserve": 2.742, "queue": 0.037, "exec": 46.841, "complete": 3.558}
M3_HEALTHY_REPEAT = {"auth": 1.684, "admission": 0.693, "reserve": 3.478, "queue": 0.126, "exec": 47.794, "complete": 5.141}


def test_m3_host_wide_slowdown_is_not_blamed_on_postgres():
    ok, d = specificity(M3_HEALTHY_BASE, M3_HEALTHY_REPEAT, "postgres_latency")
    assert not ok and d["other_stage"] == "auth" and d["other_rel"] > 1.5 and d["own_rel"] < 0.5


def test_real_db_slowdown_is_specific():
    base = {"auth": 0.39, "admission": 0.43, "reserve": 1.96, "queue": 0.03, "exec": 46.9, "complete": 2.31}
    db = {"auth": 0.58, "admission": 0.61, "reserve": 18.51, "queue": 0.03, "exec": 47.0, "complete": 18.98}
    assert specificity(base, db, "postgres_latency")[0]


def test_real_redis_slowdown_is_specific():
    base = {"auth": 0.39, "admission": 0.43, "reserve": 1.96, "queue": 0.03, "exec": 46.9, "complete": 2.31}
    redis = dict(base, admission=15.56)
    assert specificity(base, redis, "redis_latency")[0]


def test_model_slowdown_counts_queueing_as_its_own_stage():
    base = {"auth": 0.38, "admission": 0.43, "reserve": 1.97, "queue": 0.03, "exec": 46.9, "complete": 2.29}
    slow = {"auth": 0.53, "admission": 0.59, "reserve": 2.72, "queue": 11.95, "exec": 172.1, "complete": 3.16}
    assert specificity(base, slow, "model_slowdown")[0]


def test_tiny_absolute_changes_are_ignored():
    base = {"reserve": 2.0, "complete": 2.0, "queue": 0.01}
    cand = {"reserve": 4.0, "complete": 4.0, "queue": 0.2}      # queue +1900 % but only +0.19 ms
    assert specificity(base, cand, "postgres_latency")[0]
