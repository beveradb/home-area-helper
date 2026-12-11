"""Brazil: the whole country as one region (2026-12-10), built in the cloud (``hah cloud``).

Sources and why: ``docs/DATA-SOURCES.md`` ("Brazil") and the research,
``docs/research/2026-12-08-countries/br.md``; what was built: ``docs/DATA.md`` "Brazil" and
``docs/research/2026-12-08-countries/br-impl.md``. Decisions marked (session) were made by the
session that added it, for the owner to check.

- One region for the whole country (Andrew: whole countries, as Canada), not the research's five
  IBGE regions. Mainland and coastal islands; Fernando de Noronha and Trindade are left out.
- Neighbourhoods: our own hardship index from IBGE's 2022 census per census sector, small sectors
  merged with their neighbours to at least 1,000 people (``zones/br.py``): no current small-area
  index is published (IVS, IDHM and the IBP are from the 2010 census).
- Area: the country plus 15 km, as a ring (``scripts/make_country_area.py BRA
  --home=-74.2,-34.0,-34.5,5.5 --km 15``); the map is cut to Brazil's own land.
- Roads, places, walkability: Geofabrik's Brazil extract (2.1 GB). Drive profile ``br`` (session,
  from the Código de Trânsito Brasileiro).
- Places are written with their state (OSM level 4: "Campinas, São Paulo"); municipalities (8) are
  read for search; the country at level 2 for ``home``.
- Addresses: IBGE's national address list of the 2022 census (CNEFE: every door the census
  visited, with its coordinates and CEP), made readable by ``scripts/make_br_addresses_csv.py``
  (run by the geocode step on the builder when the CSV isn't in the cache). Two municipalities are
  held out for the search answer key (``HELD_OUT``), chosen where OpenStreetMap numbers the doors
  too (``scripts/br_osm_address_coverage.py``).
- Addresses are written the Brazilian way: number after the street, the bairro after a hyphen, the
  town with its state, the CEP last ("Rua Augusta, 123 - Consolação, São Paulo - SP, 01305-000"):
  ``language="pt"`` with Brazil's forms (``app/src/geocode.ts``).
- Postcodes (CEP): eight digits written "01310-100", each at the middle of its CNEFE addresses
  (GeoNames has only one "-000" code per town); the first five digits also find the area.
- Homes: QuintoAndar on the map (its box search, keyless), ZAP Imóveis after it (through a Brazilian
  proxy); ZAP's and VivaReal's map views in box links (``HOME_LINKS``).
- Timetables (session): every keyless schedule feed found (``FEEDS``). Several clocks:
  ``timezone=None``, each feed on its own. **Read for Tuesday 2026-12-15** (``TRANSIT_DATE``):
  Belo Horizonte's and Curitiba's files end on 2026-12-31.
"""

from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

from ..address_points import AddressPoints
from ..sources import ManualDownloadRequired, Source, cache_dir
from ..transit import FEED_MAX_AGE_DAYS, Feed
from ..zones import br as zones_br
from .country import (
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    WALKABILITY_ATTRIBUTION,
    Country,
    PostcodeFormat,
    geofabrik,
    register_postcodes,
)

# Brazil plus 15 km (45 corners; make_country_area.py BRA --home=-74.2,-34.0,-34.5,5.5 --km 15).
# Its bounds are the region's box.
AREA = [
    [-74.72, -7.31], [-73.41, -4.58], [-70.55, -3.39], [-70.38, 2.23], [-67.35, 2.87], [-65.58, 1.72],
    [-64.73, 2.19], [-65.24, 4.87], [-63.14, 4.66], [-60.25, 6.01], [-58.84, 4.17], [-58.88, 2.09],
    [-56.13, 3.25], [-53.17, 3.07], [-52.05, 4.96], [-51.19, 5.1], [-48.83, 0.58], [-44.61, -0.59],
    [-43.85, -1.55], [-39.71, -2.16], [-35.17, -4.49], [-34.05, -7.16], [-34.68, -9.58], [-38.15, -13.67],
    [-38.42, -17.89], [-40.34, -22.39], [-41.68, -23.64], [-47.22, -25.43], [-48.15, -28.97], [-53.44, -34.48],
    [-54.35, -32.62], [-58.32, -30.44], [-54.48, -26.43], [-56.39, -22.99], [-58.65, -22.42], [-58.35, -18.26],
    [-59.19, -17.04], [-60.77, -16.7], [-61.21, -14.26], [-64.84, -13.05], [-66.18, -10.57], [-68.46, -11.83],
    [-70.99, -11.66], [-71.38, -10.73], [-73.78, -9.88],
]
BBOX = [-74.72, -34.48, -34.05, 6.01]

