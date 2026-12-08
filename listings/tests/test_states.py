"""The states added on 2026-12-08 (config.STATES): every one is a US region like South Carolina."""

import re

import pytest

from hah_listings.config import REGIONS, STATES


@pytest.mark.parametrize("region_id", sorted(STATES))
def test_a_state_is_a_us_region_with_redfin_first(region_id):
    r = REGIONS[region_id]
    market, bbox = STATES[region_id]
    assert re.fullmatch(r"us-[a-z]{2}", region_id) and r.id == region_id
    assert r.adapters == REGIONS["us-sc"].adapters and r.currency == "USD"
    # Redfin's market is the state's name in lower case with hyphens ("new-hampshire")
    assert r.redfin_market == market and re.fullmatch(r"[a-z]+(-[a-z]+)*", market)
    w, s, e, n = r.bbox
    assert r.bbox == bbox and w < e and s < n
    if region_id not in ("us-ak", "us-hi"):
        assert -125.5 < w < e < -66 and 23.5 < s < n < 49.9  # the lower 48 and their margins


def test_the_first_five_states_and_the_netherlands_are_untouched():
    assert not set(STATES) & {"us-sc", "us-nc", "us-tx", "us-ny", "us-ca"}
    assert REGIONS["us-ca"].redfin_market == "california" and REGIONS["nl"].adapters == ["funda"]
    assert len({r.redfin_market for r in REGIONS.values() if r.redfin_market}) == len([r for r in REGIONS.values() if r.redfin_market])
