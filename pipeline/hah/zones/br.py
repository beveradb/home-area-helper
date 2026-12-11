"""Brazil's neighbourhood measure: homearea.info's own hardship index from IBGE's 2022 census, per
census sector, small sectors merged with their neighbours (2026-12-10).

**Why our own.** No current small-area index is published. IPEA's Índice de Vulnerabilidade
Social and Atlas Brasil's IDHM are from the 2010 census, for about twenty metro areas only, and
CIDACS's Índice Brasileiro de Privação (IBP) is from 2010 too (checked 2026-12-10). So, under
Andrew's rule (use a published index where one exists, else clean census measures), this is ours,
made the way ``acs.py`` and ``es.py`` make theirs (``index.combine``): never call it IBGE's.

**Sources**, all IBGE, Censo Demográfico 2022, "Agregados por Setores Censitários" (national CSVs,
semicolon-separated, Latin-1; cells of one or two are suppressed as ``X``):

- *Rendimento do Responsável*: ``V06001`` households heads, ``V06004`` the mean monthly income of
  heads with an income (R$).
- *Alfabetização*: ``V00900`` / ``V00901`` people aged 15 or over who can / cannot read and write.
- *Características do domicílio, parte 2* (occupied permanent private homes): mains water
  (``V00111``), where the toilet drains (``V00309``…``V00316``: the public sewer or a septic
  tank joined to it, or not), how rubbish goes (``V00397``…``V00402``: collected, or burnt,
  buried, dumped), and a bathroom of the home's own (``V00494`` / ``V00495``).
- Boundaries and populations: IBGE's sector mesh with attributes (``malha_com_atributos``), one
  GeoPackage per state, SIRGAS 2000 (EPSG:4674, read as WGS84).

**The index** (decisions by the session, for the owner to check). Three parts, each
standardised across the country and averaged with equal weights (higher is less hardship):
income (the log of the heads' mean income), literacy (the share of people of 15 or over who can't
read and write), and basic services (itself the mean of four standardised shares of homes: without
mains water, without a sewer, without rubbish collection, without a bathroom of their own). Two
of the three are needed. Zones are ranked into tenths **within their state**, 10 the least
hardship (session's decision: ranked across the whole country, nearly all of central São Paulo
was in the top tenth and the filter told its districts apart no better than "in the South-East";
Canada ranks within each province for the same reason). The parts are standardised across the
country first.
Beside it, three indicators of one part each: income, education (literacy) and housing (services).

**Merged sectors.** A sector holds a median 414 people (the app's other regions: 1,000 to 3,000),
too few for a steady figure and 468,000 of them. Sectors are merged with their neighbours until
each group holds at least ``MIN_PEOPLE`` people, the smallest first, each joining its touching
neighbour group with the fewest people, only within one municipality, and never a sector of a
favela or urban community (IBGE's ``CD_FCU``) with one outside it, nor town with countryside:
the line between a favela and the streets beside it is what the measure is for. Figures of a
group are summed from its sectors' counts (income: the mean weighted by heads of household). A
sector with no people is left out (parks, industry), as is a group with too few figures.

**Protected characteristics.** None is an ingredient. Not read at all: the colour or race,
indigenous and quilombola tables, kinship (family status), demography (age), and every variable
split by the head's colour, race or sex. Borderline, kept: literacy is lower among the old, so the
literacy part leans a little against places with many old people.

Licence: IBGE's data may be used freely with the source cited ("Fonte: IBGE, Censo Demográfico
2022"); the terms page itself was not read.
"""

from __future__ import annotations

import csv
import io
import json
import math
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .index import (
    HARDSHIP_LEVELS,
    Indicator,
    combine,
    deciles,
    geojson_features,
    index_meta,
    write_zones,
    zone_data,
)

NATION = "br"
CODE_KEY = "CD_SETOR"
NAME_KEY = "name"
#: the fewest people a zone holds, sectors merged until they do (a median sector holds 414)
MIN_PEOPLE = 1000
#: the fewest people, or homes, a share is worked out over
MIN_BASE = 30

