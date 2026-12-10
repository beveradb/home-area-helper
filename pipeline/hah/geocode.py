"""Static geocoder files: postcode lookups and a place-name gazetteer, sharded for the browser.

- ``geocode/pc/<OUTWARD>.json``: ``{"CB21TN": [lon, lat], ...}`` (postcode without spaces)
- ``geocode/names/<kk>.json``: ``[[name, kind, lon, lat, rank, context], ...]`` sorted by rank
  descending, where ``kk`` is the first two characters of a normalised word of the name; each
  entry is listed under every word so "waverley" finds "Edinburgh Waverley".
- ``geocode/near/<ix>_<iy>.json``: ``[[name, kind, lon, lat, rank], ...]`` sorted by rank
  descending: the places (not stations etc.) whose point falls in the map cell
  ``ix = floor(lon / NEAR_CELL_LON)``, ``iy = floor(lat / NEAR_CELL_LAT)``. The app uses it to
  name result areas ("Headingley") without a reverse-geocoding service.
"""

from __future__ import annotations

import csv
import io
import json
import math
import re
import shutil
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import osmium
from pyproj import Transformer

PLACE_RANK = {"city": 100_000, "town": 20_000, "suburb": 5_000, "quarter": 3_000, "village": 1_000,
              "neighbourhood": 500, "island": 300, "hamlet": 100, "locality": 40, "isolated_dwelling": 20}
# Too small or too vague to name an area of the map after (write_near), or to be a street's town.
MINOR_PLACES = {"island", "locality", "isolated_dwelling"}
POI_RANK = {"station": 30_000, "university": 15_000, "hospital": 8_000}
# Stations people know less widely than a railway station: ranked below one of the same name.
STATION_RANK = {"halt": 10_000, "tram_stop": 5_000, "light_rail": 10_000, "subway": 20_000}
CONTEXT_KINDS = {"city", "town"}
NEAR_CELL_LON = 0.5
NEAR_CELL_LAT = 0.25
NEAR_META = {"path": "geocode/near/{cell}.json", "cellLon": NEAR_CELL_LON, "cellLat": NEAR_CELL_LAT}


FOLD = str.maketrans({"ß": "ss", "ø": "o", "æ": "ae", "œ": "oe", "ð": "d", "þ": "th", "ł": "l", "đ": "d", "ı": "i"})


def normalise(text: str) -> str:
    """Lowercase ASCII letters/digits and single spaces ('St. Albans' -> 'st albans')."""
    # "McDonald's" -> "mcdonalds": an apostrophe joins, it doesn't split; "A1(M)" is "a1m"
    text = re.sub(r"\((m)\)", r"\1", text, flags=re.I)
    # letters that have no accent to drop are written out as people type them without a Nordic,
    # German or Polish keyboard ("Tromso", "Strasse"): the same table as app/src/geocode.ts
    t = re.sub(r"['’`]", "", text).lower().translate(FOLD)
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return t.strip()


#: words the app never looks a name up by when another word is typed (``STOP`` in
#: app/src/geocode.ts; ``STOP_WORDS`` in find.py): filing names under them only makes those
#: shards huge in French and Spanish ("de", "la", "le": Spain's "de.json" was 11.8 MB; France's
#: "le.json", with every "Les …", lost 109,318 hamlets and lieux-dits to the size cap)
NAME_STOP = frozenset({"the", "of", "and", "at", "in", "on", "for", "a", "an", "de", "la", "le", "by", "les", "des", "du", "aux"})
#: the articles of a language, which start a great many of its place names ("El Ejido", "Los
#: Barrios", "Sa Pobla"): never a name's key in a region in that language (the app's
#: ``Language.nameStop``). Spain's "el" alone was 5.4 MB after the split (2026-12-08).
LANGUAGE_NAME_STOP: dict[str, frozenset[str]] = {
    "es": frozenset({"el", "los", "las", "lo", "del", "al", "els", "les", "dels", "sa", "ses", "es", "na", "en", "da", "do", "das", "dos", "y", "i"}),
    "pt": frozenset({"o", "os", "as", "do", "da", "dos", "das", "e"}),
    "it": frozenset({"il", "lo", "la", "i", "gli", "le", "l"}),
}
#: a names shard bigger than this (bytes of JSON) is split by the first three letters of its words
#: ("ca" -> "cas", "cam", …; a two-letter word "ca" under "ca_"); the manifest lists the split keys
#: (``geocode.namesSplit``) and the app looks those up by three letters
NAMES_SPLIT_BYTES = 3_000_000


