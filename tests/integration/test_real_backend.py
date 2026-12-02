"""BACKEND_MODE=real code path with a REAL tokenizer + tiny random-weight HF model
(tests/fixtures/tiny_model.py). Covers plan items 3/16/17: actual token IDs for billing,
early EOS, max_tokens, special tokens, Unicode, cancellation, model server in REAL mode.
Says nothing about real-model speed or quality."""
import asyncio
import os
import subprocess
import sys
import threading
import time

import httpx
import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")

from tests.conftest import infer, recon, scalar  # noqa: E402
from tests.fixtures.tiny_model import build  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODEL_DIR = build(os.environ.get("TINY_MODEL_DIR", "/tmp/slaforge_tiny_model"))


@pytest.fixture(scope="module")
def backend():
    from app.workers.backends import RealBackend
    return RealBackend("small", MODEL_DIR, context_tokens=1024)


@pytest.fixture(scope="module")
def tok():
    return transformers.AutoTokenizer.from_pretrained(MODEL_DIR)


@pytest.mark.parametrize("text", [
    "The quick brown fox jumps over the lazy dog.",                 # English
    "def add(a, b):\n    return a + b  # code, punctuation",       # code
    "東京は日本の首都です。 Привет мир مرحبا",                         # multilingual
    "🚀🔥 naïve café ✓",                                             # emoji / combining
])
async def test_prompt_tokens_are_exact_tokenizer_ids(backend, tok, text):
    r = await backend.generate(text, 4, threading.Event())
    ids = tok(text, add_special_tokens=True)["input_ids"]
    assert r.prompt_tokens == len(ids)                 # billed == processed, special tokens included
    # Special-token treatment is explicit, but tokenizers differ: Llama-style ones prepend BOS,
    # Qwen2 has no BOS (bos_token_id is None) and adds nothing. Check whichever applies.
    if tok.bos_token_id is not None:
        assert ids[0] == tok.bos_token_id
    else:
        assert ids == tok(text, add_special_tokens=False)["input_ids"]
    assert backend.count(text) == len(ids)
    assert r.prompt_tokens != len(text.split())        # V1 used whitespace word counts


async def test_completion_tokens_are_generated_ids_and_respect_max(backend):
    r = await backend.generate("hello world", 7, threading.Event())
    assert 1 <= r.completion_tokens <= 7 and r.ttft_ms is not None


async def test_early_eos_bills_actual_output(backend):
    stop = threading.Event()
    first = await backend.generate("Answer with only the answer.", 12, stop)
    assert first.completion_tokens == 12 and first.finish_reason == "length"
    # make the 3rd greedily generated token the EOS id: generation must stop there
    ids = backend._tok("Answer with only the answer.", return_tensors="pt")
    out = backend._model.generate(**ids, max_new_tokens=12, do_sample=False, eos_token_id=None,
                                  pad_token_id=backend._tok.pad_token_id)
    third = out[0][ids["input_ids"].shape[1] + 2].item()
    old = backend.eos_id
    backend.eos_id = third
    try:
        r = await backend.generate("Answer with only the answer.", 12, stop)
    finally:
        backend.eos_id = old
    assert r.finish_reason == "stop"
    assert r.completion_tokens <= 3                     # bills 3 (or fewer), not max_tokens=12


async def test_cancellation_stops_generation(backend):
    stop = threading.Event()
    stop.set()
    r = await backend.generate("hello world", 200, stop)
    assert r.finish_reason == "cancelled" and r.completion_tokens <= 2


async def test_context_overflow_rejected_not_truncated(backend):
    from app.workers.backends import BackendError
    with pytest.raises(BackendError):
        await backend.generate("word " * 1100, 10, threading.Event())


async def test_mid_generation_cancel_from_another_thread(backend):
    stop = threading.Event()
    threading.Timer(0.05, stop.set).start()
    t0 = time.perf_counter()
    r = await backend.generate("The quick brown fox", 1000, stop)
    assert r.finish_reason == "cancelled" and r.completion_tokens < 1000
    assert time.perf_counter() - t0 < 5


