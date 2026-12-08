"""Iceland's address register, Staðfangaskrá, as the one CSV the pipeline reads
(``regions/isl.py``: ``AddressPoints(schema="csv")``; the columns are OpenAddresses' names, so the
``openaddresses`` schema reads it too).

HMS (Húsnæðis- og mannvirkjastofnun, the Housing and Construction Authority) keeps the register
and serves all of it from its geoserver as one CSV (38 MB, about 140,000 address points, updated
daily) under the Icelandic government's open licence. Run from pipeline/:

    uv run python scripts/make_isl_addresses_csv.py            # -> cache/isl/stadfangaskra.csv
    uv run python scripts/make_isl_addresses_csv.py --refresh  # download the register again first

The register's coordinates are already in degrees (``E_HNIT_WGS84``, ``N_HNIT_WGS84``), so the
pipeline's ``csv`` schema could read it as published. This script exists for two things the
schema can't do:

- **Both forms of every street name.** Icelandic declines names, and an address is written in
  the dative: the street is "Laugavegur" (nominative, ``HEITI_NF``: what maps, signs and
  OpenStreetMap show) but the address is "Laugavegi 26" (dative, ``HEITI_TGF``: what is on an
  envelope and in most listings). The two differ on 73% of numbered addresses, and people type
  either. So a point whose forms differ gets **two rows**, one for each, as Belgium's converter
  gives a Brussels address a French and a Dutch row.
- **The town.** The register has the postcode but no town's name. The postcode's town
  ("101 Reykjavík", "600 Akureyri") comes from Byggðastofnun's postcode table (the Icelandic
  Regional Development Institute, which looks after postcodes), with its notes taken off
  ("Akureyri, dreifbýli": the countryside round Akureyri, is "Akureyri").

What is kept: points with a house number (a farm or summer house with a name and no number is
found by its name in OpenStreetMap, not here); the number with its letter as written ("34B";
a letter that isn't one, "*" or "!", is dropped); one row per form of a street, number and
postcode (the first point seen: 2,767 points repeat one, entrances of the same building).

Columns: ``NUMBER, STREET, CITY, POSTCODE, LON, LAT`` (WGS84, as published), then ``SVFNR`` (the
municipality's four-digit number: the pipeline holds municipalities out by it) and ``FORM``
(``nf`` nominative, ``tgf`` dative).
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir, fetch  # noqa: E402

REGISTER = Source(
    key="isl/stadfangaskra-wfs.csv",
    url="https://gis.fasteignaskra.is/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature"
        "&typeNames=public:Stadfangaskra&outputFormat=csv",
    licence="Icelandic government open licence for public-sector information (modelled on the UK Open Government "
            "Licence v3): free, perpetual, any use; state the source",
    attribution="Byggir á upplýsingum frá HMS (Staðfangaskrá)",
)
POSTCODE_TOWNS = Source(
    key="isl/postnumer.csv",
    url="https://gis.natt.is/geoserver/byggdastofnun/wfs?service=WFS&version=1.1.0&request=GetFeature"
        "&typeName=byggdastofnun:postnumer&outputFormat=csv&propertyName=postnumer,stadur,flokkun_postnumera",
    licence="Free to copy, reuse and publish (\"Öllum er heimilt að afrita, endurnýta og birta gögnin að vild\"); credit the source",
    attribution="Byggt á gögnum frá Byggðastofnun (póstnúmer)",
)
OUT_KEY = "isl/stadfangaskra.csv"
WEST, SOUTH, EAST, NORTH = -24.7, 63.2, -13.3, 66.7  # the island, Vestmannaeyjar and Grímsey
HEADER = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "SVFNR", "FORM"]


def _v(r: dict, k: str) -> str:
    return (r.get(k) or "").strip()


def town(stadur: str) -> str:
    """A postcode's town from the table's name for it: "Akureyri, dreifbýli" (its countryside)
    and "Akureyri, utan Glerár" (north of the river) are both "Akureyri"."""
    return stadur.split(",")[0].strip()


def read_towns(rows: Iterable[dict]) -> dict[str, str]:
    """Postcode -> town. A code with several outlines (islands) has one name; a row with no code is left out."""
    towns: dict[str, str] = {}
    for r in rows:
        code, name = _v(r, "postnumer"), town(_v(r, "stadur"))
        if re.fullmatch(r"\d{3}", code) and name:
            towns.setdefault(code, name)
    return towns


def number(r: dict) -> str:
    """The house number with its letter, as written ("34B", "113a"); "" where there is none."""
    num = _v(r, "HUSNR")
    if not num or not any(ch.isdigit() for ch in num):
        return ""
    letter = _v(r, "BOKST")
    return num.replace(" ", "") + (letter if re.fullmatch(r"[^\W\d_]{1,2}", letter) else "")


def rows_for(r: dict, towns: dict[str, str]) -> Iterator[list]:
    """The output rows for one row of the register: none (no number, name or point), one, or two
    where the dative differs from the nominative."""
    num, postcode = number(r), _v(r, "POSTNR")
    try:
        lon, lat = float(_v(r, "E_HNIT_WGS84")), float(_v(r, "N_HNIT_WGS84"))
    except ValueError:
        return
    if not num or not (WEST <= lon <= EAST and SOUTH <= lat <= NORTH):
        return
    postcode = postcode if re.fullmatch(r"\d{3}", postcode) else ""
    seen = set()
    for form, column in (("nf", "HEITI_NF"), ("tgf", "HEITI_TGF")):
        street = _v(r, column)
        if not street or street in seen:
            continue
        seen.add(street)
        yield [num, street, towns.get(postcode, ""), postcode, round(lon, 6), round(lat, 6), _v(r, "SVFNR"), form]


def convert(rows: Iterable[dict], towns: dict[str, str], stats: Counter) -> Iterator[list]:
    """The register's rows as output rows, a number on a street in a postcode once per form."""
    seen: set[tuple] = set()
    for r in rows:
        stats["rows"] += 1
        out = list(rows_for(r, towns))
        if not out:
            stats["no number, name or point"] += 1
            continue
        fresh = False
        for row in out:
            key = (row[0].lower(), row[1].lower(), row[3])
            if key in seen:
                continue
            seen.add(key)
            fresh = True
            stats[f"written {row[7]}"] += 1
            if not row[2]:
                stats["written without a town"] += 1
            yield row
        stats["addresses" if fresh else "repeats dropped"] += 1


def read_csv(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def main(refresh: bool = False) -> None:
    dest = cache_dir() / OUT_KEY
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".partial.csv")
    stats: Counter = Counter()
    towns = read_towns(read_csv(fetch(POSTCODE_TOWNS, refresh=refresh)))
    with open(tmp, "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(HEADER)
        w.writerows(convert(read_csv(fetch(REGISTER, refresh=refresh, timeout=1800)), towns, stats))
    tmp.replace(dest)
    print({k: f"{v:,}" for k, v in stats.items()})
    print(f"{len(towns)} postcodes with a town")
    print(f"{dest}: {stats['written nf'] + stats['written tgf']:,} rows, {dest.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main(refresh="--refresh" in sys.argv[1:])