def shard_keys(name: str, split: frozenset[str] | set[str] = frozenset(), stop: frozenset[str] = NAME_STOP) -> set[str]:
    """The names shards a name is filed under: the first two letters of each of its words (of
    three for a word whose two letters are in ``split``), leaving out ``stop`` words (NAME_STOP,
    and the region's language's articles) unless the name has no other."""
    words = [w for w in normalise(name).split() if len(w) >= 2]
    words = [w for w in words if w not in stop] or words
    return {name_key(w, split) for w in words}


def name_key(word: str, split: frozenset[str] | set[str] = frozenset()) -> str:
    """The names shard for a normalised word (``nameKey`` in app/src/geocode.ts)."""
    k = word[:2]
    if k not in split:
        return k
    return word[:3] if len(word) >= 3 else f"{k}_"


# Other names people use: short and official forms, and Welsh and Gaelic names ("Caerdydd",
# "Inbhir Nis"); a former name is still what many people call it ("Millennium Stadium"); and an
# airport's code ("LHR", "CAE").
ALT_NAME_TAGS = ("short_name", "alt_name", "official_name", "name:en", "name:cy", "name:gd", "old_name", "loc_name", "iata")


#: umlauts as German writes them without the keyboard ("Köln" is also "Koeln", "München" "Muenchen")
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue"})


#: a region's own languages' names for its places, where it has several ("Genf" and "Genève",
#: "Sitten" and "Sion"): read as other names of its places and stations (``Country.language``)
LANGUAGE_ALT_TAGS: dict[str, tuple[str, ...]] = {
    "ch": ("name:de", "name:fr", "name:it", "name:rm"),
}


def alt_names(tags, extra: tuple[str, ...] = ()) -> str:
    """The other names people use ("USC" for the University of South Carolina), joined by
    "; ", leaving out any that are just the name itself; a name with an umlaut also comes with
    it written out ("Koeln": folding alone makes "Köln" "Koln"). ``extra``: more tags to read
    (LANGUAGE_ALT_TAGS)."""
    name = normalise(tags.get("name", ""))
    seen, out = {name}, []
    spelled = (tags.get("name") or "").translate(_UMLAUTS)
    for k in (*ALT_NAME_TAGS, *extra, "_umlauts"):
        for v in (spelled if k == "_umlauts" else tags.get(k) or "").split(";"):
            v = v.strip()
            if v and normalise(v) not in seen:
                seen.add(normalise(v))
                out.append(v)
    return "; ".join(out)


def postcode_key(pc: str) -> tuple[str, str]:
    """('CB2 1TN') -> ('CB2', 'CB21TN')."""
    full = re.sub(r"\s+", "", pc.upper())
    return full[:-3], full


def build_postcodes(codepoint_zip: Path, out_dir: Path) -> dict:
    to_wgs = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    shards: dict[str, dict[str, list[float]]] = defaultdict(dict)
    n = 0
    with zipfile.ZipFile(codepoint_zip) as z:
        for name in z.namelist():
            if not (name.startswith("Data/CSV/") and name.endswith(".csv")):
                continue
            rows = list(csv.reader(io.TextIOWrapper(z.open(name), encoding="utf-8")))
            if not rows:
                continue
            e = np.array([float(r[2]) for r in rows])
            nn = np.array([float(r[3]) for r in rows])
            ok = (e > 0) & (nn > 0)  # quality 90 rows have no coordinates
            lon, lat = to_wgs.transform(e, nn)
            for r, lo, la, good in zip(rows, lon, lat, ok):
                if not good:
                    continue
                outward, full = postcode_key(r[0])
                shards[outward][full] = [round(float(lo), 5), round(float(la), 5)]
                n += 1
    pc_dir = out_dir / "geocode" / "pc"
    pc_dir.mkdir(parents=True, exist_ok=True)
    for outward, entries in shards.items():
        (pc_dir / f"{outward}.json").write_text(json.dumps(entries, separators=(",", ":")))
    parents = parent_districts(shards)
    for parent, at in parents.items():
        (pc_dir / f"{parent}.json").write_text(json.dumps({parent: at}, separators=(",", ":")))
    return {"postcodes": n, "outwards": len(shards), "parentDistricts": len(parents)}


