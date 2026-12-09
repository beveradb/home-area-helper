"""Address points: one point per front door or driveway, from a public address register.

OpenStreetMap maps only some addresses (858k in the South Carolina region, perhaps a third of
them) and Census ranges only estimate where a number falls along its block. Where a government
publishes its address points, they go into the street index (``find.group_streets``) beside OSM's,
so "4 Oak Hill Ct, Sumter" lands on the house.

A region names its file in an :class:`AddressPoints` (see ``regions/us_sc.py``). Two schemas:

- ``nena``: the NENA NG911 GIS data model (NENA-STA-006), which US states' 911 address points
  follow (``Add_Number``, ``St_Name``, ``St_PosTyp``, ``Post_Comm``, ``Post_Code``, ...). Read
  from a file geodatabase in a zip with ``ogr2ogr`` (once, into a CSV beside it in the cache).
  A register with the same parts under its own names (New York's SAM: ``AddressNumber``,
  ``StreetName``, ``ZipName``, ...) gives ``aliases``, and is read as NENA.
- ``nena-csv``: a CSV already in the cache with NENA's column names and ``X``/``Y`` (WGS84), as
  ``scripts/make_openaddresses_csv.py`` makes from OpenAddresses' sources for a state with no
  register of its own (California); ``St_Name`` may hold the whole street.
- ``bag``: the Netherlands' Basisregistratie Adressen en Gebouwen, as PDOK's ``bag-light.gpkg``
  (Kadaster, CC0): its ``verblijfsobject`` points (homes, shops, offices) and the middle of each
  ``ligplaats`` (a houseboat's berth) and ``standplaats`` (a mobile home's pitch), each with its
  street, number, house letter, postcode and woonplaats. Read with ``ogr2ogr`` (once, into CSVs
  beside it). ``hold_out`` names municipalities by their CBS code (``bronhouder_identificatie``).
- ``openaddresses``: OpenAddresses' processed output (``number``, ``street``, ``city``,
  ``postcode``, with ``LON``/``LAT``), the same columns for every country it collects.
- ``csv``: a national register published as one delimited text file (plain, gzipped, or a member
  of a zip), read as it streams: ``columns`` says which of its columns is the street, number,
  letter, town, postcode, longitude and latitude (Norway's Matrikkelen, France's Base Adresse
  Nationale). Coordinates must be degrees (WGS84 or ETRS89).
- ``rows``: a register the region reads itself (``rows``: a function yielding one dict per
  address, read as ``csv`` with ``columns``): Hong Kong's Address Lookup Service, nested GeoJSON.

Units ("Apt 3") are dropped: the index holds a point per number per street.

``hold_out`` keeps some areas out of the index so the search corpus can be graded against
points the index has never seen (``docs/TESTING.md``, "Rules"; ``app/corpus/search/README.md``).
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from .sources import ManualDownloadRequired, Source, cache_dir, fetch

# (street, number, city, postcode, lon, lat): the shape of OSM's addresses in find.collect
Point = tuple[str, str, str, str, float, float]

#: the NENA fields read, in order (street name parts, then the rest)
NENA_STREET = ("St_PreMod", "St_PreDir", "St_PreTyp", "St_PreSep", "St_Name", "St_PosTyp", "St_PosDir", "St_PosMod")
NENA_FIELDS = ("AddNum_Pre", "Add_Number", "AddNum_Suf", "Unit", *NENA_STREET, "Inc_Muni", "Uninc_Comm", "Post_Comm",
               "Post_Code", "County")


@dataclass(frozen=True)
class AddressPoints:
    source: Source
    schema: str  # "nena", "nena-csv", "bag", "openaddresses", "csv" or "rows"
    #: inside the zip: the geodatabase and its layer (nena)
    layer: str = ""
    gdb: str = ""
    #: column -> values (upper case) left out of the index: the answer key's areas
    hold_out: dict[str, frozenset[str]] = field(default_factory=dict)
    #: where the town is, first filled one wins (nena). States add their own columns: South
    #: Carolina's ``City`` is filled for 98% of points, NENA's ``Post_Comm`` for a third.
    city_fields: tuple[str, ...] = ("Post_Comm", "Inc_Muni", "Uninc_Comm")
    #: NENA name -> the layer's own name for the same thing (nena), for a register with its own names
    aliases: dict[str, str] = field(default_factory=dict)
    #: an OGR SQL filter on the layer, in its own names (nena): New York's "PrimaryPoint = 'Y'"
    where: str = ""
    #: (csv) our name -> the file's column: street, number, lon, lat (required); letter, city, postcode
    columns: dict[str, str] = field(default_factory=dict)
    delimiter: str = ","
    encoding: str = "utf-8-sig"
    #: (csv) in a zip: the end of the member's name (".csv"); every member that matches is read
    member: str = ""
    #: (csv) the register writes names in capitals ("STORGATA"): title-case streets and towns
    title_case: bool = False
    #: (csv) only its towns are in capitals ("OSLO", Norway's post towns): title-case those alone
    title_city: bool = False
    #: (rows) the register's addresses, one dict each, read with ``columns``
    rows: Callable[[], Iterable[dict]] | None = None


def title(s: str) -> str:
    """'ASHWELLS ROAD' -> 'Ashwells Road' (keeps 'McDonald', '9th', "O'Neill's")."""
    out = s.title()
    out = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), out)
    out = re.sub(r"\b(\d+)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), out)
    return re.sub(r"'S\b", "'s", out)


def _v(r: dict, k: str) -> str:
    v = (r.get(k) or "").strip()
    return "" if v.lower() == "null" else v


def nena_street(r: dict, abbreviate: dict[str, str] | None = None) -> str:
    """NENA street parts joined and title-cased: 'NORTH' 'GREENWOOD' 'AVENUE' -> 'North Greenwood
    Avenue' (or, given USPS abbreviations for directions and types, 'N Greenwood Ave')."""
    parts: list[str] = []
    fields = [(f, _v(r, f)) for f in NENA_STREET]
    for i, (f, v) in enumerate(fields):
        # Horry County fills St_PreMod with the name's first letters ("LAM" before "LAMPWICK")
        later = [w.upper() for _, w in fields[i + 1:] if w]
        if not v or (f == "St_PreMod" and any(w.startswith(v.upper()) for w in later)):
            continue
        if abbreviate and f in ("St_PreDir", "St_PosTyp", "St_PosDir") and v.upper() in abbreviate:
            parts.append(abbreviate[v.upper()])
        else:
            parts.append(title(v))
    return " ".join(parts)


