"""``hah validate``: checks on a built region, run at the end of ``hah build`` and before
``hah publish``, so a bad build fails before it ships.

1. **manifest**: it matches ``manifest.schema.json``; every file or template it names resolves
   to files in the build; the find/addr key files and their shards agree; PMTiles files have a
   valid header and the layers the app draws.
2. **counts**: the build's counts (written to ``counts.json``, which is published with it)
   against the live version of the region. A drop of more than ``max_drop`` fails, a rise of
   more than ``max_rise`` warns. Live versions published before ``counts.json`` existed are
   compared on what their manifest and key files show.
3. **shards**: the largest search shards (find, addr, names, pc) stay under a limit.
4. **places**: the places in ``known_places.json`` are found the way the app looks them up.
5. **sizes**: no published file is over ``publish.MAX_OBJECT_BYTES``.
6. **transit feeds**: a big feed (5%+ of the region's stops) with no service on the day, or under
   90% of the stops served, fails: the day picked is past most feeds' end (Canada, 2026-12-09). Each
   feed's connections are in ``counts.json`` and compared with the live version feed by feed.
7. **shortfalls**: a step that did less than it could (address rows that didn't read) fails.
8. **replaced**: a region that replaces another (``REPLACES`` in its module: Canada for Ontario)
   holds at least what the other's last version did.

Engine-run checks (is the answer believable?) are ``hah plausible``, after this.

Each line is PASS, WARN, FAIL or SKIP; any FAIL fails the run.
"""

from __future__ import annotations

import argparse
import json
import re
import string
import struct
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import jsonschema
import requests

from .find import GENERIC_STREET, LANGUAGE_GENERIC, STOP_WORDS, street_words
from .geocode import LANGUAGE_NAME_STOP, name_key, normalise, pattern_key, postcode_key
from .manifest import check
from .publish import MAX_OBJECT_BYTES, PUBLIC_URL

KNOWN_PLACES = json.loads((Path(__file__).parent / "known_places.json").read_text())
MAX_DROP = 0.10
MAX_RISE = 0.10
#: a timetable this many days old wants a rebuild (a recent one is chosen on purpose: transit.service_date)
STALE_TIMETABLE_DAYS = 28
# the app fetches a whole shard per word typed. New York's "main" (a Main Street in nearly every
# town, every one of them only under that word) is 4.2 MB raw, 1.12 MB gzipped (2026-12-05); the
# fix is to split a whole word that heavy by town (a format change in find.py and geocode.ts)
# Missouri's "highway" (its 911 addresses are on "State Highway 5", "Highway KK") is 4.74 MB raw
# (2026-12-08): the limit went from 4.5 to 5 MB for it. Since France (2026-12-08) a street word
# over 4 MB is split by town (``TOWN_SPLIT`` in find.py), so a rebuild brings these under it.
MAX_SHARD_BYTES = 5_000_000
COUNTS_FILE = "counts.json"
#: per-feed connection counts in counts.json, compared by ``check_feed_counts``, not the 10% rule
FEED_PREFIX = "transit.feed."
#: a feed with this share of the region's stops is big: no service on the day fails
BIG_FEED_STOPS = 0.05
#: stops served (in feeds with service on the day) of all the feeds' stops, below which the build fails
MIN_STOPS_SERVED = 0.90
#: feeds whose own dates hold the day, below which the day is in doubt (a warning: the stops served say whether it mattered)
MIN_DATE_COVERAGE = 0.90
#: a live feed with this share of the region's connections that drops to none fails
FEED_SHARE = 0.02
#: address rows kept of those in the region's box: below FAIL fails, below WARN warns
ADDRESS_KEPT_FAIL = 0.50
ADDRESS_KEPT_WARN = 0.80
#: counts that say how a build is organised, not how much it holds: not compared with a replaced region
NOT_QUANTITIES = ("zones.indicators", "roads.modes", "basemap.glyphs", "geocode.pcShards", "addr.noNumberRowsFiled")
SHARD_KINDS = ("find", "addr", "names", "pc")
BASEMAP_LAYERS = ("earth", "water", "roads", "places")  # what the basemap style can't do without
# words that say what kind of place, not which one (app/src/geocode.ts KIND_HINTS)
KIND_HINTS = {"station", "railway", "rail", "train", "hospital", "university", "uni"}


@dataclass
class Report:
    lines: list[tuple[str, str, str]] = field(default_factory=list)
    echo: bool = True

    def add(self, status: str, check: str, message: str) -> None:
        self.lines.append((status, check, message))
        if self.echo:
            print(f"{status:<5} {check}: {message}", flush=True)

    @property
    def failed(self) -> list[tuple[str, str, str]]:
        return [x for x in self.lines if x[0] == "FAIL"]


def published(rel: Path) -> bool:
    """Whether ``hah publish`` uploads this file (``publish.stage``). The steps' ``*-meta.json``
    are published too (since 2026-12-13): with them, a later ``hah build --only transit manifest``
    can start from the live version (``hah refresh restore``, docs/REFRESH.md)."""
    return rel.suffix not in (".tmp", ".npz")


def _json(path: Path):
    return json.loads(path.read_text())


def _mb(n: int) -> str:
    return f"{n / 1e6:.2f} MB"


# ---------------------------------------------------------------------------------------------
# 1. manifest


