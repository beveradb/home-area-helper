"""Germany's neighbourhood measure: the Robert Koch Institute's German Index of Socioeconomic
Deprivation (GISD), release 2026 (data year 2023), per municipality (Gemeinde), as published
(2026-12-08).

**Why GISD.** Andrew, 2026-12-08: "if there's a public deprivation index dataset which can be
used, we should use it". GISD is the only official deprivation index for Germany (RKI, CC BY 4.0).
Its nine ingredients are education (employees with a degree, employees without a vocational
qualification, school leavers without a certificate), employment (unemployment, the employment
rate, gross wages) and income (income tax per head, household net income, the debtor rate): no
protected characteristic, so no caution.

**What it can't do.** GISD is built per municipality (three of its ingredients are measured
there, the other six per district, Kreis), so a city is one figure from edge to edge: Berlin,
Hamburg, Munich and Cologne each have one value, and the help text says so. It tells Starnberg
from Duisburg and one village from the next; it cannot tell Neukölln from Zehlendorf. The RKI's
own README: "Innerhalb der Stadtstaaten kann bisher nicht regional differenziert werden."

**Deciles.** GISD's own deciles (``gisd_10``, over municipalities, 1 the least deprived tenth)
turned round to this project's 10 = least deprived: ``11 - gisd_10``. Not re-ranked.

**Left out, and why** (2026-12-08). The Zensus 2022 grid (1 km and 100 m cells) has rent per m²,
vacancy, ownership and living space per person, but no income, unemployment or education. Rent
measures price, not deprivation, and follows each regional market (Munich's cheapest cell costs
more than Chemnitz's dearest), so it would have to be ranked within a market area, a judgement
of ours; the others mostly measure city against suburb. A grid filter would also need its own
layer of 200,000 cells beside the municipalities. Not done; ``docs/research/2026-12-08-countries/de.md``
has the numbers if a rent filter is wanted later.

**Boundaries.** BKG's VG250-EW at 31 December 2023 (the territorial state GISD 2023 uses;
dl-de/by-2-0, © GeoBasis-DE / BKG), layer ``vg250_gem``, land areas only (``GF = 4``; ``GF = 2``
rows are the same municipalities' water areas, the Bodensee and the coast). Joined on ``AGS``
(eight digits) to GISD's ``region_id``. Unpopulated forest districts (gemeindefreie Gebiete,
about 200, no one living there) have no GISD value and no zone.

**Validation** (measured 2026-12-08): all 10,775 of GISD's 2023 municipalities found their
boundary in VG250-EW 2023 (the 2025 boundaries miss 25, after mergers); the 203 boundaries left
over are unpopulated (``EWZ`` 0). Spot checks, GISD decile as published (10 the most deprived):
Munich 1, Hamburg 2, Dresden 3, Berlin 5, Duisburg 10.
"""

from __future__ import annotations

import csv
import zipfile
from collections.abc import Iterator
from pathlib import Path

from ..sources import Source, fetch
from .index import HARDSHIP_LEVELS, Indicator, geojson_features, index_meta, write_zones, zone_data

NATION = "de"
YEAR = "2023"
CODE_KEY = "AGS"
NAME_KEY = "GEN"

GISD_COMMIT = "c29045ccd3f3da7c9559a33a81be36c30a61041f"  # "Update 2026-05-18": release 2026 v0.1
GISD_REPO = "https://github.com/robert-koch-institut/German_Index_of_Socioeconomic_Deprivation_GISD"
GISD = Source(
    key=f"de/GISD_Bund-{GISD_COMMIT[:7]}.tsv",
    url=f"https://raw.githubusercontent.com/robert-koch-institut/German_Index_of_Socioeconomic_Deprivation_GISD/{GISD_COMMIT}/GISD_Bund.tsv",
    licence="CC BY 4.0",
    attribution="Robert Koch-Institut, German Index of Socioeconomic Deprivation (GISD), release 2026",
)
BOUNDARIES = Source(
    key="de/vg250-ew_2023-12-31.utm32s.gpkg.ebenen.zip",
    url="https://daten.gdz.bkg.bund.de/produkte/vg/vg250-ew_ebenen_1231/2023/vg250-ew_12-31.utm32s.gpkg.ebenen.zip",
    licence="Datenlizenz Deutschland – Namensnennung – Version 2.0 (dl-de/by-2-0)",
    attribution="© GeoBasis-DE / BKG (2023), VG250-EW: municipalities at 31 December 2023",
)

