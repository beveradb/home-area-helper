import base64
from dataclasses import replace

import httpx
import pytest
import respx

from hah_listings.config import Settings
from hah_listings.session import SITEVERIFY_URL, BadSession, VerifyUnavailable, check, issue, verify_turnstile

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
async def test_turnstile_definite_failure():
    respx.post(SITEVERIFY_URL).respond(200, json={"success": False, "error-codes": ["timeout-or-duplicate"]})
    assert await verify() is False
    respx.post(SITEVERIFY_URL).respond(200, json={"success": False})
    assert await verify() is False


@respx.mock
async def test_turnstile_no_definite_answer_is_unavailable():
    answers = [
        dict(status_code=500, text="oops"),
        dict(status_code=502, json={"success": False}),
        dict(status_code=200, json=["success"]),
        dict(status_code=200, json={"hostname": "homearea.info"}),
        dict(status_code=200, json={"success": False, "error-codes": ["internal-error"]}),
    ]
    for answer in answers:
        respx.post(SITEVERIFY_URL).respond(**answer)
        with pytest.raises(VerifyUnavailable):
            await verify()
    for failure in (httpx.ConnectError("down"), httpx.ReadTimeout("slow")):
        respx.post(SITEVERIFY_URL).mock(side_effect=failure)
        with pytest.raises(VerifyUnavailable):
            await verify()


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


def forge(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")


def test_crafted_tokens_are_bad_sessions_not_errors():
    token, expires_at, session_id = issue("1.1.1.1", UA, S, NOW)
    crafted = [
        forge(f"{session_id}.{expires_at}.sign\u00e9"),  # non-ASCII signature
        forge(f"{session_id}.{expires_at}.\u4e2d\u6587"),
        forge(f"\u00e9.{expires_at}.abc"),
        forge(f"{session_id}.\u0661\u0662.abc"),  # digits that are not ASCII
        forge(f"{session_id}.{'9' * 5000}.abc"),
        base64.urlsafe_b64encode(b"\xff\xfe.1.\xff").decode(),
        "\u00e9\u00e9\u00e9\u00e9",
        "\udcff",
        "a" * 100_000,
        "\x00\x01\x02",
        "....",
        "=" * 7,
    ]
    for bad in crafted:
        with pytest.raises(BadSession):
            check(bad, "1.1.1.1", UA, S, NOW)
    with pytest.raises(BadSession):  # a User-Agent that cannot be encoded is not a crash either
        check(token, "1.1.1.1", "\udcff", S, NOW)


def test_random_garbage_tokens():
    import random

    rng = random.Random(7)
    for _ in range(300):
        junk = "".join(chr(rng.randrange(1, 0x2FF)) for _ in range(rng.randrange(0, 80)))
        with pytest.raises(BadSession):
            check(junk, "1.1.1.1", UA, S, NOW)
        with pytest.raises(BadSession):
            check(forge(junk), "1.1.1.1", UA, S, NOW)
