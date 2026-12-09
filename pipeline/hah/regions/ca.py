"""Canada as one region (2026-12-08). It replaces Ontario-only ``ca-on``, which was a workaround for the
Mac's disk: Canada's OpenStreetMap extract is 6.5 GB. Andrew: "If there's a country-wide dataset it
makes sense to use it." It builds in the cloud (``hah cloud build ca``, docs/ADDING-A-REGION.md).

What every province shares is in ``ca_province.py``; ``ca`` is the same pieces for the whole country:

- **Neighbourhoods:** Statistics Canada's CIMD and Census figures for each of the ten provinces, each
  ranked within its own province as a province's region ranks them (``zones/ca.py``,
  ``national_zones_builder``). In the tileset every province is a nation, as Great Britain's England,
  Scotland and Wales are. The territories have no index.
- **Addresses:** the National Address Register for all ten provinces (``scripts/make_nar_csv.py`` for
  each, joined into ``ca/nar-ca.csv`` here); held out for the search answer key: Peterborough and
  Chatsworth (Ontario, as ``ca-on`` held them), Sherbrooke (Quebec) and Kamloops (British Columbia).
  The territories' addresses come from OpenStreetMap only.
- **Places:** levels 2 (Canada, the home area), 4 (provinces and territories), 6 (counties, regional
  municipalities, single-tier cities) and 8 (municipalities). The province is shown after a place,
  as Australia shows its state: "Kingston, Ontario"; abbreviations typed after a place ("ON", "Que.")
  are dropped, the full names are kept (a street can end in one: "Ontario Street").
- **Public transport:** every active Canadian feed in the Mobility Database, VIA Rail and FlixBus
  among them; no region clock (six time zones), so each feed is read on its own.
- **Homes:** for sale on the map from Redfin.ca, which searches by the drawn shape whatever its
  ``market`` (checked 2026-12-08: a Vancouver polygon gave the same 50 homes with ``ontario`` and
  ``british-columbia``); to rent, Kijiji's point-and-radius link.
- **Basemap:** cut to Canada's land (Natural Earth), to z13. At 1.2 GB for z0-11, 1.1 GB z12 and
  2.2 GB z13 (dry runs, 2026-12-08), bands by zoom alone are over the 500 MB a file may be; each
  band is split into stripes by longitude (``basemap.py``).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir, fetch
from ..zones import ca as zones_ca
from .ca_province import (GEONAMES_CA, HOLD_OUT_COLUMN, HOME_LINKS, LISTINGS, NAR, NAR_URL, POSTCODE,
                          attribution, feeds, nar_csv)
from .country import Country, geofabrik, read_geonames_postcodes, register_postcodes

log = logging.getLogger(__name__)

#: Canada, Natural Earth's extent: Alaska's border to Cape Spear, Point Pelee to Ellesmere Island
BBOX = [-141.01, 41.68, -52.62, 83.11]
PROVINCES = ("nl", "pe", "ns", "nb", "qc", "on", "mb", "sk", "ab", "bc")
HOLD_OUT = frozenset({"PETERBOROUGH (CY)", "CHATSWORTH (TP)", "SHERBROOKE (V)", "KAMLOOPS (CY)"})
NATIONAL = Source(key="ca/nar-ca.csv", url=NAR_URL, licence=NAR.licence, attribution=NAR.attribution,
                  manual="Made by the geocode step from the provinces' CSVs (scripts/make_nar_csv.py <province>).")
#: dropped from the end of an address: the country, and the provinces' and territories' abbreviations
NAMES = ("Canada", "CA", "CAN", "NL", "PE", "PEI", "NS", "NB", "QC", "Que.", "PQ", "ON", "Ont.", "MB", "Man.", "SK", "Sask.",
         "AB", "Alta.", "BC", "B.C.", "YT", "NT", "NWT", "NU")


def join_provinces(dest: Path | None = None) -> Path:
    """``ca/nar-ca.csv``: the ten provinces' converter CSVs as one (header once), made when missing."""
    dest = dest or cache_dir() / NATIONAL.key
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    parts = [cache_dir() / nar_csv(c).key for c in PROVINCES]
    missing = [p for p in parts if not (p.exists() and p.stat().st_size > 0)]
    if missing:
        raise ManualDownloadRequired("missing " + ", ".join(p.name for p in missing) +
                                     ": run scripts/make_nar_csv.py <province> for each (in the cloud: hah cloud run)")
    tmp = dest.with_name(dest.name + ".partial")
    with open(tmp, "w", encoding="utf-8", newline="") as out:
        for i, part in enumerate(parts):
            with open(part, encoding="utf-8", newline="") as f:
                header = f.readline()
                if i == 0:
                    out.write(header)
                for line in f:
                    out.write(line)
    tmp.replace(dest)
    log.info("addresses: joined %d provinces into %s (%.0f MB)", len(parts), dest, dest.stat().st_size / 1e6)
    return dest


ADDRESS_POINTS = AddressPoints(
    source=NATIONAL, schema="csv", hold_out={HOLD_OUT_COLUMN: HOLD_OUT},
    columns={"street": "STREET", "number": "NUMBER", "city": "CITY", "postcode": "POSTCODE", "lon": "LON", "lat": "LAT"})


def postcodes() -> Iterator[tuple[str, float, float]]:
    """Every address's postal code (held-out ones too), then GeoNames' point for each code the
    register has none for (offices and large-volume receivers; the territories' codes)."""
    seen: set[str] = set()
    path = cache_dir() / NATIONAL.key
    if path.exists() and path.stat().st_size > 0:
        for row in register_postcodes(ADDRESS_POINTS, BBOX):
            seen.add(row[0].replace(" ", ""))
            yield row
    for row in read_geonames_postcodes(fetch(GEONAMES_CA), BBOX):
        if row[0].replace(" ", "").upper() not in seen:
            yield row


@dataclass
class Canada(Country):
    def build_geocode(self, out_dir: Path) -> dict:
        if not os.environ.get("HAH_NO_ADDRESS_POINTS"):
            join_provinces()
        return super().build_geocode(out_dir)


COUNTRY = Canada(
    id="ca",
    name="Canada",
    bbox=BBOX,
    # the Windsor-Quebec City corridor, where six in ten Canadians live
    default_view={"center": [-76.5, 45.2], "zoom": 5.0},
    osm=[geofabrik("north-america/canada")],
    profile="ca",
    admin_levels=(2, 4, 6, 8),
    show_level=4,
    home="Canada",
    zones=zones_ca.national_zones_builder(),
    attribution=attribution("each province"),
    units="metric",
    locale="en-GB",
    postcode=POSTCODE,
    postcodes=postcodes,
    country_names=NAMES,
    address_points=ADDRESS_POINTS,
    feeds=lambda: feeds(BBOX),
    holidays="CA",
    timezone=None,
    mode_labels={"train": "Train, subway & streetcar"},
    portals=[],
    home_links=HOME_LINKS,
    listings=LISTINGS,
    basemap_max_zoom=13,
    basemap_outline=("CAN", (-141.1, 41.6, -52.5, 83.2)),
    basemap_bands=(12, 13),
)
REGION = COUNTRY.region
# Canada replaced Ontario on 2026-12-09: `hah validate` checks it holds at least what Ontario's last
# version did (validate.check_replaced)
REPLACES = {"ca-on": "ca-on/2026-12-08b"}
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
