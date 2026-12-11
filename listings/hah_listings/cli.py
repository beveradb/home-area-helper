"""Manual probe: `python -m hah_listings.cli probe redfin|realtor|rentcast|funda|homesnz|viewau|oikotie|homeq|bienici|sreality|daft|propertypal|boligsiden|boligportal|fotocasa|immoscout|centaline|casasapo|flatfox|city24|inmuebles24|casasyterrenos|willhaben|goplaceit|portalinmobiliario|otodom|subito|ninetynine|quintoandar|zapimoveis [--save DIR]`.

Makes one real request per channel, a pause apart, and stops at the first sign of a block.
Funda pages: `--pages N` lets it fetch up to N pages per channel (one request each, paced).
Run it from the machine the service runs on. Never used by tests or CI.
"""

from __future__ import annotations

import argparse
import asyncio
import time
import importlib
import json
import sys
from collections import Counter
from urllib.parse import quote
from pathlib import Path
from typing import Awaitable, Callable

import httpx

from .adapters.base import Blocked, SourceError
from .config import REGIONS, load_settings
from .models import Filters

# A small square of downtown Charleston, one grid cell.
DEFAULT_BBOX = "-79.95,32.75,-79.90,32.80"
# Each source's home region and a cell in it (Woerden, for Funda; central Wellington, for homes.co.nz;
# Sydney's inner west, for view.com.au; Töölö in Helsinki, for Oikotie; central Göteborg, for HomeQ;
# central Lyon, for Bien'ici; central Brno, for Sreality; central Dublin, for Daft; central Belfast, for
# PropertyPal; inner Copenhagen, for Boligsiden and BoligPortal; central Madrid, for Fotocasa; central Berlin, for ImmoScout24;
# central Lisbon, for Casa Sapo; Quarry Bay and Taikoo Shing, for Centaline; central Zürich, for Flatfox; Tallinn's old town, for City24;
# Roma, Condesa and Juárez in Mexico City, for Inmuebles24 and Casas y Terrenos; central Vienna, for willhaben;
# Providencia and Ñuñoa in Santiago, for Goplaceit and Portal Inmobiliario; central Warsaw, for Otodom; central Milan, for Subito; Ang Mo Kio, for 99.co; central São Paulo, for QuintoAndar and ZAP Imóveis);
# the US sources use the defaults above.
DEFAULT_REGION = {"funda": "nl", "homesnz": "nz", "viewau": "au", "oikotie": "fi", "homeq": "se", "bienici": "fr", "sreality": "cz",
                  "daft": "ie", "propertypal": "nir", "boligsiden": "dk", "boligportal": "dk", "fotocasa": "es", "immoscout": "de",
                  "centaline": "hk", "casasapo": "pt", "flatfox": "ch", "city24": "ee", "inmuebles24": "mx", "casasyterrenos": "mx", "willhaben": "at",
                  "goplaceit": "cl", "portalinmobiliario": "cl",
                  "otodom": "pl", "subito": "it", "ninetynine": "sg",
                  "quintoandar": "br", "zapimoveis": "br"}
REGION_BBOX = {"nl": "4.85,52.05,4.90,52.10", "nz": "174.75,-41.30,174.80,-41.25", "au": "151.15,-33.90,151.20,-33.85", "fi": "24.90,60.15,24.95,60.20", "se": "11.95,57.70,12.00,57.75", "fr": "4.80,45.75,4.85,45.80", "cz": "16.60,49.15,16.65,49.20",
               "ie": "-6.30,53.30,-6.25,53.35", "nir": "-5.95,54.55,-5.90,54.60", "dk": "12.55,55.65,12.60,55.70",
               "es": "-3.70,40.40,-3.65,40.45", "de": "13.40,52.50,13.45,52.55",
               "pt": "-9.15,38.70,-9.10,38.75", "hk": "114.20,22.25,114.25,22.30", "ch": "8.50,47.35,8.55,47.40", "ee": "24.73,59.43,24.76,59.445",
               "mx": "-99.20,19.40,-99.15,19.45", "at": "16.35,48.19,16.40,48.22",
               "cl": "-70.65,-33.45,-70.60,-33.40", "pl": "20.99,52.225,21.03,52.245",
               "it": "9.165,45.445,9.215,45.485",
               "sg": "103.80,1.35,103.85,1.40",
               "br": "-46.67,-23.57,-46.63,-23.54"}
