# Portugal (`pt`): data sources, researched 2026-12-08

Everything here was fetched in this session unless it says "unverified". Italy was done first and
in more depth; this is a shorter pass. Downloads were looked at under
`docs/research/2026-12-08-countries/pt/` and the big ones deleted.

Overall: **medium.** The statistics office has a keyless API with 2021 census rates and tax-return
income for every parish (freguesia), postcodes are open at street precision, and two portals answer
a plain fetch. The weak points: there is no open address register, the 2021 small-area file has no
education or employment, so the measure is per parish (large in Lisbon and Porto), and bus
timetables outside Lisbon, Porto, Braga and the Algarve are missing.

**Madeira and the Azores:** leave both out of `pt`. Every source below covers them (same census
files, same API, same portals), so Madeira could be a small region of its own later: it has two bus
feeds (Funchal's and the island-wide Rede SIGA). The Azores have no feed in the catalogue, are nine
islands over 600 km, and are in another time zone. Geofabrik's Portugal extract has no separate
island extracts: clip the mainland by the box.

## 1. Neighbourhood measure

No published small-area deprivation index was found (searches for an INE or academic index at
section or parish level found nothing downloadable). Ingredients:

### A. INE indicator API, per freguesia (recommended)

- Keyless JSON: data `https://www.ine.pt/ine/json_indicador/pindica.jsp?op=2&varcd=<code>&Dim1=S7A2021&lang=PT`,
  metadata `https://www.ine.pt/ine/json_indicador/pindicaMeta.jsp?varcd=<code>&lang=PT`. Each
  response lists every level: 3 NUTS1, 10 NUTS2, 26 NUTS3, 308 municipalities, **3,092 freguesias**
  (`geocod` six digits for census indicators, e.g. `110656` Arroios; nine characters with a NUTS
  prefix for the income ones, e.g. `1A0110656`: the last six are the same code).
- Fetched: `0012328` unemployment rate, Census 2021, by sex (600 kB with `Dim3=T`; a value for all
  3,092 freguesias, e.g. Arroios 8.03). `0012749` median declared gross income per taxpayer, yearly
  2018 to 2024 (591 kB): **only 787 freguesias have a value** (INE publishes freguesias with 2,000+
  taxpayers; the other 2,305 are "-"), all 308 municipalities do; 2024 range 8,909 to 26,925 euros,
  median 12,439.
- Metadata read (all with 3,092 freguesias): `0012323` share aged 15+ with no completed schooling;
  `0012366` residents 15+ by sex, age, work status and highest completed level (gives a degree share
  and an inactivity rate); `0011690` employment rate; `0012480` households in overcrowded dwellings;
  `0012712` median income per tax household; `0012757` income after tax. Also there, and to leave
  out: `0012329`/`0012330` people with difficulties (disability), anything by age, nationality or
  family type.
- Clean domains: income (where published, else the municipality's), unemployment, education,
  overcrowding. Rates and euros, not ranks: an own index (standardise, rank within Portugal,
  10 = least deprived).
- Licence: **CC BY 4.0** (INE's terms page `https://www.ine.pt/xportal/xmain?xpid=INE&xpgid=ine_cont_inst&INST=3585857`,
  and "cc-by" on each indicator's dados.gov.pt entry). Indicator codes can be found through
  `https://dados.gov.pt/api/1/datasets/?q=…` (the INE site has no search API).
- **Size:** 10.34 M people over 3,092 freguesias is about 3,300 each, but Lisbon's 24 and Porto's 7
  hold 20,000 to 70,000 each. Coarse exactly where most people will search.

### B. BGRI 2021 (census sections and subsections): boundaries, and housing only

- Page: `https://mapas.ine.pt/` (200; the old `/download/index2021.phtml` is 404).
- **Geopackages with the variables inside:** mainland `https://mapas.ine.pt/download/filesGPG/2021/BGRI21_CONT.zip`
  (246.8 MB), whole country `…/2021/portugal2021.zip` (258.6 MB), Madeira `…/BGRI21_MAD.zip` (10.6 MB),
  Azores `…/BGRI21_RAA.zip` (11.1 MB); also per NUTS2 (`…/nuts2/BGRI21_LISBOA.zip`, `NORTE`, `CENTRO`,
  `ALENTEJO`, `ALGARVE`), 23 NUTS3 (`…/nuts3/BGRI21_150.zip`) and 307 municipality files. HEAD
  returns nothing: use GET. Downloaded Madeira and the Algarve.
- One polygon layer of **subsections**. CRS **ETRS89 / Portugal TM06 (EPSG:3763)** on the mainland,
  PTRA08 / UTM 28N (EPSG:5016) for Madeira (the Azores will be EPSG:5014/5015: not checked).
- Ids: `BGRI2021` and `SUBSECCAO` (11 digits), `DT21`, `DTMN21` (municipality, 4), **`DTMNFR21`
  (freguesia, 6: joins to the API's `geocod`)**, `DTMNFRSEC21` (section, 9), `SECNUM21`, `SSNUM21`,
  `NUTS1/2/3`. Dissolving on `DTMNFR21` gives the 2021 freguesia boundaries that match the census
  indicators exactly; on `DTMNFRSEC21` gives sections.
- Sizes: the Algarve has 10,555 subsections, 644 sections, 67 freguesias for 467,343 people, so a
  **section is about 725 people** (neighbourhood-sized) and a subsection about 45 (a block). The
  national subsection table has about 224,000 rows (`https://mapas.ine.pt/2021FicheiroSintese/FS2021SubSeccaoTot.zip`,
  44.5 MB, one xlsx with totals rows mixed in; sections: `…/FS2021SeccaoTot.zip`, 13.4 MB, not opened).
- **32 variables only** (`https://mapas.ine.pt/C2021_FSINTESE_VARIAVEIS.csv`): buildings by type,
  storeys and period of construction, `N_EDIFICIOS_COM_NECESSIDADES_REPARACAO` (needing repair),
  dwellings (`N_ALOJAMENTOS_FAM_CLASS_RHABITUAL`, `…_VAGOS_OU_RESID_SECUNDARIA`), with parking, wheelchair
  access, `N_RHABITUAL_PROP_OCUP` (owner-occupied), `N_RHABITUAL_ARRENDADOS` (rented), households by
  size, families with children, individuals by sex and four age bands.
  **No education, employment or income** (the 2011 edition had them). National totals from the
  file: 10,343,066 people, 3,573,416 buildings, 5,981,482 dwellings.
- Possible finer layer inside a freguesia: share of buildings needing repair and share rented, per
  section. Weak proxies; age, sex, household and family columns are protected or irrelevant.
- Licence: the BGRI metadata (`https://mapas.ine.pt/metadados/bgri.html`) says "Acesso público sem
  restrições … Acesso e uso sem condições"; INE's general terms are CC BY 4.0.
- 1 km grid 2021 also offered (`https://mapas.ine.pt/index2021Grid.html`, not opened).

### C. Official parish boundaries (alternative to dissolving the BGRI)

DGT's CAOP: `https://geo2.dgterritorio.gov.pt/caop/CAOP_Continente_2025-gpkg.zip` (111.6 MB) and
`…/CAOP_Continente_2024_1-gpkg.zip` (111.6 MB), both answering. Later editions have the parishes
that were split again in 2025, which will not match the 2021 census codes: use the BGRI's for the
index. Licence not read (DGT publishes CAOP as open data: unverified).

## 2. Addresses

- **No open national address register.** CTT's is commercial; INE's building base (BGE) points
  were not found as a download (not checked beyond a search).
- **OSM:** 608,258 `addr:housenumber` objects (taginfo.geofabrik.de, today) against 3,573,416
  buildings in the census: about 17%. `addr:street` 646,425, `addr:postcode` 565,617.
- OpenAddresses and Overture were not checked for Portugal.
- The postcode file below is the practical substitute: a seven-digit code is one street or street
  segment (about 200,000 codes for 3.6 M buildings).

## 3. Postcodes

- Format `NNNN-NNN` ("1000-001"), written before the town: "Rua Augusta 100, 1100-053 Lisboa".
  The first four digits are an area, the last three a street or segment.
- **Eurostat GISCO postal code points 2020:** `https://gisco-services.ec.europa.eu/tercet/Various/PCODE_2020_PT_SH.zip`
  (50.1 MB; the "PT" in the name means points; all of Europe; shapefile, WGS84; columns `POSTCODE,
  CNTR_ID, NUTS3_2021, LAU_NAT …`). Read: **198,393 Portuguese codes, all seven digits, each with its
  own point** (1000-003, 1000-004, 1000-008 fall on different streets). Licence **CC BY-SA 4.0**,
  credit "© European Union - GISCO, 2024, postal code point dataset, Licence CC-BY-SA 4.0" (page
  `https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units/postal-codes`, read). Share-alike
  applies to what we derive. The page describes a 2024 edition; its URL was not found
  (`PCODE_2024_PT_SH.zip` returns an 855-byte error).
- **GeoNames** `https://download.geonames.org/export/zip/PT.zip` (1.1 MB): 206,942 rows, 197,772
  distinct seven-digit codes, including Madeira (4,371) and the Azores (4,613), **but only 15,158
  distinct points**: each code sits on its locality, not its street. CC BY 4.0. Good for the code
  list and town names, poor for position.
- `github.com/temospena/CP7`: 154,946 codes with coordinates (`CP7 Portugal/CP7_Portugal_nov2022.txt`,
  67 MB, GPL-3.0, built from CTT's list and other sources); its README now says to use the GISCO
  file instead. CTT's own download needs an account (not tried).
- Recommended: GISCO for points, GeoNames for the locality names.

## 4. Public transport (GTFS)

No national feed. The national access point `https://nap-portugal.imt-ip.pt/nap/home` is a
JavaScript app (200, 1 kB shell); whether its downloads need an account was not established.

Mobility Database: 54 Portuguese GTFS rows, **26 active**, none needing a key. Verified today:

| Feed | URL | Size |
|---|---|---|
| **CP, national rail** | `https://publico.cp.pt/gtfs/gtfs.zip` | 532 kB |
| Carris Metropolitana (all buses of the Lisbon area outside the city) | `https://api.carrismetropolitana.pt/gtfs` | 62.5 MB |
| Carris (Lisbon buses, trams) | `https://gateway.carris.pt/gateway/gtfs/api/v2.11/GTFS` | 47.7 MB (versioned path: will change) |
| Metro de Lisboa | `https://www.metrolisboa.pt/google_transit/googleTransit.zip` | 660 kB |
| Fertagus (rail over the bridge) | `https://www.fertagus.pt/GTFSTMLzip/Fertagus_GTFS.zip` | 88 kB |
| Metro Sul do Tejo | `https://mts.pt/imt/MTS-20240129.zip` | 246 kB |
| TCB Barreiro | `https://backend.tcbarreiro.pt/download-gtfs` | 1.2 MB |
| Transtejo Soflusa (ferries) | `https://api.transtejo.pt/files/GTFS.zip` | **no response today** |
| TML combined | `https://go.tmlmobilidade.pt/hub/api/v1/plans/gtfs` | **404 today** |
| **STCP (Porto buses)** | not active in the catalogue; on Porto's portal: `https://dadosabertos.cm-porto.pt/api/3/action/package_search?q=gtfs` lists "Horários, paragens e rotas da STCP" (CC0), latest resource `https://dadosabertos.cm-porto.pt/dataset/71490e40-9e19-11f1-84ed-6abdb6d5cf34/resource/94ad1662-e033-4ccf-b63c-8806f124c3dc/download/gtfs_feed.zip` (2026-11-16; the resource id changes with each upload: read it from the API) | not fetched |
| **Metro do Porto** | `https://www.metrodoporto.pt/metrodoporto/uploads/document/file/794/google_transit.zip` (linked from `https://www.metrodoporto.pt/pages/337`; the number changes: the catalogue's `/693/` is 404) | 379 kB |
| TUB Braga | `https://www.tub.pt/developer/gtfs/feed/tub.zip` | 1.8 MB |
| Algarve: Vamus (regional) and 7 town networks, Leiria (2), Tomar, Viana do Castelo, Cascais | Google Drive links in the catalogue (`https://drive.google.com/uc?export=download&id=…`) | not fetched |
| Funchal; Rede SIGA (Madeira) | `https://www.horariosdofunchal.pt/googletransit.zip`; `https://gtfs.tiim.pt/rede-siga/rede-siga-gtfs.zip` | 3.9 MB; 25.8 MB |
| FlixBus, Europe | `http://gtfs.gis.flix.tech/gtfs_generic_eu.zip` | 34.5 MB |

Missing: Rede Expressos and the regional bus networks of the north and centre (Coimbra, Aveiro,
Viseu, Guimarães…), and Porto's suburban buses (UNIR). Trains (CP) cover the country thinly.

## 5. Homes

1. **API:** none found open without approval (Idealista's API needs an application; not checked further).
2. **Scraping on demand** (one plain `curl` each, Safari user agent, from this Mac, not hf2):
   - **Imovirtual** (OLX group): **200.** `https://www.imovirtual.com/pt/resultados/arrendar/apartamento/lisboa/lisboa`
     returned 993 kB with `__NEXT_DATA__`: 3,381 rentals, 36 a page; each item has price, rooms, m²,
     images, street name and its parish path (`lisboa/lisboa/ajuda`), **but no coordinates in the
     list** (only `mapDetails.radius`). Its GraphQL endpoint `/api/query` (persisted queries; the page
     embeds one) takes `filterLocations: {byDomainId: […], byGeometry: …}`: **a geometry filter
     exists**; its shape was not probed. `robots.txt` disallows `/api/query` and `/*?*map=1`.
   - **Casa Sapo:** **200.** `https://casa.sapo.pt/alugar-apartamentos/lisboa/` (625 kB) carries
     JSON-LD per listing with `geo: {latitude, longitude}`. It has "Desenhar zona" (`?map=1`, 200):
     the drawn polygon is **POSTed as WKT** to `/pt-pt/realestate/getdrawareainfo`
     (`action=SAVESHAPE&shape=<WKT>` returns a `shapeid`, the count and the points; `action=GETGRP`
     for pins), read in its `map.bundle.min.js`. So a drawn-area search is fetchable, not linkable.
   - **Idealista.pt:** 403, DataDome. Stopped.
   - **Supercasa:** 403, Cloudflare "Just a moment...". Stopped.
   - **CustoJusto** (classifieds): 200 (945 kB, Next.js); not inspected.
3. **Drawn area in a URL:** none verified. Idealista's `?shape=<encoded polyline>`
   (`https://www.idealista.pt/areas/arrendar-casas/?shape=…`) is **unverified** (blocked). Casa Sapo
   keeps the shape server-side under an id. Imovirtual's map URL was not found.
4. **Rough links** (place slugs; fetched and working): `https://www.imovirtual.com/pt/resultados/arrendar/apartamento/<distrito>/<concelho>`
   (parish as a third segment, `comprar` for sale), `https://casa.sapo.pt/alugar-apartamentos/<concelho>/`.
   No latitude/longitude or box template was verified.

So: rung 2 with Casa Sapo (polygon by POST, coordinates in the results) and Imovirtual; rung 3
depends on a hand check of Idealista's `shape` in a normal browser.

## 6. OSM

- Geofabrik `https://download.geofabrik.de/europe/portugal-latest.osm.pbf`: **430 MB** (redirects to
  `portugal-261207.osm.pbf`); no sub-extracts; includes Madeira and the Azores.
  openstreetmap.fr: `https://download.openstreetmap.fr/extracts/europe/portugal-latest.osm.pbf`, 483 MB.
- `admin_level` (OSM wiki `Template:Admin_level`, read): 4 autonomous regions (Azores, Madeira),
  **6 distritos, 7 municípios (concelhos), 8 freguesias**. Nothing at 5, 9, 10. People write the
  town, or the concelho, after a place ("Carcavelos, Cascais"), sometimes the district: show level
  7; pass `(6, 7, 8)`. Many parishes are "União das freguesias de A e B" (long names).
- Speeds, km/h (wiki `Default_speed_limits`, raw table read): **urban 50, rural 90, motorroad
  (via reservada) 100, motorway 120** (minimum 50); 20 in a `zona de coexistência`. `maxspeed`
  values `PT:urban`, `PT:rural`, `PT:motorway`. Many motorways are tolled (`toll=yes`).
- Time zones: `Europe/Lisbon` (mainland; Madeira the same time under `Atlantic/Madeira`),
  `Atlantic/Azores` (an hour behind).
- Addresses: **number after the street**, then floor and side ("Rua de Santa Catarina 123, 2.º Esq."),
  postcode before the town.
- Street words (first): rua, avenida, praça, praceta, travessa, largo, estrada, calçada, alameda,
  beco, caminho, rotunda, azinhaga, escadinhas, escadas, campo, cais, parque, quinta, bairro, urbanização,
  lugar, vila, pátio, viela, ladeira, estrada nacional / municipal (EN, EM).
  Abbreviations: R., Av. / Avª, Pç. / Pça., Pct., Tv. / Trav., Lg. / Lgo., Est. / Estr., Cç. / Calç., Al.,
  Bc., Cam., Rot., Qta., Bº, Urb., Lt. (lote), nº, s/n (no number), r/c (ground floor), Esq., Dto., Fte.
  Particles to tolerate: de, do, da, dos, das. Saints: S., São, Sto., Sta. Dates ("Rua 25 de Abril",
  "Avenida 5 de Outubro"). Country names to drop: Portugal, PT.

## 7. Box and sanity places

- Mainland box `[-9.6, 36.9, -6.1, 42.2]` (Berlengas included). Madeira would be `[-17.3, 32.3, -16.2, 33.2]`,
  the Azores `[-31.4, 36.8, -24.9, 39.8]`. The mainland box takes in a strip of Spain (Galicia,
  Extremadura, Huelva: Vigo and Badajoz are commuter neighbours).
- Places: Lisboa (38.722, -9.139); Porto (41.150, -8.611); Universidade de Coimbra, Paço das Escolas
  (40.207, -8.426); Óbidos, a small town (39.361, -9.157); postcode 1000-003 (Lisbon, 38.7345, -9.1401 per GISCO).

## What was not found or not checked

- No published small-area index; no education, employment or income below the freguesia.
- No open address register (OpenAddresses and Overture not checked).
- The GISCO 2024 postcode file's URL; DGT's licence for CAOP.
- The national access point's catalogue; the Google Drive feeds; Rede Expressos.
- Imovirtual's `byGeometry` format and its map URL; Idealista's `shape` (blocked).
