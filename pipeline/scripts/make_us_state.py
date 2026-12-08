"""Scaffold a US state's region module (``hah/regions/us_xx.py``) from OpenAddresses' points.

What ``docs/ADDING-A-REGION.md`` ("Adding another US state") asks to be worked out by hand for
each state, done the same way for all of them:

- the area: ``scripts/make_area.py``'s ring (the state plus 30 miles, less other countries' land);
- the extracts: every state with 50 km² or more inside that margin;
- the view the map opens on: the state's own bounds;
- the basemap's deepest zoom: 13 if the box's file stays under 450 MB (a dry run), else 12;
- the address points: OpenAddresses' sources for the state, merged by
  ``scripts/make_openaddresses_csv.py`` (run that first);
- the two counties held out of the index for the search corpus (two ZIP codes, in a state with
  fewer than six usable counties): one with a city and one rural, neither among the most-searched. By rule: among counties with at least 1,500 usable points (a
  number, a street, a town and a ZIP), the one nearest 1.5% of the state's points (at least
  25,000; never one of the three biggest), and a smaller one nearest 0.3% (at least 5,000).

Run from pipeline/:

    uv run python scripts/make_us_state.py fl            # writes hah/regions/us_fl.py
    uv run python scripts/make_us_state.py fl --print    # to stdout instead

The module is the truth afterwards: edit it by hand (a ring redrawn along a border, another
county held out), and re-draw the corpus if the held-out counties change.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from shapely.geometry import Polygon

sys.path.insert(0, ".")
from hah.sources import cache_dir  # noqa: E402
from scripts.make_area import GEOFABRIK, area  # noqa: E402

#: code -> (name, FIPS, the clock most of the state keeps).
STATES = {
    # (Alaska and Hawaii are here for their names and codes; their modules' rings are drawn by hand)
    "ak": ("Alaska", "02", "America/Anchorage"), "hi": ("Hawaii", "15", "Pacific/Honolulu"),
    "al": ("Alabama", "01", "America/Chicago"), "az": ("Arizona", "04", "America/Phoenix"),
    "ar": ("Arkansas", "05", "America/Chicago"), "ca": ("California", "06", "America/Los_Angeles"),
    "co": ("Colorado", "08", "America/Denver"), "ct": ("Connecticut", "09", "America/New_York"),
    "de": ("Delaware", "10", "America/New_York"), "dc": ("District of Columbia", "11", "America/New_York"),
    "fl": ("Florida", "12", "America/New_York"), "ga": ("Georgia", "13", "America/New_York"),
    "id": ("Idaho", "16", "America/Boise"), "il": ("Illinois", "17", "America/Chicago"),
    "in": ("Indiana", "18", "America/Indiana/Indianapolis"), "ia": ("Iowa", "19", "America/Chicago"),
    "ks": ("Kansas", "20", "America/Chicago"), "ky": ("Kentucky", "21", "America/New_York"),
    "la": ("Louisiana", "22", "America/Chicago"), "me": ("Maine", "23", "America/New_York"),
    "md": ("Maryland", "24", "America/New_York"), "ma": ("Massachusetts", "25", "America/New_York"),
    "mi": ("Michigan", "26", "America/Detroit"), "mn": ("Minnesota", "27", "America/Chicago"),
    "ms": ("Mississippi", "28", "America/Chicago"), "mo": ("Missouri", "29", "America/Chicago"),
    "mt": ("Montana", "30", "America/Denver"), "ne": ("Nebraska", "31", "America/Chicago"),
    "nv": ("Nevada", "32", "America/Los_Angeles"), "nh": ("New Hampshire", "33", "America/New_York"),
    "nj": ("New Jersey", "34", "America/New_York"), "nm": ("New Mexico", "35", "America/Denver"),
    "ny": ("New York", "36", "America/New_York"), "nc": ("North Carolina", "37", "America/New_York"),
    "nd": ("North Dakota", "38", "America/Chicago"), "oh": ("Ohio", "39", "America/New_York"),
    "ok": ("Oklahoma", "40", "America/Chicago"), "or": ("Oregon", "41", "America/Los_Angeles"),
    "pa": ("Pennsylvania", "42", "America/New_York"), "ri": ("Rhode Island", "44", "America/New_York"),
    "sc": ("South Carolina", "45", "America/New_York"), "sd": ("South Dakota", "46", "America/Chicago"),
    "tn": ("Tennessee", "47", "America/Chicago"), "tx": ("Texas", "48", "America/Chicago"),
    "ut": ("Utah", "49", "America/Denver"), "vt": ("Vermont", "50", "America/New_York"),
    "va": ("Virginia", "51", "America/New_York"), "wa": ("Washington", "53", "America/Los_Angeles"),
    "wv": ("West Virginia", "54", "America/New_York"), "wi": ("Wisconsin", "55", "America/Chicago"),
    "wy": ("Wyoming", "56", "America/Denver"),
}
#: what the state's rail is called, where it has a subway or metro
TRAIN_LABELS = {
    "il": "Train, 'L' & light rail", "ma": "Train, subway & light rail", "pa": "Train, subway & light rail",
    "nj": "Train, subway & light rail", "dc": "Train, Metro & streetcar", "md": "Train, Metro & light rail",
    "va": "Train, Metro & light rail", "ga": "Train, MARTA rail & streetcar", "ct": "Train",
}
BASEMAP_LIMIT = 450e6  # publish refuses 500 MB a file; a daily build's size moves a little
MIN_REACH_KM2 = 50
MIN_USABLE = 1500


#: Rings drawn by hand, where make_area.py's projection (the lower 48's) and its "30 miles less
#: other countries" don't fit: [ring, the bounds the map opens on]. Alaska: along the Canadian
#: border from about 30 miles outside it, and no further west than the antimeridian (the Near
#: Islands beyond it, Attu and Shemya, are left out: a box can't cross 180°). Hawaii: the eight
#: main islands and 30 miles of sea (the uninhabited north-western islands are left out).
HAND_RINGS = {
    "02": ([[-179.9, 50.9], [-170.0, 51.0], [-150.0, 54.0], [-134.0, 54.3], [-130.9, 54.5], [-129.9, 54.9], [-129.6, 55.3], [-129.5, 56.2],
            [-131.0, 57.0], [-132.2, 57.6], [-134.2, 59.4], [-136.0, 60.0], [-138.5, 60.4], [-140.4, 60.8],
            [-140.4, 72.0], [-179.9, 72.0]], (-168.5, 54.5, -130.0, 71.4)),
    "15": ([[-160.8, 18.4], [-154.3, 18.4], [-154.3, 22.7], [-160.8, 22.7]], (-160.25, 18.91, -154.81, 22.23)),
}


def ring_for(fips: str) -> tuple[list[list[float]], dict]:
    """``make_area.py``'s ring, rounded as it rounds it."""
    if fips in HAND_RINGS:
        coords, bounds = HAND_RINGS[fips]
        return coords, {"reaches": {}, "state_bounds": bounds}
    for corners in (40, 48, 56, 64, 36, 32):
        try:
            ring, info, state = area(fips, 30, corners)
        except RuntimeError:
            continue  # "the simplified ring lost part of the margin" at this many corners
        cx, cy = ring.centroid.coords[0]
        away = lambda v, c: (math.ceil if v > c else math.floor)(v * 100) / 100  # noqa: E731
        coords = [[away(x, cx), away(y, cy)] for x, y in ring.exterior.coords[:-1]]
        p = Polygon(coords)
        if p.is_valid and p.contains(state):
            info["state_bounds"] = state.bounds
            return coords, info
    # A state that is nearly a rectangle (Colorado, Wyoming): make_area's simplifier loses part
    # of its margin at every corner count. The margin's own bounds are within a few per cent of
    # it, so they are the ring (only where no other country is near: nothing to leave out).
    from shapely import make_valid

    from scripts import make_area as ma

    all_states = ma.states()
    state = make_valid(all_states[fips])
    keep = make_valid(ma.transform(ma.TO_DEG, ma.transform(ma.TO_M, state).buffer(30 * ma.METRES_PER_MILE)))
    if ma.foreign_land().intersects(keep):
        raise RuntimeError(f"no valid rounded ring for {fips}, and another country is near: draw it by hand")
    w, s_, e, n = keep.bounds
    w, s_, e, n = math.floor(w * 100) / 100, math.floor(s_ * 100) / 100, math.ceil(e * 100) / 100, math.ceil(n * 100) / 100
    coords = [[w, s_], [e, s_], [e, n], [w, n]]
    box = Polygon(coords)
    if box.area > keep.area * 1.1:
        raise RuntimeError(f"no valid rounded ring for {fips}, and it is no rectangle: draw it by hand")
    km2 = lambda g: ma.transform(ma.TO_M, g).area / 1e6  # noqa: E731
    reaches = {f"{k} {ma.GEOFABRIK[k]}": round(km2(make_valid(g).intersection(keep))) for k, g in sorted(all_states.items())
               if k != fips and k in ma.GEOFABRIK and g.intersects(box)}
    return coords, {"reaches": reaches, "state_bounds": state.bounds}
    raise RuntimeError(f"no valid rounded ring for {fips}: draw it by hand")