def nena_number(r: dict) -> str:
    pre, num = _v(r, "AddNum_Pre"), _v(r, "Add_Number")
    # Queens's hyphenated numbers: "53-" and 7 is "53-07", as it's written (the number is an integer)
    if pre.endswith("-") and num.isdigit() and len(num) == 1:
        num = "0" + num
    return f"{pre}{num}{_v(r, 'AddNum_Suf')}".replace(" ", "")


#: what NENA files put where there is no town
NOT_A_TOWN = {"UNINCORPORATED", "INCORPORATED", "UNKNOWN", "NONE", "COUNTY"}


#: a municipality's kind before its name, as some registers fill the town
OF_PREFIX = re.compile(r"^(city|town|village|borough|township)\s+of\s+(?=\S)", re.I)


def nena_city(r: dict, fields: tuple[str, ...] = ("Post_Comm", "Inc_Muni", "Uninc_Comm")) -> str:
    """The postal town people write after the street, else the municipality or community."""
    for f in fields:
        v = _v(r, f)
        if v and v.upper() not in NOT_A_TOWN:
            # "CITY OF MADISON", "Village of Shorewood" (Wisconsin's and Pittsburgh's registers):
            # the town is what follows, as people write it
            return title(OF_PREFIX.sub("", v))
    return ""


