from tests.conftest import ADMIN, infer


async def test_validation_matrix(client, make_tenant):
    _, key = await make_tenant(max_tokens_per_request=64)
    h = {"X-API-Key": key, "content-type": "application/json"}
    cases = {
        "empty": ({"prompt": ""}, 422),
        "whitespace": ({"prompt": "   "}, 422),
        "negative": ({"prompt": "x", "max_tokens": -1}, 422),
        "zero": ({"prompt": "x", "max_tokens": 0}, 422),
        "over_tenant_limit": ({"prompt": "x", "max_tokens": 65}, 422),
        "wrong_type": ({"prompt": 123}, 422),
        "unknown_field": ({"prompt": "x", "temperature": 9}, 422),
    }
    for name, (body, code) in cases.items():
        r = await client.post("/v2/inference", json=body, headers=h)
        assert r.status_code == code, (name, r.status_code, r.text)
    r = await client.post("/v2/inference", content=b'{"prompt": "x"', headers=h)
    assert r.status_code == 422


async def test_body_size_limit(client, make_tenant):
    _, key = await make_tenant()
    r = await client.post("/v2/inference", content=b'{"prompt":"' + b"a" * 70_000 + b'"}',
                          headers={"X-API-Key": key, "content-type": "application/json"})
    assert r.status_code == 413


async def test_large_unicode_prompt_ok(client, make_tenant):
    _, key = await make_tenant()
    r = await infer(client, key, "東京🚀ñ " * 500, 8)
    assert r.status_code == 200, r.text


async def test_context_limit_rejected_not_truncated(client, make_tenant, monkeypatch):
    from app import runtime
    _, key = await make_tenant()
    monkeypatch.setitem(runtime.get().context_tokens, "small", 50)
    monkeypatch.setitem(runtime.get().context_tokens, "large", 50)
    r = await infer(client, key, "word " * 60, 8)
    assert r.status_code == 422 and r.json()["detail"]["error"] == "context_length_exceeded"


async def test_invalid_tenant_configuration(client):
    bad = [{"name": "x", "monthly_budget_usd": "NaN"}, {"name": "x", "monthly_budget_usd": "-5"},
           {"name": "x", "requests_per_minute": 0}, {"name": "", "sla_tier": "standard"},
           {"name": "x", "sla_tier": "platinum"}, {"name": "x", "max_tokens_per_request": -1}]
    for b in bad:
        assert (await client.post("/admin/tenants", json=b, headers=ADMIN)).status_code == 422, b
