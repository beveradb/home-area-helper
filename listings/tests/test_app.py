import asyncio
import base64
import json
import logging
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from fakes import T0, Blocked, FakeAdapter, box, make_deps
from hah_listings import app as app_module
from hah_listings.app import build_adapters, check_startup, create_app, ip_key
from conftest import fixture_text
from hah_listings.config import REGIONS, RegionConfig, Settings
from hah_listings.session import SITEVERIFY_URL

DEV = dict(dev=True, session_key="test-signing-key")
ONE = box(-79.95, 32.75, -79.90, 32.80)
NINE = box(-80.00, 32.70, -79.85, 32.85)
BODY = {"region": "us-sc", "channel": "buy", "polygon": ONE}
IP = {"CF-Connecting-IP": "203.0.113.7"}


def health(r):
    """/healthz's state: whether it's up and each source (what's running is tested on its own)."""
    body = r.json()
    return {"ok": body["ok"], "sources": body["sources"]}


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
    assert set(body) == {
        "source", "fetchedAt", "cached", "partial", "incomplete", "truncated", "fields", "attribution", "listings", "lookupsLeft",
    }
    assert body["partial"] is False and body["incomplete"] is False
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
    assert first["partial"] is True and first["incomplete"] is True and len(first["listings"]) == 4


def test_healthz_shape():
    redfin, realtor, rentcast = FakeAdapter("redfin"), FakeAdapter("realtor"), FakeAdapter("rentcast")
    client, deps = make([redfin, realtor, rentcast], budget_realtor=1)
    assert health(client.get("/healthz")) == {"ok": True, "sources": {"redfin": "ok", "realtor": "ok", "rentcast": "ok"}}
    deps.limits.record_block("redfin")
    deps.limits.spend("realtor")
    assert health(client.get("/healthz")) == {"ok": True, "sources": {"redfin": "open", "realtor": "budget", "rentcast": "ok"}}
    deps.limits.record_block("rentcast")
    assert client.get("/healthz").json()["ok"] is False
    assert redfin.calls == realtor.calls == rentcast.calls == []  # health makes no upstream calls
    assert health(make(adapters=[])[0].get("/healthz")) == {"ok": False, "sources": {}}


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


async def test_build_adapters_builds_what_exists_and_is_enabled_in_the_regions_order():
    async with httpx.AsyncClient() as client:
        assert REGIONS["us-sc"].adapters == ["redfin", "realtor", "rentcast"]
        # RentCast declines without its key: it is not built, so /healthz does not list it.
        assert list(build_adapters(client, Settings())) == ["redfin", "realtor", "funda", "homesnz", "viewau", "oikotie", "homeq", "bienici", "sreality",
                                                                 "daft", "propertypal", "boligsiden", "boligportal", "fotocasa", "immoscout", "casasapo", "centaline", "flatfox", "city24", "inmuebles24", "casasyterrenos", "willhaben", "goplaceit", "portalinmobiliario", "otodom", "subito", "ninetynine", "quintoandar", "zapimoveis"]
        with_key = build_adapters(client, replace(Settings(), rentcast_key="rc-key"))
        assert list(with_key) == ["redfin", "realtor", "rentcast", "funda", "homesnz", "viewau", "oikotie", "homeq", "bienici", "sreality",
                                                                 "daft", "propertypal", "boligsiden", "boligportal", "fotocasa", "immoscout", "casasapo", "centaline", "flatfox", "city24", "inmuebles24", "casasyterrenos", "willhaben", "goplaceit", "portalinmobiliario", "otodom", "subito", "ninetynine", "quintoandar", "zapimoveis"]
        assert [a.name for a in with_key.values()] == ["redfin", "realtor", "rentcast", "funda", "homesnz", "viewau", "oikotie", "homeq", "bienici", "sreality",
                                                                 "daft", "propertypal", "boligsiden", "boligportal", "fotocasa", "immoscout", "casasapo", "centaline", "flatfox", "city24", "inmuebles24", "casasyterrenos", "willhaben", "goplaceit", "portalinmobiliario", "otodom", "subito", "ninetynine", "quintoandar", "zapimoveis"]
        # A module that does not exist is skipped; a name listed twice is built once.
        regions = {"x": RegionConfig("x", (0, 0, 1, 1), ["nosuch", "rentcast", "redfin", "redfin"], None, "USD")}
        assert list(build_adapters(client, Settings(), regions)) == ["redfin"]
        assert list(build_adapters(client, replace(Settings(), rentcast_key="rc-key"), regions)) == ["rentcast", "redfin"]


