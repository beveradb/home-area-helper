"""Figures only some regions have, as ``city_extras()`` in a region's module gives them."""

from __future__ import annotations

import csv
import datetime as dt
import io
import logging
import zipfile
from collections import Counter
from pathlib import Path

import numpy as np
from pyproj import Transformer

from ..sources import Source, fetch
from .build import LABELS, Extra, Side
from .towns import Town

log = logging.getLogger(__name__)

MIN_SALES = 20
PRICES = "http://prod1.publicdata.landregistry.gov.uk.s3-website-eu-west-1.amazonaws.com/pp-{year}.csv"


def price_file(year: int) -> Source:
    return Source(key=f"prices/gb/pp-{year}.csv", url=PRICES.format(year=year), licence="OGL v3; address data for price information services",
                  attribution="HM Land Registry Price Paid Data")


def postcode_points(codepoint_zip: Path) -> dict[str, tuple[float, float]]:
    """``{"PE11QL": (lon, lat)}`` for every postcode in Code-Point Open."""
    to_wgs = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    codes, e, n = [], [], []
    with zipfile.ZipFile(codepoint_zip) as z:
        for name in z.namelist():
            if name.startswith("Data/CSV/") and name.endswith(".csv"):
                for r in csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8")):
                    if float(r[2]) > 0 and float(r[3]) > 0:  # quality 90 rows have no coordinates
                        codes.append(r[0].replace(" ", ""))
                        e.append(float(r[2]))
                        n.append(float(r[3]))
    lon, lat = to_wgs.transform(np.array(e), np.array(n))
    return dict(zip(codes, zip(lon.tolist(), lat.tolist())))


#: Land Registry's property types ("O", other, is offices, garages and the like: left out of a type's own price)
TYPES = {"F": "flat", "T": "terraced", "S": "semi", "D": "detached"}
HOME_TYPES = [
    {"id": "flat", "label": "Flat", "price": "Typical flat price"},
    {"id": "terraced", "label": "Terraced house", "price": "Typical terraced house price"},
    {"id": "semi", "label": "Semi-detached house", "price": "Typical semi-detached house price"},
    {"id": "detached", "label": "Detached house", "price": "Typical detached house price"},
]


def town_prices_by_type(files: list[Path], points: dict[str, tuple[float, float]], towns: list[Town]) -> list[dict[str, int]]:
    """The middle price of each town's ordinary sales in the last twelve whole months before the
    newest month on file, of every type together ("all") and of each type of home. A figure needs
    ``MIN_SALES``."""
    import shapely
    from shapely import STRtree

    # price, date, postcode, type; category A is an ordinary sale at the full market price, D a deleted record
    sales: list[tuple[int, str, str, str]] = []
    for f in files:
        with open(f, encoding="utf-8", newline="") as fh:
            sales += [(int(r[1]), r[2][:7], r[3].replace(" ", ""), r[4]) for r in csv.reader(fh) if r[14] == "A" and r[15] != "D"]
    if not sales:
        raise ValueError("no sales in the price files")
    newest = dt.date.fromisoformat(max(s[1] for s in sales) + "-01")
    first = f"{newest.year - 1}-{newest.month:02d}"
    kept = [(p, points[pc], kind) for p, m, pc, kind in sales if first <= m < newest.strftime("%Y-%m") and pc in points]
    out: list[dict[str, int]] = [{} for _ in towns]
    if not kept:
        return out
    price = np.array([p for p, _, _ in kept])
    kind = np.array([TYPES.get(k, "") for _, _, k in kept])
    which, where = STRtree([t.outline for t in towns]).query(shapely.points([at for _, at, _ in kept]), predicate="within")
    for t in set(where.tolist()):
        mine = which[where == t]
        for name, sold in [("all", mine), *((ty, mine[kind[mine] == ty]) for ty in TYPES.values())]:
            if len(sold) >= MIN_SALES:
                out[t][name] = int(round(float(np.median(price[sold])), -3))
    log.info("prices: %d sales from %s, %d of %d towns have a figure", len(kept), first, sum("all" in v for v in out), len(towns))
    return out


def town_prices(files: list[Path], points: dict[str, tuple[float, float]], towns: list[Town]) -> list[int | None]:
    """Every type together: None for a town with fewer than ``MIN_SALES``."""
    return [v.get("all") for v in town_prices_by_type(files, points, towns)]