def present_fields(gdb: str, layer: str, wanted: list[str], required: tuple[str, ...] = ("Add_Number", "St_Name")) -> list[str]:
    """Those of ``wanted`` the layer has, spelled as the layer spells them. States keep to the
    NENA names but not all of them (North Carolina's AddressNC has no ``AddNum_Pre``), and
    ogr2ogr refuses a ``-select`` that names a missing field."""
    try:
        info = subprocess.run(["ogrinfo", "-so", "-json", gdb, layer], check=True, capture_output=True, text=True)
        names = [f["name"] for lyr in json.loads(info.stdout)["layers"] for f in lyr["fields"]]
    except subprocess.CalledProcessError:
        # GDAL's JSON summary crashes on New York's SAM geodatabase (a segfault, GDAL 3.13.3): its
        # text summary lists the fields as "Name: Type (width)"
        info = subprocess.run(["ogrinfo", "-so", gdb, layer], check=True, capture_output=True, text=True)
        names = re.findall(r"^(\w+): (?:String|Integer|Integer64|Real|Date|DateTime|Time|Binary)\b", info.stdout, re.M)
    have = {n.lower(): n for n in names}
    missing = [f for f in wanted if f.lower() not in have]
    if any(f in required for f in missing):
        raise RuntimeError(f"{gdb} {layer} has no {' or '.join(missing)}: not a NENA address layer")
    return [have[f.lower()] for f in wanted if f.lower() in have]


def nena_csv(ap: AddressPoints) -> Path:
    """The geodatabase's points as a CSV in WGS84 (``X``, ``Y`` and NENA_FIELDS), made once with
    ogr2ogr beside the downloaded zip."""
    zipped = fetch(ap.source)
    fields = [ap.aliases.get(f, f) for f in dict.fromkeys([*NENA_FIELDS, *ap.city_fields])]
    required = tuple(ap.aliases.get(f, f) for f in ("Add_Number", "St_Name"))
    # named after the columns it holds (and its filter): a region asking for another gets a new CSV
    tag = hashlib.sha1((",".join(fields) + ap.where).encode()).hexdigest()[:8]
    out = zipped.with_name(f"{zipped.stem}.{tag}.csv")
    if out.exists() and out.stat().st_size > 0 and out.stat().st_mtime >= zipped.stat().st_mtime:
        return out
    if not shutil.which("ogr2ogr"):
        raise RuntimeError("ogr2ogr (GDAL) is needed to read address points: brew install gdal")
    tmp = out.with_name(out.name + ".partial.csv")
    gdb = f"/vsizip/{zipped}/{ap.gdb}"
    try:
        where = ["-where", ap.where] if ap.where else []
        subprocess.run(["ogr2ogr", "-f", "CSV", "-t_srs", "EPSG:4326", "-lco", "GEOMETRY=AS_XY", str(tmp),
                        gdb, ap.layer, "-select", ",".join(present_fields(gdb, ap.layer, fields, required)), *where],
                       check=True)
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)
    return out


#: the BAG's layers with addresses, and how each gives a point (``ogr2ogr``'s SQLite dialect)
BAG_LAYERS = {"verblijfsobject": "geom", "ligplaats": "ST_Centroid(geom)", "standplaats": "ST_Centroid(geom)"}
BAG_FIELDS = ("openbare_ruimte_naam", "huisnummer", "huisletter", "postcode", "woonplaats_naam", "bronhouder_identificatie")
#: addresses withdrawn, never built or entered by mistake
BAG_GONE = ("ingetrokken", "niet gerealiseerd", "ten onrechte")


