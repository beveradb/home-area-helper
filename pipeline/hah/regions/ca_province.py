"""What every Canadian province's region shares (2026-12-08). Canada ships province by province,
as the USA does state by state: its OpenStreetMap extract is 6.5 GB, and people look for a home
and commute within a province. A province's own module (``ca_on.py``) is one call of
:func:`province` with its code, name, box, view, extract and the two municipalities held out of
its address index; everything here is national.

Decisions made by the lead session for the owner to check (the research, with what was verified:
``docs/DATA-SOURCES.md``):

- **Neighbourhoods:** Statistics Canada's Canadian Index of Multiple Deprivation 2021 per
  dissemination area: its four dimensions from the province's regional layer, ranked within the
  province, each with a short caution naming its protected ingredients; household income,
  education and unemployment from the 2021 Census Profile beside them (``zones/ca.py``). Andrew
  chose the published index on 2026-12-08; it replaced the own economic-hardship index Ontario
  first shipped with.
- **Addresses:** the National Address Register (Statistics Canada), made into one CSV per
  province by ``scripts/make_nar_csv.py``; two municipalities are held out for the search answer
  key. **Postal codes:** the middle of each code's addresses in the register, and GeoNames' point
  for the province's codes the register has no address for (6% of Ontario's: offices and other
  large-volume receivers, Parliament's K1A 0A6 among them). Canada Post's own file isn't open.
- **Public transport:** no national feed; every agency's own, from the Mobility Database's
  mirror (none needs a key), VIA Rail and the province's commuter rail among them, with FlixBus's
  North American feed. Feeds across a provincial border are kept where they come into the
  province (Gatineau's buses in Ottawa); a province names the ones to leave out. Feeds from the
  USA are left out (Detroit, Buffalo): only the province's own roads are built, so nobody could
  walk to their stops.
- **Homes:** for sale, on the map, from Redfin.ca through the listings service's Redfin adapter
  (its ``market`` is the province). To rent, a Kijiji link with a point and a radius (checked
  2026-12-08); no Canadian portal takes a drawn shape in a link, and REALTOR.ca, Rentals.ca and
  Zumper refuse scripted requests.
- **Words:** British spelling matches Canada's (neighbourhood, centre): ``locale="en-GB"``,
  metric. ``timezone=None``: provinces have more than one clock (north-west Ontario is on
  Central time), so each timetable is read on its own.
- **Driving:** the ``ca`` profile (50 built-up, 80 rural, 100 motorway).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from ..zones import ca as zones_ca
from .country import (OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country,
                      PostcodeFormat, geofabrik, geonames_postcodes, mobility_feeds, read_geonames_postcodes,
                      register_postcodes)

#: postal abbreviation -> Statistics Canada's province code (the territories have no index)
PRUID = {"nl": "10", "pe": "11", "ns": "12", "nb": "13", "qc": "24", "on": "35", "mb": "46", "sk": "47", "ab": "48", "bc": "59"}
STATCAN_LICENCE = zones_ca.STATCAN_LICENCE

# ---- addresses and postal codes ----------------------------------------------------------------
NAR_RELEASE = "202606"  # twice a year: YYYYMM.zip in the same folder
NAR = Source(
    key=f"ca/nar-{NAR_RELEASE}.zip",
    url=f"https://www150.statcan.gc.ca/n1/pub/46-26-0002/2022001/{NAR_RELEASE}.zip",
    licence=f"{STATCAN_LICENCE} (and, for Yukon's addresses, the Open Government Licence - Yukon)",
    attribution="Statistics Canada, National Address Register (catalogue no. 46-26-0002), June 2026",
)
NAR_URL = "https://doi.org/10.25318/46260002-eng"
#: the column of the converter's CSV a municipality is held out by: the census subdivision's
#: name and type in capitals ("PETERBOROUGH (CY)"; the type tells a city from its county's township)
HOLD_OUT_COLUMN = "CSD"
POSTCODE = PostcodeFormat(pattern=r"[A-Z]\d[A-Z](?:\s?\d[A-Z]\d)?", shard=3, areas=(3,), position="end",
                          label="Postal code", area_label="Postal code area")
GEONAMES_CA = geonames_postcodes("CA", full=True)
#: the first letter of each province's postal codes (X and Y are the territories')
POSTAL_LETTERS = {"nl": "A", "ns": "B", "pe": "C", "nb": "E", "qc": "GHJ", "on": "KLMNP", "mb": "R", "sk": "S", "ab": "T", "bc": "V"}


def nar_csv(code: str) -> Source:
    """A province's addresses as ``scripts/make_nar_csv.py`` writes them (never downloaded as
    it is: the URL is the register's page). Columns: NUMBER, STREET, CITY, POSTCODE, LON, LAT, CSD."""
    return Source(key=f"ca/nar-{code}.csv", url=NAR_URL, licence=NAR.licence, attribution=NAR.attribution,
                  manual=f"Run from pipeline/: uv run python scripts/make_nar_csv.py {code}")


