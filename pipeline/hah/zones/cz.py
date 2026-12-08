"""Czechia's neighbourhood measure: homearea.info's own economic-hardship index for the country's
municipalities and, in the eight cities that have them, their city boroughs, made from the Czech
Statistical Office's Census 2021 open tables (ČSÚ, Sčítání lidu, domů a bytů 2021; CC BY 4.0)
(2026-12-08). It is our index: never call it an official one, nor the "index of social exclusion".

**Why our own** (decided by the lead session, 2026-12-08, for the owner to check). The census's
open tables give education, economic activity, occupation and tenure down to the municipality
(obec, 6,254) and the city borough (městská část / městský obvod, 142); below that (basic
settlement units) only population and dwellings are published. The one published index, the
Agency for Social Inclusion's Index sociálního vyloučení (Ministry of Regional Development;
0-30 points per municipality from housing and subsistence benefits, debt enforcement, long-term
job seekers and early school leaving; an XLSX on mmr.gov.cz, found while building this), stops
at the municipality, so says nothing inside Prague or Brno, and gives 0 or 1 point to 41% of
municipalities: it is used here to check ours, not as the measure. ``acs.py`` (US states) and
``ie.py`` (Ireland) are the precedents for an index of our own.

**Areas.** Every municipality is one area, except the eight cities the census splits: Prague
(57 parts), Brno (29), Ostrava (23), Plzeň (10), Opava (9), Pardubice (8), Ústí nad Labem (4) and
Liberec (2), each replaced by its boroughs: 6,246 + 142 = 6,388 areas. **A city without
boroughs is one area** (Olomouc, České Budějovice, Hradec Králové: about 100,000 people each),
and Prague's biggest parts hold over 100,000 people: the measure says little about differences
inside those. Most of the country's areas are villages of a few hundred people.

**Method.** Four rates per area, each a count over the people who answered (``MEASURES``; "not
stated", ``nezjištěno``, is left out of every denominator):

1. unemployment: the unemployed, of the labour force (``sldb2021_aktivita_pohlavi``, both sexes);
2. basic schooling only: people of 15 and over with no schooling or basic school only
   (``sldb2021_vzdelani``);
3. no degree: people of 15 and over without a university degree (the same table);
4. routine work: people working as plant and machine operators, assemblers, or in elementary
   occupations (major groups 8 and 9 of the occupation classification), of the employed whose
   occupation is known (``sldb2021_klasif_pohlavi``, both sexes).

A rate with fewer than ``MIN_DENOMINATOR`` in its denominator is missing, not zero. Each rate is
standardised across the areas and the four are averaged with equal weights (``combine``); an
area needs ``AT_LEAST`` of them. Areas are then ranked among Czechia's areas into tenths,
**10 = least hardship**, as every zone indicator in this project. The few dozen municipalities
with fewer than about 50 residents get no figure.

Two more indicators come from the same rates: ``education`` (2 and 3 together) and
``employment`` (1 alone).

**Left out on purpose.** Every census table about age, sex, nationality (národnost),
citizenship, religion (the census asks it), mother tongue, birthplace, marital status, number of
children, households and families: none is downloaded. (The activity and occupation tables are
split by sex: only the both-sexes rows are read.) Also two clean measures that were considered
and dropped:

- rented dwellings (``sldb2021_byty_uzivani``, "nájemní/pronajatý"): the census doesn't tell a
  council flat from a private let, and in Czechia renting says "city" as much as "hardship":
  across these areas its rank correlation with population is 0.40, with unemployment 0.30, with
  basic schooling 0.25 and with the other two under 0.12 (measured 2026-12-08). As a fifth
  measure it moves every city centre down (Plzeň 3 and Poruba from the 8th tenth to the 3rd,
  Praha 2 from the 10th to the 8th). It does agree with the Index sociálního vyloučení (see
  Validation), two of whose five parts are benefits that tenants claim: the owner's call;
- people per room (overcrowding): it follows the size of the household, so family status
  (Ireland's reader dropped it for the same reason).

**Validation.** Spearman rank correlation of the overall score with the Index sociálního
vyloučení 2025, per municipality (the split cities as wholes; measured 2026-12-08, the index
fetched once for this check and not stored in the build): **-0.38** over all 6,222 scored
municipalities, -0.46 over the 1,217 with 1,000 or more people aged 15+, -0.55 over the 220
with 5,000 or more (negative: its points rise with exclusion). Weaker than Ireland's 0.92
against Pobal's index, for reasons that can be named: that index counts benefit claims and
debts in 2025 (acute exclusion, with most villages at 0-2 points), ours the schooling and work
of everyone in 2021. Unemployment alone gives 0.39 over all and 0.60 over those with 1,000 or
more; the four measures with renting as a fifth, -0.45 and -0.60.

**Boundaries.** RÚIAN, the Czech register of territorial identification (ČÚZK; CC BY 4.0), from
its daily shapefile exports (S-JTSK / Krovak East North, EPSG:5514; turned into WGS84 by
``ogr2ogr``): municipalities from the state file's ``OBCE_P`` layer, boroughs from the ``MOMC_P``
layer of each split city's own file (the state file has no borough layer). Only those layers'
files are read, by HTTP range requests (the state zip is 253 MB, of which ``OBCE_P`` is 39).
``KOD`` is the join key: the census's ``uzemi_kod`` is the RÚIAN code at both levels
(``uzemi_cis`` 43 municipality, 44 borough). A borough whose name doesn't say its city
("Poruba", "Vítkovice") is written with it: "Poruba (Ostrava)".
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..sources import USER_AGENT, Source, cache_dir, fetch
from .index import HARDSHIP_LEVELS, Indicator, combine, deciles, geojson_features, index_meta, write_zones, zone_data

NATION = "cz"
CODE_KEY = "KOD"
NAME_KEY = "NAZEV"
MUNICIPALITY, BOROUGH = "43", "44"  # the census's ``uzemi_cis``
AREAS = 6_388  # 6,254 municipalities, less the 8 split cities, plus their 142 boroughs

CENSUS_PAGE = "https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data"
CENSUS_LICENCE = "CC BY 4.0"  # csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu, read 2026-12-08


def _census(name: str, uuid: str, what: str) -> Source:
    return Source(key=f"cz/{name}.csv", url=f"https://csu.gov.cz/docs/107508/{uuid}/{name}.csv?version=1.0",
                  licence=CENSUS_LICENCE, attribution=f"Český statistický úřad (Czech Statistical Office), Census 2021: {what}")


EDUCATION = _census("sldb2021_vzdelani", "4c8e648b-043b-98b0-9c42-9096989c1bce", "population aged 15 and over by education")
ACTIVITY = _census("sldb2021_aktivita_pohlavi", "ce2847c2-5f85-399c-f905-3bd1eff51cc0", "population by economic activity")
OCCUPATION = _census("sldb2021_klasif_pohlavi", "80d48002-a672-9586-1872-2bad16b85daa", "employed people by occupation")

RUIAN_SHP = "https://services.cuzk.gov.cz/shp"
RUIAN_LICENCE = "CC BY 4.0"
BOUNDARIES = Source(
    key="cz/ruian-shp/1/OBCE_P.shp",
    url=f"{RUIAN_SHP}/stat/epsg-5514/1.zip",
    licence=RUIAN_LICENCE,
    attribution="ČÚZK (Czech Office for Surveying, Mapping and Cadastre), RÚIAN: municipalities and city boroughs",
)
#: the cities the census splits into boroughs: RÚIAN municipality code -> name
SPLIT_CITIES = {
    "554782": "Praha", "582786": "Brno", "554821": "Ostrava", "554791": "Plzeň", "505927": "Opava",
    "555134": "Pardubice", "554804": "Ústí nad Labem", "563889": "Liberec",
}
BOROUGHS = 142

MIN_DENOMINATOR = 20
AT_LEAST = 3

#: what is read from each table: the dimension's column, and the codes of the rows wanted
#: (``""`` is the table's total). Only these rows are read: nothing else can reach the index.
_NOT_STATED_EDUCATION = "900"
_EDUCATION = {"": "all", "001": "none", "117": "basic", "109": "degree", _NOT_STATED_EDUCATION: "not_stated"}
_ACTIVITY = {"52": "unemployed", "53": "labour_force"}
_ROUTINE = ("8", "9")  # plant and machine operators, assemblers; elementary occupations
_NOT_STATED_OCCUPATION = "9999"

OVERALL = ("unemployment", "basic_schooling", "no_degree", "routine_work")
SCHOOLING = ("basic_schooling", "no_degree")
EMPLOYMENT = ("unemployment",)

SOURCE_NAME = "homearea.info index from Census 2021"
INDICATORS = [
    Indicator("overall", "Economic hardship", SOURCE_NAME, featured=True, chip="Hardship",
              scale=("Most hardship", "Least hardship"), ends=("Anywhere", "Only the lowest-hardship areas"),
              levels=tuple(HARDSHIP_LEVELS),
              help="Four Census 2021 measures of an area's economic circumstances (unemployment, adults with basic "
                   "schooling only, adults without a university degree, and routine and elementary work), weighted "
                   "equally. It is homearea.info's own index from the Czech Statistical Office's figures; each "
                   "municipality or city borough is compared with the rest of Czechia."),
    Indicator("education", "Education", "Education (Census 2021)", featured=True, scale=("Lowest", "Highest"),
              help="How many people of 15 and over have basic schooling only, and how many have a university degree. "
                   "From the Czech Statistical Office's Census 2021."),
    Indicator("employment", "Employment", "Unemployment (Census 2021)", featured=True,
              scale=("Most unemployment", "Least unemployment"),
              help="How many of the people who work or want to work were unemployed at the time of Census 2021. "
                   "From the Czech Statistical Office."),
]

DECILE_NOTE = ("Ranked among Czechia's municipalities and city boroughs on homearea.info's index from Census 2021: 1 is the "
               "tenth with the most economic hardship, 10 the least. Prague, Brno, Ostrava, Plzeň, Opava, Pardubice, Ústí "
               "nad Labem and Liberec are split into their boroughs; every other town or city is one area, however big.")
COVERAGE_NOTE = ("Economic hardship is only measured in Czechia. Places over the border in Germany, Poland, Slovakia and "
                 "Austria have no figures, so they are left out when you use it.")


# ---- the census ------------------------------------------------------------------------------
def read_table(path: Path, dimension: str, wanted: Iterable[str]) -> dict[str, dict[str, float]]:
    """``counts[area code][dimension code]`` from one of the census's long tables: the rows for
    municipalities and boroughs, both sexes, whose ``<dimension>_kod`` is in ``wanted``."""
    wanted = set(wanted)
    out: dict[str, dict[str, float]] = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("uzemi_cis") not in (MUNICIPALITY, BOROUGH) or (row.get("pohlavi_kod") or "").strip():
                continue  # (a district or region; or one sex of a table split by sex)
            code = (row.get(f"{dimension}_kod") or "").strip()
            if code not in wanted:
                continue
            try:
                value = float(row["hodnota"])
            except (KeyError, TypeError, ValueError):
                continue  # no figure published
            out.setdefault(row["uzemi_kod"].strip(), {})[code] = value
    return out


def rates(education: dict[str, dict[str, float]], activity: dict[str, dict[str, float]],
          occupation: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """``rates[measure][code]``: each measure for the areas with enough people to say; every rate
    rises with hardship. The split cities' own rows are dropped: their boroughs stand for them."""
    out: dict[str, dict[str, float]] = {m: {} for m in OVERALL}

    def put(measure: str, code: str, num: float, den: float) -> None:
        if code not in SPLIT_CITIES and den >= MIN_DENOMINATOR:
            out[measure][code] = min(1.0, max(0.0, num / den))

    for code, e in education.items():
        if "" not in e:
            continue
        answered = e[""] - e.get(_NOT_STATED_EDUCATION, 0.0)
        put("basic_schooling", code, e.get("001", 0.0) + e.get("117", 0.0), answered)
        put("no_degree", code, answered - e.get("109", 0.0), answered)
    for code, a in activity.items():
        put("unemployment", code, a.get("52", 0.0), a.get("53", 0.0))
    for code, o in occupation.items():
        known = sum(v for k, v in o.items() if k != _NOT_STATED_OCCUPATION)
        put("routine_work", code, sum(o.get(k, 0.0) for k in _ROUTINE), known)
    return out


