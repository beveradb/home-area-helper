"""The Netherlands' neighbourhood measure: the Leefbaarometer 3.0 (liveability), 2024 measurement.

Published by the Ministry of the Interior (BZK) under CC0 (``leefbaarometer.nl/page/Opendata``):
a score per buurt (CBS neighbourhood, 2024 boundaries) and five dimension scores. Andrew chose it
(2026-12-05) over an own income index. Version 3.0 left out every indicator about migration
background, age, benefits, household make-up and education ("Leefbaarometer 3.0
Instrumentontwikkeling", Atlas Research, 2021): docs/DATA-SOURCES.md.

The scores file (``Leefbaarometer-scores buurten 2002-2024.csv``) has ``bu_code, bu_naam, jaar,
lbm, afw, fys, onv, soc, vrz, won``: ``lbm`` the score (higher is more liveable), ``afw`` its
difference from the national reference, and the five dimensions each one's part of that
difference. "NA" where a buurt has too few indicators. Every one becomes a decile ranked among
the Netherlands' buurten, 10 the most liveable.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .canonical import ZoneData

NATION = "nl"
YEAR = "2024"

#: canonical id -> (the file's column, the label shown, what the Leefbaarometer calls it)
INDICATORS: dict[str, tuple[str, str, str]] = {
    "overall": ("lbm", "Liveability", "Leefbaarometer 2024"),
    "safety": ("onv", "Nuisance and crime", "Overlast en onveiligheid"),
    "access": ("vrz", "Amenities", "Voorzieningen"),
    "cohesion": ("soc", "Social cohesion", "Sociale samenhang"),
    "housing": ("won", "Housing", "Woningvoorraad"),
    "environment": ("fys", "Physical environment", "Fysieke omgeving"),
}
FEATURED = ("overall", "safety", "access")

# What each measures, from the model's parameters ("Leefbaarometer 3.0 Instrumentontwikkeling",
# figures 5.3 and 5.4: 40 local characteristics, 60 indicators)
HELP = {
    "overall": "The Dutch government's Leefbaarometer: how liveable a neighbourhood is, from 60 measures of its "
    "homes, surroundings, amenities, social cohesion, and nuisance and crime. It leaves out who lives there "
    "(origin, age, income support, education). Neighbourhoods are compared with the rest of the Netherlands.",
    "safety": "The Leefbaarometer's nuisance and crime: violent crime, vandalism, public disorder, and how safe and "
    "free of nuisance residents say it is.",
    "access": "The Leefbaarometer's amenities: how near shops, schools, GPs, hospitals, restaurants, culture and "
    "stations are, and how many jobs can be reached.",
    "cohesion": "The Leefbaarometer's social cohesion: how often people move in and out, how mixed the neighbourhood "
    "is by stage of life, and how many people live there.",
    "housing": "The Leefbaarometer's housing: how big the homes are, how many are detached or semi-detached, "
    "listed or in tall blocks, and overcrowding.",
    "environment": "The Leefbaarometer's physical environment: green space, water and dunes nearby; noise, fine dust, "
    "heat and flood risk; motorways, railways, power lines, industry and road accidents close by.",
}

LEVELS = [
    {"value": 0, "label": "Any", "short": "Any"},
    {"value": 4, "label": "Avoid the worst 30%", "short": "Top 70%"},
    {"value": 6, "label": "Better half", "short": "Top half"},
    {"value": 8, "label": "Best 30%", "short": "Top 30%"},
    {"value": 10, "label": "Best 10%", "short": "Top 10%"},
]


def deciles(values: dict[str, float]) -> dict[str, int]:
    """Rank ``values`` (higher is better) into deciles 1-10, 10 the highest tenth. Equal values
    share the decile of the first of them."""
    order = sorted(values, key=lambda k: values[k])
    n = len(order)
    out: dict[str, int] = {}
    prev, prev_d = None, 0
    for i, code in enumerate(order):
        v = values[code]
        d = prev_d if v == prev else min(10, (i * 10) // n + 1)
        out[code] = d
        prev, prev_d = v, d
    return out


def read_scores(path: Path, year: str = YEAR) -> dict[str, ZoneData]:
    """Every buurt with a ``year`` score, with a decile for its score and each dimension it has."""
    names: dict[str, str] = {}
    raw: dict[str, dict[str, float]] = {k: {} for k in INDICATORS}
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["jaar"] != year:
                continue
            code = r["bu_code"]
            for ind, (col, _label, _source) in INDICATORS.items():
                v = (r.get(col) or "").strip()
                if v and v.upper() != "NA":
                    raw[ind][code] = float(v)
            if code in raw["overall"]:
                names[code] = r["bu_naam"]
    ranked = {ind: deciles({c: v for c, v in vals.items() if c in names}) for ind, vals in raw.items()}
    zones = {}
    for code, name in names.items():
        z = ZoneData(code=code, name=name, nation=NATION,
                     deciles={ind: ranked[ind][code] for ind in INDICATORS if code in ranked[ind]})
        z.validate()
        zones[code] = z
    return zones


def leefbaarometer_meta(zones: int, sources: list[dict]) -> dict:
    """``zones-meta.json`` for the Netherlands."""
    from .build import MAX_ZOOM, MIN_ZOOM

    return {
        "layer": "zones",
        "minzoom": MIN_ZOOM,
        "maxzoom": MAX_ZOOM,
        "indicators": [
            {
                "id": ind,
                "label": label,
                "nations": {NATION: source},
                "featured": ind in FEATURED,
                "words": {
                    "chip": label,
                    "help": HELP[ind],
                    "levels": [dict(level) for level in LEVELS],
                    "ends": ["Anywhere", "Only the most liveable areas" if ind == "overall" else "Only the best areas"],
                    "scale": ["Least liveable", "Most liveable"] if ind == "overall" else ["Worst", "Best"],
                },
            }
            for ind, (_col, label, source) in INDICATORS.items()
        ],
        "nations": {NATION: {"name": "the Netherlands", "zones": zones}},
        "decileNote": "Ranked among the Netherlands' neighbourhoods (CBS buurten) on the Leefbaarometer 2024: "
        "1 is the least liveable tenth, 10 the most.",
        "coverageNote": "The Leefbaarometer covers the Netherlands only, and not every neighbourhood: one with too "
        "few homes or measures has no score and is left out when you use it.",
        "sources": sources,
    }