def templates(m: dict) -> list[tuple[str, str]]:
    """(what, path template) for every file the manifest points the app at."""
    out = [("zones", m["zones"]["file"]), ("basemap", m["basemap"]["file"]),
           *((f"basemap z{b['minzoom']}" + (f" x{b['x'][0]}-{b['x'][1]}" if "x" in b else ""), b["file"])
             for b in m["basemap"].get("more", [])), ("glyphs", m["basemap"]["glyphs"]),
           ("sprite", m["basemap"]["sprite"] + "{sprite}")]
    if m.get("walkability"):
        out.append(("walkability", m["walkability"]["file"]))
    if m.get("cities"):
        out.append(("cities", m["cities"]["file"]))
    g = m["geocode"]
    # a region with no postcodes at all (Hong Kong: "none") has no postcode files
    out += [*([("postcodes", g["postcodes"])] if g.get("postcode") != "none" else []), ("names", g["names"])]
    if g.get("near"):
        out.append(("near", g["near"]["path"]))
    for k, v in (g.get("find") or {}).items():
        out.append((k, v))
    for mode, r in m["roads"].items():
        out.append((f"roads.{mode}", f"roads/{mode}/{r['z']}/{{x}}/{{y}}.bin"))
    return out


def resolve(region_dir: Path, template: str) -> int:
    """How many files a template matches ("{key}" etc. match anything, "/" included for sprites)."""
    pattern = re.sub(r"\{[^}]+\}", "*", template)
    n = sum(1 for p in region_dir.glob(pattern) if p.is_file())
    if not n and template.endswith("{sprite}"):  # sprite is a prefix: "sprites/v4" + "/light.json"
        n = sum(1 for p in region_dir.glob(pattern.rstrip("*") + "/**/*") if p.is_file())
    return n


def pmtiles_layers(path: Path) -> list[str]:
    """The vector layer ids in a PMTiles v3 file's metadata; raises ValueError if it isn't one."""
    with open(path, "rb") as f:
        head = f.read(127)
        if len(head) < 127 or not head.startswith(b"PMTiles"):
            raise ValueError("not a PMTiles file")
        if head[7] != 3:
            raise ValueError(f"PMTiles version {head[7]}, expected 3")
        meta_off, meta_len = struct.unpack("<QQ", head[24:40])
        f.seek(meta_off)
        raw = f.read(meta_len)
    if len(raw) != meta_len:
        raise ValueError("truncated (metadata past the end of the file)")
    comp = head[97]  # internal compression: 1 none, 2 gzip
    if comp == 2:
        raw = zlib.decompress(raw, 31)
    elif comp not in (0, 1):
        raise ValueError(f"unsupported metadata compression {comp}")
    return [layer["id"] for layer in json.loads(raw).get("vector_layers", [])]


def load_keys(index_dir: Path) -> dict[str, int]:
    keys: dict[str, int] = {}
    for f in sorted((index_dir / "keys").glob("*.json")):
        keys.update(_json(f))
    return keys


def basemap_problems(basemap: dict) -> list[str]:
    """What's wrong with the way a basemap in several files is cut (``basemap.more``): bands of
    zooms that overlap or leave a gap, and a band split by area (entries with ``x``) whose stripes
    aren't one contiguous run of tile columns."""
    more = basemap.get("more", [])
    bands: dict[tuple[int, int], list[dict]] = {}
    for b in more:
        bands.setdefault((b["minzoom"], b["maxzoom"]), []).append(b)
    out, next_zoom = [], None
    for lo, hi in sorted(bands):
        if hi < lo:
            out.append(f"band z{lo}-{hi} is empty")
        if next_zoom is not None and lo != next_zoom:
            out.append(f"band z{lo}-{hi} doesn't follow on from z{next_zoom - 1}")
        next_zoom = hi + 1
        entries = bands[(lo, hi)]
        striped = [b for b in entries if "x" in b]
        if not striped:
            if len(entries) > 1:
                out.append(f"band z{lo}-{hi} has {len(entries)} files and no stripes")
            continue
        if len(striped) != len(entries):
            out.append(f"band z{lo}-{hi} mixes stripes and a whole file")
            continue
        xs = sorted(tuple(b["x"]) for b in striped)
        if any(x0 >= x1 for x0, x1 in xs):
            out.append(f"band z{lo}-{hi}: an empty stripe in {xs}")
        if any(a[1] != b[0] for a, b in zip(xs, xs[1:])):
            out.append(f"band z{lo}-{hi}: stripes {xs} aren't one contiguous run of columns")
        if xs[-1][1] > 1 << lo:
            out.append(f"band z{lo}-{hi}: stripes reach column {xs[-1][1]}, past the {1 << lo} at z{lo}")
    if sorted(bands) and sorted(bands)[-1][1] != basemap["maxzoom"]:
        out.append(f"the last band ends at z{sorted(bands)[-1][1]}, not the basemap's maxzoom {basemap['maxzoom']}")
    return out


