"""Belgium's neighbourhood measure: the median net taxable income per tax declaration in each
statistical sector, from Statbel, the Belgian statistical office (2026-12-08).

**What it is.** Statbel's "Fiscal statistics on income by statistical sector"
(``TF_PSNL_INC_TAX_SECTOR.zip``, one pipe-delimited table, income years 2005 onwards) gives, for
each sector and year, the number of declarations with an income above zero and their total, mean
and **median net taxable income** (``MS_MEDIAN_NET_TAXABLE_INC``, euros). ``CD_YEAR`` is the
income year (Statbel's variable notes: "Income year"). The latest year in the file is read (2024
today) and the sectors are ranked into tenths among Belgium's sectors, **10 the highest incomes**.

It is one figure, so the region has one indicator, ``income``, and no ``overall``: an income map,
not a deprivation index. What the figure is not: it is per declaration (a single person files
one, a married or legally cohabiting couple files one between them), not per household, and not
adjusted for how many people live on it. Sectors of students or pensioners read low.

**Missing figures.** Statbel prints ``.`` where a sector has too few declarations to publish
(2,235 of 2024's rows): those sectors have no figure and are left off the map, as are the
"sector unknown" rows (codes ending ``ZZZZ``: people registered in a municipality but in no
sector) and sectors nobody lives in.

**Boundaries.** Statbel's statistical sectors of 2026-01-01 (20,781 polygons, Belgian Lambert
2008, EPSG:3812), turned into WGS84 once with ``ogr2ogr``. The income table is already on the
sector codes of the 2025 reform, so it joins the 2025 and 2026 boundaries, not 2024's. Ranking is
among the sectors that have both a figure and a boundary.

**Names.** A sector's name is the file's, in ordinary capitals, followed by its municipality:
"Kuip, Gent". Outside Brussels the file has one name per sector (its Dutch, French and German
columns are equal); the municipality is in Dutch in Flanders, French in Wallonia and German in
the nine German-speaking municipalities. In the Brussels region, which is bilingual, both are
written, French first: "Grand-Place / Grote Markt, Bruxelles / Brussel".

**Decisions by the lead session (2026-12-08), for the owner to check.**

- Income only. The one published index with several domains, the Belgian Indices of Multiple
  Deprivation 2011 (BIMD, Otavova et al.), is not used: it describes 2011, is on the sector
  codes from before the 2025 reform (about half no longer match), its employment domain counts
  people not working because of a disability (a protected characteristic that can't be taken
  out of the published score), and its crime domain is per municipality. It serves as a check
  only (the rank correlation is in ``docs/DATA-SOURCES.md``).
- No protected characteristic is measured: the table holds incomes and nothing about who earns
  them.

Licence: CC BY 4.0 (Statbel's open data licence, the PDFs inside the boundary zip).
Statbel's server answers the pipeline's own User-Agent; curl's default one gets a bot check page.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import Source, cache_dir, fetch
from .index import INCOME_LEVELS, Indicator, deciles, geojson_features, index_meta, number, write_zones, zone_data

NATION = "be"
CODE_KEY = "cd_sector"  # "44021A00-": the municipality's NIS code and the sector within it
NAME_KEY = "tx_sector_descr_nl"
MEDIAN = "MS_MEDIAN_NET_TAXABLE_INC"

INCOME = Source(
    key="be/TF_PSNL_INC_TAX_SECTOR.zip",
    url="https://statbel.fgov.be/sites/default/files/files/opendata/arbeid%20per%20sector/TF_PSNL_INC_TAX_SECTOR.zip",
    licence="CC BY 4.0",
    attribution="Statbel (Directorate-general Statistics - Statistics Belgium), Fiscal statistics on income by statistical sector",
    manual="Download 'TXT (ZIP)' from https://statbel.fgov.be/en/open-data/fiscal-statistics-income-statistical-sector",
)
_LAYER = "sh_statbel_statistical_sectors_3812_20260101"
SECTORS = Source(
    key=f"be/{_LAYER}.sqlite.zip",
    url=f"https://statbel.fgov.be/sites/default/files/files/opendata/Statistische%20sectoren/{_LAYER}.sqlite.zip",
    licence="CC BY 4.0",
    attribution="Statbel (Directorate-general Statistics - Statistics Belgium), Statistical sectors 2026",
    manual="Download the SQLite file (EPSG:3812) from https://statbel.fgov.be/en/open-data/statistical-sectors-2026",
)
FLANDERS, WALLONIA, BRUSSELS = "02000", "03000", "04000"  # cd_rgn_refnis
#: the German-speaking municipalities (NIS codes): Amel, Büllingen, Bütgenbach, Eupen, Kelmis,
#: Lontzen, Raeren, Sankt Vith, Burg-Reuland
GERMAN_SPEAKING = frozenset({"63001", "63012", "63013", "63023", "63040", "63048", "63061", "63067", "63087"})
SELECT = (CODE_KEY, "tx_sector_descr_nl", "tx_sector_descr_fr", "cd_munty_refnis", "tx_munty_descr_nl", "tx_munty_descr_fr",
          "tx_munty_descr_de", "cd_rgn_refnis")

INDICATORS = [
    Indicator("income", "Income", "Median net taxable income per declaration", featured=True, chip="Income",
              scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              levels=tuple(INCOME_LEVELS),
              help="The net taxable income on the middle tax declaration in each neighbourhood, from Statbel, the "
                   "Belgian statistical office. It is per declaration, not per household, and takes no account of how "
                   "many people live on it. Neighbourhoods with too few declarations have no figure."),
]

COVERAGE_NOTE = ("The figures cover Belgium and stop at its border. Neighbourhoods with too few tax declarations to "
                 "publish, or where nobody lives, have no figure.")


def decile_note(year: int | str) -> str:
    return (f"Ranked among Belgium's neighbourhoods (statistical sectors, a few hundred people each) on Statbel's median "
            f"net taxable income per tax declaration for {year}: 1 is the tenth with the lowest incomes, 10 the highest.")


def income_rows() -> Iterator[dict]:
    """The income table's rows (every year), streamed from the zip as published."""
    with zipfile.ZipFile(fetch(INCOME)) as z:
        member = next(n for n in z.namelist() if n.lower().endswith(".txt"))
        with z.open(member) as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""), delimiter="|", quoting=csv.QUOTE_NONE)


