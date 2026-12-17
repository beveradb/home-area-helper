"""Assemble a region's manifest.json from the per-step metadata files in its output dir."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import jsonschema

from .find import FIND_META
from .cities.build import FILE as TOWNS_FILE
from .geocode import NEAR_META, names_split

SCHEMA = json.loads((Path(__file__).parent / "manifest.schema.json").read_text())

MODES = {
    "walk": {"label": "Walk", "enabled": True},
    "cycle": {"label": "Cycle", "enabled": True},
    "drive": {"label": "Drive", "enabled": True},
    "bus": {"label": "Bus", "enabled": False, "note": "No timetables for this here"},
    "coach": {"label": "Coach", "enabled": False, "note": "No timetables for this here"},
    "train": {"label": "Train, Tube & tram", "enabled": False, "note": "No timetables for this here"},
    "transit": {"label": "Any public transport", "enabled": False, "note": "No timetables for this here"},
}


MAX_FEED_CREDITS = 8

#: Where a region's feeds come from, by the host of the file's address: a catalogue's mirror or a
#: hub that republishes other people's timetables. The folded "N more" credit line says where those
#: feeds really came from (until 2026-12-11 it said "via the Mobility Database" for every region,
#: France's transport.data.gouv.fr and Poland's mkuran.pl included). A host not listed here is the
#: publisher's own (or its supplier's: Remix, Trillium): "from their own sites".
FEED_HUBS: dict[str, tuple[str, str]] = {
    "mobilitydatabase.org": ("via the Mobility Database", "https://mobilitydatabase.org"),
    "transport.data.gouv.fr": ("from transport.data.gouv.fr", "https://transport.data.gouv.fr"),
    "data.gouv.fr": ("from transport.data.gouv.fr", "https://transport.data.gouv.fr"),
    "hdtp.codeandomexico.org": ("via Codeando México's transport data hub", "https://hdtp.codeandomexico.org"),
    "dtpr.gob.cl": ("from the División de Transporte Público Regional", "https://dtpr.gob.cl"),
    "mkuran.pl": ("via mkuran.pl", "https://mkuran.pl/gtfs/"),
    "data.odt.org.pl": ("via ODT", "https://data.odt.org.pl"),
    "zbiorkom.live": ("via zbiorkom.live", "https://zbiorkom.live"),
    "kasznia.net": ("via kasznia.net", "https://kasznia.net"),
    "busone.app": ("via BusOne", "https://busone.app"),
}
OWN_SITES = "from their own sites"


def feed_hub(url: str) -> tuple[str, str | None]:
    """Where a feed's file came from: ``(words, link)`` of the hub its address is on, else its
    publisher's own site (no link: there is one per publisher)."""
    from urllib.parse import urlparse

    host = (urlparse(url).hostname or "").lower()
    for hub, words in FEED_HUBS.items():
        if host == hub or host.endswith("." + hub):
            return words
    return OWN_SITES, None


