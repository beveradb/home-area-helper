"""The New York adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json

import jsonschema
import pytest

from hah import manifest as manifest_mod
from hah.regions import us_nc, us_ny, us_sc, us_tx
from hah.zones import acs

from test_us_tx import _manifest_inputs

BBOX = [-80.41, 40.0, -71.2, 45.15]


def test_region_config():
    assert us_ny.REGION == {
        "id": "us-ny", "name": "New York", "bbox": BBOX, "area": us_ny.STATE.area,
        "defaultView": {"center": [-75.5, 42.9], "zoom": 6.1}, "units": "imperial",
    }
    assert us_ny.STATE.fips == "36" and us_ny.STATE.code == "ny"
    assert us_ny.STATE.extracts[0] == "new-york"
    assert set(us_ny.STATE.extracts[1:]) == {"pennsylvania", "vermont", "connecticut", "new-jersey", "massachusetts", "rhode-island"}
    assert acs.boundary_source("36").url.endswith("/cb_2024_36_bg_500k.zip")


INSIDE = {
    "Manhattan": (-73.98, 40.75), "Brooklyn": (-73.95, 40.65), "Staten Island": (-74.15, 40.58), "Montauk": (-71.95, 41.04),
    "Buffalo": (-78.88, 42.89), "Rochester": (-77.61, 43.16), "Syracuse": (-76.15, 43.05), "Albany": (-73.76, 42.65),
    "Plattsburgh": (-73.45, 44.7), "Rouses Point, on the line": (-73.36, 44.99), "Massena": (-74.89, 44.93), "Jamestown": (-79.24, 42.1), "Binghamton": (-75.91, 42.1),
    # within about 30 miles over the line: New York City's commute shed, and others
    "Jersey City NJ": (-74.07, 40.72), "Newark NJ": (-74.17, 40.74), "Hoboken NJ": (-74.03, 40.74), "Paterson NJ": (-74.17, 40.92),
    "Stamford CT": (-73.54, 41.05), "Greenwich CT": (-73.63, 41.03), "Danbury CT": (-73.45, 41.39), "Trenton NJ": (-74.76, 40.22),
    "Scranton PA": (-75.66, 41.41), "Erie PA": (-80.08, 42.13), "Burlington VT": (-73.21, 44.48), "Pittsfield MA": (-73.25, 42.45),
}
OUTSIDE = {
    # in the rectangle, far from the state
    "Toronto ON": (-79.38, 43.65), "Kingston ON": (-76.48, 44.23), "Ottawa ON": (-75.7, 45.42), "Montreal QC": (-73.57, 45.5),
    "Harrisburg PA": (-76.88, 40.27), "State College PA": (-77.86, 40.79), "Hartford CT": (-72.68, 41.76),
    "Montpelier VT": (-72.58, 44.26),
    # outside the rectangle
    "Philadelphia PA": (-75.17, 39.95), "Boston MA": (-71.06, 42.36), "Providence RI": (-71.41, 41.82),
}


@pytest.mark.parametrize("name", sorted(INSIDE))
def test_the_area_holds_the_state_and_its_margin(name):
    assert us_ny.STATE.clip.contains(*INSIDE[name])


@pytest.mark.parametrize("name", sorted(OUTSIDE))
def test_the_area_leaves_out_what_is_far_from_the_state(name):
    assert not us_ny.STATE.clip.contains(*OUTSIDE[name])


def test_the_bbox_is_the_areas_bounds():
    assert us_ny.STATE.bbox == us_ny.STATE.clip.bbox == BBOX


def test_address_points_are_sam_read_as_nena_with_two_counties_held_out():
    ap = us_ny.ADDRESS_POINTS
    assert ap.schema == "nena" and ap.source.url.startswith("https://gisdata.ny.gov/") and not ap.source.manual
    assert ap.aliases["Add_Number"] == "AddressNumber" and ap.aliases["Post_Comm"] == "ZipName"  # not CityTownName
    assert ap.where.startswith("PrimaryPoint = 'Y'")
    assert ap.hold_out == {"County": frozenset({"BROOME", "SCHOHARIE"})}
    assert ap.source.key not in {s.ADDRESS_POINTS.source.key for s in (us_sc, us_nc, us_tx)}


def test_build_manifest(tmp_path):
    _manifest_inputs(tmp_path, "ny", "New York")
    m = us_ny.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["units"], m["locale"]) == ("us-ny", "New York", "imperial", "en-US")
    assert m["geocode"]["state"] == {"name": "New York", "abbr": "NY"}
    assert m["zones"]["nations"] == {"ny": {"name": "New York", "zones": 16000}}
    text = json.dumps(m)
    assert "Carolina" not in text and "Texas" not in text
    assert any(a["text"].startswith("Address points: NYS Street and Address Maintenance") for a in m["attribution"])