def address_points(code: str, hold_out: frozenset[str]) -> AddressPoints:
    # the "csv" schema, not "openaddresses": that one title-cases every street ("Mccowan Road")
    return AddressPoints(
        source=nar_csv(code), schema="csv", hold_out={HOLD_OUT_COLUMN: frozenset(h.upper() for h in hold_out)},
        columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})


# ---- public transport ----------------------------------------------------------------------------
# FlixBus has no Canadian feed of its own: its North American one has the Canadian stops (Toronto,
# Ottawa, Kingston, London, Windsor...). Kept under transit/ca/, apart from the US states' copy.
FLIX_NA = Source(key="transit/ca/flix-na.zip", url="https://gtfs.gis.flix.tech/gtfs_generic_us.zip",
                 licence="ODbL 1.0 (as catalogued)", attribution="FlixBus timetables (Flix)")
#: catalogued as buses, but intercity coaches (by a part of the provider's name)
COACHES = ("Orléans Express", "Ontario Northland", "Maritime Bus", "Rider Express")


def feeds(bbox: list[float], *, skip: tuple[str, ...] = (), extra: tuple = ()) -> list:
    """Every active Canadian feed whose box meets the province's (its neighbours' across a
    provincial border too), from the Mobility Database's mirror: where an agency's own address
    has moved (York Region Transit's is a 404), the mirror still answers. ``skip``: providers to
    leave out, by a part of their name; ``extra``: feeds the catalogue lacks."""
    from dataclasses import replace

    from ..transit import Feed

    catalogued = [replace(f, coach=True) if any(c in f.source.attribution for c in COACHES) else f
                  for f in mobility_feeds(bbox, ("CA",), prefix="ca", skip=skip)]
    return [*catalogued, *extra, Feed("flix-ca", FLIX_NA, coach=True)]


# ---- homes -----------------------------------------------------------------------------------------
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["buy"], "source": "redfin"}
# Kijiji's rentals search takes a point and a radius in kilometres (category c37: long-term
# rentals; l0: all of Canada). Checked 2026-12-08 with one request over central Guelph: 212 homes
# to rent, the 40 on the page all within the 3 km asked for (the farthest at 2.9 km).
HOME_LINKS = [
    {"name": "Kijiji: homes to rent",
     "url": "https://www.kijiji.ca/b-apartments-condos/canada/c37l0?ll={lat}%2C{lon}&radius={km}", "shape": "circle"},
]


def attribution(province: str) -> list[dict]:
    return [
        OSM_ATTRIBUTION,
        PROTOMAPS_ATTRIBUTION,
        {"text": "Situational vulnerability, economic dependency, residential instability and ethno-cultural composition, "
                 "and neighbourhood boundaries: contains information licensed under the Open Government Licence - Canada: "
                 "Statistics Canada, The Canadian Index of Multiple Deprivation, 2021 (catalogue no. 45-20-0001). "
                 f"homearea.info ranks {province}'s dissemination areas on its scores.",
         "url": zones_ca.CIMD_URL},
        {"text": "Income, education and employment: adapted from Statistics Canada, Census Profile, 2021 Census of "
                 f"Population. homearea.info ranks {province}'s dissemination areas on these figures; this does not "
                 "constitute an endorsement by Statistics Canada of this product.",
         "url": "https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/prof/index.cfm"},
        {"text": "Addresses and postal codes: adapted from Statistics Canada, National Address Register, June 2026 "
                 f"({STATCAN_LICENCE}). This does not constitute an endorsement by Statistics Canada of this product.",
         "url": NAR_URL},
        {"text": "Postal codes with no address in the register: GeoNames (CC BY 4.0)", "url": "https://www.geonames.org"},
        {"text": "Timetables: each transit agency's own, from the Mobility Database", "url": "https://mobilitydatabase.org"},
        WALKABILITY_ATTRIBUTION,
    ]


