"""France: metropolitan France with Corsica as one region (2026-12-08).

Sources and why: ``docs/DATA-SOURCES.md``; the data: ``docs/DATA.md`` "France". Decisions marked
(lead) were made by the lead session on 2026-12-08 for the owner to check.

- Neighbourhoods: the published French European Deprivation Index (F-EDI 2021) per IRIS, with a
  caution for its protected ingredients (Andrew's rule, 2026-12-08), and INSEE's income,
  education and employment beside it (``zones/fr.py``; Licence Ouverte 2.0). Boundaries: IGN
  and INSEE's Contours… IRIS 2024.
- Area (lead): the country plus 25 km, as a ring (``scripts/make_country_area.py FRA
  --home=-5.5,41,10,51.5``). Corsica is beyond the script's island margin, so the ring is the hull
  round the mainland and the island: it takes in the sea between them, and the edges of Spain,
  Italy, Switzerland, Germany and Belgium, where the French extract has no data.
- Roads, places, walkability: Geofabrik's France extract (metropolitan France with Corsica). No
  drive profile for France yet: the Dutch one stands in (50 in town and 80 outside match;
  French dual carriageways are 110 and motorways 130, against the Dutch 100).
- Addresses (lead): the Base Adresse Nationale (DINUM, IGN and ANCT, from the communes' own
  address files; Licence Ouverte 2.0), read as published: one gzipped, semicolon-separated file,
  WGS84 degrees. ``rep`` ("bis", "ter") is the number's suffix. Colmar (68066) and
  Florac-Trois-Rivières (48061) are held out for the search answer key.
- Postcodes: five digits before the town ("75011 Paris"), each at the middle of its addresses
  in the register (``ban_postcodes``: one streaming pass, kept as a small file).
- Timetables (lead): there is no national feed. ``fr_feeds`` reads the national access point's
  catalogue (transport.data.gouv.fr) and takes every current GTFS file: SNCF's national one
  (TGV, Intercités, TER), Île-de-France Mobilités, the regional aggregates, every other
  network's, and FlixBus and BlaBlaCar Bus as coaches.
- Homes: Bien'ici on the site's map (listings service, ``adapters/bienici.py``) and Bien'ici links
  that carry the drawn area (``bieniciUrl`` in ``engine/src/portals.ts``).
"""

from __future__ import annotations

import codecs
import csv
import datetime as dt
import gzip
import io
import json
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import Source, cache_dir, fetch
from ..transit import Feed
from ..zones import fr as zones_fr
from .country import OSM_ATTRIBUTION, PROTOMAPS_ATTRIBUTION, WALKABILITY_ATTRIBUTION, Country, PostcodeFormat, geofabrik

# The country plus 25 km, mainland and Corsica in one ring (23 corners; make_country_area.py FRA
# --home=-5.5,41,10,51.5). Its bounds, [-5.5, 41.11, 9.88, 51.34], are the region's box.
AREA = [
    [9.22, 41.11], [1.93, 42.1], [-0.66, 42.53], [-1.64, 42.83], [-2.1, 43.22], [-5.46, 48.35],
    [-5.5, 48.45], [-5.48, 48.55], [-5.32, 48.68], [-2.11, 49.95], [1.56, 51.17], [1.87, 51.25],
    [2.51, 51.34], [2.71, 51.31], [8.4, 49.18], [8.51, 49.1], [8.56, 49.01], [9.8, 43.02],
    [9.88, 42.45], [9.88, 42.07], [9.66, 41.49], [9.47, 41.2], [9.35, 41.14],
]
BBOX = [-5.5, 41.11, 9.88, 51.34]

# openstreetmap.fr's copy of the France extract (Geofabrik slowed to 50 kB/s on 2026-12-08, as it
# did for the Netherlands): the same data, cut on its own day
OSM_FR = Source(key="osm/france-latest.osm.pbf", url="https://download.openstreetmap.fr/extracts/europe/france-latest.osm.pbf",
                licence="ODbL 1.0", attribution="© OpenStreetMap contributors")

