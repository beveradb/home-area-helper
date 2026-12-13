"""Counties, districts and states on every indexed row (hah/admin.py), and what came with them:
motorway junctions, new kinds of named thing, other-language names, postcode districts."""

import json

from hah.admin import AdminAreas
from hah.find import build_find, classify_poi, collect, junction_rows

# Two counties side by side (a square each), a state around both, and in them: a village called
# Wick in each county, a street, and a motorway junction.
OSM = """<?xml version="1.0"?><osm version="0.6">
  <node id="1" lat="51.0" lon="-3.0"/><node id="2" lat="51.0" lon="-2.0"/><node id="3" lat="52.0" lon="-2.0"/>
  <node id="4" lat="52.0" lon="-3.0"/><node id="5" lat="51.0" lon="-1.0"/><node id="6" lat="52.0" lon="-1.0"/>
  <way id="10"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/></way>
  <way id="11"><nd ref="2"/><nd ref="5"/><nd ref="6"/><nd ref="3"/><nd ref="2"/></way>
  <way id="12"><nd ref="1"/><nd ref="5"/><nd ref="6"/><nd ref="4"/><nd ref="1"/></way>
  <relation id="20"><member type="way" ref="10" role="outer"/><tag k="type" v="boundary"/>
    <tag k="boundary" v="administrative"/><tag k="admin_level" v="6"/><tag k="name" v="South Gloucestershire"/>
    <tag k="name:cy" v="De Swydd Gaerloyw"/></relation>
  <relation id="21"><member type="way" ref="11" role="outer"/><tag k="type" v="boundary"/>
    <tag k="boundary" v="administrative"/><tag k="admin_level" v="6"/><tag k="name" v="Wiltshire"/></relation>
  <relation id="22"><member type="way" ref="12" role="outer"/><tag k="type" v="boundary"/>
    <tag k="boundary" v="administrative"/><tag k="admin_level" v="4"/><tag k="name" v="South Carolina"/>
    <tag k="ISO3166-2" v="US-SC"/></relation>
  <node id="30" lat="51.5" lon="-2.5"><tag k="place" v="village"/><tag k="name" v="Wick"/></node>
  <node id="31" lat="51.5" lon="-1.5"><tag k="place" v="village"/><tag k="name" v="Wick"/></node>
  <node id="32" lat="51.4" lon="-1.4"><tag k="place" v="locality"/><tag k="name" v="Coltstone"/></node>
  <node id="33" lat="51.45" lon="-1.45"><tag k="landuse" v="residential"/><tag k="name" v="Bradley Square"/></node>
  <node id="34" lat="51.46" lon="-1.46"><tag k="railway" v="tram_stop"/><tag k="name" v="Halfway"/></node>
  <node id="35" lat="51.47" lon="-1.47"><tag k="aeroway" v="aerodrome"/><tag k="name" v="Columbia Metropolitan Airport"/>
    <tag k="iata" v="CAE"/></node>
  <node id="40" lat="51.3" lon="-2.3"><tag k="addr:housenumber" v="1"/><tag k="addr:street" v="High Street"/></node>
  <node id="50" lat="51.2" lon="-1.2"><tag k="highway" v="motorway_junction"/><tag k="ref" v="26"/><tag k="name" v="Chain Bar"/></node>
  <node id="51" lat="51.25" lon="-1.25"/>
  <way id="60"><nd ref="50"/><nd ref="51"/><tag k="highway" v="motorway"/><tag k="ref" v="M62"/></way>
</osm>"""


def _admin(home=None):
    return AdminAreas((4, 6), show_level=6, home=home)


def test_each_row_carries_its_county_and_the_table_says_which(tmp_path):
    osm = tmp_path / "p.osm"
    osm.write_text(OSM)
    places, stats = build_find(osm, tmp_path / "out", tmp_path / "work", prefiltered=True, admin=_admin(home="South Carolina"))
    table = json.loads((tmp_path / "out/geocode/admin.json").read_text())["areas"]
    wicks = [p for p in places if p[0] == "Wick"]
    assert len(wicks) == 2
    counties = {table[w[7]]["show"] for w in wicks}
    assert counties == {"South Gloucestershire", "Wiltshire"}  # the two Wicks told apart
    sg = next(table[w[7]] for w in wicks if table[w[7]]["show"] == "South Gloucestershire")
    assert sg["names"] == ["South Gloucestershire", "South Carolina"]  # finest first
    assert "De Swydd Gaerloyw" in sg["also"] and "SC" in sg["also"]  # other names; "US-SC" as "SC"
    assert not sg.get("away")
    # rows without other names keep an empty place for them, so the admin number is always at 7
    assert wicks[0][6] == ""
    street = json.loads((tmp_path / "out/geocode/addr/hig.json").read_text())[0]
    assert street[3] == [] and table[street[4]]["show"] == "South Gloucestershire"
    assert stats["adminAreas"] == len(table)


