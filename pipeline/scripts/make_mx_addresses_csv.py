"""Mexico's address points from INEGI's address data, as OpenAddresses serves it, made into one CSV
the pipeline reads with ``AddressPoints(schema="csv")`` (2026-12-09).

The research (2026-12-08) found no open national register. OpenAddresses has one: ``mx/countrywide``,
INEGI's geographic addresses (preserved by digital-guard, ``preserv-MX`` package ``_pk0002.01``;
INEGI's "Términos de libre uso", attribution required, no share-alike), 31,236,822 rows, every one
with a five-digit postcode, the municipality (``city``), the state (``region``) and the colonia
(``district``). About 14.4 million carry a door number; the rest are "SN" (sin número). Its output
is served without a login (job 793708, 2026-03-20, 849 MB).

The street is written in capitals, with its kind first ("AVENIDA INDEPENDENCIA", "CALLE 3 DE
MAYO", "PRIVADA DEL GAROBOCHE"). This streams the file once and writes ``mx/inegi-addresses.csv.gz``:
names in title case with the small words small ("Calle 3 de Mayo"), streets INEGI couldn't name
("CALLE NINGUNO", "OTRO SIN REFERENCIA", "RASGO MONTE": a feature, not a street) left out, door
numbers as people write them ("230A"; "999-A" is "999A"), one row per number per street per
municipality. Run from pipeline/ (on the builder: the file is large):

    uv run python scripts/make_mx_addresses_csv.py      # -> cache/mx/inegi-addresses.csv.gz

Columns: ``street``, ``number``, ``city`` (the municipality; in Mexico City the city, not the alcaldía),
``postcode`` ("06700"), ``lon``, ``lat``, ``colonia``, ``mun`` ("Ciudad de México/Cuauhtémoc": what the
region holds out by).
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir, fetch  # noqa: E402

OA_MX = Source(
    key="mx/oa-mx-countrywide.geojson.gz",
    # OpenAddresses' output of mx/countrywide (job 793708; the job link redirects to its store, no login)
    url="https://v2.openaddresses.io/batch-prod/job/793708/source.geojson.gz",
    licence="INEGI Términos de libre uso (attribution: INEGI)",
    attribution="INEGI, geographic addresses (via digital-guard and OpenAddresses)",
)
ADDRESSES = "mx/inegi-addresses.csv.gz"
CDMX = "Ciudad de México"
COLUMNS = ["street", "number", "city", "postcode", "lon", "lat", "colonia", "mun"]

#: words written small inside a name
SMALL = frozenset({"de", "del", "la", "las", "los", "el", "y", "e", "a", "al", "en", "o", "u", "con", "sin", "por", "para"})
ROMAN = re.compile(r"^(?=[IVXLC])(X{0,3})(IX|IV|V?I{0,3})$")
#: the street's first word for a feature INEGI names that isn't a street ("RASGO MONTE"), or none
NOT_A_STREET = frozenset({"RASGO", "OTRO", "SIN", "NINGUNO", "ND"})
NO_NAME = re.compile(r"\b(?:NINGUNO|SIN REFERENCIA|SIN NOMBRE|NO DISPONIBLE)\b")
#: "12", "12A", "1203B"; "999-A" and "999 A" become "999A"
_NUMBER = re.compile(r"^(\d{1,5})(?:[\s-]?([A-Z]))?$")
#: a colonia INEGI doesn't know
NO_COLONIA = frozenset({"NINGUNO", "ND", "SIN REFERENCIA", ""})


def _word(w: str, first: bool) -> str:
    if ROMAN.match(w) and len(w) > 1:
        return w  # "PIO XII"
    low = w.lower()
    if low in SMALL and not first:
        return low
    if re.fullmatch(r"\d+[a-z]?(?:a|o|er|ro|do|vo|no|mo|to)?\.?", low):
        return low  # "2a.", "1er"
    return "-".join(p[:1].upper() + p[1:] for p in low.split("-"))


def title_es(text: str) -> str:
    """"CALLE 3 DE MAYO" -> "Calle 3 de Mayo"; "AVENIDA ABELARDO L. RODRÍGUEZ" -> "Avenida Abelardo L. Rodríguez"."""
    return " ".join(_word(w, i == 0) for i, w in enumerate(text.split()))


#: INEGI spells out the day in a street named after a date ("CALLE VEINTISIETE DE OCTUBRE"); people,
#: signs and OpenStreetMap write it in figures ("Calle 27 de Octubre")
DAYS = {w: str(i) for i, w in enumerate(
    "_ UNO DOS TRES CUATRO CINCO SEIS SIETE OCHO NUEVE DIEZ ONCE DOCE TRECE CATORCE QUINCE DIECISÉIS DIECISIETE DIECIOCHO "
    "DIECINUEVE VEINTE VEINTIUNO VEINTIDÓS VEINTITRÉS VEINTICUATRO VEINTICINCO VEINTISÉIS VEINTISIETE VEINTIOCHO VEINTINUEVE "
    "TREINTA".split()) if i} | {"DIECISEIS": "16", "VEINTIDOS": "22", "VEINTITRES": "23", "VEINTISEIS": "26", "TREINTA Y UNO": "31"}
MONTHS = "ENERO|FEBRERO|MARZO|ABRIL|MAYO|JUNIO|JULIO|AGOSTO|SEPTIEMBRE|SETIEMBRE|OCTUBRE|NOVIEMBRE|DICIEMBRE"
_DATED = re.compile(r"\b(" + "|".join(sorted(DAYS, key=len, reverse=True)) + r") DE (" + MONTHS + r")\b")


def street_name(street: str) -> str:
    """The street as people write it, or "" for one INEGI couldn't name."""
    s = re.sub(r"\s+", " ", street or "").strip().upper()
    if not s or s.split(" ")[0] in NOT_A_STREET or NO_NAME.search(s):
        return ""
    s = _DATED.sub(lambda m: f"{DAYS[m.group(1)]} DE {m.group(2)}", s)
    words = s.split(" ")
    if len(words) < 2 and not any(ch.isdigit() for ch in s):
        return ""  # a kind of street alone ("CALLE")
    return title_es(s)


