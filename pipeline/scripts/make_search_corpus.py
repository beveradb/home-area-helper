"""Build the scored place-search corpus (app/corpus/search/<region>.jsonl) from sources that
aren't ours: real queries people would type or paste, each with the right answer.

The answer keys must be independent of the index under test (OpenStreetMap, plus Census TIGER
address ranges in the USA), so they come from:

- gb: HM Land Registry Price Paid (real addresses, England and Wales; OGL), located by their
  postcode in OS Code-Point Open (OGL); OS Open Names (roads, towns, villages, stations; OGL).
- us-sc: South Carolina's statewide NG911 address points (3.1M, the source OpenAddresses lists as
  us/sc/statewide; public records, not for commercial solicitation), and Census ZIP Code
  Tabulation Area centres.

Sources, in ~/Projects/beveradb/hah-data-cache/corpus/:
- pp-monthly.csv: http://prod.publicdata.landregistry.gov.uk.s3-website-eu-west-1.amazonaws.com/pp-monthly-update-new-version.csv
- opname_csv_gb.zip: https://api.os.uk/downloads/v1/products/OpenNames/downloads?area=GB&format=CSV&redirect
- sc-addresses-all.csv: unzip https://data.openaddresses.io/cache/uploads/jeffdefacto/2025-11-11-05ekg/SC.zip, then
  ogr2ogr -f CSV -t_srs EPSG:4326 -lco GEOMETRY=AS_XY sc-addresses-all.csv SC/StatewideAddresses.gdb StatewideAddresses \
    -select AddNum_Pre,Add_Number,AddNum_Suf,Unit,St_PreMod,St_PreDir,St_PreTyp,St_PreSep,St_Name,St_PosTyp,St_PosDir,St_PosMod,Inc_Muni,Uninc_Comm,Post_Comm,Post_Code,County,City
- us-nc: AddressNC (NC OneMap's statewide address points; free and unrestricted use), the two
  counties the region holds out of the index; Census ZIP centres; the Census place gazetteer
  (us/2025_Gaz_place_national.zip, from
  https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip).
  The address points are the region's own file (hah.regions.us_nc.ADDRESS_POINTS), read from the
  CSV the pipeline makes of it.
- us-tx: StratMap Address Points (TxGIO; CC0) from the two counties the region holds out
  (McLennan and Milam); Census ZIP centres; the Census place gazetteer. The file is the region's
  own (hah.regions.us_tx.ADDRESS_POINTS), fetched once in a browser (its server refuses scripts).
- us-ny: NYS SAM address points (NYS ITS; CC0), primary points, from the two counties the region
  holds out (Broome and Schoharie); Census ZIP centres; the Census place gazetteer. The file is the
  region's own (hah.regions.us_ny.ADDRESS_POINTS), read by NENA's names through its aliases.
- us-ca: OpenAddresses' California sources (counties and cities; terms per source, see
  DATA-SOURCES.md) merged by make_openaddresses_csv.py, from the two counties the region holds out
  (Solano and Shasta); Census ZIP centres; the Census place gazetteer.
- Code-Point Open and the ZCTA gazetteer are already in the cache (geocode/, us/).

Sampling is seeded, so the same sources give the same corpus. Run from pipeline/:

    uv run python scripts/make_search_corpus.py gb
    uv run python scripts/make_search_corpus.py us-sc
    uv run python scripts/make_search_corpus.py us-nc
    uv run python scripts/make_search_corpus.py us-nc-reference   # reference/us-nc.jsonl: not an answer key
    uv run python scripts/make_search_corpus.py us-tx
    uv run python scripts/make_search_corpus.py us-tx-reference
    uv run python scripts/make_search_corpus.py us-ny
    uv run python scripts/make_search_corpus.py us-ny-reference
    uv run python scripts/make_search_corpus.py us-ca
    uv run python scripts/make_search_corpus.py us-ca-reference
    uv run python scripts/make_search_corpus.py us-fl             # any other state (make_us_state.py)
    uv run python scripts/make_search_corpus.py us-fl-reference
    uv run python scripts/make_search_corpus.py nl            # after `hah build nl` (its postcodes)
    uv run python scripts/make_search_corpus.py nl-reference

Each line: {"q", "cat", "at": [lon, lat], "km", "src", "want"?}. `km` is how far from `at` a
result may be and still count: a postcode's point is not the house, a road's point is somewhere
along it. `want` is the kind the result must be, where that matters ("address").
"""

from __future__ import annotations

import csv
import io
import json
import os
import random
import re
import sys
import zipfile
from pathlib import Path

from hah.address_points import nena_city, nena_number, nena_street, title
from pyproj import Transformer

CACHE = Path.home() / "Projects/beveradb/hah-data-cache"
CORPUS = CACHE / "corpus"
OUT = Path(__file__).resolve().parents[2] / "app/corpus/search"
SEED = 20261202

BNG = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)


def bng(x: float, y: float) -> list[float]:
    lon, lat = BNG.transform(x, y)
    return [round(lon, 5), round(lat, 5)]


def code_point() -> dict[str, list[float]]:
    """Every GB postcode's point, 'CO91PH' -> [lon, lat]."""
    pts: dict[str, list[float]] = {}
    with zipfile.ZipFile(CACHE / "geocode/codepo_gb.zip") as z:
        for name in z.namelist():
            if not (name.startswith("Data/CSV/") and name.endswith(".csv")):
                continue
            for row in csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8")):
                pc, _q, x, y = row[0], row[1], row[2], row[3]
                if x and y and int(x) > 0:
                    pts[pc.replace(" ", "")] = bng(int(x), int(y))
    return pts