def test_real_wiring_and_module_level_app(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_LISTINGS_DEV", "1")
    monkeypatch.setenv("HAH_LISTINGS_DB", str(tmp_path / "listings.sqlite"))
    monkeypatch.delitem(app_module.__dict__, "app", raising=False)
    app = app_module.app
    assert app_module.app is app
    deps = app.state.deps
    assert list(deps.adapters) == ["redfin", "realtor", "funda", "homesnz", "viewau", "oikotie", "homeq", "bienici", "sreality", "daft", "propertypal",
                                  "boligsiden", "boligportal", "fotocasa", "immoscout", "casasapo", "centaline", "flatfox", "city24", "inmuebles24", "casasyterrenos", "willhaben", "goplaceit", "portalinmobiliario", "otodom", "subito", "ninetynine", "quintoandar", "zapimoveis"] and deps.settings.db.endswith("listings.sqlite")
    with TestClient(app) as client:  # runs startup and shutdown
        assert health(client.get("/healthz")) == {"ok": True, "sources": {"redfin": "ok", "realtor": "ok", "funda": "ok", "homesnz": "ok", "viewau": "ok", "oikotie": "ok", "homeq": "ok", "bienici": "ok", "sreality": "ok", "daft": "ok",
                                                                  "propertypal": "ok", "boligsiden": "ok", "boligportal": "ok", "fotocasa": "ok", "immoscout": "ok", "centaline": "ok", "casasapo": "ok", "flatfox": "ok", "city24": "ok", "inmuebles24": "ok", "casasyterrenos": "ok", "willhaben": "ok", "goplaceit": "ok", "portalinmobiliario": "ok", "otodom": "ok", "subito": "ok", "ninetynine": "ok", "quintoandar": "ok", "zapimoveis": "ok"}}
        # Funda's transports share the service's breakers: one resting isn't listed as usable
        assert client.get("/healthz").json()["transports"] == {
            "funda": ["direct"], "daft": ["direct"], "propertypal": ["direct"], "boligsiden": ["direct"], "boligportal": ["direct"], "fotocasa": ["direct"], "immoscout": ["direct"], "centaline": ["direct"], "casasapo": ["direct"], "flatfox": ["direct"], "city24": ["direct"], "inmuebles24": [], "casasyterrenos": ["direct"], "willhaben": ["direct"], "goplaceit": ["direct"], "portalinmobiliario": [], "otodom": ["direct"], "subito": ["direct"], "ninetynine": ["direct"], "quintoandar": ["direct"], "zapimoveis": []}
        assert deps.adapters["funda"].chain.limits is deps.limits
        deps.limits.record_block("funda@direct")
        assert client.get("/healthz").json()["transports"]["funda"] == []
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
    monkeypatch.setenv("RENTCAST_KEY", "rc-wiring-key")
    realtor = respx.post("https://www.realtor.com/frontdoor/graphql").respond(403, text="denied")
    rentcast = respx.get("https://api.rentcast.io/v1/listings/sale").respond(429, text="slow down")
    client = TestClient(create_app(), headers=IP)
    assert health(client.get("/healthz")) == {"ok": True, "sources": {"redfin": "ok", "realtor": "ok", "rentcast": "ok", "funda": "ok", "homesnz": "ok", "viewau": "ok", "oikotie": "ok", "homeq": "ok", "bienici": "ok", "sreality": "ok", "daft": "ok",
                                                                  "propertypal": "ok", "boligsiden": "ok", "boligportal": "ok", "fotocasa": "ok", "immoscout": "ok", "centaline": "ok", "casasapo": "ok", "flatfox": "ok", "city24": "ok", "inmuebles24": "ok", "casasyterrenos": "ok", "willhaben": "ok", "goplaceit": "ok", "portalinmobiliario": "ok", "otodom": "ok", "subito": "ok", "ninetynine": "ok", "quintoandar": "ok", "zapimoveis": "ok"}}
    r = client.post("/v1/listings", json=BODY, headers=auth(client))
    # Each source in the region's order, once, and no further.
    assert r.status_code == 503 and (redfin.call_count, realtor.call_count, rentcast.call_count) == (1, 1, 1)
    assert rentcast.calls.last.request.headers["x-api-key"] == "rc-wiring-key"
    assert [c.request.headers["title"] for c in ntfy.calls] == ["[homearea-listings] Source blocked"] * 3 + [
        "[homearea-listings] Every source down",
    ]
    assert all("rc-wiring-key" not in c.request.content.decode() for c in ntfy.calls)
    # every US source is paused; Funda (the Netherlands) is still there, so the service is still of use
    assert health(client.get("/healthz")) == {
        "ok": True, "sources": {"redfin": "open", "realtor": "open", "rentcast": "open", "funda": "ok", "homesnz": "ok", "viewau": "ok", "oikotie": "ok", "homeq": "ok", "bienici": "ok", "sreality": "ok",
                   "daft": "ok", "propertypal": "ok", "boligsiden": "ok", "boligportal": "ok", "fotocasa": "ok", "immoscout": "ok", "centaline": "ok", "casasapo": "ok", "flatfox": "ok", "city24": "ok", "inmuebles24": "ok", "casasyterrenos": "ok", "willhaben": "ok", "goplaceit": "ok", "portalinmobiliario": "ok", "otodom": "ok", "subito": "ok", "ninetynine": "ok", "quintoandar": "ok", "zapimoveis": "ok"},
    }


@respx.mock
def test_real_wiring_falls_through_to_the_next_source(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_LISTINGS_DEV", "1")
    monkeypatch.setenv("HAH_LISTINGS_DB", str(tmp_path / "l.sqlite"))
    monkeypatch.setenv("HAH_LISTINGS_PACE_S", "0")
    monkeypatch.setenv("HAH_LISTINGS_PACE_JITTER_S", "0")
    respx.get("https://www.redfin.com/stingray/api/gis").respond(429, text="slow down")
    realtor = respx.post("https://www.realtor.com/frontdoor/graphql").respond(200, text=fixture_text("realtor_sale.json"))
    client = TestClient(create_app(), headers=IP)
    cell = box(-79.95, 32.75, -79.90, 32.80)
    r = client.post("/v1/listings", json={**BODY, "polygon": cell}, headers=auth(client))
    body = r.json()
    assert r.status_code == 200 and body["source"] == "realtor" and realtor.call_count == 1
    assert body["attribution"] == {"text": "Listings via Realtor.com", "url": "https://www.realtor.com"}
    assert len(body["listings"]) == 5 and all(h["id"].startswith("realtor:") for h in body["listings"])
    assert "photo" in body["fields"] and "remarks" in body["fields"]
    assert health(client.get("/healthz")) == {"ok": True, "sources": {"redfin": "open", "realtor": "ok", "funda": "ok", "homesnz": "ok", "viewau": "ok", "oikotie": "ok", "homeq": "ok", "bienici": "ok", "sreality": "ok", "daft": "ok",
                                                                  "propertypal": "ok", "boligsiden": "ok", "boligportal": "ok", "fotocasa": "ok", "immoscout": "ok", "centaline": "ok", "casasapo": "ok", "flatfox": "ok", "city24": "ok", "inmuebles24": "ok", "casasyterrenos": "ok", "willhaben": "ok", "goplaceit": "ok", "portalinmobiliario": "ok", "otodom": "ok", "subito": "ok", "ninetynine": "ok", "quintoandar": "ok", "zapimoveis": "ok"}}


# Rate limits and load


def test_listings_rate_limit_per_session():
    client, deps = make(listings_rate_per_min=2)
    headers = auth(client)
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    # Checked before the body is read: even an oversized one gets the rate answer.
    r = client.post("/v1/listings", content=b"x" * 100_000, headers=headers)
    assert r.status_code == 429 and r.json() == {"error": "rate", "retryAfter": 60}
    assert r.headers["retry-after"] == "60"
    other = auth(client, token="turnstile-2")  # another session from the same address still has its own allowance
    assert client.post("/v1/listings", json=BODY, headers=other).status_code == 200
    deps.clock.now += 61
    assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    assert len(deps.adapters["redfin"].calls) == 1


def test_listings_rate_limit_per_ip_spans_sessions():
    client, deps = make(listings_ip_rate_per_min=3)
    first, second = auth(client, token="t1"), auth(client, token="t2")
    for headers in (first, second, first):
        assert client.post("/v1/listings", json=BODY, headers=headers).status_code == 200
    r = client.post("/v1/listings", json=BODY, headers=second)
    assert r.status_code == 429 and r.json() == {"error": "rate", "retryAfter": 60}
    # A request without a valid session does not use up the allowance and is told nothing about it.
    assert client.post("/v1/listings", json=BODY).status_code == 401


def test_session_rate_limit_per_ip_comes_before_any_work():
    client, deps = make(session_rate_per_10min=3)
    session(client, "a")
    assert client.post("/v1/session", content=b"not json").status_code == 400  # counts as well
    session(client, "b")
    r = client.post("/v1/session", json={"turnstileToken": "c"})
    assert r.status_code == 429 and r.json() == {"error": "rate", "retryAfter": 600}
    assert client.post("/v1/session", content=b"x" * 100_000).status_code == 429  # body not read
    assert deps.store.has_token(__import__("hashlib").sha256(b"c").hexdigest()) is False
    elsewhere = client.post("/v1/session", json={"turnstileToken": "c"}, headers={"CF-Connecting-IP": "198.51.100.9"})
    assert elsewhere.status_code == 200
    deps.clock.now += 601
    session(client, "d")


def asgi_client(deps):
    transport = httpx.ASGITransport(app=create_app(deps=deps))
    return httpx.AsyncClient(transport=transport, base_url="http://listings.test", headers=IP)


async def test_concurrent_lookups_are_capped_and_the_excess_gets_busy():
    deps = make_deps(**DEV, max_concurrent_lookups=1, lookup_queue_s=0.02)
    deps.adapters["redfin"].delay = 0.2
    async with asgi_client(deps) as client:
        token = (await client.post("/v1/session", json={"turnstileToken": "t"})).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        other = {**BODY, "polygon": box(-81.0, 33.0, -80.95, 33.05)}
        a, b = await asyncio.gather(
            client.post("/v1/listings", json=BODY, headers=headers),
            client.post("/v1/listings", json=other, headers=headers),
        )
        assert sorted([a.status_code, b.status_code]) == [200, 503]
        busy = a if a.status_code == 503 else b
        assert busy.json() == {"error": "busy", "retryAfter": 5} and busy.headers["retry-after"] == "5"
        assert len(deps.adapters["redfin"].calls) == 1
        again = await client.post("/v1/listings", json=other, headers=headers)  # the slot was given back
        assert again.status_code == 200


async def test_excess_lookup_waits_for_a_slot_when_one_frees_in_time():
    deps = make_deps(**DEV, max_concurrent_lookups=1, lookup_queue_s=5)
    deps.adapters["redfin"].delay = 0.05
    async with asgi_client(deps) as client:
        token = (await client.post("/v1/session", json={"turnstileToken": "t"})).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        other = {**BODY, "polygon": box(-81.0, 33.0, -80.95, 33.05)}
        a, b = await asyncio.gather(
            client.post("/v1/listings", json=BODY, headers=headers),
            client.post("/v1/listings", json=other, headers=headers),
        )
        assert (a.status_code, b.status_code) == (200, 200)


def test_cache_hits_leave_no_log_row():
    client, deps = make()
    headers = auth(client)
    assert client.post("/v1/listings", json=BODY, headers=headers).json()["cached"] is False
    assert client.post("/v1/listings", json=BODY, headers=headers).json()["cached"] is True
    assert len(deps.store.log_lines()) == 1


# Client address


def strict(**overrides):
    """As deployed: not development mode, a Turnstile secret set."""
    deps = make_deps(session_key="k", turnstile_secret="ts-secret", turnstile_hostnames=("homearea.info",), **overrides)
    return TestClient(create_app(deps=deps)), deps


@respx.mock
def test_no_client_ip_is_refused_outside_dev():
    verify = respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "homearea.info"})
    client, deps = strict()
    r = client.post("/v1/session", json={"turnstileToken": "t"})
    assert r.status_code == 400 and r.json() == {"error": "no_client_ip"}
    assert verify.call_count == 0
    token = client.post("/v1/session", json={"turnstileToken": "t"}, headers=IP).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    r = client.post("/v1/listings", json=BODY, headers=headers)
    assert r.status_code == 400 and r.json() == {"error": "no_client_ip"}
    for junk in ("not-an-ip", "203.0.113.7, 10.0.0.1", " "):
        r = client.post("/v1/listings", json=BODY, headers={**headers, "CF-Connecting-IP": junk})
        assert r.status_code == 400 and r.json() == {"error": "no_client_ip"}
    assert client.post("/v1/listings", json=BODY, headers={**headers, **IP}).status_code == 200
    assert client.get("/healthz").status_code == 200  # health stays open


