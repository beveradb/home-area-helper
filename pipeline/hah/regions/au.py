"""Australia: the six states, the Northern Territory and the ACT as one region (2026-12-08).

Decisions made by the lead session for the owner to check (the research, with what was verified:
``docs/DATA-SOURCES.md``):

- **One region for the whole country** (the owner's rule: whole countries, one region each), though
  the research suggested one per state. The box holds the mainland, Tasmania and the Torres Strait
  islands (north edge 9.1°S, where the lead suggested 10°S: thirteen inhabited SA1s lie north of
  it; the cost is Papua New Guinea's south coast, Port Moresby included, on the basemap, though
  not in the roads or search: the extract is Australia's alone); Lord Howe, Norfolk, Christmas and
  the Cocos Islands are outside. ``timezone=None``: the
  country has five clocks in summer, so each timetable is read on its own and "arrive by 09:00"
  is local time in every state.
- **Neighbourhoods:** the ABS's SEIFA 2021 Index of Relative Socio-economic Disadvantage (IRSD)
  per SA1, as published, with a short caution beside it (it counts disability, one-parent
  families and poor English); SEIFA's Index of Education and Occupation, household income and
  unemployment beside it (``zones/au.py``). Andrew chose the published index on 2026-12-08; it
  replaced the own economic-hardship index the region first shipped with.
- **Addresses:** G-NAF (Geoscape Australia, on data.gov.au), made into one CSV by
  ``scripts/make_gnaf_csv.py``; two postcodes are held out for the search answer key.
  **Postcodes:** the middle of each postcode's G-NAF addresses (GeoNames if the CSV is missing).
- **Basemap to zoom 12:** zoom 13 is 515 MB, over the 500 MB a file may be.
- **Public transport:** no national feed; each state's, read from its publisher, and the small
  ones (Canberra's light rail, SkyBus, a ferry) from the Mobility Database. **Canberra's buses
  are missing**: Transport Canberra's feed needs an API key. **So are Hobart's** for now: Metro
  Tasmania's Hobart file ended on 2026-10-03 (the feed stays listed for when it is renewed), and
  the state's own GTFS page refuses scripted requests. No long-distance coach operator
  publishes a feed (Greyhound, Firefly), and FlixBus has none for Australia.
- **Homes:** view.com.au's map search takes a box in its address (verified 2026-12-08); the two
  big portals (realestate.com.au, Domain) refuse scripted requests, so there are no listings on
  the map and no link that carries the drawn area yet.
- **Driving:** the ``au`` profile (50 built-up, 100 rural, 110 motorway); Western Australia and
  the Northern Territory's rural default is 110, which one profile can't say.
"""

from __future__ import annotations

import csv
import os
import statistics
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from ..zones import au as zones_au
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      PostcodeFormat, geofabrik, geonames_postcodes, mobility_feeds, read_geonames_postcodes)

BBOX = [112.9, -43.8, 153.7, -9.1]

# ---- addresses and postcodes ---------------------------------------------------------------------
GNAF_LICENCE = ("Open G-NAF End User Licence Agreement (CC BY 4.0 terms, and not to be used to compile addresses for "
                "sending mail without checking them against another source)")
GNAF_ATTRIBUTION = ("G-NAF © Geoscape Australia licensed by the Commonwealth of Australia under the Open Geo-coded "
                    "National Address File (G-NAF) End User Licence Agreement")
GNAF = Source(
    key="au/gnaf-addresses.csv",
    url="https://data.gov.au/data/dataset/geocoded-national-address-file-g-naf",
    licence=GNAF_LICENCE,
    attribution=GNAF_ATTRIBUTION,
    manual="run scripts/make_gnaf_csv.py",
)
# Two postcodes are held out of the index for the search corpus (app/corpus/search/README.md):
# 7250 (Launceston, Tasmania's second city: 23,098 address points) and 2671 (West Wyalong and the
# villages around it, rural New South Wales: 2,695).
HELD_OUT_POSTCODES = frozenset({"7250", "2671"})
ADDRESS_POINTS = AddressPoints(source=GNAF, schema="openaddresses", hold_out={"POSTCODE": HELD_OUT_POSTCODES})
GNAF_POSTCODES = "au/gnaf-postcodes.csv"
GEONAMES_AU = geonames_postcodes("AU")


