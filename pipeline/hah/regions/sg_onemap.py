"""Singapore's current buildings and postal codes from OneMap's search (2026-12-11).

OneMap (Singapore Land Authority) has no bulk download of its address register. Its search
(``/api/common/elastic/search``, a token from a free account) answers a six-digit postal code with
every building that has it: block or house number, road, building name, postal code and position.
So the register is read one postal code at a time, politely: at most ``RATE_PER_MIN`` calls a minute
(OneMap allows 250), every raw answer kept, one JSON line per code, so a stopped harvest carries on
where it was. A shorter prefix is no use: the search is fuzzy there ("5601" matches bus stops and
house numbers too) and stops at 100 results.

The codes asked for are every code we know of: the 2020 copy of the register (``sg.ONEMAP``), HDB's
blocks, GeoNames, and the postal codes OpenStreetMap gives buildings in Singapore. A building whose
code is in none of them (a private development since 2020 with no OSM address) is not found.

The finished file (``HARVEST``) goes to the S3 source cache (``hah cloud cache push``): a build reads
it and never calls OneMap. To make it again: ``uv run python -m hah.regions.sg_onemap harvest``
with the account's ``SINGAPORE_ONEMAP_EMAIL`` and ``SINGAPORE_ONEMAP_PASSWORD`` set: a fresh token
(they last three days) is asked for at the start (``/api/auth/post/getToken``) and again whenever
one is refused. ``SINGAPORE_ONEMAP_TOKEN`` alone works until it expires.

Terms: OneMap's Terms of Use and the Singapore Open Data Licence for its data (read 2026-12-11):
attribution "OneMap, Singapore Land Authority".
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Iterable, Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir

log = logging.getLogger(__name__)

SEARCH = "https://www.onemap.gov.sg/api/common/elastic/search"
TOKEN = "https://www.onemap.gov.sg/api/auth/post/getToken"
RATE_PER_MIN = 220

#: the harvest as kept in the cache (one JSON line per postal code asked for, gzipped)
HARVEST = Source(
    key="sg/onemap-search-2026-12.jsonl.gz",
    url="https://www.onemap.gov.sg/api/common/elastic/search",
    licence="OneMap Terms of Use; data under the Singapore Open Data Licence (Singapore Land Authority)",
    attribution="OneMap, Singapore Land Authority (search by postal code, December 2026)",
    manual="Made by `uv run python -m hah.regions.sg_onemap harvest` (needs SINGAPORE_ONEMAP_TOKEN), "
           "then `hah cloud cache push sg/onemap-search-2026-12.jsonl.gz`.",
)


def valid_code(code: str) -> bool:
    return len(code) == 6 and code.isdigit()


class Client:
    """OneMap's search, paced, with the token refreshed from an account login when there is one."""

    def __init__(self, token: str, email: str = "", password: str = "", *, session=None, rate_per_min: int = RATE_PER_MIN,
                 sleep=time.sleep, clock=time.monotonic):
        self.token, self.email, self.password = token, email, password
        self.s = session or requests.Session()
        self.gap = 60.0 / rate_per_min
        self.sleep, self.clock = sleep, clock
        self.last = -1e9
        self.calls = 0
        self.lock = threading.Lock()

    def _get(self, params: dict) -> requests.Response:
        # the pace is shared by every worker: each call takes the next free slot
        with self.lock:
            slot = max(self.last + self.gap, self.clock())
            self.last = slot
            self.calls += 1
        wait = slot - self.clock()
        if wait > 0:
            self.sleep(wait)
        return self.s.get(SEARCH, params=params, timeout=60,
                          headers={"Authorization": self.token, "User-Agent": USER_AGENT})

    def refresh_token(self) -> bool:
        if not (self.email and self.password):
            return False
        r = self.s.post(TOKEN, json={"email": self.email, "password": self.password}, timeout=60,
                        headers={"User-Agent": USER_AGENT})
        try:
            tok = (r.json() or {}).get("access_token") if r.ok else None
        except ValueError:
            tok = None
        if tok:
            self.token = tok
            return True
        return False

    def page(self, code: str, page: int = 1) -> dict:
        params = {"searchVal": code, "returnGeom": "Y", "getAddrDetails": "Y", "pageNum": page}
        for attempt in range(8):
            try:
                r = self._get(params)
            except requests.RequestException as e:
                log.warning("%s: %s; again in a moment", code, e)
                self.sleep(10 + 10 * attempt)
                continue
            if r.status_code == 401:
                if self.refresh_token():
                    continue
                raise PermissionError("OneMap refused the token (expired?): set SINGAPORE_ONEMAP_EMAIL and "
                                      "SINGAPORE_ONEMAP_PASSWORD so a new one can be asked for")
            if r.status_code == 429:  # over the limit: wait out the minute
                self.sleep(65)
                continue
            if r.status_code >= 500:
                self.sleep(10 + 10 * attempt)
                continue
            r.raise_for_status()
            return r.json()
        raise RuntimeError(f"OneMap: no answer for {code} after 8 tries")

    def code(self, code: str) -> dict:
        """Every result for ``code`` (all pages), as one record."""
        first = self.page(code)
        results = list(first.get("results") or [])
        for p in range(2, int(first.get("totalNumPages") or 1) + 1):
            results += self.page(code, p).get("results") or []
        return {"code": code, "found": first.get("found"), "results": results}


def done_codes(path: Path) -> set[str]:
    if not path.exists():
        return set()
    out = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                out.add(json.loads(line)["code"])
            except (ValueError, KeyError):
                continue  # a line cut short when a harvest was stopped
    return out