OFCOM = Source(
    key="broadband/gb/202607-fixed-broadband-coverage.zip",
    url="https://www.ofcom.org.uk/siteassets/resources/documents/research-and-data/multi-sector/infrastructure-research/"
        "connected-nations-2026/202607-fixed-broadband-coverage.zip?v=429140",
    licence="Reproduced free of charge with acknowledgement (Ofcom copyright page)",
    attribution="Ofcom, Connected Nations 2026",
    manual="Ofcom's site refuses scripted downloads. Open its \"Data downloads\" page for the newest Connected Nations "
           "in a browser, download \"Fixed broadband coverage\", and `hah cloud cache push broadband/gb`.",
)


def town_gigabit(coverage: Path, points: dict[str, tuple[float, float]], towns: list[Town]) -> list[float | None]:
    """The share of each town's premises where a gigabit connection can be ordered: the mean of its
    postcodes (about 17 premises each; Ofcom gives no count to weigh them by)."""
    import shapely
    from shapely import STRtree

    at, share = [], []
    with zipfile.ZipFile(coverage) as outer:
        name = next(n for n in outer.namelist() if "postcode_coverage" in n)
        with zipfile.ZipFile(io.BytesIO(outer.read(name))) as z:
            for f in z.namelist():
                # (postcode_res_files/ holds the same postcodes again, counting homes alone)
                if not (f.startswith("postcode_files/") and f.endswith(".csv")):
                    continue
                for r in csv.DictReader(io.TextIOWrapper(z.open(f), encoding="utf-8-sig")):
                    v, p = r["Gigabit availability (% premises)"], points.get(r["postcode"])
                    if v and p:
                        at.append(p)
                        share.append(float(v) / 100)
    which, where = STRtree([t.outline for t in towns]).query(shapely.points(at), predicate="within")
    total = np.bincount(where, weights=np.array(share)[which], minlength=len(towns))
    n = np.bincount(where, minlength=len(towns))
    log.info("gigabit: %d postcodes, %d of %d towns have a figure", len(at), int((n > 0).sum()), len(towns))
    return [round(float(a / b), 3) if b else None for a, b in zip(total, n)]


def ofcom_gigabit(codepoint: Source) -> Extra:
    return Extra(
        "gigabit", LABELS["gigabit"], "share", None,
        "The share of homes and businesses that could order a connection of 1,000 megabits a second, in July 2026. "
        "Most of it is full fibre; it also counts Virgin Media’s cable, which Ofcom doesn’t separate below a whole council.",
        {"text": "Broadband: © Ofcom, Connected Nations 2026, fixed broadband coverage by postcode",
         "url": "https://www.ofcom.org.uk/phones-and-broadband/coverage-and-speeds/connected-nations-2026/data-downloads-2026"},
        [0.5, 0.75, 0.9], lambda towns: town_gigabit(fetch(OFCOM), postcode_points(fetch(codepoint)), towns))


def price_files() -> list[Path]:
    year = dt.date.today().year
    # this year's file is replaced each month; January's may not be there yet
    files = [fetch(price_file(y), max_age_days=25) for y in (year - 1, year - 2)]
    try:
        files.append(fetch(price_file(year), max_age_days=25))
    except Exception as e:  # noqa: BLE001 - the year before still makes twelve months
        log.warning("no price file for %d yet (%s)", year, e)
    return files


TYPES_HOW = "The middle price of the homes of that type sold in the town over twelve months. No figure where fewer than 20 sold."


def land_registry_prices(codepoint: Source) -> Extra:
    found: dict[int, list[dict[str, int]]] = {}  # read once for both files

    def by_type(towns: list[Town]) -> list[dict[str, int]]:
        if id(towns) not in found:
            found[id(towns)] = town_prices_by_type(price_files(), postcode_points(fetch(codepoint)), towns)
        return found[id(towns)]

    def values(towns: list[Town]) -> list[int | None]:
        return [v.get("all") for v in by_type(towns)]

    def types(towns: list[Town]) -> list[dict[str, int]]:
        return [{k: p for k, p in v.items() if k != "all"} for v in by_type(towns)]

    return Extra(
        "price", LABELS["price"], "money", "GBP",
        "The middle price of the homes sold in the town over twelve months, of every type and size. England and Wales only: "
        "Scotland’s sales aren’t published openly. No figure where fewer than 20 homes sold.",
        {"text": f"Contains HM Land Registry data © Crown copyright and database right {dt.date.today().year}. "
                 "This data is licensed under the Open Government Licence v3.0.",
         "url": "https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads"},
        [150_000, 200_000, 250_000, 300_000, 400_000, 500_000, 750_000], values,
        Side("prices.json", {"of": "price", "how": TYPES_HOW, "types": HOME_TYPES}, types))
