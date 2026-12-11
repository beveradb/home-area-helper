"""Static search index for named things and street addresses, sharded for the browser.

The gazetteer in ``geocode.py`` holds the few kinds of place people name a region by (towns,
stations, universities, hospitals). This module adds everything else OpenStreetMap names (shops,
offices, schools, parks, campus buildings, ...) and the addresses OSM maps, so the app can find
"Welsh Humanities Building" or "1620 College Street" without a geocoding service.

Layout (``<kind>`` is ``find`` for named things, ``addr`` for streets):

- ``geocode/<kind>/keys/<c>.json``: ``{"<key>": count, ...}`` for every key starting with the
  character ``c``. A count of ``-1`` means the key was split into longer keys because its shard
  was too big; words exactly as long as a split key live under ``<key>_``.
- ``geocode/<kind>/<key>.json``: the shard. Keys are word prefixes, at least three characters.
  ``find`` rows are ``[name, kind, lon, lat, rank, context]`` (the gazetteer's shape), plus the
  other names it goes by ("USC") as a seventh item when it has any, sorted by rank. ``addr`` rows are ``[street, context, [[number, lon, lat], ...]]``, one per street and
  town, filed under the street's distinctive words ("college" for "College Street").

The app reads the keys for each word typed, fetches the smallest shard, and matches every word
against the row (``app/src/geocode.ts``). Street words are expanded the same way on both sides
(``STREET_WORDS`` here, ``STREET_WORDS`` there): change both together.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

import osmium

from .admin import AdminAreas, write_admin
from .geocode import CONTEXT_KINDS, LANGUAGE_ALT_TAGS, PLACE_RANK, POI_RANK, _PlaceHandler, add_context, alt_names, normalise

# Abbreviations people type, and the full words OSM uses. Keep in step with app/src/geocode.ts.
STREET_WORDS = {
    "st": "street", "rd": "road", "ave": "avenue", "av": "avenue", "blvd": "boulevard", "dr": "drive",
    "ln": "lane", "ct": "court", "pl": "place", "hwy": "highway", "pkwy": "parkway", "cir": "circle",
    "ter": "terrace", "sq": "square", "cres": "crescent", "gdns": "gardens", "gr": "grove", "cl": "close",
    "mt": "mount", "trl": "trail", "xing": "crossing", "expy": "expressway", "fwy": "freeway",
    "n": "north", "s": "south", "e": "east", "w": "west",
    "ne": "northeast", "nw": "northwest", "se": "southeast", "sw": "southwest",
    "ft": "fort", "pt": "point", "mtn": "mountain",
}
# Words that say what kind of street it is, or which way: never the word a street is filed under
# when it has a better one.
# (A state's letters, "SC 34" or "NC 54", are too short to be filed under at all; the app adds
# the home state's from the manifest's geocode.state.)
GENERIC_STREET = {
    "street", "road", "avenue", "boulevard", "drive", "lane", "court", "place", "highway", "parkway",
    "circle", "terrace", "square", "crescent", "gardens", "grove", "close", "way", "trail", "crossing",
    "expressway", "freeway", "walk", "row", "hill", "park", "view", "mews", "rise", "green", "loop",
    "run", "path", "pike", "alley", "north", "south", "east", "west", "northeast", "northwest",
    "southeast", "southwest", "old", "new", "the", "upper", "lower", "great", "little", "us",
    "state", "route", "county", "of", "heol", "ffordd", "stryd", "lon", "rhodfa",
}
# Kinds of street that come first in a language ("rue de Rivoli", "calle Mayor", "via Roma"): never
# the word a street is filed under when it has another, in a region whose manifest names that
# language (``geocode.language``). Keep in step with LANGUAGES in app/src/geocode.ts.
LANGUAGE_GENERIC: dict[str, frozenset[str]] = {
    "fr": frozenset("rue avenue boulevard allee chemin impasse place quai cours route passage square voie sentier esplanade promenade faubourg residence lotissement clos ruelle chaussee venelle hameau cite dreve montee traverse domaine cour sente villa".split()),
    "be": frozenset("rue avenue boulevard allee chemin impasse place quai cours route passage square voie sentier esplanade promenade faubourg residence lotissement clos ruelle chaussee venelle hameau cite dreve montee traverse domaine cour sente villa steenweg".split()),
    "es": frozenset("calle avenida plaza paseo carrer camino carretera ronda travesia rambla via avinguda placa passeig rua kalea glorieta pasaje urbanizacion callejon calleja cuesta carril poligono travessera travessia cami passatge praza estrada etorbidea bidea errepidea lugar barrio aldea caserio poblado partida paraje sector diseminado diseminados"
                     # Mexico's (2026-12-09)
                     " privada cerrada boulevard bulevar calzada circuito andador prolongacion retorno periferico eje viaducto diagonal libramiento".split()),
    # German streets are mostly one word ("Hauptstrasse", filed under itself); these are the kinds
    # written apart ("Berliner Strasse", "Am Markt", "Platz der Republik"), never looked up by
    "de": frozenset("strasse str weg gasse allee platz ring damm ufer chaussee steig stieg pfad promenade".split()),
    # Switzerland: German streets mostly one word ("Bahnhofstrasse"), the French and Italian kinds
    # first ("Rue du Rhône", "Via Nassa"), and the German kinds written apart ("Untere Gasse")
    "ch": frozenset("strasse str weg gasse allee platz ring quai promenade "
                    "rue avenue boulevard chemin impasse place cours route passage ruelle sentier allee esplanade faubourg "
                    "via viale vicolo piazza strada corso salita contrada piazzetta "
                    "veia voa plazza streda".split()),
    # Austria: as German, with Vienna's kinds of street ("Linke Wienzeile", "Rossauer Lände")
    "at": frozenset("strasse str weg gasse allee platz ring zeile steig stiege kai lande gurtel promenade damm ufer pfad".split()),
    # Estonian: the kind after the name ("Kadaka tee", "Narva mnt", "Sõpruse pst"), as folded; never the
    # word a street is filed under. (OpenStreetMap leaves "tänav" off: "Pikk", not "Pikk tänav".)
    "et": frozenset("tee mnt maantee pst puiestee tn tanav poik plats valjak allee aiandusuhistu".split()),
    # Singapore: English, with Malay kinds of street first ("Jalan Bukit Merah", "Lorong 1 Toa Payoh")
    "sg": frozenset("jalan lorong lengkok persiaran taman".split()),
    "cs": frozenset("ulice trida namesti nabrezi".split()),
    # Polish: the kind of street first ("ul. Marszałkowska", "al. Jerozolimskie", "pl. Defilad"), as folded
    # ("pl" reads as "place"); "Rynek", "Szosa", "Droga", "Trakt" are part of a name ("Rynek Główny"),
    # and a street called "Rynek" alone is still filed under it (2026-12-10)
    "pl": frozenset("ulica ul aleja aleje al plac pl place osiedle os rondo skwer bulwar bulw wybrzeze wyb "
                    "rynek szosa droga trakt".split()),
    # Italian: the kind of street first ("Via Roma", "Lungotevere dei Mercanti"); Venice's calle, campo and
    # fondamenta; a hamlet written as the street ("Località Pian di Sco", "Frazione Bisous")
    "it": frozenset("via viale piazza corso vicolo largo piazzale strada lungomare contrada salita vico piazzetta stradone discesa lungotevere lungarno lungadige calle campo fondamenta borgo rione traversa circonvallazione galleria passeggiata rampa vicoletto localita frazione".split()),
    "pt": frozenset("rua avenida praca praceta travessa estrada largo alameda calcada calcadinha beco caminho rotunda azinhaga "
                    "escadinhas escadas ladeira viela rampa urbanizacao bairro impasse vereda quelha das dos"
                    # Brazil's (2026-12-10)
                    " rodovia servidao passagem acesso quadra conjunto setor condominio loteamento".split()),
}
# Portuguese street names as the register writes them and as OpenStreetMap does: "R FLORES" is
# "Rua das Flores", "R S PEDRO" "Rua de São Pedro", "AV DR MIGUEL BOMBARDA" "Avenida Doutor Miguel
# Bombarda". The register's names are spelled out by scripts/make_pt_addresses_csv.py but its
# articles are gone and some titles stay short: pieces of a street are grouped (``group_streets``)
# by their words without articles and titles, and with saints in one form, so that OSM's spelling is the one
# shown wherever OSM has the street.
#: articles, and the titles before a person's name ("Doutor", "Dr.", "Engenheiro"), which the register
#: and OpenStreetMap give or leave out independently ("R DR ANTÓNIO JOSÉ DE ALMEIDA" is OSM's "Rua
#: António José de Almeida"): not part of the key
PT_KEY_DROP = frozenset(
    "de da do das dos d dom dona e doutor doutora dr dra drive professor professora prof engenheiro eng general gen "
    "coronel cor capitao cap tenente ten comandante cmdt almirante alm conselheiro cons visconde visc marques mq duque dq "
    "padre pe frei fr infante inf senhor sr presidente pres brigadeiro brig major maj "
    # Brazil's titles (2026-12-10): CNEFE files them in a column of their own, OpenStreetMap writes them or not
    "marechal governador deputado vereador senador desembargador ministro sargento monsenhor cel".split())
PT_KEY_WORDS = {"sao": "s", "south": "s", "santo": "sto", "santa": "sta", "senhora": "sra", "nossa": "n", "nsa": "n",
                "avenue": "avenida"}
# Polish kinds of street in one form, so that a register's "al. Jerozolimskie" and OpenStreetMap's
# "Aleje Jerozolimskie" are one street, shown with OSM's name; "ul." ("ulica"), which OSM leaves off,
# dropped. The kind is kept: "Plac Wolności" and "Wolności" are often two streets side by side.
PL_KEY_WORDS = {"aleje": "aleja", "al": "aleja", "pl": "plac", "place": "plac", "os": "osiedle",
                "bulw": "bulwar", "wyb": "wybrzeze"}
PL_KEY_DROP = frozenset(("ulica", "ul"))


def street_group_key(street: str, language: str | None = None) -> str:
    """What pieces of one street share: its words with abbreviations spelled out ("Main St" and
    "Main Street" are one); for Portuguese, without articles or titles, and with saints in one form;
    for Polish, without "ul." and with its other kinds of street in one form."""
    words = street_words(street)
    if language == "pt":
        words = [PT_KEY_WORDS.get(w, w) for w in words if w not in PT_KEY_DROP]
    elif language == "pl":
        words = [PL_KEY_WORDS.get(w, w) for w in words if w not in PL_KEY_DROP]
    return " ".join(words)


STOP_WORDS = {"the", "of", "and", "at", "in", "on", "for", "a", "an", "de", "la", "le", "by", "les", "des", "du", "aux"}

# What a named thing is, from its tags, in the order checked. The value of the first key present
# (made readable: "fast_food" -> "Fast food") is the kind shown beside the name.
POI_KEYS = ["amenity", "shop", "office", "tourism", "leisure", "healthcare", "craft", "historic",
            "aeroway", "club", "sport", "man_made", "emergency", "natural", "boundary", "highway",
            "military", "building", "industrial", "landuse"]
# Keys where only some values name something people look for (everything else is skipped).
ONLY_VALUES = {
    "highway": {"services", "rest_area"},
    # housing estates and US subdivisions and apartment complexes, bases, factories, retail parks
    "landuse": {"residential", "military", "industrial", "retail", "commercial"},
    "industrial": {"factory", "brewery", "distillery", "port", "shipyard"},
}
# Kinds too small or too many to be worth finding by name.
SKIP_VALUES = {
    "amenity": {"bench", "waste_basket", "parking_space", "atm", "vending_machine", "bicycle_parking",
                "parking_entrance", "toilets", "drinking_water", "telephone", "post_box", "recycling",
                "shelter", "clock", "letter_box", "grit_bin", "hunting_stand", "waste_disposal",
                "charging_station", "fuel_pump", "bbq", "fountain", "loading_dock", "lounger",
                "picnic_table", "water_point", "trolley_bay", "smoking_area", "motorcycle_parking",
                "taxi", "parking", "bicycle_rental", "car_sharing", "post_box", "waste_transfer_station"},
    "man_made": {"pipeline", "pole", "manhole", "street_cabinet", "survey_point", "cutline", "embankment",
                 "utility_pole", "pumping_station", "dyke", "groyne", "breakwater", "petroleum_well"},
    "natural": {"tree", "tree_row", "scrub", "grassland", "heath", "wetland", "coastline", "cliff", "rock",
                "stone", "shrub", "sand", "bare_rock", "scree", "mud", "valley", "ridge", "arete"},
    "boundary": {"administrative", "census", "postal_code", "political", "statistical", "census_designated"},
    "building": {"house", "residential", "detached", "semidetached_house", "garage", "garages", "shed",
                 "terrace", "bungalow", "hut", "cabin", "farm_auxiliary", "barn", "roof", "static_caravan",
                 "carport", "greenhouse", "houseboat", "dormitory_room"},
    "historic": {"boundary_stone", "milestone", "memorial", "wayside_cross", "wayside_shrine", "tomb",
                 "grave"},
    "leisure": {"pitch", "picnic_table", "swimming_pool", "playground", "slipway", "firepit", "garden"},
    "tourism": {"information", "picnic_site", "viewpoint", "artwork"},
    "emergency": {"fire_hydrant", "defibrillator", "phone", "life_ring", "siren", "fire_extinguisher",
                  "assembly_point", "access_point"},
}
# Named things people more often look for, ahead of the shop round the corner.
KIND_RANK = {
    "university": 15_000, "college": 3_000, "school": 1_500, "hospital": 8_000, "clinic": 600,
    "townhall": 2_000, "courthouse": 1_500, "library": 1_200, "museum": 2_000, "stadium": 3_000,
    "airport": 20_000, "aerodrome": 5_000, "park": 800, "nature_reserve": 600, "national_park": 5_000,
    "protected_area": 500, "attraction": 1_500, "zoo": 2_000, "theme_park": 3_000, "theatre": 800,
    "cinema": 600, "arts_centre": 600, "place_of_worship": 300, "supermarket": 400, "mall": 1_500,
    "hotel": 300, "sports_centre": 400, "golf_course": 400, "police": 400, "fire_station": 300,
    "community_centre": 300, "kindergarten": 300, "doctors": 300, "dentist": 150, "pharmacy": 150,
    "bus_station": 2_000, "ferry_terminal": 2_000, "beach": 500, "peak": 300, "water": 300,
    "office": 100, "company": 100, "government": 400, "industrial": 100, "commercial": 80,
    "retail": 80, "yes": 60, "services": 2_000, "rest_area": 300, "military": 3_000, "base": 3_000,
    "airfield": 5_000, "barracks": 1_000, "residential": 300, "apartments": 300, "factory": 800,
    "port": 1_000, "shipyard": 500, "brewery": 300, "distillery": 300,
}
# Labels clearer than the tag's value.
VALUE_LABEL = {("landuse", "residential"): "Residential area", ("landuse", "military"): "Military base",
               ("landuse", "industrial"): "Industrial area", ("landuse", "retail"): "Retail park",
               ("landuse", "commercial"): "Business park", ("highway", "services"): "Services",
               ("highway", "rest_area"): "Rest area", ("military", "base"): "Military base",
               ("military", "airfield"): "Air base"}
# Known to Wikipedia or Wikidata: what people mean when a name is shared ("Big Ben", "Selfridges").
PROMINENT = 3_000
# The tags people know a kind of building by, when building= is all there is.
BUILDING_LABEL = {"yes": "Building", "university": "University building", "school": "School building",
                  "college": "College building", "hospital": "Hospital building", "church": "Church",
                  "commercial": "Commercial building", "office": "Office building", "retail": "Shop",
                  "industrial": "Industrial building", "public": "Public building", "civic": "Civic building",
                  "government": "Government building", "warehouse": "Warehouse", "hotel": "Hotel",
                  "stadium": "Stadium", "train_station": "Station", "transportation": "Transport building",
                  "apartments": "Apartments"}
SHARD_BYTES = 250_000


def street_words(text: str) -> list[str]:
    """Normalised words with street abbreviations spelled out ("N Main St" -> north main street)."""
    return [STREET_WORDS.get(w, w) for w in normalise(text).split()]


def key_words(name: str) -> list[str]:
    """The words a named thing is filed under: three characters or more, not "the" or "of"."""
    return sorted({w for w in street_words(name) if len(w) >= 3 and w not in STOP_WORDS})


def street_key_words(street: str, generic: frozenset[str] = frozenset()) -> list[str]:
    """The words a street is filed under: the distinctive ones, or all of them if it has none.
    ``generic``: the region's language's own kinds of street (LANGUAGE_GENERIC)."""
    words = [w for w in street_words(street) if len(w) >= 3 or w.isdigit()]
    core = [w for w in words if w not in GENERIC_STREET and w not in generic]
    return sorted(set(core or words))


def label_for(key: str, value: str) -> str:
    if (key, value) in VALUE_LABEL:
        return VALUE_LABEL[key, value]
    if key == "building":
        return BUILDING_LABEL.get(value, value.replace("_", " ").capitalize() + " building")
    if value == "yes":
        return {"shop": "Shop", "office": "Office", "amenity": "Place", "tourism": "Attraction",
                "leisure": "Leisure", "craft": "Workshop", "historic": "Historic site",
                "healthcare": "Health care"}.get(key, key.replace("_", " ").capitalize())
    return value.replace("_", " ").replace(";", ", ").capitalize()


def classify_poi(tags) -> tuple[str, int] | None:
    """(kind label, rank) for a named thing worth finding, or None."""
    for key in POI_KEYS:
        value = tags.get(key)
        if not value or value == "no":
            continue
        value = value.split(";")[0].strip()
        if value in SKIP_VALUES.get(key, ()) or (key in ONLY_VALUES and value not in ONLY_VALUES[key]):
            return None
        if key == "boundary" and value not in ("national_park", "protected_area"):
            return None
        # a campus's buildings come after the campus itself
        rank = KIND_RANK.get(value, 150) if key == "building" and value == "apartments" else 150 if key == "building" else KIND_RANK.get(value, 50)
        return label_for(key, value), rank + (PROMINENT if "wikidata" in tags or "wikipedia" in tags else 0)
    return None


def ring_area(pts: list[tuple[float, float]]) -> float:
    """A ring's area in square degrees (shoelace; only compared between one area's rings)."""
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))) / 2


def middle_of_largest(rings: list[list[tuple[float, float]]]) -> tuple[float, float] | None:
    """The mean of the nodes of an area's largest outer ring. The first ring can be an outlying
    piece: the University of Texas at Austin's first is a tract 4 km west of its campus."""
    rings = [r for r in rings if r]
    if not rings:
        return None
    pts = max(rings, key=ring_area)
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def centroid(obj) -> tuple[float, float] | None:
    """A point for a node, way or area: the node, or the mean of the largest outer ring's nodes."""
    if obj.is_node():
        return (obj.location.lon, obj.location.lat) if obj.location.valid() else None
    if obj.is_area():
        return middle_of_largest([[(n.lon, n.lat) for n in ring if n.location.valid()] for ring in obj.outer_rings()])
    pts = [(n.lon, n.lat) for n in obj.nodes if n.location.valid()]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None


