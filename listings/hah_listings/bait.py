"""Possible bait listings: rentals that advertise a home that isn't there, to collect calls.

Two kinds were found in Austin (2026-12-05): 396 one-beds at $800–$1,100 that all open "Looking for a
one bedroom that feels easy to love…", and 133 ShowMojo ads with one phone number. In both, most
addresses don't exist. So a listing is a possible bait listing when:

- its words are used, word for word, at many different addresses, most of which aren't real
  addresses (our own address data, from the region's published geocode files, says so); or
- its own address isn't a real one, and its rent is far below the area's for that many bedrooms.

Either half alone is too common to accuse anyone: landlords reuse their words, and new buildings
are missing from address data. The listing's `extra.bait` says which evidence it met.
"""

from __future__ import annotations

import asyncio
import logging
import math
import re
import statistics
import unicodedata
from collections import OrderedDict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable

import httpx

from .models import Listing

if TYPE_CHECKING:
    from .store import Store

log = logging.getLogger("hah_listings")

# Keep in step with pipeline/hah/find.py (STREET_WORDS, GENERIC_STREET) and app/src/geocode.ts.
STREET_WORDS = {
    "st": "street", "rd": "road", "ave": "avenue", "av": "avenue", "blvd": "boulevard", "dr": "drive",
    "ln": "lane", "ct": "court", "pl": "place", "hwy": "highway", "pkwy": "parkway", "cir": "circle",
    "ter": "terrace", "sq": "square", "cres": "crescent", "gdns": "gardens", "gr": "grove", "cl": "close",
    "mt": "mount", "trl": "trail", "xing": "crossing", "expy": "expressway", "fwy": "freeway",
    "n": "north", "s": "south", "e": "east", "w": "west",
    "ne": "northeast", "nw": "northwest", "se": "southeast", "sw": "southwest",
    "ft": "fort", "pt": "point", "mtn": "mountain",
}
GENERIC_STREET = {
    "street", "road", "avenue", "boulevard", "drive", "lane", "court", "place", "highway", "parkway",
    "circle", "terrace", "square", "crescent", "gardens", "grove", "close", "way", "trail", "crossing",
    "expressway", "freeway", "walk", "row", "hill", "park", "view", "mews", "rise", "green", "loop",
    "run", "path", "pike", "alley", "north", "south", "east", "west", "northeast", "northwest",
    "southeast", "southwest", "old", "new", "the", "upper", "lower", "great", "little", "us",
    "state", "route", "county", "of",
}


@dataclass(frozen=True)
class Rules:
    min_copies: int = 5  # different addresses one text is used at
    missing_share: float = 0.5  # of those checked, how many aren't real addresses
    cheap: float = 0.6  # a rent below this share of the area's median, for that many bedrooms
    min_rents: int = 8  # rentals needed to call a median
    words_chars: int = 80