def parent_districts(shards: dict[str, dict[str, list[float]]]) -> dict[str, list[float]]:
    """Central London's districts are split by a letter (W1A ... W1W, EC1A ... EC1Y), but people
    write "W1" and "EC1". Each such parent gets a one-entry shard of its own, at the middle of its
    postcodes (the app's district search averages a shard's points)."""
    pts: dict[str, list[list[float]]] = defaultdict(list)
    for outward, entries in shards.items():
        m = re.fullmatch(r"([A-Z]{1,2}\d)[A-Z]", outward)
        if m and m.group(1) not in shards:
            pts[m.group(1)] += entries.values()
    return {k: [round(sum(p[0] for p in v) / len(v), 5), round(sum(p[1] for p in v) / len(v), 5)] for k, v in pts.items()}


NL_POSTCODE = re.compile(r"^([1-9]\d{3})\s?([A-Z]{2})$")


def build_nl_postcodes(points, out_dir: Path) -> dict:
    """Dutch postcodes from the address points (``address_points.Point``: the BAG gives every
    address its postcode): ``geocode/pc/1012.json`` = ``{"1012LG": [lon, lat], ..., "1012": [lon,
    lat]}``. A postcode is at the middle of its addresses; its four-digit area at the middle of
    its postcodes (not of its addresses: a block of flats doesn't drag the area towards it)."""
    sums: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0])
    for _street, _number, _city, postcode, lon, lat in points:
        m = NL_POSTCODE.match((postcode or "").strip().upper())
        if not m:
            continue
        s = sums[m.group(1) + m.group(2)]
        s[0] += lon
        s[1] += lat
        s[2] += 1
    shards: dict[str, dict[str, list[float]]] = defaultdict(dict)
    for pc, (x, y, n) in sorted(sums.items()):
        shards[pc[:4]][pc] = [round(x / n, 5), round(y / n, 5)]
    pc_dir = out_dir / "geocode" / "pc"
    if pc_dir.exists():
        for old in pc_dir.glob("*.json"):
            old.unlink()
    pc_dir.mkdir(parents=True, exist_ok=True)
    for digits, entries in shards.items():
        pts = list(entries.values())
        entries[digits] = [round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5)]
        (pc_dir / f"{digits}.json").write_text(json.dumps(entries, separators=(",", ":")))
    return {"postcodes": len(sums), "outwards": len(shards)}


def build_zip_codes(gazetteer_zip: Path, out_dir: Path, bbox: list[float], within=None) -> dict:
    """US ZIP codes from the Census ZCTA gazetteer (pipe-delimited, national): one shard per
    3-digit prefix, ``geocode/pc/294.json`` = ``{"29401": [lon, lat], ...}``, for the ZCTAs whose
    internal point is inside ``bbox`` (and, given ``within(lon, lat)``, inside the region's clip
    area). ZCTAs approximate USPS ZIPs; PO-box-only ZIPs are absent."""
    w, s, e, n = bbox
    shards: dict[str, dict[str, list[float]]] = defaultdict(dict)
    count = 0
    with zipfile.ZipFile(gazetteer_zip) as z:
        for name in z.namelist():
            if not name.endswith(".txt"):
                continue
            reader = csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8"), delimiter="|")
            reader.fieldnames = [f.strip() for f in reader.fieldnames or []]
            for row in reader:
                code = row["GEOID"].strip()
                lon, lat = float(row["INTPTLONG"]), float(row["INTPTLAT"])
                if len(code) != 5 or not code.isdigit() or not (w <= lon <= e and s <= lat <= n):
                    continue
                if within and not within(lon, lat):
                    continue
                shards[code[:3]][code] = [round(lon, 5), round(lat, 5)]
                count += 1
    pc_dir = out_dir / "geocode" / "pc"
    if pc_dir.exists():
        for old in pc_dir.glob("*.json"):
            old.unlink()
    pc_dir.mkdir(parents=True, exist_ok=True)
    for prefix, entries in shards.items():
        (pc_dir / f"{prefix}.json").write_text(json.dumps(dict(sorted(entries.items())), separators=(",", ":")))
    return {"postcodes": count, "outwards": len(shards)}