def test_ip_key_collapses_ipv6_to_its_64():
    assert ip_key("203.0.113.7") == "203.0.113.7"
    assert ip_key("2001:db8:1:2:3:4:5:6") == "2001:db8:1:2::/64"
    assert ip_key("2001:db8:1:2::1") == ip_key("2001:DB8:1:2:ffff:ffff:ffff:ffff") == "2001:db8:1:2::/64"
    assert ip_key("2001:db8:1:3::1") != ip_key("2001:db8:1:2::1")
    assert ip_key("::ffff:203.0.113.7") == "203.0.113.7"
    assert ip_key("testclient") == "testclient"


@respx.mock
def test_ipv6_clients_are_keyed_by_their_64():
    verify = respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "homearea.info"})
    client, deps = strict(session_rate_per_10min=2)
    home = {"CF-Connecting-IP": "2001:db8:1:2::1"}
    token = client.post("/v1/session", json={"turnstileToken": "t1"}, headers=home).json()["token"]
    assert "remoteip=2001%3Adb8%3A1%3A2%3A%3A1" in verify.calls.last.request.content.decode()  # the real address
    headers = {"Authorization": f"Bearer {token}"}
    same_network = {"CF-Connecting-IP": "2001:db8:1:2:aaaa:bbbb:cccc:dddd"}
    assert client.post("/v1/listings", json=BODY, headers={**headers, **same_network}).status_code == 200
    assert "ip=2001:db8:1:2::/64 " in deps.store.log_lines()[0]
    assert deps.store.get("ip:2001:db8:1:2::/64", "2027-01-15") == 1
    other_network = {"CF-Connecting-IP": "2001:db8:1:3::1"}
    assert client.post("/v1/listings", json=BODY, headers={**headers, **other_network}).status_code == 401
    # Rotating addresses inside one /64 does not dodge the session limit.
    assert client.post("/v1/session", json={"turnstileToken": "t2"}, headers=same_network).status_code == 200
    r = client.post("/v1/session", json={"turnstileToken": "t3"}, headers={"CF-Connecting-IP": "2001:db8:1:2::99"})
    assert r.status_code == 429