def check_basemap_files(region_dir: Path, basemap: dict, report: Report, *, limit: int = MAX_OBJECT_BYTES) -> None:
    """A basemap in several files: each there and under the size limit, and cut cleanly (``basemap_problems``)."""
    problems = basemap_problems(basemap)
    files = [basemap["file"], *(b["file"] for b in basemap["more"])]
    sizes = {}
    for f in files:
        p = region_dir / f
        if not p.exists():
            problems.append(f"{f} missing")
            continue
        sizes[f] = p.resolve().stat().st_size
        if sizes[f] > limit:
            problems.append(f"{f} is {_mb(sizes[f])}, over {_mb(limit)}")
    if problems:
        report.add("FAIL", "manifest", "basemap: " + "; ".join(problems[:6]))
    else:
        stripes = sum(1 for b in basemap["more"] if "x" in b)
        report.add("PASS", "manifest", f"basemap: {len(files)} files ({stripes} of them stripes), largest {_mb(max(sizes.values()))}")


def check_manifest(region_dir: Path, report: Report) -> dict | None:
    path = region_dir / "manifest.json"
    if not path.exists():
        report.add("FAIL", "manifest", f"{path} missing: run the manifest step")
        return None
    m = _json(path)
    try:
        check(m)
    except jsonschema.ValidationError as e:
        report.add("FAIL", "manifest", f"schema: {e.message} at {'/'.join(map(str, e.absolute_path))}")
        return None
    except ValueError as e:
        report.add("FAIL", "manifest", str(e))
        return None
    report.add("PASS", "manifest", f"version {m['version']} matches the schema")

    found, missing = 0, []
    for what, t in templates(m):
        n = resolve(region_dir, t)
        found += n
        if not n:
            missing.append(f"{what} ({t})")
    if missing:
        report.add("FAIL", "manifest", "no files for " + ", ".join(missing))
    else:
        report.add("PASS", "manifest", f"{len(templates(m))} paths resolve ({found:,} files)")

    if m["basemap"].get("more"):
        check_basemap_files(region_dir, m["basemap"], report)

    for kind in ("find", "addr") if m["geocode"].get("find") else ():
        d = region_dir / "geocode" / kind
        keys = load_keys(d)
        want = {k for k, n in keys.items() if n >= 0}
        have = {p.stem for p in d.glob("*.json")}
        lost, stray = sorted(want - have), sorted(have - want)
        if lost or stray:
            report.add("FAIL", "manifest", f"geocode/{kind}: {len(lost)} keys without a shard {lost[:5]}, "
                                           f"{len(stray)} shards without a key {stray[:5]}")
        else:
            report.add("PASS", "manifest", f"geocode/{kind}: {len(want):,} keys, each with its shard")

    pm = [(m["zones"]["file"], [m["zones"]["layer"]]), (m["basemap"]["file"], list(BASEMAP_LAYERS))]
    if m.get("walkability"):
        pm.append((m["walkability"]["file"], [m["walkability"]["layer"]]))
    for file, want_layers in pm:
        p = region_dir / file
        if not p.exists():
            continue  # already reported above
        try:
            layers = pmtiles_layers(p)
        except (ValueError, OSError, json.JSONDecodeError, zlib.error) as e:
            report.add("FAIL", "manifest", f"{file}: {e}")
            continue
        lacking = [x for x in want_layers if x not in layers]
        if lacking:
            report.add("FAIL", "manifest", f"{file}: missing layers {lacking} (has {layers})")
        else:
            report.add("PASS", "manifest", f"{file}: {_mb(p.stat().st_size)}, layers {', '.join(want_layers)}")
    return m


# ---------------------------------------------------------------------------------------------
# 2. counts


def manifest_counts(m: dict) -> dict[str, int]:
    c = {f"zones.{n}": v["zones"] for n, v in m["zones"]["nations"].items() if "zones" in v}
    c["zones.indicators"] = len(m["zones"]["indicators"])
    c["roads.modes"] = len(m["roads"])
    return c


def key_counts(kind: str, keys: dict[str, int]) -> dict[str, int]:
    """Rows filed (a row is filed once per word, so this is filings, not distinct rows) and shards."""
    return {f"{kind}.rowsFiled": sum(n for n in keys.values() if n > 0), f"{kind}.shards": sum(1 for n in keys.values() if n >= 0)}


def build_counts(region_dir: Path, m: dict) -> dict[str, int]:
    c = manifest_counts(m)
    geo = region_dir / "geocode"
    if m["geocode"].get("find"):
        for kind in ("find", "addr"):
            c.update(key_counts(kind, load_keys(geo / kind)))
        no_numbers = 0
        for f in (geo / "addr").glob("*.json"):
            no_numbers += sum(1 for r in _json(f) if all(n[0] == "" for n in r[2]) and len(r) < 4)
        c["addr.noNumberRowsFiled"] = no_numbers
    pcs = list((geo / "pc").glob("*.json"))
    c["geocode.postcodes"] = sum(len(_json(f)) for f in pcs)
    c["geocode.pcShards"] = len(pcs)
    names = set()
    for f in (geo / "names").glob("*.json"):
        names.update(json.dumps(r[:4]) for r in _json(f))
    c["geocode.names"] = len(names)
    if (geo / "near").is_dir():
        c["geocode.nearPlaces"] = sum(len(_json(f)) for f in (geo / "near").glob("*.json"))
    for mode, r in m["roads"].items():
        c[f"roads.{mode}.tiles"] = sum(1 for _ in (region_dir / "roads" / mode / str(r["z"])).glob("*/*.bin"))
    rm = region_dir / "roads" / "roads-meta.json"
    if rm.exists():
        for mode, v in _json(rm).items():
            for k in ("nodes", "edges"):
                if k in v:
                    c[f"roads.{mode}.{k}"] = v[k]
    wm = region_dir / "walkability-meta.json"
    if wm.exists():
        stats = _json(wm).get("stats", {})
        if "cellsWithData" in stats:
            c["walkability.cellsWithData"] = stats["cellsWithData"]
        for k, v in stats.get("pois", {}).items():
            c[f"walkability.pois.{k}"] = v
    if m.get("cities"):
        c["cities.towns"] = len(_json(region_dir / m["cities"]["file"])["towns"])
    c["basemap.glyphs"] = resolve(region_dir, m["basemap"]["glyphs"])
    tm = region_dir / "transit-meta.json"
    if m.get("transit") and tm.exists():
        for f in _json(tm).get("feeds", []):
            c[f"{FEED_PREFIX}{f['id']}"] = int(f.get("connections", 0))
    return dict(sorted(c.items()))


