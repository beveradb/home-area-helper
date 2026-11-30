from dataclasses import replace

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from fakes import Blocked, FakeAdapter, box, make_deps
from hah_listings import app as app_module
from hah_listings.app import build_adapters, check_startup, create_app
from hah_listings.config import RegionConfig, Settings
from hah_listings.session import SITEVERIFY_URL

DEV = dict(dev=True, session_key="test-signing-key")
ONE = box(-79.95, 32.75, -79.90, 32.80)
NINE = box(-80.00, 32.70, -79.85, 32.85)
BODY = {"region": "us-sc", "channel": "buy", "polygon": ONE}
IP = {"CF-Connecting-IP": "203.0.113.7"}


def make(adapters=None, **overrides):
    deps = make_deps(adapters, **{**DEV, **overrides})
    return TestClient(create_app(deps=deps), headers=IP), deps


def session(client, token="turnstile-1", **headers):
    r = client.post("/v1/session", json={"turnstileToken": token}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def auth(client, **kw):
    return {"Authorization": f"Bearer {session(client, **kw)['token']}"}


def test_listings_requires_session():
    client, deps = make()
    for headers in ({}, {"Authorization": "Bearer nonsense"}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer "}):
        r = client.post("/v1/listings", json=BODY, headers=headers)
        assert r.status_code == 401 and r.json() == {"error": "session"}
    # Nothing at all is done without a session: not even a malformed or oversized body is looked at.
    assert client.post("/v1/listings", content=b"x" * 100_000).status_code == 401
    assert deps.adapters["redfin"].calls == []
    assert deps.store.log_lines() == []


def test_session_then_listings():
    client, deps = make()
    s = session(client)
    assert s["lookupsLeft"] == 30 and s["expiresAt"] == int(deps.clock()) + 1800
    r = client.post("/v1/listings", json=BODY, headers={"Authorization": f"Bearer {s['token']}"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"source", "fetchedAt", "cached", "partial", "truncated", "fields", "attribution", "listings"}
    assert body["source"] == "redfin" and body["cached"] is False
    assert body["fields"] == ["price", "currency", "beds", "type"]
    home = body["listings"][0]
    assert set(home) == {"id", "lat", "lon", "url", "source", "price", "currency", "beds", "type"}  # no nulls
    assert "ip=203.0.113.7" in deps.store.log_lines()[0]


def test_token_bound_to_ip():
    client, deps = make()
    headers = auth(client)
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    replay = client.post("/v1/listings", json=BODY, headers={**headers, "CF-Connecting-IP": "198.51.100.9"})
    assert replay.status_code == 401 and replay.json() == {"error": "session"}
    other_browser = client.post("/v1/listings", json=BODY, headers={**headers, "User-Agent": "curl/8.0"})
    assert other_browser.status_code == 401
    assert len(deps.adapters["redfin"].calls) == 1


def test_token_expires():
    client, deps = make()
    headers = auth(client)
    deps.clock.now += 1799
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    deps.clock.now += 2
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 401


def test_turnstile_token_single_use():
    client, _ = make()
    session(client, "once")
    again = client.post("/v1/session", json={"turnstileToken": "once"})
    assert again.status_code == 401 and again.json() == {"error": "turnstile"}
    session(client, "twice")


def test_session_rejects_bad_requests():
    client, _ = make()
    assert client.post("/v1/session", json={}).status_code == 400
    assert client.post("/v1/session", json={"turnstileToken": ""}).status_code == 400
    assert client.post("/v1/session", json={"turnstileToken": 5}).status_code == 400
    assert client.post("/v1/session", content=b"not json").status_code == 400
    assert client.post("/v1/session", json={"turnstileToken": "x" * 70_000}).status_code == 413


@respx.mock
def test_session_uses_turnstile_when_a_secret_is_set():
    route = respx.post(SITEVERIFY_URL).respond(200, json={"success": False})
    deps = make_deps(session_key="k", turnstile_secret="ts-secret")
    client = TestClient(create_app(deps=deps), headers=IP)
    r = client.post("/v1/session", json={"turnstileToken": "bad"})
    assert r.status_code == 401 and r.json() == {"error": "turnstile"}
    respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "homearea.info"})
    assert client.post("/v1/session", json={"turnstileToken": "good"}).status_code == 200
    assert "remoteip=203.0.113.7" in route.calls.last.request.content.decode()


def test_cors_allows_only_configured_origins():
    client, _ = make()
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}
    for origin in ("https://homearea.info", "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173"):
        r = client.options("/v1/listings", headers={"Origin": origin, **preflight})
        assert r.status_code == 200 and r.headers["access-control-allow-origin"] == origin
    for origin in ("https://evil.example", "https://homearea.info.evil.example", "http://homearea.info"):
        r = client.options("/v1/listings", headers={"Origin": origin, **preflight})
        assert "access-control-allow-origin" not in r.headers
        r = client.get("/healthz", headers={"Origin": origin})
        assert "access-control-allow-origin" not in r.headers
    # Error answers carry the header too, so the app can read them.
    r = client.post("/v1/listings", json=BODY, headers={"Origin": "https://homearea.info"})
    assert r.status_code == 401 and r.headers["access-control-allow-origin"] == "https://homearea.info"


