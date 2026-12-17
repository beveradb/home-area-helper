"""Great Britain (England, Wales, Scotland)."""

from __future__ import annotations

import json
from pathlib import Path

from ..sources import Source, fetch
from ..zones.boundaries import fetch_lsoa21, iter_features, scotland_dz2011
from ..zones.build import join_features, write_pmtiles, zones_meta
from ..zones.readers import read_england_iod2025, read_scotland_simd2020v2, read_wales_wimd2025

REGION = {
    "id": "gb",
    "name": "Great Britain",
    "bbox": [-8.7, 49.8, 1.8, 60.9],
    "defaultView": {"center": [-2.5, 54.0], "zoom": 5.3},
    "units": "imperial",
}

IOD2025 = Source(
    key="zones/iod2025_file7.csv",
    url="https://assets.publishing.service.gov.uk/media/691ded56d140bbbaa59a2a7d/"
    "File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv",
    licence="OGL v3",
    attribution="English Indices of Deprivation 2025, Ministry of Housing, Communities and Local Government",
)
WIMD2025 = Source(
    key="zones/wimd2025_ranks.csv",
    url="https://api.stats.gov.wales/v1/9706edd9-73ad-4902-bb12-7ccd7038626e/download/csv",
    licence="OGL v3",
    attribution="Welsh Index of Multiple Deprivation 2025, Welsh Government",
)
SIMD2020V2 = Source(
    key="zones/simd2020v2_ranks.xlsx",
    url="https://www.gov.scot/binaries/content/documents/govscot/publications/statistics/2020/01/"
    "scottish-index-of-multiple-deprivation-2020-ranks-and-domain-ranks/documents/"
    "scottish-index-of-multiple-deprivation-2020-ranks-and-domain-ranks/"
    "scottish-index-of-multiple-deprivation-2020-ranks-and-domain-ranks/govscot%3Adocument/"
    "SIMD%2B2020v2%2B-%2Branks.xlsx",
    licence="OGL v3",
    attribution="Scottish Index of Multiple Deprivation 2020v2, Scottish Government",
    manual="gov.scot blocks scripted downloads. Open "
    "https://www.gov.scot/publications/scottish-index-of-multiple-deprivation-2020v2-ranks/ "
    "in a browser and download 'SIMD 2020v2 - ranks' (xlsx).",
)
BOUNDARY_SOURCES = [
    {
        "name": "LSOA (Dec 2021) Boundaries EW BFE V10",
        "licence": "OGL v3",
        "attribution": "Office for National Statistics; contains OS data © Crown copyright and database right",
    },
    {
        "name": "Data Zone Boundaries 2011",
        "licence": "OGL v3",
        "attribution": "Scottish Government; contains OS data © Crown copyright and database right",
    },
]


def build_zones(out_dir: Path) -> dict:
    eng = read_england_iod2025(fetch(IOD2025))
    wal = read_wales_wimd2025(fetch(WIMD2025))
    sco = read_scotland_simd2020v2(fetch(SIMD2020V2))
    ew = {**eng, **wal}

    def features():
        yield from join_features(iter_features(fetch_lsoa21()), ew, "LSOA21CD", "LSOA21NM")
        yield from join_features(iter_features(scotland_dz2011()), sco, "DataZone", "Name")

    out_dir.mkdir(parents=True, exist_ok=True)
    counts = write_pmtiles(features(), out_dir / "zones.pmtiles")
    expected = {"eng": len(eng), "wal": len(wal), "sco": len(sco)}
    if dict(counts) != expected:
        raise RuntimeError(f"zones missing boundaries: wrote {dict(counts)}, expected {expected}")
    sources = [
        {"name": s.attribution, "licence": s.licence, "url": s.url} for s in (IOD2025, WIMD2025, SIMD2020V2)
    ] + BOUNDARY_SOURCES
    meta = zones_meta(counts, sources)
    (out_dir / "zones-meta.json").write_text(json.dumps(meta, indent=1))
    return meta


OSM_GB = Source(
    key="osm/great-britain-latest.osm.pbf",
    url="https://download.geofabrik.de/europe/great-britain-latest.osm.pbf",
    licence="ODbL 1.0",
    attribution="© OpenStreetMap contributors",
)


def osm_pbf() -> Path:
    """The GB extract, or HAH_OSM_PBF (e.g. a county extract) for quick development builds."""
    import os

    override = os.environ.get("HAH_OSM_PBF")
    return Path(override) if override else fetch(OSM_GB)


def build_roads(out_dir: Path) -> dict:
    from ..roads.build import build_roads as _build

    return _build(osm_pbf(), out_dir)


def build_walkability(out_dir: Path) -> dict:
    from ..walkability.build import build_walkability as _build

    return _build(osm_pbf(), out_dir, tuple(REGION["bbox"]))