def _feed_credits(feeds: list[dict], credited: frozenset[str] | set[str] = frozenset()) -> list[dict]:
    """Credit lines for a region's timetables: one per publisher, the largest first. A US state's
    hundred-odd agencies would swamp the panel, so past ``MAX_FEED_CREDITS`` the rest are one line
    that says where they came from (``FEED_HUBS``; every feed is still listed in
    transit-meta.json); feeds under a licence that asks for credit (ODbL: Flix) are always named.
    ``credited``: ids of feeds the region's own attribution already credits (a line with
    ``"feeds"``, ``build_manifest``): no second line for them."""
    seen: dict[str, dict] = {}
    for f in sorted(feeds, key=lambda f: -f.get("connections", 0)):
        if f.get("connections", 0) > 0 and f.get("id") not in credited:
            seen.setdefault(f["name"], f)
    named = list(seen.values())
    if len(named) <= MAX_FEED_CREDITS:
        return [{"text": _feed_text(f), "url": f["url"]} for f in named]
    top = named[:MAX_FEED_CREDITS] + [f for f in named[MAX_FEED_CREDITS:] if "ODbL" in f.get("licence", "") or f.get("credit")]
    folded = [f for f in named if f not in top]
    by_hub: dict[tuple[str, str | None], int] = {}
    for f in folded:
        hub = feed_hub(f["url"])
        by_hub[hub] = by_hub.get(hub, 0) + 1
    hubs = sorted(by_hub.items(), key=lambda kv: (kv[0][1] is None, -kv[1]))  # hubs first, the biggest first
    # "…, via the Mobility Database" from one place; "…: 9 via mkuran.pl, 7 from their own sites" from several
    where = f", {hubs[0][0][0]}" if len(hubs) == 1 else ": " + ", ".join(f"{n} {words}" for (words, _), n in hubs)
    text = f"Timetables: {len(folded)} more transit agencies' published GTFS{where}"
    link = next((url for (_, url), _ in hubs if url), None)
    return [*({"text": _feed_text(f), "url": f["url"]} for f in top), {"text": text, **({"url": link} if link else {})}]


def _feed_text(f: dict) -> str:
    """A feed's credit line; with what its terms ask to be shown, when they do (``Feed.credit``)."""
    if not f.get("credit"):
        return f"Timetables: {f['name']}"
    dates = ", ".join([*([f"updated {f['updated']}"] if f.get("updated") else []),
                       *([f"valid to {f['validTo']}"] if f.get("validTo") else [])])
    return f"Timetables: {f['name']}{f' ({dates})' if dates else ''}. {f['credit']}"


def check(manifest: dict) -> None:
    """The schema, and what it can't say: an ``area`` is a closed ring."""
    jsonschema.validate(manifest, SCHEMA)
    area = manifest.get("area")
    if area is not None and area[0] != area[-1]:
        raise ValueError("manifest area must be a closed ring: its first corner repeated last")


def _closed(ring: list[list[float]]) -> list[list[float]]:
    ring = [[float(x), float(y)] for x, y in ring]
    return ring if ring[0] == ring[-1] else [*ring, ring[0]]


def _read(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"{path} missing: run the step that produces it first")
    return json.loads(path.read_text())


