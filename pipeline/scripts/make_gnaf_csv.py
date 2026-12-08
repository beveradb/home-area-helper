"""Australia's address points from G-NAF (the Geocoded National Address File, Geoscape Australia,
on data.gov.au), as one CSV the pipeline reads with ``AddressPoints(schema="openaddresses")``.

G-NAF comes as one zip (1.7 GB; 7.8 GB unpacked) of pipe-separated tables per state, renamed every
quarter, so the current file is found through data.gov.au's CKAN API. The tables are read
straight out of the zip, a state at a time: nothing is unpacked to disk. Run from pipeline/:

    uv run python scripts/make_gnaf_csv.py            # -> cache/au/gnaf-addresses.csv (+ gnaf-postcodes.csv)
    uv run python scripts/make_gnaf_csv.py --delete-zip   # and remove the zip afterwards

What is kept: principal addresses (``ALIAS_PRINCIPAL = 'P'``), not retired, with a street number
and a confidence of 0 or more, **one row per number per street** (the index holds a point per
number per street: of "1/12", "2/12" and "12 King Street", the building's own row if there is
one, else the first flat's). Addresses with only a lot number ("Lot 5") are left out. Columns:
``NUMBER`` ("12", "12A", "12-14"), ``STREET`` (name, type and suffix spelled out in title case:
"George Street", "Pacific Highway North"), ``CITY`` (the locality: the suburb or town),
``POSTCODE``, ``LON``, ``LAT`` (the default geocode; GDA2020, within about 1.8 m of WGS84),
``STATE`` (NSW, VIC, ...; OT is the other territories, Jervis Bay among them).

``gnaf-postcodes.csv`` (``POSTCODE, LON, LAT, N``) is the middle (median) of each postcode's kept
addresses, for the region's postcode search (``regions/au.py``: ``write_gnaf_postcodes``).

Licence: the Open G-NAF End User Licence Agreement (CC BY 4.0 terms plus one restriction: not for
compiling mailing lists without checking the addresses against another source). Credit: "G-NAF ©
Geoscape Australia licensed by the Commonwealth of Australia under the Open Geo-coded National
Address File (G-NAF) End User Licence Agreement."
"""

from __future__ import annotations

import csv
import io
import shutil
import sys
import zipfile
from collections import Counter
from pathlib import Path

import requests

sys.path.insert(0, ".")
from hah.address_points import title  # noqa: E402
from hah.regions.au import GNAF, GNAF_POSTCODES, write_gnaf_postcodes  # noqa: E402
from hah.sources import USER_AGENT, cache_dir  # noqa: E402

CKAN = "https://data.gov.au/data/api/3/action/package_show?id=geocoded-national-address-file-g-naf"
MIN_FREE_GB = 25
COLUMNS = ["NUMBER", "STREET", "CITY", "POSTCODE", "LON", "LAT", "STATE"]


def current_zip_url(package: dict) -> str:
    """The GDA2020 pipe-separated zip among the dataset's files (the newest, if several)."""
    found = [r for r in package["result"]["resources"]
             if r["url"].lower().endswith(".zip") and "gda2020" in r["url"].lower() and "psv" in r["url"].lower()]
    if not found:
        raise RuntimeError("no GDA2020 PSV zip among G-NAF's files on data.gov.au: the dataset's layout changed")
    return max(found, key=lambda r: r.get("last_modified") or "")["url"]


def download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    free = shutil.disk_usage(dest.parent).free / 1e9
    if free < MIN_FREE_GB:
        raise SystemExit(f"only {free:.0f} GB free: G-NAF needs room (stopping under {MIN_FREE_GB} GB)")
    tmp = dest.with_name(dest.name + ".part")
    with requests.get(url, stream=True, timeout=600, headers={"User-Agent": USER_AGENT}) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 22):
                f.write(chunk)
    tmp.replace(dest)
    return dest


def table(z: zipfile.ZipFile, suffix: str):
    """Rows (dicts) of the one member whose name ends with ``suffix``."""
    names = [n for n in z.namelist() if n.endswith(suffix)]
    if len(names) != 1:
        raise RuntimeError(f"expected one member ending {suffix!r}, found {names}")
    return csv.DictReader(io.TextIOWrapper(z.open(names[0]), encoding="utf-8", newline=""), delimiter="|", quoting=csv.QUOTE_NONE)


def street_name(name: str, kind: str, suffix: str, suffixes: dict[str, str]) -> str:
    """'GEORGE', 'STREET', '' -> 'George Street'; 'PACIFIC', 'HIGHWAY', 'N' -> 'Pacific Highway North'."""
    return title(" ".join(p for p in (name.strip(), kind.strip(), suffixes.get(suffix.strip(), suffix.strip())) if p))


