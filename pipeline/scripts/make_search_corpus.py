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
- Code-Point Open and the ZCTA gazetteer are already in the cache (geocode/, us/).

Sampling is seeded, so the same sources give the same corpus. Run from pipeline/:

    uv run python scripts/make_search_corpus.py gb
    uv run python scripts/make_search_corpus.py us-sc

Each line: {"q", "cat", "at": [lon, lat], "km", "src", "want"?}. `km` is how far from `at` a
result may be and still count: a postcode's point is not the house, a road's point is somewhere
along it. `want` is the kind the result must be, where that matters ("address").
"""

from __future__ import annotations

import csv
import io
import json
import random
import re
import sys
import zipfile
from pathlib import Path

from pyproj import Transformer

CACHE = Path.home() / "Projects/beveradb/hah-data-cache"
CORPUS = CACHE / "corpus"
OUT = Path(__file__).resolve().parents[2] / "app/corpus/search"
SEED = 20261202

BNG = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)


def bng(x: float, y: float) -> list[float]:
    lon, lat = BNG.transform(x, y)
    return [round(lon, 5), round(lat, 5)]


def title(s: str) -> str:
    """'ASHWELLS ROAD' -> 'Ashwells Road', the way people type it (keeps 'McDonald', 'O'Neill')."""
    out = s.title()
    out = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), out)
    out = re.sub(r"\b(\d+)(St|Nd|Rd|Th)\b", lambda m: m.group(1) + m.group(2).lower(), out)  # "9th"
    return re.sub(r"'S\b", "'s", out)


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


def sc_street(r: dict, abbreviate: bool) -> str:
    """NENA street parts joined: 'NORTH' 'GREENWOOD' 'AVENUE' -> 'N Greenwood Ave' or 'North Greenwood Avenue'."""
    parts: list[str] = []
    fields = [(f, (r.get(f) or "").strip()) for f in ("St_PreMod", "St_PreDir", "St_PreTyp", "St_PreSep", "St_Name", "St_PosTyp", "St_PosDir", "St_PosMod")]
    for i, (f, v) in enumerate(fields):
        # Horry County fills St_PreMod with the name's first letters ("LAM" before "LAMPWICK")
        later = [w.upper() for _, w in fields[i + 1 :] if w and w != "null"]
        if not v or v == "null" or (f == "St_PreMod" and any(w.startswith(v.upper()) for w in later)):
            continue
        if abbreviate and f in ("St_PreDir", "St_PosTyp", "St_PosDir") and v.upper() in USPS:
            parts.append(USPS[v.upper()])
        else:
            parts.append(title(v))
    return " ".join(parts)


def us_sc() -> list[dict]:
    """South Carolina's statewide NG911 address points (via OpenAddresses' us/sc/statewide
    source: 3.1M points; see docs/ACCURACY.md) and Census ZIP code centres."""
    rng = random.Random(SEED)
    out: list[dict] = []
    with open(CORPUS / "sc-addresses-all.csv", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["Add_Number"] and r["St_Name"] and r["X"]]
    picked = 0
    for r in rng.sample(rows, 2000):
        if picked >= 600:
            break
        city = title((r.get("Post_Comm") or r.get("City") or r.get("Inc_Muni") or "").strip())
        zip_ = (r.get("Post_Code") or "").strip()
        if not city or city == "Null" or not re.fullmatch(r"\d{5}", zip_):
            continue
        number = f"{(r.get('AddNum_Pre') or '').strip()}{r['Add_Number']}{(r.get('AddNum_Suf') or '').strip()}".replace("null", "")
        unit = (r.get("Unit") or "").strip()
        unit = "" if unit == "null" else unit
        # a bare unit number is written "Apt 928" by Google
        unit = f"Apt {unit}" if re.fullmatch(r"[0-9A-Za-z-]+", unit) else title(unit)
        at = [round(float(r["X"]), 5), round(float(r["Y"]), 5)]
        v = picked % 4
        if v == 0:  # Google's shape
            q, cat = f"{number} {sc_street(r, True)}{', ' + unit if unit else ''}, {city}, SC {zip_}, USA", "address-google"
        elif v == 1:
            q, cat = f"{number} {sc_street(r, False)}, {city}", "address"
        elif v == 2:
            q, cat = f"{number} {sc_street(r, True)} {city} sc {zip_}".lower(), "address-typed"
        else:
            q, cat = f"{number} {sc_street(r, True)}", "address-street-only"
        picked += 1
        # with no town, several streets share the name: the map view settles it in the app,
        # so the right one need only be among the first five
        top = {"top": 5} if cat == "address-street-only" else {}
        # an address point is the door or the parcel; a block's interpolation can be half a
        # block out, so 0.3 km for an address. A street with no number found still helps,
        # so `want` isn't set: the scorecard's `address` share says how often it was exact
        out.append({"q": q, "cat": cat, "at": at, "km": 0.3, "src": "sc-ng911-statewide", "county": title(r["County"]), **top})
    zips = CACHE / "us/2026_Gaz_zcta_national.zip"
    if zips.exists():
        with zipfile.ZipFile(zips) as z:
            name = next(n for n in z.namelist() if n.endswith(".txt"))
            rows = [r for r in csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter="|")][1:]
        sc = [r for r in rows if r[0].strip()[:3] in {f"{p}" for p in range(290, 300)}]
        for r in rng.sample(sc, min(40, len(sc))):
            out.append({"q": r[0].strip(), "cat": "zip", "at": [round(float(r[-1].strip()), 5), round(float(r[-2].strip()), 5)], "km": 3.0, "src": "census-zcta-gazetteer"})
    return out


def main() -> None:
    region = sys.argv[1] if len(sys.argv) > 1 else "gb"
    cases = {"gb": gb, "us-sc": us_sc}[region]()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{region}.jsonl"
    with path.open("w") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    cats: dict[str, int] = {}
    for c in cases:
        cats[c["cat"]] = cats.get(c["cat"], 0) + 1
    print(f"{path}: {len(cases)} cases", json.dumps(cats, indent=1))


if __name__ == "__main__":
    main()
