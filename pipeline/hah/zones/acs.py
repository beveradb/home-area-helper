"""homearea.info's own economic-hardship index for US census block groups.

Built from the American Community Survey 5-year estimates because no published US index is
both redistributable and free of protected characteristics (see docs/roadmap/05-new-regions.md).
It is our index: never call it "ADI".

Method (ported from the validated prototype, ``hah-data-cache/us/acs-prototype``):

1. Ten measures per block group, each oriented so that higher means more hardship (``CORE``).
   A rate whose denominator is zero, or whose cells are suppressed, is *missing*, not zero.
2. Block groups with fewer than ``MIN_POP`` people or ``MIN_HH`` households, or with more than
   ``MAX_MISSING`` missing measures, get no score.
3. A missing measure takes its census tract's value, or else the state median.
4. Each measure becomes a z-score across the state's scored block groups, clipped to
   ±``WINSOR``; the score is their plain mean (equal weights).
5. Deciles by rank within the state, ``10 - floor(10 * i / n)`` with ties broken by GEOID:
   **10 = least hardship**, as every zone indicator in this project.

No ingredient is a protected class (no race, age, disability, family status or language).

Source: the ACS "table-based summary file": one national pipe-delimited file per table,
estimate and margin columns side by side, every geography in one file. The Census API would be
simpler but needs a key. Files are cached whole (about 680 MB for the eleven tables) and read
as a stream, keeping only the state's block-group and tract rows.
"""

from __future__ import annotations

import json
import subprocess
import warnings
from collections.abc import Iterator
from pathlib import Path

import numpy as np

from ..sources import Source, cache_dir, fetch
from .canonical import ZoneData

VINTAGE = 2024
PERIOD = f"{VINTAGE - 4}–{VINTAGE}"
ACS_URL = ("https://www2.census.gov/programs-surveys/acs/summary_file/{vintage}/table-based-SF/data/5YRData/"
           "acsdt5y{vintage}-{table}.dat")
BOUNDARY_URL = "https://www2.census.gov/geo/tiger/GENZ{vintage}/shp/cb_{vintage}_{state}_bg_500k.zip"
CENSUS_LICENCE = "US government work (public domain)"

# total population, households, poverty ratio, median household income, employment status,
# educational attainment, food stamps/SNAP, occupants per room, vehicles, internet, health insurance
TABLES = ["b01003", "b25003", "c17002", "b19013", "b23025", "b15003", "b22010", "b25014", "b25044", "b28002", "b27010"]
CORE = ["pov150", "medinc", "unemp", "nohs", "noba", "snap", "crowd", "noveh", "nointernet", "unins"]
MIN_POP, MIN_HH, MAX_MISSING = 100, 30, 2
WINSOR = 3.0
_JAM = -100000000  # ACS "jam" values (-666666666, -222222222, ...) mean no estimate

BLOCK_GROUP, TRACT = "1500000US", "1400000US"


def acs_source(table: str) -> Source:
    return Source(
        key=f"us/acs/acsdt5y{VINTAGE}-{table}.dat",
        url=ACS_URL.format(vintage=VINTAGE, table=table),
        licence=CENSUS_LICENCE,
        attribution=f"U.S. Census Bureau, {PERIOD} American Community Survey 5-Year Estimates, table {table.upper()}",
    )


def boundary_source(state_fips: str) -> Source:
    return Source(
        key=f"us/cb_{VINTAGE}_{state_fips}_bg_500k.zip",
        url=BOUNDARY_URL.format(vintage=VINTAGE, state=state_fips),
        licence=CENSUS_LICENCE,
        attribution=f"U.S. Census Bureau, {VINTAGE} Cartographic Boundary Files (block groups)",
    )


def _read_table(path: Path, prefixes: tuple[str, ...]) -> tuple[list[str], dict[str, dict[str, float]]]:
    """The estimate columns of one table for rows whose GEO_ID starts with a prefix."""
    rows: dict[str, dict[str, float]] = {}
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("|")
        keep = [(i, c) for i, c in enumerate(header) if "_E" in c]
        for line in f:
            if not line.startswith(prefixes):
                continue
            cells = line.rstrip("\n").split("|")
            row = {}
            for i, c in keep:
                try:
                    row[c] = float(cells[i])
                except (ValueError, IndexError):
                    row[c] = float("nan")
            rows[cells[0]] = row
    return [c for _, c in keep], rows