class Collected:
    def __init__(self) -> None:
        self.places: list[list] = []  # the gazetteer's kinds (relations included)
        self.pois: list[list] = []  # [name, kind, lon, lat, rank, street, other names]
        self.addresses: list[tuple[str, str, str, str, float, float]] = []  # street, number, city, postcode, lon, lat
        self.ways: list[tuple[str, float, float]] = []  # named streets: name, and a point on them
        self.junctions: dict[int, list] = {}  # motorway junction node id: [number, name, lon, lat, motorway]


def prefilter(pbf: Path, work: Path) -> Path:
    """Only the objects with a name or a house number (and what they reference): a tenth of the
    extract, so the Python pass is quick. Cached beside the extract until it changes."""
    if not shutil.which("osmium"):
        return pbf  # osmium-tool isn't installed: the Python pass reads everything, slowly
    # named after the source's full path as well as its name: two extracts called the same in
    # different folders (HAH_OSM_PBF) never share a cache
    tag = hashlib.sha1(str(pbf.resolve()).encode()).hexdigest()[:8]
    # v2: motorway junctions and motorways kept too
    out = work / f"{pbf.stem}.{tag}.find2.osm.pbf"
    if out.exists() and out.stat().st_mtime >= pbf.stat().st_mtime:
        return out
    work.mkdir(parents=True, exist_ok=True)
    # written beside it and moved into place only once osmium has finished, so a run that dies
    # half-way never leaves a file the next build would trust
    tmp = out.with_name(out.name + ".partial.osm.pbf")
    try:
        subprocess.run(["osmium", "tags-filter", "-O", "-o", str(tmp), str(pbf), "nwr/name", "nwr/addr:housenumber",
                        "n/highway=motorway_junction", "w/highway=motorway"], check=True)
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)
    return out


