"""Belgium's address register, BeST Address, as the one CSV the pipeline reads
(``regions/be.py``: ``AddressPoints(schema="csv")``; the columns are OpenAddresses' names, so the
``openaddresses`` schema reads it too).

BOSA (the federal Policy and Support service) merges the three regions' registers (Flanders'
Adressenregister, Brussels' UrbIS, Wallonia's ICAR) and publishes one zip of CSV per region, every
week, under CC BY 4.0 (https://opendata.bosa.be). Run from pipeline/:

    uv run python scripts/make_best_csv.py            # -> cache/be/best-addresses.csv
    uv run python scripts/make_best_csv.py --refresh  # download the three zips again first

The zips are downloaded once into ``cache/be/best/``. What is kept:

- ``status=current`` only (Flanders' file also holds retired, proposed and rejected addresses).
- Addresses with a position in Belgium (about 98,000 Walloon ones have none yet: the file puts
  them at Lambert 0, 0).
- One row per house number on a street in a postcode: box numbers (flats: "bus 3", "bte 3") are
  dropped, and the first row seen for a number gives its point.
- The street and the town in the municipality's language: Dutch in Flanders, French in
  Wallonia, German in the nine German-speaking municipalities (where the register has a German
  name), and **both** in the Brussels region: two rows for one point, "Rue de la Loi 16,
  Bruxelles" and "Wetstraat 16, Brussel", so either spelling is found. Where a row has no name in
  its municipality's language, the first of its other names is used.
- The town is the postal name ("Heverlee", as on an envelope) where the file gives the postcode
  one name, else the municipality (the files list every name of a postcode that has several:
  "HERSELT/Ramsel"). House numbers are kept as written ("40A").

Columns: ``NUMBER, STREET, CITY, POSTCODE, LON, LAT`` (WGS84, as published), then ``NIS`` (the
municipality's five-digit code: the pipeline holds municipalities out by it), ``REGION``
(``vlg``, ``bru``, ``wal``) and ``LANG`` (``nl``, ``fr``, ``de``: the language of the row's names).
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
from hah.sources import Source, cache_dir, fetch  # noqa: E402
from hah.zones.be import proper  # noqa: E402

LICENCE = "CC BY 4.0"
ATTRIBUTION = "BeST Address (BOSA, from the address registers of Flanders, Brussels and Wallonia)"
REGIONS = {"vlg": "bevlg", "bru": "bebru", "wal": "bewal"}
SOURCES = {r: Source(key=f"be/best/openaddress-{name}.zip", url=f"https://opendata.bosa.be/download/best/openaddress-{name}.zip",
                     licence=LICENCE, attribution=ATTRIBUTION) for r, name in REGIONS.items()}
#: the German-speaking municipalities (NIS codes): Amel, Büllingen, Bütgenbach, Eupen, Kelmis,
#: Lontzen, Raeren, Sankt Vith, Burg-Reuland
GERMAN_SPEAKING = frozenset({"63001", "63012", "63013", "63023", "63040", "63048", "63061", "63067", "63087"})
WEST, SOUTH, EAST, NORTH = 2.4, 49.4, 6.5, 51.6  # Belgium and a little more
HEADER = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "NIS", "REGION", "LANG"]


def _v(r: dict, k: str) -> str:
    return (r.get(k) or "").strip()


def languages(region: str, nis: str) -> tuple[str, ...]:
    """The language(s) an address is written in: one row comes out for each."""
    if region == "bru":
        return ("fr", "nl")
    if region == "vlg":
        return ("nl",)
    return ("de",) if nis in GERMAN_SPEAKING else ("fr",)


def _named(r: dict, base: str, lang: str) -> tuple[str, str]:
    """``base`` in ``lang``, else in the first other language that has it (and which that was)."""
    for lg in (lang, *[x for x in ("nl", "fr", "de") if x != lang]):
        v = _v(r, f"{base}_{lg}")
        if v:
            return v, lg
    return "", lang


def town(postname: str, municipality: str) -> str:
    """The town written after the postcode. The files give a postcode's postal name ("Heverlee",
    "Kessel-Lo") where it has one, its main name in capitals ("LEUVEN"), and every name it has
    where there are several ("HERSELT/Ramsel"): then the municipality is the only safe one."""
    postname = re.sub(r"\s*\(\d{4}\)$|_+$", "", postname).strip()  # Wallonia's "Cuesmes (7033)" and "Liège_"
    if not postname or "/" in postname or postname.lower() == municipality.lower():
        return municipality or ("" if "/" in postname else proper(postname))
    return proper(postname) if postname.isupper() else postname


def rows_for(r: dict, region: str) -> Iterator[list]:
    """The output rows for one row of a BeST file: none (not current, no number, street or
    point), one, or in Brussels two."""
    if _v(r, "status").lower() != "current":
        return
    number, postcode, nis = _v(r, "house_number").replace(" ", ""), _v(r, "postcode"), _v(r, "municipality_id")
    try:
        lon, lat = float(_v(r, "EPSG:4326_lon")), float(_v(r, "EPSG:4326_lat"))
    except ValueError:
        return
    if not number or not any(ch.isdigit() for ch in number) or not (WEST <= lon <= EAST and SOUTH <= lat <= NORTH):
        return  # (Wallonia's addresses with no position yet are at Lambert 0, 0: off the coast of Spain)
    seen = set()
    for lang in languages(region, nis):
        street, got = _named(r, "streetname", lang)
        if not street or street in seen:
            continue  # a Brussels street with one name ("Square Marie-Louise" in both): one row
        seen.add(street)
        city = town(_v(r, f"postname_{got}"), _v(r, f"municipality_name_{got}") or _named(r, "municipality_name", got)[0])
        yield [number, street, city, postcode, round(lon, 6), round(lat, 6), nis, region, got]


def convert(rows: Iterable[dict], region: str, seen: set[int], stats: Counter) -> Iterator[list]:
    """Rows of one region's file as output rows, a house number on a street in a postcode once."""
    for r in rows:
        stats[f"{region} rows"] += 1
        if _v(r, "status").lower() != "current":
            stats[f"{region} not current"] += 1
            continue
        out = list(rows_for(r, region))
        if not out:
            stats[f"{region} no number, street or point"] += 1
            continue
        fresh = False
        for row in out:
            key = hash((row[0].lower(), row[1].lower(), row[3], row[6]))
            if key in seen:
                continue
            seen.add(key)
            fresh = True
            stats[f"{region} written"] += 1
            stats[f"lang {row[8]}"] += 1
            yield row
        stats[f"{region} addresses" if fresh else f"{region} boxes and repeats dropped"] += 1


def read_zip(path: Path) -> Iterator[dict]:
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            if name.lower().endswith(".csv") and not name.startswith("__MACOSX/"):
                with z.open(name) as f:
                    yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


def main(refresh: bool = False) -> None:
    dest = cache_dir() / "be/best-addresses.csv"
    tmp = dest.with_suffix(".partial.csv")
    seen: set[int] = set()
    stats: Counter = Counter()
    with open(tmp, "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out)
        w.writerow(HEADER)
        for region, src in SOURCES.items():
            w.writerows(convert(read_zip(fetch(src, refresh=refresh, timeout=1800)), region, seen, stats))
            print(region, {k.split(" ", 1)[1]: f"{v:,}" for k, v in stats.items() if k.startswith(region + " ")}, flush=True)
    tmp.replace(dest)
    print({k: f"{v:,}" for k, v in stats.items() if k.startswith("lang ")})
    print(f"{dest}: {sum(v for k, v in stats.items() if k.endswith(' written')):,} rows, {dest.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main(refresh="--refresh" in sys.argv[1:])
