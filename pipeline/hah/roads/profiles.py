"""Which OSM ways each travel mode may use, in which directions, and how fast (free-flow).

The engine scales free-flow edge times by a per-class factor from the region manifest, so
peak-hour driving and similar tuning happens without rebuilding tiles. Road classes are
stored per edge; bit 0x80 marks a low speed limit (<= 30 mph), a proxy for urban streets.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MODES = ("walk", "cycle", "drive")

# Edge road classes (u8, low 7 bits)
CLASSES = {
    "motorway": 0,
    "trunk": 1,
    "primary": 2,
    "secondary": 3,
    "tertiary": 4,
    "unclassified": 5,
    "residential": 6,
    "living_street": 7,
    "service": 8,
    "link": 9,
    "footway": 10,
    "cycleway": 11,
    "steps": 12,
    "track": 13,
}
URBAN_BIT = 0x80

_HIGHWAY_CLASS = {
    "motorway": "motorway", "trunk": "trunk", "primary": "primary", "secondary": "secondary",
    "tertiary": "tertiary", "unclassified": "unclassified", "road": "unclassified",
    "residential": "residential", "living_street": "living_street", "service": "service",
    "motorway_link": "link", "trunk_link": "link", "primary_link": "link",
    "secondary_link": "link", "tertiary_link": "link",
    "footway": "footway", "path": "footway", "pedestrian": "footway", "corridor": "footway",
    "cycleway": "cycleway", "steps": "steps", "track": "track", "bridleway": "track",
}

# Free-flow drive speeds by highway type when maxspeed is missing (km/h), per country profile.
# "gb" is tuned against reference isochrones (docs/ACCURACY.md): don't edit it for another
# country, add a profile. "us" is untuned: typical posted limits (65, 55, 45, 40, 35, 30 and
# 25 mph), not yet measured against anything.
_DRIVE_DEFAULT_KMH = {
    "motorway": 112, "trunk": 90, "primary": 80, "secondary": 65, "tertiary": 55,
    "unclassified": 45, "road": 40, "residential": 30, "living_street": 10, "service": 15,
    "motorway_link": 65, "trunk_link": 55, "primary_link": 45, "secondary_link": 40, "tertiary_link": 35,
}
_DRIVE_DEFAULT_KMH_US = {
    "motorway": 105, "trunk": 90, "primary": 72, "secondary": 64, "tertiary": 56,
    "unclassified": 48, "road": 40, "residential": 40, "living_street": 16, "service": 16,
    "motorway_link": 64, "trunk_link": 56, "primary_link": 48, "secondary_link": 40, "tertiary_link": 32,
}
# The Netherlands: untuned. Motorways 100 by day (the limit since 2020; 130 at night on many),
# "N" roads 80, 30 in most residential streets, a woonerf at walking pace.
_DRIVE_DEFAULT_KMH_NL = {
    "motorway": 100, "trunk": 85, "primary": 80, "secondary": 70, "tertiary": 60,
    "unclassified": 60, "road": 50, "residential": 30, "living_street": 15, "service": 15,
    "motorway_link": 70, "trunk_link": 60, "primary_link": 50, "secondary_link": 45, "tertiary_link": 40,
}
DRIVE_DEFAULTS_KMH = {"gb": _DRIVE_DEFAULT_KMH, "us": _DRIVE_DEFAULT_KMH_US, "nl": _DRIVE_DEFAULT_KMH_NL}
# Implied limits a profile understands (``maxspeed=NL:urban``; OSM wiki "Default speed limits").
# NL motorways are 100 km/h from 06:00 to 19:00: the daytime figure, as for the default.
IMPLIED_KMH = {
    "nl": {"nl:urban": 50, "nl:rural": 80, "nl:trunk": 100, "nl:motorway": 100, "nl:zone30": 30,
           "nl:zone60": 60, "nl:living_street": 15},
}
PROFILES = tuple(DRIVE_DEFAULTS_KMH)
_DRIVABLE = set(_DRIVE_DEFAULT_KMH)


_LIMIT_CAP = 1.25  # a posted limit counts up to this multiple of the class default


def drive_max_ms(profile: str = "gb") -> float:
    """The drive graph's top speed in m/s, published in the manifest (``roads.drive.maxSpeedMs``).

    GB keeps the figure it has always published (the motorway default). Other profiles publish
    the true ceiling: the fastest class default times the cap on posted limits, so no edge is
    faster than it.
    """
    top = max(DRIVE_DEFAULTS_KMH[profile].values())
    return (top if profile == "gb" else top * _LIMIT_CAP) / 3.6

WALK_MS = 1.34  # 4.8 km/h
CYCLE_MS = 4.4  # ~16 km/h

_NO = {"no", "private", "discouraged", "use_sidepath"}
_YES = {"yes", "designated", "permissive", "official", "destination", "customers"}
_MPH = 1.609344


@dataclass(frozen=True)
class EdgeRule:
    """How one mode may traverse a way."""

    forward: bool
    backward: bool
    speed_ms: float
    road_class: int


def parse_maxspeed(value: str | None, highway: str, profile: str = "gb") -> float | None:
    """Return a speed limit in km/h, understanding mph, (in the "gb" profile) UK 'national'
    limits and a profile's implied limits (``IMPLIED_KMH``). A limit of zero or less is a tagging mistake and is ignored, like no tag at all."""
    if not value:
        return None
    v = value.strip().lower()
    if v in IMPLIED_KMH.get(profile, {}):
        return float(IMPLIED_KMH[profile][v])
    if profile == "gb":
        if v in ("gb:nsl_single", "uk:nsl_single", "national"):
            return 60 * _MPH if highway not in ("motorway", "motorway_link") else 70 * _MPH
        if v in ("gb:nsl_dual", "uk:nsl_dual", "gb:motorway", "uk:motorway"):
            return 70 * _MPH
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(mph|km/h|kmh|kph)?$", v)
    if not m:
        return None
    n = float(m.group(1))
    if n <= 0:
        return None
    return n * _MPH if m.group(2) == "mph" else n


