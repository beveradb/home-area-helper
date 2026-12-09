import json
import zipfile
from pathlib import Path

import pytest

from hah import geocode
from hah.geocode import (add_context, build_postcodes, dedupe, name_key, names_split, normalise, postcode_key, read_places,
                         shard_keys, write_gazetteer, write_near, near_cell)


def test_normalise_and_keys():
    assert normalise("St. Albans") == "st albans"
    assert normalise("Bryn-y-Maen (Conwy)") == "bryn y maen conwy"
    assert shard_keys("Edinburgh Waverley") == {"ed", "wa"}
    # stop words are never looked up when another word is typed (app STOP): not filed under them
    assert shard_keys("Saint-Martin-de-la-Place") == {"sa", "ma", "pl"} and shard_keys("Le Mans") == {"ma"}
    assert shard_keys("The") == {"th"}
    assert postcode_key("CB2 1TN") == ("CB2", "CB21TN")
    assert postcode_key("B1  1AA") == ("B1", "B11AA")


def test_shard_keys_skip_particles():
    # Spanish names are full of "de" and "la": they aren't keys unless the name has nothing else
    assert shard_keys("Villanueva de la Serena") == {"vi", "se"}
    assert shard_keys("La Paz") == {"pa"}
    assert shard_keys("De La") == {"de", "la"}
    assert shard_keys("Casas de Haro", {"ca"}) == {"cas", "ha"}
    assert name_key("ca", {"ca"}) == "ca_" and name_key("cam", {"ca"}) == "cam" and name_key("cam") == "ca"


def test_gazetteer_splits_a_heavy_shard(tmp_path, monkeypatch):
    monkeypatch.setattr(geocode, "NAMES_SPLIT_BYTES", 200)
    entries = [[f"Casa {i}", "hamlet", -3.0, 40.0, 100, ""] for i in range(6)]
    entries += [["Camino Real", "hamlet", -3.1, 40.1, 100, ""], ["Ca Na Negreta", "village", 1.4, 38.9, 1_000, ""], ["Toledo", "city", -4.0, 39.9, 100_000, ""]]
    stats = write_gazetteer(entries, tmp_path)
    names = tmp_path / "geocode/names"
    assert stats["split"] == ["ca"] and not (names / "ca.json").exists()
    assert len(json.loads((names / "cas.json").read_text())) == 6
    assert [e[0] for e in json.loads((names / "cam.json").read_text())] == ["Camino Real"]
    assert [e[0] for e in json.loads((names / "ca_.json").read_text())] == ["Ca Na Negreta"]
    assert (names / "to.json").exists() and names_split(names) == ["ca"]
    # a rebuild without the split leaves no three-letter shard behind
    monkeypatch.setattr(geocode, "NAMES_SPLIT_BYTES", 10_000_000)
    write_gazetteer(entries, tmp_path)
    assert names_split(names) == [] and (names / "ca.json").exists()


def test_build_postcodes(tmp_path):
    z = tmp_path / "codepo.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr(
            "Data/CSV/cb.csv",
            '"CB2 1TN",10,544990,258390,"E92000001","","","","",""\n'
            '"CB2 9ZZ",90,0,0,"E92000001","","","","",""\n',
        )
    stats = build_postcodes(z, tmp_path / "out")
    assert stats == {"postcodes": 1, "outwards": 1, "parentDistricts": 0}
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


def test_build_zip_codes(tmp_path):
    from hah.geocode import build_zip_codes

    z = tmp_path / "gaz.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr(
            "2026_Gaz_zcta_national.txt",
            "GEOID|GEOIDFQ|ALAND|AWATER|ALAND_SQMI|AWATER_SQMI|INTPTLAT|INTPTLONG\n"
            "29401|860Z200US29401|5000|100|1.9|0.04|32.779312|-79.935431\n"
            "29403|860Z200US29403|5000|100|1.9|0.04|32.803500|-79.946000\n"
            "29601|860Z200US29601|5000|100|1.9|0.04|34.848600|-82.402000\n"
            "28202|860Z200US28202|5000|100|1.9|0.04|35.227200|-80.844200\n"  # Charlotte, NC: inside the buffer
            "00601|860Z200US00601|5000|100|1.9|0.04|18.180621|-66.749931\n"  # Puerto Rico: outside
            "30301|860Z200US30301|5000|100|1.9|0.04|33.750000|-84.390000    \n",  # Atlanta: just outside
        )
    stale = tmp_path / "out/geocode/pc/999.json"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}")
    stats = build_zip_codes(z, tmp_path / "out", [-83.9, 31.6, -78.0, 35.7])
    assert stats == {"postcodes": 4, "outwards": 3}
    pc = tmp_path / "out/geocode/pc"
    assert sorted(p.name for p in pc.iterdir()) == ["282.json", "294.json", "296.json"]  # the stale shard is gone
    assert json.loads((pc / "294.json").read_text()) == {"29401": [-79.93543, 32.77931], "29403": [-79.946, 32.8035]}
    assert json.loads((pc / "282.json").read_text()) == {"28202": [-80.8442, 35.2272]}
    # a region clipped to a shape (hah/area.py) keeps only the ZIPs inside it
    stats = build_zip_codes(z, tmp_path / "out", [-83.9, 31.6, -78.0, 35.7], within=lambda lon, lat: lat > 34)
    assert stats == {"postcodes": 2, "outwards": 2}
    assert sorted(p.name for p in pc.iterdir()) == ["282.json", "296.json"]


