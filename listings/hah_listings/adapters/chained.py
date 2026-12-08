"""What the adapters fetched through transports (transport.py) share: the chain, a fetch, a pause.

A subclass names its source (`name`, the settings' `transports_<name>`), the country a proxy's IP
should be in, how to impersonate a browser, its headers, and how its refusals look (`refused`).
Tests hand in `fetch` instead: an async (url, body, headers) -> (status, text), and no chain is built.
"""

from __future__ import annotations

import asyncio
import json
import random
from typing import Any, Awaitable, Callable

import httpx

from .. import transport
from ..config import Settings
from .base import Blocked, SourceError

Fetch = Callable[[str, bytes | None, dict[str, str] | None], Awaitable[tuple[int, str]]]


def looks_like_a_page(text: str) -> bool:
    """An HTML page (a challenge, an error page) where JSON was expected."""
    return text.lstrip()[:1] == "<"


class Chained:
    whole = True  # the probe (cli.py) runs its whole search: these sources take more than one request a lookup
    name = ""
    label = ""  # how the source is named in errors: "Daft"
    country = ""  # ISO code a ProxyEmpire IP is drawn from
    impersonate = "chrome"
    headers: dict[str, str] = {}

    def __init__(
        self,
        client: httpx.AsyncClient,
        s: Settings,
        fetch: Fetch | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: Callable[[float, float], float] = random.uniform,
    ):
        self.client, self.s = client, s
        self.sleep, self.rng = sleep, rng
        self.chain: transport.Chain | None = None
        if fetch is None:
            self.chain = transport.build(self.name, client, s, self.refused, self.impersonate, self.headers)
        self._fetch = fetch or self._chain_fetch
        self.last_via: str | None = None
        # for the probe (cli.py): called with (url, text) for each answer
        self.on_answer: Callable[[str, str], None] | None = None

    @staticmethod
    def refused(status: int, text: str) -> bool:
        """The source turning us away: HTTP 403 or 429, or an HTML page where JSON was expected."""
        return status in (403, 429) or (status == 200 and looks_like_a_page(text))

    async def _chain_fetch(self, url: str, body: bytes | None, headers: dict[str, str] | None) -> tuple[int, str]:
        assert self.chain is not None
        page = await self.chain.get(url, self.country, body, headers)
        self.last_via = page.via
        return page.status, page.text

    async def use_transports(self, names: list[str]) -> None:
        """Fetch through these transports, in this order (the probe's --transport)."""
        await self.aclose()
        chain = transport.build(self.name, self.client, self.s, self.refused, self.impersonate, self.headers, names)
        if self.chain is not None and self.chain.limits is not None:
            chain.attach(self.chain.limits, self.chain.notify)
        self.chain = chain
        self._fetch = self._chain_fetch

    async def aclose(self) -> None:
        if self.chain is not None:
            await self.chain.aclose()

    async def fetch(self, url: str, body: Any = None, headers: dict[str, str] | None = None) -> str:
        """The answer's text (a POST of `body` as JSON when one is given; `headers` added to this request).

        Raises Blocked on 403 or 429 or a page where JSON was expected, SourceError on other failures.
        """
        data = None if body is None else json.dumps(body, separators=(",", ":")).encode()
        try:
            status, text = await self._fetch(url, data, headers)
        except httpx.HTTPError as exc:
            raise SourceError(f"{self.label} request failed: {type(exc).__name__}") from exc
        if status in (403, 429):
            raise Blocked(f"{self.label} answered HTTP {status}")
        if status != 200:
            raise SourceError(f"{self.label} answered HTTP {status}")
        if looks_like_a_page(text):
            raise Blocked(f"{self.label} answered with a page, not JSON")
        if self.on_answer:
            self.on_answer(url, text)
        return text

    def json(self, text: str) -> Any:
        try:
            return json.loads(text)
        except ValueError as exc:
            raise Blocked(f"{self.label} answered with something that is not JSON") from exc

    async def pause(self) -> None:
        """The source's pace between two requests of one lookup (pace_<name>_s, jittered)."""
        await self.sleep(max(0.0, self.s.pace(self.name) + self.rng(-self.s.pace_jitter_s, self.s.pace_jitter_s)))