OSM_BR = geofabrik("south-america/brazil")

# ---- addresses and postcodes ---------------------------------------------------------------------
CNEFE_ADDRESSES = Source(
    key="br/cnefe-addresses.csv.gz",
    # made by scripts/make_br_addresses_csv.py from IBGE's 27 state files
    url="https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF/",
    licence="IBGE open data: free use, citing the source (\"Fonte: IBGE\")",
    attribution="Fonte: IBGE, Cadastro Nacional de Endereços para Fins Estatísticos (CNEFE), Censo 2022",
    manual="run scripts/make_br_addresses_csv.py (in pipeline/)",
)
#: municipalities (IBGE's seven-digit code, the CSV's ``mun``) kept out of the street index for the
#: search answer key: their addresses must then be found from OpenStreetMap alone, so they are
#: chosen where OSM numbers the doors too (Spain's lesson; ``scripts/br_osm_address_coverage.py``, run on the
#: builder 2026-12-10: OSM has 1.69 million numbered points in Brazil, 3% of CNEFE's doors): Cruz Alta, Rio
#: Grande do Sul (98.2% of 21,370 doors) and Mucuri, Bahia (97.3% of 14,231), in two regions of the country.
HELD_OUT = frozenset({"4306106", "2922003"})
ADDRESS_POINTS = AddressPoints(
    source=CNEFE_ADDRESSES,
    schema="csv",
    columns={"street": "street", "number": "number", "city": "city", "postcode": "postcode", "lon": "lon", "lat": "lat"},
    hold_out={"mun": HELD_OUT} if HELD_OUT else {},
)


def make_addresses() -> Path:
    """The address CSV, made on first use (the converter streams IBGE's 27 files: an hour or so)."""
    path = cache_dir() / CNEFE_ADDRESSES.key
    if not (path.exists() and path.stat().st_size > 0):
        if os.environ.get("HAH_NO_MAKE_ADDRESSES"):
            raise ManualDownloadRequired(f"{path} is missing: {CNEFE_ADDRESSES.manual}")
        pipeline = Path(__file__).resolve().parents[2]
        subprocess.run([sys.executable, "scripts/make_br_addresses_csv.py"], cwd=pipeline, check=True)
    return path


def postcodes() -> Iterator[tuple[str, float, float]]:
    """Every CEP at the middle of its CNEFE addresses (the held-out ones too: postcodes are their own search)."""
    if os.environ.get("HAH_NO_ADDRESS_POINTS"):
        return iter(())
    make_addresses()
    return register_postcodes(ADDRESS_POINTS, BBOX)


# ---- timetables ------------------------------------------------------------------------------------
MDB = "https://files.mobilitydatabase.org"


def _feed(fid: str, url: str, licence: str, attribution: str, *, refresh: bool = True, **kw) -> Feed:
    """A feed, downloaded again when its copy is old unless ``refresh`` is False (a file that won't change)."""
    return Feed(fid, Source(key=f"transit/br/{fid}.zip", url=url, licence=licence, attribution=attribution),
                max_age_days=FEED_MAX_AGE_DAYS if refresh else None, **kw)


