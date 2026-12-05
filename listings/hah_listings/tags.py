"""What a listing says about itself, in filters.json's words. Only positive evidence becomes a tag."""

from __future__ import annotations

import re
from typing import Any

_ROOM_SHARE = re.compile(
    r"\broom for rent\b|\brooms (for rent|available)\b|\bprivate rooms?\b|\b(rents?|leased?) by the bed\b|\bper[- ]bed\b"
    r"|\bindividual(ly)? leas|\bco-?living\b|\bshared (home|house)\b|\broom in (a|our) (shared )?(home|house)\b",
    re.I,
)

# A home that says it's a flat in a bigger building ("This apartment puts you…", "condo", "second-floor
# unit", "fourplex"). A duplex half counts as a house (Andrew's call, 2026-12-05).
_NOT_HOUSE = re.compile(
    r"\b(apartments?|apt|condo(minium)?s?|fourplex|four-plex|4-plex|triplex|tri-plex|3-plex|quadplex"
    r"|multiplex|mid-?rise|high-?rise|complex|leasing office|(unit|suite|studio) (over|above) (a|the) garage"
    r"|(apartment|residential|rental|luxury) community"
    r"|(first|second|third|top|ground|upper|lower|\d+(st|nd|rd|th))[- ]floor (unit|home|residence)"
    r"|(upstairs|downstairs|corner|end) unit|our (residences|homes|units))\b",
    re.I,
)
# "is not an apartment, as it is incorrectly listed on Zillow": a "not" just before the word cancels it
_NEGATED = re.compile(r"(\b(not|no|never)\b|n['’]t\b)(\s+\w+){0,2}\s*$", re.I)
# A home that says it stands on its own, even with "Unit B" in its address: a back house, a cottage
_HOUSE = re.compile(
    r"\b(cottage|bungalow|back ?house|rear house|casita|tiny (house|home)|guest ?house|carriage house|detached(?! (garage|carport|shed|workshop|studio|office))"
    r"|stand[- ]?alone|free[- ]?standing|single[- ]family|no shared walls|fully independent)\b",
    re.I,
)
# A unit numbered like a big building's ("Unit 203", "Apt H201", "Unit D-203", "202B"), not "Unit B" or "#2",
# which a back house or a duplex half has too
_BUILDING_UNIT = re.compile(
    r"\b(apt|apartment|unit|ste|suite|bldg)\b\.?\s*(\d{3,}\w*|[a-z]{1,2}-?\d+\w*|\d+-?[a-z])\s*$|#\s*(\d{3,}|[a-z]+-?\d+|\d+-?[a-z])\s*$",
    re.I,
)


def _says(pattern: re.Pattern, text: str) -> bool:
    return any(not _NEGATED.search(text[max(0, m.start() - 30) : m.start()]) for m in pattern.finditer(text))


def says_not_house(text: str | None) -> bool:
    """The listing's words say it's a flat in a building: an apartment, a condo, an upstairs unit."""
    return bool(text) and _says(_NOT_HOUSE, text)


def says_house(text: str | None) -> bool:
    """The listing's words say it stands on its own: a cottage, a back house, detached, no shared walls."""
    return bool(text) and _says(_HOUSE, text)


def building_unit(address: str | None) -> bool:
    """A unit numbered like one of many in a building ("Unit 203", "Apt H201"), not "Unit B"."""
    return bool(address) and bool(_BUILDING_UNIT.search(address))


def whole_house(address: str | None, text: str | None) -> bool:
    """For a home the source calls a house: whether it's a whole house, not a flat in one.

    The listing's own words decide when they say anything; then a big building's unit number. A
    "Unit B" alone doesn't: a back house in its own yard often has one (Andrew's Austin home did).
    """
    if says_not_house(text):
        return False
    if says_house(text):
        return True
    return not building_unit(address)


def room_share(text: str | None) -> bool:
    """The listing's words say it's a room in a shared home, or rented by the bed."""
    return bool(text) and bool(_ROOM_SHARE.search(text))


_FACTS = {
    "pets welcome": {"dogs", "cats"},
    "dogs welcome": {"dogs"},
    "cats welcome": {"cats"},
    "laundry in unit": {"laundryInUnit"},
    "laundry facility": {"laundryOnSite"},
    "laundry hookups": {"laundryHookups"},
    "a/c": {"ac"},
    "air conditioning": {"ac"},
    "swimming pool": {"pool"},
    "pool": {"pool"},
    "parking": {"parking"},
    "dishwasher": {"dishwasher"},
}


def key_fact_tags(facts: Any) -> set[str]:
    out: set[str] = set()
    for f in facts if isinstance(facts, list) else []:
        d = f.get("description") if isinstance(f, dict) else None
        if isinstance(d, str):
            out |= _FACTS.get(d.strip().lower(), set())
    return out


def sash_tags(sashes: Any) -> set[str]:
    out: set[str] = set()
    for s in sashes if isinstance(sashes, list) else []:
        if not isinstance(s, dict):
            continue
        sid, name = s.get("sashTypeId"), str(s.get("sashTypeName") or "").lower()
        if sid == 35:
            out.add("deal")
        if sid in (31, 32, 33):
            out.add("tour")
        if "price drop" in name or "price reduced" in name:
            out.add("priceReduced")
        if "open house" in name or s.get("openHouseText"):
            out.add("openHouse")
    return out