def test_dockerfile_does_not_trust_forwarded_headers():
    dockerfile = (Path(__file__).parent.parent / "Dockerfile").read_text()
    assert "--proxy-headers" not in dockerfile and "--forwarded-allow-ips" not in dockerfile
    assert "hah_listings.app:app" in dockerfile


# Hostile input


def test_crafted_session_tokens_get_401_not_500():
    client, deps = make()
    good = session(client)["token"]
    raw = base64.urlsafe_b64decode(good + "=" * (-len(good) % 4)).decode()
    sid, expiry, _ = raw.split(".")
    crafted = [
        base64.urlsafe_b64encode(f"{sid}.{expiry}.sign\u00e9".encode()).decode(),
        base64.urlsafe_b64encode(f"{sid}.{expiry}.\u4e2d\u6587".encode()).decode(),
        base64.urlsafe_b64encode(b"\xff\xfe\xfd").decode(),
        "%%%garbage%%%", "a.b.c", "A" * 5000, "ey" + "J9" * 40,
    ]
    for token in crafted:
        r = client.post("/v1/listings", json=BODY, headers={"Authorization": f"Bearer {token}"})
        assert (r.status_code, r.json()) == (401, {"error": "session"}), token
    # Bytes that are not ASCII in the header itself.
    r = client.post("/v1/listings", json=BODY, headers={"Authorization": "Bearer caf\u00e9".encode("latin-1")})
    assert (r.status_code, r.json()) == (401, {"error": "session"})
    assert deps.adapters["redfin"].calls == []


