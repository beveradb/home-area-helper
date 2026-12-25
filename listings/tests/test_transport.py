"""Transports: direct, ProxyEmpire and Firecrawl, and the chain that falls back between them."""

import asyncio
import json
from dataclasses import replace

import httpx
import pytest
import respx

from conftest import fixture_text
from fakes import FakeClock
from hah_listings import transport
from hah_listings.adapters.base import Blocked, SourceError
from hah_listings.config import Settings, load_settings
from hah_listings.limits import Limits
from hah_listings.store import Store
from hah_listings.transport import Chain, Firecrawl, Page, ProxyEmpire, Unavailable, Unsupported

S = Settings()
# a made-up proxy, built from parts so secret scanners don't take the URLs made from it for real ones
GATEWAY, ACCOUNT, PW = "v2.proxyempire.io:5000", "r_abc123", "not-a-real-pw"
PROXY = f"{GATEWAY}:{ACCOUNT}-country-us-sid-1a2b3c4d:{PW}"


def proxied(user):
    return "http://" + user + ":" + PW + "@" + GATEWAY
URL = "https://www.funda.nl/zoeken/huur/?custom_area=x"


class Fake:
    """A transport answering from a list: (status, text), or an exception to raise."""

    def __init__(self, name, *answers, max_pages=None):
        self.name, self.answers, self.max_pages = name, list(answers), max_pages
        self.asked: list[tuple[str, str]] = []
        self.renewed = self.closed = 0

    async def get(self, url, country):
        self.asked.append((url, country))
        a = self.answers.pop(0)
        if isinstance(a, Exception):
            raise a
        status, text = a
        return Page(status, text, self.name, len(text.encode()))

    async def renew(self):
        self.renewed += 1

    async def aclose(self):
        self.closed += 1


def refused(status, text):
    return status in (403, 429) or "bot check" in text


def chain(*transports, s=S, clock=None):
    clock = clock or FakeClock()
    limits = Limits(Store(":memory:", clock=clock), s, clock=clock)
    alerts = []

    async def notify(title, message):
        alerts.append((title, message))

    c = Chain("funda", list(transports), refused)
    c.attach(limits, notify)
    return c, limits, alerts, clock


async def settle():
    await asyncio.sleep(0)
    await asyncio.sleep(0)


async def test_the_first_transport_that_answers_is_used():
    direct = Fake("direct", (200, "<html>homes</html>"))
    proxy = Fake("proxyempire")
    c, limits, alerts, _ = chain(direct, proxy)
    page = await c.get(URL, "nl")
    assert (page.status, page.text, page.via) == (200, "<html>homes</html>", "direct")
    assert direct.asked == [(URL, "nl")] and proxy.asked == []
    assert limits.store.get("budget:proxyempire", "2027-01-15") == 0 and alerts == []


async def test_a_refusal_rests_that_transport_and_the_next_answers():
    direct = Fake("direct", (403, "no"))
    proxy = Fake("proxyempire", (200, "x" * 190_000), (200, "<html>2</html>"))
    c, limits, alerts, clock = chain(direct, proxy)
    page = await c.get(URL, "nl")
    assert page.via == "proxyempire" and limits.breaker_open("funda@direct") and direct.renewed == 1
    assert limits.store.get("budget:proxyempire", "2027-01-15") == 190  # kB
    await settle()
    assert alerts == []  # logged, not pushed
    # while direct rests it isn't asked
    assert (await c.get(URL, "nl")).via == "proxyempire" and len(direct.asked) == 1
    # after its rest it is asked first again
    clock.now += 3601
    direct.answers.append((200, "<html>back</html>"))
    assert (await c.get(URL, "nl")).via == "direct" and limits.store.get_breaker("funda@direct") == (0, 0.0)


async def test_the_bot_check_with_http_200_is_a_refusal():
    c, limits, _, _ = chain(Fake("direct", (200, "the bot check")), Fake("firecrawl", (200, "<html>ok</html>")))
    assert (await c.get(URL, "nl")).via == "firecrawl"
    assert limits.breaker_open("funda@direct") and limits.store.get("budget:firecrawl", "2027-01-15") == 1


async def test_every_transport_refusing_is_blocked():
    c, limits, alerts, _ = chain(Fake("direct", (403, "")), Fake("proxyempire", (429, "")), Fake("firecrawl", Blocked("site")))
    with pytest.raises(Blocked, match="direct, proxyempire, firecrawl"):
        await c.get(URL, "nl")
    await settle()
    assert alerts == []
    with pytest.raises(Blocked, match="none usable"):
        await c.get(URL, "nl")


async def test_a_spent_budget_skips_the_transport_quietly():
    s = replace(S, budget_firecrawl=5)
    fire = Fake("firecrawl", *[(200, "<html>ok</html>")] * 5)
    c, limits, alerts, _ = chain(Fake("direct", *[(403, "")] * 9), fire, s=s)
    for _ in range(5):
        assert (await c.get(URL, "nl")).via == "firecrawl"
    await settle()
    assert alerts == []
    assert c.usable() == []  # direct rests, firecrawl's budget is spent
    with pytest.raises(Blocked):
        await c.get(URL, "nl")