def fetch_json(url: str):
    """JSON at a URL, or None if it isn't there (404/403: R2 answers both for a missing object)."""
    r = requests.get(url, timeout=30, headers={"User-Agent": "hah-validate"})
    if r.status_code in (403, 404):
        return None
    r.raise_for_status()
    return r.json()


def live_counts(base: str, region_dir: Path, fetch) -> tuple[dict[str, int], str]:
    """The live version's counts: its counts.json, else what its manifest and key files show."""
    c = fetch(f"{base}/{COUNTS_FILE}")
    if c is not None:
        return c, COUNTS_FILE
    m = fetch(f"{base}/manifest.json")
    if m is None:
        raise RuntimeError(f"{base}/manifest.json not found")
    c = manifest_counts(m)
    if m["geocode"].get("find"):
        for kind in ("find", "addr"):
            chars = set(string.ascii_lowercase + string.digits) | {p.stem for p in (region_dir / "geocode" / kind / "keys").glob("*.json")}
            with ThreadPoolExecutor(16) as pool:
                parts = pool.map(lambda ch, kind=kind: fetch(f"{base}/geocode/{kind}/keys/{ch}.json"), sorted(chars))
            keys: dict[str, int] = {}
            for p in parts:
                keys.update(p or {})
            c.update(key_counts(kind, keys))
    return c, "manifest and key files (published before counts.json)"


def check_counts(region_dir: Path, m: dict, region: str, against: str | None, report: Report, *,
                 max_drop: float = MAX_DROP, max_rise: float = MAX_RISE, fetch=None) -> dict[str, int]:
    fetch = fetch or fetch_json
    counts = build_counts(region_dir, m)
    (region_dir / COUNTS_FILE).write_text(json.dumps(counts, indent=1))
    if not against:
        report.add("SKIP", "counts", f"{len(counts)} counts written; not compared (no --against)")
        return counts
    try:
        index = fetch(f"{against}/regions.json") or {"regions": []}
        entry = next((r for r in index.get("regions", []) if r["id"] == region), None)
        if entry is None:
            report.add("SKIP", "counts", f"{region} isn't published at {against}: nothing to compare with")
            return counts
        prev, source = live_counts(f"{against}/{entry['path']}", region_dir, fetch)
    except Exception as e:  # noqa: BLE001 - offline or the live data is odd: say so, don't block
        report.add("WARN", "counts", f"couldn't read the live version from {against}: {e}")
        return counts
    label = f"live {entry['path']}"
    check_feed_counts(prev, counts, label, report)
    prev = {k: v for k, v in prev.items() if not k.startswith(FEED_PREFIX)}
    ok = 0
    for k in sorted(prev):
        before, now = prev[k], counts.get(k)
        if now is None:
            report.add("FAIL", "counts", f"{k}: {before:,} in {label}, missing from this build")
        elif before > 0 and now < before * (1 - max_drop):
            report.add("FAIL", "counts", f"{k}: {before:,} -> {now:,} ({(now - before) / before:+.1%}, limit -{max_drop:.0%})")
        elif before > 0 and now > before * (1 + max_rise):
            report.add("WARN", "counts", f"{k}: {before:,} -> {now:,} ({(now - before) / before:+.1%})")
        elif before == 0 and now > 0:
            report.add("WARN", "counts", f"{k}: 0 -> {now:,}")
        else:
            ok += 1
    new = [k for k in counts if k not in prev and not k.startswith(FEED_PREFIX)]
    report.add("PASS", "counts", f"{ok} of {len(prev)} counts within limits vs {label} (from {source})"
               + (f"; {len(new)} not in it" if new else ""))
    return counts


