"""Iceland's neighbourhood measure: homearea.info's own index of economic hardship from Statistics
Iceland's 2021 census, per smásvæði (2026-12-08).

Iceland publishes no index of deprivation. Statistics Iceland (Hagstofa Íslands) publishes its
register-based census of 1 January 2021 for 205 *smásvæði* ("minor statistical output areas":
821 to 3,166 people, 1,700 in the typical one), as PC-Axis tables anyone can download. This reads
three of them and makes an index the way ``acs.py`` does for US states and ``ie.py`` for Ireland.

**Decisions made by the lead session (2026-12-08), for the owner to check:** an own index from
the census tables; income, unemployment and education; standardised, equal weights, ranked among
Iceland's small areas, 10 = least hardship; age, sex, origin and citizenship, family and
household type left out.

**What is read** (only the cells named in ``MEASURES``; every other cell of a table is ignored):

- ``CEN1604``, total equivalised household income: the mean monthly income per consumption unit
  (all households), and the share of households in the country's lowest-income fifth.
- ``CEN1402``, current activity status: registered unemployment among people aged 16 to 74,
  unemployed / (employed + unemployed). Only the row for both sexes and that one age band is read:
  the band is the working ages (the denominator), not a measure, and the table's splits by sex
  and by age are never read.
- ``CEN1304``, educational attainment of people aged 25 and over (both sexes, all ages together):
  the share with basic education only, and the share with a degree. "Unknown" (73 people in the
  country) is left out of both.

**The index.** Three domains, each a score where higher is better off:

- ``income``: mean equivalised income (higher is better) and the share in the lowest fifth
  (lower is better), standardised and averaged.
- ``employment``: the unemployment rate (lower is better).
- ``education``: the share with basic education only (lower is better) and the share with a
  degree (higher is better), standardised and averaged.
- ``overall``: the three domain scores standardised and averaged with equal weights, ranked into
  tenths among the 205 areas. Called "Economic hardship", as the US and Irish ones are.

**Left out, and why** (decisions made here, for the owner to check):

- *Tenure* (``CEN1608``: owners, tenants). The lead left this to judgement: it is left out.
  Three in four Icelandic households own, and renting marks the city centre, students and people
  newly arrived much more than hardship; an index that counted tenants against an area would steer
  the people this site is for (many of them looking to rent) away from the places with homes to
  rent. It also splits the country by town centre against suburb, which the other three don't.
- *Households with no adult in work* (``CEN1612``): its "no adult employed" counts students and
  people on disability pension as well as the unemployed, and disability is a protected
  characteristic. Registered unemployment is the cleaner measure.
- *Cars per household* (``CEN1616``): in central Reykjavík having no car is a choice.
- *Overcrowding* (``CEN1707``, under 15 m² a person): a fair measure of housing, not used yet; it
  would be a ``housing`` indicator of its own, and follows household size closely (family status).
- **Protected characteristics, never read:** age and sex (``CEN1104``, and the splits in the
  tables above), immigrants and background (``CEN1204``, ``CEN1410``), family and household type
  (``CEN1501``, ``CEN1502``, ``CEN1510``, ``CEN1515``).
- No health or crime figures exist for small areas (police figures stop at the eight regions).

**Limits to say plainly.** The census is of 1 January 2021, the first winter of the pandemic:
unemployment was unusually high, and highest where tourism is the main employer (Suðurnes, round
the airport). And 205 areas is few: outside the capital region a whole town, or several villages
and the farms between them, is one area.

**Boundaries.** "Smásvæði 2021" from Statistics Iceland, on the national geoserver (gis.is) as a
WFS layer; one request returns all 205 as GeoJSON in WGS84 (longitude first). ``smsv`` ("s0101")
is the join key and equals the tables' area codes for all 205. The tables also carry ``IS`` (the
country) and ``s9999`` (people who could not be placed): both left out.

Licences: Statistics Iceland, CC BY 4.0 (https://statice.is/publications/open-data-access: "may
be reused, copied, and shared in any format or medium for any purpose as long as Statistics
Iceland is credited as the author … (CC BY 4.0)"; and "If statistics from Statistics Iceland are
altered in any way, the institution should not be credited as the source for the changes made to
the data": so the figures are credited to it and the index is called ours). The boundaries'
catalogue record says "No conditions apply to access and use"; the same CC BY 4.0 statement
covers them.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from ..sources import Source, fetch
from .index import HARDSHIP_LEVELS, INCOME_LEVELS, Indicator, combine, deciles, index_meta, number, write_zones, zone_data

NATION = "isl"
CODE_KEY = "smsv"  # "s0101": "s", the talningarsvæði's two digits, a serial of two
NAME_KEY = "smsv_label"  # "Reykjavík: Vesturbær norður - 0101"
SMALL_AREAS = 205  # 2021 census
AREA_CODE = re.compile(r"s\d{4}")
UNPLACED = "s9999"  # people the census could not place in an area

LICENCE = "CC BY 4.0"
PX_BASE = "https://px.hagstofa.is/pxen/Resources/PX/Databases/Ibuar/manntal/2021"
TABLES_PAGE = "https://px.hagstofa.is/pxen/pxweb/en/Ibuar/Ibuar__manntal__2021/"


def _table(folder: str, name: str, what: str) -> Source:
    return Source(key=f"isl/{name}.px", url=f"{PX_BASE}/{folder}/{name}.px", licence=LICENCE,
                  attribution=f"Statistics Iceland (Hagstofa Íslands), Census 2021, table {name}: {what}")


INCOME = _table("6_tekjurheimila", "CEN1604", "total equivalised income of private households by income quintile and small area")
ACTIVITY = _table("4_vinnumarkadur", "CEN1402", "current activity status by small area")
ATTAINMENT = _table("3_menntun", "CEN1304", "educational attainment by small area")

BOUNDARIES = Source(
    key="isl/smasvaedi_2021.geojson",
    url="https://gis.is/geoserver/Hagstofan/wfs?service=WFS&version=1.1.0&request=GetFeature"
        "&typeName=Hagstofan:smasvaedi_2021&outputFormat=application/json&srsName=EPSG:4326",
    licence="CC BY 4.0 (catalogue record: no conditions apply to access and use)",
    attribution="Statistics Iceland (Hagstofa Íslands), Smásvæði 2021 (minor statistical output areas)",
)

#: an area with fewer households or people than this under a rate has no rate (none is so small: the least is 268 households)
MIN_DENOMINATOR = 20


# ---- PC-Axis ---------------------------------------------------------------------------------
@dataclass
class Px:
    """A PC-Axis table: its dimensions in the order of the data (stub, then heading; the last
    varies fastest), each with its codes, and the cells as the file wrote them."""

    dims: list[tuple[str, list[str]]]
    labels: dict[str, list[str]]
    cells: list[str]

    @property
    def area_axis(self) -> int:
        for i, (_name, codes) in enumerate(self.dims):
            if any(AREA_CODE.fullmatch(c) for c in codes):
                return i
        raise ValueError("no small-area dimension (codes like s0101)")

    def names(self) -> dict[str, str]:
        """The small areas' names, in Icelandic, as the table labels them."""
        name, codes = self.dims[self.area_axis]
        return {c: label.strip() for c, label in zip(codes, self.labels.get(name, [])) if _is_area(c)}

    def series(self, *want: str) -> dict[str, float]:
        """One figure per small area: the cell at ``want``, one code for each of the table's other
        dimensions (a dimension with a single value needs none). Fails when a dimension is left
        open, so that a split (by sex, by age) is never summed or read by accident. Areas whose
        cell is empty ("..") are left out, and so are the country's row and the unplaced."""
        area = self.area_axis
        at: list[int | None] = []
        used: set[str] = set()
        for i, (name, codes) in enumerate(self.dims):
            if i == area:
                at.append(None)
                continue
            got = [c for c in want if c in codes]
            if len(got) > 1 or (not got and len(codes) != 1):
                raise ValueError(f"{name}: choose one of {codes}, got {got}")
            at.append(codes.index(got[0]) if got else 0)
            used.update(got)
        if set(want) - used:
            raise ValueError(f"no such code: {sorted(set(want) - used)}")
        strides, step = [], 1
        for _name, codes in reversed(self.dims):
            strides.insert(0, step)
            step *= len(codes)
        if step != len(self.cells):
            raise ValueError(f"expected {step} cells, the table has {len(self.cells)}")
        fixed = sum(i * s for i, s in zip(at, strides) if i is not None)
        out: dict[str, float] = {}
        for j, code in enumerate(self.dims[area][1]):
            if not _is_area(code):
                continue
            v = number(self.cells[fixed + j * strides[area]].strip('"'))
            if v is not None:
                out[code] = v
        return out


