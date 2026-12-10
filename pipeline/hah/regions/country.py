"""What every country that is one region shares (2026-12-08): the build steps, with the country's
own parts handed in. ``UsState`` (``us_state.py``) does this for US states; the Netherlands
(``nl.py``) was written out by hand first and is the worked example of each step.

A country's module is one :class:`Country` and its sources::

    COUNTRY = Country(id="ie", name="Ireland", bbox=[...], default_view={...}, osm=[OSM_IE],
                      profile="ie", admin_levels=(2, 5, 6), show_level=6, home="Ireland",
                      zones=build_zones, postcode=PostcodeFormat(...), postcodes=rows, ...)
    REGION = COUNTRY.region
    build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()

What stays the country's own work: its neighbourhood measure (``zones``: a function writing
``zones.pmtiles`` and ``zones-meta.json``; ``zones/index.py`` has the shared parts), its address
register if it publishes one (a schema in ``address_points.py``), and its homes
(``docs/DATA-SOURCES.md``, "Homes for a new region").
"""

from __future__ import annotations

import csv
import io
import json
import os
import zipfile
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from ..address_points import AddressPoints
from ..area import Area
from ..sources import Source, cache_dir, fetch

OSM_ATTRIBUTION = {"text": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"}
PROTOMAPS_ATTRIBUTION = {"text": "Protomaps", "url": "https://protomaps.com"}
WALKABILITY_ATTRIBUTION = {"text": "Walkability: homearea.info's own score from OpenStreetMap (ODbL), "
                           "calibrated against Walk Score® in Austin, TX"}

MOBILITY_CATALOGUE = Source(
    key="transit/feeds_v2.csv",
    url="https://files.mobilitydatabase.org/feeds_v2.csv",
    licence="Mobility Database catalogue (MobilityData)",
    attribution="Mobility Database",
)


def geofabrik(path: str, key: str | None = None) -> Source:
    """A Geofabrik extract by its path ("europe/ireland-and-northern-ireland")."""
    return Source(key=key or f"osm/{path.split('/')[-1]}-latest.osm.pbf",
                  url=f"https://download.geofabrik.de/{path}-latest.osm.pbf",
                  licence="ODbL 1.0", attribution="© OpenStreetMap contributors")


def geonames_postcodes(country: str, *, full: bool = False) -> Source:
    """GeoNames' postal codes for a country (CC BY 4.0): the last resort for postcode points, where
    the country publishes none of its own. ``full`` for the countries whose whole codes are in a
    separate file (CA, GB, NL)."""
    name = f"{country}_full.csv" if full else country
    return Source(key=f"geonames/{name}.zip", url=f"https://download.geonames.org/export/zip/{name}.zip",
                  licence="CC BY 4.0", attribution="GeoNames postal codes")


GEONAMES_ATTRIBUTION = {"text": "Postcode points: GeoNames (CC BY 4.0)", "url": "https://www.geonames.org"}


def read_geonames_postcodes(zipped: Path, bbox: list[float] | None = None) -> Iterator[tuple[str, float, float]]:
    """``(code, lon, lat)`` for each row of a GeoNames postal code file (tab-separated: country,
    code, place, three levels of admin name and code, latitude, longitude, accuracy)."""
    with zipfile.ZipFile(zipped) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".txt") and "readme" not in n.lower()]
        for name in names:
            for row in csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
                try:
                    code, lat, lon = row[1].strip(), float(row[9]), float(row[10])
                except (IndexError, ValueError):
                    continue
                if not code or (bbox and not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3])):
                    continue
                yield code, lon, lat