def price_paid(rng: random.Random, pcs: dict[str, list[float]], n: int) -> list[dict]:
    """Real addresses from house sales, in the shapes people paste them."""
    rows = []
    with open(CORPUS / "pp-monthly.csv", encoding="utf-8") as f:
        for r in csv.reader(f):
            pc, paon, saon, street, locality, town = r[3], r[7], r[8], r[9], r[10], r[11]
            if not (pc and paon and street) or pc.replace(" ", "") not in pcs:
                continue
            rows.append((pc, paon, saon, street, locality, town))
    rng.shuffle(rows)
    out: list[dict] = []
    seen: set[str] = set()
    for pc, paon, saon, street, locality, town in rows:
        if len(out) >= n:
            break
        # "FELLOW HOUSE, 12": a building name then its number; keep numbered houses only, as
        # a named house ("ROSE COTTAGE") is in no open index
        m = re.fullmatch(r"(?:(.+?),\s*)?(\d+[A-Z]?)", paon)
        if not m:
            continue
        building, number = m.group(1), m.group(2)
        key = f"{number} {street} {town}"
        if key in seen:
            continue
        seen.add(key)
        at = pcs[pc.replace(" ", "")]
        place = title(locality or town)
        line = f"{number} {title(street)}"
        flat = title(saon) if saon else ""
        if building:
            line = f"{title(building)}, {line}"
        # Google's shape: "12 Maurice Browne Avenue, London NW7 1SP, UK"; then without the
        # postcode (from a letter, a listing); a flat number in front where the sale had one
        variant = len(out) % 3
        if variant == 0:
            q, cat = f"{line}, {title(town)} {pc}, UK", "address-with-postcode"
        elif variant == 1:
            q, cat = f"{line}, {place}", "address"
        else:
            q, cat = f"{number} {title(street)} {title(town)}".lower(), "address-typed"
        if flat and variant != 2:
            q, cat = f"{flat}, {q}", cat + "-flat"
        # the postcode's point is within a street or two of the door
        out.append({"q": q, "cat": cat, "at": at, "km": 0.6, "src": "land-registry-price-paid"})
    return out


def open_names(rng: random.Random, per: dict[str, int]) -> list[dict]:
    """Roads, settlements and stations from OS Open Names."""
    buckets: dict[str, list[list[str]]] = {k: [] for k in per}
    with zipfile.ZipFile(CORPUS / "opname_csv_gb.zip") as z:
        for name in z.namelist():
            if not (name.startswith("Data/") and name.endswith(".csv")):
                continue
            for r in csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8")):
                local = r[7]
                k = {"Named Road": "road", "City": "town", "Town": "town", "Village": "village", "Hamlet": "hamlet",
                     "Suburban Area": "suburb", "Railway Station": "station"}.get(local)
                if k in buckets:
                    buckets[k].append(r)
    out: list[dict] = []
    for k, rows in buckets.items():
        rng.shuffle(rows)
        for r in rows[: per[k]]:
            name1, name2 = r[2], r[4]
            x, y = float(r[8]), float(r[9])
            mbr = [float(v) for v in r[12:16]] if r[12] else [x, y, x, y]
            # how far a result may be: half the feature's box, at least 0.5 km for a road and 2 km for a place
            half = max(mbr[2] - mbr[0], mbr[3] - mbr[1]) / 2000
            populated, district, county = r[18], r[21], r[24]
            at = bng(x, y)
            if k == "road":
                where = populated or district
                if not where:
                    continue
                out.append({"q": f"{name1}, {where}", "cat": "road", "at": at, "km": round(max(0.5, half + 0.3), 2), "src": "os-open-names"})
            elif k == "station":
                out.append({"q": name1 if "station" in name1.lower() else f"{name1} station", "cat": "station", "at": at, "km": 0.5, "src": "os-open-names"})
            else:
                tol = round(max(2.0 if k in ("town", "suburb") else 1.0, half), 2)
                # a bare name is ambiguous (several Newports): judged on the first five
                out.append({"q": name1, "cat": f"{k}-bare", "at": at, "km": tol, "src": "os-open-names", "top": 5})
                out.append({"q": f"{name1}, {county or district}", "cat": k, "at": at, "km": tol, "src": "os-open-names"})
                if name2:  # Welsh and Gaelic names
                    out.append({"q": name2, "cat": f"{k}-other-language", "at": at, "km": tol, "src": "os-open-names", "top": 5})
    return out


def postcodes(rng: random.Random, pcs: dict[str, list[float]], n: int) -> list[dict]:
    keys = sorted(pcs)
    out = []
    for i, pc in enumerate(rng.sample(keys, n)):
        spaced = f"{pc[:-3]} {pc[-3:]}"
        q = [spaced, pc.lower(), spaced.lower(), f" {spaced} "][i % 4]
        out.append({"q": q, "cat": "postcode", "at": pcs[pc], "km": 0.05, "src": "os-code-point-open"})
    return out


def gb() -> list[dict]:
    rng = random.Random(SEED)
    pcs = code_point()
    cases = price_paid(rng, pcs, 300)
    cases += open_names(rng, {"road": 150, "town": 60, "village": 80, "hamlet": 40, "suburb": 40, "station": 60})
    cases += postcodes(rng, pcs, 40)
    return cases


#: USPS abbreviations, as Google writes US addresses ("N Greenwood Ave")
USPS = {
    "AVENUE": "Ave", "STREET": "St", "ROAD": "Rd", "DRIVE": "Dr", "LANE": "Ln", "COURT": "Ct", "CIRCLE": "Cir",
    "BOULEVARD": "Blvd", "PLACE": "Pl", "HIGHWAY": "Hwy", "PARKWAY": "Pkwy", "TRAIL": "Trl", "TERRACE": "Ter",
    "LOOP": "Loop", "WAY": "Way", "RUN": "Run", "POINT": "Pt", "COVE": "Cv", "CROSSING": "Xing", "EXTENSION": "Ext",
    "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W", "NORTHEAST": "NE", "NORTHWEST": "NW", "SOUTHEAST": "SE",
    "SOUTHWEST": "SW",
}


#: How a register spells a numbered highway (NENA ``St_PreTyp``), and the letters people write.
#: North Carolina's register has "NORTH CAROLINA HIGHWAY" "16"; nobody types that. South
#: Carolina's has plain "HIGHWAY", which is what people type, so it needs no entry.
ROUTES = {"NORTH CAROLINA HIGHWAY": "NC", "UNITED STATES HIGHWAY": "US", "INTERSTATE": "I"}