def _is_area(code: str) -> bool:
    return bool(AREA_CODE.fullmatch(code)) and code != UNPLACED


def _statements(head: str) -> Iterator[tuple[str, str]]:
    """``KEYWORD``, value for each statement of a PC-Axis header (they end with a semicolon
    outside quotes; a keyword may carry a language and a variable: ``CODES[en]("Sex")``)."""
    start, quoted = 0, False
    for i, ch in enumerate(head):
        if ch == '"':
            quoted = not quoted
        elif ch == ";" and not quoted:
            key, sep, value = head[start:i].partition("=")
            # the first "=" outside the keyword's own quotes: a variable's name has none in these tables
            if sep:
                yield key.strip(), value.strip()
            start = i + 1


def _strings(value: str) -> list[str]:
    """The quoted strings of a list; a long string broken over lines ("abc" "def") is one."""
    out: list[str] = []
    joined = False
    for m in re.finditer(r'"([^"]*)"|(,)', value):
        if m.group(2):
            joined = False
        elif joined and out:
            out[-1] += m.group(1)
        else:
            out.append(m.group(1))
            joined = True
    return out


def parse_px(raw: bytes) -> Px:
    """A PC-Axis file as a :class:`Px`, read in its main language (Icelandic here: the codes are
    the same in both)."""
    codepage = re.search(rb'CODEPAGE="([^"]+)"', raw[:2000])
    text = raw.decode(codepage.group(1).decode("ascii") if codepage else "iso-8859-15")
    head, sep, data = text.partition("\nDATA=")
    if not sep:
        raise ValueError("not a PC-Axis file: no DATA")
    stub: list[str] = []
    heading: list[str] = []
    codes: dict[str, list[str]] = {}
    values: dict[str, list[str]] = {}
    for key, value in _statements(head):
        if key == "STUB":
            stub = _strings(value)
        elif key == "HEADING":
            heading = _strings(value)
        else:
            m = re.fullmatch(r'(CODES|VALUES)\("([^"]*)"\)', key)
            if m:
                (codes if m.group(1) == "CODES" else values)[m.group(2)] = _strings(value)
    dims = [(name, codes.get(name) or values.get(name) or []) for name in (*stub, *heading)]
    if not dims or any(not c for _n, c in dims):
        raise ValueError("PC-Axis file without its dimensions")
    return Px(dims=dims, labels=values, cells=data.replace(";", " ").split())