CENSUS = "https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022"
SECTORS_CSV = f"{CENSUS}/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv"
IBGE_LICENCE = "IBGE open data: free use, citing the source (\"Fonte: IBGE\")"
IBGE_PAGE = "https://www.ibge.gov.br/estatisticas/sociais/trabalho/22827-censo-demografico-2022.html"
IBGE_ATTRIBUTION = "Fonte: IBGE, Censo Demográfico 2022, Agregados por Setores Censitários"

INCOME = Source(
    key="br/censo2022/renda_responsavel_BR.zip",
    url=f"{CENSUS}/Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/Agregados_por_setores_renda_responsavel_BR_20260508_csv.zip",
    licence=IBGE_LICENCE, attribution=f"{IBGE_ATTRIBUTION}: rendimento do responsável",
)
LITERACY = Source(
    key="br/censo2022/alfabetizacao_BR.zip",
    url=f"{SECTORS_CSV}/Agregados_por_setores_alfabetizacao_BR.zip",
    licence=IBGE_LICENCE, attribution=f"{IBGE_ATTRIBUTION}: alfabetização",
)
HOMES = Source(
    key="br/censo2022/caracteristicas_domicilio2_BR.zip",
    url=f"{SECTORS_CSV}/Agregados_por_setores_caracteristicas_domicilio2_BR_20250417.zip",
    licence=IBGE_LICENCE, attribution=f"{IBGE_ATTRIBUTION}: características do domicílio, parte 2",
)
#: the 27 states (and the Federal District) by IBGE code
STATES = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO", "21": "MA", "22": "PI", "23": "CE",
    "24": "RN", "25": "PB", "26": "PE", "27": "AL", "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP",
    "41": "PR", "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}


def sector_mesh(uf: str) -> Source:
    """One state's sectors with their attributes (a GeoPackage; IBGE serves it unzipped)."""
    return Source(key=f"br/setores/{uf}_setores_CD2022.gpkg",
                  url=f"{CENSUS}/Agregados_por_Setores_Censitarios/malha_com_atributos/setores/gpkg/UF/{uf}/{uf}_setores_CD2022.gpkg",
                  licence=IBGE_LICENCE, attribution="IBGE, malha de setores censitários 2022 com atributos")


#: what is read from each table: our name -> IBGE's variable
INCOME_VARS = {"heads": "V06001", "mean_income": "V06004"}
LITERACY_VARS = {"literate": "V00900", "illiterate": "V00901"}
SEWER = ("V00309", "V00310", "V00311", "V00312", "V00313", "V00314", "V00315", "V00316")
RUBBISH = ("V00397", "V00398", "V00399", "V00400", "V00401", "V00402")
HOMES_VARS = {"water": "V00111", **{f"s{i}": v for i, v in enumerate(SEWER)}, **{f"r{i}": v for i, v in enumerate(RUBBISH)},
              "bath": "V00494", "no_bath": "V00495"}

INDICATORS = [
    Indicator("overall", "Economic hardship", "homearea.info index from IBGE's Censo 2022", featured=True, chip="Hardship",
              scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              levels=tuple(HARDSHIP_LEVELS),
              help="Three things about the people and homes in an area, weighted equally: the income of the heads of "
                   "household, how many adults can't read and write, and how many homes lack mains water, a sewer, "
                   "rubbish collection or a bathroom of their own. From Brazil's 2022 census (IBGE). Areas are compared "
                   "with the rest of their state. homearea.info puts the figures together; it is not an official index."),
    Indicator("income", "Income", "Rendimento médio do responsável pelo domicílio", featured=True,
              scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              help="The average monthly income of the heads of household who have one, from Brazil's 2022 census (IBGE)."),
    Indicator("education", "Literacy", "Pessoas de 15 anos ou mais alfabetizadas", featured=True,
              scale=("Least literate", "Most literate"), ends=("Anywhere", "Only the most literate areas"),
              help="How many people aged 15 or over can read and write, from Brazil's 2022 census (IBGE)."),
    Indicator("housing", "Basic services", "Água, esgoto, coleta de lixo e banheiro nos domicílios",
              scale=("Fewest services", "Most services"), ends=("Anywhere", "Only the best-served areas"),
              help="How many homes have mains water, a sewer, rubbish collection and a bathroom of their own, from "
                   "Brazil's 2022 census (IBGE), combined by homearea.info."),
]
DECILE_NOTE = (f"Ranked among the census areas of the same state (sectors of the 2022 census, small ones merged with their "
               f"neighbours to at least {MIN_PEOPLE:,} people) on homearea.info's own index from IBGE's figures: 1 is the "
               "tenth with the most economic hardship, 10 the least. Each state is ranked on its own, as the differences "
               "between Brazil's regions would otherwise put whole cities in one tenth.")
