"""How a source's pages are fetched: directly, through ProxyEmpire, or through Firecrawl.

A scraping adapter asks a `Chain` for a URL. The chain tries the source's transports in the order
its settings give (`transports_<source>`, e.g. "direct,proxyempire,firecrawl") and answers from the
first that isn't refused. Each source-and-transport pair has its own circuit breaker (the store's
breakers, named "funda@direct", with the usual 1 h, 6 h, 24 h steps), and each paid transport a
daily budget (`budget_proxyempire` in kB, `budget_firecrawl` in credits) with an alert at 80%.
When every transport refuses, the chain raises `Blocked` and the service pauses the source itself.

Andrew approved getting round portals' bot checks with these, 2026-12-06 (docs/DATA-SOURCES.md).

- direct: curl_cffi impersonating a browser (Safari passes Funda's check where Chrome doesn't).
- proxyempire: the same request through a residential IP in the region's country. The proxy is
  `PROXYEMPIRE_PROXY` as `host:port:user:password` (the dashboard's format); the user's
  `-country-` and `-sid-` parts are set here. One sticky session (one IP, its cookies) is kept
  until a refusal, then a new one is drawn. Billed by the GB.
- firecrawl: Firecrawl's hosted browser (`/v2/scrape`, raw HTML, enhanced proxies). About 12 s a
  page and 1 credit; `FIRECRAWL_API_KEY`. It fetches pages: it can't send a request body.

A request with a body (`Chain.get(url, country, body=...)`) is a POST of that JSON: the search APIs
behind Daft and BoligPortal take their questions that way. `headers` are added to that one request
(PropertyPal's signature of the URL). Both from listings 0.12.0.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Protocol

import httpx

from .adapters.base import Blocked, SourceError
from .config import Settings
from .limits import Limits

log = logging.getLogger("hah_listings")

PAID = ("proxyempire", "firecrawl")
FIRECRAWL_URL = "https://api.firecrawl.dev/v2/scrape"
# Firecrawl's answer when its engines all failed, which for a page that exists means the site refused them
FIRECRAWL_REFUSED = ("SCRAPE_ALL_ENGINES_FAILED", "SCRAPE_SITE_ERROR")

Notifier = Callable[[str, str], Awaitable[None]]


class Unavailable(Exception):
    """The transport itself can't be used now (no credits, bad key): try the next, alert Andrew."""


class Unsupported(Unavailable):
    """This transport can't make this kind of request: nothing for anyone to fix."""


@dataclass(frozen=True)
class Page:
    status: int
    text: str
    via: str
    size: int  # bytes received, for the transports billed by size


class Transport(Protocol):
    name: str
    max_pages: int | None  # result pages a lookup may fetch through this transport (None: the source's own)

    async def get(self, url: str, country: str, body: bytes | None = None, headers: dict[str, str] | None = None) -> Page: ...

    async def aclose(self) -> None: ...