def read_px(path: Path) -> Px:
    return parse_px(path.read_bytes())


# ---- the index -------------------------------------------------------------------------------
def _rate(num: dict[str, float], den: dict[str, float]) -> dict[str, float]:
    return {c: min(1.0, max(0.0, num[c] / d)) for c, d in den.items() if c in num and d >= MIN_DENOMINATOR}


def measures(income: Px, activity: Px, attainment: Px) -> dict[str, dict[str, float]]:
    """``measures[name][area]`` from the three tables: the only cells of them that are read."""
    employed = activity.series("EMP", "Y16-74", "T")
    unemployed = activity.series("UNE", "Y16-74", "T")
    adults = attainment.series("Y_GE25", "TOTAL", "T")
    unknown = attainment.series("Y_GE25", "UNK", "T")
    answered = {c: v - unknown.get(c, 0.0) for c, v in adults.items()}
    return {
        "mean_income": {c: v for c, v in income.series("TOTAL", "INC").items() if v > 0},
        "low_income": _rate(income.series("QUINT1", "HHOLD"), income.series("TOTAL", "HHOLD")),
        "unemployment": _rate(unemployed, {c: v + unemployed.get(c, 0.0) for c, v in employed.items()}),
        "basic_education": _rate(attainment.series("Y_GE25", "PRIMARY", "T"), answered),
        "degree": _rate(attainment.series("Y_GE25", "TERTIARY", "T"), answered),
    }


