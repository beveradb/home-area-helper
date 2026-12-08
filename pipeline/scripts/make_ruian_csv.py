"""Czechia's address register, RÚIAN's address points, as the one CSV the pipeline reads
(``regions/cz.py``: ``AddressPoints(schema="csv")``; the columns are OpenAddresses' names, so the
``openaddresses`` schema reads it too).

ČÚZK (the Czech Office for Surveying, Mapping and Cadastre) publishes every address point in the
country each month as one zip of 6,258 CSV files, one per municipality (semicolons, Windows-1250,
positions in S-JTSK), under CC BY 4.0: ``https://vdp.cuzk.gov.cz/vymenny_format/csv/<date>_OB_ADR_csv.zip``,
where the date is the last day of the month before. Run from pipeline/:

    uv run python scripts/make_ruian_csv.py              # -> cache/cz/ruian-addresses.csv
    uv run python scripts/make_ruian_csv.py --refresh    # download this month's zip again first
    uv run python scripts/make_ruian_csv.py --date 20261130

The zip is downloaded once into ``cache/cz/ruian/`` (ČÚZK's server is slow: 63 MB can take ten
minutes). What is written, one row per address point:

- ``NUMBER``: the number people write after the street. A Czech building has a číslo popisné
  (the building's number in its part of the municipality: "1896") and, in the towns that use
  them, a číslo orientační (its number along the street: "46", sometimes with a letter, "46a").
  The full form is "Vinohradská 1896/46"; people write and type "Vinohradská 46". So: the
  orientation number with its letter where the address has one, else the building's number.
  The building's number is kept beside it in ``CP``.
- Addresses of buildings with a číslo evidenční (registration numbers, "č.ev.": weekend
  cottages and garden huts) are left out: they are numbered apart from the houses, so "12" and
  "ev. 12" in one village would be two different buildings with one number.
- ``STREET``: the street; an address with no street (most villages have none) uses its part of
  the municipality (část obce), as Czech addresses do: "Lhota 12".
- ``CITY``: the municipality (obec). ``POSTCODE``: the PSČ as written, "110 00".
- ``LON``, ``LAT``: WGS84, from S-JTSK (the file's ``Souřadnice Y`` and ``X`` are positive
  westings and southings: EPSG:5514's easting is −Y and its northing −X), by pyproj.
  Addresses without a position (a few thousand) are left out.
- ``OBEC``: the municipality's RÚIAN code (the pipeline holds municipalities out by it), and
  ``CP``: the building's number where ``NUMBER`` is the orientation number.

Names are as the register writes them (proper case, with their marks).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import sys
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir, fetch  # noqa: E402

LICENCE = "CC BY 4.0"
ATTRIBUTION = "ČÚZK (Czech Office for Surveying, Mapping and Cadastre), RÚIAN address points"
URL = "https://vdp.cuzk.gov.cz/vymenny_format/csv/{date}_OB_ADR_csv.zip"
HEADER = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "OBEC", "CP"]
WEST, SOUTH, EAST, NORTH = 12.0, 48.5, 18.9, 51.1  # Czechia and a little more

OBEC_KOD, OBEC, CAST, ULICE = "Kód obce", "Název obce", "Název části obce", "Název ulice"
TYP, DOMOVNI, ORIENTACNI, ZNAK, PSC = "Typ SO", "Číslo domovní", "Číslo orientační", "Znak čísla orientačního", "PSČ"
Y, X = "Souřadnice Y", "Souřadnice X"


def source(date: str) -> Source:
    return Source(key=f"cz/ruian/{date}_OB_ADR_csv.zip", url=URL.format(date=date), licence=LICENCE, attribution=ATTRIBUTION)


def latest(today: dt.date) -> str:
    """The newest file's date: the last day of the month before ``today``."""
    return (today.replace(day=1) - dt.timedelta(days=1)).strftime("%Y%m%d")


def _v(r: dict, k: str) -> str:
    return (r.get(k) or "").strip()


def postcode(psc: str) -> str:
    """"11000" -> "110 00"."""
    digits = "".join(ch for ch in psc if ch.isdigit())
    return f"{digits[:3]} {digits[3:]}" if len(digits) == 5 else ""


def address(r: dict) -> tuple[str, str, str, str, str, str] | str:
    """``(number, street, city, postcode, municipality code, building number)`` for one row of a
    RÚIAN file, or the reason it is left out."""
    building = _v(r, DOMOVNI)
    if not building.isdigit():
        return "no number"
    if _v(r, TYP).lower().replace(" ", "") != "č.p.":
        return "registration number (č.ev.)"
    orientation = _v(r, ORIENTACNI)
    number = orientation + _v(r, ZNAK).lower() if orientation.isdigit() else building
    street = _v(r, ULICE) or _v(r, CAST) or _v(r, OBEC)
    if not street:
        return "no street or village"
    return number, street, _v(r, OBEC), postcode(_v(r, PSC)), _v(r, OBEC_KOD), building if number != building else ""


def convert(rows: Iterable[dict], stats: Counter, to_wgs84=None) -> Iterator[list]:
    """Rows of RÚIAN files as output rows. ``to_wgs84(eastings, northings) -> (lons, lats)``."""
    if to_wgs84 is None:
        from pyproj import Transformer

        to_wgs84 = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True).transform
    kept, es, ns = [], [], []
    for r in rows:
        stats["rows"] += 1
        a = address(r)
        if isinstance(a, str):
            stats[a] += 1
            continue
        try:
            e, n = -float(_v(r, Y).replace(",", ".")), -float(_v(r, X).replace(",", "."))
        except ValueError:
            stats["no position"] += 1
            continue
        if not _v(r, ULICE):
            stats["no street: the village's name"] += 1
        kept.append(a)
        es.append(e)
        ns.append(n)
    if not kept:
        return
    lons, lats = to_wgs84(es, ns)
    for (number, street, city, pc, obec, cp), lon, lat in zip(kept, lons, lats):
        if not (WEST <= lon <= EAST and SOUTH <= lat <= NORTH):
            stats["outside Czechia"] += 1
            continue
        stats["written"] += 1
        stats["with an orientation number" if cp else "with the building's number only"] += 1
        yield [number, street, city, pc, round(lon, 6), round(lat, 6), obec, cp]


def read_zip(path: Path) -> Iterator[Iterator[dict]]:
    """The rows of each municipality's file in turn."""
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            if name.lower().endswith(".csv"):
                with z.open(name) as f:
                    yield csv.DictReader(io.TextIOWrapper(f, encoding="cp1250", newline=""), delimiter=";")


def main(argv: list[str]) -> None:
    refresh = "--refresh" in argv
    date = argv[argv.index("--date") + 1] if "--date" in argv else latest(dt.date.today())
    zipped = fetch(source(date), refresh=refresh, timeout=3600)
    dest = cache_dir() / "cz/ruian-addresses.csv"
    tmp = dest.with_suffix(".partial.csv")
    stats: Counter = Counter()
    files = 0
    with open(tmp, "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(HEADER)
        for rows in read_zip(zipped):
            files += 1
            w.writerows(convert(rows, stats))
    tmp.replace(dest)
    print(f"{zipped.name}: {files:,} files", {k: f"{v:,}" for k, v in stats.items() if v})
    print(f"{dest}: {stats['written']:,} rows, {dest.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main(sys.argv[1:])