def number_of(text: str) -> str:
    """The door number: "20", "1A", "230B"; "" for none ("SN", "S/N", "5006L12", "999(99)")."""
    m = _NUMBER.match((text or "").strip().upper())
    if not m or m.group(1).lstrip("0") == "":
        return ""
    return m.group(1).lstrip("0") + (m.group(2) or "")


def colonia_name(district: str) -> str:
    d = re.sub(r"\s+", " ", district or "").strip().upper()
    return "" if d in NO_COLONIA else title_es(d)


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
        if not (-118.6 <= lon <= -86.5 and 14.3 <= lat <= 32.8):
            stats["outside Mexico"] += 1
            continue
        mun, state = (p.get("city") or "").strip(), (p.get("region") or "").strip()
        # Mexico City's addresses are written with the city ("…, 06700 Ciudad de México, CDMX"), and
        # OpenStreetMap files its streets under it: not under the alcaldía (INEGI's municipality)
        city = CDMX if state == CDMX else mun
        key = (name, number, f"{state}/{mun}")
        if key in seen:
            stats["more at a door"] += 1
            continue
        seen.add(key)
        stats[f"kind:{name.split()[0]}"] += 1
        code = (p.get("postcode") or "").strip()
        stats["written"] += 1
        out.writerow([name, number, city, code if re.fullmatch(r"\d{5}", code) else "", f"{lon:.6f}", f"{lat:.6f}",
                      colonia_name(p.get("district") or ""), f"{state}/{mun}"])


def main() -> None:
    src = fetch(OA_MX)
    dest = cache_dir() / ADDRESSES
    stats: Counter = Counter()
    tmp = dest.with_name(dest.name + ".partial")
    with gzip.open(src, "rt", encoding="utf-8") as lines, gzip.open(tmp, "wt", encoding="utf-8", newline="", compresslevel=6) as g:
        out = csv.writer(g)
        out.writerow(COLUMNS)
        convert(lines, out, stats)
    tmp.replace(dest)
    for k in ("rows", "no number", "no street", "no coordinates", "outside Mexico", "more at a door", "written"):
        print(f"{k}: {stats[k]:,}")
    kinds = sorted(((n, k[5:]) for k, n in stats.items() if k.startswith("kind:")), reverse=True)
    print("kinds of street (doors): " + ", ".join(f"{k} {n:,}" for n, k in kinds[:40]))
    print(f"wrote {dest} ({Path(dest).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
