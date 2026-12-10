"""Brazil's address points from IBGE's national address list (CNEFE, "Cadastro Nacional de Endereços
para Fins Estatísticos", Censo 2022), as one CSV the pipeline reads with ``AddressPoints(schema="csv")``
(2026-12-10).

CNEFE is every address the 2022 census visited: about 107 million rows (one per dwelling or
establishment: a block of flats has a row per flat), each with its census sector, its postcode (CEP,
eight digits), the street in three columns (kind "RUA", title "DOUTOR", name "AUGUSTA"), the number
("0" with the modifier "SN" for none), and coordinates. IBGE serves one zip per state (27, 4.8 GB in
all). Its text is in capitals **without accents** ("SAO JOAO"), and there is no town name, only the
municipality's code.

This streams the 27 files once and writes ``br/cnefe-addresses.csv.gz``: the street in title case with
the small words small ("Rua Doutor Joao de Barros": the index shows OpenStreetMap's spelling, with its
accents, wherever OSM has the street, since ``find.py`` groups Portuguese street names without accents,
articles and titles), the municipality's own name from IBGE's sector table ("São Paulo"), the CEP
written "01310-100", only rows with a door number and coordinates of level 1 to 4 (the door, a flat
moved off it, estimated on the street, or the block face; not the locality or the sector), **one row
per number per street per municipality**. Run from pipeline/ (on the builder: the files are large):

    uv run python scripts/make_br_addresses_csv.py      # -> cache/br/cnefe-addresses.csv.gz

Columns: ``street``, ``number``, ``city`` (the municipality), ``postcode`` ("01310-100"), ``lon``,
``lat``, ``bairro`` (CNEFE's locality: the bairro in a city), ``mun`` (IBGE's seven-digit code: what
the region holds out by).

Brasília's addresses are not streets and numbers ("SQS 308 Bloco A", "QI 23 Lote 5"): CNEFE files
them as names with no number, so they are left out here; their CEPs still give a point each.
"""

from __future__ import annotations

import csv
import gzip
import io
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, ".")
from hah.sources import Source, cache_dir, fetch  # noqa: E402

CNEFE = "https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF"
LICENCE = "IBGE open data: free use, citing the source (\"Fonte: IBGE\")"
ADDRESSES = "br/cnefe-addresses.csv.gz"
BASIC = Source(
    key="br/censo2022/basico_BR.zip",
    url="https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/"
        "Agregados_por_setores_basico_BR_20260520.zip",
    licence=LICENCE,
    attribution="Fonte: IBGE, Censo Demográfico 2022, Agregados por Setores Censitários: básico",
)
#: the states' files, by IBGE code and abbreviation
STATES = [
    ("11", "RO"), ("12", "AC"), ("13", "AM"), ("14", "RR"), ("15", "PA"), ("16", "AP"), ("17", "TO"), ("21", "MA"),
    ("22", "PI"), ("23", "CE"), ("24", "RN"), ("25", "PB"), ("26", "PE"), ("27", "AL"), ("28", "SE"), ("29", "BA"),
    ("31", "MG"), ("32", "ES"), ("33", "RJ"), ("35", "SP"), ("41", "PR"), ("42", "SC"), ("43", "RS"), ("50", "MS"),
    ("51", "MT"), ("52", "GO"), ("53", "DF"),
]
COLUMNS = ["street", "number", "city", "postcode", "lon", "lat", "bairro", "mun"]
#: geocoding levels kept: 1 the door, 2 a flat moved off it, 3 estimated on the street, 4 the block face
LEVELS = frozenset({"1", "2", "3", "4"})


def cnefe(code: str, uf: str) -> Source:
    return Source(key=f"br/cnefe/{code}_{uf}.zip", url=f"{CNEFE}/{code}_{uf}.zip", licence=LICENCE,
                  attribution="Fonte: IBGE, Cadastro Nacional de Endereços para Fins Estatísticos, Censo 2022")


#: kinds of street CNEFE spells in a way people don't, or that aren't streets
KINDS = {"EDF": "", "AV": "Avenida", "R": "Rua", "TV": "Travessa", "AL": "Alameda", "PC": "Praça", "PCA": "Praça",
         "ESTR": "Estrada", "ROD": "Rodovia"}
#: words written small inside a name
SMALL = frozenset({"de", "da", "do", "das", "dos", "e", "a", "o", "as", "os", "em", "na", "no", "nas", "nos", "d'"})
ROMAN = re.compile(r"^(?=[IVXLC])(X{0,3})(IX|IV|V?I{0,3})$")
#: a name CNEFE gives where the street has none
NO_NAME = re.compile(r"^(?:SEM NOME|SEM DENOMINACAO|NAO IDENTIFICAD[OA]|PROJETAD[OA])$")