def route_street(r: dict, variant: int) -> str | None:
    """A numbered highway the way people write it, one way per query shape: Google's "NC-16 S",
    a letter's "NC Highway 16 South", typed "nc 16 s", a listing's "NC Hwy 16 S". None when the
    street isn't one (or HAH_CORPUS_REGISTER_SPELLING=1 asks for the register's own words)."""
    letters = ROUTES.get((r.get("St_PreTyp") or "").strip().upper())
    number = (r.get("St_Name") or "").strip()
    if not letters or not re.fullmatch(r"\d+[A-Za-z]?", number) or os.environ.get("HAH_CORPUS_REGISTER_SPELLING"):
        return None
    before = " ".join(title(v) for v in ((r.get(k) or "").strip() for k in ("St_PreMod", "St_PreDir")) if v and v.lower() != "null")
    way = (r.get("St_PosDir") or "").strip().upper()
    short = USPS.get(way, title(way))
    middle = [f"{letters}-{number}", f"{letters} Highway {number}", f"{letters} {number}", f"{letters} Hwy {number}"][variant]
    after = title(way) if variant == 1 else short
    return " ".join(x for x in (before, middle, after) if x)


def us_addresses(rng: random.Random, ap, rows_csv: Path, abbr: str, src: str, n: int = 600, statewide: bool = False,
                 bare_ok: bool = False) -> list[dict]:
    """Real addresses from a state's NENA address points, in the shapes people type and paste
    them, drawn only from the counties the region holds out of its index (the same number from
    each), so the corpus never grades the index against itself.

    ``statewide`` draws from every other county instead: addresses that ARE in the index. Not an
    answer key (see reference/ in the corpus README): it shows what the points changed."""
    # the column the region holds areas out by: counties, or ZIP codes in a state with few counties
    column, held = next(iter(ap.hold_out.items()))
    out: list[dict] = []
    by_county: dict[str, list[dict]] = {"": []} if statewide else {c: [] for c in sorted(held)}
    # a register with its own names (New York's SAM) is read by NENA's, as the index reads it
    own = {v: k for k, v in getattr(ap, "aliases", {}).items()}
    with open(rows_csv, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        reader.fieldnames = [own.get(c, c) for c in reader.fieldnames or []]
        for i, r in enumerate(reader):
            county = (r[column] or "").strip().upper()
            if not (r["Add_Number"] and r["St_Name"] and r["X"]):
                continue
            if statewide and county not in held:
                # a reservoir of 4n rows: the file has millions
                pool = by_county[""]
                if len(pool) < 4 * n:
                    pool.append(r)
                elif (j := rng.randrange(i + 1)) < 4 * n:
                    pool[j] = r
            elif not statewide and county in by_county:
                by_county[county].append(r)
    pools = [rng.sample(rows, min(2000, len(rows))) for rows in by_county.values()]
    picked = 0
    per = n // len(pools)
    for rows in pools:
        k = 0
        for r in rows:
            if k >= per:
                break
            city = nena_city(r, ap.city_fields)
            zip_ = (r.get("Post_Code") or "").strip()
            # a register with no towns or ZIP codes (New Hampshire's, Montana's): a number and a
            # street are all there is to type, so every case from it is the street-only shape
            bare = not city or not re.fullmatch(r"\d{5}", zip_)
            if bare and not bare_ok:
                continue
            number = nena_number(r)
            if not number.strip("0"):
                continue  # "0 Colby Rd": a parcel with no house, not an address anyone types
            unit = (r.get("Unit") or "").strip()
            unit = "" if unit == "null" else unit
            # a bare unit number is written "Apt 928" by Google
            unit = f"Apt {unit}" if re.fullmatch(r"[0-9A-Za-z-]+", unit) else title(unit)
            at = [round(float(r["X"]), 5), round(float(r["Y"]), 5)]
            v = 3 if bare else picked % 4
            short, long = route_street(r, v) or nena_street(r, USPS), route_street(r, v) or nena_street(r)
            if v == 0:  # Google's shape
                q, cat = f"{number} {short}{', ' + unit if unit else ''}, {city}, {abbr} {zip_}, USA", "address-google"
            elif v == 1:
                q, cat = f"{number} {long}, {city}", "address"
            elif v == 2:
                q, cat = f"{number} {short} {city} {abbr} {zip_}".lower(), "address-typed"
            else:
                q, cat = f"{number} {short}", "address-street-only"
            picked += 1
            k += 1
            # with no town, several streets share the name: the map view settles it in the app,
            # so the right one need only be among the first five
            top = {"top": 5} if cat == "address-street-only" else {}
            # an address point is the door or the parcel; a block's interpolation can be half a
            # block out, so 0.3 km for an address. A street with no number found still helps,
            # so `want` isn't set: the scorecard's `address` share says how often it was exact
            county = title(r["County"])
            out.append({"q": q, "cat": cat, "at": at, "km": 0.3, "src": src, "county": county, **top})
    return out


def us_zips(rng: random.Random, prefixes: range, n: int = 40) -> list[dict]:
    """ZIP codes from the Census ZCTA gazetteer. A weak key (it is also the index), kept because
    a ZIP lookup is a table lookup and this catches a parser that breaks it."""
    zips = CACHE / "us/2026_Gaz_zcta_national.zip"
    if not zips.exists():
        return []
    with zipfile.ZipFile(zips) as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        rows = [r for r in csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter="|")][1:]
    mine = [r for r in rows if r[0].strip()[:3] in {f"{p:03d}" for p in prefixes}]
    return [{"q": r[0].strip(), "cat": "zip", "at": [round(float(r[-1].strip()), 5), round(float(r[-2].strip()), 5)], "km": 3.0,
             "src": "census-zcta-gazetteer"} for r in rng.sample(mine, min(n, len(mine)))]


#: https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip
PLACE_GAZETTEER = CACHE / "us/2025_Gaz_place_national.zip"
#: what the gazetteer adds to a place's name to say what it is
PLACE_KINDS = {" city": "town", " town": "town", " village": "town", " CDP": "cdp"}


