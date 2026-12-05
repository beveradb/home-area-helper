"""One state's address points from OpenAddresses, as a single CSV the pipeline reads like a NENA
register (``AddressPoints(schema="nena-csv")``): for states with no statewide file of their own,
where OpenAddresses gathers the counties' and cities' (California: 112 sources).

OpenAddresses' downloads need an account: the API key is ``OPENADDRESSES_API_KEY`` (in the
git-ignored ``.env`` at the repo root; Andrew's account, 2026-12-05). The list of sources is
public. Run from pipeline/:

    set -a; . ../.env; set +a
    uv run python scripts/make_openaddresses_csv.py ca 06      # -> cache/us/oa-ca-addresses.csv

Each source's latest output (``source.geojson.gz``) is downloaded once into
``cache/us/oa-<st>/``. The CSV has NENA's column names (``X``, ``Y``, ``Add_Number``, ``St_Name``
holding the whole street, ``Unit``, ``Post_Comm``, ``Post_Code``) and ``County``, the Census county
the point is in (so a hold-out by county is exact: the City of Redding's file is in Shasta), and
``Source``. A number on a street at one spot is kept once: city files overlap their counties'.
"""

from __future__ import annotations

import csv
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import requests
import shapely
from shapely.geometry import shape

sys.path.insert(0, ".")
from hah.sources import USER_AGENT, Source, cache_dir, fetch  # noqa: E402
from hah.zones.acs import CENSUS_LICENCE  # noqa: E402

API = "https://batch.openaddresses.io/api"
COUNTIES = Source(
    key="us/cb_2024_us_county_500k.zip",
    url="https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_us_county_500k.zip",
    licence=CENSUS_LICENCE,
    attribution="U.S. Census Bureau, 2024 Cartographic Boundary Files (counties)",
)


def counties(fips: str) -> tuple[list[str], list]:
    """The state's counties (name, shape), from the Census cartographic boundary file."""
    zipped = fetch(COUNTIES)
    out = subprocess.run(["ogr2ogr", "-f", "GeoJSONSeq", "/vsistdout/", f"/vsizip/{zipped}/{zipped.stem}.shp",
                          "-t_srs", "EPSG:4326", "-where", f"STATEFP = '{fips}'", "-select", "NAME"],
                         check=True, capture_output=True, text=True).stdout
    names, shapes = [], []
    for line in out.splitlines():
        line = line.strip().lstrip("\x1e")
        if line:
            f = json.loads(line)
            names.append(f["properties"]["NAME"])
            shapes.append(shapely.make_valid(shape(f["geometry"])))
    return names, shapes


def sources(st: str) -> list[dict]:
    r = requests.get(f"{API}/data", params={"source": f"us/{st}", "layer": "addresses"},
                     headers={"User-Agent": USER_AGENT}, timeout=60)
    r.raise_for_status()
    return [x for x in r.json() if x["source"].startswith(f"us/{st}/") and x.get("size") and x["output"].get("output")]


def download(st: str, rows: list[dict]) -> list[Path]:
    key = os.environ.get("OPENADDRESSES_API_KEY")
    d = cache_dir() / f"us/oa-{st}"
    d.mkdir(parents=True, exist_ok=True)
    out = []
    for x in rows:
        f = d / f"{x['source'].split('/')[-1]}--{x['name']}.geojson.gz"
        if not f.exists() or f.stat().st_size == 0:
            if not key:
                raise SystemExit("OPENADDRESSES_API_KEY is not set (see the docstring)")
            r = requests.get(f"{API}/job/{x['job']}/output/source.geojson.gz", timeout=600, stream=True,
                             headers={"User-Agent": USER_AGENT, "Authorization": f"Bearer {key}"})
            r.raise_for_status()
            tmp = f.with_suffix(".part")
            with open(tmp, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
            tmp.replace(f)
        out.append(f)
    return out


def main(st: str, fips: str) -> None:
    names, shapes = counties(fips)
    tree = shapely.STRtree(shapes)
    files = download(st, sources(st))
    dest = cache_dir() / f"us/oa-{st}-addresses.csv"
    tmp = dest.with_suffix(".partial.csv")
    seen: set[tuple] = set()
    kept = dropped = outside = 0
    with open(tmp, "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(["X", "Y", "Add_Number", "St_Name", "Unit", "Post_Comm", "Post_Code", "County", "Source"])
        # counties first, so a city's repeat of a county point is the one dropped
        for f in sorted(files, key=lambda p: (not p.name.endswith("--county.geojson.gz"), p.name)):
            rows = []
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                for line in fh:
                    feat = json.loads(line)
                    g, p = feat.get("geometry") or {}, feat["properties"]
                    if g.get("type") != "Point" or not p.get("number") or not p.get("street"):
                        continue
                    x, y = g["coordinates"][:2]
                    key = (p["number"].strip().lower(), " ".join(p["street"].lower().split()), round(x, 4), round(y, 4))
                    if key in seen:
                        dropped += 1
                        continue
                    seen.add(key)
                    rows.append((x, y, p))
            if not rows:
                continue
            pts = shapely.points(np.array([r[0] for r in rows]), np.array([r[1] for r in rows]))
            p_idx, c_idx = tree.query(pts, predicate="within")
            county = np.full(len(rows), -1)
            county[p_idx] = c_idx
            for (x, y, p), c in zip(rows, county):
                if c < 0:
                    outside += 1
                w.writerow([round(x, 6), round(y, 6), p["number"].strip(), " ".join(p["street"].split()), (p.get("unit") or "").strip(),
                            (p.get("city") or "").strip(), (p.get("postcode") or "").strip()[:5], names[c] if c >= 0 else "",
                            f.name.removesuffix(".geojson.gz")])
                kept += 1
            print(f"{f.name}: {len(rows):,}", flush=True)
    tmp.replace(dest)
    print(f"{dest}: {kept:,} points ({dropped:,} repeats dropped, {outside:,} outside every county)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
