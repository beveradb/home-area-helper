"""Zone boundary sources, normalised to WGS84 GeoJSON features.

- England & Wales: ONS "LSOA (Dec 2021) Boundaries EW BFE V10", fetched page by page from
  the ONS ArcGIS feature service, simplified server-side to ~5 m.
- Scotland: Scottish Government data zone 2011 boundaries (shapefile in British National
  Grid), reprojected and simplified with ogr2ogr.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterator
from pathlib import Path

import requests

from ..sources import USER_AGENT, Source, cache_dir, fetch

ONS_LSOA21 = (
    "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/"
    "LSOA_2021_EW_BFE_V10_RUC/FeatureServer/3/query"
)
ONS_PAGE = 2000

SCOTLAND_DZ2011 = Source(
    key="zones/SG_DataZoneBdry_2011.zip",
    url="https://maps.gov.scot/ATOM/shapefiles/SG_DataZoneBdry_2011.zip",
    licence="OGL v3",
    attribution="Scottish Government, data zone boundaries 2011",
)


def fetch_lsoa21(*, refresh: bool = False, session: requests.Session | None = None) -> Path:
    """Download all LSOA 2021 polygons (England + Wales) to a cached GeoJSONSeq file."""
    dest = cache_dir() / "zones/lsoa21_bfe.geojsonseq"
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    s = session or requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    tmp = dest.with_suffix(".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(tmp, "w") as out:
        offset = 0
        while True:
            r = s.get(
                ONS_LSOA21,
                params={
                    "where": "1=1",
                    "outFields": "LSOA21CD,LSOA21NM",
                    "outSR": 4326,
                    "maxAllowableOffset": 0.00005,
                    "geometryPrecision": 6,
                    "orderByFields": "FID",
                    "resultOffset": offset,
                    "resultRecordCount": ONS_PAGE,
                    "f": "geojson",
                },
                timeout=300,
            )
            r.raise_for_status()
            feats = r.json().get("features", [])
            for f in feats:
                out.write(json.dumps({"type": "Feature", "properties": f["properties"], "geometry": f["geometry"]}) + "\n")
            n += len(feats)
            if len(feats) < ONS_PAGE:
                break
            offset += ONS_PAGE
    if n < 35000:
        raise RuntimeError(f"LSOA download looks incomplete: {n} features")
    tmp.replace(dest)
    return dest


def scotland_dz2011(*, refresh: bool = False) -> Path:
    """Scottish data zones 2011 as WGS84 GeoJSONSeq (simplified 5 m in BNG before reprojecting)."""
    dest = cache_dir() / "zones/sco_dz2011.geojsonseq"
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    zipped = fetch(SCOTLAND_DZ2011)
    tmp = dest.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    subprocess.run(
        [
            "ogr2ogr", "-f", "GeoJSONSeq", str(tmp),
            f"/vsizip/{zipped}/SG_DataZone_Bdry_2011.shp",
            "-simplify", "5", "-t_srs", "EPSG:4326",
            "-select", "DataZone,Name", "-lco", "COORDINATE_PRECISION=6",
        ],
        check=True,
    )
    tmp.replace(dest)
    return dest


def iter_features(path: Path) -> Iterator[dict]:
    with open(path) as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                yield json.loads(line)