def _oneway(tags: dict[str, str], key: str = "oneway") -> int:
    """1 forward-only, -1 backward-only, 0 both."""
    v = tags.get(key, "")
    if v in ("yes", "true", "1"):
        return 1
    if v in ("-1", "reverse"):
        return -1
    if key == "oneway" and tags.get("junction") in ("roundabout", "circular") and v != "no":
        return 1
    if key == "oneway" and tags.get("highway") in ("motorway", "motorway_link") and v != "no":
        return 1
    return 0


def _denied(tags: dict[str, str], *keys: str) -> bool:
    """Most specific access tag wins (e.g. foot=yes overrides access=private)."""
    for k in keys:
        if k in tags:
            return tags[k] in _NO
    return False


def rule(mode: str, tags: dict[str, str], profile: str = "gb") -> EdgeRule | None:
    """The rule for ``mode`` on a way with ``tags``, or None if the mode can't use it.

    ``profile`` picks the country conventions: default drive speeds and implied speed limits.
    """
    if profile not in DRIVE_DEFAULTS_KMH:
        raise ValueError(f"unknown profile {profile}: expected one of {PROFILES}")
    hw = tags.get("highway")
    if hw is None or hw not in _HIGHWAY_CLASS or tags.get("area") == "yes":
        return None
    if tags.get("construction") or hw == "construction":
        return None
    cls_name = _HIGHWAY_CLASS[hw]
    limit = parse_maxspeed(tags.get("maxspeed"), hw, profile)
    urban = URBAN_BIT if limit is not None and limit <= 30 * _MPH + 0.1 else 0
    cls = CLASSES[cls_name] | urban

    if mode == "walk":
        if hw in ("motorway", "motorway_link"):
            return None
        if _denied(tags, "foot", "access"):
            return None
        if hw in ("trunk", "trunk_link") and tags.get("foot") not in _YES and tags.get("sidewalk") in ("no", "none"):
            return None  # a trunk road explicitly without a pavement isn't walkable
        ow = _oneway(tags, "oneway:foot")
        return EdgeRule(ow >= 0, ow <= 0, WALK_MS * (0.6 if hw == "steps" else 1.0), cls)

    if mode == "cycle":
        if hw in ("motorway", "motorway_link", "steps"):
            return None
        if hw in ("footway", "pedestrian", "corridor") and tags.get("bicycle") not in _YES:
            return None
        if hw == "path" and tags.get("bicycle") in _NO:
            return None
        if _denied(tags, "bicycle", "vehicle", "access"):
            return None
        ow = 0 if tags.get("oneway:bicycle") == "no" or str(tags.get("cycleway", "")).startswith("opposite") else _oneway(tags)
        speed = CYCLE_MS
        if tags.get("surface") in ("unpaved", "gravel", "dirt", "grass", "ground", "mud", "sand", "fine_gravel", "compacted") or hw in ("track", "bridleway"):
            speed *= 0.75
        return EdgeRule(ow >= 0, ow <= 0, speed, cls)

    if mode == "drive":
        if hw not in _DRIVABLE:
            return None
        if tags.get("service") in ("parking_aisle", "driveway", "drive-through", "emergency_access"):
            return None
        if _denied(tags, "motorcar", "motor_vehicle", "vehicle", "access"):
            return None
        ow = _oneway(tags)
        kmh = DRIVE_DEFAULTS_KMH[profile][hw]
        if limit is not None:
            kmh = min(limit, kmh * _LIMIT_CAP)
        return EdgeRule(ow >= 0, ow <= 0, kmh / 3.6, cls)

    raise ValueError(f"unknown mode {mode}")
