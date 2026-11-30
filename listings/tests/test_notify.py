from dataclasses import replace
from datetime import datetime, timezone

import httpx
import respx

from hah_listings.config import Settings
from hah_listings.notify import is_quiet, notify

URL = "https://notify.beveradb.com/homelab-andrew"
S = replace(Settings(), ntfy_token="test-token")
NOON = datetime(2026, 11, 30, 17, 0, tzinfo=timezone.utc)  # 12:00 in New York
NIGHT = datetime(2026, 11, 30, 4, 0, tzinfo=timezone.utc)  # 23:00 in New York


@respx.mock
async def test_noop_without_token():
    route = respx.post(URL).respond(200)
    assert await notify(Settings(), "t", "m") is False
    assert route.call_count == 0


@respx.mock
async def test_posts_with_token_and_explicit_user_agent():
    route = respx.post(URL).respond(200)
    assert await notify(S, "Source blocked", "FYI: paused", now=NOON) is True
    request = route.calls.last.request
    assert request.headers["authorization"] == "Bearer test-token"
    assert request.headers["user-agent"] == "homearea-listings/0.1"
    assert request.headers["title"] == "[homearea-listings] Source blocked"
    assert request.headers["priority"] == "3"
    assert request.content == b"FYI: paused"


@respx.mock
async def test_quiet_hours_are_silent():
    route = respx.post(URL).respond(200)
    async with httpx.AsyncClient() as client:
        assert await notify(S, "t", "m", client=client, now=NIGHT) is True
    assert route.calls.last.request.headers["priority"] == "1"
    assert is_quiet(NIGHT) and not is_quiet(NOON)
    assert is_quiet(datetime(2026, 11, 30, 12, 30, tzinfo=timezone.utc))  # 07:30 in New York


@respx.mock
async def test_never_raises():
    respx.post(URL).mock(side_effect=httpx.ConnectError("down"))
    assert await notify(S, "t", "m", now=NOON) is False
    respx.post(URL).respond(403, text="error code: 1010")
    assert await notify(S, "t", "m", now=NOON) is False
