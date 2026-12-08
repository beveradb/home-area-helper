"""A Canadian province's address points from the National Address Register (Statistics Canada,
catalogue 46-26-0002), as one CSV the pipeline reads with ``AddressPoints(schema="csv")``
(``regions/ca_province.py``).

The register is one zip (1.67 GB) of CSVs split by province code and into parts
(``Addresses/Address_35_part_3.csv``). The province's files are read straight out of the zip:
nothing is unpacked to disk. Run from pipeline/:

    uv run python scripts/make_nar_csv.py on            # -> cache/ca/nar-on.csv
    uv run python scripts/make_nar_csv.py on --delete-zip   # and remove the zip afterwards

(The zip is also removed when under 25 GB of disk is free; it is fetched again for the next
province. The download stops if under 20 GB is free.)

Only the ``Addresses`` files are read: they carry each building's point (``BG_X``, ``BG_Y``) in
Statistics Canada's Lambert projection (EPSG:3347), turned into degrees here with pyproj, and the
census subdivision's name and type; the ``Locations`` files (the same points in degrees, with the
subdivision's code) would need a join on 4.5 million ids for Ontario alone.

What is kept: **one row per civic number per street per municipality** (the index holds a point
per number per street; a tower's 300 units are one row). Columns:

- ``NUMBER``: the civic number with its letter ("12", "12A"; a fraction, "12 1/2", is left as 12).
- ``STREET``: the official name with its type and direction spelled as people write them: "King
  Street West", "McCowan Road"; a numbered road with its type first ("Highway 7", "Line 21",
  "Fire Route 91", "Concession 2", "Road 119"); a numbered street as an ordinal ("14th Street
  West"); a French type before its name ("Rue Principale Est", "Chemin de la Montagne").
- ``CITY``: the mailing municipality, as people write it on an envelope ("Scarborough", "North
  York", not "Toronto" for both), in title case; the census subdivision where there is none.
- ``POSTCODE``: "M5V 3L9".
- ``LON``, ``LAT``: the building's point ("may represent the road access point or driveway");
  where the register has none (11% of Ontario's rows), the middle of its block face.
- ``CSD``: the census subdivision and its type, "Peterborough (CY)": what a region holds out
  for the search answer key.

Rows with no civic number, no street or no point of either kind are left out.

Licence: Statistics Canada Open Licence. Credit: "Adapted from Statistics Canada, National
Address Register, June 2026. This does not constitute an endorsement by Statistics Canada of
this product."
"""

from __future__ import annotations

import csv
import io
import re
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

import requests

sys.path.insert(0, ".")
from hah.address_points import title  # noqa: E402
from hah.regions.ca_province import NAR, PRUID, nar_csv  # noqa: E402
from hah.sources import USER_AGENT, cache_dir  # noqa: E402

MIN_FREE_GB, KEEP_ZIP_ABOVE_GB = 20, 25
COLUMNS = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "CSD"]