async def test_an_unavailable_transport_is_skipped_with_an_action_alert():
    c, limits, alerts, _ = chain(Fake("firecrawl", Unavailable("HTTP 402")), Fake("proxyempire", (200, "<html>ok</html>")))
    assert (await c.get(URL, "nl")).via == "proxyempire"
    await settle()
    assert limits.breaker_open("funda@firecrawl") and alerts == [("Transport unavailable", "ACTION: firecrawl can't be used for funda: HTTP 402")]


async def test_an_unavailable_transport_is_pushed_once_a_week_whatever_uses_it():
    c, limits, alerts, clock = chain(Fake("firecrawl", *[Unavailable("HTTP 402")] * 3), Fake("proxyempire", *[(200, "ok")] * 3))
    for wait in (3601, 7 * 86400, 0):  # Friday, an hour later, the week after
        await c.get(URL, "nl")
        clock.now += wait
    await settle()
    assert len(alerts) == 2


async def test_a_request_a_transport_cant_make_is_no_alarm():
    c, limits, alerts, _ = chain(Fake("firecrawl", Unsupported("no body")), Fake("proxyempire", (200, "ok")))
    assert (await c.get(URL, "nl")).via == "proxyempire"
    await settle()
    assert alerts == []


async def test_a_transport_failing_is_a_source_error_not_a_refusal():
    c, limits, _, _ = chain(Fake("direct", SourceError("timeout")), Fake("proxyempire"))
    with pytest.raises(SourceError):
        await c.get(URL, "nl")
    assert not limits.breaker_open("funda@direct")


def test_page_cap_and_close():
    fire, direct = Fake("firecrawl", max_pages=1), Fake("direct")
    c = Chain("funda", [direct, fire], refused)
    assert c.page_cap("firecrawl", 3) == 1 and c.page_cap("direct", 3) == 3 and c.page_cap("other", 3) == 3
    asyncio.run(c.aclose())
    assert fire.closed == direct.closed == 1


def test_order_leaves_out_what_is_not_configured():
    assert transport.order(S, "funda") == ["direct"]
    assert transport.order(S, "redfin") == ["direct"]
    s = load_settings({"PROXYEMPIRE_PROXY": PROXY, "FIRECRAWL_API_KEY": "fc-x"})
    assert transport.order(s, "funda") == ["direct", "proxyempire", "firecrawl"]
    s = load_settings({"PROXYEMPIRE_PROXY": "not-a-proxy", "HAH_LISTINGS_TRANSPORTS_FUNDA": "firecrawl,proxyempire,direct"})
    assert transport.order(s, "funda") == ["direct"]
    assert PW not in repr(load_settings({"PROXYEMPIRE_PROXY": PROXY})) and "fc-x" not in repr(s)
    with pytest.raises(ValueError):
        transport.build("funda", httpx.AsyncClient(), S, refused, "safari", {}, ["carrier-pigeon"])


# ProxyEmpire


def test_proxyempire_targets_the_country_with_a_sticky_session():
    p = ProxyEmpire(replace(S, proxyempire_proxy=PROXY), "safari", {}, new_sid=lambda: "deadbeef")
    assert p.proxy_url("NL", "deadbeef") == proxied(f"{ACCOUNT}-country-nl-sid-deadbeef")


class FakeSession:
    made: list = []

    def __init__(self, **kw):
        self.kw, self.closed, self.fail = kw, False, False
        FakeSession.made.append(self)

    async def get(self, url, timeout, headers=None):
        self.sent = ("GET", url, None, headers)
        if self.fail:
            from curl_cffi.requests.exceptions import RequestException

            raise RequestException("timed out")
        return type("R", (), {"status_code": 200, "text": f"<html>{url}</html>", "content": b"12345"})()

    async def post(self, url, data, headers, timeout):
        self.sent = ("POST", url, data, headers)
        return type("R", (), {"status_code": 200, "text": '{"ok": true}', "content": b"{}"})()

    async def close(self):
        self.closed = True


@pytest.fixture
def sessions(monkeypatch):
    import curl_cffi.requests as cr

    FakeSession.made = []
    monkeypatch.setattr(cr, "AsyncSession", FakeSession)
    return FakeSession.made


async def test_direct_keeps_one_safari_session(sessions):
    d = transport.Direct(S, "safari", {"Accept-Language": "nl"})
    assert await d.get("https://a", "nl") == Page(200, "<html>https://a</html>", "direct", 5)
    await d.get("https://b", "nl")
    assert len(sessions) == 1 and sessions[0].kw == {"impersonate": "safari", "headers": {"Accept-Language": "nl"}}
    sessions[0].fail = True
    with pytest.raises(SourceError):
        await d.get("https://c", "nl")
    await d.renew()
    assert sessions[0].closed and d._session is None