@pytest.mark.parametrize("filters", [
    '{"minPrice": Infinity}', '{"maxPrice": -Infinity}', '{"minPrice": NaN}', '{"maxPrice": 1e400}',
    '{"minPrice": 1e10}', '{"minPrice": -1}', '{"minBeds": 51}', '{"maxBeds": 1e400}',
    '{"minBeds": ' + "9" * 400 + "}", '{"minPrice": ' + "9" * 400 + "}", '{"minBeds": 2.5}', '{"minPrice": "lots"}',
])
def test_out_of_range_filter_numbers_are_bad_requests(filters):
    client, deps = make()
    body = '{"region": "us-sc", "channel": "buy", "polygon": %s, "filters": %s}' % (json.dumps(ONE), filters)
    r = client.post("/v1/listings", content=body.encode(), headers=auth(client))
    assert (r.status_code, r.json()) == (400, {"error": "bad_request"})
    assert deps.adapters["redfin"].calls == []


def test_filter_numbers_at_the_bounds_are_served():
    client, _ = make()
    body = {**BODY, "filters": {"minPrice": 0, "maxPrice": 1e9, "minBeds": 0, "maxBeds": 50}}
    assert client.post("/v1/listings", json=body, headers=auth(client)).status_code == 200


def test_huge_number_in_the_polygon_is_invalid_not_500():
    client, _ = make()
    ring = "[[-79.95, 32.75], [1%s, 32.75], [-79.9, 32.8], [-79.95, 32.75]]" % ("0" * 400)
    body = '{"region": "us-sc", "channel": "buy", "polygon": {"type": "Polygon", "coordinates": [%s]}}' % ring
    r = client.post("/v1/listings", content=body.encode(), headers=auth(client))
    assert r.status_code == 400 and r.json()["error"] in ("invalid", "bad_request")