class _PlaceHandler:
    """Collects named places, stations, universities and hospitals from an OSM extract."""

    #: how far (degrees) a city's or town's outline may put its middle from the point people gave it
    AREA_TWIN_DEG = {"city": 1.0, "town": 0.3}

    def __init__(self, extra_alt: tuple[str, ...] = ()) -> None:
        self.entries: list[list] = []
        self.extra_alt = extra_alt
        self._points: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)

    def add(self, tags, kind: str, lon: float, lat: float, *, area: bool = False) -> None:
        name = tags.get("name")
        if not name:
            return
        # A city mapped as a point and again as its whole outline: the outline's middle can be
        # tens of kilometres from the centre (Greater Sydney's is at St Clair, 40 km west, and
        # carried the larger population, so "Sydney" went there). The point is the place; points
        # come before outlines in an extract, so an outline with a namesake point nearby is dropped.
        reach = self.AREA_TWIN_DEG.get(kind)
        if reach:
            key = (normalise(name), kind)
            if area and any(abs(lon - x) < reach and abs(lat - y) < reach * 0.66 for x, y in self._points[key]):
                return
            if not area:
                self._points[key].append((lon, lat))
        rank = PLACE_RANK.get(kind) or POI_RANK.get(kind, 100)
        if kind == "station":
            rank = STATION_RANK.get(tags.get("railway", ""), STATION_RANK.get(tags.get("station", ""), rank))
        if kind in PLACE_RANK and ("wikidata" in tags or "wikipedia" in tags):
            rank += 50  # of two hamlets called the same, the one somebody wrote about
        pop = tags.get("population", "")
        if kind in PLACE_RANK and pop.replace(",", "").isdigit():
            rank = max(rank, int(pop.replace(",", "")))
        e = [name, kind, round(lon, 5), round(lat, 5), rank]
        alt = alt_names(tags, self.extra_alt)
        if alt:
            e.append(alt)  # becomes index 6 once add_context puts the context at 5
        self.entries.append(e)

    def classify(self, tags) -> str | None:
        place = tags.get("place")
        if place in PLACE_RANK:
            return place
        if tags.get("railway") in ("station", "halt", "tram_stop") or tags.get("public_transport") == "station":
            return "station"
        amenity = tags.get("amenity")
        if amenity in ("university", "hospital"):
            return amenity
        return None