def bag_csvs(ap: AddressPoints) -> list[Path]:
    """The BAG's addresses as CSVs in WGS84 (``X``, ``Y`` and BAG_FIELDS), one per layer, made once
    with ogr2ogr beside the downloaded GeoPackage."""
    gpkg = fetch(ap.source)
    if not shutil.which("ogr2ogr"):
        raise RuntimeError("ogr2ogr (GDAL) is needed to read address points: brew install gdal")
    gone = " AND ".join(f"lower(status) NOT LIKE '%{g}%'" for g in BAG_GONE)
    outs = []
    for layer, point in BAG_LAYERS.items():
        out = gpkg.with_name(f"{gpkg.stem}.{layer}.csv")
        outs.append(out)
        if out.exists() and out.stat().st_size > 0 and out.stat().st_mtime >= gpkg.stat().st_mtime:
            continue
        tmp = out.with_name(out.name + ".partial.csv")
        sql = f"SELECT {', '.join(BAG_FIELDS)}, {point} AS geom FROM {layer} WHERE {gone}"
        try:
            subprocess.run(["ogr2ogr", "-f", "CSV", "-t_srs", "EPSG:4326", "-s_srs", "EPSG:28992",
                            "-lco", "GEOMETRY=AS_XY", "-dialect", "SQLite", "-sql", sql, str(tmp), str(gpkg)], check=True)
            tmp.replace(out)
        finally:
            tmp.unlink(missing_ok=True)
    return outs


def bag_number(r: dict) -> str:
    """'92' and 'A' -> '92a', as the Dutch write it; an addition ("-2", "II": a flat) is dropped."""
    return f"{_v(r, 'huisnummer')}{_v(r, 'huisletter').lower()}"


def _held(r: dict, hold_out: dict[str, frozenset[str]]) -> bool:
    return any((r.get(k) or r.get(k.upper()) or "").strip().upper() in vs for k, vs in hold_out.items())


def parse_rows(rows, schema: str, bbox: list[float], hold_out: dict[str, frozenset[str]] | None = None,
               city_fields: tuple[str, ...] = ("Post_Comm", "Inc_Muni", "Uninc_Comm"), tally: dict | None = None) -> tuple[list[Point], int]:
    """The points inside ``bbox`` with a number and a street, and how many were held out.
    ``tally`` counts the rows inside the box (``inBox``) and those kept (``kept``): a register
    whose numbers or streets don't read is a shortfall ``hah validate`` fails."""
    tally = tally if tally is not None else {}
    tally.setdefault("inBox", 0)
    tally.setdefault("kept", 0)
    w, s, e, n = bbox
    out: list[Point] = []
    held = 0
    for r in rows:
        if hold_out and _held(r, hold_out):
            held += 1
            continue
        try:
            lon, lat = (float(r["X"]), float(r["Y"])) if schema in ("nena", "bag") else (float(r["LON"]), float(r["LAT"]))
        except (KeyError, TypeError, ValueError):
            continue
        if not (w <= lon <= e and s <= lat <= n):
            continue
        tally["inBox"] += 1
        if schema == "bag":
            number, street, city, code = bag_number(r), _v(r, "openbare_ruimte_naam"), _v(r, "woonplaats_naam"), _v(r, "postcode")
        elif schema == "nena":
            if not _v(r, "St_Name"):
                continue  # a type ("Drive") with no name
            number, street, city, code = nena_number(r), nena_street(r), nena_city(r, city_fields), _v(r, "Post_Code")
            code = code if re.fullmatch(r"\d{5}(-?\d{4})?", code) else ""  # "0" where unknown
            code = code[:5]
        else:
            number, street, city, code = _v(r, "NUMBER"), title(_v(r, "STREET")), title(_v(r, "CITY")), _v(r, "POSTCODE")
        if not number or not street or not any(ch.isdigit() for ch in number):
            continue
        if not number.strip("0"):
            continue  # "0 Colby Road": a parcel with no house yet (Vermont's file has thousands)
        tally["kept"] += 1
        out.append((street, number, city, code, round(lon, 5), round(lat, 5)))
    return out, held


def csv_rows(ap: AddressPoints):
    """The rows of a ``csv`` register as dicts, streamed from the file as published."""
    import gzip
    import io
    import zipfile

    path = fetch(ap.source)

    def rows(stream):
        yield from csv.DictReader(io.TextIOWrapper(stream, encoding=ap.encoding, newline=""), delimiter=ap.delimiter)

    name = path.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            members = [n for n in z.namelist() if n.lower().endswith((ap.member or ".csv").lower()) and not n.startswith("__MACOSX/")]
            if not members:
                raise RuntimeError(f"{path}: no member ending {ap.member or '.csv'!r}")
            for m in members:
                with z.open(m) as f:
                    yield from rows(f)
    elif name.endswith(".gz"):
        with gzip.open(path, "rb") as f:
            yield from rows(f)
    else:
        with open(path, "rb") as f:
            yield from rows(f)


