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

# Public transport (docs/DATA-SOURCES.md, "Transit feeds"): every active GTFS feed in the Mobility
# Database whose area touches the state's box (so commuter lines from the next state come too), read
# from the database's public mirror; plus FlixBus and Greyhound, whose own feed is fresher.
MOBILITY_CATALOGUE = Source(
    key="transit/us/feeds_v2.csv",
    url="https://files.mobilitydatabase.org/feeds_v2.csv",
    licence="Mobility Database catalogue (MobilityData)",
    attribution="Mobility Database",
)
FLIX_US = Source(
    key="transit/us/flix-us.zip",
    url="https://gtfs.gis.flix.tech/gtfs_generic_us.zip",
    licence="ODbL 1.0 (as catalogued)",
    attribution="FlixBus and Greyhound timetables (Flix)",
)


@dataclass(frozen=True)
class PublisherFeed:
    """An agency's feed read from its own site, for every region whose box meets ``box``."""

    id: str
    url: str
    box: tuple[float, float, float, float]  # w, s, e, n: the agency's service area
    name: str
    licence: str = "not stated"
    credit: str | None = None  # a statement its terms require shown (transit.Feed.credit)
    # its own file ends before the build's day too: read on the same weekday inside its dates
    # (transit.Feed.same_weekday), until the agency publishes the next
    same_weekday: bool = False
    replaces: tuple[str, ...] = ()  # catalogue entries it stands in for


# Agencies the Mobility Database has only stale copies of (entries marked inactive, or ending before
# the build's day), while the agency publishes its own (docs/handoff/2026-12-09-transit-gaps-handoff.md:
# the plausibility check found their cities without service). Checked 2026-12-09.
PUBLISHER_FEEDS: list[PublisherFeed] = [
    # (to 2027-03-06) Terms: https://www.ridemcts.com/policies/developer-terms
    PublisherFeed("mcts", "https://kamino.mcts.org/gtfs/google_transit.zip", (-88.15, 42.84, -87.8, 43.2),
                  "Milwaukee County Transit System",
                  "MCTS developer terms (https://www.ridemcts.com/policies/developer-terms): revocable licence to redistribute",
                  credit="homearea.info is not sponsored or operated by MTS or MCTS.", replaces=("mdb-2127", "mdb-1318")),
    PublisherFeed("indygo", "https://realtime.indygo.net/InfoPoint/gtfs-zip.ashx", (-86.35, 39.6, -85.95, 39.95), "IndyGo", replaces=("mdb-1237", "ntd-50050")),  # to 2027-02-13
    PublisherFeed("suntran", "https://GTFS-RT.suntran.com/TMGTFSRealTimeWebService/Static/SunTranGTFS.zip",
                  (-111.15, 32.0, -110.7, 32.45), "Sun Tran (Tucson)", replaces=("mdb-2354",)),  # to 2027-02-13
    PublisherFeed("psta", "https://psta.net/latest/google_transit.zip", (-82.9, 27.6, -82.6, 28.2),
                  "Pinellas Suncoast Transit Authority", replaces=("mdb-326",)),  # to 2027-06-05
    PublisherFeed("rrmetro", "https://gtfs.rrmetro.cadavl.com/RRMETRO/GTFS/GTFS_RRMETRO.zip", (-92.5, 34.6, -92.1, 34.9),
                  "Rock Region METRO", replaces=("mdb-2264",)),  # to 2027-03-18
    PublisherFeed("wrta", "https://gtfs.wrta.cadavl.com/WRTA/GTFS/GTFS_WRTA.zip", (-72.1, 42.0, -71.5, 42.5),
                  # (a rolling file: from the day it's fetched, 2026-12-09, to 2027-03-09. A service day
                  # chosen a day earlier, for the other feeds, found no WRTA bus: read inside its own)
                  "Worcester Regional Transit Authority", same_weekday=True, replaces=("mdb-432",)),
    PublisherFeed("gta", "https://trackmygta.com/gtfs", (-79.95, 35.95, -79.65, 36.2), "Greensboro Transit Agency",
                  replaces=("mdb-615",)),
    # FAX's own host (gis4u.fresno.gov/downloads/zip/fax_gtfs.zip, Transitland's current URL) answers
    # neither the Mac nor the AWS builders (2026-12-09 and 12-10): the Mobility Database's last copy,
    # to 2026-11-01, read on a Tuesday inside it, rather than no buses in Fresno
    PublisherFeed("fax", "https://files.mobilitydatabase.org/mdb-90/latest.zip", (-119.95, 36.65, -119.6, 36.95),
                  "Fresno Area Express", same_weekday=True, replaces=("mdb-90",)),
    # Stale at the publisher too, on 2026-12-09: read on the nearest Tuesday inside their dates
    PublisherFeed("marta", "https://itsmarta.com/google_transit_feed/google_transit.zip", (-84.67, 33.43, -84.08, 34.11),
                  "MARTA", same_weekday=True, replaces=("mdb-368",)),  # 2026-08-22 to 2026-12-11
    PublisherFeed("mmt", "https://coloradosprings.gov/document/googletransit.zip", (-104.93, 38.72, -104.7, 39.0),
                  "Mountain Metro Transit (Colorado Springs)", same_weekday=True, replaces=("mdb-2356",)),  # to 2026-10-24
    PublisherFeed("ometro", "https://www.ometro.com/wp-content/uploads/GTFSRT/google_transit.zip",
                  (-96.2, 41.14, -95.8, 41.35), "Omaha Metro", same_weekday=True, replaces=("mdb-2261",)),  # to 2026-12-12
]


