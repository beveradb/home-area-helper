"""Canonical deprivation indicators shared by every region.

Each nation publishes its own index with its own domains. The app filters on these
canonical ids; each nation maps the domains it has onto them. A zone simply lacks the
indicators its nation doesn't publish (e.g. England has no separate "housing" domain,
Scotland has no "environment").

All values are deciles 1-10 where **10 = least deprived**, relative within the zone's own
nation (an England decile 7 and a Scotland decile 7 are not the same thing).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from shapely.geometry.base import BaseGeometry

# A sub-area with its own index: "eng", "wal", "sco" in Great Britain; a US state uses its
# postal code in lower case ("sc"). The GB tables below stay keyed by the three GB codes.
Nation = str

CANONICAL: list[str] = [
    "overall",
    "income",
    "employment",
    "education",
    "health",
    "crime",
    "access",
    "housing",
    "environment",
    "safety",
    "cohesion",
    # Canada's CIMD has four dimensions and no overall score (2026-12-08)
    "vulnerability",
    "dependency",
    "instability",
    "ethnocultural",
]

LABELS: dict[str, str] = {
    "overall": "Overall deprivation",
    "income": "Income",
    "employment": "Employment",
    "education": "Education & skills",
    "health": "Health",
    "crime": "Crime",
    "access": "Access to services",
    "housing": "Housing",
    "environment": "Living environment",
    "safety": "Community safety",
    "cohesion": "Social cohesion",
    "vulnerability": "Situational vulnerability",
    "dependency": "Economic dependency",
    "instability": "Residential instability",
    "ethnocultural": "Ethno-cultural composition",
}

# What each nation calls the domain behind each canonical id (shown in the UI).
NATION_SOURCES: dict[Nation, dict[str, str]] = {
    "eng": {
        "overall": "IMD 2025",
        "income": "Income",
        "employment": "Employment",
        "education": "Education, Skills and Training",
        "health": "Health Deprivation and Disability",
        "crime": "Crime",
        "access": "Barriers to Housing and Services",
        "environment": "Living Environment",
    },
    "wal": {
        "overall": "WIMD 2025",
        "income": "Income",
        "employment": "Employment",
        "education": "Education",
        "health": "Health",
        "access": "Access to services",
        "housing": "Housing",
        "safety": "Community safety",
        "environment": "Physical environment",
    },
    "sco": {
        "overall": "SIMD 2020v2",
        "income": "Income",
        "employment": "Employment",
        "education": "Education, Skills and Training",
        "health": "Health",
        "crime": "Crime",
        "access": "Geographic Access to Services",
        "housing": "Housing",
    },
}

NATION_NAMES: dict[Nation, str] = {"eng": "England", "wal": "Wales", "sco": "Scotland"}


def rank_to_decile(rank: int, total: int) -> int:
    """Convert a rank (1 = most deprived) out of ``total`` into a decile (1 = most deprived)."""
    if not 1 <= rank <= total:
        raise ValueError(f"rank {rank} outside 1..{total}")
    return min(10, -(-rank * 10 // total))  # ceil(rank*10/total)


@dataclass
class ZoneData:
    """Indicator deciles for one statistical zone (no geometry)."""

    code: str
    name: str
    nation: Nation
    deciles: dict[str, int] = field(default_factory=dict)

    def validate(self) -> None:
        for k, v in self.deciles.items():
            if k not in CANONICAL:
                raise ValueError(f"{self.code}: unknown indicator {k}")
            if not 1 <= v <= 10:
                raise ValueError(f"{self.code}: {k} decile {v} out of range")


@dataclass
class Zone(ZoneData):
    geometry: BaseGeometry | None = None