def parse_csv_rows(rows, ap: AddressPoints, bbox: list[float], tally: dict | None = None) -> tuple[list[Point], int]:
    """The points of a ``csv`` register inside ``bbox`` with a number and a street, and how many were held out
    (``tally``: as ``parse_rows``)."""
    tally = tally if tally is not None else {}
    tally.setdefault("inBox", 0)
    tally.setdefault("kept", 0)
    c = ap.columns
    for need in ("street", "number", "lon", "lat"):
        if need not in c:
            raise ValueError(f"csv address points need a {need!r} column")
    w, s, e, n = bbox
    out: list[Point] = []
    held = 0
    fix = title if ap.title_case else (lambda v: v)
    fix_city = title if (ap.title_case or ap.title_city) else (lambda v: v)
    for r in rows:
        if ap.hold_out and _held(r, ap.hold_out):
            held += 1
            continue
        try:
            lon, lat = float(r[c["lon"]].replace(",", ".")), float(r[c["lat"]].replace(",", "."))
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if not (w <= lon <= e and s <= lat <= n):
            continue
        tally["inBox"] += 1
        street, number = _v(r, c["street"]), _v(r, c["number"])
        if "letter" in c:
            number += _v(r, c["letter"]).lower()
        number = number.replace(" ", "")
        if not number or not street or not any(ch.isdigit() for ch in number):
            continue
        tally["kept"] += 1
        out.append((fix(street), number, fix_city(_v(r, c["city"])) if "city" in c else "", _v(r, c["postcode"]) if "postcode" in c else "",
                    round(lon, 5), round(lat, 5)))
    return out, held


def read_points(ap: AddressPoints, bbox: list[float], tally: dict | None = None) -> tuple[list[Point], int]:
    """A region's address points, less those held out (and how many were). ``tally``: rows in the
    box and rows kept (``parse_rows``)."""
    if ap.schema == "csv":
<<<<<<< HEAD
        return parse_csv_rows(csv_rows(ap), ap, bbox)
    if ap.schema == "rows":
        if ap.rows is None:
            raise ValueError("rows address points need their rows")
        return parse_csv_rows(ap.rows(), ap, bbox)
=======
        return parse_csv_rows(csv_rows(ap), ap, bbox, tally)
>>>>>>> origin/main
    if ap.schema == "bag":
        points: list[Point] = []
        held = 0
        for path in bag_csvs(ap):
            with open(path, encoding="utf-8", newline="") as f:
                got, h = parse_rows(csv.DictReader(f), "bag", bbox, ap.hold_out, tally=tally)
            points += got
            held += h
        return points, held
    if ap.schema == "nena":
        path = nena_csv(ap)
    elif ap.schema == "nena-csv":
        # made by a script, never downloaded: the source's URL is a page about it, not the file
        path = cache_dir() / ap.source.key
        if not path.exists() or path.stat().st_size == 0:
            raise ManualDownloadRequired(f"{path} is missing.\n{ap.source.manual or ''}")
    elif ap.schema == "openaddresses":
        path = fetch(ap.source)
    else:
        raise ValueError(f"unknown address point schema {ap.schema!r}")
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if ap.schema == "openaddresses":
            reader = ({k.upper(): v for k, v in r.items()} for r in reader)
        else:
            # a state may spell a NENA field in another case ("add_number"): read by the standard's
            canon = {f.lower(): f for f in dict.fromkeys([*NENA_FIELDS, *ap.city_fields, *ap.hold_out])}
            canon |= {own.lower(): nena for nena, own in ap.aliases.items()}
            reader.fieldnames = [canon.get(f.lower(), f) for f in reader.fieldnames or []]
        return parse_rows(reader, "nena" if ap.schema == "nena-csv" else ap.schema, bbox, ap.hold_out, ap.city_fields, tally)