def test_framework_validation_errors_use_our_error_body():
    deps = make_deps(**DEV)
    app = create_app(deps=deps)

    @app.get("/typed/{n}")
    async def typed(n: int) -> dict:
        return {"n": n}

    client = TestClient(app, headers=IP)
    assert client.get("/typed/3").json() == {"n": 3}
    r = client.get("/typed/three")
    assert (r.status_code, r.json()) == (400, {"error": "bad_request"})


# Turnstile


@respx.mock
def test_overlong_turnstile_token_is_refused_before_any_work():
    verify = respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "homearea.info"})
    client, deps = strict()
    r = client.post("/v1/session", json={"turnstileToken": "x" * 2049}, headers=IP)
    assert (r.status_code, r.json()) == (401, {"error": "turnstile"})
    r = client.post("/v1/session", content=b'{"turnstileToken": "\\ud800"}', headers=IP)  # cannot be encoded
    assert (r.status_code, r.json()) == (401, {"error": "turnstile"})
    assert verify.call_count == 0
    assert client.post("/v1/session", json={"turnstileToken": "x" * 2048}, headers=IP).status_code == 200


@respx.mock
def test_siteverify_outage_is_503_and_does_not_burn_the_token():
    verify = respx.post(SITEVERIFY_URL).mock(side_effect=httpx.ConnectTimeout("slow"))
    client, deps = strict()
    r = client.post("/v1/session", json={"turnstileToken": "mine"}, headers=IP)
    assert (r.status_code, r.json()) == (503, {"error": "verify_unavailable"})
    respx.post(SITEVERIFY_URL).respond(500, text="oops")
    r = client.post("/v1/session", json={"turnstileToken": "mine"}, headers=IP)
    assert (r.status_code, r.json()) == (503, {"error": "verify_unavailable"})
    respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "homearea.info"})
    assert client.post("/v1/session", json={"turnstileToken": "mine"}, headers=IP).status_code == 200  # same token, now fine
    calls = verify.call_count
    again = client.post("/v1/session", json={"turnstileToken": "mine"}, headers=IP)
    assert again.status_code == 401 and verify.call_count == calls  # used once: refused without asking Cloudflare