def check_feed_counts(prev: dict[str, int], counts: dict[str, int], label: str, report: Report) -> None:
    """Feed by feed against the live version: one that carried 2%+ of the region's connections and
    now carries none fails (its timetable ran out, or it broke); one that lost over half warns."""
    before = {k: v for k, v in prev.items() if k.startswith(FEED_PREFIX)}
    total = sum(before.values())
    if not total:
        return
    gone, fell = [], []
    for k, v in sorted(before.items(), key=lambda kv: -kv[1]):
        if v < FEED_SHARE * total:
            continue
        now = counts.get(k, 0)
        name = k[len(FEED_PREFIX):]
        if now == 0:
            gone.append(f"{name} ({v:,} -> 0)")
        elif now < v / 2:
            fell.append(f"{name} ({v:,} -> {now:,})")
    if gone:
        report.add("FAIL", "transit feeds", f"no connections now in feeds that carried 2%+ of {label}'s: {', '.join(gone[:8])}")
    if fell:
        report.add("WARN", "transit feeds", f"feeds down by over half against {label}: {', '.join(fell[:8])}")
    if not gone and not fell:
        report.add("PASS", "transit feeds", f"every feed with 2%+ of {label}'s connections still runs, none down by half")


def check_transit_feeds(region_dir: Path, m: dict, report: Report) -> None:
    """The feeds behind the timetables: no big feed without service on the day, and nearly every
    stop served. Built on 2026-12-09, Canada's day was past the end of 55 of 133 feeds: TTC, STM,
    TransLink had no service, and validate passed (the region as a whole had connections).
    A feed that couldn't be read has no size: it only warns here, and fails in
    ``check_feed_counts`` when the live version had it carrying 2%+ of the connections (a new
    region's broken big feed shows in ``hah plausible`` as a city without transit)."""
    tm = region_dir / "transit-meta.json"
    if not m.get("transit") or not tm.exists():
        return
    meta = _json(tm)
    feeds = meta.get("feeds", [])
    if not feeds:
        return
    day = meta.get("date")
    broken = [f["id"] for f in feeds if f.get("error")]
    if broken:
        report.add("WARN", "transit feeds", f"{len(broken)} of {len(feeds)} feeds couldn't be read: {', '.join(broken[:8])}")
    cov = meta.get("dateCoverage")
    if cov and cov.get("of") and cov["suits"] < MIN_DATE_COVERAGE * cov["of"]:
        report.add("WARN", "transit feeds", f"{day} is inside {cov['suits']} of {cov['of']} feeds' own dates")
    sized = [f for f in feeds if "stops" in f]
    if not sized:
        idle = sum(1 for f in feeds if not f.get("connections"))
        report.add("WARN", "transit feeds", f"{idle} of {len(feeds)} feeds have no service on {day}; their sizes weren't recorded "
                   "(built before 2026-12-09): rebuild `transit` to check them")
        return
    total = sum(f["stops"] for f in sized)
    if not total:
        report.add("FAIL", "transit feeds", "the feeds have no stops in the region")
        return
    served = sum(f["stops"] for f in sized if f.get("connections"))
    big_idle = sorted((f for f in sized if not f.get("connections") and f["stops"] >= BIG_FEED_STOPS * total), key=lambda f: -f["stops"])
    problems = []
    if big_idle:
        problems.append("no service on " + str(day) + " in " + ", ".join(
            f"{f.get('name') or f['id']} ({f['stops'] / total:.0%} of stops)" for f in big_idle[:6]))
    if served < MIN_STOPS_SERVED * total:
        problems.append(f"only {served / total:.0%} of the feeds' stops have service on {day} (at least {MIN_STOPS_SERVED:.0%}): "
                        "is the day past the feeds' end?")
    if problems:
        report.add("FAIL", "transit feeds", "; ".join(problems))
    else:
        idle = sum(1 for f in sized if not f.get("connections"))
        report.add("PASS", "transit feeds", f"{served / total:.0%} of {total:,} stops served on {day}; {idle} small feeds idle")


def check_shortfalls(region_dir: Path, report: Report) -> None:
    """Steps that did less than they could, from what each step records: address rows in the
    region's box that didn't read (no number, no street: a register's fields have changed)."""
    gm = region_dir / "geocode" / "geocode-meta.json"
    ap = _json(gm).get("addressRows") if gm.exists() else None
    if not isinstance(ap, dict) or not ap.get("inBox"):
        return  # no register, or built before 2026-12-09
    share = ap["kept"] / ap["inBox"]
    msg = f"{ap['kept']:,} of {ap['inBox']:,} address rows in the region read ({share:.0%})"
    if share < ADDRESS_KEPT_FAIL:
        report.add("FAIL", "shortfalls", f"{msg}: most of the register didn't read (its fields changed?)")
    elif share < ADDRESS_KEPT_WARN:
        report.add("WARN", "shortfalls", msg)
    else:
        report.add("PASS", "shortfalls", msg)


def check_replaced(region: str, counts: dict[str, int], against: str | None, report: Report, *, fetch=None,
                   max_drop: float = MAX_DROP, region_dir: Path | None = None) -> None:
    """A region that replaces others (``REPLACES`` in its module, {id: published path}) holds at
    least what each did: Canada, Ontario's addresses, roads and postcodes."""
    import importlib

    try:
        replaces = getattr(importlib.import_module(f"hah.regions.{region.replace('-', '_')}"), "REPLACES", {})
    except ImportError:
        return
    if not replaces or not against:
        return
    fetch = fetch or fetch_json
    for old, path in replaces.items():
        try:
            prev, _ = live_counts(f"{against}/{path}", region_dir or Path("."), fetch)
        except Exception as e:  # noqa: BLE001 - say so, don't block
            report.add("WARN", "replaced", f"couldn't read {path}'s counts: {e}")
            continue
        short = []
        for k, v in sorted(prev.items()):
            if k.startswith(FEED_PREFIX) or k in NOT_QUANTITIES or k.endswith(".shards") or k not in counts or v <= 0:
                continue
            if counts[k] < v * (1 - max_drop):
                short.append(f"{k}: {v:,} in {path}, {counts[k]:,} here")
        if short:
            report.add("FAIL", "replaced", f"holds less than {old}, which it replaces: {'; '.join(short[:6])}")
        else:
            report.add("PASS", "replaced", f"holds at least what {path} did")