COVERAGE_NOTE = ("Economic hardship is only measured inside Brazil. Places with no one living there (parks, industry) and "
                 "areas whose figures IBGE withholds aren't shaded.")


# ---- the tables --------------------------------------------------------------------------------
def count(text: str) -> float | None:
    """A cell: a count or figure ("2453.03", "2,8"), ``X`` for a suppressed one or two (read as 1),
    blank or "." for none."""
    t = (text or "").strip()
    if t.upper() == "X":
        return 1.0
    if not t or t == ".":
        return None
    try:
        return float(t.replace(",", "."))
    except ValueError:
        return None


def parse_table(lines: Iterable[str], wanted: dict[str, str]) -> dict[str, dict[str, float]]:
    """``{sector: {our name: value}}`` from one of IBGE's CSVs: the key column is the first
    (``CD_SETOR``, ``setor`` or ``CD_setor``, depending on the table)."""
    rows = csv.reader(lines, delimiter=";")
    head = [h.strip() for h in next(rows)]
    upper = [h.upper() for h in head]
    idx = {name: upper.index(var.upper()) for name, var in wanted.items()}
    out: dict[str, dict[str, float]] = {}
    for row in rows:
        if not row:
            continue
        code = row[0].strip()
        rec = {}
        for name, i in idx.items():
            cell = row[i] if i < len(row) else ""
            # a withheld mean ("X") is unknown, not 1: only a withheld count is one or two
            v = None if name.startswith("mean_") and cell.strip().upper() == "X" else count(cell)
            if v is not None:
                rec[name] = v
        if code and rec:
            out[code] = rec
    return out


def read_table(src: Source, wanted: dict[str, str]) -> dict[str, dict[str, float]]:
    """A national table's columns per sector, kept as a small JSON beside the zip (read once)."""
    small = cache_dir() / src.key.replace(".zip", ".json")
    if small.exists() and small.stat().st_size > 0:
        return json.loads(small.read_text(encoding="utf-8"))
    with zipfile.ZipFile(fetch(src, timeout=1800)) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(member) as f:
            out = parse_table(io.TextIOWrapper(f, encoding="latin-1", newline=""), wanted)
    if len(out) < 400_000:
        raise RuntimeError(f"{src.key}: only {len(out)} sectors read (expected about 458,000)")
    tmp = small.with_name(small.name + ".partial")
    tmp.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    tmp.replace(small)
    return out


def counts() -> dict[str, dict[str, float]]:
    """Every count per sector, from the three tables (income as heads × mean, so it sums)."""
    out: dict[str, dict[str, float]] = {}
    for code, r in read_table(INCOME, INCOME_VARS).items():
        if "heads" in r and "mean_income" in r and r["mean_income"] > 0:
            out.setdefault(code, {}).update(heads=r["heads"], income_sum=r["heads"] * r["mean_income"])
    for table, wanted in ((LITERACY, LITERACY_VARS), (HOMES, HOMES_VARS)):
        for code, r in read_table(table, wanted).items():
            out.setdefault(code, {}).update(r)
    return out


def summed(members: Iterable[dict[str, float]]) -> dict[str, float]:
    total: dict[str, float] = {}
    for m in members:
        for k, v in m.items():
            total[k] = total.get(k, 0.0) + v
    return total


def _share(num: float, base: float) -> float | None:
    return None if base < MIN_BASE else min(1.0, max(0.0, num / base))