def scores(m: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """Per indicator, a score per area where **higher is better off**. An area needs every
    measure of a domain, and every domain for the overall one."""
    income = combine([(m["mean_income"], True), (m["low_income"], False)], at_least=2)
    employment = combine([(m["unemployment"], False)])
    education = combine([(m["basic_education"], False), (m["degree"], True)], at_least=2)
    overall = combine([(income, True), (employment, True), (education, True)], at_least=3)
    return {"overall": overall, "income": income, "education": education, "employment": employment}


def rank(income: Px, activity: Px, attainment: Px) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][area]``, 10 = least hardship)."""
    return {ind: deciles(s) for ind, s in scores(measures(income, activity, attainment)).items()}


SOURCE_NAME = "homearea.info index from the 2021 census"
INDICATORS = [
    Indicator("overall", "Economic hardship", SOURCE_NAME, featured=True, chip="Hardship",
              scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              levels=tuple(HARDSHIP_LEVELS),
              help="Household income, unemployment and education in the area, weighted equally. It is homearea.info's "
                   "own index from Statistics Iceland's 2021 census; each area is compared with the rest of Iceland."),
    Indicator("income", "Household income", "Equivalised household income (Census 2021)", featured=True, chip="Income",
              scale=("Lowest incomes", "Highest incomes"), ends=("Anywhere", "Only the highest-income areas"),
              levels=tuple(INCOME_LEVELS),
              help="The average household income in the area, adjusted for the size of each household, and how many "
                   "households are among the lowest-income fifth in Iceland. From Statistics Iceland's 2021 census."),
    Indicator("education", "Education", "Educational attainment (Census 2021)", featured=True, scale=("Lowest", "Highest"),
              help="How many people aged 25 and over have a degree, and how many have compulsory schooling only. From "
                   "Statistics Iceland's 2021 census."),
    Indicator("employment", "Employment", "Registered unemployment (Census 2021)", scale=("Most unemployment", "Least unemployment"),
              help="How many of the people who work or want to work were registered unemployed on 1 January 2021, from "
                   "Statistics Iceland's census. That was during the pandemic, when unemployment was unusually high in "
                   "places that live on tourism."),
]

DECILE_NOTE = ("Ranked among Iceland's neighbourhoods (Statistics Iceland's 205 small areas, about 1,700 people each) on "
               "homearea.info's index from the 2021 census: 1 is the tenth with the most economic hardship, 10 the least.")
COVERAGE_NOTE = ("Economic hardship is measured for the whole of Iceland and stops at its shores. There are only 205 areas: "
                 "outside the capital region a whole town, or several villages and the countryside between them, is one "
                 "area, so differences within it don't show. The figures are from the census of 1 January 2021.")


def boundary_features() -> Iterator[dict]:
    """The 205 smásvæði in WGS84 (one WFS answer, kept as downloaded), each with its ``smsv`` code."""
    with open(fetch(BOUNDARIES), encoding="utf-8") as f:
        collection = json.load(f)
    for feature in collection.get("features") or []:
        if feature.get("geometry") and (feature.get("properties") or {}).get(CODE_KEY):
            yield feature


def hardship_meta(zones: int) -> dict:
    return index_meta(
        nations={NATION: ("Iceland", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
        sources=[*({"name": src.attribution, "licence": src.licence, "url": TABLES_PAGE} for src in (INCOME, ACTIVITY, ATTAINMENT)),
                 {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence,
                  "url": "https://gatt.lmi.is/geonetwork/srv/api/records/26cf063e-51b3-459e-afd2-934b55250d48"}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Iceland's small areas."""
    income, activity, attainment = (read_px(fetch(src)) for src in (INCOME, ACTIVITY, ATTAINMENT))
    data = zone_data(NATION, income.names(), rank(income, activity, attainment))
    return write_zones(out_dir, boundary_features(), data, CODE_KEY, NAME_KEY, lambda counts: hardship_meta(counts[NATION]))
