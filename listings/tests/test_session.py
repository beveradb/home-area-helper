import base64
from dataclasses import replace

import httpx
import pytest
import respx

from hah_listings.config import Settings
from hah_listings.session import SITEVERIFY_URL, BadSession, check, issue, verify_turnstile

S = replace(Settings(), session_key="k" * 32, turnstile_secret="ts-secret")
NOW = 1_800_000_000.0
UA = "Mozilla/5.0 test"


def test_issue_and_check_round_trip():
    token, expires_at, session_id = issue("1.1.1.1", UA, S, NOW)
    assert expires_at == NOW + 1800
    assert check(token, "1.1.1.1", UA, S, NOW + 60) == session_id
    other = issue("1.1.1.1", UA, S, NOW)
    assert other[2] != session_id and other[0] != token
    raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
    assert raw.split(".")[:2] == [session_id, str(int(NOW) + 1800)]
    assert "k" * 32 not in raw


def test_token_bound_to_ip_and_user_agent():
    token, _, _ = issue("1.1.1.1", UA, S, NOW)
    with pytest.raises(BadSession):
        check(token, "2.2.2.2", UA, S, NOW)
    with pytest.raises(BadSession):
        check(token, "1.1.1.1", "curl/8", S, NOW)


def test_token_expires():
    token, expires_at, _ = issue("1.1.1.1", UA, S, NOW)
    check(token, "1.1.1.1", UA, S, expires_at - 1)
    with pytest.raises(BadSession):
        check(token, "1.1.1.1", UA, S, expires_at)


def test_forged_and_malformed_tokens():
    token, expires_at, session_id = issue("1.1.1.1", UA, S, NOW)
    with pytest.raises(BadSession):
        check(token, "1.1.1.1", UA, replace(S, session_key="another-key"), NOW)
    raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
    sid, _, sig = raw.split(".")
    longer = base64.urlsafe_b64encode(f"{sid}.{expires_at + 9999}.{sig}".encode()).decode()
    with pytest.raises(BadSession):  # stretching the expiry breaks the signature
        check(longer, "1.1.1.1", UA, S, NOW)
    for bad in ("", "not-a-token", "!!!!", base64.urlsafe_b64encode(b"a.b").decode(), base64.urlsafe_b64encode(b"a.x.c").decode()):
        with pytest.raises(BadSession):
            check(bad, "1.1.1.1", UA, S, NOW)
    with pytest.raises(BadSession):
        check(token, "1.1.1.1", UA, replace(S, session_key=None), NOW)


async def verify(token="tok", s=S):
    async with httpx.AsyncClient() as client:
        return await verify_turnstile(token, "1.1.1.1", s, client)


@respx.mock
async def test_turnstile_success_and_request_shape():
    route = respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "homearea.info"})
    assert await verify() is True
    sent = route.calls.last.request.content.decode()
    assert "secret=ts-secret" in sent and "response=tok" in sent and "remoteip=1.1.1.1" in sent


@respx.mock
async def test_turnstile_failure_modes():
    respx.post(SITEVERIFY_URL).respond(200, json={"success": False, "error-codes": ["timeout-or-duplicate"]})
    assert await verify() is False
    respx.post(SITEVERIFY_URL).respond(500, text="oops")
    assert await verify() is False
    respx.post(SITEVERIFY_URL).mock(side_effect=httpx.ConnectError("down"))
    assert await verify() is False
    respx.post(SITEVERIFY_URL).respond(200, json=["success"])
    assert await verify() is False


@respx.mock
async def test_turnstile_hostname_must_match_when_configured():
    respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "evil.example"})
    pinned = replace(S, turnstile_hostnames=("homearea.info", "localhost"))
    assert await verify(s=pinned) is False
    assert await verify(s=S) is True
    respx.post(SITEVERIFY_URL).respond(200, json={"success": True, "hostname": "localhost"})
    assert await verify(s=pinned) is True


@respx.mock
async def test_dev_mode_accepts_any_non_empty_token_without_calling_cloudflare():
    route = respx.post(SITEVERIFY_URL).respond(200, json={"success": False})
    dev = replace(S, turnstile_secret=None, dev=True)
    assert await verify("anything", dev) is True
    assert await verify("", dev) is False
    assert await verify("anything", replace(dev, dev=False)) is False
    assert await verify("", S) is False
    assert route.call_count == 0