def collect(pbf: Path, admin: AdminAreas | None = None, language: str | None = None) -> Collected:
    """One pass over the extract: places (for the gazetteer, now including multipolygons such as
    campuses), named things, addresses, motorway junctions and (into ``admin``) the boundaries
    of counties and districts. Closed ways arrive twice (as a way and as an area); only the area
    is used."""
    places = _PlaceHandler(LANGUAGE_ALT_TAGS.get(language or "", ()))
    c = Collected()
    fp = (osmium.FileProcessor(str(pbf), osmium.osm.NODE | osmium.osm.WAY | osmium.osm.RELATION)
          .with_areas().with_filter(osmium.filter.KeyFilter("name", "addr:housenumber", "highway")))
    for obj in fp:
        if obj.is_relation():
            continue  # its area (multipolygons) is what has a shape
        tags = obj.tags
        hw = tags.get("highway")
        if hw == "motorway_junction" and obj.is_node() and tags.get("ref") and obj.location.valid():
            c.junctions[obj.id] = [tags["ref"], tags.get("name", ""), round(obj.location.lon, 5), round(obj.location.lat, 5), ""]
            continue
        if hw == "motorway" and obj.is_way() and tags.get("ref"):
            # nodes come before ways in the file: the junctions on this motorway are known
            for n in obj.nodes:
                j = c.junctions.get(n.ref)
                if j is not None and not j[4]:
                    j[4] = tags["ref"].split(";")[0].strip()
            if "name" not in tags:
                continue
        if admin is not None and obj.is_area():
            level = admin.wants(tags)
            if level is not None:
                admin.add(obj, level)
                continue
        if obj.is_way() and obj.is_closed() and tags.get("area") != "no":
            continue  # the area made from it follows (area=no ways make none: they're read as ways)
        if "name" not in tags and "addr:housenumber" not in tags:
            continue
        at = None
        kind = places.classify(tags) if "name" in tags else None
        if kind:
            at = centroid(obj)
            if at:
                places.add(tags, kind, *at, area=not obj.is_node())
        elif "name" in tags:
            poi = classify_poi(tags)
            if poi:
                at = at or centroid(obj)
                if at:
                    name = tags["name"]
                    street = " ".join(x for x in (tags.get("addr:housenumber", ""), tags.get("addr:street", "")) if x) if "addr:street" in tags else ""
                    c.pois.append([name, poi[0], round(at[0], 5), round(at[1], 5), poi[1], street, alt_names(tags)])
        if tags.get("highway") in STREET_HIGHWAYS and "name" in tags:
            # a point on the street itself: its middle node (a way) or the middle of its outline
            pt = None
            if obj.is_way():
                nodes = [n for n in obj.nodes if n.location.valid()]
                if nodes:
                    mid = nodes[len(nodes) // 2]
                    pt = (mid.lon, mid.lat)
            else:
                pt = at or centroid(obj)
            if pt:
                c.ways.append((tags["name"].strip(), round(pt[0], 5), round(pt[1], 5)))
        number = tags.get("addr:housenumber")
        street = tags.get("addr:street") or tags.get("addr:place")
        if number and street:
            at = at or centroid(obj)
            if at:
                c.addresses.append((street.strip(), number.strip(), tags.get("addr:city", "").strip(),
                                    tags.get("addr:postcode", "").strip(), round(at[0], 5), round(at[1], 5)))
    c.places = places.entries
    return c


def _nearest_town(towns_grid, cell: float, lon: float, lat: float, max_km: float = 15.0, away: bool | None = None) -> str:
    """The nearest city or town within ``max_km``, else the nearest village: what people put
    after a street ("College Street, Columbia", not the neighbourhood). Given ``away`` (whether
    the point is outside the region's home state), a town on the same side of the state line
    comes first: Central Park is "New York", 8 km from its City Hall, not Guttenberg, New
    Jersey, 3 km over the Hudson."""
    gx, gy = int(lon // cell), int(lat // cell)
    best: dict[tuple[bool, bool], tuple[float, str]] = {}
    # enough cells either side to cover max_km (a degree of longitude shrinks towards the poles)
    span_x = math.ceil(max_km / (111 * max(math.cos(math.radians(lat)), 0.1) * cell))
    span_y = math.ceil(max_km / (111 * cell))
    for dx in range(-span_x, span_x + 1):
        for dy in range(-span_y, span_y + 1):
            for t in towns_grid.get((gx + dx, gy + dy), ()):
                d = math.hypot((t[2] - lon) * 111 * math.cos(math.radians(lat)), (t[3] - lat) * 111)
                big = t[1] in towns_grid.kinds
                same = away is None or towns_grid.away.get(id(t), away) == away
                if d < (max_km if big else max_km / 3) and d < best.get((same, big), (math.inf, ""))[0]:
                    best[(same, big)] = (d, t[0])
    return (best.get((True, True)) or best.get((True, False)) or best.get((False, True)) or best.get((False, False)) or (0, ""))[1]


class _Grid(dict):
    """Towns by grid cell, and (``away``, by the row's id) which side of the home state's line each is."""

    away: dict[int, bool] = {}
    kinds: frozenset[str] = frozenset(CONTEXT_KINDS)


def _towns_grid(places: list[list], cell: float = 0.25, away: list[bool] | None = None, kinds=None):
    """``kinds``: the places given as the town (``CONTEXT_KINDS``, or a region's own: Hong Kong's
    suburbs, where everything is in one city)."""
    grid = _Grid()
    grid.away = {}
    grid.kinds = frozenset(kinds or CONTEXT_KINDS)
    for i, t in enumerate(places):
        if t[1] in grid.kinds or t[1] == "village":
            grid.setdefault((int(t[2] // cell), int(t[3] // cell)), []).append(t)
            if away is not None:
                grid.away[id(t)] = away[i]
    return grid, cell


def finish_pois(pois: list[list], places: list[list], away: list[bool] | None = None, kinds=None) -> list[list]:
    """Drop repeats (the same name and kind within ~150 m) and add context: "1620 College Street,
    Columbia", or just the town. ``away``: for each place, then each poi, whether it is outside
    the home state (a US region), so a town over the state line isn't given first."""
    grid, cell = _towns_grid(places, away=away[: len(places)] if away is not None else None, kinds=kinds)
    poi_away = {id(e): a for e, a in zip(pois, away[len(places):])} if away is not None else {}
    seen: dict[tuple[str, str], list[tuple[float, float]]] = defaultdict(list)
    out = []
    for e in sorted(pois, key=lambda e: -e[4]):
        key = (normalise(e[0]), e[1])
        if any(abs(e[2] - lo) < 0.002 and abs(e[3] - la) < 0.0015 for lo, la in seen[key]):
            continue
        seen[key].append((e[2], e[3]))
        town = _nearest_town(grid, cell, e[2], e[3], away=poi_away.get(id(e)))
        ctx = ", ".join(x for x in (e[5], town) if x and normalise(x) not in normalise(e[0]))
        out.append([e[0], e[1], e[2], e[3], e[4], ctx, *([e[6]] if len(e) > 6 and e[6] else [])])
    return out


def _number_key(n: str) -> tuple[int, str]:
    m = re.match(r"\d+", n)
    return (int(m.group()) if m else 1 << 30, n)


NEAR_DEG = 0.012  # about 1 km: addresses on one street are never this far from the rest of it
# Roads people live on or give as an address (not motorways, paths or service roads)
STREET_HIGHWAYS = {"residential", "living_street", "unclassified", "tertiary", "secondary", "primary",
                   "trunk", "pedestrian", "road", "tertiary_link", "secondary_link", "primary_link"}


def _group_for(groups: list[dict], lon: float, lat: float) -> dict | None:
    for g in groups:
        w, so, e, n = g["box"]
        if w - NEAR_DEG <= lon <= e + NEAR_DEG and so - NEAR_DEG <= lat <= n + NEAR_DEG:
            return g
    return None


def _grow(g: dict, lon: float, lat: float) -> None:
    b = g["box"]
    g["box"] = [min(b[0], lon), min(b[1], lat), max(b[2], lon), max(b[3], lat)]


def group_streets(addresses, places: list[list], ranges=(), ways=(), points=(), language: str | None = None, kinds=None) -> list[list]:
    """One row per street: ``[street, context, [[number, lon, lat], ...], ranges?]``.

    A street is a name and a place: pieces of the same name (addresses, OSM's street lines, Census
    ranges) come together when they are within ``NEAR_DEG`` of each other, so two High Streets
    in London stay two and one long road is one. The context is the town most of its addresses
    give (else the nearest town) and the postcode or ZIP code most of them share.

    ``points`` are a public register's address points (``address_points.py``), in the shape of
    ``addresses``. They go first, so where both have a number the register's point is the one
    kept; OSM's spelling of the name still wins, and either beats the Census's abbreviations."""
    grid, cell = _towns_grid(places, kinds=kinds)
    streets: dict[str, list[dict]] = defaultdict(list)

    def new_group(name: str, lon: float, lat: float) -> dict:
        return {"name": name, "towns": defaultdict(int), "codes": defaultdict(int), "nums": {}, "box": [lon, lat, lon, lat],
                "ranges": [], "pt": None, "osm_name": False}

    tagged = [(p, False) for p in points] + [(a, True) for a in addresses]
    for (street, number, city, postcode, lon, lat), from_osm in tagged:
        groups = streets[street_group_key(street, language)]  # "Main St" and "Main Street" are one
        s = None
        for g in groups:
            w, so, e, n = g["box"]
            if not (w - NEAR_DEG <= lon <= e + NEAR_DEG and so - NEAR_DEG <= lat <= n + NEAR_DEG):
                continue
            have = g["nums"].get(number)
            # the same number elsewhere on "the same" street is another street of that name
            if have is None or (abs(have[1] - lon) < 0.003 and abs(have[2] - lat) < 0.002):
                s = g
                break
        if s is None:
            s = new_group(street, lon, lat)
            groups.append(s)
        if from_osm and not s["osm_name"]:
            s["name"], s["osm_name"] = street, True
        if city:
            s["towns"][city] += 1
        if postcode:
            s["codes"][postcode.upper()] += 1
        s["nums"].setdefault(number, [number, lon, lat])
        _grow(s, lon, lat)

    for name, lon, lat in ways:
        groups = streets[street_group_key(name, language)]
        g = _group_for(groups, lon, lat)
        if g is None:
            g = new_group(name, lon, lat)
            groups.append(g)
        if not g["osm_name"]:
            g["name"], g["osm_name"] = name, True  # OSM spells it out ("Joan Street", not "Joan St")
        if g["pt"] is None:
            g["pt"] = [lon, lat]
        _grow(g, lon, lat)

    for name, zip_code, frm, to, x1, y1, x2, y2 in ranges:
        lon, lat = (x1 + x2) / 2, (y1 + y2) / 2
        groups = streets[street_group_key(name, language)]
        g = _group_for(groups, lon, lat)
        if g is None:
            g = new_group(name, lon, lat)
            groups.append(g)
        g["ranges"].append([frm, to, x1, y1, x2, y2])
        if zip_code:
            g["codes"][zip_code] += 1
        _grow(g, min(x1, x2), min(y1, y2))
        _grow(g, max(x1, x2), max(y1, y2))

    rows = []
    for groups in streets.values():
        for s in _merge_near(groups):
            town = max(s["towns"].items(), key=lambda kv: kv[1])[0] if s["towns"] else _nearest_town(
                grid, cell, (s["box"][0] + s["box"][2]) / 2, (s["box"][1] + s["box"][3]) / 2)
            code = max(s["codes"].items(), key=lambda kv: kv[1])[0] if s["codes"] else ""
            ctx = ", ".join(x for x in (town, code) if x)
            nums = sorted(s["nums"].values(), key=lambda v: _number_key(v[0]))
            if not nums and s["pt"]:
                nums = [["", *s["pt"]]]  # no numbers: where the street is, under an empty number
            rngs = sorted(s["ranges"], key=lambda r: min(r[0], r[1]))
            rows.append([s["name"], ctx, nums, rngs] if rngs else [s["name"], ctx, nums])
    return rows


def _merge_near(groups: list[dict]) -> list[dict]:
    """Join pieces of one street that met only after both were started (a long road read from
    both ends), unless their house numbers clash (then they are two streets). A sweep from west
    to east, repeated until nothing joins: common names ("Main Street") have hundreds of pieces."""

    def near(a: dict, b: dict) -> bool:
        return not (b["box"][0] > a["box"][2] + NEAR_DEG or a["box"][0] > b["box"][2] + NEAR_DEG
                    or b["box"][1] > a["box"][3] + NEAR_DEG or a["box"][1] > b["box"][3] + NEAR_DEG)

    def clash(a: dict, b: dict) -> bool:
        small, big = (a, b) if len(a["nums"]) < len(b["nums"]) else (b, a)
        for n, v in small["nums"].items():
            w = big["nums"].get(n)
            if w is not None and not (abs(w[1] - v[1]) < 0.003 and abs(w[2] - v[2]) < 0.002):
                return True
        return False

    def join(a: dict, b: dict) -> None:
        for n, v in b["nums"].items():
            a["nums"].setdefault(n, v)
        for k in ("towns", "codes"):
            for t, c in b[k].items():
                a[k][t] += c
        a["ranges"] += b["ranges"]
        a["pt"] = a["pt"] or b["pt"]
        if b["osm_name"] and not a["osm_name"]:
            a["name"], a["osm_name"] = b["name"], True
        _grow(a, b["box"][0], b["box"][1])
        _grow(a, b["box"][2], b["box"][3])

    changed = True
    while changed and len(groups) > 1:
        changed = False
        groups.sort(key=lambda g: g["box"][0])
        out: list[dict] = []
        for g in groups:
            target = None
            # only pieces whose east edge reaches this one's west edge can touch it
            for a in reversed(out):
                if a["box"][2] + NEAR_DEG < g["box"][0]:
                    continue
                if near(a, g) and not clash(a, g):
                    target = a
                    break
            if target is None:
                out.append(g)
            else:
                join(target, g)
                changed = True
        groups = out
    return groups


#: A street word whose rows weigh more than this ("creek", in South Carolina with its 911 points)
#: keeps only the streets filed under no lighter word: the app fetches the lightest few of the
#: words typed, so "Bear Creek Road" is found under "bear". (``hah validate`` allows 3 MB.)
WORD_CAP = 2_000_000
#: A street word still heavier than this after ``WORD_CAP`` (France's "l'Église", "Jean", "Grande":
#: a street of that name in thousands of communes, filed under no other word) is split by town:
#: each of its rows is also filed under "<word>-<town word>" ("leglise-colmar"), which the app
#: looks up from the town typed after the street, and the word's own shard keeps its biggest
#: streets up to this size. (``hah validate`` allows 5 MB a shard.)
TOWN_SPLIT = 4_000_000


def town_words(row: list) -> list[str]:
    """The words of a street row's town (its context before the comma: "Paris 2e Arrondissement,
    75002" -> arrondissement, paris), for ``TOWN_SPLIT``."""
    return key_words(str(row[1]).split(",")[0]) if len(row) > 1 and row[1] else []


def write_sharded(rows: list[list], words_of, out_dir: Path, sort_key=None, limit: int = SHARD_BYTES, trim: bool = True,
                  cap: int | None = None, split_over: int | None = None, towns_of=None) -> dict:
    """File each row under every one of its words' keys (see the module docstring). Given ``cap``,
    a word heavier than that keeps only the rows with no lighter word. Given ``split_over`` and
    ``towns_of``, a word still heavier than ``split_over`` is split by town (``TOWN_SPLIT``)."""
    if out_dir.exists():
        for old in out_dir.rglob("*.json"):
            old.unlink()
    (out_dir / "keys").mkdir(parents=True, exist_ok=True)
    blobs = [len(json.dumps(r, separators=(",", ":"), ensure_ascii=False)) + 1 for r in rows]
    by_word: dict[str, set[int]] = defaultdict(set)
    row_words = [words_of(r) for r in rows]
    for i, ws in enumerate(row_words):
        for w in ws:
            by_word[w].add(i)
    dropped = 0
    if cap:
        weight = {w: sum(blobs[i] for i in ids) for w, ids in by_word.items()}
        for w, ids in by_word.items():
            if weight[w] > cap:
                # (a stop word such as "and" is filed but never looked up: not a lighter word)
                keep = {i for i in ids if not any(weight[x] <= cap for x in row_words[i] if x != w and x not in STOP_WORDS)}
                dropped += len(ids) - len(keep)
                by_word[w] = keep
    split_words: list[str] = []
    if split_over and towns_of:
        for w in [w for w in by_word if "-" not in w]:
            ids = by_word[w]
            if sum(blobs[i] for i in ids) <= split_over:
                continue
            split_words.append(w)
            for i in ids:
                for t in towns_of(rows[i]):
                    if t != w:
                        by_word[f"{w}-{t}"].add(i)
            # the word alone keeps its biggest streets (the most addresses first), up to the size
            order = sorted(ids, key=(lambda i: sort_key(rows[i])) if sort_key else None)
            kept, size = set(), 0
            for i in order:
                if size + blobs[i] > split_over:
                    break
                kept.add(i)
                size += blobs[i]
            by_word[w] = kept
    by_prefix: dict[str, list[str]] = defaultdict(list)
    for w in by_word:
        by_prefix[w[:3]].append(w)
    keys: dict[str, int] = {}
    shards = 0
    largest: list = ["", 0]

    def write(key: str, words: list[str]) -> None:
        nonlocal shards
        ids = sorted(set().union(*(by_word[w] for w in words)), key=(lambda i: sort_key(rows[i])) if sort_key else None)
        # a word too common to split further ("church", "creek"): keep the best-ranked rows only.
        # Streets are never trimmed (a missing street is worse than a big file): see `largest`.
        if trim:
            budget, kept = 4 * limit, []
            for i in ids:
                budget -= blobs[i]
                if budget < 0:
                    break
                kept.append(i)
            ids = kept
        size = sum(blobs[i] for i in ids)
        if size > largest[1]:
            largest[:] = [key, size]
        (out_dir / f"{key}.json").write_text(json.dumps([rows[i] for i in ids], separators=(",", ":"), ensure_ascii=False))
        keys[key] = len(ids)
        shards += 1

    def place(prefix: str, words: list[str]) -> None:
        size = sum(blobs[i] for i in set().union(*(by_word[w] for w in words)))
        longer = [w for w in words if len(w) > len(prefix)]
        if size <= limit or not longer:
            write(prefix, words)
            return
        keys[prefix] = -1
        exact = [w for w in words if len(w) == len(prefix)]
        if exact:
            write(prefix + "_", exact)
        groups: dict[str, list[str]] = defaultdict(list)
        for w in longer:
            groups[w[: len(prefix) + 1]].append(w)
        for p, ws in groups.items():
            place(p, ws)

    for p, ws in by_prefix.items():
        place(p, ws)
    by_char: dict[str, dict[str, int]] = defaultdict(dict)
    for k, n in keys.items():
        by_char[k[0]][k] = n
    for ch, ks in by_char.items():
        (out_dir / "keys" / f"{ch}.json").write_text(json.dumps(dict(sorted(ks.items())), separators=(",", ":")))
    return {"rows": len(rows), "shards": shards, "keys": len(keys), "largest": largest[0], "largestBytes": largest[1],
            "lighterWord": dropped, "splitByTown": sorted(split_words)}


def junction_rows(junctions: dict[int, list]) -> list[list]:
    """Motorway junctions as named things: "M62 J26" (GB), "I 26 Exit 101" (US), with the other
    ways people write them, and the junction's own name ("Chain Bar"), as other names. A
    junction is mapped once per carriageway: those within 3 km of each other become one, at their
    middle."""
    groups: dict[tuple[str, str], list[list]] = defaultdict(list)
    for number, name, lon, lat, road in junctions.values():
        if not road:
            continue
        for g in groups[(road, number)]:
            if abs(g[0][2] - lon) < 0.04 and abs(g[0][3] - lat) < 0.027:
                g.append([number, name, lon, lat, road])
                break
        else:
            groups[(road, number)].append([[number, name, lon, lat, road]])
    out = []
    for (road, number), gs in groups.items():
        for g in gs:
            lon = round(sum(j[2] for j in g) / len(g), 5)
            lat = round(sum(j[3] for j in g) / len(g), 5)
            name = next((j[1] for j in g if j[1]), "")
            compact = road.replace("(M)", "M").replace(" ", "") if "(M)" in road else road
            if re.match(r"(?:I|US|[A-Z]{2})[ -]\d", road):  # an interstate, US or state route
                label, also = f"{road} Exit {number}", [f"Exit {number} {road}"]
            else:
                label, also = f"{road} J{number}", [f"{compact} Junction {number}", f"J{number} {compact}"]
                if compact != road:
                    also.append(f"{compact} J{number}")
            if name:
                also.append(name)
            out.append([label, "Motorway junction", lon, lat, 2_000, "", "; ".join(also)])
    return out


def _row_point(row: list) -> tuple[float, float]:
    """Where a street row is, for finding its county: an address on it, else its middle block."""
    nums = row[2]
    if nums:
        n = nums[len(nums) // 2]
        return n[1], n[2]
    b = row[3][len(row[3]) // 2]
    return (b[2] + b[4]) / 2, (b[3] + b[5]) / 2


def keep_within(c: Collected, within) -> Collected:
    """Drop what lies outside a region's clip area (``within(lon, lat)``). The clipped extract
    still holds a few things beyond it: the outlines of boundaries that cross its edge, and the
    places those boundaries name as their centre (a neighbouring state's capital)."""
    c.places = [p for p in c.places if within(p[2], p[3])]
    c.pois = [p for p in c.pois if within(p[2], p[3])]
    c.addresses = [a for a in c.addresses if within(a[4], a[5])]
    c.ways = [w for w in c.ways if within(w[1], w[2])]
    c.junctions = {k: j for k, j in c.junctions.items() if within(j[2], j[3])}
    return c


def build_find(pbf: Path, out_dir: Path, work: Path, prefiltered: bool = False, ranges=(),
               admin: AdminAreas | None = None, points=(), within=None, language: str | None = None,
               named=(), context_kinds=None) -> tuple[list[list], dict]:
    """Collect from the extract and write ``find``, ``addr`` and (given ``admin``) ``admin.json``.
    Returns the places, with their context and admin areas, for the caller to write as the
    gazetteer, and stats.

    ``within(lon, lat)`` keeps only what is inside a region's clip area (``hah/area.py``).
    ``named``: more named things, as poi rows (``Collected.pois``), from a source other than OSM.
    ``context_kinds``: the kinds of place given as the town after a name (``CONTEXT_KINDS``: city
    and town; Hong Kong, one city, gives its suburbs).

    Rows gain their admin area's number (see admin.py) last: gazetteer and find rows at 7 (after
    the other names, "" when there are none), street rows at 4 (after the ranges, [] when none)."""
    c = collect(pbf if prefiltered else prefilter(pbf, work), admin, language)
    if within is not None:
        c = keep_within(c, within)
    from .geocode import dedupe

    places = dedupe(c.places)
    if admin is not None:
        # (a county that straddles the clip area's edge may have its point outside it)
        places += [p for p in admin.places(places) if within is None or within(p[2], p[3])]
    pois = c.pois + [list(r) for r in named] + junction_rows(c.junctions)
    away = None
    if admin is not None and admin.home is not None:
        # which side of the home state's line each place and poi is, for their "near" town
        ids, table = admin.assign([r[2] for r in places + pois], [r[3] for r in places + pois])
        away = [bool(table[i].get("away")) for i in ids]
    add_context(places, away=away[: len(places)] if away is not None else None, kinds=context_kinds)
    pois = finish_pois(pois, places, away, kinds=context_kinds)
    streets = group_streets(c.addresses, places, ranges=ranges, ways=c.ways, points=points, language=language, kinds=context_kinds)
    stats: dict = {}
    if admin is not None:
        rows = places + pois
        pts = [(r[2], r[3]) for r in rows] + [_row_point(r) for r in streets]
        ids, table = admin.assign([p[0] for p in pts], [p[1] for p in pts])
        for r, i in zip(rows, ids):
            del r[7:]
            r += [""] * (7 - len(r)) + [i]
        for r, i in zip(streets, ids[len(rows):]):
            r += [[]] * (4 - len(r)) + [i]
        stats = write_admin(table, out_dir)
    geo = out_dir / "geocode"
    # filed under its name's words and its street's distinctive ones (not the town's)
    find = write_sharded(pois, lambda r: key_words(r[0]) + (key_words(r[6]) if len(r) > 6 else []) + (street_key_words(r[5].split(",")[0]) if r[5] else []),
                         geo / "find", sort_key=lambda r: -r[4])
    generic = LANGUAGE_GENERIC.get(language or "", frozenset())
    addr = write_sharded(streets, lambda r: street_key_words(r[0], generic), geo / "addr",
                         sort_key=lambda r: -(len(r[2]) + (len(r[3]) if len(r) > 3 else 0)), trim=False, cap=WORD_CAP,
                         split_over=TOWN_SPLIT, towns_of=town_words)
    return places, {**stats, "junctions": sum(1 for j in c.junctions.values() if j[4]), "findRows": find["rows"], "findShards": find["shards"], "addrStreets": addr["rows"],
                    "addrShards": addr["shards"], "addresses": len(c.addresses), "addressPoints": len(points), "streetWays": len(c.ways),
                    "addressRanges": len(ranges), "namedRows": len(named), "addrLargestShard": f"{addr['largest']} ({addr['largestBytes'] // 1000} kB)",
                    "addrLeftToLighterWord": addr["lighterWord"], "addrSplitByTown": addr["splitByTown"],
                    "findLargestShard": f"{find['largest']} ({find['largestBytes'] // 1000} kB)"}


FIND_META = {"find": "geocode/find/{key}.json", "findKeys": "geocode/find/keys/{c}.json",
             "addr": "geocode/addr/{key}.json", "addrKeys": "geocode/addr/keys/{c}.json"}