def us_places(rng: random.Random, usps: str, per: dict[str, int]) -> list[dict]:
    """Cities, towns and villages (incorporated places) and census-designated places (named
    communities with no government of their own) from the Census place gazetteer: the middle of
    each place's own outline, which is not where OpenStreetMap puts its name. Not in the index
    (OSM's US place names came from the USGS's GNIS, a different list)."""
    buckets: dict[str, list[tuple[str, list[float], float]]] = {k: [] for k in per}
    with zipfile.ZipFile(PLACE_GAZETTEER) as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        reader = csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter="|")
        reader.fieldnames = [f.strip() for f in reader.fieldnames or []]
        for r in reader:
            if r["USPS"].strip() != usps:
                continue
            full = r["NAME"].strip()
            suffix = next((s for s in PLACE_KINDS if full.endswith(s)), None)
            if not suffix or "(" in full or "/" in full or "-" in full:
                continue  # "Butner town (part)", consolidated and hyphenated twin places
            k = PLACE_KINDS[suffix]
            if k in buckets:
                # how far a result may be: the place's own radius (as a circle of its land), at least 2 km
                radius = (float(r["ALAND"]) / 3.14159) ** 0.5 / 1000
                at = [round(float(r["INTPTLONG"]), 5), round(float(r["INTPTLAT"]), 5)]
                buckets[k].append((full[: -len(suffix)], at, round(max(2.0, radius), 2)))
    out: list[dict] = []
    for k, rows in buckets.items():
        for name, at, km in rng.sample(rows, min(per[k], len(rows))):
            # a bare name is ambiguous (Jacksonville, Washington): judged on the first five
            out.append({"q": name, "cat": f"{k}-bare", "at": at, "km": km, "src": "census-place-gazetteer", "top": 5})
            out.append({"q": f"{name}, {usps}", "cat": k, "at": at, "km": km, "src": "census-place-gazetteer"})
    return out


def us_sc() -> list[dict]:
    """South Carolina's statewide NG911 address points (via OpenAddresses' us/sc/statewide
    source: 3.1M points; see docs/ACCURACY.md) and Census ZIP code centres.

    The points are in the index too, except in the counties ``ADDRESS_POINTS.hold_out`` keeps
    out (Sumter, urban; Williamsburg, rural): the addresses are drawn from those alone, half from
    each, so the corpus never grades the index against itself. The statewide cases drawn before
    the points went in are kept in reference/us-sc.jsonl (a before-and-after comparison only)."""
    from hah.regions.us_sc import ADDRESS_POINTS

    rng = random.Random(SEED)
    out = us_addresses(rng, ADDRESS_POINTS, CORPUS / "sc-addresses-all.csv", "SC", "sc-ng911-statewide")
    return out + us_zips(rng, range(290, 300))


def us_nc() -> list[dict]:
    """North Carolina: AddressNC address points (NC OneMap; 6.3M rows) from the two counties
    ``ADDRESS_POINTS.hold_out`` keeps out of the index (Wayne: Goldsboro and an air base; Ashe:
    rural, in the mountains), Census ZIP code centres, and places from the Census place
    gazetteer."""
    from hah.address_points import nena_csv
    from hah.regions.us_nc import ADDRESS_POINTS

    rng = random.Random(SEED)
    out = us_addresses(rng, ADDRESS_POINTS, nena_csv(ADDRESS_POINTS), "NC", "addressnc")
    out += us_zips(rng, range(270, 290))
    return out + us_places(rng, "NC", {"town": 80, "cdp": 40})


def us_nc_reference() -> list[dict]:
    """600 North Carolina addresses from the counties whose points ARE in the index: written to
    reference/us-nc.jsonl, to compare a build with the address points against one without."""
    from hah.address_points import nena_csv
    from hah.regions.us_nc import ADDRESS_POINTS

    return us_addresses(random.Random(SEED), ADDRESS_POINTS, nena_csv(ADDRESS_POINTS), "NC", "addressnc", statewide=True)


def us_tx() -> list[dict]:
    """Texas: StratMap Address Points (TxGIO; 12.1M) from the two counties
    ``ADDRESS_POINTS.hold_out`` keeps out of the index (McLennan: Waco and Baylor; Milam: rural),
    Census ZIP code centres (75x to 79x), and places from the Census place gazetteer."""
    from hah.address_points import nena_csv
    from hah.regions.us_tx import ADDRESS_POINTS

    rng = random.Random(SEED)
    out = us_addresses(rng, ADDRESS_POINTS, nena_csv(ADDRESS_POINTS), "TX", "txgio-stratmap")
    out += us_zips(rng, range(750, 800))
    return out + us_places(rng, "TX", {"town": 80, "cdp": 40})


def us_tx_reference() -> list[dict]:
    """600 Texas addresses from the counties whose points ARE in the index (reference/us-tx.jsonl)."""
    from hah.address_points import nena_csv
    from hah.regions.us_tx import ADDRESS_POINTS

    return us_addresses(random.Random(SEED), ADDRESS_POINTS, nena_csv(ADDRESS_POINTS), "TX", "txgio-stratmap", statewide=True)


def us_ny() -> list[dict]:
    """New York: NYS SAM address points (CC0; 6.6M, primary points only) from the two counties
    ``ADDRESS_POINTS.hold_out`` keeps out of the index (Broome: Binghamton; Schoharie: rural),
    Census ZIP code centres (100x to 149x), and places from the Census place gazetteer."""
    from hah.address_points import nena_csv
    from hah.regions.us_ny import ADDRESS_POINTS

    rng = random.Random(SEED)
    out = us_addresses(rng, ADDRESS_POINTS, nena_csv(ADDRESS_POINTS), "NY", "nys-sam")
    out += us_zips(rng, range(100, 150))
    return out + us_places(rng, "NY", {"town": 80, "cdp": 40})


def us_ny_reference() -> list[dict]:
    """600 New York addresses from the counties whose points ARE in the index (reference/us-ny.jsonl)."""
    from hah.address_points import nena_csv
    from hah.regions.us_ny import ADDRESS_POINTS

    return us_addresses(random.Random(SEED), ADDRESS_POINTS, nena_csv(ADDRESS_POINTS), "NY", "nys-sam", statewide=True)


def us_ca() -> list[dict]:
    """California: OpenAddresses' county and city sources (merged by make_openaddresses_csv.py)
    from the two counties ``ADDRESS_POINTS.hold_out`` keeps out of the index (Solano: Vallejo,
    Fairfield; Shasta: Redding, rural), Census ZIP code centres (900x to 961x), and places from
    the Census place gazetteer."""
    from hah.regions.us_ca import ADDRESS_POINTS
    from hah.sources import cache_dir

    rng = random.Random(SEED)
    out = us_addresses(rng, ADDRESS_POINTS, cache_dir() / ADDRESS_POINTS.source.key, "CA", "openaddresses-ca")
    out += us_zips(rng, range(900, 962))
    return out + us_places(rng, "CA", {"town": 80, "cdp": 40})


