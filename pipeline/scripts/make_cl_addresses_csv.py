"""Chile's address points from INE's census address frame, as OpenAddresses serves it, made into one
CSV the pipeline reads with ``AddressPoints(schema="csv")`` (2026-12-10).

The research (2026-12-08) found no open register; OpenAddresses has one: ``cl/countrywide``, the
Instituto Nacional de Estadísticas' geocoded addresses (preserved by digital-guard, ``preserv-CL``
package ``_pk0004.02``; "Chile government transparency law", attribution to INE, no share-alike),
4,219,988 rows, each with a door number (``SN`` for none), the street, the commune (``city``) and
the region. Its output is served without a login (job 942462, 2026-10-23, 116 MB).

The street is mostly in capitals, mostly without its kind ("LOS NOTROS", "PROVIDENCIA"; sometimes
"PASAJE 1", "PJE. AUCAMAN SUR", "AV. ..."), often without accents ("VOLCAN", "RIO COCHAMO"). This
streams the file once and writes ``cl/ine-addresses.csv.gz``: names in title case with the small
words small, the abbreviated kinds spelled out ("Pje." -> "Pasaje", "Av."/"Avda." -> "Avenida"),
streets INE couldn't name ("SIN NOMBRE") and bare numbers ("6": Calle 6 or Pasaje 6, it doesn't
say) left out, door numbers as people write them ("0623" is "623"; "1234 B" is "1234B"), one row per
number per street per commune. Run from pipeline/ (on the builder):

    uv run python scripts/make_cl_addresses_csv.py      # -> cache/cl/ine-addresses.csv.gz

Columns: ``street``, ``number``, ``city`` (the commune, as Chileans write it after the street:
"Providencia", "Puerto Montt"), ``lon``, ``lat``, ``comuna`` (upper case, what the region holds
out by).
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hah.sources import Source, cache_dir, fetch  # noqa: E402
from scripts.make_mx_addresses_csv import title_es  # noqa: E402

OA_CL = Source(
    key="cl/oa-cl-countrywide.geojson.gz",
    # OpenAddresses' output of cl/countrywide (job 942462; the job link redirects to its store, no login)
    url="https://v2.openaddresses.io/batch-prod/job/942462/source.geojson.gz",
    licence="Chile government transparency law (attribution: Instituto Nacional de Estadísticas)",
    attribution="Instituto Nacional de Estadísticas, census addresses (via digital-guard and OpenAddresses)",
)
ADDRESSES = "cl/ine-addresses.csv.gz"
COLUMNS = ["street", "number", "city", "lon", "lat", "comuna"]
#: continental Chile with Chiloé and the southern islands (the region's box, a little wider)
BOX = (-76.5, -56.5, -65.5, -17.0)

#: an abbreviated kind of street at the start -> spelled out
KINDS = {"PJE": "PASAJE", "PSJE": "PASAJE", "PJ": "PASAJE", "PSJ": "PASAJE", "AV": "AVENIDA", "AVDA": "AVENIDA",
         "AVD": "AVENIDA", "CLL": "CALLE", "CAM": "CAMINO", "CNO": "CAMINO", "CARR": "CARRETERA"}
_KIND = re.compile(r"^(" + "|".join(sorted(KINDS, key=len, reverse=True)) + r")\b\.?\s*")
NO_NAME = re.compile(r"\b(?:SIN NOMBRE|S/N|SIN INFORMACION|SIN INFORMACIÓN|NN)\b")
#: "12", "12A", "1203B"; "0623" is "623"; "999-A" and "999 A" become "999A"
_NUMBER = re.compile(r"^(\d{1,5})(?:[\s-]?([A-Z]))?$")


def street_name(street: str) -> str:
    """The street as people write it, or "" for one INE couldn't name."""
    s = re.sub(r"\s+", " ", (street or "").replace(".", ". ")).strip().upper()
    s = re.sub(r"\s+", " ", s)
    if not s or NO_NAME.search(s) or s in ("SIN", "S N"):
        return ""
    s = _KIND.sub(lambda m: KINDS[m.group(1)] + " ", s).strip()
    if not any(ch.isalpha() for ch in s):
        return ""  # a bare number ("6"): Calle 6 or Pasaje 6, INE doesn't say
    if s in set(KINDS.values()):
        return ""  # a kind of street alone ("PASAJE")
    name = title_es(s)
    return re.sub(r"\b([OD])'(\w)", lambda m: f"{m.group(1)}'{m.group(2).upper()}", name)  # O'Higgins, D'Agostini


def number_of(text: str) -> str:
    """The door number: "20", "1A", "230B"; "" for none ("SN", "S/N", "0", "12-14 DEPTO 3")."""
    m = _NUMBER.match((text or "").strip().upper())
    if not m or m.group(1).lstrip("0") == "":
        return ""
    return m.group(1).lstrip("0") + (m.group(2) or "")


def commune(text: str) -> str:
    from hah.zones.cl import commune_name

    return commune_name(text or "")


def convert(lines, out, stats: Counter) -> None:
    """Write the kept features of the GeoJSON ``lines`` to the csv writer ``out``."""
    seen: set[tuple[str, str, str]] = set()
    for line in lines:
        stats["rows"] += 1
        try:
            f = json.loads(line)
        except ValueError:
            stats["unreadable"] += 1
            continue
        p = f.get("properties") or {}
        number = number_of(p.get("number") or "")
        if not number:
            stats["no number"] += 1
            continue
        name = street_name(p.get("street") or "")
        if not name:
            stats["no street"] += 1
            continue
        try:
            lon, lat = (float(x) for x in f["geometry"]["coordinates"][:2])
        except (KeyError, TypeError, ValueError):
            stats["no coordinates"] += 1
            continue
        if not (BOX[0] <= lon <= BOX[2] and BOX[1] <= lat <= BOX[3]):
            stats["outside Chile"] += 1
            continue
        mun = re.sub(r"\s+", " ", (p.get("city") or "")).strip().upper()
        key = (name.lower(), number, mun)
        if key in seen:
            stats["more at a door"] += 1
            continue
        seen.add(key)
        stats[f"kind:{name.split()[0]}"] += 1
        stats["written"] += 1
        out.writerow([name, number, commune(mun), f"{lon:.6f}", f"{lat:.6f}", mun])


def main() -> None:
    src = fetch(OA_CL)
    dest = cache_dir() / ADDRESSES
    dest.parent.mkdir(parents=True, exist_ok=True)
    stats: Counter = Counter()
    tmp = dest.with_name(dest.name + ".partial")
    with gzip.open(src, "rt", encoding="utf-8") as lines, gzip.open(tmp, "wt", encoding="utf-8", newline="", compresslevel=6) as g:
        out = csv.writer(g)
        out.writerow(COLUMNS)
        convert(lines, out, stats)
    tmp.replace(dest)
    for k in ("rows", "no number", "no street", "no coordinates", "outside Chile", "more at a door", "written"):
        print(f"{k}: {stats[k]:,}")
    kinds = sorted(((n, k[5:]) for k, n in stats.items() if k.startswith("kind:")), reverse=True)
    print("first words of streets (doors): " + ", ".join(f"{k} {n:,}" for n, k in kinds[:40]))
    print(f"wrote {dest} ({Path(dest).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