def build_manifest(out_dir: Path, region: dict, *, version: str | None = None, tuning: dict | None = None,
                   portals: list[str], attribution: list[dict], locale: str = "en-GB", postcode: str = "uk",
                   listings: dict | None = None, state: dict | None = None, language: str | None = None,
                   home_links: list[dict] | None = None, mode_labels: dict[str, str] | None = None,
                   postcode_format: dict | None = None, country_names: list[str] | None = None) -> dict:
    """``locale`` picks the app's spelling and terms, ``postcode`` how it reads postcode-like
    input (``uk``, ``us-zip``, ``nl``; ``pattern``: as ``postcode_format`` describes, see
    ``regions/country.py``; ``none``: the region has no postcode points), ``country_names`` what
    people write for the country at the end of an address, ``language`` the language addresses are written in where it
    isn't English (``nl``: the number after the street), ``listings`` the in-site listings service, if the region has one.
    A ``region`` clipped to a ring (``area``, see ``area.py``) publishes it, so the app accepts a
    place only where there is data; one clipped to its ``bbox`` has no ``area``."""
    zones = _read(out_dir / "zones-meta.json")
    roads = _read(out_dir / "roads" / "roads-meta.json")
    basemap = _read(out_dir / "basemap" / "basemap-meta.json")
    walk_meta = out_dir / "walkability-meta.json"  # optional: regions can ship without it
    walk = json.loads(walk_meta.read_text()) if walk_meta.exists() else None
    transit_meta = out_dir / "transit-meta.json"  # optional: public transport timetables (transit.py)
    transit = json.loads(transit_meta.read_text()) if transit_meta.exists() else None
    modes = {m: dict(v) for m, v in MODES.items()}
    for m, label in (mode_labels or {}).items():
        modes[m]["label"] = label
    if transit:
        for m, cats in transit["modes"].items():
            modes[m] = {"label": modes[m]["label"], "enabled": True}
        for m in ("bus", "coach", "train", "transit"):
            if m not in transit["modes"]:
                modes[m] = {"label": modes[m]["label"], "enabled": False, "note": "No timetables for this here"}
        credited = {fid for a in attribution for fid in a.get("feeds", ())}
        attribution = [*attribution, *_feed_credits(transit["feeds"], credited)]
    # a region's own credit line may say which feeds it credits (``"feeds"``): build-only, not published
    attribution = [{k: v for k, v in a.items() if k != "feeds"} for a in attribution]
    # City Finder's file, made by this build or restored from the live version (a timetable refresh)
    cities_file = out_dir / TOWNS_FILE
    cities = json.loads(cities_file.read_text()) if cities_file.exists() else None
    if cities:
        attribution = [*attribution, *(a for a in cities["attribution"] if a["text"] not in {b["text"] for b in attribution})]
    manifest = {
        "id": region["id"],
        "name": region["name"],
        "version": version or dt.date.today().isoformat(),
        "builtAt": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        "bbox": region["bbox"],
        **({"area": _closed(region["area"])} if region.get("area") else {}),
        "defaultView": region["defaultView"],
        "units": region["units"],
        "locale": locale,
        "arriveBy": "09:00",
        "modes": modes,
        "roads": {m: {"z": v["z"], "maxSpeedMs": v["maxSpeedMs"]} for m, v in roads.items()},
        "tuning": tuning or {},
        **({"transit": {"stops": "transit/stops.bin", "date": transit["date"], "windowStartS": transit["windowStartS"],
                        "windowS": transit["windowS"], "trips": transit["trips"],
                        "layers": [{k: layer[k] for k in ("id", "z", "maxSpeedMs", "cats")} for layer in transit["layers"]],
                        "modes": transit["modes"]}} if transit else {}),
        "zones": {"file": "zones.pmtiles", **{k: zones[k] for k in ("layer", "minzoom", "maxzoom", "indicators", "nations", "decileNote")},
                  # said beside a criterion in use, where the region's zone data stops at a border
                  **({"coverageNote": zones["coverageNote"]} if zones.get("coverageNote") else {})},
        **({"walkability": {k: walk[k] for k in ("file", "layer", "minzoom", "maxzoom", "step", "note")}} if walk else {}),
        **({"cities": {"file": cities_file.name, "count": len(cities["towns"])}} if cities else {}),
        "geocode": {"postcodes": "geocode/pc/{outward}.json", "names": "geocode/names/{key}.json",
                    # two-letter keys too big for one shard: looked up by a word's first three letters
                    **({"namesSplit": split} if (split := names_split(out_dir / "geocode" / "names")) else {}),
                    "postcode": postcode,
                    **({"postcodeFormat": postcode_format} if postcode_format else {}),
                    **({"language": language} if language else {}),
                    **({"countryNames": country_names} if country_names else {}),
                    **({"state": state} if state else {}),
                    **({"near": NEAR_META} if (out_dir / "geocode" / "near").is_dir() else {}),
                    **({"find": FIND_META} if (out_dir / "geocode" / "find" / "keys").is_dir() else {}),
                    **({"admin": "geocode/admin.json"} if (out_dir / "geocode" / "admin.json").is_file() else {})},
        # (`more`: a large country's basemap is several files, each a band of zooms)
        "basemap": {k: basemap[k] for k in ("file", "glyphs", "sprite", "maxzoom", "more") if k in basemap},
        "portals": portals,
        # rough links (a circle or box around an area) for finding homes where no site takes its shape
        **({"homeLinks": home_links} if home_links else {}),
        **({"listings": listings} if listings else {}),
        "attribution": attribution,
    }
    check(manifest)
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return manifest