def read_places(pbf: Path) -> list[list]:
    h = _PlaceHandler()
    fp = osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY).with_locations().with_filter(
        osmium.filter.TagFilter(*(("place", k) for k in PLACE_RANK),
                                ("railway", "station"), ("railway", "halt"), ("railway", "tram_stop"),
                                ("public_transport", "station"),
                                ("amenity", "university"), ("amenity", "hospital"))
    )
    for obj in fp:
        kind = h.classify(obj.tags)
        if kind is None:
            continue
        if obj.is_node():
            h.add(obj.tags, kind, obj.location.lon, obj.location.lat)
        elif obj.is_way():
            pts = [(nd.lon, nd.lat) for nd in obj.nodes if nd.location.valid()]
            if pts:
                h.add(obj.tags, kind, sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return dedupe(h.entries)


# How far apart two things of the same name and kind must be to be two things: a city mapped as
# a point and as its boundary can be several kilometres apart.
DEDUPE_DEG = {"city": 0.12, "town": 0.06, "village": 0.03}


def dedupe(entries: list[list]) -> list[list]:
    """Drop repeats of the same name+kind nearby (station mapped as node and area, a city as a
    point and a boundary). Points come before areas, so the point people put on the map is kept."""
    out = []
    kept: dict[tuple[str, str], list[list]] = defaultdict(list)
    for e in sorted(entries, key=lambda e: -e[4]):
        key = (normalise(e[0]), e[1])
        r = DEDUPE_DEG.get(e[1], 0.015)
        twin = next((k for k in kept[key] if abs(e[2] - k[2]) < r and abs(e[3] - k[3]) < r * 0.66), None)
        if twin is not None:
            # the repeat may carry the other names ("USC" on the campus outline, not its point)
            if len(e) > 5 and e[5]:
                names = [n for n in (twin[5].split("; ") if len(twin) > 5 and twin[5] else []) if n]
                names += [n for n in e[5].split("; ") if n and n not in names]
                if len(twin) > 5:
                    twin[5] = "; ".join(names)
                else:
                    twin.append("; ".join(names))
            continue
        kept[key].append(e)
        out.append(e)
    return out


def add_context(entries: list[list], max_km: float = 25.0, away: list[bool] | None = None, kinds=None) -> None:
    """Append a nearby city/town name for disambiguation ("Newport, near Cardiff").

    Places (villages, suburbs...) take the nearest *bigger* city/town. Stations, universities
    and hospitals take the nearest city/town; if that town's name is already in theirs
    ("Peterborough station") the context is left empty rather than naming a further town.

    ``away`` (a US region): for each entry, whether it is outside the home state. A town on the
    same side of the state line comes first: Times Square is near New York, not Weehawken.

    ``kinds``: the kinds of place named as the town beside a station, university or hospital
    (CONTEXT_KINDS unless a region gives its own: Hong Kong's suburbs). Places themselves always
    take a bigger city or town.
    """
    side = {id(e): a for e, a in zip(entries, away)} if away is not None else {}
    cell = 0.25

    def grid_of(ks) -> dict[tuple[int, int], list[list]]:
        g: dict[tuple[int, int], list[list]] = defaultdict(list)
        for t in entries:
            if t[1] in ks:
                g[(int(t[2] // cell), int(t[3] // cell))].append(t)
        return g

    place_grid = grid_of(CONTEXT_KINDS)
    other_grid = grid_of(frozenset(kinds)) if kinds else place_grid
    for e in entries:
        mine = side.get(id(e))
        is_place = e[1] in PLACE_RANK
        grid = place_grid if is_place else other_grid
        gx, gy = int(e[2] // cell), int(e[3] // cell)
        best, best_score = None, float("inf")
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for t in grid.get((gx + dx, gy + dy), ()):
                    if t is e or (is_place and t[4] <= e[4]):
                        continue
                    d = math.hypot((t[2] - e[2]) * 111 * math.cos(math.radians(e[3])), (t[3] - e[3]) * 111)
                    if d > max_km:
                        continue
                    # prefer bigger places a little: a city 10 km away beats a town 8 km away;
                    # and any town on its own side of the state line before one over it
                    score = d / (1 + math.log10(max(t[4], 10)) / 10)
                    if mine is not None and side.get(id(t), mine) != mine:
                        score += 1e6
                    if score < best_score:
                        best, best_score = t, score
        ctx = best[0] if best else ""
        if ctx and normalise(ctx) in normalise(e[0]):
            ctx = ""
        e.insert(5, ctx)


def _gazetteer_shards(entries: list[list], split: frozenset[str], stop: frozenset[str] = NAME_STOP) -> dict[str, list[list]]:
    shards: dict[str, list[list]] = defaultdict(list)
    for e in entries:
        for k in shard_keys(e[0], split, stop) | (shard_keys(e[6], split, stop) if len(e) > 6 else set()):
            shards[k].append(e)
    return shards


def _shard_json(items: list[list]) -> str:
    return json.dumps(sorted(items, key=lambda e: -e[4]), separators=(",", ":"), ensure_ascii=False)


def names_split(names_dir: Path) -> list[str]:
    """The two-letter keys a build split by three letters (the files ``cas.json``, ``ca_.json``)."""
    return sorted({p.stem[:2] for p in names_dir.glob("*.json") if len(p.stem) == 3}) if names_dir.is_dir() else []


#: the most a place-name shard may weigh after any split: past it, the lowest-ranked entries
#: (hamlets, lieux-dits) are left out of that shard only (they stay under their other words).
#: France's OSM has hundreds of thousands of named localities; ``hah validate`` allows 5 MB.
NAMES_SHARD_BYTES = 4_500_000


def _trimmed(items: list[list], max_bytes: int) -> tuple[str, int]:
    """A shard's JSON, best-ranked first, cut to ``max_bytes``; and how many entries were left out."""
    items = sorted(items, key=lambda e: -e[4])
    text = json.dumps(items, separators=(",", ":"), ensure_ascii=False)
    if len(text.encode()) <= max_bytes:
        return text, 0
    kept, size = [], 2
    for e in items:
        size += len(json.dumps(e, separators=(",", ":"), ensure_ascii=False).encode()) + 1
        if size > max_bytes:
            break
        kept.append(e)
    return json.dumps(kept, separators=(",", ":"), ensure_ascii=False), len(items) - len(kept)


def write_gazetteer(entries: list[list], out_dir: Path, max_bytes: int = NAMES_SHARD_BYTES, language: str | None = None) -> dict:
    """The place-name shards: a two-letter shard over NAMES_SPLIT_BYTES is split by three letters
    (the app reads ``geocode.namesSplit``), and any shard still over ``max_bytes`` keeps its
    best-ranked entries."""
    stop = NAME_STOP | LANGUAGE_NAME_STOP.get(language or "", frozenset())
    shards = _gazetteer_shards(entries, frozenset(), stop)
    split = frozenset(k for k, items in shards.items() if len(_shard_json(items).encode()) > NAMES_SPLIT_BYTES)
    if split:
        shards = _gazetteer_shards(entries, split, stop)
    names_dir = out_dir / "geocode" / "names"
    if names_dir.is_dir():
        shutil.rmtree(names_dir)  # a rebuild's split may differ: no stale two-letter shard left behind
    names_dir.mkdir(parents=True, exist_ok=True)
    trimmed: dict[str, int] = {}
    for k, items in shards.items():
        text, dropped = _trimmed(items, max_bytes)
        if dropped:
            trimmed[k] = dropped
        (names_dir / f"{k}.json").write_text(text)
    return {"names": len(entries), "shards": len(shards), **({"split": sorted(split)} if split else {}),
            **({"namesTrimmed": trimmed} if trimmed else {})}


def near_cell(lon: float, lat: float) -> str:
    return f"{math.floor(lon / NEAR_CELL_LON)}_{math.floor(lat / NEAR_CELL_LAT)}"


def write_near(entries: list[list], out_dir: Path) -> dict:
    """Places by map cell, for naming areas. Coordinates are rounded to ~10 m."""
    cells: dict[str, list[list]] = defaultdict(list)
    for e in entries:
        if e[1] in PLACE_RANK and e[1] not in MINOR_PLACES:
            cells[near_cell(e[2], e[3])].append([e[0], e[1], round(e[2], 4), round(e[3], 4), e[4]])
    near_dir = out_dir / "geocode" / "near"
    if near_dir.exists():
        for old in near_dir.glob("*.json"):
            old.unlink()
    near_dir.mkdir(parents=True, exist_ok=True)
    for k, items in cells.items():
        items.sort(key=lambda e: -e[4])
        (near_dir / f"{k}.json").write_text(json.dumps(items, separators=(",", ":"), ensure_ascii=False))
    return {"nearPlaces": sum(len(v) for v in cells.values()), "nearCells": len(cells)}


def pattern_key(code: str) -> str:
    """A postcode as the pattern scheme files it: letters and digits only, upper case ("K1A 0B1" -> "K1A0B1")."""
    return re.sub(r"[^A-Z0-9]", "", code.upper())


def build_pattern_postcodes(rows, out_dir: Path, *, shard: int, areas: tuple[int, ...] = (), scheme: str = "pattern") -> dict:
    """Postcodes for a country whose scheme is described in its manifest (``geocode.postcodeFormat``,
    see ``regions/country.py``), from ``rows`` of ``(code, lon, lat)``; a code given more than once
    (GeoNames lists one row per place sharing a code; an address register one per address) is at
    the middle of its rows. ``geocode/pc/<first `shard` characters>.json`` = ``{"K1A0B1": [lon,
    lat], ...}``; each prefix length in ``areas`` (Canada's three-character forward sortation area,
    an Eircode's routing key) is a key too, at the middle of its codes. ``scheme="uk"`` writes the
    UK layout instead (a shard per outward code), for Northern Ireland's BT postcodes."""
    sums: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0])
    for code, lon, lat in rows:
        key = pattern_key(code)
        if len(key) < max(shard, 1):
            continue
        s = sums[key]
        s[0] += lon
        s[1] += lat
        s[2] += 1
    shards: dict[str, dict[str, list[float]]] = defaultdict(dict)
    for key, (x, y, n) in sorted(sums.items()):
        name = postcode_key(key)[0] if scheme == "uk" else key[:shard]
        shards[name][key] = [round(x / n, 5), round(y / n, 5)]
    n_areas = 0
    if scheme != "uk":
        for name, entries in shards.items():
            grouped: dict[str, list[list[float]]] = defaultdict(list)
            for key, at in entries.items():
                for length in areas:
                    if len(key) > length >= shard:
                        grouped[key[:length]].append(at)
            for area, pts in grouped.items():
                if area not in entries:
                    entries[area] = [round(sum(p[0] for p in pts) / len(pts), 5), round(sum(p[1] for p in pts) / len(pts), 5)]
                    n_areas += 1
    pc_dir = out_dir / "geocode" / "pc"
    if pc_dir.exists():
        for old in pc_dir.glob("*.json"):
            old.unlink()
    pc_dir.mkdir(parents=True, exist_ok=True)
    for name, entries in shards.items():
        (pc_dir / f"{name}.json").write_text(json.dumps(dict(sorted(entries.items())), separators=(",", ":")))
    return {"postcodes": len(sums), "outwards": len(shards), **({"postcodeAreas": n_areas} if n_areas else {})}