def mobility_feeds(bbox: list[float], countries: tuple[str, ...], *, prefix: str, skip: tuple[str, ...] = (),
                   skip_ids: tuple[str, ...] = (), catalogue: Path | None = None) -> list:
    """GTFS feeds from the Mobility Database: every active feed catalogued under one of
    ``countries`` whose box meets ``bbox``, read from the database's own mirror (no keys, one
    host). ``skip`` leaves out providers by a part of their name (a feed the region reads from its
    publisher instead), ``skip_ids`` single feeds."""
    from ..transit import FEED_MAX_AGE_DAYS, Feed

    w, s, e, n = bbox
    feeds = []
    with open(catalogue or fetch(MOBILITY_CATALOGUE, max_age_days=FEED_MAX_AGE_DAYS), newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["data_type"] != "gtfs" or r["location.country_code"] not in countries or r["redirect.id"]:
                continue
            if r["status"] not in ("active", "future", "") or r["id"] in skip_ids:
                continue
            if any(x.lower() in r["provider"].lower() for x in skip):
                continue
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
            feeds.append(Feed(r["id"], Source(key=f"transit/{prefix}/{r['id']}.zip", url=url,
                                              licence=r["urls.license"] or "not stated", attribution=name),
                              max_age_days=FEED_MAX_AGE_DAYS))
    return feeds


def flix(country: str) -> Source:
    """FlixBus's own feed for a country ("ie", "fr"); times in UTC (the transit step handles it)."""
    return Source(key=f"transit/{country}/flix-{country}.zip", url=f"https://gtfs.gis.flix.tech/gtfs_generic_{country}.zip",
                  licence="ODbL 1.0 (as catalogued)", attribution="FlixBus timetables (Flix)")


@dataclass(frozen=True)
class PostcodeFormat:
    """How a country writes its postcodes, for the manifest (``geocode.postcodeFormat``): the app
    reads typed text with ``pattern`` and looks the code up, letters and digits only, in the shard
    named by its first ``shard`` characters.

    ``pattern``: a regular expression (no flags, no anchors; matched ignoring case, at word
    boundaries) for a whole code or one of its ``areas``. ``areas``: prefix lengths that are
    searchable on their own ("M5V", "D02"). ``position``: where the code goes in an address:
    ``end`` ("Sydney NSW 2000") or ``before-town`` ("75001 Paris"). ``label``: what it is called."""

    pattern: str
    shard: int
    areas: tuple[int, ...] = ()
    position: str = "end"
    label: str = "Postcode"
    area_label: str = "Postcode area"

    def manifest(self) -> dict:
        return {"pattern": self.pattern, "shard": self.shard, "position": self.position, "label": self.label,
                **({"areaLabel": self.area_label, "areas": list(self.areas)} if self.areas else {})}


@dataclass
class Country:
    id: str  # "ie"
    name: str  # "Ireland"
    bbox: list[float]
    default_view: dict
    #: the extracts the region is cut from; more than one must be the same day's
    osm: list[Source]
    #: drive-speed defaults and implied limits (``roads/profiles.py``)
    profile: str
    #: OSM admin levels kept for search, the one written after a place, and the country's own name
    #: at its level (places abroad, in the margin, rank after those at home)
    admin_levels: tuple[int, ...]
    show_level: int
    home: str | None
    #: writes zones.pmtiles and zones-meta.json into the folder it is given; returns the meta
    zones: Callable[[Path], dict]
    attribution: list[dict]
    units: str = "metric"
    locale: str = "en-GB"
    #: a ring to clip to where the rectangle is a poor fit (``hah/area.py``); its bounds are then the bbox
    area: list[list[float]] | None = None
    #: "uk" (Northern Ireland's BT postcodes), or a format with rows of (code, lon, lat)
    postcode: PostcodeFormat | str | None = None
    postcodes: Callable[[], Iterable[tuple[str, float, float]]] | None = None
    #: the language addresses are written in, where it isn't English (LANGUAGES in app/src/geocode.ts:
    #: nl, de, nb, sv, da, fi, fr, es, it, pt)
    language: str | None = None
    #: what people write for the country at the end of an address ("Ireland", "Éire", "IE")
    country_names: tuple[str, ...] = ()
    address_points: AddressPoints | None = None
    #: timetables: the feeds, or a function returning them (reads a catalogue, so only when asked)
    feeds: list | Callable[[], list] | None = None
    holidays: str = ""  # ISO country code for the public holidays the service date avoids
    holidays_subdiv: str | None = None
    #: the country's clock, for timetables written in another one; None where the country has
    #: several (Australia, Canada): each feed is then read on its own clock
    timezone: str | None = None
    mode_labels: dict[str, str] = field(default_factory=dict)
    portals: list[str] = field(default_factory=list)
    home_links: list[dict] = field(default_factory=list)
    listings: dict | None = None
    basemap_max_zoom: int = 13
    #: cut the basemap to the country's own land (``area.country_outline``): its Natural Earth
    #: code(s) and the box its home land is in. For a country whose box or ring holds much more
    #: than itself; the map is then blank beyond its coast and border.
    #: (Or a function returning a GeoJSON feature: a province's outline from its own boundaries.)
    basemap_outline: tuple[str, tuple[float, float, float, float]] | Callable[[], dict] | None = None
    #: zooms at which a new basemap file starts, where one file would be over 500 MB (``basemap.py``).
    #: A band still over 450 MB on its own is then split by area, with no setting here: into
    #: stripes of tile columns west to east, each measured with a pmtiles dry run (Canada as one
    #: region is 1.2 GB at z0-11, 1.1 GB at z12, 2.2 GB at z13). See docs/DATA.md, "basemap/".
    basemap_bands: tuple[int, ...] = ()
    #: names written in two languages in one tag ("黃竹坑道 Wong Chuk Hang Road", Hong Kong): read
    #: the extract with English names (``hah/osm_names.py``)
    english_names: bool = False
    #: named things beyond OpenStreetMap's, as find rows ``[name, kind, lon, lat, rank, street,
    #: other names]`` (Hong Kong's housing estates and buildings, from its address register)
    named: Callable[[], Iterable[list]] | None = None
    #: the kinds of place written as the town after a street or a name (``find.build_find``):
    #: city and town unless given (Hong Kong is one city: its suburbs and towns)
    context_kinds: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        self.clip = Area(self.area) if self.area else None
        if self.clip is not None:
            self.bbox = self.clip.bbox
        if isinstance(self.postcode, PostcodeFormat) and self.postcodes is None:
            raise ValueError(f"{self.id}: a postcode format needs its rows")

    @property
    def region(self) -> dict:
        r = {"id": self.id, "name": self.name, "bbox": self.bbox}
        if self.area:
            r["area"] = self.area
        return {**r, "defaultView": self.default_view, "units": self.units}

    @property
    def within(self):
        return self.clip.contains if self.clip is not None else None

    def steps(self):
        """The build steps, in ``hah build``'s order."""
        return (self.build_zones, self.build_roads, self.build_walkability, self.build_geocode, self.build_basemap,
                self.build_transit, self.build_manifest)

    # ---- the build ---------------------------------------------------------------------------
    def osm_pbf(self) -> Path:
        """The extract(s) clipped to the region's area or box, boundaries that cross its edge kept
        whole (so the country and its counties are complete), or HAH_OSM_PBF for development builds."""
        from ..roads.extract import merge_and_clip

        override = os.environ.get("HAH_OSM_PBF")
        if override:
            return Path(override)
        dest = cache_dir() / f"{self.id}/{self.id}-clipped.osm.pbf"
        if not (dest.exists() and dest.stat().st_size > 0):  # like every cached source: delete it to rebuild from a fresh extract
            w, s, e, n = self.bbox
            ring = (self.clip or Area([[w, s], [e, s], [e, n], [w, n]])).write(cache_dir() / f"{self.id}/{self.id}-area.geojson")
            merge_and_clip([fetch(src) for src in self.osm], self.bbox, dest, polygon=ring)
        if self.english_names:
            from ..osm_names import english_extract

            return english_extract(dest, dest.with_name(f"{self.id}-clipped-en.osm.pbf"))
        return dest

    def build_zones(self, out_dir: Path) -> dict:
        out_dir.mkdir(parents=True, exist_ok=True)
        return self.zones(out_dir)

    def build_roads(self, out_dir: Path) -> dict:
        from ..roads.build import build_roads as _build

        return _build(self.osm_pbf(), out_dir, profile=self.profile)

    def build_walkability(self, out_dir: Path) -> dict:
        from ..walkability.build import build_walkability as _build

        return _build(self.osm_pbf(), out_dir, tuple(self.bbox))

    def build_geocode(self, out_dir: Path) -> dict:
        # looked up on the module at call time, so tests can stub every source
        from .. import address_points
        from ..admin import AdminAreas
        from ..find import build_find
        from ..geocode import build_pattern_postcodes, write_gazetteer, write_near

        within = self.within
        admin = AdminAreas(self.admin_levels, show_level=self.show_level, home=self.home)
        pcs: dict = {}
        if self.postcode is not None and self.postcodes is not None:
            rows = self.postcodes()
            if within is not None:
                rows = (r for r in rows if within(r[1], r[2]))
            if isinstance(self.postcode, PostcodeFormat):
                pcs = build_pattern_postcodes(rows, out_dir, shard=self.postcode.shard, areas=self.postcode.areas)
            else:
                pcs = build_pattern_postcodes(rows, out_dir, shard=1, scheme=self.postcode)
        else:
            (out_dir / "geocode" / "pc").mkdir(parents=True, exist_ok=True)
        # HAH_NO_ADDRESS_POINTS=1 builds without the register: what OpenStreetMap alone gives, to compare
        tally: dict = {}
        if self.address_points is None or os.environ.get("HAH_NO_ADDRESS_POINTS"):
            points, held = [], 0
        else:
            points, held = address_points.read_points(self.address_points, self.bbox, tally)
            if within is not None:
                points = [p for p in points if within(p[4], p[5])]
        named = [] if self.named is None else [r for r in self.named() if within is None or within(r[2], r[3])]
        entries, found = build_find(self.osm_pbf(), out_dir, cache_dir() / "find", admin=admin, points=points, within=within,
                                    language=self.language, named=named, context_kinds=self.context_kinds)
        found["addressPointsHeldOut"] = held
        if tally:
            found["addressRows"] = tally  # rows in the box and kept: validate.check_shortfalls
        names = write_gazetteer(entries, out_dir, language=self.language)
        meta = {**pcs, **names, **found, **write_near(entries, out_dir)}
        (out_dir / "geocode" / "geocode-meta.json").write_text(json.dumps(meta, indent=1))
        return meta

    def build_basemap(self, out_dir: Path) -> dict:
        from ..basemap import build_basemap as _build

        outline = None
        if callable(self.basemap_outline):
            outline = self.basemap_outline()
        elif self.basemap_outline is not None:
            from ..area import country_outline

            outline = country_outline(self.basemap_outline[0], self.basemap_outline[1])
        return _build(out_dir, self.bbox, self.id, maxzoom=self.basemap_max_zoom, outline=outline, bands=self.basemap_bands)

    def build_transit(self, out_dir: Path) -> dict | None:
        from ..transit import build_transit as _build

        feeds = self.feeds() if callable(self.feeds) else self.feeds
        if not feeds:
            return None
        return _build(out_dir, feeds, country=self.holidays or self.id.upper()[:2], subdiv=self.holidays_subdiv,
                      region_tz=self.timezone, bbox=tuple(self.bbox))

    def build_manifest(self, out_dir: Path) -> dict:
        from ..manifest import build_manifest as _build

        pattern = isinstance(self.postcode, PostcodeFormat)
        # no tuning file: engine defaults. Driving speeds here are unmeasured (docs/ACCURACY.md).
        return _build(out_dir, self.region, tuning={}, portals=self.portals, attribution=self.attribution,
                      locale=self.locale, postcode="pattern" if pattern else (self.postcode or "none"),
                      postcode_format=self.postcode.manifest() if pattern else None,
                      language=self.language, country_names=list(self.country_names) or None,
                      listings=self.listings, home_links=self.home_links or None, mode_labels=self.mode_labels or None)


def register_postcodes(ap: AddressPoints, bbox: list[float]) -> Iterator[tuple[str, float, float]]:
    """``(postcode, lon, lat)`` for every address of a register that carries postcodes (the
    held-out areas' too: postcodes are their own search). ``build_pattern_postcodes`` puts each
    code at the middle of its addresses, as the Dutch build does."""
    from dataclasses import replace

    from .. import address_points

    points, _ = address_points.read_points(replace(ap, hold_out={}), bbox)
    return ((p[3], p[4], p[5]) for p in points if p[3])