@dataclass
class Province(Country):
    """A :class:`Country` for one province: the shared build, and its register's CSV checked first."""

    code: str = ""  # "on"

    def build_geocode(self, out_dir: Path) -> dict:
        """The shared step, once the register's CSV is known to be there: ``fetch`` would
        otherwise save the register's web page under the CSV's name."""
        src = self.address_points.source
        path = cache_dir() / src.key
        if not os.environ.get("HAH_NO_ADDRESS_POINTS") and not (path.exists() and path.stat().st_size > 0):
            raise ManualDownloadRequired(f"{path} is missing.\n{src.manual}\n(or set HAH_NO_ADDRESS_POINTS=1)")
        return super().build_geocode(out_dir)


def province(code: str, name: str, *, bbox: list[float], default_view: dict, osm: str, hold_out: frozenset[str],
             home: str | None = None, names: tuple[str, ...] = (), skip_feeds: tuple[str, ...] = (), extra_feeds: tuple = (),
             holidays_subdiv: str | None = None, basemap_bands: tuple[int, ...] = (), min_share: float = 0.98,
             area: list[list[float]] | None = None, language: str | None = None) -> Country:
    """One province as a region. ``code``: its postal abbreviation ("on"); ``osm``: its Geofabrik
    path; ``hold_out``: two census subdivisions as the converter writes them ("Peterborough
    (CY)"); ``home``: the province's ``name`` tag in OpenStreetMap, if it isn't ``name``;
    ``names``: what else people write for it after a town ("Ont."); ``skip_feeds``: providers
    across the border that don't come into the province."""
    code = code.lower()
    pruid = PRUID[code]
    ap = address_points(code, hold_out)

    def postcodes() -> Iterator[tuple[str, float, float]]:
        """``(code, lon, lat)`` for every address in the register, the held-out municipalities'
        too (the geocode step puts each code at the middle of its addresses); then GeoNames'
        point for each of the province's codes the register has no address for (Parliament's
        K1A 0A6: offices and large-volume receivers), or for all of them without the CSV."""
        seen: set[str] = set()
        path = cache_dir() / ap.source.key
        if path.exists() and path.stat().st_size > 0:
            for row in register_postcodes(ap, bbox):
                seen.add(row[0].replace(" ", ""))
                yield row
        for row in read_geonames_postcodes(fetch(GEONAMES_CA), bbox):
            key = row[0].replace(" ", "").upper()
            if key[:1] in POSTAL_LETTERS[code] and key not in seen:
                yield row

    return Province(
        code=code,
        id=f"ca-{code}",
        name=name,
        bbox=bbox,
        area=area,
        default_view=default_view,
        osm=[geofabrik(osm)],
        profile="ca",
        # 4: the province; 6: counties, regional municipalities and single-tier cities (Toronto,
        # Ottawa); 8: cities, towns and townships. The province is what people write after a place.
        admin_levels=(4, 6, 8),
        show_level=6,
        home=home or name,
        zones=zones_ca.zones_builder(pruid, code, min_share=min_share),
        attribution=attribution(name),
        units="metric",
        locale="en-GB",
        postcode=POSTCODE,
        postcodes=postcodes,
        language=language,
        # dropped from the end of an address: "…, Toronto, ON M5V 2T6" reads as street, city
        country_names=("Canada", "CA", code.upper(), *names, name),
        address_points=ap,
        feeds=lambda: feeds(bbox, skip=skip_feeds, extra=extra_feeds),
        holidays="CA",
        holidays_subdiv=holidays_subdiv or code.upper(),
        timezone=None,
        mode_labels={"train": "Train, subway & streetcar"},
        portals=[],
        home_links=HOME_LINKS,
        listings=LISTINGS,
        basemap_max_zoom=13,
        basemap_outline=lambda: zones_ca.province_outline(pruid),
        basemap_bands=basemap_bands,
    )
