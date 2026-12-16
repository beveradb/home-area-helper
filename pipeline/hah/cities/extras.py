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
from .build import LABELS, Extra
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


def town_prices(files: list[Path], points: dict[str, tuple[float, float]], towns: list[Town]) -> list[int | None]:
    """The middle price of each town's ordinary sales in the last twelve whole months before the
    newest month on file. None for a town with fewer than ``MIN_SALES``."""
    import shapely
    from shapely import STRtree

    # price, date, postcode; category A is an ordinary sale at the full market price, D a deleted record
    sales: list[tuple[int, str, str]] = []
    for f in files:
        with open(f, encoding="utf-8", newline="") as fh:
            sales += [(int(r[1]), r[2][:7], r[3].replace(" ", "")) for r in csv.reader(fh) if r[14] == "A" and r[15] != "D"]
    if not sales:
        raise ValueError("no sales in the price files")
    newest = dt.date.fromisoformat(max(m for _, m, _ in sales) + "-01")
    first = f"{newest.year - 1}-{newest.month:02d}"
    kept = [(p, points[pc]) for p, m, pc in sales if first <= m < newest.strftime("%Y-%m") and pc in points]
    out: list[int | None] = [None] * len(towns)
    if not kept:
        return out
    price = np.array([p for p, _ in kept])
    which, where = STRtree([t.outline for t in towns]).query(shapely.points([at for _, at in kept]), predicate="within")
    for t, n in Counter(where.tolist()).items():
        if n >= MIN_SALES:
            out[t] = int(round(float(np.median(price[which[where == t]])), -3))
    log.info("prices: %d sales from %s, %d of %d towns have a figure", len(kept), first, sum(v is not None for v in out), len(towns))
    return out


def land_registry_prices(codepoint: Source) -> Extra:
    def values(towns: list[Town]) -> list[int | None]:
        year = dt.date.today().year
        # this year's file is replaced each month; January's may not be there yet
        files = [fetch(price_file(y), max_age_days=25) for y in (year - 1, year - 2)]
        try:
            files.append(fetch(price_file(year), max_age_days=25))
        except Exception as e:  # noqa: BLE001 - the year before still makes twelve months
            log.warning("no price file for %d yet (%s)", year, e)
        return town_prices(files, postcode_points(fetch(codepoint)), towns)

    return Extra(
        "price", LABELS["price"], "money", "GBP",
        "The middle price of the homes sold in the town over twelve months, of every type and size. England and Wales only: "
        "Scotland’s sales aren’t published openly. No figure where fewer than 20 homes sold.",
        {"text": f"Contains HM Land Registry data © Crown copyright and database right {dt.date.today().year}. "
                 "This data is licensed under the Open Government Licence v3.0.",
         "url": "https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads"},
        [150_000, 200_000, 250_000, 300_000, 400_000, 500_000, 750_000], values)