CODEPOINT_OPEN = Source(
    key="geocode/codepo_gb.zip",
    url="https://api.os.uk/downloads/v1/products/CodePointOpen/downloads?area=GB&format=CSV&redirect",
    licence="OGL v3",
    attribution="Contains OS data © Crown copyright and database right; Code-Point Open",
)

ATTRIBUTION = [
    {"text": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"},
    {"text": "Protomaps", "url": "https://protomaps.com"},
    {"text": "English Indices of Deprivation 2025 (MHCLG, OGL v3)",
     "url": "https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025"},
    {"text": "Welsh Index of Multiple Deprivation 2025 (Welsh Government, OGL v3)",
     "url": "https://www.gov.wales/welsh-index-multiple-deprivation"},
    {"text": "Scottish Index of Multiple Deprivation 2020v2 (Scottish Government, OGL v3)",
     "url": "https://www.gov.scot/collections/scottish-index-of-multiple-deprivation-2020/"},
    {"text": "Contains ONS and OS data © Crown copyright and database right (OGL v3)"},
    {"text": "Contains Royal Mail data © Royal Mail copyright and database right (Code-Point Open)"},
    {"text": "Walkability: homearea.info's own score from OpenStreetMap (ODbL), calibrated against Walk Score® in Austin, TX"},
]
PORTALS = ["zoopla", "rightmove", "onthemarket"]


def build_geocode(out_dir: Path) -> dict:
    import json as _json

    from ..admin import AdminAreas
    from ..find import build_find
    from ..geocode import build_postcodes, write_gazetteer, write_near
    from ..sources import cache_dir

    pc = build_postcodes(fetch(CODEPOINT_OPEN), out_dir)
    # one pass for the gazetteer's places and the index of everything else (find.py)
    # counties and unitary authorities (6), districts and metropolitan boroughs (8)
    entries, found = build_find(osm_pbf(), out_dir, cache_dir() / "find", admin=AdminAreas((6, 8), show_level=6))
    names = write_gazetteer(entries, out_dir)
    meta = {**pc, **names, **found, **write_near(entries, out_dir)}
    (out_dir / "geocode" / "geocode-meta.json").write_text(_json.dumps(meta, indent=1))
    return meta


def build_basemap(out_dir: Path) -> dict:
    from ..basemap import build_basemap as _build

    # z12 keeps the archive under Cloudflare's 512 MB edge-cache limit (z13 is ~750 MB, which the
    # edge then served as full 200 responses to range requests); MapLibre over-zooms beyond it.
    return _build(out_dir, REGION["bbox"], "gb", maxzoom=12)


# Public transport (docs/DATA-SOURCES.md, "Transit feeds"): every bus, coach, tram, Tube, DLR and
# ferry from the Bus Open Data Service (OGL; Scotland and Wales through Traveline), and National Rail
# (with the Overground and the Elizabeth line) from planarnetwork's GTFS of the Rail Delivery Group's
# timetable, the "national rail only" variant that leaves out the Tube and buses BODS already has.
# Andrew registered for the Rail Data Marketplace on 2026-12-06: Network Rail's own OGL timetable can
# replace it once approved.
BODS = Source(
    key="transit/gb/bods-all.zip",
    url="https://data.bus-data.dft.gov.uk/timetable/download/gtfs-file/all/",
    licence="OGL v3",
    attribution="Bus Open Data Service, Department for Transport (OGL)",
)
RAIL = Source(
    key="transit/gb/rail-gtfs.zip",
    url="https://github.com/planarnetwork/gb-transit/releases/latest/download/gtfs-national-rail-only.zip",
    licence="Rail Delivery Group timetable data (DTD), converted by planarnetwork/gb-transit; terms not stated for reuse",
    attribution="National Rail timetable: Rail Delivery Group, via planarnetwork/gb-transit",
)


def build_transit(out_dir: Path) -> dict:
    from ..transit import Feed, build_transit as _build

    return _build(out_dir, [Feed("bods", BODS), Feed("rail", RAIL)], country="GB", subdiv="ENG",
                  region_tz="Europe/London", bbox=tuple(REGION["bbox"]))


def build_manifest(out_dir: Path) -> dict:
    import json as _json

    from ..manifest import build_manifest as _build

    tuning_file = Path(__file__).with_name("gb_tuning.json")
    tuning = _json.loads(tuning_file.read_text()) if tuning_file.exists() else {}
    return _build(out_dir, REGION, tuning=tuning, portals=PORTALS, attribution=ATTRIBUTION)


def city_extras() -> list:
    """What City Finder has here beyond every region's criteria (hah/cities/extras.py)."""
    from ..cities.extras import land_registry_prices, ofcom_gigabit

    return [land_registry_prices(CODEPOINT_OPEN), ofcom_gigabit(CODEPOINT_OPEN)]