def load(state_fips: str) -> tuple[list[str], dict[str, np.ndarray]]:
    """Every estimate cell of ``TABLES`` for the state's block groups and tracts.

    Returns the GEO_IDs (sorted) and one float array per cell, NaN where there is no estimate.
    """
    prefixes = (BLOCK_GROUP + state_fips, TRACT + state_fips)
    tables = [_read_table(fetch(acs_source(t)), prefixes) for t in TABLES]
    ids = sorted({g for _, rows in tables for g in rows})
    cols: dict[str, np.ndarray] = {}
    for names, rows in tables:
        for c in names:
            a = np.array([rows[g][c] if g in rows else np.nan for g in ids], dtype=np.float64)
            a[a <= _JAM] = np.nan
            cols[c] = a
    return ids, cols


def _ratio(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.clip(num / np.where(den > 0, den, np.nan), 0, 1)


def indicators(d: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Population, households and the ten ``CORE`` measures (higher = more hardship).

    Cells absent from ``d`` count as missing, so a single measure can be computed alone.
    """
    n = len(next(iter(d.values())))
    nan = np.full(n, np.nan)

    def cell(table: str, i: int) -> np.ndarray:
        a = np.asarray(d.get(f"{table}_E{i:03d}", nan), dtype=np.float64)
        return np.where(a > _JAM, a, np.nan)

    def total(table: str, idx) -> np.ndarray:
        return sum(cell(table, i) for i in idx)

    income = cell("B19013", 1)  # 250001 is the top code and 2499 the bottom code: both are values
    with np.errstate(invalid="ignore", divide="ignore"):
        medinc = -np.log(np.where(income > 0, income, np.nan))
    return {
        "pop": cell("B01003", 1),
        "hh": cell("B25003", 1),
        "pov150": _ratio(total("C17002", [2, 3, 4, 5]), cell("C17002", 1)),  # income under 1.5x the poverty line
        "medinc": medinc,
        "unemp": _ratio(cell("B23025", 5), cell("B23025", 3)),  # of the civilian labour force
        "nohs": _ratio(total("B15003", range(2, 17)), cell("B15003", 1)),  # adults 25+ without a high-school diploma
        "noba": 1 - _ratio(total("B15003", range(22, 26)), cell("B15003", 1)),  # ... without a bachelor's degree
        "snap": _ratio(cell("B22010", 2), cell("B22010", 1)),  # households receiving food assistance
        "crowd": _ratio(total("B25014", [5, 6, 7, 11, 12, 13]), cell("B25014", 1)),  # more than one person per room
        "noveh": _ratio(total("B25044", [3, 10]), cell("B25044", 1)),  # households without a vehicle
        "nointernet": 1 - _ratio(cell("B28002", 2), cell("B28002", 1)),  # households without an internet subscription
        "unins": _ratio(total("B27010", [33, 50]), total("B27010", [18, 34])),  # ages 19-64 without health insurance
    }


def scores(bg_ids: list[str], x_bg: dict[str, np.ndarray], tr_ids: list[str], x_tr: dict[str, np.ndarray]) -> dict[str, float]:
    """Hardship score per scored block group (GEOID -> mean clipped z-score; higher = more hardship)."""
    eligible = (x_bg["pop"] >= MIN_POP) & (x_bg["hh"] >= MIN_HH)
    raw = np.column_stack([x_bg[v] for v in CORE])[eligible]
    ids = [g for g, e in zip(bg_ids, eligible) if e]
    ok = np.isnan(raw).sum(axis=1) <= MAX_MISSING
    raw = raw[ok]
    ids = [g for g, k in zip(ids, ok) if k]
    if not ids:
        return {}
    tract_row = {g: i for i, g in enumerate(tr_ids)}
    tr = np.column_stack([x_tr[v] for v in CORE]) if tr_ids else np.zeros((0, len(CORE)))
    from_tract = np.array([tr[tract_row[g[:11]]] if g[:11] in tract_row else np.full(len(CORE), np.nan) for g in ids])
    filled = np.where(np.isnan(raw), from_tract, raw)
    with np.errstate(invalid="ignore", divide="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # a measure nobody reports is all-NaN
        median = np.nanmedian(raw, axis=0)  # of the stated values, before any imputation
        filled = np.where(np.isnan(filled), median, filled)
        z = np.clip((filled - np.nanmean(filled, axis=0)) / np.nanstd(filled, axis=0), -WINSOR, WINSOR)
        score = np.nanmean(z, axis=1)
    return {g: float(s) for g, s in zip(ids, score) if np.isfinite(s)}


def deciles(score: dict[str, float]) -> dict[str, int]:
    """Equal-count deciles, 10 = least hardship; equal scores are ordered by GEOID."""
    order = sorted(score, key=lambda g: (score[g], g))
    n = len(order)
    return {g: 10 - (i * 10 // n) for i, g in enumerate(order)}


def acs_scores(state_fips: str) -> dict[str, float]:
    """Hardship scores for a state's block groups, keyed by 12-digit GEOID."""
    geo_ids, cols = load(state_fips)
    x = indicators(cols) if geo_ids else {}
    bg = np.array([g.startswith(BLOCK_GROUP) for g in geo_ids], dtype=bool)
    tr = np.array([g.startswith(TRACT) for g in geo_ids], dtype=bool)
    return scores(
        [g[len(BLOCK_GROUP):] for g, m in zip(geo_ids, bg) if m], {k: v[bg] for k, v in x.items()},
        [g[len(TRACT):] for g, m in zip(geo_ids, tr) if m], {k: v[tr] for k, v in x.items()},
    )


def block_group_name(geoid: str) -> str:
    """'450190021031' -> 'Block group 1, tract 21.03' (block groups have no names of their own)."""
    number, suffix = int(geoid[5:9]), geoid[9:11]
    return f"Block group {geoid[11]}, tract {number}" + ("" if suffix == "00" else f".{suffix}")


def acs_index(state_fips: str, nation: str) -> dict[str, ZoneData]:
    """The index as zone data: one ``overall`` decile per scored block group of the state.

    ``nation`` is the code the zones carry in the tileset and manifest (e.g. ``"sc"``).
    Unscored block groups (too few people, or too little data) are absent.
    """
    return {
        g: ZoneData(code=g, name=block_group_name(g), nation=nation, deciles={"overall": d})
        for g, d in deciles(acs_scores(state_fips)).items()
    }


def iter_block_groups(state_fips: str, *, refresh: bool = False) -> Iterator[dict]:
    """The state's block-group boundaries as WGS84 GeoJSON features with a ``GEOID`` property
    (Census cartographic boundary file, 1:500,000, converted once with ogr2ogr and cached)."""
    zipped = fetch(boundary_source(state_fips))
    dest = cache_dir() / f"us/cb_{VINTAGE}_{state_fips}_bg_500k.geojsonseq"
    if refresh or not dest.exists() or dest.stat().st_size == 0 or dest.stat().st_mtime < zipped.stat().st_mtime:
        tmp = dest.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        subprocess.run(
            ["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), f"/vsizip/{zipped}/{zipped.stem}.shp",
             "-t_srs", "EPSG:4326", "-ct_opt", "WARN_ABOUT_DIFFERENT_COORD_OP=NO",  # NAD83 to WGS84: about a metre
             "-select", "GEOID", "-lco", "COORDINATE_PRECISION=6"],
            check=True,
        )
        tmp.replace(dest)
    with open(dest) as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                yield json.loads(line)


# Wording for the index, published in the manifest. It describes the measure and avoids
# calling places or people "best" and "worst".
HARDSHIP_LEVELS = [
    {"value": 0, "label": "Any", "short": "Any"},
    {"value": 4, "label": "Avoid the highest 30%", "short": "Not top 30%"},
    {"value": 6, "label": "Lower half", "short": "Lower half"},
    {"value": 8, "label": "Lowest 30%", "short": "Lowest 30%"},
    {"value": 10, "label": "Lowest 10%", "short": "Lowest 10%"},
]


def hardship_meta(nation: str, state_name: str, zones: int, sources: list[dict]) -> dict:
    """``zones-meta.json`` for a state whose only indicator is this index."""
    from .build import MAX_ZOOM, MIN_ZOOM

    return {
        "layer": "zones",
        "minzoom": MIN_ZOOM,
        "maxzoom": MAX_ZOOM,
        "indicators": [{
            "id": "overall",
            "label": "Economic hardship",
            "nations": {nation: f"homearea.info index from ACS {PERIOD}"},
            "featured": True,
            "words": {
                "chip": "Hardship",
                "help": "Ten Census survey measures of an area's economic circumstances (income, poverty, "
                "unemployment, education, food assistance, crowded housing, and access to a car, internet and "
                f"health insurance), weighted equally. Areas are compared with the rest of {state_name}. "
                "Survey estimates for small areas are approximate.",
                "levels": [dict(level) for level in HARDSHIP_LEVELS],
                "ends": ["Anywhere", "Only the lowest-hardship areas"],
                "scale": ["Most hardship", "Least hardship"],
            },
        }],
        "nations": {nation: {"name": state_name, "zones": zones}},
        "decileNote": f"Ranked among {state_name} census block groups: 1 is the tenth with the most economic "
        "hardship, 10 the least.",
        "coverageNote": f"Economic hardship is only measured inside {state_name}. Places over the state line are "
        "left out when you use it.",
        "sources": sources,
    }