async def test_proxyempire_session_goes_through_the_proxy_and_renews_its_ip(sessions):
    sids = iter(["aaaa1111", "bbbb2222", "cccc3333"])
    p = ProxyEmpire(replace(S, proxyempire_proxy=PROXY), "safari", {}, new_sid=lambda: next(sids))
    await p.get("https://a", "nl")
    await p.get("https://b", "nl")
    assert len(sessions) == 1
    assert sessions[0].kw["proxies"]["https"] == proxied(f"{ACCOUNT}-country-nl-sid-aaaa1111")
    await p.renew()
    await p.get("https://c", "nl")
    assert sessions[0].closed and "sid-bbbb2222" in sessions[1].kw["proxies"]["https"]
    await p.get("https://d", "us")  # another country: another session
    assert "country-us-sid-cccc3333" in sessions[2].kw["proxies"]["https"] and sessions[1].closed


# Firecrawl


def firecrawl(**kw):
    return Firecrawl(httpx.AsyncClient(), replace(S, firecrawl_key="fc-test", **kw))


@respx.mock
async def test_firecrawl_returns_the_raw_page():
    html = fixture_text("funda_rent.html")
    route = respx.post(transport.FIRECRAWL_URL).respond(
        200, json={"success": True, "data": {"rawHtml": html, "metadata": {"statusCode": 200, "proxyUsed": "stealth", "creditsUsed": 1}}}
    )
    page = await firecrawl().get(URL, "nl")
    assert (page.status, page.text, page.via) == (200, html, "firecrawl")
    sent = json.loads(route.calls[0].request.content)
    assert sent["url"] == URL and sent["formats"] == ["rawHtml"] and sent["proxy"] == "enhanced" and sent["maxAge"] == 0
    assert route.calls[0].request.headers["Authorization"] == "Bearer fc-test"


@respx.mock
async def test_firecrawl_passes_the_sites_own_status_on():
    respx.post(transport.FIRECRAWL_URL).respond(200, json={"success": True, "data": {"rawHtml": "no", "metadata": {"statusCode": 403}}})
    assert (await firecrawl().get(URL, "nl")).status == 403


@pytest.mark.parametrize(
    "status, body, error",
    [
        (500, json.loads(fixture_text("firecrawl_failed.json")), Blocked),
        (402, {"success": False, "error": "Insufficient credits"}, Unavailable),
        (401, {"success": False, "error": "Unauthorized"}, Unavailable),
        (403, {"success": False, "error": "Forbidden"}, Unavailable),
        (429, {"success": False, "error": "Rate limit"}, Blocked),
        (500, {"success": False, "code": "UNKNOWN_ERROR"}, SourceError),
        (200, {"success": True, "data": {"metadata": {}}}, SourceError),
        (200, None, SourceError),
        (402, ["not", "an", "object"], Unavailable),
    ],
)
@respx.mock
async def test_firecrawl_failures(status, body, error):
    respx.post(transport.FIRECRAWL_URL).respond(status, json=body)
    with pytest.raises(error):
        await firecrawl().get(URL, "nl")


@respx.mock
async def test_firecrawl_unreachable_is_a_source_error():
    respx.post(transport.FIRECRAWL_URL).mock(side_effect=httpx.ConnectTimeout("slow"))
    with pytest.raises(SourceError):
        await firecrawl().get(URL, "nl")


# A request with a body, or headers of its own (listings 0.12.0: Daft, BoligPortal, PropertyPal)


async def test_direct_posts_a_body_as_json_and_adds_headers(sessions):
    d = transport.Direct(S, "chrome", {"brand": "daft"})
    page = await d.get("https://api/x", "ie", b'{"a":1}', {"X-Extra": "1"})
    assert page.text == '{"ok": true}' and sessions[0].sent == ("POST", "https://api/x", b'{"a":1}', {"Content-Type": "application/json", "X-Extra": "1"})
    await d.get("https://api/y", "ie", None, {"X-API-Signature": "abc"})
    assert sessions[0].sent == ("GET", "https://api/y", None, {"X-API-Signature": "abc"})


async def test_the_chain_passes_a_body_and_headers_on():
    class Taking(Fake):
        async def get(self, url, country, body=None, headers=None):
            self.asked.append((url, country, body, headers))
            return Page(200, "{}", self.name, 2)

    direct = Taking("direct")
    c, *_ = chain(direct)
    await c.get(URL, "ie", b"{}", {"h": "1"})
    await c.get(URL, "ie")
    assert direct.asked == [(URL, "ie", b"{}", {"h": "1"}), (URL, "ie", None, None)]


async def test_a_transport_that_takes_no_body_is_asked_the_plain_way():
    direct = Fake("direct", (200, "{}"))  # get(url, country) only, like the older fakes
    c, *_ = chain(direct)
    assert (await c.get(URL, "nl")).text == "{}"


async def test_firecrawl_cannot_post_and_passes_headers_on():
    with pytest.raises(Unavailable):
        await firecrawl().get(URL, "dk", b"{}")
    with respx.mock:
        route = respx.post(transport.FIRECRAWL_URL).respond(200, json={"success": True, "data": {"rawHtml": "{}", "metadata": {"statusCode": 200}}})
        await firecrawl().get(URL, "gb", None, {"X-API-Signature": "abc"})
        assert json.loads(route.calls[0].request.content)["headers"] == {"X-API-Signature": "abc"}
