"""Germany's official house coordinates (ALKIS Hauskoordinaten) for the fifteen Länder that publish
them openly, as one CSV the pipeline reads (``regions/de.py``: ``AddressPoints(schema="csv")``).

Each Land publishes its own file in its own layout (``;``-separated text in UTM 32N or 33N,
CSV with headers, shapefiles). OpenAddresses reads every one of them with a per-Land column map
and publishes the result in one schema (``number``, ``street``, ``unit``, ``city``, ``postcode``,
WGS84 points), so this reads OpenAddresses' processed output of each Land's statewide source
rather than fifteen formats. The data and its licence are the Land's (``docs/DATA-SOURCES.md``,
"Germany", lists each with its licence: dl-de/zero-2-0, dl-de/by-2-0 or CC BY 4.0).
**Bavaria publishes no open house coordinates**: its addresses come from OpenStreetMap alone.

OpenAddresses' downloads need an account: ``OPENADDRESSES_API_KEY`` (in the main clone's
``.envrc``; on the cloud builder, ``hah cloud secrets push OPENADDRESSES_API_KEY``). Run from
pipeline/, on the builder (Andrew, 2026-12-08: not on the Mac):

    hah cloud run -- "uv run python scripts/make_de_csv.py && uv run hah build de"

Each source's latest output is downloaded once into ``cache/de/oa/`` (about 550 MB, gzipped
GeoJSON lines). City and county sources that OpenAddresses also lists (Cologne, Frankfurt, …) lie
inside their Land's statewide file and are not read.

What is kept: points with a number and a street, inside Germany's box. The number is written as
the Land writes it with its addition joined on ("16" and "a" is "16a"), the town without the title some Länder add ("Flensburg, Stadt" is
Flensburg). ``POSTCODE`` is empty
where the Land's file has none (North Rhine-Westphalia and Hesse publish house coordinates
"ohne postalische Angaben"). A number on a street at one spot is kept once.

Columns: ``NUMBER, STREET, CITY, POSTCODE, LON, LAT, LAND`` (the Land's two-letter code).
"""

from __future__ import annotations

import csv
import gzip
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

import requests

sys.path.insert(0, ".")
from hah.sources import USER_AGENT, cache_dir  # noqa: E402

API = "https://batch.openaddresses.io/api"
OUT_KEY = "de/de-addresses.csv"
HEADER = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "LAND"]
WEST, SOUTH, EAST, NORTH = 5.4, 46.9, 15.5, 55.4
#: OpenAddresses' source name -> the Land's code. Bavaria ("by") has building outlines only.
STATEWIDE = {
    "de/berlin": "BE", "de/bb/statewide": "BB", "de/bw/statewide": "BW", "de/hb/statewide": "HB",
    "de/he/statewide": "HE", "de/hh/statewide": "HH", "de/mv/statewide": "MV", "de/ni/statewide": "NI",
    "de/nw/statewide": "NW", "de/rp/statewide": "RP", "de/sh/statewide": "SH", "de/sl/statewide": "SL",
    "de/sn/statewide": "SN", "de/st/statewide": "ST", "de/th/statewide": "TH",
}
_POSTCODE = re.compile(r"^\d{5}$")


def jobs() -> dict[str, dict]:
    """The latest processed output of each statewide source: ``{source: {job, updated, …}}``."""
    r = requests.get(f"{API}/data", params={"source": "de/", "layer": "addresses"},
                     headers={"User-Agent": USER_AGENT}, timeout=60)
    r.raise_for_status()
    got = {x["source"]: x for x in r.json() if x["source"] in STATEWIDE and x["output"].get("output")}
    missing = sorted(set(STATEWIDE) - set(got))
    if missing:
        raise SystemExit(f"OpenAddresses has no output for {missing}")
    return got


def download(source: str, job: int) -> Path:
    d = cache_dir() / "de/oa"
    d.mkdir(parents=True, exist_ok=True)
    f = d / f"{source.removeprefix('de/').replace('/', '-')}--{job}.geojson.gz"
    if f.exists() and f.stat().st_size > 0:
        return f
    key = os.environ.get("OPENADDRESSES_API_KEY")
    if not key:
        raise SystemExit("OPENADDRESSES_API_KEY is not set (see the docstring)")
    r = requests.get(f"{API}/job/{job}/output/source.geojson.gz", timeout=900, stream=True,
                     headers={"User-Agent": USER_AGENT, "Authorization": f"Bearer {key}"})
    r.raise_for_status()
    tmp = f.with_suffix(".part")
    with open(tmp, "wb") as fh:
        for chunk in r.iter_content(1 << 20):
            fh.write(chunk)
    tmp.replace(f)
    return f


def house_number(number: str, unit: str) -> str:
    """The number as written on the house: "16" with the addition "a" is "16a" (a letter joins
    on, anything else follows a space: "12 .2" stays as the Land wrote it)."""
    number, unit = " ".join(number.split()), " ".join(unit.split())
    if not unit or number.lower().endswith(unit.lower()):
        return number
    return f"{number}{unit.lower()}" if unit.isalpha() and len(unit) <= 2 else f"{number} {unit}"


def town(city: str) -> str:
    """The town as people write it: some Länder add the municipality's title after a comma
    ("Flensburg, Stadt", "Quedlinburg, Welterbestadt")."""
    return " ".join(city.split(",")[0].split())


def rows(path: Path, land: str):
    """``[NUMBER, STREET, CITY, POSTCODE, LON, LAT, LAND]`` for each usable point of one file."""
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            feat = json.loads(line)
            g, p = feat.get("geometry") or {}, feat.get("properties") or {}
            number, street = (p.get("number") or "").strip(), " ".join((p.get("street") or "").split())
            if g.get("type") != "Point" or not number or not street:
                continue
            x, y = g["coordinates"][:2]
            if not (WEST <= x <= EAST and SOUTH <= y <= NORTH):
                continue
            pc = (p.get("postcode") or "").strip()
            yield [house_number(number, p.get("unit") or ""), street, town(p.get("city") or ""),
                   pc if _POSTCODE.match(pc) else "", round(x, 6), round(y, 6), land]


def main() -> None:
    dest = cache_dir() / OUT_KEY
    tmp = dest.with_suffix(".partial.csv")
    seen: set[tuple] = set()
    counts: Counter = Counter()
    with_pc: Counter = Counter()
    repeats = 0
    found = jobs()
    with open(tmp, "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(HEADER)
        for source, land in STATEWIDE.items():
            x = found[source]
            f = download(source, x["job"])
            for r in rows(f, land):
                key = (r[0].lower(), r[1].lower(), round(r[4], 5), round(r[5], 5))
                if key in seen:
                    repeats += 1
                    continue
                seen.add(key)
                w.writerow(r)
                counts[land] += 1
                with_pc[land] += bool(r[3])
            print(f"{land} {source} (job {x['job']}, {x.get('updated', '')[:10]}): {counts[land]:,} points, "
                  f"{with_pc[land]:,} with a postcode", flush=True)
    tmp.replace(dest)
    print(f"{dest}: {sum(counts.values()):,} points ({repeats:,} repeats dropped)")


if __name__ == "__main__":
    main()
