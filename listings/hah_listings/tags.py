"""What a listing says about itself, in filters.json's words. Only positive evidence becomes a tag."""

from __future__ import annotations

import re
from typing import Any

_ROOM_SHARE = re.compile(
    r"\broom for rent\b|\brooms (for rent|available)\b|\bprivate rooms?\b|\b(rents?|leased?) by the bed\b|\bper[- ]bed\b"
    r"|\bindividual(ly)? leas|\bco-?living\b|\bshared (home|house)\b|\broom in (a|our) (shared )?(home|house)\b",
    re.I,
)
# the unit is a number ("Apt 104", "Unit 4-B") or one letter ("Apt C"), so "100 Apartment Rd" isn't one
_UNIT = re.compile(r"(\b(apt|apartment|unit|ste|suite|bldg|lot|trlr|spc)\b\.?\s*(\d[\w-]*|[a-z]\d*)\s*$)|#\s*\w+", re.I)


def room_share(text: str | None) -> bool:
    """The listing's words say it's a room in a shared home, or rented by the bed."""
    return bool(text) and bool(_ROOM_SHARE.search(text))


def has_unit(address: str | None) -> bool:
    """A unit within a building: "Apt C", "Unit D", "#2" at the end of the street line."""
    return bool(address) and bool(_UNIT.search(address))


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