def us_feeds(bbox: list[float], catalogue: Path | None = None) -> list:
    """GTFS feeds for a US region: active Mobility Database feeds whose box meets ``bbox`` (Amtrak's
    covers the country), each read from the database's mirror; and Flix's own US feed."""
    import csv

    from ..transit import FEED_MAX_AGE_DAYS, Feed

    w, s, e, n = bbox
    rows = csv.DictReader(open(catalogue or fetch(MOBILITY_CATALOGUE, max_age_days=FEED_MAX_AGE_DAYS), newline="", encoding="utf-8"))
    feeds = []
    for r in rows:
        if r["data_type"] != "gtfs" or r["location.country_code"] != "US" or r["redirect.id"]:
            continue
        if r["status"] not in ("active", "future", ""):
            continue
        if any(x in r["provider"] for x in ("Flixbus", "FlixBus", "Greyhound")):
            continue  # Flix's own feed instead
        try:
            bs, bn = float(r["location.bounding_box.minimum_latitude"]), float(r["location.bounding_box.maximum_latitude"])
            bw, be = float(r["location.bounding_box.minimum_longitude"]), float(r["location.bounding_box.maximum_longitude"])
        except ValueError:
            continue  # no box: the database hasn't read the feed
        if bw > e or be < w or bs > n or bn < s:
            continue
        url = r["urls.latest"] or r["urls.direct_download"]
        if not url:
            continue
        name = r["provider"].split(",")[0].strip() + (f" ({r['name']})" if r["name"] else "")
        feeds.append(Feed(r["id"], Source(key=f"transit/us/{r['id']}.zip", url=url,
                                          licence=r["urls.license"] or "not stated",
                                          attribution=name), max_age_days=FEED_MAX_AGE_DAYS))
    replaced = {r for p in PUBLISHER_FEEDS for r in p.replaces}
    feeds = [f for f in feeds if f.id not in replaced]
    for p in PUBLISHER_FEEDS:
        fw, fs, fe, fn = p.box
        if not (fw > e or fe < w or fs > n or fn < s):
            feeds.append(Feed(p.id, Source(key=f"transit/us/{p.id}.zip", url=p.url, licence=p.licence, attribution=p.name),
                              credit=p.credit, same_weekday=p.same_weekday, max_age_days=FEED_MAX_AGE_DAYS))
    feeds.append(Feed("flix-us", FLIX_US, coach=True, max_age_days=FEED_MAX_AGE_DAYS))
    return feeds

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