def write_gnaf_postcodes(addresses: Path, dest: Path) -> int:
    """The middle (median) of each postcode's addresses in the G-NAF CSV, as ``POSTCODE, LON,
    LAT, N``: a small file, so the geocode step doesn't read 600 MB for 2,600 points."""
    lons: dict[str, list[float]] = defaultdict(list)
    lats: dict[str, list[float]] = defaultdict(list)
    with open(addresses, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            code = r["POSTCODE"].strip()
            if len(code) == 4 and code.isdigit():
                try:
                    lon, lat = float(r["LON"]), float(r["LAT"])
                except ValueError:
                    continue
                lons[code].append(lon)
                lats[code].append(lat)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".partial")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["POSTCODE", "LON", "LAT", "N"])
        for code in sorted(lons):
            w.writerow([code, round(statistics.median(lons[code]), 5), round(statistics.median(lats[code]), 5), len(lons[code])])
    tmp.replace(dest)
    return len(lons)


def postcodes() -> Iterator[tuple[str, float, float]]:
    """``(code, lon, lat)`` per postcode: from G-NAF (every address, the held-out postcodes' too:
    postcodes are their own search), else GeoNames' one point per locality."""
    addresses, made = cache_dir() / GNAF.key, cache_dir() / GNAF_POSTCODES
    if addresses.exists() and addresses.stat().st_size > 0:
        if not made.exists() or made.stat().st_mtime < addresses.stat().st_mtime:
            write_gnaf_postcodes(addresses, made)
    if made.exists() and made.stat().st_size > 0:
        with open(made, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                yield r["POSTCODE"], float(r["LON"]), float(r["LAT"])
        return
    yield from read_geonames_postcodes(fetch(GEONAMES_AU), BBOX)


# ---- public transport ------------------------------------------------------------------------------
# Licences as their publishers' pages or catalogue entries say; "not stated" where none was found.
GTFS_NSW = Source(
    key="transit/au/nsw.zip",
    url="https://opendata.transport.nsw.gov.au/data/dataset/d1f68d4f-b778-44df-9823-cf2fa922e47f/resource/"
        "67974f14-01bf-47b7-bfa5-c7f2f8a950ca/download/full_greater_sydney_gtfs_static_0.zip",
    licence="Creative Commons Attribution (Transport for NSW Open Data)",
    attribution="Transport for NSW (Timetables Complete GTFS: every operator in New South Wales)",
)
# Victoria publishes one zip of zips: a folder per kind of service, each holding a google_transit.zip
GTFS_VIC = Source(
    key="transit/au/vic-all.zip",
    url="https://opendata.transport.vic.gov.au/dataset/3f4e292e-7f8a-4ffe-831f-1953be0fe448/resource/"
        "8af7737c-5c9e-4022-aa98-911aa04370a7/download/gtfs.zip",
    licence="CC BY 4.0",
    attribution="Transport Victoria (GTFS Schedule)",
)
#: Victoria's folders: what each holds, and whether its buses are coaches
VIC_PARTS = {"1": ("regional trains", False), "2": ("metropolitan trains", False), "3": ("trams", False),
             "4": ("metropolitan buses", False), "5": ("regional coaches", True), "6": ("regional buses", False),
             "10": ("interstate", False), "11": ("SkyBus", False)}
TRANSLINK_LICENCE = "CC BY 4.0 (data.qld.gov.au, read 2026-12-08)"
#: Translink's regional Queensland feeds (data.qld.gov.au, "General transit feed specification (GTFS) — Translink")
QLD_REGIONAL = {"BOW": "Bowen", "BUN": "Bundaberg", "CNS": "Cairns", "GLT": "Gladstone", "GYM": "Gympie", "INN": "Innisfail",
                "KIL": "Kilcoy", "MKY": "Mackay", "MAG": "Magnetic Island", "MIF": "Magnetic Island ferry",
                "MAL": "Maleny–Landsborough", "MHB": "Maryborough–Hervey Bay", "NSI": "North Stradbroke Island",
                "RKY": "Rockhampton–Yeppoon", "TWB": "Toowoomba", "TSV": "Townsville", "WAR": "Warwick", "WHT": "Whitsundays"}


def translink(code: str, name: str) -> Source:
    return Source(key=f"transit/au/qld-{code.lower()}.zip", url=f"https://gtfsrt.api.translink.com.au/GTFS/{code}_GTFS.zip",
                  licence=TRANSLINK_LICENCE, attribution=f"Translink ({name})")


GTFS_WA = Source(
    key="transit/au/wa-transperth.zip",
    url="http://www.transperth.wa.gov.au/TimetablePDFs/GoogleTransit/Production/google_transit.zip",
    licence="Transperth's spatial data terms (transperth.wa.gov.au/About/Spatial-Data-Access; not read)",
    attribution="Transperth (Public Transport Authority of Western Australia)",
)
GTFS_SA = Source(
    key="transit/au/sa-adelaide.zip",
    url="https://gtfs.adelaidemetro.com.au/v1/static/latest/google_transit.zip",
    licence="not stated",
    attribution="Adelaide Metro",
)
GTFS_NT = Source(
    key="transit/au/nt-darwin.zip",
    url="https://dipl.nt.gov.au/data-feeds/bus-gtfs/google-transit-darwin.zip",
    licence="Northern Territory Government (dipl.nt.gov.au/data/bus-timetable-data-and-geographic-information; not read)",
    attribution="Northern Territory Government (Darwin bus network)",
)


def metro_tasmania(city: str) -> Source:
    return Source(key=f"transit/au/tas-{city.lower()}.zip",
                  url=f"http://www.metrotas.com.au/wp-content/uploads/transit/{city}/google_transit.zip",
                  licence="not stated", attribution=f"Metro Tasmania ({city})")


#: providers in the Mobility Database that are read from their publishers above (or can't be read:
#: Transport Canberra's bus feed needs an API key)
FROM_PUBLISHERS = ("New South Wales", "Victoria", "Translink", "Bus Queensland", "Haidleys", "Buslink Gladstone",
                   "Christensens", "Glass House", "Polleys", "Duffy", "Sunbus", "Whitsunday Transit", "Mackay Transit",
                   "Transperth", "Adelaide Metro", "MetroTas", "Department of Transport", "Transport Canberra")


def victoria_feeds() -> list:
    """Victoria's feeds, one per folder of its zip of zips, unpacked into the cache once (the big
    zip is then removed: delete ``transit/au/vic-*.zip`` to fetch it again)."""
    from ..transit import Feed

    folder = cache_dir() / "transit/au"

    def inner() -> dict[str, Path]:
        return {p.stem.removeprefix("vic-"): p for p in folder.glob("vic-*.zip") if p.name != Path(GTFS_VIC.key).name}

    have = inner()
    if not have:
        outer = fetch(GTFS_VIC)
        with zipfile.ZipFile(outer) as z:
            for name in z.namelist():
                parts = name.split("/")
                if len(parts) == 2 and parts[1] == "google_transit.zip":
                    dest = folder / f"vic-{parts[0]}.zip"
                    tmp = dest.with_name(dest.name + ".partial")
                    tmp.write_bytes(z.read(name))
                    tmp.replace(dest)
        have = inner()
        if not have:
            raise RuntimeError(f"{outer}: no <folder>/google_transit.zip inside: Victoria's layout changed")
        outer.unlink()
    feeds = []
    for part, path in sorted(have.items(), key=lambda kv: (len(kv[0]), kv[0])):
        what, coach = VIC_PARTS.get(part, (f"part {part}", False))
        src = Source(key=str(path.relative_to(cache_dir())), url=GTFS_VIC.url, licence=GTFS_VIC.licence,
                     attribution=f"Transport Victoria ({what})")
        feeds.append(Feed(f"vic-{part}", src, coach=coach))
    return feeds


def feeds() -> list:
    from ..transit import Feed

    return [
        Feed("nsw", GTFS_NSW),
        *victoria_feeds(),
        Feed("qld-seq", translink("SEQ", "South East Queensland")),
        *[Feed(f"qld-{code.lower()}", translink(code, name)) for code, name in QLD_REGIONAL.items()],
        Feed("wa-transperth", GTFS_WA),
        Feed("sa-adelaide", GTFS_SA),
        *[Feed(f"tas-{city.lower()}", metro_tasmania(city)) for city in ("Hobart", "Launceston", "Burnie")],
        Feed("nt-darwin", GTFS_NT),
        # the rest of the catalogue: Canberra's light rail, SkyBus, Byron Bay Express, the Bruny Island ferry
        *mobility_feeds(BBOX, ("AU",), prefix="au", skip=FROM_PUBLISHERS),
    ]


# ---- homes -----------------------------------------------------------------------------------------
# view.com.au's map search takes a box: its north-west corner, then its south-east (latitude first).
# Checked 2026-12-08 with one request each over central Brisbane: 463 homes to rent and 692 for sale,
# every listing and map pin returned inside the box.
HOME_LINKS = [
    {"name": "view.com.au: homes to rent",
     "url": "https://view.com.au/for-rent/?topLeft={north},{west}&bottomRight={south},{east}", "shape": "box"},
    {"name": "view.com.au: homes for sale",
     "url": "https://view.com.au/for-sale/?topLeft={north},{west}&bottomRight={south},{east}", "shape": "box"},
]

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Socio-economic disadvantage, and education and occupation: SEIFA 2021 Index of Relative Socio-economic "
             "Disadvantage and Index of Education and Occupation, Australian Bureau of Statistics (CC BY 4.0)",
     "url": "https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia/latest-release"},
    {"text": "Income and employment: homearea.info's own ranking of Census 2021 figures from the Australian Bureau of "
             "Statistics (CC BY 4.0); the Bureau doesn't endorse this site.",
     "url": "https://www.abs.gov.au/census/find-census-data/datapacks"},
    {"text": "Neighbourhood boundaries: Australian Statistical Geography Standard Edition 3 (SA1), Australian Bureau of Statistics (CC BY 4.0)"},
    {"text": f"Addresses and postcodes: {GNAF_ATTRIBUTION}.", "url": GNAF.url},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="au",
    name="Australia",
    bbox=BBOX,
    default_view={"center": [134.0, -27.5], "zoom": 3.6},
    osm=[geofabrik("australia-oceania/australia")],
    profile="au",
    # states and territories (4) and local government areas (6); the state is shown after a place
    # ("Richmond, Victoria": there is a Richmond in five states)
    admin_levels=(4, 6),
    show_level=4,
    home="Australia",
    zones=zones_au.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{4}", shard=2, position="end"),
    postcodes=postcodes,
    # the country, and the states and territories people write after a suburb ("Newtown NSW 2042")
    # (not the states' full names: "Port Victoria" and "Mount Victoria" end in one)
    country_names=("Australia", "AU", "AUS", "NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="AU",
    timezone=None,
    mode_labels={"train": "Train, metro & tram"},
    portals=[],
    home_links=HOME_LINKS,
    # homes on the map: the listings service reads view.com.au's map search for the drawn area's box
    # (listings/hah_listings/adapters/viewau.py)
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "viewau"},
    # cut to Australia's own land, in two files by zoom: to z12 231 MB, z13 269 MB (dry runs,
    # 2026-12-08; one file may be 500 MB). The box alone is 515 MB at z13.
    basemap_max_zoom=13,
    basemap_outline=("AUS", (112.0, -44.5, 154.5, -9.0)),
    basemap_bands=(13,),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The shared step, once the G-NAF CSV is known to be there: ``fetch`` would otherwise save
    the dataset's web page under the CSV's name (its ``url`` is a page, the file is made by a script)."""
    path = cache_dir() / GNAF.key
    if not os.environ.get("HAH_NO_ADDRESS_POINTS") and not (path.exists() and path.stat().st_size > 0):
        raise ManualDownloadRequired(f"{path} is missing: {GNAF.manual} (in pipeline/), or set HAH_NO_ADDRESS_POINTS=1")
    return _build_geocode(out_dir)