def test_context_prefers_a_town_on_the_same_side_of_the_state_line():
    """Times Square is near New York (City Hall, 5 km), not Weehawken, New Jersey (2 km over the Hudson)."""
    from hah.geocode import add_context

    nyc = ["New York", "city", -74.006, 40.7127, 90000]
    weehawken = ["Weehawken", "town", -74.021, 40.769, 2000]
    station = ["Times Square", "station", -73.9858, 40.7556, 500]
    entries = [nyc, weehawken, station]
    add_context([list(e) for e in entries])  # (no state line: the nearest, weighted by size)
    plain = [list(e) for e in entries]
    add_context(plain)
    assert plain[2][5] == "Weehawken"
    sided = [list(e) for e in entries]
    add_context(sided, away=[False, True, False])
    assert sided[2][5] == "New York"


def test_build_nl_postcodes(tmp_path):
    """Dutch postcodes from the address points: each "1012LG" at the middle of its addresses, and
    each four-digit area ("1012") at the middle of its postcodes, one shard per four digits."""
    import json

    from hah.geocode import build_nl_postcodes

    points = [
        ("Damrak", "1", "Amsterdam", "1012 LG", 4.894, 52.375),
        ("Damrak", "3", "Amsterdam", "1012LG", 4.896, 52.377),
        ("Kalverstraat", "92", "Amsterdam", "1012NX", 4.8915, 52.3702),
        ("Oudegracht", "1", "Utrecht", "3511AB", 5.111, 52.091),
        ("Nergens", "1", "Ergens", "", 5.0, 52.0),  # no postcode: left out
        ("Fout", "1", "Ergens", "12345", 5.0, 52.0),  # not a Dutch postcode: left out
    ]
    stats = build_nl_postcodes(points, tmp_path)
    assert stats == {"postcodes": 3, "outwards": 2}
    a = json.loads((tmp_path / "geocode/pc/1012.json").read_text())
    assert a["1012LG"] == [4.895, 52.376]
    assert a["1012NX"] == [4.8915, 52.3702]
    assert a["1012"] == [4.89325, 52.3731]  # the middle of its two postcodes
    assert json.loads((tmp_path / "geocode/pc/3511.json").read_text()) == {"3511AB": [5.111, 52.091], "3511": [5.111, 52.091]}


def test_a_heavy_names_shard_keeps_its_best_ranked_entries(tmp_path):
    entries = [[f"Champ {i}", "locality", 1.0, 45.0, 40, ""] for i in range(200)] + [["Chartres", "city", 1.5, 48.4, 100_000, ""]]
    stats = write_gazetteer(entries, tmp_path, max_bytes=2_000)
    shard = json.loads((tmp_path / "geocode/names/ch.json").read_text())
    assert shard[0][0] == "Chartres" and len(shard) < 201 and len((tmp_path / "geocode/names/ch.json").read_bytes()) <= 2_000
    assert stats["namesTrimmed"]["ch"] == 201 - len(shard)
    assert write_gazetteer(entries[:3], tmp_path / "small").get("namesTrimmed") is None


def test_a_shard_still_too_heavy_keeps_its_best_ranked(tmp_path):
    entries = [[f"Toledo {i}", "hamlet", -4.0, 39.9, i, ""] for i in range(50)]
    stats = write_gazetteer(entries, tmp_path, max_bytes=400)
    kept = json.loads((tmp_path / "geocode/names/to.json").read_text())
    assert kept and kept[0][4] == 49 and stats["namesTrimmed"]["to"] == 50 - len(kept)


def test_language_articles_are_not_keys_and_match_the_app(tmp_path):
    import re
    entries = [["El Ejido", "town", -2.8, 36.77, 20_000, ""], ["Sa Pobla", "town", 3.02, 39.77, 20_000, ""]]
    write_gazetteer(entries, tmp_path, language="es")
    names = tmp_path / "geocode/names"
    assert sorted(p.stem for p in names.glob("*.json")) == ["ej", "po"]
    app = (Path(__file__).parents[2] / "app/src/geocode.ts").read_text()
    listed = re.search(r'es: \{[^\n]*nameStop: words\("([^"]+)"\)', app).group(1).split()
    assert set(listed) == geocode.LANGUAGE_NAME_STOP["es"]
