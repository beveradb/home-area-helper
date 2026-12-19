"""The ``cities`` step: ``towns.json``, the towns City Finder offers in a region and what it can
filter them by. The file carries its own list of criteria, so the app shows whatever a region has
(docs/DATA.md, "towns.json")."""

from __future__ import annotations

import datetime as dt
import json
import logging
import secrets
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from ..area import country_code, land_abroad, state_land
from .counts import COUNTED, band_shares, count_places, prefilter
from .towns import GhslRasters, Town, find_towns, read_town_places

log = logging.getLogger(__name__)

#: Not "cities.json": six versions hold one of those without American suburbs (2026-12-17), and the
#: CDN keeps whatever it first serves under an address for a year.
FILE = "towns.json"
#: files written beside it (``Side``), which go with it: a build that keeps the live towns keeps these too
SIDE_FILES = ("prices.json",)
OSM = {"text": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"}
GHSL = {"text": "Towns and their populations: Global Human Settlement Layer R2023A, European Commission, "
                "Joint Research Centre (CC BY 4.0), shared between the towns of OpenStreetMap (some sizes from GeoNames, CC BY 4.0)",
        "url": "https://human-settlement.emergency.copernicus.eu/"}
OURS = {"text": "homearea.info, from OpenStreetMap"}
SHARES = [0.25, 0.5, 0.75]
#: Districts OpenStreetMap maps as towns that nobody would choose instead of their city, by region.
PARTS = {
    "au": {"Canberra": ("North Canberra", "South Canberra", "Woden", "Belconnen", "Gungahlin", "Weston Creek", "Molonglo Valley", "Tuggeranong"),
           "Darwin": ("Alawa",)},
    "nz": {"Tauranga": ("Mount Maunganui", "Bayfair", "Greerton", "Bethlehem", "Welcome Bay", "Tauriko", "Pāpāmoa")},
}
#: A share of a town's people is worked out only where at least this part of them has a figure.
MIN_COVERED = 0.2

#: id, label, how it is counted, and the least a person can ask for
COUNTS = [
    ("coffee", "Independent cafés", "Cafés on OpenStreetMap, chains left out: any with a brand, or a name "
     "found five times or more in the region. The map can’t tell which ones make a good pour-over.", [1, 3, 5, 10, 25]),
    ("cafes", "Cafés", "Cafés and coffee shops on OpenStreetMap, chains included.", [1, 5, 10, 25, 50]),
    ("eating", "Restaurants, pubs and bars", "Restaurants, takeaways, pubs and bars on OpenStreetMap.", [5, 10, 25, 50, 100]),
    ("food", "Food shops", "Supermarkets, convenience shops, greengrocers and other food shops on OpenStreetMap.", [1, 5, 10, 25]),
    ("health", "Doctors and pharmacies", "Doctors’ surgeries, clinics and pharmacies on OpenStreetMap.", [1, 3, 5, 10]),
    ("schools", "Schools", "Schools of every age on OpenStreetMap.", [1, 5, 10, 25]),
    ("parks", "Parks and gardens", "Public parks, gardens, playgrounds and commons on OpenStreetMap.", [1, 5, 10, 25]),
    ("stations", "Train and metro stations", "Stations in use on OpenStreetMap. Tram and bus stops aren’t counted.", [1, 2, 5]),
]
assert {c[0] for c in COUNTS} == set(COUNTED)

#: What some regions have and others don't: said as "not available" where it's missing.
LABELS = {"walkable": "Very walkable streets", "better": "Better-off neighbourhoods", "price": "Typical house price", "gigabit": "Gigabit broadband"}


class Side(NamedTuple):
    """A file of its own beside towns.json, of more figures about one criterion (``meta["of"]``):
    ``values`` gives a dict for each town. Its own file, so a live version can be given it without its
    towns file changing (the CDN keeps a file it has served for a year)."""

    name: str
    meta: dict
    values: Callable[[list[Town]], list[dict]]


class Extra(NamedTuple):
    """A figure only some regions have. ``values`` gives one per town, None where there's none."""

    id: str
    label: str
    kind: str  # count, share, money
    unit: str | None
    how: str
    source: dict
    levels: list
    values: Callable[[list[Town]], list]
    side: Side | None = None


def region_inputs(mod):
    """``(region, a function giving its OSM extract, within)`` for any region module: a country's,
    a US state's, or one written out by hand (``gb``, ``nl``)."""
    owner = getattr(mod, "COUNTRY", None) or getattr(mod, "STATE", None) or mod
    return mod.REGION, owner.osm_pbf, getattr(owner, "within", None)


def _outline(town: Town) -> list[list[list[float]]]:
    polys = getattr(town.outline, "geoms", [town.outline])
    return [[[round(x, 4), round(y, 4)] for x, y in p.exterior.coords] for p in polys]


def _better(region_dir: Path) -> tuple[str, dict]:
    """How the neighbourhood share is worked out, in the region's own measure's words."""
    m = json.loads((region_dir / "zones-meta.json").read_text())
    ind = next((i for i in m["indicators"] if i["id"] == "overall"), {})
    how = f"The share of people in small areas in the better half on “{ind.get('label', 'the overall measure')}”."
    caution = (ind.get("words") or {}).get("caution")
    return f"{how} {caution}" if caution else how, OURS


def own_towns(region: dict, towns: list[Town], covered: list[float]) -> list[int]:
    """Which towns are the region's own: its map reaches past its border. Towns abroad are already
    gone (``land_abroad``), so this is about lines inside a country: a US state has the towns whose
    own point is inside it; Great Britain and Northern Ireland, one country to a world map, the
    towns their own small areas cover."""
    import shapely

    if region["id"].startswith("us-"):
        land = state_land(region)
        return [i for i, t in enumerate(towns) if land.contains(shapely.Point(t.lon, t.lat))]
    if region["id"] in ("gb", "nir"):
        return [i for i, c in enumerate(covered) if c >= MIN_COVERED]
    return list(range(len(towns)))


def build_cities(region: dict, pbf: Path, out_dir: Path, *, within=None, extras: list[Extra] | tuple = ()) -> dict:
    pbf = prefilter(pbf)
    towns, cells = find_towns(region["bbox"], within, read_town_places(pbf), GhslRasters(), land_abroad(region), country_code(region["id"]),
                              PARTS.get(region["id"]))
    counts = count_places(pbf, towns)
    walkable, better, covered = band_shares(out_dir, len(towns), cells)
    better = [b if c >= MIN_COVERED else None for b, c in zip(better, covered)]
    home = own_towns(region, towns, covered)
    if not home:
        raise ValueError(f"no town of {len(towns)} is in the region")
    log.info("%d of %d towns are the region's own", len(home), len(towns))
    towns, counts, walkable, better = ([x[i] for i in home] for x in (towns, counts, walkable, better))
    better_how, better_source = _better(out_dir)
    figures = [
        *(Extra(i, label, "count", None, how, OSM, levels, lambda _, i=i: [c[i] for c in counts]) for i, label, how, levels in COUNTS),
        Extra("walkable", LABELS["walkable"], "share", None, "The share of people living where the walkability score is 70 or more.",
              OURS, SHARES, lambda _: walkable),
        Extra("better", LABELS["better"], "share", None, better_how, better_source, SHARES, lambda _: better),
        *extras,
    ]
    values: list[dict] = [{} for _ in towns]
    criteria, credits = [], [GHSL]
    for f in figures:
        got = f.values(towns)
        if len(got) != len(towns):
            raise ValueError(f"{f.id}: {len(got)} figures for {len(towns)} towns")
        if all(v is None for v in got):
            continue
        for v, into in zip(got, values):
            if v is not None:
                into[f.id] = v
        criteria.append({"id": f.id, "label": f.label, "kind": f.kind, **({"unit": f.unit} if f.unit else {}),
                         "how": f.how, "source": f.source, "levels": f.levels, **({"byType": f.side.name} if f.side else {})})
        if f.source not in credits and f.source != OURS:
            credits.append(f.source)
    have = {c["id"] for c in criteria}
    doc = {
        "version": 1,
        "built": dt.datetime.now(dt.UTC).date().isoformat(),
        "criteria": criteria,
        "missing": [{"id": i, "label": label} for i, label in LABELS.items() if i not in have],
        "attribution": credits,
        "towns": [{"id": t.id, "name": t.name, "point": [round(t.lon, 5), round(t.lat, 5)], "people": t.people,
                   "outline": _outline(t), "values": v} for t, v in zip(towns, values)],
    }
    (out_dir / FILE).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    for f in figures:
        if f.side and f.id in have:
            write_side(f.side, towns, out_dir)
    log.info("%s: %d towns, %d criteria, %.2f MB", FILE, len(towns), len(criteria), (out_dir / FILE).stat().st_size / 1e6)
    return doc


def write_side(side: Side, towns: list[Town], out_dir: Path) -> dict:
    got = side.values(towns)
    if len(got) != len(towns):
        raise ValueError(f"{side.name}: {len(got)} entries for {len(towns)} towns")
    doc = {"version": 1, "built": dt.datetime.now(dt.UTC).date().isoformat(), **side.meta,
           "towns": {t.id: v for t, v in zip(towns, got) if v}}
    (out_dir / side.name).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    log.info("%s: %d towns", side.name, len(doc["towns"]))
    return doc


def live_file(region_id: str, name: str = FILE) -> bytes | None:
    """The live version's ``towns.json`` (or a file beside it), or None where it has none."""
    import requests

    from ..publish import PUBLIC_URL
    from ..sources import USER_AGENT

    with requests.Session() as s:
        s.headers["User-Agent"] = USER_AGENT
        index = s.get(f"{PUBLIC_URL}/regions.json", timeout=60)
        index.raise_for_status()
        entry = next((r for r in index.json()["regions"] if r["id"] == region_id), None)
        if entry is None:
            return None
        # asked past the CDN, which would keep a 404 for the plain address
        r = s.get(f"{PUBLIC_URL}/{entry['path']}/{name}", params={"fresh": secrets.token_hex(6)}, timeout=120)
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.content


def build_step_or_keep(mod, out_dir: Path) -> None:
    """The step inside a whole build: when it fails, or gives what ``hah validate`` would refuse,
    the live version's towns stand in and the build goes on. A fault in City Finder mustn't hold
    back a region's roads and timetables. The DEGRADED line becomes a GitHub issue (refresh.yml)."""
    from ..validate import MAX_CITIES_BYTES, MAX_DROP

    live: bytes | None = None
    try:
        live = live_file(mod.REGION["id"])
    except Exception as e:  # noqa: BLE001 - only the fallback is lost
        log.warning("couldn't read the live %s: %s", FILE, e)
    try:
        towns = len(build_step(mod, out_dir)["towns"])
        before = len(json.loads(live)["towns"]) if live else 0
        if not towns or towns < before * (1 - MAX_DROP):
            raise ValueError(f"{towns} towns, {before} live")
        size = len(zlib.compress((out_dir / FILE).read_bytes(), 9))
        if size > MAX_CITIES_BYTES:
            raise ValueError(f"{size:,} bytes compressed, limit {MAX_CITIES_BYTES:,}")
    except Exception as e:  # noqa: BLE001 - whatever it was, the region is worth more than its towns
        log.exception("the cities step failed")
        for name in (FILE, *SIDE_FILES):
            (out_dir / name).unlink(missing_ok=True)
        if live:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / FILE).write_bytes(live)
            for name in SIDE_FILES:
                try:
                    side = live_file(mod.REGION["id"], name)
                except Exception as e:  # noqa: BLE001 - the towns still stand without it
                    log.warning("couldn't read the live %s: %s", name, e)
                    side = None
                if side:
                    (out_dir / name).write_bytes(side)
        log.error("DEGRADED cities: %s; %s", str(e).splitlines()[0] if str(e) else type(e).__name__,
                  "kept the live version's" if live else "published without City Finder")


def build_step(mod, out_dir: Path) -> dict:
    """The step for a region module; ``city_extras()`` on it gives the figures only it has."""
    region, pbf, within = region_inputs(mod)
    extras = mod.city_extras() if hasattr(mod, "city_extras") else ()
    return build_cities(region, pbf(), out_dir, within=within, extras=extras)