def _word(w: str, first: bool) -> str:
    if ROMAN.match(w) and len(w) > 1:
        return w
    low = w.lower()
    if low in SMALL and not first:
        return low
    if low.startswith("d'") and len(low) > 2:
        return "d'" + "-".join(p.capitalize() for p in low[2:].split("-"))
    return "-".join(p.capitalize() for p in low.split("-"))


def title_pt(text: str) -> str:
    """ "JOAO DE BARROS" -> "Joao de Barros"; "XV DE NOVEMBRO" -> "XV de Novembro"."""
    return " ".join(_word(w, i == 0) for i, w in enumerate(text.split()))


def street_name(kind: str, title: str, name: str) -> str:
    """ "RUA" "DOUTOR" "JOAO DE BARROS" -> "Rua Doutor Joao de Barros"; "AVENIDA" "" "PAULISTA" ->
    "Avenida Paulista"; "" for a street without a name."""
    kind, title, name = kind.strip().upper(), title.strip().upper(), " ".join(name.split()).upper()
    if not name or NO_NAME.match(name):
        return ""
    kind = KINDS.get(kind, kind)
    words = " ".join(w for w in (kind, title, name) if w)
    return title_pt(words)


def number_of(number: str, modifier: str) -> str:
    """The door number: "123", "123A"; "" for none ("0", "SN")."""
    n = number.strip().lstrip("0")
    if not n or not n.isdigit():
        return ""
    m = modifier.strip().upper()
    return n + m if len(m) == 1 and m.isalpha() else n


def postcode(cep: str) -> str:
    c = cep.strip()
    return f"{c[:5]}-{c[5:]}" if len(c) == 8 and c.isdigit() else ""


def municipalities(basic: Path) -> dict[str, str]:
    """``{CD_MUN: NM_MUN}`` from IBGE's basic sector table (names with their accents)."""
    out: dict[str, str] = {}
    with zipfile.ZipFile(basic) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(member) as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="latin-1", newline=""), delimiter=";"):
                out.setdefault(r["CD_MUN"].strip(), r["NM_MUN"].strip())
    return out


def convert(rows, out, names: dict[str, str], stats: Counter) -> None:
    """Write one state's kept rows (dicts of CNEFE's columns) to the csv writer ``out``."""
    seen: set[tuple[str, str, str]] = set()
    for r in rows:
        stats["rows"] += 1
        if r.get("NV_GEO_COORD", "").strip() not in LEVELS:
            stats["coarse point"] += 1
            continue
        number = number_of(r.get("NUM_ENDERECO", ""), r.get("DSC_MODIFICADOR", ""))
        street = street_name(r.get("NOM_TIPO_SEGLOGR", ""), r.get("NOM_TITULO_SEGLOGR", ""), r.get("NOM_SEGLOGR", ""))
        if not number or not street:
            stats["no number or street"] += 1
            continue
        try:
            lon, lat = float(r["LONGITUDE"].replace(",", ".")), float(r["LATITUDE"].replace(",", "."))
        except (KeyError, ValueError):
            stats["no coordinates"] += 1
            continue
        mun = r.get("COD_MUNICIPIO", "").strip()
        key = (street, number, mun)
        if key in seen:
            stats["more at a door"] += 1
            continue
        seen.add(key)
        stats[f"kind:{r.get('NOM_TIPO_SEGLOGR', '').strip()}"] += 1
        stats["written"] += 1
        out.writerow([street, number, names.get(mun, ""), postcode(r.get("CEP", "")), f"{lon:.6f}", f"{lat:.6f}",
                      title_pt(r.get("DSC_LOCALIDADE", "")), mun])


def main() -> None:
    names = municipalities(fetch(BASIC))
    dest = cache_dir() / ADDRESSES
    stats: Counter = Counter()
    tmp = dest.with_name(dest.name + ".partial")
    with gzip.open(tmp, "wt", encoding="utf-8", newline="", compresslevel=6) as g:
        out = csv.writer(g)
        out.writerow(COLUMNS)
        for code, uf in STATES:
            src = fetch(cnefe(code, uf), timeout=3600)
            before = stats["written"]
            with zipfile.ZipFile(src) as z:
                member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
                with z.open(member) as f:
                    convert(csv.DictReader(io.TextIOWrapper(f, encoding="latin-1", newline=""), delimiter=";"), out, names, stats)
            print(f"{uf}: {stats['written'] - before:,} doors", flush=True)
    tmp.replace(dest)
    for k in ("rows", "coarse point", "no number or street", "no coordinates", "more at a door", "written"):
        print(f"{k}: {stats[k]:,}")
    kinds = sorted(((n, k[5:]) for k, n in stats.items() if k.startswith("kind:")), reverse=True)
    print("kinds of street (doors): " + ", ".join(f"{k} {n:,}" for n, k in kinds[:40]))
    print(f"wrote {dest} ({Path(dest).stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
