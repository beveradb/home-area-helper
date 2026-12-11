"""Shared parts for a country's neighbourhood measure (2026-12-08): ranking values into deciles,
joining them to boundaries, and the ``zones-meta.json`` every reader writes. A country's own
reader (``zones/<country>.py``) names its indicators and reads its files; this does the rest.
``leefbaarometer.py`` (the Netherlands) and ``acs.py`` (US states) were written before it and
keep their own copies of the words.

Every value becomes a decile 1-10 ranked within the country (or the part of it that has its own
index), **10 the best-off tenth**. An index that publishes its own deciles keeps them (turned
round when its 1 is the best-off); one that publishes scores or ranks is ranked here.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from .canonical import CANONICAL, ZoneData

LEVELS = [
    {"value": 0, "label": "Any", "short": "Any"},
    {"value": 4, "label": "Avoid the worst 30%", "short": "Top 70%"},
    {"value": 6, "label": "Better half", "short": "Top half"},
    {"value": 8, "label": "Best 30%", "short": "Top 30%"},
    {"value": 10, "label": "Best 10%", "short": "Top 10%"},
]
#: for a measure of hardship, as the US states' index words it: it describes the measure, and
#: calls no place or people "best" or "worst"
HARDSHIP_LEVELS = [
    {"value": 0, "label": "Any", "short": "Any"},
    {"value": 4, "label": "Avoid the highest 30%", "short": "Not top 30%"},
    {"value": 6, "label": "Lower half", "short": "Lower half"},
    {"value": 8, "label": "Lowest 30%", "short": "Lowest 30%"},
    {"value": 10, "label": "Lowest 10%", "short": "Lowest 10%"},
]
#: for a plain income figure (Norway, Belgium)
INCOME_LEVELS = [
    {"value": 0, "label": "Any", "short": "Any"},
    {"value": 4, "label": "Avoid the lowest 30%", "short": "Not lowest 30%"},
    {"value": 6, "label": "Upper half", "short": "Upper half"},
    {"value": 8, "label": "Highest 30%", "short": "Highest 30%"},
    {"value": 10, "label": "Highest 10%", "short": "Highest 10%"},
]


@dataclass(frozen=True)
class Indicator:
    """One filter the region offers: a canonical id (``canonical.CANONICAL``), the label shown,
    what its publisher calls it, and a sentence or two saying what it measures."""

    id: str
    label: str
    source: str
    help: str
    featured: bool = False
    chip: str | None = None
    #: the two ends of its scale, worst first
    scale: tuple[str, str] = ("Worst", "Best")
    ends: tuple[str, str] = ("Anywhere", "Only the best areas")
    #: its own words for the levels (HARDSHIP_LEVELS, INCOME_LEVELS), else LEVELS
    levels: tuple[dict, ...] | None = None
    #: a short reminder shown beside the filter while it is in use, when the publisher's single
    #: score counts a protected characteristic (disability, family status, age, ethnicity,
    #: language, religion, sex): names those ingredients and says why to be careful. Andrew,
    #: 2026-12-08: use the published index; at most a subtle caution.
    caution: str | None = None

    def __post_init__(self) -> None:
        if self.id not in CANONICAL:
            raise ValueError(f"unknown indicator {self.id}: add it to zones/canonical.py")


def deciles(values: dict[str, float], *, higher_is_better: bool = True) -> dict[str, int]:
    """Rank ``values`` into deciles 1-10, 10 the best tenth. Equal values share the decile of the
    first of them."""
    order = sorted(values, key=lambda k: values[k] if higher_is_better else -values[k])
    n = len(order)
    out: dict[str, int] = {}
    prev, prev_d = None, 0
    for i, code in enumerate(order):
        v = values[code]
        d = prev_d if v == prev else min(10, (i * 10) // n + 1)
        out[code] = d
        prev, prev_d = v, d
    return out


def number(text) -> float | None:
    """A figure from a statistics office's file, or None for its ways of saying "none": blanks,
    dashes, "NA", "..", "x", "c" (confidential), "s" (suppressed), "nd", "F"."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return None if text != text else float(text)
    t = str(text).strip().replace("−", "-")
    if not t or t.lower() in {"na", "n/a", "nan", "null", "..", "...", "-", "--", "x", "c", "s", "nd", "f", "np", "nc", "ns", "*", "z"}:
        return None
    if "," in t and "." in t:
        # both: the last one is the decimal mark ("1.234,5" is 1234.5; "1,234.5" too)
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    elif "," in t:
        # a comma alone: thousands when three digits follow each one ("1,234"), else the decimal mark ("1,5")
        parts = t.split(",")
        t = "".join(parts) if all(len(p) == 3 for p in parts[1:]) else t.replace(",", ".") if len(parts) == 2 else ""
    try:
        v = float(t)
    except ValueError:
        return None
    return v if v == v and abs(v) != float("inf") else None