def test_region_without_adapters_404():
    client, _ = make()
    r = client.post("/v1/listings", json={**BODY, "region": "gb"}, headers=auth(client))
    assert r.status_code == 404 and r.json() == {"error": "unknown_region"}
    empty, _ = make(adapters=[])
    r = empty.post("/v1/listings", json=BODY, headers=auth(empty))
    assert r.status_code == 404 and r.json() == {"error": "unknown_region"}


def test_body_too_large_413():
    client, deps = make()
    headers = auth(client)
    ring = [[-79.95 + i * 1e-6, 32.75] for i in range(4000)]
    big = {**BODY, "polygon": {"type": "Polygon", "coordinates": [ring]}}
    r = client.post("/v1/listings", json=big, headers=headers)
    assert r.status_code == 413 and r.json() == {"error": "too_large"}

    def chunks():  # no Content-Length to go by: the limit is enforced while reading
        for _ in range(70):
            yield b"x" * 1024

    assert client.post("/v1/listings", content=chunks(), headers=headers).status_code == 413
    assert deps.adapters["redfin"].calls == []


def test_bad_requests_400():
    client, _ = make()
    headers = auth(client)
    assert client.post("/v1/listings", content=b"{", headers=headers).json() == {"error": "bad_request"}
    assert client.post("/v1/listings", json={**BODY, "channel": "lease"}, headers=headers).status_code == 400
    r = client.post("/v1/listings", json={**BODY, "polygon": box(-0.2, 51.4, -0.1, 51.5)}, headers=headers)
    assert r.status_code == 400 and r.json() == {"error": "outside_region"}
    r = client.post("/v1/listings", json={**BODY, "polygon": box(-81.0, 32.5, -80.0, 33.5)}, headers=headers)
    assert r.status_code == 400 and r.json() == {"error": "too_wide"}
    r = client.post("/v1/listings", json={**BODY, "polygon": {"type": "Point"}}, headers=headers)
    assert r.status_code == 400 and r.json() == {"error": "invalid"}


def test_quota_429_and_unavailable_503():
    client, deps = make(session_quota=1)
    headers = auth(client)
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    r = client.post("/v1/listings", json={**BODY, "polygon": box(-81.0, 33.0, -80.95, 33.05)}, headers=headers)
    assert r.status_code == 429 and r.json() == {"error": "quota", "retryAfter": 1800}
    assert r.headers["retry-after"] == "1800"

    down, deps = make()
    deps.adapters["redfin"].fail = Blocked("challenge page")
    r = down.post("/v1/listings", json=BODY, headers=auth(down))
    assert r.status_code == 503 and r.json() == {"error": "unavailable", "retryAfter": 3601}


def test_partial_flag_reaches_the_client():
    client, _ = make()
    headers = auth(client)
    first = client.post("/v1/listings", json={**BODY, "polygon": NINE}, headers=headers).json()
    assert first["partial"] is True and len(first["listings"]) == 4


