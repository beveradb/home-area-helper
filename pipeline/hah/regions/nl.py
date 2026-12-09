"""The Netherlands: the first metric, non-English region (2026-12-05).

The whole European Netherlands, as one region (Andrew, 2026-12-04: whole countries; English
only). Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "Netherlands".

- Neighbourhoods: the Leefbaarometer 2024 per CBS buurt (``zones/leefbaarometer.py``), with the
  Leefbaarometer's own buurt boundaries (the 14,574 land buurten of CBS's 2024 map). CC0.
- Roads, places, walkability: OpenStreetMap's Netherlands extract from openstreetmap.fr (Geofabrik's
  crawled at 0.5 kB/s on 2026-12-05), which reaches a few kilometres over the borders, clipped to
  the region's box. Like Texas and California, the region doesn't take in the neighbouring
  countries' extracts.
- Addresses and postcodes: the BAG (Kadaster via PDOK, CC0); postcodes at the middle of their
  addresses (``geocode.build_nl_postcodes``).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import Source, cache_dir, fetch
from ..zones.boundaries import iter_features
from ..zones.build import join_features, write_pmtiles
from ..zones.leefbaarometer import NATION, leefbaarometer_meta, read_scores

REGION = {
    "id": "nl",
    "name": "Netherlands",
    "bbox": [3.2, 50.7, 7.3, 53.7],
    "defaultView": {"center": [5.3, 52.2], "zoom": 6.8},
    "units": "metric",
}
LOCALE = "en-GB"
ROADS_PROFILE = "nl"

LBM_SCORES = Source(
    key="nl/lbm-2024-scores.zip",
    url="https://www.leefbaarometer.nl/resources/open-data-leefbaarometer-meting-2024.zip",
    licence="CC0 1.0",
    attribution="Leefbaarometer 3.0, meting 2024, Ministerie van Binnenlandse Zaken en Koninkrijksrelaties",
)
LBM_GEOMETRY = Source(
    key="nl/lbm-2024-geometry.zip",
    url="https://www.leefbaarometer.nl/resources/geometrie-lbm3-2024.zip",
    licence="CC0 1.0",
    attribution="Leefbaarometer 3.0 geometry (CBS buurten 2024), Ministerie van Binnenlandse Zaken en Koninkrijksrelaties",
)
OSM_NL = Source(
    key="osm/netherlands-osmfr.osm.pbf",
    url="https://download.openstreetmap.fr/extracts/europe/netherlands-latest.osm.pbf",
    licence="ODbL 1.0",
    attribution="© OpenStreetMap contributors",
)
BAG = Source(
    key="nl/bag-light.gpkg",
    url="https://service.pdok.nl/kadaster/bag/atom/downloads/bag-light.gpkg",
    licence="CC0 1.0",
    attribution="Basisregistratie Adressen en Gebouwen (BAG), Kadaster, via PDOK",
)
# Public transport: OVapi's national GTFS (every Dutch operator: NS and international trains, buses,
# trams, metros, ferries). CC0 apart from shapes (ODbL) and the fare tables (CC BY-NC-ND), which the
# transit step doesn't read. OVapi asks for an identifying User-Agent (sources.USER_AGENT).
GTFS_NL = Source(
    key="transit/nl/gtfs-nl.zip",
    url="https://gtfs.ovapi.nl/nl/gtfs-nl.zip",
    licence="CC0 1.0 (stops, routes, trips, times)",
    attribution="OVapi / Stichting OpenGeo, from the operators' NDOV data (CC0)",
)
# Two municipalities are held out of the index for the search corpus (app/corpus/search/README.md):
# Deventer (a city of 100,000) and Westerwolde (rural, in Groningen: dozens of villages).
ADDRESS_POINTS = AddressPoints(source=BAG, schema="bag",
                               hold_out={"bronhouder_identificatie": frozenset({"0150", "1950"})})

# Funda takes the drawn area as an encoded polyline, longitude first (`custom_area`; tested in Chrome
# 2026-12-06, docs/DATA-SOURCES.md): the app's link builder is `fundaUrl` in engine/src/portals.ts
PORTALS = ["funda"]
# Homes on the map: the listings service reads Funda's web search (listings/hah_listings/adapters/funda.py;
# docs/DATA-SOURCES.md). `source` names the filter catalogue's source for the app (sourceFor).
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "funda"}
ATTRIBUTION = [
    {"text": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"},
    {"text": "Protomaps", "url": "https://protomaps.com"},
    {"text": "Leefbaarometer 2024 (Ministerie van BZK, CC0). homearea.info ranks its scores into tenths; "
     "the ministry doesn't endorse this site.", "url": "https://www.leefbaarometer.nl"},
    {"text": "Neighbourhood boundaries: CBS and Kadaster (Wijk- en Buurtkaart 2024), via the Leefbaarometer"},
    {"text": "Addresses and postcodes: BAG, Kadaster (CC0), via PDOK", "url": "https://www.pdok.nl"},
    {"text": "Walkability: homearea.info's own score from OpenStreetMap (ODbL), calibrated against Walk Score® in Austin, TX"},
]


def _member(src: Source, suffix: str, dest_key: str) -> Path:
    """One file of a downloaded zip (the member whose name ends with ``suffix``), copied into the cache once."""
    dest = cache_dir() / dest_key
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    zipped = fetch(src)
    with zipfile.ZipFile(zipped) as z:
        # (the published zips carry macOS's "__MACOSX/._name" copies of each file: not the file)
        names = [n for n in z.namelist() if n.lower().endswith(suffix.lower()) and not n.startswith("__MACOSX/")]
        if len(names) != 1:
            raise RuntimeError(f"{zipped}: expected one member ending {suffix!r}, found {names}")
        tmp = dest.with_name(dest.name + ".partial")
        with z.open(names[0]) as fin, open(tmp, "wb") as fout:
            shutil.copyfileobj(fin, fout)
        tmp.replace(dest)
    return dest


def buurt_scores() -> Path:
    return _member(LBM_SCORES, "scores buurten 2002-2024.csv", "nl/lbm-buurten-2002-2024.csv")


def buurt_boundaries() -> Path:
    """The Leefbaarometer's buurt polygons in WGS84, as GeoJSON lines (made once with ogr2ogr)."""
    out = cache_dir() / "nl/lbm-buurt-2024.geojsonseq"
    if out.exists() and out.stat().st_size > 0:
        return out
    gpkg = _member(LBM_GEOMETRY, "buurt 2024.gpkg", "nl/lbm-buurt-2024.gpkg")
    tmp = out.with_name(out.name + ".partial")
    subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), str(gpkg), "-t_srs", "EPSG:4326",
                    "-select", "bu_code,bu_naam", "-lco", "COORDINATE_PRECISION=6"], check=True)
    tmp.replace(out)
    return out


