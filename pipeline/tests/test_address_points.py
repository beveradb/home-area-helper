import csv

from hah import address_points as ap
from hah.find import group_streets
from hah.sources import Source

BBOX = [-83.9, 31.6, -78.0, 35.7]
HEAD = ["X", "Y", *ap.NENA_FIELDS, "City"]


def nena(**kw) -> dict:
    row = {k: "" for k in HEAD}
    row.update({"X": "-80.3528", "Y": "33.8007", "Add_Number": "5035", "St_Name": "CHRISTINE", "St_PosTyp": "DRIVE",
                "Post_Code": "29150", "County": "SUMTER COUNTY"})
    row.update(kw)
    return row


def test_nena_street_joins_its_parts_and_skips_horry_prefixes():
    r = nena(St_PreDir="NORTH", St_Name="GREENWOOD", St_PosTyp="AVENUE")
    assert ap.nena_street(r) == "North Greenwood Avenue"
    assert ap.nena_street(r, {"NORTH": "N", "AVENUE": "Ave"}) == "N Greenwood Ave"
    # Horry County fills St_PreMod with the name's first letters
    assert ap.nena_street(nena(St_PreMod="LAM", St_Name="LAMPWICK", St_PosTyp="LANE")) == "Lampwick Lane"
    assert ap.nena_street(nena(St_PreTyp="HIGHWAY", St_Name="261", St_PosTyp="null", St_PosDir="SOUTH")) == "Highway 261 South"


def test_nena_town_skips_placeholders():
    fields = ("City", "Post_Comm", "Inc_Muni")
    assert ap.nena_city(nena(City="SUMTER"), fields) == "Sumter"
    assert ap.nena_city(nena(Inc_Muni="UNINCORPORATED", Uninc_Comm="DALZELL")) == "Dalzell"
    assert ap.nena_city(nena(City="null", Inc_Muni="UNINCORPORATED"), fields) == ""


def test_parse_rows_holds_out_and_cleans():
    rows = [
        nena(City="SUMTER"),
        nena(County="RICHLAND COUNTY", City="COLUMBIA", Add_Number="612", St_Name="JOAN", St_PosTyp="STREET",
             AddNum_Suf="A", Unit="APT 3", Post_Code="29203", X="-81.0445", Y="34.0447"),
        nena(County="RICHLAND COUNTY", St_Name=""),  # no street
        nena(County="RICHLAND COUNTY", Add_Number="", X="-81.0"),  # no number
        nena(County="RICHLAND COUNTY", Post_Code="0", City="EASTOVER", X="-80.7"),  # no ZIP
        nena(County="RICHLAND COUNTY", X="-90.0"),  # outside the region
    ]
    pts, held = ap.parse_rows(rows, "nena", BBOX, {"County": frozenset({"SUMTER COUNTY"})}, ("City", "Post_Comm"))
    assert held == 1
    assert pts == [
        ("Joan Street", "612A", "Columbia", "29203", -81.0445, 34.0447),  # the unit is dropped
        ("Christine Drive", "5035", "Eastover", "", -80.7, 33.8007),
    ]


def test_openaddresses_rows():
    rows = [{"LON": "4.8952", "LAT": "52.3702", "NUMBER": "1", "STREET": "DAM", "CITY": "AMSTERDAM", "POSTCODE": "1012JS"}]
    assert ap.parse_rows(rows, "openaddresses", [3, 50, 8, 54]) == ([("Dam", "1", "Amsterdam", "1012JS", 4.8952, 52.3702)], 0)


def test_read_points_converts_the_geodatabase_once(tmp_path, monkeypatch):
    zipped = tmp_path / "sc.zip"
    zipped.write_bytes(b"zip")
    monkeypatch.setattr(ap, "fetch", lambda src: zipped)
    monkeypatch.setattr(ap.shutil, "which", lambda _: "/usr/bin/ogr2ogr")
    calls = []

    def ogr(cmd, check):
        calls.append(cmd)
        with open(cmd[cmd.index("GEOMETRY=AS_XY") + 1], "w", newline="") as f:
            w = csv.DictWriter(f, HEAD)
            w.writeheader()
            w.writerow(nena(City="SUMTER"))

    monkeypatch.setattr(ap.subprocess, "run", ogr)
    src = ap.AddressPoints(Source("x/sc.zip", "https://example.invalid/sc.zip", "", ""), "nena", layer="L", gdb="SC/A.gdb",
                           city_fields=("City",))
    assert ap.read_points(src, BBOX) == ([("Christine Drive", "5035", "Sumter", "29150", -80.3528, 33.8007)], 0)
    assert ap.read_points(src, BBOX)[0]  # the second read uses the CSV
    assert len(calls) == 1
    assert "City" in calls[0][calls[0].index("-select") + 1].split(",")


def test_points_join_osm_and_census_and_win_on_position():
    places = [["Columbia", "city", -81.035, 34.0, 130_000]]
    rows = group_streets(
        [("Joan Street", "612", "", "", -81.04452, 34.04475)],  # OSM's, a little off
        places,
        ranges=[("Joan St", "29203", 610, 698, -81.04422, 34.04471, -81.04277, 34.04455)],
        points=[("Joan Street", "612", "Columbia", "29203", -81.0445, 34.0447),
                ("Joan Street", "620", "Columbia", "29203", -81.0441, 34.0447)],
    )
    assert len(rows) == 1  # one street, not three
    name, ctx, nums, rngs = rows[0]
    assert name == "Joan Street" and ctx == "Columbia, 29203"
    assert nums == [["612", -81.0445, 34.0447], ["620", -81.0441, 34.0447]]  # the register's point kept
    assert len(rngs) == 1


def test_a_register_only_street_is_spelled_out_and_osm_spelling_wins():
    places = [["Sumter", "city", -80.34, 33.92, 40_000]]
    rows = group_streets(
        [("Christine Dr", "5001", "", "", -80.3525, 33.8005)],
        places,
        ranges=[("N Greenwood Ave", "29150", 1, 99, -80.3, 33.9, -80.301, 33.901)],
        points=[("Christine Drive", "5035", "Sumter", "29150", -80.3528, 33.8007),
                ("North Greenwood Avenue", "2", "Sumter", "29150", -80.3001, 33.9001)],
    )
    assert sorted(r[0] for r in rows) == ["Christine Dr", "North Greenwood Avenue"]


def test_openaddresses_hold_out_ignores_header_case():
    rows = [{"LON": "4.9", "LAT": "52.4", "NUMBER": "1", "STREET": "DAM", "CITY": "AMSTERDAM", "POSTCODE": "", "DISTRICT": "NOORD"}]
    assert ap.parse_rows(rows, "openaddresses", [3, 50, 8, 54], {"District": frozenset({"NOORD"})}) == ([], 1)
