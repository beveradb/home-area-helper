"""Portugal's address points from INE's address dataset (Instituto Nacional de Estatística, INSPIRE
"Addresses"; CC BY 4.0, credit INE), as one CSV the pipeline reads with
``AddressPoints(schema="csv")`` (2026-12-09).

INE publishes the addresses of its building register (the BGE, the census's frame of buildings and
dwellings) through its INSPIRE download service (inspire.ine.pt/AD/atom/downloadservice.html, which
was down for maintenance on 2026-12-09). OpenAddresses gathers the same file (``pt/countrywide``,
dated 2026-02-23) and serves its output without a login, as GeoJSON lines: 5,911,139 rows (mainland
5,669,971, Madeira 130,271, the Azores 110,897), 4,413,018 of them with a door number. A row is a
dwelling: a block of flats has one row per flat (``unit`` "2 ESQ"), all at the building's point.

The street is written as the postal service shortens it, in capitals, often without its article:
"R FLORES" is "Rua das Flores", "AV VISC DE VALMOR" "Avenida Visconde de Valmor", "R S PEDRO" "Rua
São Pedro". So this streams the file once and writes ``pt/ine-addresses.csv.gz``: the kind of
street and the common titles spelled out (``street_name``), names in title case with the small
words small ("Rua Fonte de São Martinho"), **one row per number per street per locality** (the
index holds a point per door), mainland only. The article the register leaves out stays out: where
OpenStreetMap has the street, the index groups the two (``find.py`` keys Portuguese streets without
their articles and titles) and shows OpenStreetMap's spelling. Run from pipeline/:

    uv run python scripts/make_pt_addresses_csv.py      # -> cache/pt/ine-addresses.csv.gz

Columns: ``street``, ``number``, ``city`` (the postal locality, title case, without the postal
service's three-letter municipality code: "FORNOS VFR" is "Fornos"), ``postcode``
("1000-289"), ``lon``, ``lat`` (WGS84), ``cp4`` (the postcode's first four digits: what the region
holds out by).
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

INE_ADDRESSES = Source(
    key="pt/oa-pt-countrywide.geojson.gz",
    # OpenAddresses' output of pt/countrywide (job 946702; the API's job link redirects here, no login)
    url="https://v2.openaddresses.io/batch-prod/job/946702/source.geojson.gz",
    licence="CC BY 4.0 (Instituto Nacional de Estatística, I.P.)",
    attribution="INE, addresses of the building register (INSPIRE Addresses), via OpenAddresses",
)
ADDRESSES = "pt/ine-addresses.csv.gz"
#: the mainland's rows (``id`` "pt.ine.add.PTCONT.…"); MAD is Madeira, AC25/AC26 the Azores
MAINLAND = "PTCONT"

#: kinds of street as the register shortens them (the first word) -> as people write them
TYPES = {
    "R": "Rua", "AV": "Avenida", "TV": "Travessa", "PCT": "Praceta", "ESTR": "Estrada", "LG": "Largo",
    "URB": "Urbanização", "BR": "Bairro", "CAM": "Caminho", "SIT": "Sítio", "PC": "Praça", "EN": "Estrada Nacional",
    "BC": "Beco", "QTA": "Quinta", "MTE": "Monte", "CC": "Calçada", "AL": "Alameda", "CSL": "Casal", "VR": "Vereda",
    "CAN": "Canada", "EM": "Estrada Municipal", "AZ": "Azinhaga", "ER": "Estrada Regional", "ALDT": "Aldeamento",
    "IMP": "Impasse", "VLA": "Vila", "LAD": "Ladeira", "PTO": "Pátio", "RAMP": "Rampa", "CPO": "Campo", "VL": "Viela",
    "ESCNH": "Escadinhas", "ZN": "Zona", "HRD": "Herdade", "CM": "Caminho Municipal", "ROT": "Rotunda", "PQ": "Parque",
    "ESC": "Escadas", "LEV": "Levada", "QLHA": "Quelha", "LOTEAM": "Loteamento", "TERR": "Terreiro", "FTE": "Fonte",
    "CX": "Caixa", "PTE": "Ponte", "CRC": "Circular", "CRZT": "Cruzamento", "VAR": "Variante", "RAM": "Ramal",
    "CCNH": "Calçadinha", "ARRM": "Arruamento", "GAV": "Galeria", "ENC": "Encosta", "JD": "Jardim", "CAIS": "Cais",
    "PARQ": "Parque", "PRCT": "Praceta", "TRV": "Travessa", "ESTRADA": "Estrada", "RUA": "Rua", "AVENIDA": "Avenida",
}
#: titles inside a name, as the register shortens them -> spelled out (OpenStreetMap's Portuguese
#: names write them in full). "D" (Dom or Dona) can't be told apart and stays "D.".
TITLES = {
    "DR": "Doutor", "DRA": "Doutora", "S": "São", "STO": "Santo", "STA": "Santa", "PROF": "Professor", "ENG": "Engenheiro",
    "GEN": "General", "SRA": "Senhora", "NSA": "Nossa", "N": "Nossa", "INF": "Infante", "CAP": "Capitão", "FR": "Frei",
    "ALM": "Almirante", "CMDT": "Comandante", "TEN": "Tenente", "COR": "Coronel", "CONS": "Conselheiro",
    "VISC": "Visconde", "MQ": "Marquês", "DQ": "Duque", "PE": "Padre", "SR": "Senhor", "PRES": "Presidente",
    "MAJ": "Major", "SARG": "Sargento", "CONDE": "Conde", "D": "D.", "BRIG": "Brigadeiro", "CEL": "Coronel",
    "CMTE": "Comandante", "ENGO": "Engenheiro", "AV": "Avenida",
}
#: "S" is São before a man's name and Santa before a woman's ("R S PEDRO", "R S MARIA"): a name ending
#: in "a" is a woman's, with these exceptions either way
SANTA_ALSO = frozenset({"CRUZ", "ISABEL", "LUZ", "BEATRIZ", "INÊS", "INES", "MARGARIDA", "IRIA"})
SAO_ALSO = frozenset({"TOMA", "BENTA"})
#: words written small inside a name
SMALL = frozenset({"de", "da", "do", "das", "dos", "e", "a", "o", "as", "os", "em", "na", "no", "nas", "nos", "d'"})
ROMAN = re.compile(r"^(?=[IVXLC])(X{0,3})(IX|IV|V?I{0,3})$")


def _word(w: str, first: bool) -> str:
    if ROMAN.match(w) and len(w) > 1:
        return w  # "D LUIS I" keeps "I" only when not alone: a lone "I" is rare; "JOÃO XXI"
    low = w.lower()
    if low in SMALL and not first:
        return low
    if low.startswith("d'") and len(low) > 2:  # "D'EL-REI" -> "d'El-Rei"
        return "d'" + "-".join(p.capitalize() for p in low[2:].split("-"))
    return "-".join(p.capitalize() for p in low.split("-"))


def title_pt(text: str) -> str:
    """ "VILA NOVA DE GAIA" -> "Vila Nova de Gaia"; "SÃO JOÃO DA TALHA" -> "São João da Talha"."""
    return " ".join(_word(w, i == 0) for i, w in enumerate(text.split()))


#: the postal service tells localities of one name apart by their municipality's three-letter code
#: ("FORNOS VFR", "VEIROS ETZ", "RORIZ BCL"), which nobody writes: dropped, unless it is a word
REAL_WORDS = frozenset({"FOZ", "SAL", "REI", "SOR", "VER", "SUL", "SOL", "MAR", "AVE", "LUZ", "PAZ", "RIO", "MAU", "BOM", "SÉ",
                        "CAL", "LIS", "MEL", "OLA", "UVA", "ALI"})


def city_name(city: str) -> str:
    """ "FORNOS VFR" -> "Fornos", "FIGUEIRA DA FOZ" -> "Figueira da Foz", "LISBOA" -> "Lisboa"."""
    words = city.split()
    if len(words) > 1 and len(words[-1]) == 3 and words[-1].isascii() and words[-1].isalpha() and words[-1].upper() not in REAL_WORDS:
        words = words[:-1]
    return title_pt(" ".join(words))


def street_name(street: str) -> str:
    """The street as people write it: "R FLORES" -> "Rua Flores", "AV VISC DE VALMOR" -> "Avenida
    Visconde de Valmor", "R S PEDRO" -> "Rua São Pedro", "BR S JOÃO DO DESERTO" -> "Bairro São João do
    Deserto", "EN 228" -> "Estrada Nacional 228", "R D ANTÓNIO CASTRO MEIRELES" -> "Rua D. António Castro
    Meireles". Accents the register leaves out stay out."""
    words = street.split()
    if not words:
        return ""
    out: list[str] = []
    rest = words
    if len(words) > 1 and words[0].upper() in TYPES:
        out.append(TYPES[words[0].upper()])
        rest = words[1:]
    for i, w in enumerate(rest):
        up = w.upper()
        # a title before a name ("DR MÁRIO"), never the last word ("R S" is the street called S)
        if up == "S" and i < len(rest) - 1:
            nxt = rest[i + 1].upper()
            out.append("Santa" if (nxt.endswith("A") and nxt not in SAO_ALSO) or nxt in SANTA_ALSO else "São")
        elif up in TITLES and i < len(rest) - 1:
            out.append(TITLES[up])
        else:
            out.append(_word(w, not out))
    return " ".join(out)