def view(bounds: tuple[float, float, float, float]) -> dict:
    """Where the map opens: the middle of the state's own bounds, zoomed to hold them."""
    w, s, e, n = bounds
    lat = (s + n) / 2
    span = max(e - w, (n - s) / math.cos(math.radians(lat)) * 1.3)
    return {"center": [round((w + e) / 2, 1), round(lat, 1)], "zoom": round(math.log2(360 / span) + 0.55, 1)}


def basemap_zoom(bbox: list[float]) -> tuple[int, float]:
    """13 when the box's file stays under the limit, else 12, with the size found (MB)."""
    from hah.basemap import latest_build

    build = latest_build()
    for z in (13, 12):
        r = subprocess.run(["pmtiles", "extract", f"https://build.protomaps.com/{build}", "/dev/null",
                            f"--bbox={','.join(str(v) for v in bbox)}", f"--maxzoom={z}", "--dry-run"],
                           capture_output=True, text=True)
        m = re.search(r"archive size of ([\d.]+) ?([kMG]?B)", r.stdout + r.stderr)
        if not m:
            raise RuntimeError(f"pmtiles dry run said nothing about size:\n{r.stdout}{r.stderr}")
        size = float(m.group(1)) * {"B": 1, "kB": 1e3, "MB": 1e6, "GB": 1e9}[m.group(2)]
        if size <= BASEMAP_LIMIT:
            return z, size / 1e6
    raise RuntimeError(f"the basemap is over the limit even at z12 ({size / 1e6:.0f} MB)")