def state_boundaries(same_day_as: Path) -> Path | None:
    """Every state's boundary, whole, from all the Geofabrik US extracts in the cache that were cut
    on the same day as ``same_day_as`` (a state's own extract): one small file (3 MB for all 49).

    A state's extract does not always hold its own boundary complete (Georgia's and Wyoming's
    don't, 2026-12-07: some of the ways along their lines are only in a neighbour's extract), so a
    region built from a state and the neighbours its margin reaches could not say that Valdosta is
    in Georgia unless Georgia's other neighbours were merged in too. With every state's extract in
    the cache this file has all of them; with only a few, as many as those can complete."""
    import shutil
    import subprocess

    from ..roads.extract import snapshot

    if shutil.which("osmium") is None:
        return None
    day = snapshot(same_day_as)
    if not day:
        return None  # not a dated Geofabrik extract (a development file)
    extracts = sorted(p for p in (cache_dir() / "us").glob("*-latest.osm.pbf") if snapshot(p) == day)
    # one file per day of extracts: Alaska's fetched on another day must not replace the lower 48's
    dest = cache_dir() / f"us/us-state-boundaries-{day[:10]}.osm.pbf"
    if dest.exists() and dest.stat().st_size > 0 and all(dest.stat().st_mtime >= p.stat().st_mtime for p in extracts):
        return dest
    import tempfile

    # its own folder: two states building at once may both find the file missing
    parts = Path(tempfile.mkdtemp(prefix="us-state-boundaries.", dir=dest.parent))
    try:
        for p in extracts:
            subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", str(parts / p.name), str(p), "r/admin_level=4"],
                           check=True, capture_output=True)
        tmp = parts / "all.tmp.osm.pbf"
        subprocess.run(["osmium", "merge", "--overwrite", "-o", str(tmp), *(str(parts / p.name) for p in extracts)],
                       check=True, capture_output=True)
        tmp.replace(dest)
    finally:
        shutil.rmtree(parts, ignore_errors=True)
    return dest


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
    # the state's clock, for timetables written in another one (most of Texas is Central)
    timezone: str = "America/New_York"
    # what the state's rail is called ("Train, subway & light rail" in New York)
    train_label: str = "Train & light rail"
    portals: list[str] = field(default_factory=lambda: list(PORTALS))
    listings: dict = field(default_factory=lambda: dict(LISTINGS))
    # county-level areas never shown beside a result; the state is shown instead (AdminAreas.hide)
    admin_hide: tuple[str, ...] = ()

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

    def build_transit(self, out_dir: Path) -> dict:
        from ..transit import build_transit as _build

        return _build(out_dir, us_feeds(self.bbox), country="US", subdiv=self.code.upper(),
                      region_tz=self.timezone, bbox=tuple(self.bbox))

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
        # every state's boundary whole, so a town over the line knows its state ("Valdosta, GA")
        whole = state_boundaries(pbfs[0])
        if whole is not None:
            pbfs.append(whole)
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
        admin = AdminAreas((4, 6), show_level=6, home=self.name, hide=self.admin_hide)
        # address points, where the state publishes them; HAH_NO_ADDRESS_POINTS=1 builds without (to compare)
        tally: dict = {}
        if self.address_points is None or os.environ.get("HAH_NO_ADDRESS_POINTS"):
            points, held = [], 0
        else:
            points, held = address_points.read_points(self.address_points, self.bbox, tally)
        # Census address ranges place house numbers OSM doesn't map ("612 Joan St"); one pass over
        # the extract for the gazetteer's places and the index of everything else (find.py)
        ranges = tiger.read_ranges(self.bbox, within=within)
        entries, found = build_find(self.osm_pbf(), out_dir, cache_dir() / "find", ranges=ranges, admin=admin,
                                    points=points, within=within)
        found["addressPointsHeldOut"] = held
        if tally:
            found["addressRows"] = tally  # rows in the box and kept: validate.check_shortfalls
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
                      state={"name": self.name, "abbr": self.code.upper()}, home_links=home_links(self.name),
                      mode_labels={"coach": "Intercity bus", "train": self.train_label, "transit": "Any public transit"})