def number_of(text: str) -> str:
    """The door number: "20", "1A", "2C"; "" for none ("", "SN", "S/N")."""
    t = text.strip().upper().replace(" ", "")
    if not t or not t[0].isdigit():
        return ""
    return t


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
        if (p.get("id") or "").split(".")[3:4] != [MAINLAND]:
            stats["islands"] += 1
            continue
        number, street = number_of(p.get("number") or ""), (p.get("street") or "").strip()
        if not number or not street:
            stats["no number or street"] += 1
            continue
        try:
            lon, lat = (float(x) for x in f["geometry"]["coordinates"][:2])
        except (KeyError, TypeError, ValueError):
            stats["no coordinates"] += 1
            continue
        city = (p.get("city") or "").strip()
        name = street_name(street)
        key = (name, number, city)
        if key in seen:
            stats["more dwellings at a door"] += 1
            continue
        seen.add(key)
        stats[f"kind:{street.split()[0]}"] += 1
        code = (p.get("postcode") or "").strip()
        stats["written"] += 1
        out.writerow([name, number, city_name(city), code, f"{lon:.6f}", f"{lat:.6f}", code[:4] if code[:4].isdigit() else ""])


def main() -> None:
    src = fetch(INE_ADDRESSES)
    dest = cache_dir() / ADDRESSES
    stats: Counter = Counter()
    tmp = dest.with_name(dest.name + ".partial")
    with gzip.open(src, "rt", encoding="utf-8") as lines, gzip.open(tmp, "wt", encoding="utf-8", newline="", compresslevel=6) as g:
        out = csv.writer(g)
        out.writerow(["street", "number", "city", "postcode", "lon", "lat", "cp4"])
        convert(lines, out, stats)
    tmp.replace(dest)
    for k in ("rows", "islands", "no number or street", "no coordinates", "more dwellings at a door", "written"):
        print(f"{k}: {stats[k]:,}")
    kinds = sorted(((n, k[5:]) for k, n in stats.items() if k.startswith("kind:")), reverse=True)
    print("kinds of street (doors): " + ", ".join(f"{k} {n:,}" for n, k in kinds[:40]))
    print(f"wrote {dest} ({Path(dest).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