#: Canada Post's street type symbols (English), as the register writes them -> the word
TYPES = {
    "ABBEY": "Abbey", "ACRES": "Acres", "ALLEY": "Alley", "AVE": "Avenue", "BAY": "Bay", "BEACH": "Beach", "BEND": "Bend",
    "BLVD": "Boulevard", "BYPASS": "By-pass", "BYWAY": "Byway", "CAMPUS": "Campus", "CAPE": "Cape", "CTR": "Centre",
    "CHASE": "Chase", "CIR": "Circle", "CIRCT": "Circuit", "CLOSE": "Close", "COMMON": "Common", "CONC": "Concession",
    "CRNRS": "Corners", "CRT": "Court", "COVE": "Cove", "CRES": "Crescent", "CRSSRD": "Crossroad", "CRSSNG": "Crossing",
    "CDS": "Cul-de-sac", "DALE": "Dale", "DELL": "Dell", "DIVERS": "Diversion", "DOWNS": "Downs", "DR": "Drive",
    "DRVWAY": "Driveway", "END": "End", "ESPL": "Esplanade", "ESTATE": "Estates", "EXPY": "Expressway", "EXTEN": "Extension",
    "FARM": "Farm", "FIELD": "Field", "FOREST": "Forest", "FRRTE": "Fire Route", "FWY": "Freeway", "FRONT": "Front",
    "GDNS": "Gardens", "GATE": "Gate", "GLADE": "Glade", "GLEN": "Glen", "GREEN": "Green", "GRNDS": "Grounds",
    "GRNWAY": "Greenway", "GROVE": "Grove", "HARBR": "Harbour", "HEATH": "Heath", "HTS": "Heights", "HGHLDS": "Highlands",
    "HWY": "Highway", "HILL": "Hill", "HOLLOW": "Hollow", "INLET": "Inlet", "ISLAND": "Island", "KEY": "Key", "KNOLL": "Knoll",
    "LANDNG": "Landing", "LANE": "Lane", "LMTS": "Limits", "LINE": "Line", "LINK": "Link", "LKOUT": "Lookout", "LOOP": "Loop",
    "MALL": "Mall", "MANOR": "Manor", "MAZE": "Maze", "MEADOW": "Meadow", "MEWS": "Mews", "MOOR": "Moor", "MOUNT": "Mount",
    "MTN": "Mountain", "ORCH": "Orchard", "PARADE": "Parade", "PK": "Park", "PKY": "Parkway", "PASS": "Pass", "PATH": "Path",
    "PTWAY": "Pathway", "PINES": "Pines", "PL": "Place", "PLAT": "Plateau", "PLAZA": "Plaza", "PT": "Point", "PORT": "Port",
    "PVT": "Private", "PROM": "Promenade", "PRMNDE": "Promenade", "PSSGE": "Passage", "QUAY": "Quay", "RAMP": "Ramp",
    "RG": "Range", "RIDGE": "Ridge", "RISE": "Rise", "RD": "Road", "RTE": "Route", "ROUTE": "Route", "ROW": "Row", "RUN": "Run",
    "SIDERD": "Sideroad", "SQ": "Square", "ST": "Street", "SUBDIV": "Subdivision", "TERR": "Terrace", "THICK": "Thicket",
    "TOWERS": "Towers", "TLINE": "Townline", "TRAIL": "Trail", "TRNABT": "Turnabout", "VALE": "Vale", "VIA": "Via",
    "VIEW": "View", "VILLGE": "Village", "VILLAS": "Villas", "VISTA": "Vista", "WALK": "Walk", "WAY": "Way",
    "WLKWAY": "Walkway", "WHARF": "Wharf", "WOOD": "Wood", "WOODS": "Woods", "WYND": "Wynd", "CREST": "Crest",
}
#: French types: written before the name ("Rue Principale"), with French directions after it
FRENCH_TYPES = {
    "ALLÉE": "Allée", "AUT": "Autoroute", "AV": "Avenue", "BOUL": "Boulevard", "CAR": "Carré", "CARREF": "Carrefour",
    "CERCLE": "Cercle", "CH": "Chemin", "CÔTE": "Côte", "COUR": "Cour", "COURS": "Cours", "CROIS": "Croissant",
    "ÉCH": "Échangeur", "ÎLE": "Île", "IMP": "Impasse", "MONTÉE": "Montée", "PARC": "Parc", "PLACE": "Place", "PONT": "Pont",
    "QUAI": "Quai", "RANG": "Rang", "RDPT": "Rond-point", "RLE": "Ruelle", "RUE": "Rue", "SENT": "Sentier",
    "TSSE": "Terrasse", "VOIE": "Voie",
}
DIRECTIONS = {"N": "North", "S": "South", "E": "East", "W": "West", "NE": "Northeast", "NW": "Northwest",
              "SE": "Southeast", "SW": "Southwest"}
FRENCH_DIRECTIONS = {"N": "Nord", "S": "Sud", "E": "Est", "O": "Ouest", "W": "Ouest", "NE": "Nord-Est", "NO": "Nord-Ouest",
                     "NW": "Nord-Ouest", "SE": "Sud-Est", "SO": "Sud-Ouest", "SW": "Sud-Ouest"}
#: a road known by its number has its type first: "Highway 7", "Line 21", "Road 119"
NUMBERED_FIRST = {"HWY", "LINE", "FRRTE", "ROUTE", "RTE", "CONC", "SIDERD", "TLINE", "RD"}
#: a street known by its number is an ordinal: "14 ST W" is "14th Street West"
NUMBERED_ORDINAL = {"ST", "AVE", "BLVD", "DR", "CRES", "CRT", "PL"}


def ordinal(n: str) -> str:
    """'14' -> '14th', '1' -> '1st', '22' -> '22nd', '113' -> '113th'."""
    if n[-2:] in ("11", "12", "13"):
        return n + "th"
    return n + {"1": "st", "2": "nd", "3": "rd"}.get(n[-1], "th")


def street_name(name: str, kind: str, direction: str) -> str:
    """The register's three street columns as people write the street: ('King', 'ST', 'W') ->
    'King Street West'; ('528', 'HWY', '') -> 'Highway 528'; ('Principale', 'RUE', 'E') -> 'Rue
    Principale Est'. The official name keeps its own capitals ('McCowan', 'du Lac-Barnabé')."""
    name, kind, direction = name.strip(), kind.strip().upper(), direction.strip().upper()
    if not name:
        return ""
    if kind in FRENCH_TYPES:
        return " ".join(p for p in (FRENCH_TYPES[kind], name, FRENCH_DIRECTIONS.get(direction, direction.title())) if p)
    word = TYPES.get(kind, title(kind))
    end = DIRECTIONS.get(direction, direction.title())
    if re.fullmatch(r"\d+[A-Za-z]?", name):
        if kind in NUMBERED_FIRST:
            return " ".join(p for p in (word, name, end) if p)
        if kind in NUMBERED_ORDINAL and name.isdigit():
            name = ordinal(name)
    return " ".join(p for p in (name, word, end) if p)


def civic_number(number: str, suffix: str) -> str:
    """'12', 'A' -> '12A'; a fraction ('1/2') is dropped: the index holds a point per number."""
    number, suffix = number.strip(), suffix.strip()
    return number + (suffix.upper() if re.fullmatch(r"[A-Za-z]", suffix) else "") if number else ""