def us_ca_reference() -> list[dict]:
    """600 California addresses from the counties whose points ARE in the index (reference/us-ca.jsonl)."""
    from hah.regions.us_ca import ADDRESS_POINTS
    from hah.sources import cache_dir

    return us_addresses(random.Random(SEED), ADDRESS_POINTS, cache_dir() / ADDRESS_POINTS.source.key, "CA", "openaddresses-ca", statewide=True)


#: The first three digits of each state's ZIP codes (USPS), for the states scaffolded by
#: scripts/make_us_state.py. The five states above name theirs in their own functions.
ZIP3 = {
    "ak": [range(995, 1000)], "hi": [range(967, 969)],
    "al": [range(350, 370)], "az": [range(850, 866)], "ar": [range(716, 730)], "co": [range(800, 817)],
    "ct": [range(60, 70)], "de": [range(197, 200)], "dc": [range(200, 201), range(202, 206)],
    "fl": [range(320, 350)], "ga": [range(300, 320), range(398, 400)], "id": [range(832, 839)],
    "il": [range(600, 630)], "in": [range(460, 480)], "ia": [range(500, 529)], "ks": [range(660, 680)],
    "ky": [range(400, 428)], "la": [range(700, 715)], "me": [range(39, 50)], "md": [range(206, 220)],
    "ma": [range(10, 28)], "mi": [range(480, 500)], "mn": [range(550, 568)], "ms": [range(386, 398)],
    "mo": [range(630, 659)], "mt": [range(590, 600)], "ne": [range(680, 694)], "nv": [range(889, 899)],
    "nh": [range(30, 39)], "nj": [range(70, 90)], "nm": [range(870, 885)], "nd": [range(580, 589)],
    "oh": [range(430, 460)], "ok": [range(730, 750)], "or": [range(970, 980)], "pa": [range(150, 197)],
    "ri": [range(28, 30)], "sd": [range(570, 578)], "tn": [range(370, 386)], "ut": [range(840, 848)],
    "vt": [range(50, 60)], "va": [range(201, 202), range(220, 247)], "wa": [range(980, 995)],
    "wv": [range(247, 269)], "wi": [range(530, 550)], "wy": [range(820, 832)],
}


def us_state(st: str, statewide: bool = False) -> list[dict]:
    """Any state scaffolded by scripts/make_us_state.py: OpenAddresses' sources for the state
    (merged by make_openaddresses_csv.py) from the two counties its ``ADDRESS_POINTS.hold_out``
    keeps out of the index, Census ZIP code centres, and places from the Census place gazetteer.
    ``statewide``: 600 addresses from the counties whose points ARE in the index (reference/)."""
    import importlib

    from hah.sources import cache_dir

    ap = importlib.import_module(f"hah.regions.us_{st}").ADDRESS_POINTS
    rng = random.Random(SEED)
    out = us_addresses(rng, ap, cache_dir() / ap.source.key, st.upper(), f"openaddresses-{st}", statewide=statewide)
    if not out:  # no point has a town and a ZIP code: numbers and streets alone
        out = us_addresses(rng, ap, cache_dir() / ap.source.key, st.upper(), f"openaddresses-{st}", statewide=statewide, bare_ok=True)
    if statewide:
        return out
    out += us_zips(rng, [p for r in ZIP3[st] for p in r])
    return out + us_places(rng, st.upper(), {"town": 80, "cdp": 40})


# ---- the Netherlands ----------------------------------------------------------------------------
#: the BAG's held-out municipalities (regions/nl.py): CBS code -> name, as people write the town
NL_HELD = {"0150": "Deventer", "1950": "Westerwolde"}


def nl_addresses(rng: random.Random, n: int = 600, statewide: bool = False) -> list[dict]:
    """Real Dutch addresses from the BAG, drawn only from the municipalities held out of the index
    (Deventer and Westerwolde, the same number from each), in the shapes people write them:
    Google's "Brink 3, 7411 BR Deventer, Netherlands", a letter's "Brink 3, Deventer", typed
    "brink 3 deventer", the street alone, and a postcode with the number ("7411 BR 3", the
    Dutch shorthand: the postcode is a few doors, so its point counts).

    ``statewide`` draws from every other municipality instead (reference/nl.jsonl)."""
    from hah.address_points import bag_csvs, bag_number
    from hah.regions.nl import ADDRESS_POINTS

    path = bag_csvs(ADDRESS_POINTS)[0]  # verblijfsobject: homes, shops, offices
    by: dict[str, list[dict]] = {"": []} if statewide else {c: [] for c in NL_HELD}
    with open(path, encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f)):
            code = r["bronhouder_identificatie"]
            if not (r["huisnummer"] and r["openbare_ruimte_naam"] and r["postcode"] and r["X"]):
                continue
            if statewide and code not in NL_HELD:
                pool = by[""]
                if len(pool) < 4 * n:
                    pool.append(r)
                elif (j := rng.randrange(i + 1)) < 4 * n:
                    pool[j] = r
            elif not statewide and code in by:
                by[code].append(r)
    out: list[dict] = []
    per = n // len(by)
    picked = 0
    for code, rows in by.items():
        k = 0
        for r in rng.sample(rows, min(4 * per, len(rows))):
            if k >= per:
                break
            street, number, town = r["openbare_ruimte_naam"], bag_number(r), r["woonplaats_naam"]
            pc = f"{r['postcode'][:4]} {r['postcode'][4:]}"
            at = [round(float(r["X"]), 5), round(float(r["Y"]), 5)]
            v = picked % 5
            if v == 0:
                q, cat = f"{street} {number}, {pc} {town}, Netherlands", "address-google"
            elif v == 1:
                q, cat = f"{street} {number}, {town}", "address"
            elif v == 2:
                q, cat = f"{street} {number} {town}".lower(), "address-typed"
            elif v == 3:
                q, cat = f"{street} {number}", "address-street-only"
            else:
                q, cat = f"{pc} {number}", "postcode-number"
            picked += 1
            k += 1
            top = {"top": 5} if cat == "address-street-only" else {}
            out.append({"q": q, "cat": cat, "at": at, "km": 0.3, "src": "bag", "county": NL_HELD.get(code, town), **top})
    return out