# ---------------------------------------------------------------------------------------------
# 3. shards


def check_shards(region_dir: Path, report: Report, *, limit: int = MAX_SHARD_BYTES, postcodes: bool = True) -> None:
    """``postcodes``: whether the region has any (not Hong Kong): its ``pc`` folder is then empty."""
    for kind in SHARD_KINDS:
        d = region_dir / "geocode" / kind
        if not d.is_dir() or (kind == "pc" and not postcodes):
            continue
        top = sorted(((p.stat().st_size, p.name) for p in d.glob("*.json")), reverse=True)[:3]
        if not top:
            report.add("FAIL", "shards", f"geocode/{kind}: no shards")
            continue
        listed = ", ".join(f"{n} {_mb(s)}" for s, n in top)
        if top[0][0] > limit:
            report.add("FAIL", "shards", f"geocode/{kind}: {listed} (limit {_mb(limit)})")
        else:
            report.add("PASS", "shards", f"geocode/{kind} largest: {listed}")


# ---------------------------------------------------------------------------------------------
# 4. known places (lookups as in app/src/geocode.ts)


def leaves(keys_dir: Path, word: str) -> tuple[list[str], int] | None:
    """``Geocoder.leaves``: the shards holding a word's rows, and how many rows that is."""
    f = keys_dir / f"{word[0]}.json"
    if not f.exists():
        return None
    keys = _json(f)
    key = word[:3]
    while keys.get(key) == -1 and len(word) > len(key):
        key = word[: len(key) + 1]
    if keys.get(key) != -1:
        return ([key], keys[key]) if keys.get(key) else None
    under = [k for k in keys if k.startswith(key) and keys[k] > 0]
    exact = [f"{key}_"] if keys.get(f"{key}_") else []
    chosen = under if len(under) <= 6 else exact
    return (chosen, sum(keys[k] for k in chosen)) if chosen else None


def rows(index_dir: Path, words: list[str], tries: int) -> list[list]:
    """``Geocoder.rows``: the rows filed under the rarest ``tries`` words."""
    found = sorted((x for x in (leaves(index_dir / "keys", w) for w in set(words)) if x), key=lambda x: x[1])[:tries]
    out = []
    for keys, _ in found:
        for k in keys:
            p = index_dir / f"{k}.json"
            if p.exists():
                out += _json(p)
    return out


def lookup(region_dir: Path, m: dict, place: dict) -> str | None:
    """Where the app would find ``place`` (a short description), or None."""
    geo = region_dir / "geocode"
    idx = place["index"]
    if idx == "pc":
        code = place["code"]
        if m["geocode"].get("postcode") == "us-zip":
            shard, key = code[:3], code
        elif m["geocode"].get("postcode") == "pattern":
            key = pattern_key(code)
            shard = key[: m["geocode"]["postcodeFormat"]["shard"]]
        elif m["geocode"].get("postcode") == "nl":
            key = code.replace(" ", "").upper()  # "1012 LG", or a four-digit area "1012"
            shard = key[:4]
        else:
            shard, key = postcode_key(code)
        p = geo / "pc" / f"{shard}.json"
        return f"pc/{shard}.json" if p.exists() and key in _json(p) else None
    if idx == "names":
        every = normalise(place["name"]).split()
        tokens = [t for t in every if not (t in KIND_HINTS and len(every) > 1)]
        skip = STOP_WORDS | LANGUAGE_NAME_STOP.get(m["geocode"].get("language") or "", frozenset())
        tok = next((t for t in tokens if len(t) >= 2 and t not in skip), None) or next((t for t in tokens if len(t) >= 2), None)
        key = name_key(tok, set(m["geocode"].get("namesSplit", []))) if tok else None
        p = geo / "names" / f"{key}.json" if key else None
        if not p or not p.exists():
            return None
        want = normalise(place["name"])
        hit = any(normalise(e[0]) == want and (not place.get("kind") or e[1] == place["kind"]) for e in _json(p))
        return f"names/{key}.json" if hit else None
    if not m["geocode"].get("find"):
        return None
    want = street_words(place["name"])
    if idx == "find":
        words = [t for t in want if len(t) >= 3 and t not in STOP_WORDS]
        hit = any(street_words(r[0]) == want for r in rows(geo / "find", words, 2))
        return "find" if hit else None
    if idx == "addr":
        typed = street_words(f"{place['name']} {place.get('town', '')}")
        usable = [w for w in typed if (len(w) >= 3 or w.isdigit()) and w not in STOP_WORDS]
        generic = LANGUAGE_GENERIC.get(m["geocode"].get("language") or "", frozenset())
        words = [w for w in usable if w not in GENERIC_STREET and w not in generic] or usable
        town = normalise(place.get("town", ""))
        for r in rows(geo / "addr", words, 3):
            if street_words(r[0]) != want or (town and not normalise(r[1]).startswith(town)):
                continue
            if place.get("noNumbers") and not all(n[0] == "" for n in r[2]):
                continue
            return f"addr, {r[1]}, {len(r[2])} points" + (f", {len(r[3])} ranges" if len(r) > 3 and r[3] else "")
        return None
    raise ValueError(f"unknown index {idx!r} in known_places.json")