class _Curl:
    """curl_cffi with one session (so cookies go back like a browser's), optionally through a proxy."""

    max_pages: int | None = None

    def __init__(self, s: Settings, impersonate: str, headers: dict[str, str]):
        self.s, self.impersonate, self.headers = s, impersonate, headers
        self._session: Any = None

    def _proxy(self, country: str) -> str | None:
        return None

    def _session_for(self, country: str) -> Any:
        from curl_cffi.requests import AsyncSession

        if self._session is None:
            proxy = self._proxy(country)
            kw: dict[str, Any] = {"impersonate": self.impersonate, "headers": self.headers}
            if proxy:
                kw["proxies"] = {"http": proxy, "https": proxy}
            self._session = AsyncSession(**kw)
        return self._session

    async def get(self, url: str, country: str, body: bytes | None = None, headers: dict[str, str] | None = None) -> Page:
        from curl_cffi.requests.exceptions import RequestException

        session = self._session_for(country)
        try:
            if body is None:
                r = await session.get(url, headers=headers, timeout=self.s.upstream_timeout_s)
            else:
                sent = {"Content-Type": "application/json", **(headers or {})}
                r = await session.post(url, data=body, headers=sent, timeout=self.s.upstream_timeout_s)
        except RequestException as exc:
            # a proxy that can't connect is the transport failing, not the source
            raise SourceError(f"{self.name} request failed: {type(exc).__name__}") from exc
        return Page(r.status_code, r.text, self.name, len(r.content or b""))

    async def renew(self) -> None:
        """Forget the session (and with ProxyEmpire, the IP): the next request starts afresh."""
        await self.aclose()

    async def aclose(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None


class Direct(_Curl):
    name = "direct"


class ProxyEmpire(_Curl):
    name = "proxyempire"

    def __init__(self, s: Settings, impersonate: str, headers: dict[str, str], new_sid: Callable[[], str] = lambda: secrets.token_hex(4)):
        super().__init__(s, impersonate, headers)
        host, port, user, password = (s.proxyempire_proxy or "").split(":", 3)
        self._host, self._port, self._password = host, port, password
        self._user = user.split("-", 1)[0]  # the account part; targeting is added per request
        self._new_sid = new_sid
        self._country: str | None = None

    def proxy_url(self, country: str, sid: str) -> str:
        return f"http://{self._user}-country-{country.lower()}-sid-{sid}:{self._password}@{self._host}:{self._port}"

    def _proxy(self, country: str) -> str | None:
        return self.proxy_url(country, self._new_sid())

    async def get(self, url: str, country: str, body: bytes | None = None, headers: dict[str, str] | None = None) -> Page:
        if self._country != country:
            await self.aclose()
            self._country = country
        return await super().get(url, country, body, headers)


class Firecrawl:
    name = "firecrawl"

    def __init__(self, client: httpx.AsyncClient, s: Settings):
        self.client, self.s = client, s
        self.max_pages = s.firecrawl_max_pages

    async def get(self, url: str, country: str, body: bytes | None = None, headers: dict[str, str] | None = None) -> Page:
        if body is not None:
            raise Unsupported("firecrawl fetches pages: it can't send a request body")
        ask: dict = {
            "url": url,
            "formats": ["rawHtml"],
            "onlyMainContent": False,
            # "auto" with a country failed on Funda where "enhanced" passed (2026-12-06)
            "proxy": "enhanced",
            "waitFor": 2000,
            "maxAge": 0,
            "blockAds": True,
            "timeout": int(self.s.firecrawl_timeout_s * 1000),
        }
        if headers:
            ask["headers"] = headers
        try:
            r = await self.client.post(
                FIRECRAWL_URL,
                json=ask,
                headers={"Authorization": f"Bearer {self.s.firecrawl_key}"},
                timeout=self.s.firecrawl_timeout_s + 10,
            )
        except httpx.HTTPError as exc:
            raise SourceError(f"firecrawl request failed: {type(exc).__name__}") from exc
        try:
            answer = r.json()
        except ValueError:
            answer = {}
        if not isinstance(answer, dict):
            answer = {}
        error = answer.get("error") if isinstance(answer.get("error"), str) else ""
        if r.status_code in (401, 402, 403):  # our key or plan; the site's own status is in the metadata
            raise Unavailable(f"firecrawl answered HTTP {r.status_code} ({error[:80]})")
        if r.status_code == 429:
            raise Blocked("firecrawl's rate limit")
        data = answer.get("data")
        if not answer.get("success") or not isinstance(data, dict):
            code = answer.get("code")
            # For a URL we built on a site that's up, every engine failing is the site refusing them
            # (Funda, 2026-12-06). Taken as a refusal so the chain moves on; a real outage costs a rest.
            if code in FIRECRAWL_REFUSED:
                raise Blocked(f"firecrawl could not get past the site ({code or r.status_code})")
            raise SourceError(f"firecrawl answered HTTP {r.status_code} ({code or 'no data'})")
        meta = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        status = meta.get("statusCode")
        text = data.get("rawHtml")
        if not isinstance(status, int) or not isinstance(text, str):
            raise SourceError("firecrawl's answer has no page")
        return Page(status, text, self.name, len(text.encode()))

    async def aclose(self) -> None:
        pass


def available(s: Settings) -> set[str]:
    """The transports this service has what it needs for."""
    out = {"direct"}
    if s.proxyempire_proxy and s.proxyempire_proxy.count(":") >= 3:
        out.add("proxyempire")
    if s.firecrawl_key:
        out.add("firecrawl")
    return out


def order(s: Settings, source: str) -> list[str]:
    """The transports a source tries, in order: its setting, less those not configured."""
    wanted = getattr(s, f"transports_{source}", ("direct",))
    have = available(s)
    return [t for t in wanted if t in have]


class Chain:
    """A source's transports, tried in order, each with its breaker and the paid ones' budgets.

    `refused(status, text)` says whether a page is the source turning us away (a 403, its bot
    check); a refused page opens that transport's breaker and the next is tried.
    """

    def __init__(
        self,
        source: str,
        transports: list[Transport],
        refused: Callable[[int, str], bool],
        limits: Limits | None = None,
        notify: Notifier | None = None,
    ):
        self.source, self.transports, self.refused = source, transports, refused
        self.limits, self.notify = limits, notify
        self._alerts: set[asyncio.Task] = set()

    def attach(self, limits: Limits, notify: Notifier | None) -> None:
        """The service's limits and alerts (built after the adapters)."""
        self.limits, self.notify = limits, notify

    def _key(self, t: Transport) -> str:
        return f"{self.source}@{t.name}"

    def _alert(self, title: str, message: str) -> None:
        if self.notify is None:
            return
        task = asyncio.ensure_future(self.notify(title, message))
        self._alerts.add(task)
        task.add_done_callback(self._alerts.discard)

    def _usable(self, t: Transport) -> bool:
        if self.limits is None:
            return True
        if self.limits.breaker_open(self._key(t)):
            return False
        return t.name not in PAID or self.limits.budget_ok(t.name)

    def _spend(self, t: Transport, page: Page) -> None:
        if self.limits is None or t.name not in PAID:
            return
        units = max(1, round(page.size / 1000)) if t.name == "proxyempire" else 1
        if self.limits.spend(t.name, units):
            log.warning("%s has used 80%% of its daily budget", t.name)

    def _block(self, t: Transport, why: str, following: list[Transport]) -> None:
        """Rest a transport the source turned away. Logged, never pushed: the next one usually answers."""
        if self.limits is None:
            log.warning("%s refused %s: %s", self.source, t.name, why)
            return
        key = self._key(t)
        if self.limits.breaker_open(key):
            log.warning("%s refused %s: %s", self.source, t.name, why)
            return
        hours = self.limits.record_block(key) / 3600
        nxt = next((x.name for x in following if self._usable(x)), None)
        then = f"using {nxt} meanwhile" if nxt else "no other way left"
        log.warning("%s refused %s: %s; it rests %g h, %s", self.source, t.name, why, hours, then)

    def usable(self) -> list[str]:
        return [t.name for t in self.transports if self._usable(t)]

    def page_cap(self, via: str, default: int) -> int:
        t = next((x for x in self.transports if x.name == via), None)
        return min(default, t.max_pages) if t is not None and t.max_pages else default

    async def get(self, url: str, country: str, body: bytes | None = None, headers: dict[str, str] | None = None) -> Page:
        """The first answer that isn't a refusal (a POST of `body` when one is given, with `headers` added).

        Raises Blocked when every transport refused.
        """
        tried: list[str] = []
        for i, t in enumerate(self.transports):
            if not self._usable(t):
                continue
            tried.append(t.name)
            try:
                # the plain form when there's nothing more to send, as every transport takes it
                page = await (t.get(url, country) if body is None and not headers else t.get(url, country, body, headers))
            except Unavailable as exc:
                log.warning("%s: %s unavailable: %s", self.source, t.name, exc)
                if self.limits is not None and not self.limits.breaker_open(self._key(t)):
                    self.limits.record_block(self._key(t))
                    # our key or credits: one push a week for the transport, however many sources use it
                    week = "%d-W%02d" % datetime.fromtimestamp(self.limits.clock(), timezone.utc).isocalendar()[:2]
                    if not isinstance(exc, Unsupported) and self.limits.store.incr(f"alert:{t.name}", week) == 1:
                        self._alert("Transport unavailable", f"ACTION: {t.name} can't be used for {self.source}: {exc}")
                continue
            except Blocked as exc:
                self._block(t, str(exc), self.transports[i + 1 :])
                continue
            self._spend(t, page)
            if self.refused(page.status, page.text):
                self._block(t, f"HTTP {page.status}" if page.status != 200 else "its bot check", self.transports[i + 1 :])
                if hasattr(t, "renew"):
                    await t.renew()  # a new session (and IP) next time
                continue
            if self.limits is not None:
                self.limits.record_success(self._key(t))
            return page
        raise Blocked(f"{self.source} refused every way we have ({', '.join(tried) or 'none usable'})")

    async def aclose(self) -> None:
        for t in self.transports:
            await t.aclose()


def build(
    source: str,
    client: httpx.AsyncClient,
    s: Settings,
    refused: Callable[[int, str], bool],
    impersonate: str,
    headers: dict[str, str],
    names: list[str] | None = None,
) -> Chain:
    """A source's chain from its settings (or the names given, e.g. the probe's --transport)."""
    made: list[Transport] = []
    for name in names if names is not None else order(s, source):
        if name == "direct":
            made.append(Direct(s, impersonate, headers))
        elif name == "proxyempire":
            made.append(ProxyEmpire(s, impersonate, headers))
        elif name == "firecrawl":
            made.append(Firecrawl(client, s))
        else:
            raise ValueError(f"unknown transport {name}")
    return Chain(source, made, refused)