def nl_places(rng: random.Random, n: int = 150) -> list[dict]:
    """Woonplaatsen (the towns and villages addresses are registered in) from the BAG: the middle of
    each one's own outline, which is not where OpenStreetMap puts its name, judged within its radius
    (at least 2 km). Bare names repeat across provinces, so a bare one is judged on the first five."""
    import subprocess

    from hah.regions.nl import BAG
    from hah.sources import fetch

    out_csv = CACHE / "nl/bag-woonplaatsen.csv"
    if not out_csv.exists():
        subprocess.run(["ogr2ogr", "-f", "CSV", str(out_csv), str(fetch(BAG)), "-dialect", "SQLite", "-sql",
                        "SELECT woonplaats, ST_Area(geom) AS m2, ST_X(ST_Transform(ST_PointOnSurface(geom), 4326)) AS lon, "
                        "ST_Y(ST_Transform(ST_PointOnSurface(geom), 4326)) AS lat FROM woonplaats"], check=True)
    with open(out_csv, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["woonplaats"] and r["lon"]]
    out = []
    for r in rng.sample(rows, min(n, len(rows))):
        km = round(max(2.0, (float(r["m2"]) / 3.14159) ** 0.5 / 1000), 2)
        out.append({"q": r["woonplaats"], "cat": "place-bare", "at": [round(float(r["lon"]), 5), round(float(r["lat"]), 5)],
                    "km": km, "src": "bag-woonplaats", "top": 5})
    return out


def nl_postcodes(rng: random.Random, n: int = 60) -> list[dict]:
    """Postcodes and four-digit areas, from the built index's own shards: a weak key (it is the
    index), kept because it catches a parser that breaks them ("1012LG", "1012 lg", "1012")."""
    shards = sorted((Path(__file__).resolve().parents[1] / "out/nl/geocode/pc").glob("*.json"))
    if not shards:
        return []
    out = []
    for p in rng.sample(shards, min(n, len(shards))):
        d = json.loads(p.read_text())
        full = sorted(k for k in d if len(k) == 6)
        if not full:
            continue
        k = rng.choice(full)
        shape = rng.randrange(3)
        q = [f"{k[:4]} {k[4:]}", k.lower(), k[:4]][shape]
        at = d[k] if shape < 2 else d[k[:4]]
        out.append({"q": q, "cat": "postcode" if shape < 2 else "postcode-area", "at": at, "km": 0.5 if shape < 2 else 3.0,
                    "src": "bag-postcodes"})
    return out


def nl() -> list[dict]:
    """The Netherlands: 600 held-out BAG addresses, 150 woonplaatsen, 60 postcodes."""
    rng = random.Random(SEED)
    return nl_addresses(rng) + nl_places(rng) + nl_postcodes(rng)


def nl_reference() -> list[dict]:
    """600 Dutch addresses from the municipalities whose addresses ARE in the index (reference/nl.jsonl)."""
    return nl_addresses(random.Random(SEED), statewide=True)


# ---- any country that is one region (regions/country.py) ----------------------------------------
# GeoNames' places (CC BY 4.0): gathered from national gazetteers and its own contributors, not
# from OpenStreetMap, so its names and points are an outside key for ours. cities500 holds every
# place of 500 people or more.
GEONAMES_CITIES = "https://download.geonames.org/export/dump/cities500.zip"


