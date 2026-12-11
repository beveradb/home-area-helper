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


def _metric(motorway: int, rural: int, urban: int = 50, residential: int = 40) -> dict[str, int]:
    """Untuned defaults for a country from its three general limits (motorway, open road, built-up)
    in km/h: what a road of each kind is usually posted at, a step below the general limit as roads
    get smaller."""
    return {
        "motorway": motorway, "trunk": min(motorway, rural + 10) if motorway > rural else rural, "primary": rural - 10,
        "secondary": rural - 20, "tertiary": max(urban, rural - 30), "unclassified": max(urban, rural - 40), "road": urban,
        "residential": residential, "living_street": 15, "service": 15,
        "motorway_link": 70, "trunk_link": 60, "primary_link": 50, "secondary_link": 45, "tertiary_link": 40,
    }


# Countries added 2026-12-08, all untuned (docs/ACCURACY.md): general limits from each country's
# road rules. Ireland: motorways 120, national roads 100, regional and local 80 (rural local roads
# 60 since 2025), built-up 50. Australia: 110 on rural freeways (100 urban), 100 the open-road
# limit, 50 built-up; stepped down by ``_metric``, untagged trunk roads default to 110 and primary
# roads to 90 (no class defaults to 100). New Zealand: 100 open road and motorways, 50 urban. Canada: 100 on freeways (110 in
# places), 80 rural, 50 urban.
DRIVE_DEFAULTS_KMH = {
    "gb": _DRIVE_DEFAULT_KMH, "us": _DRIVE_DEFAULT_KMH_US, "nl": _DRIVE_DEFAULT_KMH_NL,
    "ie": _metric(120, 100, 50, 40) | {"primary": 90, "secondary": 75, "tertiary": 60, "unclassified": 50},
    "au": _metric(110, 100, 50, 45), "nz": _metric(100, 100, 50, 45) | {"trunk": 100, "primary": 85},
    "ca": _metric(100, 80, 50, 40) | {"trunk": 90, "primary": 75, "secondary": 65, "tertiary": 55, "unclassified": 50},
    # Sweden: 70 outside built-up areas unless signed (often 80 or 90), 50 inside, motorways 110.
    # Finland: 80 outside, 50 inside, motorways 120 in summer and 100 in winter (the timetables are
    # December's: 100).
    "se": _metric(110, 80, 50, 40) | {"trunk": 90, "primary": 80, "secondary": 70, "tertiary": 60, "unclassified": 50},
    "fi": _metric(100, 80, 50, 40) | {"trunk": 90, "primary": 80, "secondary": 70, "tertiary": 60, "unclassified": 50},
    # Belgium: motorways 120; open roads 70 in Flanders and Brussels, 90 in Wallonia (80 here);
    # built-up 50 (30 across Brussels, which is tagged).
    "be": _metric(120, 80, 50, 40) | {"trunk": 90, "primary": 75, "secondary": 65, "tertiary": 55, "unclassified": 50, "residential": 30},
    # Spain: motorways (autopista, autovía) 120, open roads 90, built-up 50 (30 on streets with one
    # lane each way since 2021).
    "es": _metric(120, 90, 50, 30),
    # Iceland: 90 on paved open roads (80 on gravel), 50 built-up; no motorways.
    "is": _metric(90, 90, 50, 40) | {"trunk": 90, "primary": 85, "secondary": 75, "tertiary": 65, "unclassified": 55},
    # Luxembourg: motorways 130, open roads 90, built-up 50.
    "lu": _metric(130, 90, 50, 40),
    # Czechia: motorways 130, open roads 90, built-up 50.
    "cz": _metric(130, 90, 50, 40),
    "dk": _metric(130, 80, 50, 40) | {"trunk": 90, "primary": 80, "secondary": 70, "tertiary": 60, "unclassified": 50},
    # France: motorways 130 (110 in rain), dual carriageways 110, open roads 80, built-up 50.
    "fr": _metric(130, 80, 50, 30) | {"trunk": 110, "primary": 80, "secondary": 75, "tertiary": 65, "unclassified": 50},
    # Norway: 80 outside built-up areas, 50 inside, motorways 110 (90 to 110 as signed)
    "no": _metric(110, 80, 50, 40) | {"trunk": 85, "primary": 75, "secondary": 65, "tertiary": 55, "unclassified": 50},
    # Germany: no general motorway limit (130 advised; 130 is used here, and for maxspeed=none),
    # 100 outside built-up areas, 50 inside (30 in the many signed zones, tagged as such)
    "de": _metric(130, 100, 50, 30) | {"trunk": 100, "primary": 90, "secondary": 80, "tertiary": 70, "unclassified": 60},
    # Switzerland: motorways 120, motorroads (Autostrassen, mostly trunk) 100, open roads 80,
    # built-up 50 (30 in the many signed zones, tagged)
    "ch": _metric(120, 80, 50, 30) | {"trunk": 90, "primary": 75, "secondary": 65, "tertiary": 55, "unclassified": 50},
    # Portugal: motorways 120, roads reserved for motor vehicles (vias reservadas) 100, open roads
    # 90, built-up 50 (OSM wiki "Default speed limits", 2026-12-09)
    "pt": _metric(120, 90, 50, 40) | {"trunk": 100},
    # Mexico (2026-12-09, session): autopistas 110, two-lane highways 80 to 90, built-up 50, local
    # streets 30 (Mexico City's rule since 2015; topes slow most others). States set their own limits.
    "mx": _metric(110, 80, 50, 30) | {"trunk": 90},
    # Hong Kong: 50 wherever unsigned (urban and rural alike); expressways are signed 70 to 110
    # (80 the commonest, so the default); trunk roads 70 or 50 (OSM wiki "Maxspeed", Hong Kong).
    "hk": _metric(80, 50, 50, 40) | {"trunk": 70, "primary": 50, "secondary": 50, "tertiary": 50, "unclassified": 40},
    # Austria: motorways 130, motorroads (Autostraßen, mostly trunk) 100, open roads 100, built-up
    # 50 (30 in the many signed zones, tagged; OSM wiki "Default speed limits", 2026-12-09)
    "at": _metric(130, 100, 50, 30) | {"trunk": 95, "primary": 85, "secondary": 75, "tertiary": 65, "unclassified": 55},
    # Estonia: no motorways in law; open roads 90, built-up 50, living streets 20 (OSM wiki "Default
    # speed limits", 2026-12-09). Dual carriageways (Tallinn-Tartu, Tallinn-Pärnu) are signed 110 in
    # summer and 90 or 100 in winter: tagged where they are; untagged, a motorway defaults to 100 and a trunk road to 90.
    "ee": _metric(100, 90, 50, 40) | {"trunk": 90, "primary": 80, "secondary": 70, "tertiary": 60, "unclassified": 50},
    # Brazil (2026-12-10, session; Código de Trânsito Brasileiro art. 61): rural dual carriageways 110,
    # single 100, unpaved 60; in town "trânsito rápido" 80, arterial 60, collector 40, local 30.
    # OSM's primary and secondary roads are town arterials as often as rural highways: between the two.
    "br": _metric(110, 100, 60, 30) | {"trunk": 100, "primary": 70, "secondary": 60, "tertiary": 50, "unclassified": 40, "road": 40},
    # Chile (2026-12-10, session; Ley de Tránsito): autopistas 120, open roads 100, built-up 50 (since
    # 2018); urban arterials and residential streets a step below (most primaries here are city avenues)
    "cl": _metric(120, 100, 50, 40) | {"trunk": 100, "primary": 70, "secondary": 60, "tertiary": 50, "unclassified": 50},
    # Poland: motorways 140, expressways (S roads, mostly trunk) 120 on two carriageways and 100 on one,
    # open roads 90 (100 on two carriageways), built-up 50, living streets 20 (OSM wiki "Default speed
    # limits", 2026-12-10). Trunk is S roads and the busiest national roads (90 to 100): 110 between.
    "pl": _metric(140, 90, 50, 40) | {"trunk": 110},
    # Italy: autostrade 130, strade extraurbane principali (dual carriageways, mostly trunk) 110,
    # other open roads 90, built-up 50 (OSM wiki "Default speed limits", 2026-12-10). Many town
    # centres are ZTL (limited-traffic zones, access tags) and 30 zones, tagged where they are.
    "it": _metric(130, 90, 50, 40) | {"trunk": 105, "primary": 80, "secondary": 70, "tertiary": 60, "unclassified": 50},
    # Singapore: 50 wherever unsigned, expressways 90 (70 to 90 signed; 80 and 90 common), 40 in
    # school and silver zones (tagged). maxspeed is tagged in km/h, no implied values (research, 2026-12-08).
    "sg": _metric(90, 50, 50, 40) | {"trunk": 70, "primary": 60, "secondary": 50, "tertiary": 50, "unclassified": 40},
    # a European country with 130 motorways and 50 in town (France, Belgium 120, Spain 120 …): each
    # gets its own line when it is added, with its own limits
}
# Implied limits a profile understands (``maxspeed=NL:urban``; OSM wiki "Default speed limits").
# NL motorways are 100 km/h from 06:00 to 19:00: the daytime figure, as for the default.
IMPLIED_KMH = {
    "nl": {"nl:urban": 50, "nl:rural": 80, "nl:trunk": 100, "nl:motorway": 100, "nl:zone30": 30,
           "nl:zone60": 60, "nl:living_street": 15},
    "ie": {"ie:urban": 50, "ie:rural": 80, "ie:national": 100, "ie:motorway": 120, "ie:local": 60, "ie:regional": 80},
    "au": {"au:urban": 50, "au:rural": 100, "au:motorway": 110, "au:school": 40},
    "nz": {"nz:urban": 50, "nz:rural": 100, "nz:motorway": 100},
    "no": {"no:urban": 50, "no:rural": 80, "no:motorway": 110, "no:living_street": 15},
    "es": {"es:urban": 50, "es:rural": 90, "es:trunk": 100, "es:motorway": 120, "es:living_street": 20, "es:zone30": 30},
    "is": {"is:urban": 50, "is:rural": 90},
    "fr": {"fr:urban": 50, "fr:rural": 80, "fr:trunk": 110, "fr:motorway": 130, "fr:zone30": 30, "fr:zone20": 20, "fr:walk": 6},
    "dk": {"dk:urban": 50, "dk:rural": 80, "dk:motorway": 130, "dk:motorroad": 80, "dk:zone30": 30, "dk:zone40": 40,
           "dk:zone:30": 30, "dk:zone:40": 40, "dk:living_street": 15},
    "de": {"de:urban": 50, "de:rural": 100, "de:motorway": 130, "de:trunk": 130, "none": 130, "de:zone30": 30, "de:zone:30": 30,
           "de:zone20": 20, "de:zone:20": 20, "de:living_street": 7, "de:walk": 7, "walk": 7, "de:bicycle_road": 30},
    "ch": {"ch:urban": 50, "ch:rural": 80, "ch:trunk": 100, "ch:motorway": 120, "ch:zone30": 30, "ch:zone:30": 30,
           "ch:zone20": 20, "ch:zone:20": 20, "ch:living_street": 20},
    "at": {"at:urban": 50, "at:rural": 100, "at:trunk": 100, "at:motorway": 130, "at:zone30": 30, "at:zone:30": 30,
           "at:zone20": 20, "at:zone:20": 20, "at:living_street": 7, "at:bicycle_road": 30, "at:shared_zone": 20},
    "it": {"it:urban": 50, "it:rural": 90, "it:trunk": 110, "it:motorway": 130, "it:zone30": 30, "it:zone:30": 30,
           "it:living_street": 10},
    "pt": {"pt:urban": 50, "pt:rural": 90, "pt:trunk": 100, "pt:motorroad": 100, "pt:motorway": 120, "pt:living_street": 20},
    "br": {"br:urban": 60, "br:rural": 100, "br:motorway": 110, "br:trunk": 100, "br:living_street": 20},
    "mx": {"mx:urban": 50, "mx:rural": 80, "mx:motorway": 110, "mx:trunk": 90, "mx:living_street": 20},
    "cz": {"cz:urban": 50, "cz:rural": 90, "cz:trunk": 110, "cz:motorway": 130, "cz:living_street": 20},
    "pl": {"pl:urban": 50, "pl:rural": 90, "pl:expressway": 120, "pl:motorway": 140, "pl:living_street": 20,
           "pl:zone30": 30, "pl:zone:30": 30, "pl:zone20": 20, "pl:zone:20": 20},
    "lu": {"lu:urban": 50, "lu:rural": 90, "lu:motorway": 130},
    "se": {"se:urban": 50, "se:rural": 70, "se:trunk": 90, "se:motorway": 110},
    "be": {"be:urban": 50, "be:rural": 80, "be:motorway": 120, "be:trunk": 120, "be-vlg:urban": 50, "be-vlg:rural": 70, "be-vlg:motorway": 120,
           "be-wal:urban": 50, "be-wal:rural": 90, "be-wal:motorway": 120, "be-bru:urban": 30, "be-bru:rural": 70, "be-bru:motorway": 120,
           "be:zone30": 30, "be:living_street": 20, "be:cyclestreet": 30},
    "hk": {"hk:urban": 50, "hk:rural": 50, "hk:motorway": 80},
    "sg": {"sg:urban": 50, "sg:motorway": 90},
    "ee": {"ee:urban": 50, "ee:rural": 90, "ee:living_street": 20},
    "cl": {"cl:urban": 50, "cl:rural": 100, "cl:motorway": 120, "cl:trunk": 100},
    "fi": {"fi:urban": 50, "fi:rural": 80, "fi:trunk": 100, "fi:motorway": 100},
    "ca": {"ca:urban": 50, "ca:rural": 80, "ca:motorway": 100,
           **{f"ca-{p}:urban": 50 for p in ("on", "qc", "bc", "ab", "mb", "sk", "ns", "nb", "nl", "pe")},
           **{f"ca-{p}:rural": 80 for p in ("on", "qc", "bc", "ab", "mb", "sk", "ns", "nb", "nl", "pe")}},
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