# ── end-to-end: API -> model server (REAL mode) -> ledger ────────────────────────
@pytest.fixture(scope="module")
def real_servers():
    env = dict(os.environ, BACKEND_MODE="real", SMALL_MODEL_ID=MODEL_DIR, LARGE_MODEL_ID=MODEL_DIR,
               SMALL_CONTEXT_TOKENS="1024", LARGE_CONTEXT_TOKENS="1024")
    ports = {"small": 8293, "large": 8294}
    procs = [subprocess.Popen([sys.executable, "-m", "app.model_server", "--model", m, "--port", str(p)],
                              cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
             for m, p in ports.items()]
    for p in ports.values():
        for _ in range(300):
            try:
                if httpx.get(f"http://127.0.0.1:{p}/health", timeout=0.5).json().get("loaded"):
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.1)
    yield {m: f"http://127.0.0.1:{p}" for m, p in ports.items()}
    for pr in procs:
        pr.terminate()
        pr.wait(20)


async def test_real_mode_end_to_end_billing_uses_token_ids(real_servers, monkeypatch, tok):
    from app.config import BackendMode, settings
    from app.main import app
    from tests.conftest import ADMIN
    for k, v in {"backend_mode": BackendMode.REAL, "small_model_id": MODEL_DIR, "large_model_id": MODEL_DIR,
                 "small_context_tokens": 1024, "large_context_tokens": 1024,
                 "model_server_small_url": real_servers["small"],
                 "model_server_large_url": real_servers["large"]}.items():
        monkeypatch.setattr(settings, k, v)
    prompt = "東京 is the capital of Japan 🚀"
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            key = (await c.post("/admin/tenants", headers=ADMIN, json={"name": "r", "sla_tier": "batch"})).json()["api_key"]
            r = await infer(c, key, prompt, 16)
            assert r.status_code == 200, r.text
            d = r.json()
    assert d["backend_mode"] == "real"
    assert d["prompt_tokens"] == len(tok(prompt)["input_ids"])
    expected = -(-(d["prompt_tokens"] + d["completion_tokens"]) * settings.small_price_micros_per_1k // 1000)
    assert d["charge_micros"] == expected
    assert await scalar("SELECT charge_micros FROM request_ledger") == expected
    s = httpx.get(f"{real_servers['small']}/stats").json()
    assert s["loads"] == 1
    assert (await recon())["ok"]


@pytest.mark.parametrize("policy", ["token", "none"])
async def test_realtime_preempts_running_standard_generation(policy):
    """The M3 finding, reproduced with real HF generate(): a realtime request arriving while a
    long standard generation holds the device. 'token' must hand over at a decode step;
    'none' (old behaviour) makes realtime wait for the whole standard request."""
    from app.workers.backends import RealBackend
    b = RealBackend("small", MODEL_DIR, context_tokens=4096, max_concurrency=2, preempt_policy=policy)
    std_task = asyncio.create_task(b.generate("The quick brown fox", 1500, threading.Event(), {"tier": "standard"}))
    while not b.gate._held:
        await asyncio.sleep(0.001)
    await asyncio.sleep(0.05)                            # standard is mid-decode
    t0 = time.perf_counter()
    rt = await b.generate("hello world", 4, threading.Event(), {"tier": "realtime"})
    rt_ms = (time.perf_counter() - t0) * 1000
    rt_done_while_std_running = not std_task.done()
    std = await std_task
    t_std_total = std.ttft_ms  # just to touch it; may be None only if no token generated
    assert rt.completion_tokens >= 1 and t_std_total is not None
    if policy == "token":
        assert rt_done_while_std_running, "realtime should finish while standard is paused"
        assert std.yields >= 1 and b.gate.yields >= 1
        assert std.finish_reason in ("length", "stop")   # standard still completes normally
    else:
        assert not rt_done_while_std_running and b.gate.yields == 0
        assert rt.gpu_wait_ms > 0.5 * rt_ms              # most of realtime's latency was waiting