def read_income(rows: Iterable[dict], year: int | None = None) -> tuple[int, dict[str, float]]:
    """``(year, {sector: median net taxable income per declaration})`` for ``year``, or the
    latest year in the table. A sector whose median Statbel doesn't publish (``.``), and the
    "sector unknown" rows (``…ZZZZ``), have no entry."""
    by_year: dict[int, dict[str, float]] = {}
    for r in rows:
        try:
            y = int(r["CD_YEAR"])
        except (KeyError, TypeError, ValueError):
            continue
        if year is not None and y != year:
            continue
        got = by_year.setdefault(y, {})
        code = (r.get("CD_SECTOR") or "").strip()
        value = number(r.get(MEDIAN) if (r.get(MEDIAN) or "").strip() != "." else None)
        if not code or code.endswith("ZZZZ") or value is None or value <= 0:
            continue
        got[code] = value
    if not by_year:
        raise RuntimeError("the income table has no rows" + (f" for {year}" if year else ""))
    latest = max(by_year)
    return latest, by_year[latest]


_SMALL = {"de", "du", "des", "la", "le", "les", "en", "et", "au", "aux", "sur", "sous", "à", "a",  # French
          "van", "der", "den", "het", "ter", "ten", "te", "op", "aan", "in", "bij", "voor", "tot",  # Dutch
          "und", "an", "am", "im", "zu", "zur", "zum", "von"}  # German