def number(r: dict) -> str:
    """'12', '12A', '12-14' (a range as its first and last numbers); '' for a lot with no number."""
    first = f"{r['NUMBER_FIRST_PREFIX']}{r['NUMBER_FIRST']}{r['NUMBER_FIRST_SUFFIX']}".replace(" ", "")
    if not r["NUMBER_FIRST"].strip():
        return ""
    last = f"{r['NUMBER_LAST_PREFIX']}{r['NUMBER_LAST']}{r['NUMBER_LAST_SUFFIX']}".replace(" ", "")
    return f"{first}-{last}" if r["NUMBER_LAST"].strip() else first


def state_rows(z: zipfile.ZipFile, state: str, suffixes: dict[str, str]):
    """One state's kept addresses as CSV rows (COLUMNS order)."""
    localities = {r["LOCALITY_PID"]: title(r["LOCALITY_NAME"].strip()) for r in table(z, f"/{state}_LOCALITY_psv.psv")}
    streets = {r["STREET_LOCALITY_PID"]: street_name(r["STREET_NAME"], r["STREET_TYPE_CODE"], r["STREET_SUFFIX_CODE"], suffixes)
               for r in table(z, f"/{state}_STREET_LOCALITY_psv.psv") if not r["DATE_RETIRED"].strip()}
    # one address per (street, number): a building's own row beats a flat's
    best: dict[tuple[str, str], tuple[str, bool, str, str]] = {}
    for r in table(z, f"/{state}_ADDRESS_DETAIL_psv.psv"):
        if r["DATE_RETIRED"].strip() or r["ALIAS_PRINCIPAL"] != "P":
            continue
        try:
            if int(r["CONFIDENCE"] or 0) < 0:
                continue
        except ValueError:
            pass
        street = streets.get(r["STREET_LOCALITY_PID"])
        num = number(r)
        if not street or not num:
            continue
        unit = bool(r["FLAT_NUMBER"].strip() or r["LEVEL_NUMBER"].strip() or r["PRIMARY_SECONDARY"] == "S")
        key = (street, r["STREET_LOCALITY_PID"], num)
        have = best.get(key)
        if have is None or (have[1] and not unit):
            best[key] = (r["ADDRESS_DETAIL_PID"], unit, r["POSTCODE"].strip(), localities.get(r["LOCALITY_PID"], ""))
    want: dict[str, tuple[str, str, str, str]] = {}
    while best:
        (street, _, num), (pid, _, postcode, city) = best.popitem()
        want[pid] = (num, street, city, postcode)
    for r in table(z, f"/{state}_ADDRESS_DEFAULT_GEOCODE_psv.psv"):
        got = want.pop(r["ADDRESS_DETAIL_PID"], None)
        if got is None or r["DATE_RETIRED"].strip():
            continue
        try:
            lon, lat = round(float(r["LONGITUDE"]), 6), round(float(r["LATITUDE"]), 6)
        except ValueError:
            continue
        yield [*got, lon, lat, state]


def main(delete_zip: bool = False) -> None:
    r = requests.get(CKAN, timeout=60, headers={"User-Agent": USER_AGENT})
    r.raise_for_status()
    url = current_zip_url(r.json())
    zipped = download(url, cache_dir() / "au" / url.rsplit("/", 1)[-1])
    print(f"{zipped.name}: {zipped.stat().st_size / 1e9:.2f} GB", flush=True)
    dest = cache_dir() / GNAF.key
    tmp = dest.with_name(dest.name + ".partial")
    counts: Counter = Counter()
    with zipfile.ZipFile(zipped) as z, open(tmp, "w", encoding="utf-8", newline="") as out:
        suffixes = {r["CODE"].strip(): r["NAME"].strip() for r in table(z, "/Authority_Code_STREET_SUFFIX_AUT_psv.psv")}
        states = sorted(n.rsplit("/", 1)[-1].split("_")[0] for n in z.namelist() if n.endswith("_ADDRESS_DETAIL_psv.psv"))
        w = csv.writer(out)
        w.writerow(COLUMNS)
        for state in states:
            for row in state_rows(z, state, suffixes):
                w.writerow(row)
                counts[state] += 1
            print(f"{state}: {counts[state]:,}", flush=True)
    tmp.replace(dest)
    n = write_gnaf_postcodes(dest, cache_dir() / GNAF_POSTCODES)
    print(f"{dest}: {sum(counts.values()):,} addresses, {dest.stat().st_size / 1e6:.0f} MB; {n:,} postcodes")
    if delete_zip:
        zipped.unlink()
        print(f"deleted {zipped.name}")


if __name__ == "__main__":
    main(delete_zip="--delete-zip" in sys.argv[1:])
