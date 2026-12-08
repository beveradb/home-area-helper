"""Denmark's address register, DAR (Danmarks Adresseregister), as the one CSV the pipeline reads
(``regions/dk.py``: ``AddressPoints(schema="csv")``; the columns are OpenAddresses' names).

DAR is free basic data (CC BY 4.0; credit "Danmarks Meteorologiske Institut, Kort og
Grunddata"), published since DAWA closed (1 October 2026) only on Datafordeleren, whose file
download needs a free account's API key (``DATAFORDELER_API_KEY``). The register is normalised
into many tables; two are enough here:

- ``Husnummer`` (house numbers: an access address, about 2.6 million): ``husnummertekst`` ("12B"),
  ``adgangsadressebetegnelse`` (the address as written, "Pragtstjernevej 2, Tørring, 7620
  Lemvig": street and number, the supplementary town name if any, postcode and post town),
  ``status`` and ``adgangspunkt``, the id of its point;
- ``Adressepunkt`` (the points): ``id_lokalId`` and ``position``, a WKT point in ETRS89 / UTM 32N
  (EPSG:25832), turned into degrees here.

Each total download is a zip of one CSV (Husnummer 470 MB, Adressepunkt 324 MB zipped: Datafordeler
serves them at a few hundred kB/s, so the first run takes most of an hour). Run from pipeline/:

    direnv exec ~/Projects/beveradb uv run python scripts/make_dar_csv.py   # -> cache/dk/dar-addresses.csv

What is kept: house numbers in force (status 3) or provisional (2), not those closed (4) or
withdrawn (5); each with its point, its number with its letter as written, its street (the
address's first part without the number), its postcode and post town. The supplementary town name
("Tørring") is left out: people write the post town ("7620 Lemvig"). One row per street, number
and postcode.

Columns: ``NUMBER, STREET, CITY, POSTCODE, LON, LAT``.
"""

from __future__ import annotations

import csv
import io
import re
import sys
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir  # noqa: E402
from hah.zones.dk import fetch_datafordeler  # noqa: E402

_GETFILE = "https://api.datafordeler.dk/FileDownloads/GetFile?Register=DAR&type=current&format=csv"
_TERMS = "CC BY 4.0 (free basic data; credit Danmarks Meteorologiske Institut, Kort og Grunddata)"
HUSNUMMER = Source(key="dk/dar-husnummer-current-csv.zip", url=f"{_GETFILE}&LatestTotalForEntity=Husnummer",
                   licence=_TERMS, attribution="DAR Husnummer (Datafordeleren)")
ADRESSEPUNKT = Source(key="dk/dar-adressepunkt-current-csv.zip", url=f"{_GETFILE}&LatestTotalForEntity=Adressepunkt",
                      licence=_TERMS, attribution="DAR Adressepunkt (Datafordeleren)")
OUT_KEY = "dk/dar-addresses.csv"
HEADER = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT"]
#: Husnummer status: 2 provisional, 3 in force (4 closed and 5 withdrawn are left out)
KEEP_STATUS = {"2", "3"}
POINT = re.compile(r"POINT\s*Z?\s*\(\s*([-\d.eE+]+)\s+([-\d.eE+]+)")
POSTCODE_TOWN = re.compile(r"^(\d{4})\s+(.+)$")
#: Denmark with Bornholm and Christiansø
WEST, SOUTH, EAST, NORTH = 7.9, 54.5, 15.3, 57.8


def rows_of(zipped: Path) -> Iterator[dict]:
    """The rows of the one CSV in a Datafordeler zip, as it streams."""
    with zipfile.ZipFile(zipped) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(name) as raw:
            yield from csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))


def split_address(text: str, number: str) -> tuple[str, str, str] | None:
    """"Pragtstjernevej 2, Tørring, 7620 Lemvig" and its number "2" -> ("Pragtstjernevej", "7620",
    "Lemvig"); None when the text is not of that shape."""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) < 2:
        return None
    m = POSTCODE_TOWN.match(parts[-1])
    first = parts[0]
    if not m or not number or not first.endswith(" " + number):
        return None
    street = first[: -len(number)].strip()
    return (street, m.group(1), m.group(2).strip()) if street else None


def wanted_points(rows: Iterable[dict], stats: Counter) -> dict[str, tuple[str, str, str, str]]:
    """Husnummer rows in force: point id -> (number, street, postcode, town)."""
    out: dict[str, tuple[str, str, str, str]] = {}
    for r in rows:
        stats["house numbers"] += 1
        if (r.get("status") or "").strip() not in KEEP_STATUS:
            stats["closed or withdrawn"] += 1
            continue
        number = (r.get("husnummertekst") or "").strip().replace(" ", "")
        got = split_address(r.get("adgangsadressebetegnelse") or "", number)
        point = (r.get("adgangspunkt") or "").strip()
        if not got or not point:
            stats["no number, street or point"] += 1
            continue
        street, postcode, town = got
        out[point] = (number, street, postcode, town)
    return out


def to_degrees(xs: list[float], ys: list[float]) -> tuple[list[float], list[float]]:
    from pyproj import Transformer

    lon, lat = Transformer.from_crs("EPSG:25832", "EPSG:4326", always_xy=True).transform(xs, ys)
    return list(lon), list(lat)


def convert(houses: dict[str, tuple[str, str, str, str]], points: Iterable[dict], stats: Counter,
            batch: int = 200_000) -> Iterator[list]:
    """Output rows: each house number at its point, once per street, number and postcode."""
    seen: set[tuple[str, str, str]] = set()
    pending: list[tuple[tuple[str, str, str, str], float, float]] = []

    def flush() -> Iterator[list]:
        if not pending:
            return
        lons, lats = to_degrees([p[1] for p in pending], [p[2] for p in pending])
        for (number, street, postcode, town), lon, lat in zip([p[0] for p in pending], lons, lats):
            if not (WEST <= lon <= EAST and SOUTH <= lat <= NORTH):
                stats["outside Denmark's box"] += 1
                continue
            key = (number.lower(), street.lower(), postcode)
            if key in seen:
                stats["repeats dropped"] += 1
                continue
            seen.add(key)
            stats["written"] += 1
            yield [number, street, town, postcode, round(lon, 6), round(lat, 6)]
        pending.clear()

    for r in points:
        house = houses.get((r.get("id_lokalId") or "").strip())
        if house is None:
            continue
        m = POINT.match((r.get("position") or "").strip())
        if not m:
            stats["point without a position"] += 1
            continue
        pending.append((house, float(m.group(1)), float(m.group(2))))
        if len(pending) >= batch:
            yield from flush()
    yield from flush()
    stats["house numbers without their point"] = len(houses) - stats["written"] - stats["repeats dropped"] - stats["outside Denmark's box"]


def main() -> None:
    dest = cache_dir() / OUT_KEY
    dest.parent.mkdir(parents=True, exist_ok=True)
    stats: Counter = Counter()
    houses = wanted_points(rows_of(fetch_datafordeler(HUSNUMMER)), stats)
    tmp = dest.with_suffix(".partial.csv")
    with open(tmp, "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(HEADER)
        w.writerows(convert(houses, rows_of(fetch_datafordeler(ADRESSEPUNKT)), stats))
    tmp.replace(dest)
    print({k: f"{v:,}" for k, v in stats.items()})
    print(f"{dest}: {stats['written']:,} rows, {dest.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