# what a Funda page says it read from the URL: shows whether a parameter took
CRITERIA = ("offering_type", "page", "price", "bedrooms", "floor_area", "object_type", "availability")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hah_listings.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="one real request per channel to a source")
    probe.add_argument("adapter")
    probe.add_argument("--region", help="default: us-sc (each other source's own region)")
    probe.add_argument("--channel", choices=["buy", "rent", "both"], default="both")
    probe.add_argument("--bbox", help="west,south,east,north; default: one cell in the region")
    probe.add_argument("--pages", type=int, default=1, help="result pages to fetch at most (funda; each is a request)")
    probe.add_argument(
        "--transport", action="append", metavar="NAME",
        help="direct, proxyempire or firecrawl (funda, daft, propertypal, boligsiden, boligportal, fotocasa, immoscout, centaline, casasapo, flatfox, city24, inmuebles24, casasyterrenos, willhaben, goplaceit, portalinmobiliario, otodom, subito, ninetynine, quintoandar, zapimoveis; repeat for an order). Default: the settings' order"
    )
    probe.add_argument("--save", metavar="DIR", help="write each raw response body here")
    probe.add_argument("--pause", type=float, default=5.0, help="seconds between requests")
    probe.add_argument("--min-price", type=float)
    probe.add_argument("--max-price", type=float)
    probe.add_argument("--min-beds", type=int)
    probe.add_argument("--max-beds", type=int)
    probe.add_argument("--more", action="append", default=[], metavar="ID=JSON", help="a filters.json filter, e.g. garage=true")
    probe.add_argument("--extra", action="append", default=[], metavar="NAME=VALUE", help="a raw parameter added to the URL (redfin)")
    imp = sub.add_parser("import-traveltime", help="record TravelTime areas captured before the guard existed, so the same requests cost nothing")
    imp.add_argument("geojson", help="a capture_traveltime_transit.py file (<cache>/transit/refs/<region>-traveltime.geojson)")
    imp.add_argument("--db", help="the service's database (default: the settings' db)")
    return parser


TRANSPORT = {"transit": "public_transport", "bus": "bus", "train": "train"}