def normalise(text: str) -> str:
    t = unicodedata.normalize("NFKD", re.sub(r"['’`]", "", text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def street_words(text: str) -> list[str]:
    return [STREET_WORDS.get(w, w) for w in normalise(text).split()]


# "SCHEDULE A SHOWING ONLINE AT: showmojo.com/lrt/526f1e00b4 ----": every ShowMojo ad starts so
_HEADER = re.compile(r"^\s*schedule a showing online at:?\s*\S+\s*-*\s*", re.I)
_LINK = re.compile(r"https?://\S+|\b\S+\.(com|net|org|io)\b\S*", re.I)


def words_key(text: str | None, chars: int = Rules.words_chars) -> str | None:
    """The opening of a listing's words, letters only: two ads with one text get one key."""
    if not text:
        return None
    t = _LINK.sub(" ", _HEADER.sub("", text))
    # a reference number, a phone number, a price: "A1040", "512-521-3014" change from copy to copy
    t = re.sub(r"\S*\d\S*", " ", t)
    t = re.sub(r"[^a-z]+", " ", t.lower()).strip()
    return t[:chars] if len(t) >= 40 else None


_UNIT = re.compile(r"\s+(apt|apartment|unit|ste|suite|bldg|lot|spc|trlr)\b.*$|\s*#.*$", re.I)
_NUMBER = re.compile(r"^(\d+)(?:-?[a-z])?\s+(.+)$", re.I)


def street_of(address: str | None) -> str | None:
    """A rental's address as "107 rainey street": the number and the street, without its unit."""
    m = _NUMBER.match(_UNIT.sub("", address or "").strip())
    if not m or "/" in m[2]:
        return None
    words = street_words(m[2])
    return f"{m[1]} {' '.join(words)}" if words else None


def _key_words(street: list[str]) -> list[str]:
    words = [w for w in street if len(w) >= 3 or w.isdigit()]
    core = [w for w in words if w not in GENERIC_STREET]
    return sorted(set(core or words))


class AddressBook:
    """Whether an address is a real one, from the region's own published address files.

    Reads `regions.json`, the region's manifest and its `geocode/addr` shards (docs/DATA.md) from
    our own data host, and keeps the most recent ones in memory.
    """

    def __init__(self, client: httpx.AsyncClient, base: str, clock: Callable[[], float], keep: int = 400, ttl_s: float = 3600):
        self.client, self.base, self.clock, self.keep, self.ttl_s = client, base.rstrip("/"), clock, keep, ttl_s
        self._files: OrderedDict[str, Any] = OrderedDict()
        self._pending: dict[str, asyncio.Task] = {}
        self._regions: tuple[float, dict[str, tuple[str, str, str] | None]] = (-math.inf, {})
        self._refresh = asyncio.Lock()
        # after the data host fails, no checks for a while: a lookup shouldn't wait out its budget on a host that's down
        self.down_until = -math.inf
        self.pause_s = 300.0

    async def _fetch(self, url: str) -> Any:
        try:
            r = await self.client.get(url, timeout=10, headers={"User-Agent": "homearea-listings"})
            if r.status_code == 404:
                data = None
            else:
                r.raise_for_status()
                data = r.json()
        except Exception:
            self.down_until = self.clock() + self.pause_s
            raise
        self._files[url] = data
        while len(self._files) > self.keep:
            self._files.popitem(last=False)
        return data

    async def _get(self, url: str) -> Any:
        """A JSON file, or None if there is none. Other failures raise (and nothing is remembered).

        Each file is fetched by a task of its own that every caller waits on through a shield, so a
        lookup that gives up (its budget spent) can't cancel the fetch another lookup is waiting for.
        """
        if url in self._files:
            self._files.move_to_end(url)
            return self._files[url]
        task = self._pending.get(url)
        if task is None:
            task = self._pending[url] = asyncio.ensure_future(self._fetch(url))
            task.add_done_callback(lambda t, u=url: (self._pending.pop(u, None), t.cancelled() or t.exception()))
        return await asyncio.shield(task)

    async def _region(self, region: str) -> tuple[str, str, str] | None:
        """(the region's folder, its addr shard template, its addr keys template), or None without them."""
        async with self._refresh:
            at, known = self._regions
            if self.clock() - at > self.ttl_s:
                try:
                    index = await self.client.get(f"{self.base}/regions.json", timeout=10, headers={"User-Agent": "homearea-listings"})
                    index.raise_for_status()
                    paths = {r["id"]: r["path"] for r in index.json().get("regions", [])}
                except Exception:
                    self.down_until = self.clock() + self.pause_s
                    raise
                fresh: dict[str, tuple[str, str, str] | None] = {}
                for rid, path in paths.items():
                    try:
                        manifest = await self._get(f"{self.base}/{path}/manifest.json")
                    except Exception:
                        fresh[rid] = known.get(rid)  # one region's manifest failing doesn't stop the others
                        continue
                    find = ((manifest or {}).get("geocode") or {}).get("find") or {}
                    ok = find.get("addr") and find.get("addrKeys")
                    fresh[rid] = (f"{self.base}/{path}", find["addr"], find["addrKeys"]) if ok else None
                known = fresh
                self._regions = (self.clock(), known)
        return known.get(region)

    async def _shard(self, folder: str, addr: str, keys: str, word: str) -> list | None:
        """The rows filed under one word (the app's lookup: the longest key that is a file)."""
        if len(word) < 3:
            return None
        index = await self._get(f"{folder}/{keys.replace('{c}', word[0])}") or {}
        p = word[:3]
        while True:
            n = index.get(p)
            if n is None:
                return None
            if n != -1:
                break
            if len(word) == len(p):
                p += "_"
                if p not in index:
                    return None
                break
            p = word[: len(p) + 1]
        return await self._get(f"{folder}/{addr.replace('{key}', p)}")

    async def check(self, region: str, street: str, lon: float, lat: float) -> bool | None:
        """True: the number is on that street, near here; False: the street is here, with numbers, but not that one; None: can't say."""
        if self.clock() < self.down_until:
            return None
        found = await self._region(region)
        if found is None:
            return None
        number, _, name = street.partition(" ")
        want = name.split()
        for word in _key_words(want):
            rows = await self._shard(*found, word)
            if not rows:
                continue
            numbers: set[str] = set()
            for row in rows:
                if not isinstance(row, list) or len(row) < 3 or street_words(str(row[0])) != want:
                    continue
                points = [p for p in row[2] if isinstance(p, list) and len(p) >= 3 and p[0]]
                if points and min(_km(lon, lat, p[1], p[2]) for p in points) < 1.5:
                    numbers |= {str(p[0]).lower() for p in points}
            if len(numbers) >= 5:
                return number in numbers or any(re.match(rf"^{number}\D", n) for n in numbers)
            if numbers:
                return None
        return None


def _km(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    return math.hypot((lon2 - lon1) * math.cos(math.radians(lat1)), lat2 - lat1) * 111.2


def _fact(home: Listing) -> tuple[str | None, str | None, str | None, float | None, float | None]:
    extra = home.extra or {}
    beds = home.beds if home.beds is not None else (home.units.minBeds if home.units and home.units.minBeds == home.units.maxBeds else None)
    zip_code = extra.get("zip") if isinstance(extra.get("zip"), str) else None
    return street_of(home.address), words_key(home.remarks), zip_code, beds, home.price


async def assess(
    homes: list[Listing], region: str, store: "Store", book: AddressBook, budget_s: float, rules: Rules = Rules()
) -> dict[str, dict[str, Any]]:
    """The possible bait listings among these rentals, by id, with the evidence each met."""
    rentals = [h for h in homes if h.pricePeriod == "month"]
    if not rentals:
        return {}
    facts = {h.id: _fact(h) for h in rentals}
    streets = sorted({f[0] for f in facts.values() if f[0]})
    known = await asyncio.to_thread(store.get_addresses, region, streets)
    where = {f[0]: (h.lon, h.lat) for h in rentals if (f := facts[h.id])[0]}
    todo = [s for s in streets if s not in known]
    if todo and budget_s > 0:
        gate = asyncio.Semaphore(8)

        async def one(s: str) -> tuple[str, bool | None]:
            async with gate:
                return s, await book.check(region, s, *where[s])

        tasks = [asyncio.ensure_future(one(s)) for s in todo]
        done, pending = await asyncio.wait(tasks, timeout=budget_s)
        for t in pending:
            t.cancel()
        checked = {}
        for t in done:
            if t.cancelled() or t.exception() is not None:
                if not t.cancelled():
                    log.warning("address check failed: %s", type(t.exception()).__name__)
                continue
            s, ok = t.result()
            checked[s] = ok
        if checked:
            await asyncio.to_thread(store.put_addresses, region, checked)
        known.update(checked)

    await asyncio.to_thread(
        store.put_seen,
        region,
        [(hid, f[0], f[1], f[2], f[3], f[4], None if known.get(f[0]) is None else int(known[f[0]])) for hid, f in facts.items()],
    )
    keys = sorted({f[1] for f in facts.values() if f[1]})
    groups = await asyncio.to_thread(store.word_groups, region, keys)
    zips = sorted({f[2] for f in facts.values() if f[2]})
    rents = await asyncio.to_thread(store.rents, region, zips)
    copied = {k for k, g in groups.items() if g[0] >= rules.min_copies}
    by_area: dict[tuple[str, float], list[float]] = {}
    for z, beds, price, words in rents:
        if words not in copied:
            by_area.setdefault((z, beds), []).append(price)

    out: dict[str, dict[str, Any]] = {}
    for hid, (street, words, z, beds, price) in facts.items():
        found = known.get(street) if street else None
        g = groups.get(words) if words else None
        group = bool(g and g[0] >= rules.min_copies and g[1] >= rules.min_copies and g[2] / g[1] >= rules.missing_share)
        rents_here = by_area.get((z, beds), []) if z and beds is not None else []
        median = statistics.median(rents_here) if len(rents_here) >= rules.min_rents else None
        share = price / median if price and median else None
        alone = found is False and share is not None and share < rules.cheap
        if not (group or alone):
            continue
        evidence: dict[str, Any] = {}
        if group:
            evidence["copies"] = g[0]
            evidence["copiesNotFound"] = round(g[2] / g[1], 2)
        if found is False:
            evidence["notFound"] = True
        if share is not None and share < 0.8:
            evidence["rentShare"] = round(share, 2)
        out[hid] = evidence
    return out