#: (id, url, licence as stated, who publishes it, extra Feed arguments). Publishers' own URLs where they
#: answer keyless, else the Mobility Database's mirror of them.
FEEDS = [
    # São Paulo: SPTrans's buses, with the Metrô's and CPTM's lines (frequency-based; to 2027-07-01)
    ("sptrans", "https://www.sptrans.com.br/umbraco/Surface/PerfilDesenvolvedor/BaixarGTFS?memberName=sptrans",
     "SPTrans terms of use (open data)", "SPTrans (São Paulo; Metrô and CPTM lines included)", {}),
    # São Paulo state's intercity and metropolitan buses (ARTESP, with EMTU's lines: Grande São Paulo, Campinas,
    # Baixada Santista, Sorocaba…), the file of 2026-12-03 (to 2026-12-31; a new one every month or two on
    # ARTESP's CKAN, under a new resource id: change the URL)
    ("artesp", "https://dadosabertos.artesp.sp.gov.br/dataset/92e8bb31-df66-4700-ad9a-42a48f04fb7f/resource/"
     "061f18c6-e294-42ca-92ce-52d3030ee12d/download/artesp_gtfs.zip", "CC BY (ARTESP open data)",
     "ARTESP (São Paulo state; EMTU's metropolitan lines)", {}),
    # Rio de Janeiro: the city's buses and BRT (SMTR); the publisher's URL was 404 on 2026-12-08
    ("rio-smtr", f"{MDB}/mdb-3721/latest.zip", "not stated", "Secretaria Municipal de Transportes do Rio de Janeiro (SMTR)", {}),
    # Belo Horizonte: BHTRANS's buses and its supplementary lines (both end 2026-12-31)
    ("bhtrans", f"{MDB}/mdb-9/latest.zip", "CC BY 4.0 (PBH open data)", "BHTRANS / SUMOB (Belo Horizonte)", {}),
    ("bhtrans-suplementar", f"{MDB}/mdb-687/latest.zip", "CC BY 4.0 (PBH open data)",
     "BHTRANS / SUMOB (Belo Horizonte, supplementary lines)", {}),
    # Curitiba: URBS, converted by a volunteer (refreshed weekly)
    ("curitiba-urbs", "https://github.com/benaytms/urbs-gtfs/releases/download/latest/gtfs_curitiba.zip", "not stated",
     "URBS (Curitiba), converted by benaytms/urbs-gtfs", {}),
    # Recife: Grande Recife's buses, metro and VLT (the publisher's URL didn't answer)
    ("grande-recife", f"{MDB}/mdb-3704/latest.zip", "not stated", "Grande Recife Consórcio de Transporte", {}),
    # Fortaleza: METROFOR's metro and VLT lines; ETUFOR's buses from its file of December 2022 to March 2023, the
    # last with weekday trips (the current one, April to July 2026, holds only Saturday's and Sunday's: its
    # weekday service "U" has no trips)
    ("metrofor", "https://info.metrofor.ce.gov.br/gtfs_file", "not stated", "METROFOR (Fortaleza)", {}),
    ("etufor", f"{MDB}/mdb-1863/latest.zip", "not stated", "ETUFOR (Fortaleza; the 2022-23 timetable)",
     {"same_weekday": True, "refresh": False}),
    # Porto Alegre: EPTC's buses, a file of September to December 2025 (the latest; marked inactive)
    ("eptc", f"{MDB}/mdb-7/latest.zip", "not stated", "EPTC (Porto Alegre)", {"same_weekday": True, "refresh": False}),
    # Ceará's intercity buses (ARCE, to 2025-12-31)
    ("arce", f"{MDB}/mdb-2935/latest.zip", "not stated", "ARCE (Ceará intercity buses)", {"same_weekday": True, "refresh": False}),
]
#: left out (session): Natal's community feed (github.com/gustavo186/gtfs_onibus_natal, made from Moovit's data):
#: its trips run at a median 40.6 km/h as the crow flies (a tenth over 74), estimated, not timetabled; Salvador's only
#: files are an unofficial 2024 copy in a university's repository (no zip, no licence). No keyless feed found for
#: Brasília, Campinas' city buses, Goiânia, Manaus, Belém, Salvador, Rio's metro, trains (SuperVia), VLT or ferries.
LEFT_OUT = ("natal-community", "salvador-ufba")

#: the day the timetables are read for: Belo Horizonte's and Curitiba's files end on 2026-12-31,
#: and the step's own choice (a Tuesday clear of Christmas) is in January. ``HAH_TRANSIT_DATE`` wins.
TRANSIT_DATE = "2026-12-15"


def feeds() -> list[Feed]:
    return [_feed(fid, url, lic, who, **kw) for fid, url, lic, who, kw in FEEDS]