def test_outside_the_home_state_is_away(tmp_path):
    admin = _admin(home="Georgia")
    osm = tmp_path / "p.osm"
    osm.write_text(OSM)
    collect(osm, admin)
    ids, table = admin.assign([-2.5, 10.0], [51.5, 10.0])
    assert table[ids[0]].get("away") is True  # in South Carolina, not at home
    assert table[ids[1]] == {"names": [], "away": True}  # in nothing at all


def test_counties_are_places_unless_a_town_has_the_name(tmp_path):
    admin = _admin()
    osm = tmp_path / "p.osm"
    osm.write_text(OSM)
    collect(osm, admin)
    rows = admin.places([["Wiltshire", "town", -1.5, 51.5, 20_000]])
    assert [r[0] for r in rows] == ["South Gloucestershire"]  # Wiltshire is the town's name here
    assert rows[0][1] == "county" and -3 < rows[0][2] < -2 and 51 < rows[0][3] < 52
    assert rows[0][5] == "De Swydd Gaerloyw"


def test_new_kinds_and_names_are_collected(tmp_path):
    osm = tmp_path / "p.osm"
    osm.write_text(OSM)
    c = collect(osm)
    kinds = {p[0]: p[1] for p in c.places}
    assert kinds["Coltstone"] == "locality" and kinds["Halfway"] == "station"
    pois = {p[0]: p for p in c.pois}
    assert pois["Bradley Square"][1] == "Residential area"
    assert pois["Columbia Metropolitan Airport"][6] == "CAE"  # airport codes are other names
    j = junction_rows(c.junctions)
    assert j == [["M62 J26", "Motorway junction", -1.2, 51.2, 2_000, "", "M62 Junction 26; J26 M62; Chain Bar"]]


def test_junction_labels():
    rows = junction_rows({1: ["6", "", 0.0, 0.0, "A1(M)"], 2: ["101", "", 0.0, 0.0, "I 26"], 3: ["9", "", 0.0, 0.0, ""]})
    assert [r[0] for r in rows] == ["A1(M) J6", "I 26 Exit 101"]  # a junction on no known motorway is left out
    assert "A1M J6" in rows[0][6]


def test_classify_new_kinds():
    assert classify_poi({"landuse": "residential"}) == ("Residential area", 300)
    assert classify_poi({"landuse": "farmland"}) is None
    assert classify_poi({"landuse": "military", "military": "base"})[0] == "Military base"
    assert classify_poi({"highway": "services"}) == ("Services", 2_000)
    assert classify_poi({"highway": "bus_stop"}) is None
    assert classify_poi({"building": "apartments"}) == ("Apartments", 300)
    assert classify_poi({"industrial": "factory", "landuse": "industrial"})[0] == "Factory"
    assert classify_poi({"tourism": "attraction", "wikipedia": "en:Big Ben"})[1] == 1_500 + 3_000


def test_parent_postcode_districts():
    from hah.geocode import parent_districts

    shards = {"W1A": {"W1A1AA": [-0.14, 51.52]}, "W1B": {"W1B1AA": [-0.12, 51.50]}, "LS6": {"LS61AA": [-1.5, 53.8]},
              "EC1A": {"EC1A1BB": [-0.1, 51.5]}, "EC1": {"EC11AA": [0.0, 0.0]}}
    assert parent_districts(shards) == {"W1": [-0.13, 51.51]}  # EC1 has a shard of its own here


def test_other_language_and_former_names():
    from hah.geocode import alt_names, normalise

    assert alt_names({"name": "Cardiff", "name:cy": "Caerdydd"}) == "Caerdydd"
    assert alt_names({"name": "Principality Stadium", "old_name": "Millennium Stadium"}) == "Millennium Stadium"
    assert normalise("A1(M) J6") == "a1m j6"


def test_a_junction_mapped_per_carriageway_is_one_place():
    rows = junction_rows({1: ["26", "Chain Bar", -1.72, 53.742, "M62"], 2: ["26", "", -1.732, 53.730, "M62"],
                          3: ["26", "", -0.5, 51.5, "M62"]})  # the same number far away is another junction
    assert len(rows) == 2
    assert rows[0][2:4] == [-1.726, 53.736] and "Chain Bar" in rows[0][6]


def test_a_hidden_county_shows_the_state_instead(tmp_path):
    """Alaska's "Unorganized Borough" tells a searcher nothing: "Nome, Alaska" (us_ak.admin_hide)."""
    admin = AdminAreas((4, 6), show_level=6, hide=("Wiltshire",))
    osm = tmp_path / "p.osm"
    osm.write_text(OSM)
    collect(osm, admin)
    ids, table = admin.assign([-1.5, -2.5], [51.5, 51.5])
    assert table[ids[0]]["show"] == "South Carolina" and table[ids[0]]["names"] == ["Wiltshire", "South Carolina"]
    assert table[ids[1]]["show"] == "South Gloucestershire"  # other counties as before