def harvest(codes: Iterable[str], partial: Path, client: Client, *, workers: int = 1, progress_every: int = 2000) -> int:
    """Ask for every code not yet in ``partial`` (JSON lines), appending each answer. Returns how
    many were asked. ``workers`` calls can be in flight at once (OneMap answers in about half a
    second); the pace stays the client's."""
    done = done_codes(partial)
    todo = sorted({c for c in codes if valid_code(c)} - done)
    log.info("%d codes to ask for (%d already done)", len(todo), len(done))
    partial.parent.mkdir(parents=True, exist_ok=True)
    # a harvest stopped mid-line: start on a new line, or the first answer is lost with the cut one
    cut = partial.exists() and partial.stat().st_size > 0 and partial.read_bytes()[-1:] != b"\n"
    with partial.open("a", encoding="utf-8") as f, ThreadPoolExecutor(max(1, workers)) as pool:
        if cut:
            f.write("\n")
        for i, rec in enumerate(pool.map(client.code, todo), 1):
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            if i % 100 == 0:
                f.flush()
            if i % progress_every == 0:
                log.info("%d / %d", i, len(todo))
    return len(todo)


def finish(partial: Path, dest: Path) -> Path:
    """The partial file, gzipped into its cache place (atomically)."""
    tmp = dest.with_name(dest.name + ".partial")
    with partial.open("rb") as src, gzip.open(tmp, "wb") as out:
        out.write(src.read())
    tmp.replace(dest)
    return dest


def records(path: Path) -> Iterator[dict]:
    """Every building in a harvest: OneMap's result rows (``BLK_NO``, ``ROAD_NAME``, ``BUILDING``,
    ``POSTAL``, ``LATITUDE``, ``LONGITUDE``…), once each. A result whose postal code is not the one
    asked for (the search is fuzzy: a bus stop's number, a house number) is left out, as is one with
    no postal code."""
    seen = set()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            for r in rec.get("results") or []:
                code = str(r.get("POSTAL") or "").strip()
                if code != rec.get("code"):
                    continue
                key = (code, r.get("BLK_NO"), r.get("ROAD_NAME"), r.get("BUILDING"))
                if key in seen:
                    continue
                seen.add(key)
                yield r


def asked(path: Path) -> set[str]:
    """Every postal code a harvest asked OneMap for (answered or not)."""
    out = set()
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            try:
                out.add(json.loads(line)["code"])
            except (ValueError, KeyError):
                continue
    return out


def osm_postcodes(pbf: Path, bbox: list[float]) -> set[str]:
    """Six-digit ``addr:postcode`` values on OSM's objects inside ``bbox``."""
    import osmium

    out = set()
    for o in osmium.FileProcessor(str(pbf)):
        pc = o.tags.get("addr:postcode")
        if pc and valid_code(pc.strip()):
            out.add(pc.strip())
    return out


def known_codes(osm: set[str] | None = None) -> set[str]:
    """Every postal code we know of: the 2020 register, HDB's blocks, GeoNames (and OSM's, if given)."""
    from . import sg

    codes = {str(r.get("POSTAL") or "").strip() for r in sg.onemap_records()}
    codes |= {code for _b, code, _st, _x, _y in sg.hdb_blocks()}
    codes |= {code for code, _x, _y in sg.read_geonames_postcodes(sg.fetch(sg.GEONAMES_SG), sg.BBOX)}
    codes |= osm or set()
    return {c for c in codes if valid_code(c)}


def client_from_env(**kw) -> Client:
    """A client with a fresh token from the account login when it is set, else the fixed token."""
    client = Client(os.environ.get("SINGAPORE_ONEMAP_TOKEN", ""), os.environ.get("SINGAPORE_ONEMAP_EMAIL", ""),
                    os.environ.get("SINGAPORE_ONEMAP_PASSWORD", ""), **kw)
    if client.email and client.password:
        if not client.refresh_token():
            log.warning("OneMap refused the account login; trying the fixed token")
    if not client.token:
        sys.exit("set SINGAPORE_ONEMAP_EMAIL and SINGAPORE_ONEMAP_PASSWORD (or SINGAPORE_ONEMAP_TOKEN)")
    return client


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="python -m hah.regions.sg_onemap")
    sub = ap.add_subparsers(dest="cmd", required=True)
    h = sub.add_parser("harvest", help="ask OneMap for every known postal code (resumable)")
    h.add_argument("--osm-codes", type=Path, help="a file of extra postal codes, one a line (e.g. from OSM)")
    h.add_argument("--only", type=Path, help="ask for only these codes (a file, one a line): the gap-fill")
    h.add_argument("--limit", type=int, help="ask for at most this many codes (a trial)")
    h.add_argument("--finish", action="store_true", help="when done, gzip into the cache place")
    h.add_argument("--workers", type=int, default=3, help="calls in flight at once (the pace stays RATE_PER_MIN)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    client = client_from_env()
    extra = set(args.osm_codes.read_text().split()) if args.osm_codes else set()
    codes = sorted(set(args.only.read_text().split())) if args.only else sorted(known_codes(extra))
    if args.limit:
        codes = codes[: args.limit]
    partial = cache_dir() / (HARVEST.key.removesuffix(".gz") + ".partial")
    harvest(codes, partial, client, workers=args.workers)
    if args.finish:
        log.info("written %s", finish(partial, cache_dir() / HARVEST.key))


if __name__ == "__main__":
    main()