def measures(c: dict[str, float]) -> dict[str, float]:
    """A zone's figures from its summed counts: ``income`` (R$ a month), and the shares
    ``illiterate``, ``no_water``, ``no_sewer``, ``no_rubbish``, ``no_bath`` (each None-less: a
    figure over too small a base is left out)."""
    out: dict[str, float] = {}
    if c.get("heads", 0) >= MIN_BASE / 3 and c.get("income_sum", 0) > 0:
        out["income"] = c["income_sum"] / c["heads"]
    readers = c.get("literate", 0) + c.get("illiterate", 0)
    if (v := _share(c.get("illiterate", 0), readers)) is not None:
        out["illiterate"] = v
    homes = sum(c.get(f"s{i}", 0) for i in range(len(SEWER)))
    if homes >= MIN_BASE:
        if (v := _share(homes - c.get("water", 0), homes)) is not None:
            out["no_water"] = v
        out["no_sewer"] = 1.0 - min(1.0, (c.get("s0", 0) + c.get("s1", 0)) / homes)
    rubbish = sum(c.get(f"r{i}", 0) for i in range(len(RUBBISH)))
    if (v := _share(rubbish - c.get("r0", 0) - c.get("r1", 0), rubbish)) is not None:
        out["no_rubbish"] = v
    baths = c.get("bath", 0) + c.get("no_bath", 0)
    if (v := _share(c.get("no_bath", 0), baths)) is not None:
        out["no_bath"] = v
    return out


SERVICES = ("no_water", "no_sewer", "no_rubbish", "no_bath")