def zscores(values: dict[str, float]) -> dict[str, float]:
    """Standardised values (mean 0, standard deviation 1), for an index made of several measures."""
    n = len(values)
    if n < 2:
        return {k: 0.0 for k in values}
    mean = sum(values.values()) / n
    sd = (sum((v - mean) ** 2 for v in values.values()) / n) ** 0.5 or 1.0
    return {k: (v - mean) / sd for k, v in values.items()}


def combine(measures: list[tuple[dict[str, float], bool]], *, at_least: int = 1) -> dict[str, float]:
    """An own index from several measures, as ``acs.py`` makes the US one: each standardised,
    turned so that higher is better, and averaged with equal weights over the measures an area
    has (``at_least`` of them, or it is left out). ``measures``: (values, higher_is_better)."""
    parts = [({k: (v if up else -v) for k, v in zscores(vals).items()}) for vals, up in measures]
    out: dict[str, float] = {}
    for code in set().union(*[p.keys() for p in parts]) if parts else ():
        got = [p[code] for p in parts if code in p]
        if len(got) >= at_least:
            out[code] = sum(got) / len(got)
    return out


def spearman(a: dict[str, float], b: dict[str, float]) -> tuple[float, int]:
    """Spearman's rank correlation over the keys both have (ties share their mean rank), and how many."""
    import math

    keys = sorted(set(a) & set(b))

    def ranks(vals: list[float]) -> list[float]:
        order = sorted(range(len(vals)), key=vals.__getitem__)
        out = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            for k in range(i, j + 1):
                out[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return out

    n = len(keys)
    if n < 2:
        return 0.0, n
    ra, rb = ranks([a[k] for k in keys]), ranks([b[k] for k in keys])
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb, strict=True))
    va, vb = sum((x - ma) ** 2 for x in ra), sum((y - mb) ** 2 for y in rb)
    return (cov / math.sqrt(va * vb) if va and vb else 0.0), n


def zone_data(nation: str, names: dict[str, str], ranked: dict[str, dict[str, int]], *, need: str = "overall") -> dict[str, ZoneData]:
    """``ZoneData`` per area from deciles per indicator (``ranked[indicator][code]``); an area
    without the ``need`` indicator is left out (``need=""`` keeps every area with any)."""
    codes = set(ranked[need]) if need else set().union(*[set(v) for v in ranked.values()])
    zones = {}
    for code in codes:
        z = ZoneData(code=code, name=names.get(code) or code, nation=nation,
                     deciles={ind: vals[code] for ind, vals in ranked.items() if code in vals})
        z.validate()
        zones[code] = z
    return zones