@respx.mock
def test_definite_turnstile_failure_is_remembered():
    verify = respx.post(SITEVERIFY_URL).respond(200, json={"success": False, "error-codes": ["invalid-input-response"]})
    client, deps = strict()
    for expected_calls in (1, 1):
        r = client.post("/v1/session", json={"turnstileToken": "forged"}, headers=IP)
        assert (r.status_code, r.json()) == (401, {"error": "turnstile"})
        assert verify.call_count == expected_calls
    respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "evil.example"})
    r = client.post("/v1/session", json={"turnstileToken": "elsewhere"}, headers=IP)
    assert r.status_code == 401  # solved on another site


def test_warns_once_at_startup_when_turnstile_hostnames_are_unset(caplog):
    ready = replace(Settings(), turnstile_secret="x", session_key="y")
    with caplog.at_level(logging.WARNING, logger="hah_listings"):
        check_startup(ready)
    warnings = [r.getMessage() for r in caplog.records if "TURNSTILE_HOSTNAMES" in r.getMessage()]
    assert len(warnings) == 1
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="hah_listings"):
        check_startup(replace(ready, turnstile_hostnames=("homearea.info",)))
        check_startup(replace(Settings(), dev=True))
    assert not [r for r in caplog.records if "TURNSTILE_HOSTNAMES" in r.getMessage()]


# what's running, and whether a request would be taken (for live checks and deploys)

def test_healthz_says_what_is_running():
    client, _ = make()
    body = client.get("/healthz").json()
    from hah_listings.catalogue import CATALOGUE_HASH
    assert body["catalogue"] == CATALOGUE_HASH and len(CATALOGUE_HASH) == 12
    assert body["version"] and "commit" in body


def test_check_takes_what_listings_takes_without_a_session_or_a_source():
    client, deps = make()
    ok = client.post("/v1/check", json={**BODY, "filters": {"more": {"senior": "hide"}}}, headers=IP)
    assert ok.status_code == 200 and ok.json() == {"ok": True}
    assert deps.adapters["redfin"].calls == []
    bad = client.post("/v1/check", json={**BODY, "filters": {"more": {"nope": True}}}, headers=IP)
    assert (bad.status_code, bad.json()) == (400, {"error": "bad_request"})
    assert client.post("/v1/check", json={**BODY, "region": "xx"}, headers=IP).json() == {"error": "unknown_region"}
    wide = {**BODY, "polygon": box(-82.0, 32.0, -79.0, 34.5)}
    assert client.post("/v1/check", json=wide, headers=IP).json()["error"] == "too_wide"


def test_check_is_rate_limited():
    client, _ = make(check_rate_per_min=2)
    codes = [client.post("/v1/check", json=BODY, headers=IP).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