def check_places(region_dir: Path, m: dict, region: str, report: Report, known: dict | None = None) -> None:
    places = (known if known is not None else KNOWN_PLACES).get(region, [])
    if not places:
        report.add("SKIP", "places", f"no known places listed for {region} in known_places.json")
        return
    for place in places:
        what = place.get("name") or place.get("code")
        desc = " ".join(x for x in (what, f"({place['kind']})" if place.get("kind") else "",
                                    f"in {place['town']}" if place.get("town") else "",
                                    "with no house numbers" if place.get("noNumbers") else "") if x)
        where = lookup(region_dir, m, place)
        if where:
            report.add("PASS", "places", f"{desc}: found ({where})")
        else:
            why = " (no find/addr index in the manifest)" if place["index"] in ("find", "addr") and not m["geocode"].get("find") else ""
            report.add("FAIL", "places", f"{desc}: not found in {place['index']}{why}")


# ---------------------------------------------------------------------------------------------
# 5. file sizes


def check_transit(region_dir: Path, m: dict, report: Report, *, today=None) -> None:
    """The timetables the manifest names: every tile readable, stops and trips in range, the
    modes offered the ones the timetables have, and a service day that hasn't passed."""
    import datetime as dt
    import struct

    import numpy as np

    t = m.get("transit")
    if not t:
        report.add("WARN", "transit", "no public transport timetables (ADDING-A-REGION.md §6: every region should have them)")
        return
    problems = []
    try:
        raw = (region_dir / t["stops"]).read_bytes()
        if len(raw) < 12:
            report.add("FAIL", "transit", f"{t['stops']} is truncated ({len(raw)} bytes)")
            return
        magic, ver, n = struct.unpack_from("<4sB3xI", raw)
        if magic != b"HAHS" or ver != 1 or len(raw) != 12 + 8 * n:
            problems.append("stops.bin is malformed")
    except FileNotFoundError:
        report.add("FAIL", "transit", f"{t['stops']} missing")
        return
    total = 0
    # the build's own count of each layer's tiles, where it's at hand: a layer with none on disk is a lost upload
    built = {}
    meta_path = region_dir / "transit-meta.json"
    if meta_path.exists():
        import json as _json

        built = {x["id"]: x.get("tiles", 0) for x in _json.loads(meta_path.read_text())["layers"]}
    for layer in t["layers"]:
        files = list((region_dir / "transit" / layer["id"]).rglob("*.bin"))
        if layer["id"] in built and built[layer["id"]] != len(files):
            problems.append(f"layer {layer['id']}: {len(files)} tiles on disk, the build wrote {built[layer['id']]}")
        for p in files:
            b = p.read_bytes()
            if len(b) < 20:
                problems.append(f"{p.relative_to(region_dir)} is truncated")
                continue
            magic, ver, _, z, _, _, _, k = struct.unpack_from("<4sBBBBIII", b)
            if magic != b"HAHT" or ver != 1 or z != layer["z"] or len(b) != 20 + 17 * k:
                problems.append(f"{p.relative_to(region_dir)} is malformed")
                continue
            stops = np.frombuffer(b, "<u4", 2 * k, 20)
            trips = np.frombuffer(b, "<u4", k, 20 + 8 * k)
            if k and (stops.max() >= n or trips.max() >= t["trips"]):
                problems.append(f"{p.relative_to(region_dir)} refers to stops or trips that don't exist")
            total += k
    on = {mode for mode in ("bus", "coach", "train", "transit") if m["modes"][mode]["enabled"]}
    if on != set(t["modes"]):
        problems.append(f"modes offered {sorted(on)} aren't the timetables' {sorted(t['modes'])}")
    if total == 0:
        problems.append("no connections at all")
    if problems:
        report.add("FAIL", "transit", "; ".join(problems[:5]))
        return
    day = dt.date.fromisoformat(t["date"])
    # a recent Tuesday is chosen on purpose when no future one suits every feed (transit.service_date,
    # up to three weeks back): only a timetable older than that, with slack, wants a rebuild
    if day < (today or dt.date.today()) - dt.timedelta(days=STALE_TIMETABLE_DAYS):
        report.add("WARN", "transit", f"the timetables are for {day}, over {STALE_TIMETABLE_DAYS} days ago: rebuild `transit`")
    report.add("PASS", "transit", f"{n:,} stops, {total:,} connections, {t['trips']:,} trips for {day}; modes {sorted(on)}")


#: compressed: City Finder loads its towns in one go
MAX_CITIES_BYTES = 1_000_000


def check_cities(region_dir: Path, m: dict, report: Report) -> None:
    """City Finder has towns to offer, and is light enough to open on a phone."""
    if not m.get("cities"):
        return
    raw = (region_dir / m["cities"]["file"]).read_bytes()
    towns, size = len(json.loads(raw)["towns"]), len(zlib.compress(raw, 9))
    if not towns:
        report.add("FAIL", "cities", "no towns: were the settlement grids read?")
    elif size > MAX_CITIES_BYTES:
        report.add("FAIL", "cities", f"{_mb(size)} compressed, limit {_mb(MAX_CITIES_BYTES)}")
    else:
        report.add("PASS", "cities", f"{towns:,} towns, {_mb(size)} compressed")