def scores(r: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
    """Per indicator, a score per area where **higher is better off**."""
    lower = lambda names, at_least: combine([(r[m], False) for m in names], at_least=at_least)  # noqa: E731
    return {"overall": lower(OVERALL, AT_LEAST), "education": lower(SCHOOLING, len(SCHOOLING)), "employment": lower(EMPLOYMENT, 1)}


def rank(r: dict[str, dict[str, float]]) -> dict[str, dict[str, int]]:
    """Deciles per indicator (``ranked[indicator][code]``, 10 = least hardship) from the rates."""
    return {ind: deciles(s) for ind, s in scores(r).items()}


def census_rates() -> dict[str, dict[str, float]]:
    return rates(read_table(fetch(EDUCATION), "vzdelani", _EDUCATION),
                 read_table(fetch(ACTIVITY), "aktivita", _ACTIVITY),
                 read_table(fetch(OCCUPATION), "klasif", {str(n) for n in range(10)} | {_NOT_STATED_OCCUPATION}))


# ---- the boundaries --------------------------------------------------------------------------
class _Ranged(io.RawIOBase):
    """A file on a web server, read by HTTP range requests: enough for ``zipfile`` to take a few
    members out of a big zip without downloading the rest."""

    def __init__(self, url: str) -> None:
        import requests

        self.url, self.pos = url, 0
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        head = self.session.head(url, timeout=120, allow_redirects=True)
        head.raise_for_status()
        self.size = int(head.headers["content-length"])

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        self.pos = offset if whence == 0 else self.pos + offset if whence == 1 else self.size + offset
        return self.pos

    def readinto(self, b) -> int:
        n = min(len(b), self.size - self.pos)
        if n <= 0:
            return 0
        r = self.session.get(self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"}, timeout=600)
        if r.status_code != 206:
            raise OSError(f"{self.url}: no range support (HTTP {r.status_code})")
        b[:len(r.content)] = r.content
        self.pos += len(r.content)
        return len(r.content)


def fetch_layer(url: str, layer: str) -> Path:
    """One layer of a RÚIAN shapefile export (its .shp, .shx, .dbf, .prj and .cpg), cached under
    ``cz/ruian-shp/<the zip's folder>/``; returns the .shp. Delete the folder to read it again."""
    folder = url.rsplit("/", 1)[-1].removesuffix(".zip")
    dest = cache_dir() / f"cz/ruian-shp/{folder}"
    shp = dest / f"{layer}.shp"
    if shp.exists() and shp.stat().st_size > 0:
        return shp
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BufferedReader(_Ranged(url), buffer_size=1 << 20)) as z:
        members = [n for n in z.namelist() if n.rsplit("/", 1)[-1].rsplit(".", 1)[0] == layer]
        if not any(n.endswith(".shp") for n in members):
            raise RuntimeError(f"{url}: no layer {layer}")
        for name in sorted(members, key=lambda n: n.endswith(".shp")):  # the .shp last: it marks the layer as whole
            tmp = dest / (name.rsplit("/", 1)[-1] + ".partial")
            with z.open(name) as src, open(tmp, "wb") as out:
                while chunk := src.read(1 << 20):
                    out.write(chunk)
            tmp.replace(dest / name.rsplit("/", 1)[-1])
    return shp


def borough_name(name: str, city: str) -> str:
    """A borough as written on the map: "Praha 1" and "Brno-střed" as they are; "Poruba" ->
    "Poruba (Ostrava)"."""
    return name if city.lower() in name.lower() else f"{name} ({city})"


def boundary_features() -> Iterator[dict]:
    """The areas' polygons in WGS84, each with ``KOD`` and ``NAZEV``: every municipality but the
    split cities, then those cities' boroughs. Made once into GeoJSON lines in the cache."""
    out = cache_dir() / "cz/zone-boundaries.geojsonseq"
    if not (out.exists() and out.stat().st_size > 0):
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".partial")
        with open(tmp, "w", encoding="utf-8") as f:
            def write(code: str, name: str, geometry: dict) -> None:
                f.write(json.dumps({"type": "Feature", "properties": {CODE_KEY: code, NAME_KEY: name}, "geometry": geometry},
                                   ensure_ascii=False) + "\n")

            for feat in geojson_features(fetch_layer(BOUNDARIES.url, "OBCE_P"), select=(CODE_KEY, NAME_KEY)):
                code = str(feat["properties"][CODE_KEY])
                if code not in SPLIT_CITIES:
                    write(code, str(feat["properties"][NAME_KEY]), feat["geometry"])
            for code, city in SPLIT_CITIES.items():
                shp = fetch_layer(f"{RUIAN_SHP}/obec/epsg-5514/{code}.zip", "MOMC_P")
                for feat in geojson_features(shp, select=(CODE_KEY, NAME_KEY)):
                    write(str(feat["properties"][CODE_KEY]), borough_name(str(feat["properties"][NAME_KEY]), city), feat["geometry"])
        tmp.replace(out)
    with open(out, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def names_from(features: Iterable[dict]) -> dict[str, str]:
    return {str(f["properties"][CODE_KEY]): str(f["properties"].get(NAME_KEY) or "") for f in features}


def hardship_meta(zones: int) -> dict:
    return index_meta(
        nations={NATION: ("Czechia", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE, coverage_note=COVERAGE_NOTE,
        sources=[{"name": "Český statistický úřad (Czech Statistical Office), Census 2021 open data: education, "
                          "economic activity and occupation by municipality and city borough",
                  "licence": CENSUS_LICENCE, "url": CENSUS_PAGE},
                 {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence, "url": "https://services.cuzk.gov.cz/shp/"}])


def build_zones(out_dir: Path) -> dict:
    """Write ``zones.pmtiles`` and ``zones-meta.json`` for Czechia's municipalities and boroughs."""
    ranked = rank(census_rates())
    data = zone_data(NATION, names_from(boundary_features()), ranked)
    return write_zones(out_dir, boundary_features(), data, CODE_KEY, NAME_KEY, lambda counts: hardship_meta(counts[NATION]))