def import_traveltime(path: str, db: str | None) -> int:
    """Each captured area as the answer to the request the capture script sends (one search, GeoJSON),
    so asking it again through /v1/traveltime is answered from the record."""
    import json as _json

    from .config import load_settings
    from .guarded import canonical, request_key
    from .store import Store

    store = Store(db or load_settings().db)
    n = 0
    for f in _json.loads(open(path).read())["features"]:
        p = f["properties"]
        sid = f"{p['mode']}|{p['minutes']}|{p['label']}"
        body = {"arrival_searches": [{"id": sid, "coords": {"lat": p["origin"][1], "lng": p["origin"][0]},
                                      "transportation": {"type": TRANSPORT[p["mode"]]}, "arrival_time": p["arrival_time"],
                                      "travel_time": int(p["minutes"]) * 60}]}
        answer = {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": f["geometry"], "properties": {"search_id": sid}}]}
        accept = "application/geo+json"
        store.put_api_cache("traveltime", request_key("traveltime", "time-map", body, accept), "time-map", canonical(body),
                            _json.dumps(answer).encode(), accept, time.time(), f"import:{path.rsplit('/', 1)[-1]}")
        n += 1
    print(f"recorded {n} TravelTime areas ({store.api_cache_count('traveltime')} in the record)")
    return 0


def _more(pairs: list[str]) -> dict | None:
    out = {}
    for p in pairs:
        k, _, v = p.partition("=")
        try:
            out[k] = json.loads(v)
        except ValueError:
            out[k] = v
    return out or None


def summary(homes) -> list[str]:
    """What the homes say about the fields filters use, to see whether a filter took."""
    tags = Counter(t for h in homes for t in (h.tags or ()))
    lines = [f"  tags: {dict(tags.most_common(20))}"]
    for name in ("yearBuilt", "hoa", "stories", "lotSqft", "sqft", "daysOnMarket", "garage", "parking", "baths"):
        vals = sorted(v for h in homes if (v := getattr(h, name)) is not None)
        if vals:
            lines.append(f"  {name}: {len(vals)} known, {vals[0]:g} to {vals[-1]:g}")
    return lines


async def probe(args: argparse.Namespace, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> int:
    settings = load_settings()
    region_id = args.region or DEFAULT_REGION.get(args.adapter, "us-sc")
    region = REGIONS.get(region_id)
    if region is None:
        print(f"unknown region {region_id}")
        return 2
    try:
        module = importlib.import_module(f"hah_listings.adapters.{args.adapter}")
    except ModuleNotFoundError:
        print(f"unknown adapter {args.adapter}")
        return 2
    west, south, east, north = (float(v) for v in (args.bbox or REGION_BBOX.get(region_id, DEFAULT_BBOX)).split(","))
    bbox = (west, south, east, north)
    ring = [(west, south), (east, south), (east, north), (west, north), (west, south)]
    filters = Filters(
        minPrice=args.min_price, maxPrice=args.max_price, minBeds=args.min_beds, maxBeds=args.max_beds, more=_more(args.more)
    )
    extra = "".join(f"&{k}={quote(v, safe=',-')}" for k, _, v in (p.partition("=") for p in args.extra))
    channels = ["buy", "rent"] if args.channel == "both" else [args.channel]
    async with httpx.AsyncClient() as client:
        adapter = module.create(client, settings)
        if adapter is None:
            print(f"adapter {args.adapter} is not configured")
            return 2
        if getattr(adapter, "paged", False) or getattr(adapter, "whole", False):
            adapter.sleep = sleep  # its pace between pages
        if args.transport:
            if getattr(adapter, "chain", None) is None:
                print(f"adapter {args.adapter} has no transports")
                return 2
            from . import transport

            missing = [t for t in args.transport if t not in transport.available(settings)]
            if missing:
                print(f"not configured: {', '.join(missing)}")
                return 2
            await adapter.use_transports(args.transport)
        try:
            for i, channel in enumerate(channels):
                if i:
                    await sleep(args.pause)
                run = _whole if getattr(adapter, "whole", False) else _paged if getattr(adapter, "paged", False) else _one
                code = await run(adapter, args, channel, ring, bbox, filters, region, extra)
                if code:
                    return code
        finally:
            if hasattr(adapter, "aclose"):
                await adapter.aclose()
    return 0


def _report(channel: str, homes, capped: bool, box: tuple[float, float, float, float]) -> None:
    west, south, east, north = box
    inside = sum(1 for h in homes if west <= h.lon <= east and south <= h.lat <= north)
    prices = sorted(h.price for h in homes if h.price is not None)
    beds = sorted({h.beds for h in homes if h.beds is not None})
    print(f"{channel}: {len(homes)} homes, {inside} inside the box, capped={capped}")
    if prices:
        print(f"  price {prices[0]:g} to {prices[-1]:g}; beds {beds}")
    print(f"  with photo: {sum(1 for h in homes if h.photo)}")
    print("\n".join(summary(homes)))
    if homes:
        print(f"  first: {homes[0].model_dump_json()[:300]}")


async def _paged(adapter, args, channel, ring, bbox, filters, region, extra) -> int:
    """A source that pages (Funda): the whole search, at most `--pages` pages, each saved."""
    from .adapters.funda import search_state

    bodies: list[str] = []

    def keep(page: int, body: str) -> None:
        bodies.append(body)
        if args.save:
            out = Path(args.save) / f"{adapter.name}_{'rent' if channel == 'rent' else 'sale'}_p{page}.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(body)
            print(f"{channel}: saved page {page}, {len(body)} bytes, to {out}")

    adapter.max_pages, adapter.on_page, adapter.extra = max(1, args.pages), keep, extra
    print(f"{channel}: {adapter.build_url(channel, ring, filters)}")
    try:
        items, total, pages = await adapter.pages(channel, ring, filters)
        if getattr(adapter, "last_via", None):
            print(f"{channel}: fetched via {adapter.last_via}")
        homes = await adapter.place(channel, items, ring, region)
    except Blocked as exc:
        print(f"{channel}: BLOCKED ({exc}). Stopping; do not retry.")
        return 3
    except SourceError as exc:
        print(f"{channel}: error ({exc})")
        return 1
    criteria = search_state(bodies[-1]).get("criteria") or {}
    print(f"{channel}: {pages} page(s), {len(items)} results of {total}; placed {len(homes)}")
    print(f"  read from the URL: { {k: criteria.get(k) for k in CRITERIA} }")
    _report(channel, homes, total > len(items), bbox)
    return 0


async def _whole(adapter, args, channel, ring, bbox, filters, region, extra) -> int:
    """A source whose lookup takes more than one request (Daft, PropertyPal, Boligsiden, BoligPortal, Fotocasa, Casa Sapo): its
    whole search for the cell, as the service runs it, each answer saved."""
    count = [0]

    def keep(url: str, text: str) -> None:
        count[0] += 1
        print(f"{channel}: answer {count[0]}, {len(text)} characters, from {url.split('?')[0]}")
        if args.save:
            kind = "html" if text.lstrip()[:1] == "<" else "json"
            out = Path(args.save) / f"{adapter.name}_{'rent' if channel == 'rent' else 'sale'}_{count[0]}.{kind}"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text)

    adapter.on_answer = keep
    try:
        homes, capped = await adapter.search(channel, ring, bbox, filters, region)
    except Blocked as exc:
        print(f"{channel}: BLOCKED ({exc}). Stopping; do not retry.")
        return 3
    except SourceError as exc:
        print(f"{channel}: error ({exc})")
        return 1
    if getattr(adapter, "last_via", None):
        print(f"{channel}: fetched via {adapter.last_via}")
    _report(channel, homes, capped, bbox)
    return 0


async def _one(adapter, args, channel, ring, bbox, filters, region, extra) -> int:
    """One request, its body parsed."""
    try:
        if extra:
            url = adapter.build_url(channel, ring, filters, region) + extra
            print(f"{channel}: {url.split('&poly=')[0]}")
            body = await adapter.fetch(url)
        else:
            body = await adapter.raw(channel, ring, bbox, filters, region)
        if args.save:
            out = Path(args.save) / f"{adapter.name}_{'rent' if channel == 'rent' else 'sale'}.raw"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(body)
            print(f"{channel}: saved {len(body)} bytes to {out}")
        homes, capped = adapter.parse(channel, body, region)
    except Blocked as exc:
        print(f"{channel}: BLOCKED ({exc}). Stopping; do not retry.")
        return 3
    except SourceError as exc:
        print(f"{channel}: error ({exc})")
        return 1
    _report(channel, homes, capped, bbox)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "import-traveltime":
        return import_traveltime(args.geojson, args.db)
    return asyncio.run(probe(args))


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