# ---- homes -----------------------------------------------------------------------------------------
# Homes (docs/DATA-SOURCES.md, "Brazil"). On the map: QuintoAndar's own box search (keyless, rent and sale,
# strongest in the big cities), then ZAP Imóveis' (Grupo OLX's API, through a Brazilian proxy) where QuintoAndar
# refuses (``listings/hah_listings/adapters/``). No Brazilian portal takes a drawn area in a link; ZAP's and
# VivaReal's search pages take a box (``viewport``: checked 2026-12-10 through the proxy, 30 of 30 inside).
ZAP = "https://www.zapimoveis.com.br/{channel}/?transacao={channel}&viewport={{east}},{{north}}%7C{{west}},{{south}}"
PORTALS: list[str] = []
HOME_LINKS = [
    {"name": "ZAP Imóveis: homes to rent", "url": ZAP.format(channel="aluguel"), "shape": "box"},
    {"name": "ZAP Imóveis: homes for sale", "url": ZAP.format(channel="venda"), "shape": "box"},
    {"name": "VivaReal: homes to rent", "url": "https://www.vivareal.com.br/aluguel/?transacao=aluguel&viewport={east},{north}%7C{west},{south}",
     "shape": "box"},
]
LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "quintoandar"}

ATTRIBUTION = [
    OSM_ATTRIBUTION,
    PROTOMAPS_ATTRIBUTION,
    {"text": "Economic hardship: homearea.info's own index from Fonte: IBGE, Censo Demográfico 2022 (sectors, income, "
             "literacy, homes)", "url": zones_br.IBGE_PAGE},
    {"text": "Addresses and postcodes: Fonte: IBGE, CNEFE, Censo 2022", "url": zones_br.IBGE_PAGE},
    {"text": "Timetables: SPTrans, ARTESP, SMTR Rio, BHTRANS, URBS, Grande Recife, METROFOR, ETUFOR, EPTC, ARCE, via their "
             "publishers and the Mobility Database", "url": "https://mobilitydatabase.org"},
    WALKABILITY_ATTRIBUTION,
]

COUNTRY = Country(
    id="br",
    name="Brazil",
    bbox=BBOX,
    area=AREA,
    default_view={"center": [-46.63, -23.55], "zoom": 4.2},
    osm=[OSM_BR],
    profile="br",
    # 2: the country (the home area); 4: states, written after a place; 8: municipalities
    admin_levels=(2, 4, 8),
    show_level=4,
    home="Brasil",
    zones=zones_br.build_zones,
    attribution=ATTRIBUTION,
    units="metric",
    locale="en-GB",
    postcode=PostcodeFormat(pattern=r"\d{2}\.?\d{3}(?:[-\s]?\d{3})?", shard=3, areas=(5,), position="end", label="CEP",
                            area_label="CEP area"),
    postcodes=postcodes,
    language="pt",
    country_names=("Brasil", "Brazil", "BR", "República Federativa do Brasil"),
    address_points=ADDRESS_POINTS,
    feeds=feeds,
    holidays="BR",
    timezone=None,
    mode_labels={"train": "Train & metro"},
    portals=PORTALS,
    home_links=HOME_LINKS,
    listings=LISTINGS,
    # the ring takes in strips of every neighbour: cut to Brazil's own land
    basemap_outline=("BRA", (-74.2, -34.0, -34.5, 5.5)),
    # Canada's: z0-11 in one file, z12 and z13 each in their own (split again by area where over 450 MB)
    basemap_bands=(12, 13),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, _build_geocode, build_basemap, _build_transit, build_manifest = COUNTRY.steps()


def build_geocode(out_dir: Path) -> dict:
    """The shared step, with the address CSV made first (once, into the cache)."""
    if not os.environ.get("HAH_NO_ADDRESS_POINTS"):
        make_addresses()
    return _build_geocode(out_dir)


def build_transit(out_dir: Path) -> dict | None:
    if not os.environ.get("HAH_TRANSIT_DATE") and dt.date.today() < dt.date(2026, 12, 31):
        os.environ["HAH_TRANSIT_DATE"] = TRANSIT_DATE
    return _build_transit(out_dir)
