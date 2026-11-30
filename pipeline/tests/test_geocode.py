import json
import zipfile
from pathlib import Path

import pytest

from hah.geocode import (add_context, build_postcodes, dedupe, normalise, postcode_key, read_places,
                         shard_keys, write_gazetteer, write_near, near_cell)


def test_normalise_and_keys():
    assert normalise("St. Albans") == "st albans"
    assert normalise("Bryn-y-Maen (Conwy)") == "bryn y maen conwy"
    assert shard_keys("Edinburgh Waverley") == {"ed", "wa"}
    assert postcode_key("CB2 1TN") == ("CB2", "CB21TN")
    assert postcode_key("B1  1AA") == ("B1", "B11AA")


def test_build_postcodes(tmp_path):
    z = tmp_path / "codepo.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr(
            "Data/CSV/cb.csv",
            '"CB2 1TN",10,544990,258390,"E92000001","","","","",""\n'
            '"CB2 9ZZ",90,0,0,"E92000001","","","","",""\n',
        )
    stats = build_postcodes(z, tmp_path / "out")
    assert stats == {"postcodes": 1, "outwards": 1}
    data = json.loads((tmp_path / "out/geocode/pc/CB2.json").read_text())
    lon, lat = data["CB21TN"]
    assert 0.10 < lon < 0.14 and 52.19 < lat < 52.21  # central Cambridge


def test_gazetteer_context_and_shards(tmp_path):
    entries = dedupe([
        ["Peterborough", "city", -0.24, 52.57, 100_000],
        ["Peterborough", "station", -0.25, 52.575, 30_000],
        ["Peterborough", "station", -0.2502, 52.5752, 30_000],  # duplicate mapping
        ["Yaxley", "village", -0.26, 52.51, 1_000],
    ])
    assert len(entries) == 3
    add_context(entries)
    yax = next(e for e in entries if e[0] == "Yaxley")
    assert yax[5] == "Peterborough"
    city = next(e for e in entries if e[1] == "city")
    assert city[5] == ""  # nothing bigger nearby
    station = next(e for e in entries if e[1] == "station")
    assert station[5] == ""  # its own town is already in its name; don't name a neighbour
    stats = write_gazetteer(entries, tmp_path)
    assert stats["names"] == 3
    pe = json.loads((tmp_path / "geocode/names/pe.json").read_text())
    assert [e[1] for e in pe] == ["city", "station"]  # rank order


def test_read_places_from_osm(tmp_path):
    osm = tmp_path / "p.osm"
    osm.write_text(
        """<?xml version="1.0"?><osm version="0.6">
        <node id="1" lat="52.57" lon="-0.24"><tag k="place" v="city"/><tag k="name" v="Peterborough"/><tag k="population" v="215700"/></node>
        <node id="2" lat="52.575" lon="-0.25"><tag k="railway" v="station"/><tag k="name" v="Peterborough"/></node>
        <node id="3" lat="52.0" lon="-0.1"/><node id="4" lat="52.0" lon="-0.09"/><node id="5" lat="52.01" lon="-0.09"/>
        <way id="9"><nd ref="3"/><nd ref="4"/><nd ref="5"/><nd ref="3"/><tag k="amenity" v="hospital"/><tag k="name" v="Royston Hospital"/></way>
        <node id="6" lat="52.1" lon="-0.1"><tag k="place" v="village"/></node>
        </osm>"""
    )
    entries = read_places(osm)
    kinds = {(e[0], e[1]) for e in entries}
    assert kinds == {("Peterborough", "city"), ("Peterborough", "station"), ("Royston Hospital", "hospital")}
    city = next(e for e in entries if e[1] == "city")
    assert city[4] == 215700


def test_write_near_groups_places_by_cell(tmp_path):
    entries = [
        ["Peterborough", "city", -0.24, 52.57, 100_000, ""],
        ["Peterborough", "station", -0.25, 52.575, 30_000, ""],  # not a place: left out
        ["Yaxley", "village", -0.26, 52.51, 1_000, "Peterborough"],
        ["Woodston", "suburb", -0.2561234, 52.5612345, 5_000, "Peterborough"],
        ["Leeds", "city", -1.55, 53.8, 100_000, ""],
    ]
    (tmp_path / "geocode/near").mkdir(parents=True)
    (tmp_path / "geocode/near/stale.json").write_text("[]")
    stats = write_near(entries, tmp_path)
    assert stats == {"nearPlaces": 4, "nearCells": 2}
    assert near_cell(-0.24, 52.57) == "-1_210"
    cell = json.loads((tmp_path / "geocode/near/-1_210.json").read_text())
    assert [e[0] for e in cell] == ["Peterborough", "Woodston", "Yaxley"]  # rank order
    assert cell[1] == ["Woodston", "suburb", -0.2561, 52.5612, 5_000]  # rounded, no context
    assert not (tmp_path / "geocode/near/stale.json").exists()
