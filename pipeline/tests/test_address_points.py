import csv
import json
from types import SimpleNamespace

import pytest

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

    def ogr(cmd, check, **kw):
        if cmd[0] == "ogrinfo":  # the layer's fields: all the NENA ones, and the state's own
            return SimpleNamespace(stdout=json.dumps({"layers": [{"fields": [{"name": f} for f in HEAD[2:]]}]}))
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


def test_a_layer_without_every_nena_field_is_read_by_the_ones_it_has(tmp_path, monkeypatch):
    """North Carolina's AddressNC has no AddNum_Pre, and ogr2ogr refuses to select a missing field."""
    zipped = tmp_path / "nc.zip"
    zipped.write_bytes(b"zip")
    monkeypatch.setattr(ap, "fetch", lambda src: zipped)
    monkeypatch.setattr(ap.shutil, "which", lambda _: "/usr/bin/ogr2ogr")
    have = [f for f in ap.NENA_FIELDS if f != "AddNum_Pre"]
    selected = []

    def ogr(cmd, check, **kw):
        if cmd[0] == "ogrinfo":
            # spelled in lower case, with columns of the state's own
            return SimpleNamespace(stdout=json.dumps({"layers": [{"fields": [{"name": f.lower()} for f in [*have, "PlusCode"]]}]}))
        selected.extend(cmd[cmd.index("-select") + 1].split(","))
        with open(cmd[cmd.index("GEOMETRY=AS_XY") + 1], "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["X", "Y", *selected])
            row = {"add_number": "413", "st_name": "PRESIDENTS", "st_postyp": "COURT", "post_comm": "CHARLOTTE",
                   "post_code": "28217", "county": "MECKLENBURG"}
            w.writerow(["-80.8996", "35.1469", *[row.get(f, "") for f in selected]])
            w.writerow(["-77.99", "35.38", *[{**row, "county": "Wayne"}.get(f, "") for f in selected]])

    monkeypatch.setattr(ap.subprocess, "run", ogr)
    src = ap.AddressPoints(Source("x/nc.zip", "https://example.invalid/nc.zip", "", ""), "nena", layer="AddressNC",
                           gdb="AddressNC.gdb", hold_out={"County": frozenset({"WAYNE"})})
    points, held = ap.read_points(src, [-84.9, 33.4, -75.2, 37.05])
    assert selected == [f.lower() for f in have]  # the layer's own spelling, and nothing it lacks
    assert points == [("Presidents Court", "413", "Charlotte", "28217", -80.8996, 35.1469)]
    assert held == 1


def test_a_layer_that_is_not_addresses_is_refused(monkeypatch):
    monkeypatch.setattr(ap.subprocess, "run", lambda cmd, **kw: SimpleNamespace(stdout=json.dumps(
        {"layers": [{"fields": [{"name": "PARNO"}, {"name": "Post_Code"}]}]})))
    with pytest.raises(RuntimeError, match="not a NENA address layer"):
        ap.present_fields("/vsizip/x.zip/Parcels.gdb", "Parcels", list(ap.NENA_FIELDS))


def test_a_register_with_its_own_names_is_read_as_nena(tmp_path, monkeypatch):
    """New York's SAM: NENA's parts under its own names, primary points only, Queens's hyphens."""
    zipped = tmp_path / "ny.zip"
    zipped.write_bytes(b"zip")
    monkeypatch.setattr(ap, "fetch", lambda src: zipped)
    monkeypatch.setattr(ap.shutil, "which", lambda _: "/usr/bin/ogr2ogr")
    aliases = {"AddNum_Pre": "PrefixAddressNumber", "Add_Number": "AddressNumber", "St_Name": "StreetName",
               "St_PosTyp": "PostType", "Post_Comm": "ZipName", "Post_Code": "ZipCode", "County": "CountyName"}
    calls = []

    def ogr(cmd, check, **kw):
        if cmd[0] == "ogrinfo":
            return SimpleNamespace(stdout=json.dumps({"layers": [{"fields": [{"name": f} for f in [*aliases.values(), "PrimaryPoint"]]}]}))
        calls.append(cmd)
        selected = cmd[cmd.index("-select") + 1].split(",")
        with open(cmd[cmd.index("GEOMETRY=AS_XY") + 1], "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["X", "Y", *selected])
            for row in ({"PrefixAddressNumber": "53-", "AddressNumber": "7", "StreetName": "ROCKAWAY BEACH", "PostType": "BOULEVARD",
                         "ZipName": "FAR ROCKAWAY", "ZipCode": "11692", "CountyName": "Queens"},
                        {"AddressNumber": "12", "StreetName": "COURT", "PostType": "STREET", "ZipName": "BINGHAMTON",
                         "ZipCode": "13901", "CountyName": "Broome"}):
                w.writerow([-73.79 if row["CountyName"] == "Queens" else -75.91, 40.59 if row["CountyName"] == "Queens" else 42.1,
                            *[row.get(c, "") for c in selected]])

    monkeypatch.setattr(ap.subprocess, "run", ogr)
    src = ap.AddressPoints(Source("x/ny.zip", "https://example.invalid/ny.zip", "", ""), "nena", layer="L", gdb="A.gdb",
                           aliases=aliases, where="PrimaryPoint = 'Y'", hold_out={"County": frozenset({"BROOME"})})
    points, held = ap.read_points(src, [-80.5, 40.0, -71.2, 45.6])
    assert points == [("Rockaway Beach Boulevard", "53-07", "Far Rockaway", "11692", -73.79, 40.59)]
    assert held == 1
    cmd = calls[0]
    assert cmd[cmd.index("-where") + 1] == "PrimaryPoint = 'Y'"
    assert "AddressNumber" in cmd[cmd.index("-select") + 1].split(",")


def test_fields_are_read_from_the_text_summary_when_the_json_one_fails(monkeypatch):
    """GDAL's JSON summary segfaults on New York's SAM geodatabase; its text summary works."""
    import subprocess

    def run(cmd, **kw):
        if "-json" in cmd:
            raise subprocess.CalledProcessError(-11, cmd)
        return SimpleNamespace(stdout="Layer name: L\nFeature Count: 2\nAddressNumber: Integer (0.0)\n"
                                      "StreetName: String (60.0)\nDateUpdated: DateTime NOT NULL\n")

    monkeypatch.setattr(ap.subprocess, "run", run)
    assert ap.present_fields("x.gdb", "L", ["AddressNumber", "StreetName", "ZipName"], ("AddressNumber", "StreetName")) == [
        "AddressNumber", "StreetName"]


def test_a_ready_made_csv_with_nena_names_is_read_as_nena(tmp_path, monkeypatch):
    """California: OpenAddresses' sources merged into one CSV, the whole street in St_Name."""
    f = tmp_path / "oa.csv"
    f.write_text("X,Y,Add_Number,St_Name,Unit,Post_Comm,Post_Code,County,Source\n"
                 "-118.3015,33.9324,1438,West 112th Street,,Los Angeles,90047,Los Angeles,los_angeles--county\n"
                 "-122.39,40.58,1500,MARKET ST,,REDDING,96001,Shasta,city_of_redding--city\n")
    monkeypatch.setattr(ap, "cache_dir", lambda: tmp_path)
    monkeypatch.setattr(ap, "fetch", lambda src: pytest.fail("a made file is never downloaded"))
    src = ap.AddressPoints(Source("oa.csv", "https://example.invalid", "", "", manual="run the script"), "nena-csv",
                           hold_out={"County": frozenset({"SHASTA"})})
    assert ap.read_points(src, [-125, 32, -113, 43]) == ([("West 112th Street", "1438", "Los Angeles", "90047", -118.3015, 33.9324)], 1)
    missing = ap.AddressPoints(Source("none.csv", "https://example.invalid", "", "", manual="run the script"), "nena-csv")
    with pytest.raises(ap.ManualDownloadRequired, match="run the script"):
        ap.read_points(missing, [-125, 32, -113, 43])


def test_bag_rows():
    """The Dutch register: street, number with its house letter (the addition dropped), postcode
    and woonplaats; withdrawn addresses never reach here (filtered in ogr2ogr's SQL); a held-out
    municipality is counted, not kept."""
    from hah.address_points import parse_rows

    rows = [
        {"openbare_ruimte_naam": "Kalverstraat", "huisnummer": "92", "huisletter": "A", "postcode": "1012PH",
         "woonplaats_naam": "Amsterdam", "bronhouder_identificatie": "0363", "X": "4.8915", "Y": "52.3702"},
        {"openbare_ruimte_naam": "Damrak", "huisnummer": "1", "huisletter": "", "postcode": "1012LG",
         "woonplaats_naam": "Amsterdam", "bronhouder_identificatie": "0363", "X": "4.8945", "Y": "52.3755"},
        {"openbare_ruimte_naam": "Brink", "huisnummer": "3", "huisletter": "", "postcode": "7411BR",
         "woonplaats_naam": "Deventer", "bronhouder_identificatie": "0150", "X": "6.16", "Y": "52.25"},
        {"openbare_ruimte_naam": "Ver weg", "huisnummer": "1", "huisletter": "", "postcode": "",
         "woonplaats_naam": "Elders", "bronhouder_identificatie": "0001", "X": "9.5", "Y": "52.0"},  # outside
    ]
    pts, held = parse_rows(rows, "bag", [3.3, 50.7, 7.3, 53.6], {"bronhouder_identificatie": frozenset({"0150"})})
    assert held == 1
    assert pts == [("Kalverstraat", "92a", "Amsterdam", "1012PH", 4.8915, 52.3702),
                   ("Damrak", "1", "Amsterdam", "1012LG", 4.8945, 52.3755)]


def test_a_number_of_only_zeros_is_not_an_address():
    rows = [{"X": "-72.5", "Y": "44.0", "Add_Number": n, "St_Name": "COLBY", "St_PosTyp": "ROAD", "Post_Comm": "LUNENBURG", "Post_Code": "05906"}
            for n in ("0", "00", "10", "105")]
    points, held = ap.parse_rows(rows, "nena", [-73, 43, -72, 45])
    assert [p[1] for p in points] == ["10", "105"] and held == 0


def test_a_town_written_with_its_kind_first_is_the_town():
    assert ap.nena_city({"Post_Comm": "CITY OF MADISON"}) == "Madison"
    assert ap.nena_city({"Post_Comm": "Village of Shorewood Hills"}) == "Shorewood Hills"
    assert ap.nena_city({"Post_Comm": "TOWN OF"}) == "Town Of"  # nothing follows: left alone
    assert ap.nena_city({"Post_Comm": "Townsend"}) == "Townsend"


def test_a_tally_counts_rows_in_the_box_and_rows_kept():
    """validate.check_shortfalls fails a register whose rows stop reading (its fields changed)."""
    rows = [nena(), nena(St_Name=""), nena(Add_Number=""), nena(X="-90.0")]
    tally: dict = {}
    pts, _ = ap.parse_rows(rows, "nena", BBOX, tally=tally)
    assert len(pts) == 1 and tally == {"inBox": 3, "kept": 1}