def geojson_features(path: Path | str, *, layer: str | None = None, select: Iterable[str] = (), s_srs: str | None = None,
                     where: str | None = None, cache: Path | None = None) -> Iterator[dict]:
    """A boundary file's features in WGS84, through ``ogr2ogr`` (any format GDAL reads: a
    shapefile in a zip as ``/vsizip/…``, a GeoPackage, GeoJSON), made once into GeoJSON lines
    beside it (or at ``cache``)."""
    if cache is None:
        # named after what was asked for: another selection of the same file gets its own copy
        import hashlib

        asked = hashlib.sha1("|".join([",".join(select), s_srs or "", where or ""]).encode()).hexdigest()[:8]
        cache = path.with_name(path.name + (f".{layer}" if layer else "") + f".{asked}.geojsonseq")
    out = cache
    if not (out.exists() and out.stat().st_size > 0):
        # a str is handed to ogr2ogr as it is ("/vsizip//abs/x.zip/SHP/a.shp": a Path folds the two slashes)
        src = path if isinstance(path, str) else f"/vsizip/{path}" if path.suffix.lower() == ".zip" and not str(path).startswith("/vsizip/") else str(path)
        tmp = out.with_name(out.name + ".partial")
        tmp.unlink(missing_ok=True)  # a run that was stopped leaves one, and ogr2ogr won't write over it
        cmd = ["ogr2ogr", "-f", "GeoJSONSeq", str(tmp), src, *([layer] if layer else []), "-t_srs", "EPSG:4326",
               "-lco", "COORDINATE_PRECISION=6", "-nlt", "PROMOTE_TO_MULTI"]
        if select:
            cmd += ["-select", ",".join(select)]
        if s_srs:
            cmd += ["-s_srs", s_srs]
        if where:
            cmd += ["-where", where]
        subprocess.run(cmd, check=True)
        tmp.replace(out)
    with open(out, encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if line:
                yield json.loads(line)


def index_meta(*, nations: dict[str, tuple[str, int]], indicators: list[Indicator], sources_by_nation: dict[str, dict[str, str]] | None = None,
               decile_note: str, coverage_note: str, sources: list[dict]) -> dict:
    """``zones-meta.json``. ``nations``: code -> (name as written in a sentence, zones written).
    ``sources_by_nation``: where parts of the region have different indices, each one's name for
    each indicator it has (else every nation has every indicator, under ``Indicator.source``)."""
    from .build import MAX_ZOOM, MIN_ZOOM

    def in_nations(ind: Indicator) -> dict[str, str]:
        if sources_by_nation is None:
            return {nat: ind.source for nat in nations}
        return {nat: names[ind.id] for nat, names in sources_by_nation.items() if ind.id in names}

    return {
        "layer": "zones",
        "minzoom": MIN_ZOOM,
        "maxzoom": MAX_ZOOM,
        "indicators": [
            {
                "id": ind.id,
                "label": ind.label,
                "nations": in_nations(ind),
                "featured": ind.featured,
                "words": {"chip": ind.chip or ind.label, "help": ind.help, "levels": [dict(level) for level in (ind.levels or LEVELS)],
                          "ends": list(ind.ends), "scale": list(ind.scale), **({"caution": ind.caution} if ind.caution else {})},
            }
            for ind in indicators if in_nations(ind)
        ],
        "nations": {nat: {"name": name, "zones": n} for nat, (name, n) in nations.items()},
        "decileNote": decile_note,
        "coverageNote": coverage_note,
        "sources": sources,
    }


def write_zones(out_dir: Path, features: Iterable[dict], data: dict[str, ZoneData], code_key: str, name_key: str | None,
                meta_for, *, min_share: float = 0.98) -> dict:
    """Join ``data`` to boundary ``features`` and write ``zones.pmtiles`` and ``zones-meta.json``.
    ``meta_for(counts)`` makes the meta from the zones written per nation. Fails when fewer than
    ``min_share`` of the scored areas found a boundary (the wrong year's boundaries, usually)."""
    from .build import join_features, write_pmtiles

    out_dir.mkdir(parents=True, exist_ok=True)
    counts = write_pmtiles(join_features(features, data, code_key, name_key), out_dir / "zones.pmtiles")
    wrote = sum(counts.values())
    if wrote < min_share * len(data):
        raise RuntimeError(f"zones missing boundaries: wrote {wrote} of {len(data)} scored areas")
    meta = meta_for(counts)
    (out_dir / "zones-meta.json").write_text(json.dumps(meta, indent=1))
    return meta