def test_healthz_shape():
    redfin, realtor, rentcast = FakeAdapter("redfin"), FakeAdapter("realtor"), FakeAdapter("rentcast")
    client, deps = make([redfin, realtor, rentcast], budget_realtor=1)
    assert client.get("/healthz").json() == {"ok": True, "sources": {"redfin": "ok", "realtor": "ok", "rentcast": "ok"}}
    deps.limits.record_block("redfin")
    deps.limits.spend("realtor")
    assert client.get("/healthz").json() == {"ok": True, "sources": {"redfin": "open", "realtor": "budget", "rentcast": "ok"}}
    deps.limits.record_block("rentcast")
    assert client.get("/healthz").json()["ok"] is False
    assert redfin.calls == realtor.calls == rentcast.calls == []  # health makes no upstream calls
    assert make(adapters=[])[0].get("/healthz").json() == {"ok": False, "sources": {}}


def test_socket_peer_is_the_ip_without_cloudflare():
    deps = make_deps(**DEV)
    client = TestClient(create_app(deps=deps))
    headers = auth(client)
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    assert "ip=testclient" in deps.store.log_lines()[0]


def test_refuses_to_start_without_secrets():
    with pytest.raises(RuntimeError, match="TURNSTILE_SECRET"):
        check_startup(Settings())
    with pytest.raises(RuntimeError, match="SESSION_KEY"):
        check_startup(replace(Settings(), turnstile_secret="x"))
    ready = replace(Settings(), turnstile_secret="x", session_key="y")
    assert check_startup(ready) is ready
    dev = check_startup(replace(Settings(), dev=True))
    assert dev.session_key and len(dev.session_key) == 64  # a random key for this run
    with pytest.raises(RuntimeError):
        create_app(Settings())


async def test_build_adapters_skips_modules_that_do_not_exist_yet():
    async with httpx.AsyncClient() as client:
        adapters = build_adapters(client, Settings())
        assert list(adapters) == ["redfin"]  # realtor and rentcast are not built yet
        regions = {"x": RegionConfig("x", (0, 0, 1, 1), ["nosuch", "redfin", "redfin"], None, "USD")}
        assert list(build_adapters(client, Settings(), regions)) == ["redfin"]


def test_real_wiring_and_module_level_app(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_LISTINGS_DEV", "1")
    monkeypatch.setenv("HAH_LISTINGS_DB", str(tmp_path / "listings.sqlite"))
    monkeypatch.delitem(app_module.__dict__, "app", raising=False)
    app = app_module.app
    assert app_module.app is app
    deps = app.state.deps
    assert list(deps.adapters) == ["redfin"] and deps.settings.db.endswith("listings.sqlite")
    with TestClient(app) as client:  # runs startup and shutdown
        assert client.get("/healthz").json() == {"ok": True, "sources": {"redfin": "ok"}}
        token = client.post("/v1/session", json={"turnstileToken": "dev"}).json()["token"]
        r = client.post("/v1/listings", json={**BODY, "region": "gb"}, headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 404
    assert (tmp_path / "listings.sqlite").exists()
    monkeypatch.delitem(app_module.__dict__, "app", raising=False)
    with pytest.raises(AttributeError):
        app_module.nothing_here


def test_module_level_app_refuses_without_secret(monkeypatch):
    monkeypatch.delitem(app_module.__dict__, "app", raising=False)
    with pytest.raises(RuntimeError, match="TURNSTILE_SECRET"):
        app_module.app


@respx.mock
def test_alerts_go_to_ntfy_from_the_real_wiring(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_LISTINGS_DEV", "1")
    monkeypatch.setenv("HAH_LISTINGS_DB", str(tmp_path / "l.sqlite"))
    monkeypatch.setenv("HAH_LISTINGS_PACE_S", "0")
    monkeypatch.setenv("HAH_LISTINGS_PACE_JITTER_S", "0")
    monkeypatch.setenv("NTFY_TOKEN", "test-token")
    ntfy = respx.post("https://notify.beveradb.com/homelab-andrew").respond(200)
    redfin = respx.get("https://www.redfin.com/stingray/api/gis").respond(
        200, text="<html>Are you a human?</html>", headers={"content-type": "text/html"}
    )
    client = TestClient(create_app(), headers=IP)
    r = client.post("/v1/listings", json=BODY, headers=auth(client))
    assert r.status_code == 503 and redfin.call_count == 1
    assert [c.request.headers["title"] for c in ntfy.calls] == [
        "[homearea-listings] Source blocked", "[homearea-listings] Every source down",
    ]
    assert client.get("/healthz").json() == {"ok": False, "sources": {"redfin": "open"}}