def proper(name: str) -> str:
    """'BIJSTAND - ZUID PALEIS' -> 'Bijstand - Zuid Paleis', 'VIEILLE HALLE AUX BLES' -> 'Vieille
    Halle aux Bles', "PLACE D'ARMES" -> "Place d'Armes": the file writes sector names in capitals."""
    def word(m: re.Match) -> str:
        w = m.group(0)
        low = w.lower()
        if m.start() > 0 and low in _SMALL:
            return low
        if any(ch.isdigit() for ch in w):
            return w  # "4F", "E19"
        return low[0].upper() + low[1:]

    out = re.sub(r"[^\W_]+", word, " ".join(name.split()))
    # an elided article inside a name: "Place D'Armes" -> "Place d'Armes", "Rue De L'Eglise" -> "… de l'Eglise"
    return re.sub(r"(?<=[\s\-(])([DL])(?=['’]\w)", lambda m: m.group(1).lower(), out)


def sector_name(p: dict) -> str:
    """The name shown for a sector (see "Names" above), from the boundary file's properties."""
    code = str(p.get(CODE_KEY) or "")
    region, munty = str(p.get("cd_rgn_refnis") or ""), str(p.get("cd_munty_refnis") or "")
    nl, fr = (str(p.get(k) or "").strip() for k in ("tx_sector_descr_nl", "tx_sector_descr_fr"))
    m_nl, m_fr, m_de = (str(p.get(k) or "").strip() for k in ("tx_munty_descr_nl", "tx_munty_descr_fr", "tx_munty_descr_de"))
    if region == BRUSSELS:
        sector = " / ".join(dict.fromkeys(proper(x) for x in (fr, nl) if x))
        town = " / ".join(dict.fromkeys(x for x in (m_fr, m_nl) if x))
    elif region == WALLONIA:
        sector, town = proper(fr or nl), ((m_de or m_fr) if munty in GERMAN_SPEAKING else m_fr) or m_nl
    else:
        sector, town = proper(nl or fr), m_nl or m_fr
    return ", ".join(x for x in (sector, town) if x) or code


def sector_features() -> Iterator[dict]:
    """The 2026 sectors in WGS84 with their code and names, turned into GeoJSON lines once
    (``be/statistical-sectors-2026.geojsonseq`` in the cache). The zip holds a folder named
    ``….sqlite`` with the SpatiaLite file in it."""
    lines = cache_dir() / "be/statistical-sectors-2026.geojsonseq"
    if not (lines.exists() and lines.stat().st_size > 0):
        fetch(SECTORS)
    # GDAL's braces mark where the archive's own path ends (a Path would fold "/vsizip//Users" into one slash)
    inner = Path(f"/vsizip/{{{cache_dir() / SECTORS.key}}}/{_LAYER}.sqlite/{_LAYER}.sqlite")
    return geojson_features(inner, layer=_LAYER, select=SELECT, cache=lines)


def rank_income(medians: dict[str, float], names: dict[str, str]) -> dict[str, dict[str, int]]:
    """Deciles of the median income (10 the highest) among the sectors that have a boundary."""
    return {"income": deciles({c: v for c, v in medians.items() if c in names}, higher_is_better=True)}


def income_meta(zones: int, year: int | str) -> dict:
    return index_meta(
        nations={NATION: ("Belgium", zones)}, indicators=INDICATORS, decile_note=decile_note(year), coverage_note=COVERAGE_NOTE,
        sources=[{"name": f"{INCOME.attribution} (income year {year})", "licence": INCOME.licence,
                  "url": "https://statbel.fgov.be/en/open-data/fiscal-statistics-income-statistical-sector"},
                 {"name": SECTORS.attribution, "licence": SECTORS.licence,
                  "url": "https://statbel.fgov.be/en/open-data/statistical-sectors-2026"}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Belgium."""
    year, medians = read_income(income_rows())
    names = {str(f["properties"][CODE_KEY]): sector_name(f["properties"]) for f in sector_features()}
    ranked = rank_income(medians, names)
    data = zone_data(NATION, names, ranked, need="income")
    return write_zones(out_dir, sector_features(), data, CODE_KEY, NAME_KEY, lambda counts: income_meta(counts[NATION], year))