def geonames_places(country: str, rng: random.Random, n: int = 200, bbox: list[float] | None = None,
                    admin1: set[str] | None = None) -> list[dict]:
    """Towns and villages of ``country`` (ISO code) from GeoNames, bare: half from the largest 300,
    half from the rest. A place is judged within a radius that grows with its population (a city's
    centre is wherever each map puts it), and on the first five results (bare names repeat)."""
    import io
    import urllib.request
    import zipfile

    path = CACHE / "corpus/geonames-cities500.zip"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(GEONAMES_CITIES, headers={"User-Agent": "homearea.info data pipeline"})
        path.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    rows = []
    with zipfile.ZipFile(path) as z:
        for line in io.TextIOWrapper(z.open("cities500.txt"), encoding="utf-8"):
            f = line.rstrip("\n").split("\t")
            # geonameid, name, asciiname, alternatenames, lat, lon, class, code, country, cc2, admin1 …, population (14)
            if f[8] != country or f[6] != "P" or f[7] in ("PPLX", "PPLH", "PPLQ", "PPLW"):
                continue
            if admin1 is not None and f[10] not in admin1:
                continue
            lon, lat, pop = float(f[5]), float(f[4]), int(f[14] or 0)
            if bbox and not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
                continue
            rows.append((f[1], lon, lat, pop))
    rows.sort(key=lambda r: -r[3])
    big, small = rows[:300], rows[300:]
    picked = rng.sample(big, min(n // 2, len(big))) + rng.sample(small, min(n - n // 2, len(small)))
    out = []
    for name, lon, lat, pop in picked:
        km = 12.0 if pop >= 500_000 else 6.0 if pop >= 50_000 else 4.0 if pop >= 5_000 else 3.0
        out.append({"q": name, "cat": "town-bare" if pop >= 5_000 else "village-bare", "at": [round(lon, 5), round(lat, 5)],
                    "km": km, "src": "geonames", "top": 5})
    return out


def built_postcodes(region: str, rng: random.Random, n: int = 60, show=lambda k: k) -> list[dict]:
    """Postcodes from the built index's own shards: a weak key (it is the index), kept because it
    catches a parser that breaks them. ``show`` writes a filed key as people do ("M5V3L9" -> "M5V 3L9")."""
    shards = sorted((Path(__file__).resolve().parents[1] / f"out/{region.replace('_', '-')}/geocode/pc").glob("*.json"))
    out = []
    for p in rng.sample(shards, min(n, len(shards))):
        d = json.loads(p.read_text())
        k = rng.choice(sorted(d, key=lambda k: (-len(k), k))[: max(1, len(d) // 2)])
        q = show(k) if rng.randrange(2) else show(k).lower()
        out.append({"q": q, "cat": "postcode", "at": d[k], "km": 0.5, "src": "built-postcodes"})
    return out


def country_cases(region: str, iso: str, *, bbox: list[float] | None = None, admin1: set[str] | None = None,
                  show=lambda k: k, places: int = 200) -> list[dict]:
    """A country's answer key: addresses from the municipalities its register holds out of the
    index (where it has a register), GeoNames' places, and the built postcodes. (Where there is no
    register, addresses come from OpenStreetMap alone and nothing open and independent grades
    them: see the region's entry in docs/ACCURACY.md.)"""
    rng = random.Random(SEED)
    return held_out_addresses(region, rng) + geonames_places(iso, rng, places, bbox, admin1) + built_postcodes(region, rng, show=show)


def held_out_addresses(region: str, rng: random.Random, n: int = 300) -> list[dict]:
    """Addresses from the municipalities a country's register holds out of the index
    (``Country.address_points.hold_out``), written three ways people write them in that country:
    in full with the postcode and town, with the town alone, and typed in lower case without
    commas. The number goes where the country puts it (``Country.language``), the postcode where
    its format says."""
    import importlib
    from dataclasses import replace

    from hah import address_points as ap_mod

    country = importlib.import_module(f"hah.regions.{region}").COUNTRY
    ap = country.address_points
    if ap is None or not ap.hold_out:
        return []
    held = lambda r: ap_mod._held(r, ap.hold_out)  # noqa: E731
    if ap.schema in ("csv", "rows"):
        rows = ap_mod.csv_rows(ap) if ap.schema == "csv" else ap.rows()
        points, _ = ap_mod.parse_csv_rows((r for r in rows if held(r)), replace(ap, hold_out={}), country.bbox)
    else:
        with open(ap_mod.cache_dir() / ap.source.key, encoding="utf-8", newline="") as f:
            rows = ({k.upper(): v for k, v in r.items()} for r in csv.DictReader(f))
            points, _ = ap_mod.parse_rows((r for r in rows if held(r)), "openaddresses", country.bbox)
    after = country.language in {"nl", "de", "nb", "sv", "da", "fi", "es", "it", "pt", "be", "is", "cs", "ch", "et", "at", "pl"}
    before_town = getattr(country.postcode, "position", "end") == "before-town"
    out = []
    for street, number, city, code, lon, lat in rng.sample(points, min(n, len(points))):
        if not city:
            continue
        line = f"{street} {number}" if after else f"{number} {street}"
        place = (f"{code} {city}" if before_town else f"{city} {code}") if code else city
        shape = rng.randrange(3)
        q, cat = [(f"{line}, {place}, {country.name}", "address-full"), (f"{line}, {city}", "address"),
                  (f"{line} {city}".lower(), "address-typed")][shape]
        out.append({"q": q, "cat": cat, "at": [lon, lat], "km": 0.3, "src": "register-held-out", "county": city})
    return out


#: Singapore's ways with a street's kind, as people shorten them ("Ang Mo Kio Ave 3", "Bt Batok St 21")
SG_SHORT = {"Avenue": "Ave", "Street": "St", "Road": "Rd", "Drive": "Dr", "Crescent": "Cres", "Central": "Ctrl",
            "North": "Nth", "South": "Sth", "Bukit": "Bt", "Jalan": "Jln", "Lorong": "Lor", "Upper": "Upp"}


def sg_cases() -> list[dict]:
    """Singapore: 300 held-out addresses (Clementi and Serangoon) written the Singapore ways
    ("Blk 123 Clementi Ave 3 Singapore 120123", "123 Clementi Avenue 3, Clementi", "blk 123
    clementi ave 3 #05-67"), postal codes as people type them ("560123", "Singapore 560123",
    "S(560123)"), GeoNames' places and URA's planning areas and subzones (an outside key for OSM's
    names: the government's own)."""
    import importlib
    from dataclasses import replace

    from hah import address_points as ap_mod

    rng = random.Random(SEED)
    sg = importlib.import_module("hah.regions.sg")
    ap = sg.ADDRESS_POINTS
    held = [r for r in ap.rows() if ap_mod._held(r, ap.hold_out)]
    points, _ = ap_mod.parse_csv_rows(iter(held), replace(ap, hold_out={}), sg.COUNTRY.bbox)
    out = []
    for street, number, city, code, lon, lat in rng.sample(points, min(300, len(points))):
        short = " ".join(SG_SHORT.get(w, w) for w in street.split())
        shape = rng.randrange(3)
        unit = f"#{rng.randrange(2, 15):02d}-{rng.randrange(1, 400):02d}"
        q, cat = [(f"Blk {number} {short} Singapore {code}" if code else f"Blk {number} {short}, {city}", "address-full"),
                  (f"{number} {street}, {city}", "address"),
                  (f"blk {number} {short} {unit}".lower(), "address-typed")][shape]
        out.append({"q": q, "cat": cat, "at": [lon, lat], "km": 0.3, "src": "onemap-held-out", "county": city})
    shards = sorted((Path(__file__).resolve().parents[1] / "out/sg/geocode/pc").glob("*.json"))
    for p in rng.sample(shards, min(60, len(shards))):
        d = json.loads(p.read_text())
        full = sorted(k for k in d if len(k) == 6)
        if full:
            k = rng.choice(full)
            q = [k, f"Singapore {k}", f"S({k})", f"singapore {k}"][rng.randrange(4)]
            out.append({"q": q, "cat": "postcode", "at": d[k], "km": 0.3, "src": "built-postcodes"})
    out += geonames_places("SG", rng, 60, [103.59, 1.15, 104.1, 1.48])
    out += sg_ura_areas(rng)
    return out


def sg_ura_areas(rng: random.Random, n: int = 80) -> list[dict]:
    """URA's planning areas and subzones (Master Plan 2019), bare, judged within a radius from the
    area's size."""
    from shapely.geometry import shape

    from hah.datagov_sg import fetch_dataset
    from hah.zones import sg as zones_sg

    data = json.loads(fetch_dataset(zones_sg.BOUNDARIES).read_text(encoding="utf-8"))
    areas: dict[str, list] = {}
    subs = []
    for f in data["features"]:
        g = shape(f["geometry"]).buffer(0)
        p = f["properties"]
        areas.setdefault(p["PLN_AREA_N"], []).append(g)
        subs.append((p["SUBZONE_N"], g))
    out = []
    from shapely.ops import unary_union

    for name, gs in sorted(areas.items()):
        g = unary_union(gs)
        pt = g.representative_point()
        km = round(max(1.5, (g.area * 111 * 111 / 3.14159) ** 0.5), 2)
        out.append({"q": name.title(), "cat": "town-bare", "at": [round(pt.x, 5), round(pt.y, 5)], "km": km, "src": "ura-planning-area", "top": 5})
    for name, g in rng.sample(subs, min(n, len(subs))):
        pt = g.representative_point()
        km = round(max(1.0, (g.area * 111 * 111 / 3.14159) ** 0.5 + 0.3), 2)
        out.append({"q": name.title(), "cat": "suburb-bare", "at": [round(pt.x, 5), round(pt.y, 5)], "km": km, "src": "ura-subzone", "top": 5})
    return out


def _spaced(at: int):
    return lambda k: k if len(k) <= at else f"{k[:at]} {k[at:]}"


#: region id -> its cases. A country with a register adds held-out addresses in its own function.
COUNTRIES = {
    "nz": lambda: country_cases("nz", "NZ", bbox=[166.3, -47.4, 178.7, -34.3]),
    "be": lambda: country_cases("be", "BE"),
    "ca-on": lambda: country_cases("ca_on", "CA", admin1={"08"}, show=_spaced(3)),
    # every province; the territories too for places (the region covers them; only the index stops)
    "ca": lambda: country_cases("ca", "CA", places=300, show=_spaced(3)),
    "cz": lambda: country_cases("cz", "CZ", show=_spaced(3)),
    "ch": lambda: country_cases("ch", "CH", bbox=[5.9, 45.8, 10.5, 47.85]),
    "at": lambda: country_cases("at", "AT", bbox=[9.5, 46.37, 17.17, 49.02]),
    # codes written "00-001"
    "pl": lambda: country_cases("pl", "PL", places=300, bbox=[14.1, 49.0, 24.15, 54.84], show=lambda k: f"{k[:2]}-{k[2:]}" if len(k) == 5 else k),
    "mx": lambda: country_cases("mx", "MX", places=300, bbox=[-118.4, 14.5, -86.7, 32.72]),
    # the mainland (Fernando de Noronha is out of the ring); CEPs written "01310-100"
    "br": lambda: country_cases("br", "BR", places=300, bbox=[-74.0, -33.8, -34.7, 5.3],
                                show=lambda k: f"{k[:5]}-{k[5:]}" if len(k) == 8 else k),
    # no postcodes; continental Chile (GeoNames' Easter Island and Juan Fernández fall outside the box)
    "cl": lambda: country_cases("cl", "CL", places=300, bbox=[-76.0, -56.1, -66.3, -17.4]),
    # the mainland, Sicily, Sardinia and the small islands; ANNCSU has no postcodes, so held-out addresses carry none
    "it": lambda: country_cases("it", "IT", places=300, bbox=[6.6, 35.4, 18.6, 47.1]),
    "dk": lambda: country_cases("dk", "DK", bbox=[7.9, 54.5, 15.3, 57.8]),
    # the islands too; the box stops at the borders (Valka and Ivangorod are in the ring, not the index's towns)
    "ee": lambda: country_cases("ee", "EE", bbox=[21.6, 57.5, 28.2, 59.75]),
    "de": lambda: country_cases("de", "DE", bbox=[5.8, 47.2, 15.1, 55.1]),
    "fr": lambda: country_cases("fr", "FR", bbox=[-5.5, 41.11, 9.88, 51.34]),
    # no postcodes; GeoNames has about 90 places in Hong Kong of 500 people or more
    "hk": lambda: country_cases("hk", "HK", bbox=[113.8, 22.1, 114.5, 22.6], places=120),
    "isl": lambda: country_cases("isl", "IS"),
    # held-out addresses written the Singapore ways, postal codes, GeoNames' and URA's places
    "sg": sg_cases,
    "lu": lambda: country_cases("lu", "LU", places=120),
    "es": lambda: country_cases("es", "ES", bbox=[-9.77, 35.91, 4.77, 44.17]),
    # the mainland (GeoNames' Madeira and Azores fall outside the box); codes written "1000-289"
    "pt": lambda: country_cases("pt", "PT", bbox=[-9.6, 36.9, -6.1, 42.2], show=lambda k: f"{k[:4]}-{k[4:]}" if len(k) == 7 else k),
    "au": lambda: country_cases("au", "AU", bbox=[112.9, -43.8, 153.7, -9.1]),
    "fi": lambda: country_cases("fi", "FI", bbox=[18.93, 59.42, 32.23, 70.46]),
    "ie": lambda: country_cases("ie", "IE", bbox=[-10.7, 51.3, -5.3, 55.5]),
    "nir": lambda: country_cases("nir", "GB", bbox=[-8.3, 53.9, -5.3, 55.4], admin1={"NIR"}),
    "no": lambda: country_cases("no", "NO", bbox=[3.92, 57.63, 31.97, 71.59]),
    "se": lambda: country_cases("se", "SE", bbox=[10.5, 55.0, 24.3, 69.2], show=_spaced(3)),
}


def main() -> None:
    region = sys.argv[1] if len(sys.argv) > 1 else "gb"
    if region in COUNTRIES:
        cases = COUNTRIES[region]()
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / f"{region}.jsonl"
        with path.open("w") as f:
            for c in cases:
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
        cats: dict[str, int] = {}
        for c in cases:
            cats[c["cat"]] = cats.get(c["cat"], 0) + 1
        print(f"{path}: {len(cases)} cases", json.dumps(cats, indent=1))
        return
    named = {"gb": gb, "us-sc": us_sc, "us-nc": us_nc, "us-nc-reference": us_nc_reference,
             "us-tx": us_tx, "us-tx-reference": us_tx_reference, "us-ny": us_ny, "us-ny-reference": us_ny_reference,
             "us-ca": us_ca, "us-ca-reference": us_ca_reference, "nl": nl, "nl-reference": nl_reference}
    st = region.removeprefix("us-").removesuffix("-reference")
    if region in named:
        cases = named[region]()
    elif region.startswith("us-") and st in ZIP3:
        cases = us_state(st, statewide=region.endswith("-reference"))
    else:
        raise SystemExit(f"no corpus builder for {region!r}")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{region}.jsonl"
    if region.endswith("-reference"):
        path = OUT / "reference" / f"{region.removesuffix('-reference')}.jsonl"
    with path.open("w") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    cats: dict[str, int] = {}
    for c in cases:
        cats[c["cat"]] = cats.get(c["cat"], 0) + 1
    print(f"{path}: {len(cases)} cases", json.dumps(cats, indent=1))


if __name__ == "__main__":
    main()