LICENCE_OUVERTE = "Licence Ouverte / Open Licence 2.0 (Etalab)"

# ---- addresses and postcodes ------------------------------------------------------------------

BAN = Source(
    key="fr/adresses-france.csv.gz",
    url="https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-france.csv.gz",
    licence=LICENCE_OUVERTE,
    attribution="Base Adresse Nationale (DINUM, IGN, ANCT et les communes)",
)


def _lenient_utf8(name: str) -> codecs.CodecInfo | None:
    """UTF-8 that puts U+FFFD where a byte is not UTF-8, as an encoding by name: the shared
    reader opens a register with ``AddressPoints.encoding`` and no error handling, and the file
    of 2026-12-08 has one broken byte in 26 million rows ("Chemin des Glay…res", Aisne)."""
    if name not in ("utf_8_lenient", "utf-8-lenient"):
        return None
    utf8 = codecs.lookup("utf-8-sig")

    class Decoder(utf8.incrementaldecoder):  # type: ignore[name-defined,misc]
        def __init__(self, errors: str = "strict") -> None:
            super().__init__("replace")

    return codecs.CodecInfo(name="utf-8-lenient", encode=utf8.encode, decode=lambda b, errors="strict": utf8.decode(b, "replace"),
                            incrementalencoder=utf8.incrementalencoder, incrementaldecoder=Decoder,
                            streamreader=utf8.streamreader, streamwriter=utf8.streamwriter)


codecs.register(_lenient_utf8)

#: communes kept out of the street index, for the search answer key: Colmar (a town of about
#: 67,000 in Alsace) and Florac-Trois-Rivières (a commune of about 2,100 in the Cévennes, Lozère)
HELD_OUT_COMMUNES = frozenset({"68066", "48061"})

ADDRESS_POINTS = AddressPoints(
    source=BAN,
    schema="csv",
    delimiter=";",
    encoding="utf-8-lenient",
    # names are written as the commune writes them ("Rue de l'Église"): no title-casing
    columns={"street": "nom_voie", "number": "numero", "letter": "rep", "city": "nom_commune", "postcode": "code_postal",
             "lon": "lon", "lat": "lat"},
    hold_out={"code_insee": HELD_OUT_COMMUNES},
)

_POSTCODE = re.compile(r"\d{5}")


def postcode_middles(lines, bbox: list[float]) -> dict[str, tuple[float, float, int]]:
    """``{postcode: (lon, lat, addresses)}`` from the register's rows (lists of cells, the header
    first): the mean position of each code's addresses inside ``bbox`` (so not the overseas
    départements'). Three numbers are kept per code, never the rows."""
    header = next(lines)
    try:
        i_code, i_lon, i_lat = header.index("code_postal"), header.index("lon"), header.index("lat")
    except ValueError as e:
        raise RuntimeError(f"not the Base Adresse Nationale's columns: {header[:8]}") from e
    w, s, e, n = bbox
    sums: dict[str, list[float]] = {}
    for row in lines:
        try:
            code, lon, lat = row[i_code], float(row[i_lon]), float(row[i_lat])
        except (IndexError, ValueError):
            continue
        if not _POSTCODE.fullmatch(code) or not (w <= lon <= e and s <= lat <= n):
            continue
        got = sums.get(code)
        if got is None:
            sums[code] = [lon, lat, 1]
        else:
            got[0] += lon
            got[1] += lat
            got[2] += 1
    return {code: (round(x / k, 5), round(y / k, 5), int(k)) for code, (x, y, k) in sums.items()}


