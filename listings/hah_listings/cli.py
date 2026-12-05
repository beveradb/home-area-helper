"""Manual probe: `python -m hah_listings.cli probe redfin|realtor|rentcast [--save DIR]`.

Makes one real request per channel, a pause apart, and stops at the first sign of a block.
Run it from the machine the service runs on. Never used by tests or CI.
"""

from __future__ import annotations

import argparse
import asyncio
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


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hah_listings.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="one real request per channel to a source")
    probe.add_argument("adapter")
    probe.add_argument("--region", default="us-sc")
    probe.add_argument("--channel", choices=["buy", "rent", "both"], default="both")
    probe.add_argument("--bbox", default=DEFAULT_BBOX, help="west,south,east,north")
    probe.add_argument("--save", metavar="DIR", help="write each raw response body here")
    probe.add_argument("--pause", type=float, default=5.0, help="seconds between requests")
    probe.add_argument("--min-price", type=float)
    probe.add_argument("--max-price", type=float)
    probe.add_argument("--min-beds", type=int)
    probe.add_argument("--max-beds", type=int)
    probe.add_argument("--more", action="append", default=[], metavar="ID=JSON", help="a filters.json filter, e.g. garage=true")
    probe.add_argument("--extra", action="append", default=[], metavar="NAME=VALUE", help="a raw parameter added to the URL (redfin)")
    return parser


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
    region = REGIONS.get(args.region)
    if region is None:
        print(f"unknown region {args.region}")
        return 2
    try:
        module = importlib.import_module(f"hah_listings.adapters.{args.adapter}")
    except ModuleNotFoundError:
        print(f"unknown adapter {args.adapter}")
        return 2
    west, south, east, north = (float(v) for v in args.bbox.split(","))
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
        for i, channel in enumerate(channels):
            if i:
                await sleep(args.pause)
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
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    return asyncio.run(probe(args))


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
