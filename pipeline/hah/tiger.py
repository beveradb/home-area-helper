"""US Census TIGER/Line address ranges (ADDRFEAT): which house numbers each side of each road
segment carries, for every county whose middle is in a region's box. Public domain.

OpenStreetMap maps only some US addresses (858k in the South Carolina region); the ranges cover
nearly every street, so "612 Joan St" can be placed along its block even when OSM has no number
there. The app interpolates along the segment (``app/src/geocode.ts``).
"""

from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import zipfile
from pathlib import Path

from .sources import Source, fetch

YEAR = 2025
LICENCE = "Public domain (U.S. Census Bureau)"
ATTRIBUTION = f"U.S. Census Bureau, TIGER/Line Shapefiles {YEAR} (address ranges)"
COUNTY_GAZETTEER = Source(
    key=f"us/{YEAR}_Gaz_counties_national.zip",
    url=f"https://www2.census.gov/geo/docs/maps-data/data/gazetteer/{YEAR}_Gazetteer/{YEAR}_Gaz_counties_national.zip",
    licence=LICENCE,
    attribution=f"U.S. Census Bureau, {YEAR} Gazetteer Files (counties)",
)

# (street, zip, from, to, lon1, lat1, lon2, lat2): one side of one segment, numbers running from
# the segment's first point to its last
Range = tuple[str, str, int, int, float, float, float, float]


def counties_in(bbox: list[float], within=None) -> list[str]:
    """County FIPS codes whose internal point is inside ``bbox`` [w, s, e, n] (and, given
    ``within(lon, lat)``, inside the region's clip area)."""
    w, s, e, n = bbox
    out = []
    with zipfile.ZipFile(fetch(COUNTY_GAZETTEER)) as z:
        name = next(x for x in z.namelist() if x.endswith(".txt"))
        reader = csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter="|")
        head = [h.strip() for h in next(reader)]
        gi, la, lo = head.index("GEOID"), head.index("INTPTLAT"), head.index("INTPTLONG")
        for row in reader:
            lon, lat = float(row[lo]), float(row[la])
            if w <= lon <= e and s <= lat <= n and (within is None or within(lon, lat)):
                out.append(row[gi].strip())
    return sorted(out)


def county_source(fips: str) -> Source:
    return Source(
        key=f"us/tiger{YEAR}/addrfeat/tl_{YEAR}_{fips}_addrfeat.zip",
        url=f"https://www2.census.gov/geo/tiger/TIGER{YEAR}/ADDRFEAT/tl_{YEAR}_{fips}_addrfeat.zip",
        licence=LICENCE,
        attribution=ATTRIBUTION,
    )


_NUM = re.compile(r"^\d+$")


def _side(p: dict, side: str, coords: list) -> Range | None:
    frm, to = p.get(f"{side}FROMHN"), p.get(f"{side}TOHN")
    if not frm or not to or not _NUM.match(frm) or not _NUM.match(to):
        return None  # "12A", "4-10" (Queens style): not a simple range
    (x1, y1), (x2, y2) = coords[0][:2], coords[-1][:2]
    return (p.get("FULLNAME") or "", p.get(f"ZIP{side}") or "", int(frm), int(to), round(x1, 5), round(y1, 5), round(x2, 5), round(y2, 5))


def read_county(zipped: Path) -> list[Range]:
    """Both sides of every named segment with a numeric range, in WGS84."""
    shp = f"/vsizip/{zipped}/{zipped.stem}.shp"
    proc = subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", "/vsistdout/", shp, "-t_srs", "EPSG:4326"],
                          check=True, capture_output=True, text=True)
    out: list[Range] = []
    for line in proc.stdout.splitlines():
        line = line.strip().lstrip("\x1e")
        if not line:
            continue
        f = json.loads(line)
        p, g = f["properties"], f.get("geometry")
        if not p.get("FULLNAME") or not g or g["type"] != "LineString" or len(g["coordinates"]) < 2:
            continue
        for side in ("L", "R"):
            r = _side(p, side, g["coordinates"])
            if r:
                out.append(r)
    return out


def read_ranges(bbox: list[float], within=None) -> list[Range]:
    """Every county's ranges for the region (downloaded once, then cached)."""
    out: list[Range] = []
    for fips in counties_in(bbox, within):
        out.extend(read_county(fetch(county_source(fips))))
    return out