def build_zones(out_dir: Path) -> dict:
    data = read_scores(buurt_scores())
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = write_pmtiles(join_features(iter_features(buurt_boundaries()), data, "bu_code", "bu_naam"),
                           out_dir / "zones.pmtiles")
    if counts[NATION] != len(data):
        raise RuntimeError(f"zones missing boundaries: wrote {counts[NATION]} of {len(data)} scored buurten")
    sources = [{"name": s.attribution, "licence": s.licence, "url": s.url} for s in (LBM_SCORES, LBM_GEOMETRY)]
    meta = leefbaarometer_meta(counts[NATION], sources)
    (out_dir / "zones-meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def osm_pbf() -> Path:
    """The Netherlands extract clipped to the region's box (boundaries that cross its edge kept
    whole, so the country and its provinces are complete), or HAH_OSM_PBF (a province, say) for
    quick development builds."""
    from ..area import Area
    from ..roads.extract import merge_and_clip

    override = os.environ.get("HAH_OSM_PBF")
    if override:
        return Path(override)
    dest = cache_dir() / "nl/nl-clipped.osm.pbf"
    if dest.exists() and dest.stat().st_size > 0:
        return dest  # like every cached source: delete it to rebuild from a fresh extract
    w, s, e, n = REGION["bbox"]
    box = Area([[w, s], [e, s], [e, n], [w, n]]).write(cache_dir() / "nl/nl-box.geojson")
    return merge_and_clip([fetch(OSM_NL)], REGION["bbox"], dest, polygon=box)


def build_roads(out_dir: Path) -> dict:
    from ..roads.build import build_roads as _build

    return _build(osm_pbf(), out_dir, profile=ROADS_PROFILE)


def build_walkability(out_dir: Path) -> dict:
    from ..walkability.build import build_walkability as _build

    return _build(osm_pbf(), out_dir, tuple(REGION["bbox"]))


def build_geocode(out_dir: Path) -> dict:
    # looked up on the module at call time, so tests can stub every source
    from .. import address_points
    from ..admin import AdminAreas
    from ..find import build_find
    from ..geocode import build_nl_postcodes, write_gazetteer, write_near

    # the country (3: the European Netherlands; level 2, also "Nederland", is the whole Kingdom),
    # provinces (4) and municipalities (8); the province is shown ("Hengelo, Overijssel" and
    # "Hengelo, Gelderland"); places over the border rank after those at home
    admin = AdminAreas((3, 4, 8), show_level=4, home="Nederland")
    # HAH_NO_ADDRESS_POINTS=1 builds without the BAG at all (no addresses, no postcodes): what
    # OpenStreetMap alone gives, to compare
    tally: dict = {}
    if os.environ.get("HAH_NO_ADDRESS_POINTS"):
        points, held, pcs = [], 0, build_nl_postcodes([], out_dir)
    else:
        # every postcode, the held-out municipalities' too (postcodes are their own search, and
        # the answer key's addresses are graded on street and number): read whole, then let go
        every = address_points.read_points(AddressPoints(source=BAG, schema="bag"), REGION["bbox"])[0]
        pcs = build_nl_postcodes(every, out_dir)
        del every
        points, held = address_points.read_points(ADDRESS_POINTS, REGION["bbox"], tally)
    entries, found = build_find(osm_pbf(), out_dir, cache_dir() / "find", admin=admin, points=points)
    found["addressPointsHeldOut"] = held
    if tally:
        found["addressPoints"] = tally  # rows in the box and kept: validate.check_shortfalls
    names = write_gazetteer(entries, out_dir)
    meta = {**pcs, **names, **found, **write_near(entries, out_dir)}
    (out_dir / "geocode" / "geocode-meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def build_basemap(out_dir: Path) -> dict:
    from ..basemap import build_basemap as _build

    return _build(out_dir, REGION["bbox"], "nl", maxzoom=13)


def build_transit(out_dir: Path) -> dict:
    from ..transit import Feed, build_transit as _build

    return _build(out_dir, [Feed("ovapi", GTFS_NL)], country="NL", region_tz="Europe/Amsterdam", bbox=tuple(REGION["bbox"]))


def build_manifest(out_dir: Path) -> dict:
    from ..manifest import build_manifest as _build

    # no tuning file: engine defaults. Dutch driving speeds are unmeasured (docs/ACCURACY.md).
    return _build(out_dir, REGION, tuning={}, portals=PORTALS, attribution=ATTRIBUTION, locale=LOCALE,
                  postcode="nl", language="nl", listings=LISTINGS,
                  mode_labels={"train": "Train, metro & tram"})
