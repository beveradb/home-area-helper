"""What every US state region shares. A state's own module (``us_sc.py``, ``us_nc.py``,
``us_tx.py``) is one :class:`UsState`: its id and name, Census FIPS code, zone code, extent (a
``bbox``, or an ``area`` ring whose bounds become the bbox), default view, the Geofabrik extracts
the extent touches, its address points if it publishes them, and the credit line for those.

The ACS tables, the ZIP gazetteer, the Census address ranges, the wording and the listings
service are national, so they live here. Adding a state: ``docs/ADDING-A-REGION.md``; sources
and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from ..address_points import AddressPoints
from ..area import Area
from ..roads.extract import merge_and_clip
from ..sources import Source, cache_dir, fetch
from ..zones import acs
from ..zones.build import join_features, write_pmtiles

PORTALS: list[str] = []  # no US portal takes a drawn area in a link; homes come from the listings service
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["buy", "rent"]}
LOCALE = "en-US"

# Rough links for the "can't fetch homes right now" fallback (app/src/components/HomesFallback.tsx):
# Redfin takes a box, not a drawn shape, in a state page's URL (tested in Chrome 2026-12-06: Texas
# rentals 3,586 and homes for sale 884 in a box over Austin; `user-poly` and `poly` were dropped).
# Zillow showed a human check and Realtor.com a 429 to the automated browser: untested.
REDFIN_BOX = "viewport={north}:{south}:{east}:{west}"


def home_links(state_name: str) -> list[dict]:
    """Redfin's box links for a state ("North Carolina" → /state/North-Carolina/…)."""
    slug = state_name.replace(" ", "-")
    return [
        {"name": "Redfin: homes to rent", "url": f"https://www.redfin.com/state/{slug}/rentals/filter/{REDFIN_BOX}", "shape": "box"},
        {"name": "Redfin: homes for sale", "url": f"https://www.redfin.com/state/{slug}/filter/{REDFIN_BOX}", "shape": "box"},
    ]
ROADS_PROFILE = "us"

ZCTA_GAZETTEER = Source(
    key="us/2026_Gaz_zcta_national.zip",
    url="https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip",
    licence=acs.CENSUS_LICENCE,
    attribution="U.S. Census Bureau, 2026 Gazetteer Files (ZIP Code Tabulation Areas)",
)