INDICATORS = [
    Indicator("overall", "Socio-economic deprivation", "GISD 2023 (Robert Koch Institute)",
              "The Robert Koch Institute's German Index of Socioeconomic Deprivation (GISD, 2023): one score from "
              "education, employment and income figures such as qualifications, unemployment, wages and income tax. "
              "It has one value per municipality, so it cannot tell districts apart inside Berlin, Hamburg, Munich "
              "or any other city: each city is one area. Each municipality is compared with the rest of Germany.",
              featured=True, chip="Deprivation", scale=("Most deprived", "Least deprived"),
              ends=("Anywhere", "Only the least deprived areas"), levels=tuple(HARDSHIP_LEVELS)),
]
DECILE_NOTE = ("Ranked among Germany's municipalities (Gemeinden), as the Robert Koch Institute publishes it: 1 is the "
               "most deprived tenth and 10 the least.")
COVERAGE_NOTE = ("One value per municipality: a city, Berlin or Munich included, has the same value everywhere in it, so "
                 "this can't pick out the better districts of a city.")


def read_gisd(path: Path, year: str = YEAR) -> dict[str, tuple[str, int]]:
    """``{AGS: (name, gisd_10)}`` for every municipality in ``year``."""
    out: dict[str, tuple[str, int]] = {}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["year"] != year or r["region_type"] != "Gemeinde":
                continue
            try:
                d = int(r["gisd_10"])
            except (TypeError, ValueError):
                continue
            if 1 <= d <= 10:
                out[r["region_id"].zfill(8)] = (r["region_name"], d)
    return out


def ranked(gisd: dict[str, tuple[str, int]]) -> dict[str, dict[str, int]]:
    """GISD's deciles (10 the most deprived) turned round: 10 the least deprived."""
    return {"overall": {code: 11 - d for code, (_, d) in gisd.items()}}


def short_name(name: str) -> str:
    """"Flensburg, Stadt" is Flensburg; "Hamburg, Freie und Hansestadt" Hamburg."""
    return name.split(",")[0].strip()


def boundaries() -> Iterator[dict]:
    zipped = fetch(BOUNDARIES)
    gpkg = zipped.with_name("vg250-ew_2023-12-31.gpkg")
    if not (gpkg.exists() and gpkg.stat().st_size > 0):
        with zipfile.ZipFile(zipped) as z:
            inner = next(n for n in z.namelist() if n.endswith(".gpkg"))
            tmp = gpkg.with_name(gpkg.name + ".partial")
            with z.open(inner) as src, open(tmp, "wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            tmp.replace(gpkg)
    return geojson_features(gpkg, layer="vg250_gem", select=(CODE_KEY, NAME_KEY), where="GF = 4")


def meta(zones: int) -> dict:
    sources = [{"name": GISD.attribution, "licence": GISD.licence, "url": GISD_REPO},
               {"name": BOUNDARIES.attribution, "licence": BOUNDARIES.licence, "url": "https://gdz.bkg.bund.de"}]
    return index_meta(nations={NATION: ("Germany", zones)}, indicators=INDICATORS, decile_note=DECILE_NOTE,
                      coverage_note=COVERAGE_NOTE, sources=sources)


def build_zones(out_dir: Path) -> dict:
    gisd = read_gisd(fetch(GISD))
    names = {code: short_name(name) for code, (name, _) in gisd.items()}
    data = zone_data(NATION, names, ranked(gisd))
    return write_zones(out_dir, boundaries(), data, CODE_KEY, NAME_KEY, lambda counts: meta(counts[NATION]))