def county_counts(st: str, column: str = "County") -> tuple[Counter, Counter, int]:
    """Points per county (or ZIP code) in the state's OpenAddresses CSV: all, and those the corpus can use."""
    path = cache_dir() / f"us/oa-{st}-addresses.csv"
    if not path.exists():
        raise SystemExit(f"{path} is missing: run scripts/make_openaddresses_csv.py {st} {STATES[st][1]} first")
    every, usable = Counter(), Counter()
    total = 0
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            total += 1
            c = r[column].strip()
            if not c or (column == "Post_Code" and not re.fullmatch(r"\d{5}", c)):
                continue
            every[c] += 1
            if r["Post_Comm"].strip() and re.fullmatch(r"\d{5}", r["Post_Code"].strip()):
                usable[c] += 1
    return every, usable, total


class TooFewCounties(Exception):
    pass


def hold_out(every: Counter, usable: Counter, floor: int = 25_000) -> tuple[str, str]:
    """A county with a city (about 1.5% of the state's points, at least 25,000; never one of the
    three biggest) and a rural one (about 0.3%, at least 5,000), both with enough usable points."""
    ranked = [c for c, _ in every.most_common() if usable[c] >= MIN_USABLE]
    if len(ranked) < 6:
        raise TooFewCounties(f"only {len(ranked)} counties have {MIN_USABLE:,} usable points")
    total = sum(every.values())
    want = max(0.015 * total, floor)
    city = min(ranked[3:], key=lambda c: abs(every[c] - want))
    smaller = [c for c in ranked if every[c] < every[city]] or [c for c in ranked[4:] if c != city]
    want = max(0.003 * total, floor / 5)
    rural = min(smaller, key=lambda c: abs(every[c] - want))
    return city, rural