NATIONAL_ATTRIBUTION = [
    {"text": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"},
    {"text": "Protomaps", "url": "https://protomaps.com"},
    {"text": f"U.S. Census Bureau, {acs.PERIOD} American Community Survey 5-Year Estimates and {acs.VINTAGE} "
     "Cartographic Boundary Files. Index calculated by homearea.info; not endorsed by the Census Bureau.",
     "url": "https://www.census.gov/programs-surveys/acs"},
    {"text": "Walkability: homearea.info's own score from OpenStreetMap (ODbL), calibrated against Walk Score® in Austin, TX"},
    {"text": "Address ranges: U.S. Census Bureau, TIGER/Line Shapefiles", "url": "https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html"},
]


def osm_extract(name: str) -> Source:
    """A Geofabrik US state extract, by Geofabrik's name for the state ("north-carolina")."""
    return Source(
        key=f"us/{name}-latest.osm.pbf",
        url=f"https://download.geofabrik.de/north-america/us/{name}-latest.osm.pbf",
        licence="ODbL 1.0",
        attribution="© OpenStreetMap contributors",
    )


@dataclass
class UsState:
    id: str  # "us-nc"
    name: str  # "North Carolina"
    fips: str  # Census state code: picks the ACS rows and the boundary file
    code: str  # the zones' "nation" code in the tileset and manifest, and the abbreviation in search
    default_view: dict
    extracts: list[str]  # Geofabrik extracts the extent touches: the state first, then its neighbours
    # The extent: the state plus about 30 miles. A ``bbox``, or an ``area`` ring (``hah/area.py``)
    # when the state's rectangle takes in cities far from it; the ring's bounds are then the bbox.
    bbox: list[float] | None = None
    area: list[list[float]] | None = None
    address_points: AddressPoints | None = None
    address_points_credit: dict | None = None  # its line in the app's "Data sources" panel
    basemap_max_zoom: int = 13
    portals: list[str] = field(default_factory=lambda: list(PORTALS))
    listings: dict = field(default_factory=lambda: dict(LISTINGS))

    def __post_init__(self) -> None:
        self.clip = Area(self.area) if self.area else None
        if self.clip is not None:
            if self.bbox is not None:
                raise ValueError(f"{self.id}: give a bbox or an area, not both (the area's bounds are the bbox)")
            self.bbox = self.clip.bbox
        if self.bbox is None:
            raise ValueError(f"{self.id}: needs a bbox or an area")
        if (self.address_points is None) != (self.address_points_credit is None):
            raise ValueError(f"{self.id}: address points and their credit line go together")

    # ---- what the build, the app and the tests read ----------------------------------------------
    @property
    def region(self) -> dict:
        r = {"id": self.id, "name": self.name, "bbox": self.bbox}
        if self.area:
            r["area"] = self.area  # published in the manifest: the app takes a place only inside it
        return {**r, "defaultView": self.default_view, "units": "imperial"}

    @property
    def osm_extracts(self) -> list[Source]:
        return [osm_extract(n) for n in self.extracts]

    @property
    def attribution(self) -> list[dict]:
        return NATIONAL_ATTRIBUTION + ([self.address_points_credit] if self.address_points_credit else [])

    @property
    def within(self):
        """``within(lon, lat)`` for the area, or None when the region is its bbox."""
        return self.clip.contains if self.clip is not None else None

    def steps(self):
        """The build steps, in the order a state module exposes them to ``hah build``."""
        return (self.build_zones, self.build_roads, self.build_walkability, self.build_geocode, self.build_basemap,
                self.build_manifest)

    # ---- the build ---------------------------------------------------------------------------
    def osm_pbf(self) -> Path:
        """The state's extract merged with its neighbours' and clipped to the region's area or bbox
        (roads, places and walkability all read it), or HAH_OSM_PBF for quick development builds."""
        override = os.environ.get("HAH_OSM_PBF")
        if override:
            return Path(override)
        dest = cache_dir() / f"us/{self.id}-buffered.osm.pbf"
        if dest.exists() and dest.stat().st_size > 0:
            return dest  # like every cached source: delete it to rebuild from fresh extracts
        pbfs = [fetch(s) for s in self.osm_extracts]
        if self.clip is None:
            return merge_and_clip(pbfs, self.bbox, dest)
        ring = self.clip.write(cache_dir() / f"us/{self.id}-area.geojson")
        return merge_and_clip(pbfs, self.bbox, dest, polygon=ring)

    def build_zones(self, out_dir: Path) -> dict:
        data = acs.acs_index(self.fips, self.code)
        out_dir.mkdir(parents=True, exist_ok=True)
        counts = write_pmtiles(join_features(acs.iter_block_groups(self.fips), data, "GEOID"), out_dir / "zones.pmtiles")
        if counts[self.code] != len(data):
            raise RuntimeError(f"zones missing boundaries: wrote {counts[self.code]} of {len(data)} scored block groups")
        sources = [
            {"name": f"U.S. Census Bureau, {acs.PERIOD} American Community Survey 5-Year Estimates (tables "
             + ", ".join(t.upper() for t in acs.TABLES) + ")", "licence": acs.CENSUS_LICENCE,
             "url": acs.ACS_URL.format(vintage=acs.VINTAGE, table="<table>")},
            {"name": acs.boundary_source(self.fips).attribution, "licence": acs.CENSUS_LICENCE,
             "url": acs.boundary_source(self.fips).url},
        ]
        meta = acs.hardship_meta(self.code, self.name, counts[self.code], sources)
        (out_dir / "zones-meta.json").write_text(json.dumps(meta, indent=1))
        return meta

    def build_roads(self, out_dir: Path) -> dict:
        from ..roads.build import build_roads as _build

        return _build(self.osm_pbf(), out_dir, profile=ROADS_PROFILE)

    def build_walkability(self, out_dir: Path) -> dict:
        from ..walkability.build import build_walkability as _build

        return _build(self.osm_pbf(), out_dir, tuple(self.bbox))

    def build_geocode(self, out_dir: Path) -> dict:
        # looked up on the module at call time, so tests can stub every source
        from .. import address_points, tiger
        from ..admin import AdminAreas
        from ..find import build_find
        from ..geocode import build_zip_codes, write_gazetteer, write_near

        within = self.within
        zips = build_zip_codes(fetch(ZCTA_GAZETTEER), out_dir, self.bbox, within=within)
        # states (4) and counties (6); places outside the home state rank after those in it
        admin = AdminAreas((4, 6), show_level=6, home=self.name)
        # address points, where the state publishes them; HAH_NO_ADDRESS_POINTS=1 builds without (to compare)
        if self.address_points is None or os.environ.get("HAH_NO_ADDRESS_POINTS"):
            points, held = [], 0
        else:
            points, held = address_points.read_points(self.address_points, self.bbox)
        # Census address ranges place house numbers OSM doesn't map ("612 Joan St"); one pass over
        # the extract for the gazetteer's places and the index of everything else (find.py)
        ranges = tiger.read_ranges(self.bbox, within=within)
        entries, found = build_find(self.osm_pbf(), out_dir, cache_dir() / "find", ranges=ranges, admin=admin,
                                    points=points, within=within)
        found["addressPointsHeldOut"] = held
        names = write_gazetteer(entries, out_dir)
        meta = {**zips, **names, **found, **write_near(entries, out_dir)}
        (out_dir / "geocode" / "geocode-meta.json").write_text(json.dumps(meta, indent=1))
        return meta

    def build_basemap(self, out_dir: Path) -> dict:
        from ..basemap import build_basemap as _build

        return _build(out_dir, self.bbox, self.id, maxzoom=self.basemap_max_zoom)

    def build_manifest(self, out_dir: Path) -> dict:
        from ..manifest import build_manifest as _build

        # no tuning file: engine defaults. US driving speeds are unmeasured (docs/ACCURACY.md).
        return _build(out_dir, self.region, tuning={}, portals=self.portals, attribution=self.attribution,
                      locale=LOCALE, postcode="us-zip", listings=self.listings,
                      state={"name": self.name, "abbr": self.code.upper()}, home_links=home_links(self.name))