def parts(figures: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """The three parts per zone, each "higher is better" before standardising: ``income`` (log),
    ``literacy``, ``services``."""
    income = {z: math.log(f["income"]) for z, f in figures.items() if "income" in f}
    literacy = {z: 1.0 - f["illiterate"] for z, f in figures.items() if "illiterate" in f}
    services = combine([({z: f[k] for z, f in figures.items() if k in f}, False) for k in SERVICES], at_least=3)
    return {"income": income, "literacy": literacy, "services": services}


def within_states(values: dict[str, float]) -> dict[str, int]:
    """Tenths ranked among each state's own zones (a zone's code starts with its state's two digits)."""
    by: dict[str, dict[str, float]] = {}
    for code, v in values.items():
        by.setdefault(code[:2], {})[code] = v
    out: dict[str, int] = {}
    for vals in by.values():
        out.update(deciles(vals))
    return out


def ranked(figures: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Tenths per indicator, **10 the least hardship**, ranked within each state (the parts are
    standardised across the country first)."""
    p = parts(figures)
    overall = combine([(p["income"], True), (p["literacy"], True), (p["services"], True)], at_least=2)
    return {"overall": within_states(overall), "income": within_states(p["income"]), "education": within_states(p["literacy"]),
            "housing": within_states(p["services"])}


# ---- merging small sectors ---------------------------------------------------------------------
def merge_groups(sectors: list[dict], geoms: list, min_people: int = MIN_PEOPLE) -> list[list[int]]:
    """Groups of sector indices (``sectors[i]``: ``code``, ``mun``, ``kind``, ``people``), each a
    sector and the touching neighbours merged into it until it holds ``min_people``: the smallest
    first, each joining the neighbour group with the fewest people, within one municipality and
    one kind (favela, town, countryside). Sectors with no people stay alone (and are dropped later)."""
    from shapely import STRtree

    n = len(sectors)
    parent = list(range(n))
    people = [float(s["people"]) for s in sectors]
    tree = STRtree(geoms)
    nbrs: list[set[int]] = [set() for _ in range(n)]
    left, right = tree.query(geoms, predicate="intersects")
    for a, b in zip(left.tolist(), right.tolist(), strict=True):
        if a != b and sectors[a]["mun"] == sectors[b]["mun"] and sectors[a]["kind"] == sectors[b]["kind"] \
                and sectors[a]["people"] > 0 and sectors[b]["people"] > 0:
            nbrs[a].add(b)

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    import heapq

    heap = [(people[i], sectors[i]["code"], i) for i in range(n) if 0 < people[i] < min_people]
    heapq.heapify(heap)
    while heap:
        p, _, i = heapq.heappop(heap)
        if find(i) != i or people[i] != p or people[i] >= min_people:
            continue  # merged away, or grown since it was queued
        roots = {find(j) for j in nbrs[i]} - {i}
        if not roots:
            continue
        j = min(roots, key=lambda r: (people[r], sectors[r]["code"]))
        keep, gone = (i, j) if sectors[i]["code"] < sectors[j]["code"] else (j, i)
        parent[gone] = keep
        people[keep] += people[gone]
        nbrs[keep] = {find(x) for x in nbrs[keep] | nbrs[gone]} - {keep}
        nbrs[gone] = set()
        if people[keep] < min_people:
            heapq.heappush(heap, (people[keep], sectors[keep]["code"], keep))
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def sector_kind(props: dict) -> str:
    fcu = str(props.get("CD_FCU") or "").strip(" .")
    if fcu:
        return "favela"
    return "town" if str(props.get("SITUACAO") or "").strip().lower().startswith("urb") else "country"


def zone_name(props: dict) -> str:
    """ "Consolação, São Paulo": the sector's bairro (or favela, or district) and its municipality."""
    mun = str(props.get("NM_MUN") or "").strip()
    for key in ("NM_FCU", "NM_BAIRRO", "NM_SUBDIST", "NM_DIST"):
        name = str(props.get(key) or "").strip(" .")
        if name and name.lower() != mun.lower():
            return f"{name}, {mun}" if mun else name
    return mun


FIELDS = (CODE_KEY, "CD_MUN", "NM_MUN", "SITUACAO", "CD_DIST", "NM_DIST", "NM_SUBDIST", "NM_BAIRRO", "CD_FCU", "NM_FCU", "v0001")


def state_zones(uf: str, sector_counts: dict[str, dict[str, float]]) -> Iterator[tuple[dict, dict[str, float]]]:
    """One state's zones: ``(feature, summed counts)``, the feature's properties ``CD_SETOR`` (the
    group's first sector) and ``name`` (its most populous sector's)."""
    from shapely import union_all
    from shapely.geometry import mapping, shape
    from shapely.validation import make_valid

    feats = list(geojson_features(fetch(sector_mesh(uf), timeout=1800), select=FIELDS,
                                  cache=cache_dir() / f"br/setores/{uf}.geojsonseq"))
    sectors, geoms = [], []
    for f in feats:
        p = f["properties"]
        g = shape(f["geometry"])
        if not g.is_valid:
            g = make_valid(g)
        sectors.append({"code": str(p[CODE_KEY]), "mun": str(p.get("CD_MUN")), "kind": sector_kind(p),
                        "people": int(p.get("v0001") or 0), "props": p})
        geoms.append(g)
    for group in merge_groups(sectors, geoms):
        if all(sectors[i]["people"] == 0 for i in group):
            continue
        group.sort(key=lambda i: sectors[i]["code"])
        biggest = max(group, key=lambda i: sectors[i]["people"])
        geom = geoms[group[0]] if len(group) == 1 else union_all([geoms[i] for i in group]).buffer(0)
        props = {CODE_KEY: sectors[group[0]]["code"], NAME_KEY: zone_name(sectors[biggest]["props"])}
        yield ({"type": "Feature", "properties": props, "geometry": mapping(geom)},
               summed(sector_counts.get(sectors[i]["code"], {}) for i in group))


def meta(zones: int) -> dict:
    sources = [
        {"name": INCOME.attribution, "licence": IBGE_LICENCE, "url": IBGE_PAGE},
        {"name": LITERACY.attribution, "licence": IBGE_LICENCE, "url": IBGE_PAGE},
        {"name": HOMES.attribution, "licence": IBGE_LICENCE, "url": IBGE_PAGE},
        {"name": "IBGE, malha de setores censitários 2022", "licence": IBGE_LICENCE, "url": IBGE_PAGE},
    ]
    m = index_meta(nations={NATION: ("Brazil", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                   coverage_note=COVERAGE_NOTE, sources=sources)
    return m


def build_zones(out_dir: Path, states: Iterable[str] | None = None) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Brazil (``states``: a few, for a test build)."""
    sector_counts = counts()
    feats: list[dict] = []
    figures: dict[str, dict[str, float]] = {}
    for uf in (states or STATES.values()):
        for feat, c in state_zones(uf, sector_counts):
            code = feat["properties"][CODE_KEY]
            f = measures(c)
            if f:
                figures[code] = f
                feats.append(feat)
    names = {f["properties"][CODE_KEY]: f["properties"][NAME_KEY] for f in feats}
    data = zone_data(NATION, names, ranked(figures))
    return write_zones(out_dir, feats, data, CODE_KEY, NAME_KEY, lambda c: meta(c[NATION]))