def module(st: str) -> str:
    name, fips, tz = STATES[st]
    coords, info = ring_for(fips)
    bbox = [round(v, 2) for v in Polygon(coords).bounds]
    reaches = {k.split(" ", 1)[1]: v for k, v in info["reaches"].items()}
    near = [n for n, km2 in sorted(reaches.items(), key=lambda kv: -kv[1]) if km2 >= MIN_REACH_KM2]
    extracts = [{**GEOFABRIK, "02": "alaska", "15": "hawaii"}[fips], *near]
    reach_note = ", ".join(f"{n} {km2:,}" for n, km2 in sorted(reaches.items(), key=lambda kv: -kv[1]) if km2 >= MIN_REACH_KM2)
    z, mb = basemap_zoom(bbox)
    every, usable, total = county_counts(st)
    column, what = "County", "counties"
    try:
        city, rural = hold_out(every, usable)
    except TooFewCounties:
        # a state with a handful of counties (Delaware has three): two ZIP codes instead
        column, what = "Post_Code", "ZIP codes"
        zips, zips_usable, _ = county_counts(st, column)
        try:
            city, rural = hold_out(zips, zips_usable, floor=6_000)
            every = zips
        except TooFewCounties:
            # no towns or ZIP codes in the state's file at all (New Hampshire, Montana): counties,
            # whatever their points say; the corpus then asks for a number and a street alone
            column, what = "County", "counties"
            city, rural = hold_out(every, every)
    rows = [coords[i:i + 6] for i in range(0, len(coords), 6)]
    ring = "\n".join("        " + " ".join(f"[{x}, {y}]," for x, y in row) for row in rows)
    kw = []
    if tz != "America/New_York":
        kw.append(f'    timezone="{tz}",')
    if st in TRAIN_LABELS:
        kw.append(f'    train_label="{TRAIN_LABELS[st]}",')
    kw = "\n".join(kw) + ("\n" if kw else "")
    possessive = f"{name}'" if name.endswith("s") else f"{name}'s"
    return f'''"""{name}. Its region is clipped to a ring (``area``): the state plus 30 miles, less any other
country's land, drawn by {"hand (``HAND_RINGS`` in ``scripts/make_us_state.py``)" if fips in HAND_RINGS else f"``scripts/make_area.py {fips}``"}. Scaffolded by ``scripts/make_us_state.py {st}``.
Everything shared by US states is in ``us_state.py``; sources and why: ``docs/DATA-SOURCES.md``.
"""

from __future__ import annotations

from ..address_points import AddressPoints
from ..sources import Source
from .us_state import UsState

STATE = UsState(
{kw}    id="us-{st}",
    name="{name}",
    fips="{fips}",
    code="{st}",
    # The state plus 30 miles ({"drawn by hand" if fips in HAND_RINGS else f"scripts/make_area.py {fips}"}). Its bounds are the region's bbox.
    area=[
{ring}
    ],
    default_view={{"center": {view(info["state_bounds"])["center"]}, "zoom": {view(info["state_bounds"])["zoom"]}}},
    # the ring reaches these states (km² of each within the 30 miles: {reach_note or "none"})
    extracts={extracts!r},
    # z{z} for the box is {mb:.0f} MB (dry run), under the 500 MB a file may be
    basemap_max_zoom={z},
    # OpenAddresses' sources for the state ({total:,} points after repeats), downloaded with
    # Andrew's account and merged into one CSV by scripts/make_openaddresses_csv.py, each point
    # tagged with its Census county. Terms differ by source (docs/DATA-SOURCES.md, "OpenAddresses,
    # state by state"); Andrew's rule (2026-12-05) is to use every source we can reasonably reach.
    # Two {what} are held out of the index for the search corpus (app/corpus/search/README.md):
    # {city} ({every[city]:,} points) and {rural} ({every[rural]:,}, rural).
    address_points=AddressPoints(
        source=Source(
            key="us/oa-{st}-addresses.csv",
            url="https://batch.openaddresses.io/data?source=us/{st}",
            licence="per source (OpenAddresses' {name} sources; see docs/DATA-SOURCES.md)",
            attribution="{name} and its counties and cities, via OpenAddresses",
            manual="Made from OpenAddresses' {name} sources with an account: "
                   "set -a; . ../.env; set +a; uv run python scripts/make_openaddresses_csv.py {st} {fips}",
        ),
        schema="nena-csv",
        hold_out={{"{column}": frozenset({{"{city.upper()}", "{rural.upper()}"}})}},
    ),
    address_points_credit={{"text": "Address points: {possessive} state, county and city registers, via OpenAddresses",
                           "url": "https://openaddresses.io"}},
)

REGION = STATE.region
ADDRESS_POINTS = STATE.address_points
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_manifest = STATE.steps()
build_transit = STATE.build_transit
'''


def main(argv: list[str]) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("state", choices=sorted(STATES))
    p.add_argument("--print", action="store_true", dest="stdout")
    a = p.parse_args(argv)
    text = module(a.state)
    if a.stdout:
        print(text)
        return
    dest = Path(f"hah/regions/us_{a.state}.py")
    if dest.exists():
        raise SystemExit(f"{dest} exists: it is the truth now. Delete it to scaffold it again.")
    dest.write_text(text)
    print(dest)


if __name__ == "__main__":
    main(sys.argv[1:])
