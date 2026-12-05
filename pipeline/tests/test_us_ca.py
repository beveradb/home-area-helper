"""The California adapter. No network and no GDAL: every source is stubbed (CI has neither)."""

import json

import jsonschema
import pytest
from test_us_tx import _manifest_inputs

from hah import manifest as manifest_mod
from hah.regions import us_ca, us_nc, us_ny, us_sc, us_tx
from hah.zones import acs

BBOX = [-125.1, 32.23, -113.5, 42.54]


def test_region_config():
    assert us_ca.REGION == {
        "id": "us-ca", "name": "California", "bbox": BBOX, "area": us_ca.STATE.area,
        "defaultView": {"center": [-119.4, 37.2], "zoom": 5.2}, "units": "imperial",
    }
    assert us_ca.STATE.fips == "06" and us_ca.STATE.code == "ca"
    assert us_ca.STATE.extracts == ["california", "nevada", "oregon", "arizona"]
    assert acs.boundary_source("06").url.endswith("/cb_2024_06_bg_500k.zip")


INSIDE = {
    "Los Angeles": (-118.24, 34.05), "San Francisco": (-122.42, 37.77), "San Diego": (-117.16, 32.72),
    "San Jose": (-121.89, 37.34), "Sacramento": (-121.49, 38.58), "Fresno": (-119.79, 36.74), "Eureka": (-124.16, 40.8),
    "Crescent City": (-124.2, 41.76), "Death Valley": (-116.87, 36.46), "Needles": (-114.61, 34.85), "El Centro": (-115.56, 32.79),
    "Calexico, on the line": (-115.5, 32.68), "Catalina Island": (-118.33, 33.34), "Yosemite Valley": (-119.59, 37.74),
    # within about 30 miles over the line
    "Reno NV": (-119.81, 39.53), "Carson City NV": (-119.77, 39.16), "Stateline NV": (-119.94, 38.96),
    "Yuma AZ": (-114.62, 32.69), "Lake Havasu City AZ": (-114.32, 34.48), "Laughlin NV": (-114.57, 35.17),
    "Brookings OR": (-124.28, 42.05), "Klamath Falls OR": (-121.78, 42.22), "Medford OR": (-122.87, 42.33),
    "San Ysidro, at the border": (-117.04, 32.55), "San Luis AZ": (-114.78, 32.49),
}
OUTSIDE = {
    # in the rectangle, far from the state
    "Las Vegas NV": (-115.14, 36.17), "Phoenix AZ": (-112.07, 33.45), "Tijuana MX": (-117.02, 32.51),
    "Mexicali MX": (-115.45, 32.62), "Ensenada MX": (-116.6, 31.86), "Fallon NV": (-118.78, 39.47),
    # outside the rectangle
    "Eugene OR": (-123.09, 44.05), "Tucson AZ": (-110.97, 32.22),
}


@pytest.mark.parametrize("name", sorted(INSIDE))
def test_the_area_holds_the_state_and_its_margin(name):
    assert us_ca.STATE.clip.contains(*INSIDE[name])


@pytest.mark.parametrize("name", sorted(OUTSIDE))
def test_the_area_leaves_out_what_is_far_from_the_state(name):
    assert not us_ca.STATE.clip.contains(*OUTSIDE[name])


def test_the_bbox_is_the_areas_bounds():
    assert us_ca.STATE.bbox == us_ca.STATE.clip.bbox == BBOX


def test_address_points_are_openaddresses_merged_with_two_counties_held_out():
    ap = us_ca.ADDRESS_POINTS
    assert ap.schema == "nena-csv" and ap.source.manual and "make_openaddresses_csv.py ca 06" in ap.source.manual
    assert ap.hold_out == {"County": frozenset({"SOLANO", "SHASTA"})}
    assert ap.source.key not in {s.ADDRESS_POINTS.source.key for s in (us_sc, us_nc, us_tx, us_ny)}


def test_build_manifest(tmp_path):
    _manifest_inputs(tmp_path, "ca", "California")
    m = us_ca.build_manifest(tmp_path)
    jsonschema.validate(m, manifest_mod.SCHEMA)
    assert (m["id"], m["name"], m["locale"]) == ("us-ca", "California", "en-US")
    assert m["geocode"]["state"] == {"name": "California", "abbr": "CA"}
    assert "Texas" not in json.dumps(m) and "New York" not in json.dumps(m)
    assert any(a["text"].startswith("Address points: California's counties and cities") for a in m["attribution"])