def ban_postcodes() -> Path:
    """The postcodes' file (``code,lon,lat,addresses``), made by one streaming pass over the
    register (26 million rows, about two minutes) and kept beside it; made again when the
    register is newer."""
    register = fetch(BAN)
    dest = cache_dir() / "fr/ban-postcodes.csv"
    if dest.exists() and dest.stat().st_size > 0 and dest.stat().st_mtime >= register.stat().st_mtime:
        return dest
    with gzip.open(register, "rb") as f:
        rows = csv.reader(io.TextIOWrapper(f, encoding="utf-8-sig", errors="replace", newline=""), delimiter=";")
        middles = postcode_middles(rows, BBOX)
    tmp = dest.with_name(dest.name + ".partial")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["code", "lon", "lat", "addresses"])
        for code in sorted(middles):
            w.writerow([code, *middles[code]])
    tmp.replace(dest)
    return dest


def postcodes() -> Iterator[tuple[str, float, float]]:
    """Every postcode of the register, the held-out communes' too (postcodes are their own search)."""
    with open(ban_postcodes(), encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            yield r["code"], float(r["lon"]), float(r["lat"])


# ---- timetables -------------------------------------------------------------------------------

# The national access point's list of datasets (keyless). Each GTFS resource has a stable address
# that follows the publisher's latest file. Like every cached source: delete it to read it again.
CATALOGUE = Source(
    key="transit/fr/datasets.json",
    url="https://transport.data.gouv.fr/api/datasets",
    licence=LICENCE_OUVERTE,
    attribution="transport.data.gouv.fr (Point d'accès national aux données de transport)",
)
# Which région each intercommunality (EPCI) and département is in, to tell whether a network sits
# inside a regional aggregate (Etalab's API Découpage administratif; keyless).
EPCIS = Source(key="transit/fr/epcis.json", url="https://geo.api.gouv.fr/epcis?fields=code,codesRegions",
               licence=LICENCE_OUVERTE, attribution="API Découpage administratif (Etalab), from Insee's Code officiel géographique")
DEPARTEMENTS = Source(key="transit/fr/departements.json", url="https://geo.api.gouv.fr/departements?fields=code,codeRegion",
                      licence=LICENCE_OUVERTE, attribution="API Découpage administratif (Etalab), from Insee's Code officiel géographique")

#: the catalogue's licence ids, as its pages name them
LICENCES = {"lov2": LICENCE_OUVERTE, "fr-lo": "Licence Ouverte 1.0 (Etalab)", "odc-odbl": "ODbL 1.0",
            "mobility-licence": "Licence Mobilités (ODbL-style)", "notspecified": "not stated"}
#: Guadeloupe, Martinique, Guyane, La Réunion, Mayotte: not in this region
OVERSEAS_REGIONS = frozenset({"01", "02", "03", "04", "06", "overseas"})
ILE_DE_FRANCE = "11"
#: datasets with a part of their own: (our id for the feed, a coach operator)
NAMED = {
    "horaires-sncf": ("sncf", False),  # TGV, Intercités and TER in one file
    "reseau-urbain-et-interurbain-dile-de-france-mobilites": ("idfm", False),  # metro, RER, Transilien, trams, buses
    "flixbus-horaires-theoriques-du-reseau-europeen-1": ("flixbus", True),  # Europe-wide: the France-only file answers 403
    "blablacar-bus-horaires-theoriques-et-temps-reel-du-reseau-europeen": ("blablacar", True),
}
#: datasets left out by name, and why
LEFT_OUT = {"horaires-des-lignes-transilien-1": "SNCF's Transilien and RER trains are in Île-de-France Mobilités' feed"}
AGGREGATE_TAG = "agrégat_region"


def _key(name: str) -> str:
    """A network's name to compare by: no accents, case or punctuation."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", plain).strip()


def _same_network(a: str, b: str) -> bool:
    """"twisto" and "twisto caen la mer": one name's words are all in the other's."""
    wa, wb = set(a.split()), set(b.split())
    return bool(wa) and bool(wb) and (wa <= wb or wb <= wa)


def regions_of(dataset: dict, epci_regions: dict[str, set[str]], departement_region: dict[str, str]) -> set[str] | None:
    """The régions (INSEE codes) a dataset's covered area lies in; None for a national one or
    where the catalogue doesn't say."""
    out: set[str] = set()
    for area in dataset.get("covered_area") or []:
        kind, code = area.get("type"), str(area.get("insee") or "")
        if kind == "region":
            out.add(code)
        elif kind == "departement":
            out.add(departement_region.get(code, "?"))
        elif kind == "commune":
            # "2A004" is in Corse-du-Sud; "97105" in département 971; "98818" (Nouméa) in no région
            dep = code[:3] if code.startswith("97") else code[:2]
            out.add("overseas" if code.startswith("98") else departement_region.get(dep, "?"))
        elif kind == "epci":
            out |= epci_regions.get(code) or {"?"}
        else:
            return None
    return out or None


def plan_feeds(datasets: list[dict], today: dt.date, epci_regions: dict[str, set[str]],
               departement_region: dict[str, str]) -> tuple[list[Feed], list[dict]]:
    """The feeds worth reading from the catalogue, and what was left out with the reason.

    Taken: every GTFS resource of a public-transit dataset that the catalogue says is available
    and whose validity (its last service day, where the catalogue has read it) hasn't passed.
    Left out, in this order:

    - datasets wholly overseas (by the région of their covered area), GTFS-Flex files (transport
      on demand: no timetable), and the ones in ``LEFT_OUT``;
    - copies made by others (the catalogue's "community resources": a re-export by a journey
      planner), unless the publisher's own file is unusable (Lyon's own file needs an account
      and its catalogued copy expired in 2022; the re-export is current);
    - within a dataset: the same file listed twice, and a file whose networks are all in a bigger
      file of the same dataset (Aix-Marseille's "all networks" file and one per network);
    - **a network that is also inside a regional aggregate**: a dataset whose covered area lies
      in one région, when that région's aggregate (the datasets tagged ``agrégat_region``, and
      Île-de-France Mobilités for its région) names every one of its networks (compared without
      accents or punctuation; "Twisto" matches "Twisto (Caen la Mer)"). A network outside the
      aggregate's région is never matched, so "Keolis" in Bordeaux is not Grand Est's "Keolis";
    - a file whose networks are all, by the same names, in SNCF's national one (a région's
      own copy of its TER trains).

    What can't be told from the catalogue stays in: the aggregates carry some TER trains that
    SNCF's file has too, and a network with another name in its aggregate is read twice. That
    costs size, not correctness: a journey takes whichever copy it meets.
    """
    def gtfs(dataset: dict) -> list[dict]:
        return [r for r in dataset.get("resources") or [] if (r.get("format") or "").upper() == "GTFS"]

    def networks(resource: dict) -> frozenset[str]:
        return frozenset(k for k in (_key(n) for n in (resource.get("metadata") or {}).get("networks") or []) if k)

    def stale(resource: dict) -> bool:
        end = (resource.get("metadata") or {}).get("end_date")
        try:
            return bool(end) and dt.date.fromisoformat(end[:10]) < today
        except ValueError:
            return False

    skipped: list[dict] = []

    def skip(dataset: dict, resource: dict | None, why: str) -> None:
        skipped.append({"dataset": dataset.get("slug"), "resource": resource.get("id") if resource else None,
                        "title": (resource or dataset).get("title"), "why": why})

    # 1. the usable resources of each dataset
    picked: list[tuple[dict, dict, set[str] | None]] = []
    for d in datasets:
        if d.get("type") != "public-transit" or not gtfs(d):
            continue
        if d.get("slug") in LEFT_OUT:
            skip(d, None, LEFT_OUT[d["slug"]])
            continue
        where = regions_of(d, epci_regions, departement_region)
        if where and where <= OVERSEAS_REGIONS:
            skip(d, None, "overseas")
            continue
        own, copies = [], []
        for r in gtfs(d):
            flex = "flex" in f"{r.get('title') or ''} {d.get('slug') or ''}".lower()
            why = ("marked unavailable" if not r.get("is_available") else "GTFS-Flex (on demand)" if flex
                   else "validity has passed" if stale(r) else "")
            if why:
                skip(d, r, why)
            else:
                (copies if r.get("community_resource_publisher") else own).append(r)
        if own:
            for r in copies:
                skip(d, r, "a copy by someone else of the publisher's own file")
        chosen = own or copies
        # the same file twice, or a part of a bigger file of the same dataset
        chosen.sort(key=lambda r: str(r.get("updated") or ""), reverse=True)  # the newer of two twins
        chosen.sort(key=lambda r: -len(networks(r)))  # (stable) the file with the most networks first
        kept: list[dict] = []
        for r in chosen:
            nets = networks(r)
            twin = next((k for k in kept if (r.get("original_url") and r.get("original_url") == k.get("original_url"))
                         or (nets and nets <= networks(k))), None)
            if twin is not None:
                skip(d, r, f"its networks are in another file of the dataset ({twin.get('id')})")
            else:
                kept.append(r)
        picked += [(d, r, where) for r in kept]

    # 2. networks that are inside a regional aggregate, or SNCF's national file
    aggregates: dict[str, list[tuple[str, frozenset[str]]]] = {}
    national: frozenset[str] = frozenset()
    for d, r, where in picked:
        slug = d.get("slug")
        if slug == "horaires-sncf":
            national = networks(r)
        if (AGGREGATE_TAG in (d.get("tags") or []) or NAMED.get(slug, ("",))[0] == "idfm") and where and len(where) == 1:
            aggregates.setdefault(next(iter(where)), []).append((slug, networks(r)))
    feeds: list[Feed] = []
    seen: set[str] = set()
    for d, r, where in picked:
        slug, nets = d.get("slug"), networks(r)
        special = slug in NAMED or AGGREGATE_TAG in (d.get("tags") or [])
        if not special and nets:
            if nets <= national:
                skip(d, r, "its networks are in SNCF's national file")
                continue
            inside = None
            if where and len(where) == 1:
                for agg_slug, agg_nets in aggregates.get(next(iter(where)), []):
                    if all(any(_same_network(n, a) for a in agg_nets) for n in nets):
                        inside = agg_slug
                        break
            if inside:
                skip(d, r, f"inside the regional aggregate {inside}")
                continue
        fid, coach = NAMED.get(slug, (f"tdg-{r.get('id')}", False))
        if fid in seen:  # a named dataset with a second usable file
            fid = f"{fid}-{r.get('id')}"
        seen.add(fid)
        url = r.get("url") or r.get("original_url")
        if not url:
            skip(d, r, "no address")
            continue
        publisher = (d.get("publisher") or {}).get("name") or "transport.data.gouv.fr"
        title = (d.get("title") or "").strip()
        feeds.append(Feed(fid, Source(key=f"transit/fr/{fid}.zip", url=url,
                                      licence=LICENCES.get(d.get("licence") or "", d.get("licence") or "not stated"),
                                      attribution=f"{publisher}: {title}" if title else publisher), coach=coach))
    # the national railway first, then Paris, then the rest as the catalogue lists them
    order = {"sncf": 0, "idfm": 1}
    feeds.sort(key=lambda f: order.get(f.id, 2))
    return feeds, skipped


def feed_plan(today: dt.date | None = None) -> tuple[list[Feed], list[dict]]:
    """``plan_feeds`` on the cached catalogue and lookups."""
    datasets = json.loads(fetch(CATALOGUE).read_text(encoding="utf-8"))
    epci_regions = {e["code"]: set(e.get("codesRegions") or []) for e in json.loads(fetch(EPCIS).read_text(encoding="utf-8"))}
    departement_region = {d["code"]: d["codeRegion"] for d in json.loads(fetch(DEPARTEMENTS).read_text(encoding="utf-8"))}
    return plan_feeds(datasets, today or dt.date.today(), epci_regions, departement_region)


def fr_feeds() -> list[Feed]:
    """Every current GTFS feed of metropolitan France (see ``plan_feeds`` for what is left out)."""
    return feed_plan()[0]


# ---- homes ------------------------------------------------------------------------------------

# No box or radius links: Bien'ici's own link carries the drawn area (``portals``), checked in a
# headless browser on 2026-12-08 (a plain fetch gets only the single-page app's empty shell).
HOME_LINKS: list[dict] = []

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Deprivation: French European Deprivation Index (F-EDI) 2021, MapInMed and Anticipe (Inserm U1086), "
             "published by Santé publique France (Licence Ouverte 2.0); homearea.info ranks it into tenths",
     "url": "https://odisse.santepubliquefrance.fr/explore/dataset/french-european-deprivation-index-f-edi-2021-par-iris/"},
    {"text": "Income, education and employment: Insee, Filosofi 2021 200 m grid and 2022 census (Licence Ouverte 2.0). "
             "homearea.info ranks the neighbourhoods into tenths; Insee doesn't endorse this site.",
     "url": "https://www.insee.fr"},
    {"text": "Neighbourhood boundaries: IGN and Insee, Contours… IRIS 2024 (Licence Ouverte 2.0)",
     "url": "https://geoservices.ign.fr/contoursiris"},
    {"text": "Addresses and postcode points: Base Adresse Nationale (Licence Ouverte 2.0)", "url": "https://adresse.data.gouv.fr"},
    {"text": "Timetables: the networks' own files from transport.data.gouv.fr (Licence Ouverte 2.0 or ODbL), SNCF, "
             "Île-de-France Mobilités, FlixBus and BlaBlaCar Bus", "url": "https://transport.data.gouv.fr"},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="fr",
    name="France",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [2.5, 46.6], "zoom": 5.3},
    osm=[OSM_FR],
    # no French profile yet: the Dutch one is the closest (50 urban, 80 rural; France's 110 and 130 are above its 100)
    profile="fr",
    # 4: région; 6: département (written after a place: "Saint-Denis, Seine-Saint-Denis"); 8: commune.
    # In OSM the country is "France" at level 2 (relation 2202162, with the overseas territories) and
    # "France métropolitaine" at level 3 (relation 1403916). (lead) levels 4, 6, 8 and home "France":
    # as AdminAreas compares `home` with the names at the kept levels only, no place is marked at
    # home until level 2 or 3 is kept too (3 with home "France métropolitaine" lies wholly in the extract).
    # 3: metropolitan France (``home`` must be an area at a level that is read); 4: région;
    # 6: département, written after a place; 8: commune
    admin_levels=(3, 4, 6, 8),
    show_level=6,
    home="France métropolitaine",
    zones=zones_fr.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{5}", shard=2, position="before-town"),
    postcodes=postcodes,
    language="fr",
    country_names=("France", "FR"),
    address_points=ADDRESS_POINTS,
    feeds=fr_feeds,
    holidays="FR",
    timezone="Europe/Paris",
    mode_labels={"train": "Train, metro & tram"},
    # Bien'ici links carry the drawn area (engine/src/portals.ts bieniciUrl, checked 2026-12-08)
    portals=["bienici"],
    home_links=HOME_LINKS,
    # homes on the map: the listings service (listings/hah_listings/adapters/bienici.py)
    listings={"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "bienici"},
    # cut to France's own land, in two files by zoom: to z11 291 MB, z12 367 MB (dry runs,
    # 2026-12-08). z13 alone would be 642 MB: over the 500 MB a file may be.
    basemap_max_zoom=12,
    basemap_outline=("FRA", (-5.5, 41.0, 10.0, 51.5)),
    basemap_bands=(12,),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