def check_sizes(region_dir: Path, report: Report, *, limit: int = MAX_OBJECT_BYTES) -> None:
    sizes = []
    for p in region_dir.rglob("*"):
        rel = p.relative_to(region_dir)
        if p.is_file() and published(rel):
            sizes.append((p.resolve().stat().st_size, str(rel)))
    over = sorted(s for s in sizes if s[0] > limit)
    biggest = max(sizes, default=(0, "-"))
    if over:
        report.add("FAIL", "sizes", f"over {_mb(limit)} (not edge-cached; range requests fail): "
                   + ", ".join(f"{n} {_mb(s)}" for s, n in over))
    else:
        report.add("PASS", "sizes", f"{len(sizes):,} files, {_mb(sum(s for s, _ in sizes))}; largest {biggest[1]} {_mb(biggest[0])}")


def check_neighbours(region_dir: Path, region: str, report: Report) -> None:
    """A US state's region is built from its own extract and its neighbours': each of those states
    must be among the admin areas, or a town over the line doesn't know its state ("Columbus, GA"
    from Alabama found nothing when Georgia's boundary came incomplete, 2026-12-08)."""
    import importlib

    if not region.startswith("us-"):
        return
    try:
        extracts = importlib.import_module(f"hah.regions.{region.replace('-', '_')}").STATE.extracts
        areas = _json(region_dir / "geocode" / "admin.json")["areas"]
    except (ImportError, AttributeError, FileNotFoundError, KeyError):
        return
    have = {a["names"][-1].lower().replace(" ", "-") for a in areas if a.get("names")}
    missing = [e for e in extracts if e not in have]
    if missing == extracts[:1] and len(extracts) == 1:
        # Alaska: its own boundary doesn't assemble (it crosses the antimeridian), and it has no
        # neighbour to mistake a town for; its boroughs are there, and the manifest names the state
        report.add("WARN", "neighbours", f"no admin area for {extracts[0]} itself (the only state in the region)")
    elif missing:
        report.add("FAIL", "neighbours", f"no admin area for {', '.join(missing)}: its boundary is incomplete in the merged extract "
                   "(delete the cached us/<region>-buffered.osm.pbf and build geocode again)")
    else:
        report.add("PASS", "neighbours", f"all {len(extracts)} states the region is built from are among the admin areas")


# ---------------------------------------------------------------------------------------------


def run(out_root: Path, region: str, *, against: str | None = PUBLIC_URL, max_drop: float = MAX_DROP,
        max_rise: float = MAX_RISE, max_shard_bytes: int = MAX_SHARD_BYTES, fetch=None,
        known: dict | None = None, echo: bool = True) -> Report:
    region_dir = Path(out_root) / region
    report = Report(echo=echo)
    if echo:
        print(f"validating {region_dir}", flush=True)
    m = check_manifest(region_dir, report)
    if m is not None:
        counts = check_counts(region_dir, m, region, against, report, max_drop=max_drop, max_rise=max_rise, fetch=fetch)
        check_replaced(region, counts, against, report, fetch=fetch, max_drop=max_drop, region_dir=region_dir)
    check_shards(region_dir, report, limit=max_shard_bytes, postcodes=m is None or m["geocode"].get("postcode") != "none")
    if m is not None:
        check_places(region_dir, m, region, report, known)
        check_neighbours(region_dir, region, report)
        check_transit(region_dir, m, report)
        check_transit_feeds(region_dir, m, report)
        check_cities(region_dir, m, report)
    check_shortfalls(region_dir, report)
    check_sizes(region_dir, report)
    if echo:
        f = report.failed
        warns = sum(1 for x in report.lines if x[0] == "WARN")
        print(f"{region}: {len(f)} failed, {warns} warnings, {len(report.lines)} checks", flush=True)
    return report


def cmd_validate(args: argparse.Namespace) -> None:
    report = run(Path(args.out), args.region, against=None if args.offline else args.against.rstrip("/"),
                 max_drop=args.max_drop, max_rise=args.max_rise, max_shard_bytes=int(args.max_shard_mb * 1e6))
    if report.failed:
        sys.exit(1)


def add_parser(sub: argparse._SubParsersAction) -> None:
    from .cli import DEFAULT_OUT

    p = sub.add_parser("validate", help="check a built region before publishing it")
    p.add_argument("region")
    p.add_argument("--out", default=str(DEFAULT_OUT))
    p.add_argument("--against", default=PUBLIC_URL, help="data site to compare counts with (default: live)")
    p.add_argument("--offline", action="store_true", help="don't compare counts with the live version")
    p.add_argument("--max-drop", type=float, default=MAX_DROP, help="fail when a count falls by more than this (0.1 = 10%%)")
    p.add_argument("--max-rise", type=float, default=MAX_RISE, help="warn when a count rises by more than this")
    p.add_argument("--max-shard-mb", type=float, default=MAX_SHARD_BYTES / 1e6)
    p.set_defaults(func=cmd_validate)