def postal_code(code: str) -> str:
    """'m5v3l9' -> 'M5V 3L9'; '' for anything else."""
    code = re.sub(r"\s", "", code).upper()
    return f"{code[:3]} {code[3:]}" if re.fullmatch(r"[A-Z]\d[A-Z]\d[A-Z]\d", code) else ""


def subdivision(name: str, kind: str) -> str:
    """'Peterborough', 'CY' -> 'Peterborough (CY)'."""
    name, kind = name.strip(), kind.strip()
    return f"{name} ({kind})" if name and kind else name


def address_rows(rows, to_degrees):
    """The kept rows (COLUMNS order) of one Addresses file's ``rows`` (dicts). ``to_degrees``
    turns lists of Lambert x and y into lists of longitude and latitude. Rows already seen
    (the same number, street and subdivision: a building's other units) are the caller's to drop:
    each kept row comes with its key first."""
    batch: list[tuple[tuple, list, float, float]] = []

    def flush():
        if not batch:
            return
        lons, lats = to_degrees([b[2] for b in batch], [b[3] for b in batch])
        for (key, row, _, _), lon, lat in zip(batch, lons, lats, strict=True):
            yield key, [*row[:4], round(float(lon), 6), round(float(lat), 6), row[4]]
        batch.clear()

    for r in rows:
        number = civic_number(r["CIVIC_NO"], r["CIVIC_NO_SUFFIX"])
        street = street_name(r["OFFICIAL_STREET_NAME"], r["OFFICIAL_STREET_TYPE"], r["OFFICIAL_STREET_DIR"])
        if not number or not street:
            continue
        try:
            x, y = float(r["BG_X"]), float(r["BG_Y"])
        except ValueError:
            try:
                x, y = float(r["BF_REPPOINT_X"]), float(r["BF_REPPOINT_Y"])
            except ValueError:
                continue
        csd = subdivision(r["CSD_ENG_NAME"], r["CSD_TYPE_ENG_CODE"])
        city = title(r["MAIL_MUN_NAME"].strip()) or r["CSD_ENG_NAME"].strip()
        batch.append(((csd, street, number), [number, street, city, postal_code(r["MAIL_POSTAL_CODE"]), csd], x, y))
        if len(batch) >= 50_000:
            yield from flush()
    yield from flush()


def download(dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(dest.parent).free / 1e9
    if free < MIN_FREE_GB:
        raise SystemExit(f"only {free:.0f} GB free: the register is 1.7 GB (stopping under {MIN_FREE_GB} GB)")
    tmp = dest.with_name(dest.name + ".part")
    with requests.get(NAR.url, stream=True, timeout=600, headers={"User-Agent": USER_AGENT}) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 22):
                f.write(chunk)
    tmp.replace(dest)
    return dest


def main(code: str, delete_zip: bool = False) -> None:
    from pyproj import Transformer

    pruid = PRUID[code]
    zipped = download(cache_dir() / NAR.key)
    print(f"{zipped.name}: {zipped.stat().st_size / 1e9:.2f} GB", flush=True)
    to_degrees = Transformer.from_crs("EPSG:3347", "EPSG:4326", always_xy=True).transform
    dest = cache_dir() / nar_csv(code).key
    tmp = dest.with_name(dest.name + ".partial")
    seen: set[int] = set()
    counts: Counter = Counter()
    with zipfile.ZipFile(zipped) as z, open(tmp, "w", encoding="utf-8", newline="") as out:
        members = sorted(n for n in z.namelist() if re.fullmatch(rf"Addresses/Address_{pruid}(_part_\d+)?\.csv", n))
        if not members:
            raise SystemExit(f"{zipped}: no Addresses/Address_{pruid}*.csv inside: the register's layout changed")
        w = csv.writer(out)
        w.writerow(COLUMNS)
        for member in members:
            with z.open(member) as f:
                reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))
                for key, row in address_rows(_counted(reader, counts), to_degrees):
                    h = hash(key)
                    if h in seen:
                        continue
                    seen.add(h)
                    w.writerow(row)
                    counts["kept"] += 1
                    counts["postcode"] += bool(row[3])
            print(f"{member}: {counts['read']:,} read, {counts['kept']:,} kept", flush=True)
    tmp.replace(dest)
    print(f"{dest}: {counts['kept']:,} addresses of {counts['read']:,} rows, {counts['postcode']:,} with a postal code, "
          f"{dest.stat().st_size / 1e6:.0f} MB")
    free = shutil.disk_usage(dest.parent).free / 1e9
    if delete_zip or free < KEEP_ZIP_ABOVE_GB:
        zipped.unlink()
        print(f"deleted {zipped.name} ({free:.0f} GB free)")


def _counted(rows, counts: Counter):
    for r in rows:
        counts["read"] += 1
        yield r


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1 or args[0].lower() not in PRUID:
        raise SystemExit(f"usage: make_nar_csv.py <province: {', '.join(PRUID)}> [--delete-zip]")
    main(args[0].lower(), delete_zip="--delete-zip" in sys.argv[1:])
