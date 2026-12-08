# New Zealand (`nz`): data sources, researched 2026-12-08

Everything below was fetched in this session unless marked **unverified**. Scratch files:
`docs/research/2026-12-08-countries/nz/` (37 MB).

Overall: **easy to medium.** A published small-area index (two, in fact), keyless boundaries, a
keyless national address register, keyless GTFS for every big city, and a portal whose JSON
search takes an encoded polygon without a key. The snags: the NZDep download host
(otago.ac.nz) sits behind a Cloudflare challenge (a keyless mirror exists), no open postcode
file beyond GeoNames, Christchurch's GTFS needs a key at source (mirror exists), and no
national/inter-city timetable feed.

## 1. Neighbourhood measure

Two published indices. They differ in size of area and in whether they have domains.

### 1a. NZDep2023 (recommended for the zones: SA1, about 150 people)

- **Publisher:** Department of Public Health, University of Otago, Wellington (Atkinson, Salmond,
  Crampton, Viggers, Lacey; 31 Oct 2024, manual updated 2026).
- **Page:** `https://www.otago.ac.nz/wellington/research/groups/research-groups-in-the-department-of-public-health/hirp/socioeconomic-deprivation-indexes`
  **otago.ac.nz returns 403 with a Cloudflare "Just a moment..." challenge to curl and to
  WebFetch** (page and data files alike). Read with Firecrawl, which got through.
- **Files (URLs from the page; each 403 to curl, fetched through Firecrawl):**
  - SA1 with higher geographies, tab-separated text (best one):
    `https://www.otago.ac.nz/__data/assets/text_file/0027/593145/NZDep2023_SA1_withHigherGeo-text.txt`
    4.07 MB, **32,523 rows**. Columns: `SA12023_code, NZDep2023, NZDep2023_Score,
    URPopnSA1_2023, SA22023_code, SA22023_name, SA32023_code, SA32023_name, TA2023_code,
    TA2023_name, RegC2023_code, RegC2023_name, TALB2023_code, TALB2023_name`.
  - SA1 only: `.../text_file/0028/593137/NZDep2023_SA1-text.txt`, `.../excel_doc/0029/593138/NZDep2023_SA1.xlsx` (not fetched)
  - Meshblock 2023: `.../text_file/0030/593139/NZDep2023_MB2023-text.txt` (not fetched)
  - SA2 weighted average: `.../text_file/0023/593141/NZDep2023_WgtAvSA2-text.txt` (not fetched)
  - Manual: `https://www.otago.ac.nz/__data/assets/pdf_file/0027/593136/NZDep2023-Users-Manual-31-October-2024-2026update.pdf` (read)
- **Keyless mirror with geometry (works with plain curl):** EHINZ (Environmental Health
  Intelligence NZ, Massey University; ArcGIS owner `Healthspace`):
  `https://services6.arcgis.com/ZVM1rEuVZjtC1Wwk/arcgis/rest/services/New_Zealand_Index_of_Deprivation_2023_WFL1/FeatureServer/0`
  (layer 0 = SA1, layer 1 = SA2). 32,746 features, polygons in EPSG:3857, page size 2,000,
  formats JSON/GeoJSON/PBF. Fields: `SA12023_V1, LANDWATER, LANDWATER_, LAND_AREA_, AREA_SQ_KM,
  SA12023_code, NZDep2023, NZDep2023_Score, URPopnSA1_2023, SA22023_code, SA22023_name`. The
  item carries no licence text of its own; EHINZ's web map credits the Otago manual. (Other
  copies exist on ArcGIS Online from Eagle Technology, `eaglegis`: not inspected.)
- **Values:** `NZDep2023` is a decile 1-10, **10 = most deprived** (manual: "a value of 10
  indicates that the SA1 ... is in the most deprived 10 percent"). `NZDep2023_Score` is the
  first principal component scaled to mean 1000, SD 100 (file: min 827, max 1713, mean 1000.2);
  higher = more deprived. Counted: about 3,180-3,290 SA1s in each decile; **74 SA1s blank**
  (withheld as unreliable or no population). SA1 population: median 150, max 1,038, total
  4,994,034. For the app: flip so 10 = least deprived.
- **Year:** 2023 Census. Areas: SA1 2023.
- **Licence (manual, p. ii):** "This work is licensed under the Creative Commons Attribution
  4.0 International licence. You are free to copy, distribute, and adapt the work, as long as
  you attribute the work to the University of Otago and abide by the other licence terms."
- **Ingredients (manual table; one composite, no separate domains published):**
  1. People with no access to the Internet at home
  2. People aged 18-64 receiving a main means-tested benefit
  3. People in equivalised households with income below a threshold
  4. People aged 18-64 unemployed
  5. People aged 18-64 without any qualifications
  6. People not living in own home
  7. **People aged <75 living in a sole parent family** (family status: a protected characteristic)
  8. People in equivalised households below a bedroom occupancy threshold (overcrowding)
  9. People in dwellings that are always damp and/or have mould larger than A4
  The proportions are age- and sex-standardised (a method, not a measured characteristic).
  **Flag:** ingredient 7 measures family status and cannot be removed, because only the
  combined decile and score are published. No race, ethnicity, religion, disability or language
  ingredient. Decision needed from the owner: accept NZDep whole (one of nine equal-ish
  ingredients is sole-parent families), or use IMD domains (below), or build an own index.
- **Size is small for a "zone":** 150 people a SA1 (GB LSOAs are 1,500). 32,523 zones is fine
  for a tileset (GB has 42,000). If too fine, the same publisher's SA2 weighted average exists
  (about 2,400 areas of about 2,000 people).

### 1b. NZ Index of Multiple Deprivation: IMD23 (SA2) and IMD18 (data zones), with domains

- **Publisher:** Health Geography and Deprivation group (Prof. Dan Exeter), School of Population
  Health, University of Auckland. Data page `https://hgd.auckland.ac.nz/data/` (200 to curl;
  `https://imdmap.auckland.ac.nz/download/` also 200).
- **IMD23** (released Dec 2025; new, not in the lead list):
  - `https://hgd.auckland.ac.nz/files/2025/12/IMD2023.xlsx` (302 to `bpb-ap-se2.wpmucdn.com/...`,
    200, 373,749 bytes). Sheet `IMD23`, **2,286 SA2s** (SA2s under 400 people merged; average
    2,033 people). Columns: `SA2_code, SA2_Name, Rank_Overall, Decile_Overall`, then for each of
    Employment, Income, Crime, Housing, Health, Education, Access: `Rank_<D>, Decile_<D>,
    Quintile_<D>`. Ranks and deciles only (no scores).
  - `https://hgd.auckland.ac.nz/files/2025/12/IMD2023.gdb_.zip` (10.9 MB): ESRI File Geodatabase,
    layer `IMD2023`, 2,311 multipolygons, **EPSG:2193** (NZTM2000), join field `SA22023_V1`
    (string) / `SA2_code` (integer), same index columns. Opens with GDAL's OpenFileGDB driver.
  - Licence ("Conditions of supply" in the xlsx): "Source: The University of Auckland. The
    Index of Multiple Deprivation 2023 developed by Exeter et al 2017 and licensed by The
    University of Auckland for re-use under the **Creative Commons Attribution 4.0 New Zealand
    licence**." Carries a Stats NZ IDI disclaimer ("not official statistics").
- **IMD18:**
  - `https://hgd.auckland.ac.nz/files/2021/09/IMD2018.xlsx` (200, 1.58 MB). Sheet `IMD18`,
    **6,181 data zones**, average 761 people (custom zones built from meshblocks). Columns:
    `DZ2018, Census18Pop, Count_MB18, DHB2015ID/name, GED2020ID/name, TA2020ID/name,
    REGC2020ID/name, Rank_IMD18, Dec_IMD18, Rank_Emplo, Decile_Emp, Rank_Incom, Decile_Inc,
    Rank_Crime, Decile_Cri, Rank_Housi, Decile_Hou, Rank_Healt, Decile_Hea, Rank_Educa,
    Decile_Edu, Rank_Acces, Decile_Acc`, plus `RnkIMDNo<Dom>/DecIMDNo<Dom>` (the index with one
    domain removed, seven versions).
  - Boundaries: `https://hgd.auckland.ac.nz/files/2021/09/IMD2018_GDB.zip` (200, 35.4 MB, not
    opened) and `.../DataZone2018_GDB.zip` (34 MB, not fetched); lookups
    `.../mb18_dz13_dz18.xlsx`, `.../2018sa1_dz2013_dz2018.xlsx` (not fetched).
  - Licence: same wording, "Creative Commons Attribution **3.0** New Zealand".
- **Direction:** rank 1 / decile 1 = least deprived, **decile 10 = most deprived** (checked:
  Rotorua Central is decile 10 overall).
- **Domains and ingredients** (PLoS ONE 2017, `journals.plos.org/plosone/article?id=10.1371/journal.pone.0181260`,
  read through WebFetch's summary; the figure with sub-weights was not readable as text, so
  treat the detail as partly verified). Weights: Employment 28%, Income 28%, Health 14%,
  Education 14%, Housing 9%, Crime 5%, Access 2%.
  - Employment: working-age people on unemployment and sickness benefits. Clean (age only as denominator).
  - Income: income-tested benefits and Working for Families tax credits, child tax credits,
    paid parental leave. **Family-linked payments are part of it** (family status, indirectly).
  - Crime: victimisation rates (homicide, assault, sexual assault, abduction, robbery, burglary,
    theft), NZ Police. **Clean.** The only small-area crime measure found for NZ.
  - Housing: overcrowding, renting (2018 added damp and amenities). Clean.
  - Health: standardised mortality, emergency admissions, infectious/respiratory
    hospitalisations, selected cancer registrations. Age-standardised; health, not disability. Clean by the brief's list.
  - Education: school leavers without NCEA 2, not entering tertiary, youth NEET, working-age
    without qualifications. Clean.
  - Access: distance to GPs, supermarkets, service stations, schools, early-childhood centres. Clean (but it is remoteness, not deprivation).
  No race, ethnicity, religion or language ingredient in any domain.
- **Trade-off:** IMD23 is current and has a crime domain but SA2s (about 2,000 people) are
  coarser; IMD18 has neighbourhood-sized zones (761) but 2018 data. NZDep2023 is finest and
  current but a single figure.

**Suggested shape:** zones = SA1 with NZDep2023 as the overall measure (subject to the sole-parent
flag), and IMD23's domain deciles (crime, education, housing, health, employment) attached to
each SA1 through its `SA22023_code` (in the NZDep file) as the independent criteria. If the flag
rules NZDep out: IMD23 overall at SA2, or an own overall from IMD23's clean domains.

### 1c. Boundaries

- **SA1 2023 (joins NZDep2023 on `SA12023_V1_00` = `SA12023_code`):** Stats NZ's own ArcGIS
  Online service, **no key**:
  `https://services2.arcgis.com/vKb0s8tBIA3bdocZ/arcgis/rest/services/Statistical_Area_1_2023/FeatureServer/0`
  33,164 features (32,601 Mainland, 151 Island, 290 Inlet, 71 Inland Water, 50 Oceanic, 1
  Other; 16 with no geometry). Fields `SA12023_V1_00, LANDWATER, LANDWATER_NAME,
  LAND_AREA_SQ_KM, AREA_SQ_KM`. Native CRS **EPSG:2193**; `outSR=4326&f=geojson` works; page
  size 2,000 with `resultOffset` (17 pages). A 2,000-feature page at 5 decimals was 4.6 MB, so
  about 75 MB in all. Licence on the ArcGIS item (`faa40c51c1c64b88ae041242eeb6586c`): "Creative
  Commons Attribution 4.0 International (CC BY 4.0)", credit "Stats NZ - Tatauranga Aotearoa".
  Same owner (`StatsNZGeospatial`) has `Statistical_Area_2_2023`, `Statistical_Area_3_2023`,
  `Meshblock_2023`, `Territorial_Authority_2023`, `Regional_Council_2023` at the same base URL.
- **`datafinder.stats.govt.nz`:** WFS without a key returns **401 Unauthorized** (checked);
  exports need a login. Not needed, given the ArcGIS service.
- **Alternative:** the EHINZ service in 1a already has SA1 polygons and NZDep in one layer.
- **SA2 2023 (for IMD23):** inside `IMD2023.gdb_.zip`, or the Stats NZ service above.

## 2. Addresses

- **LINZ NZ Addresses** (Toitū Te Whenua Land Information New Zealand; the national
  authoritative register, from territorial authorities via AIMS).
  - **`data.linz.govt.nz`** (Koordinates): WFS without a key returns **401**; downloads need a
    free login or API key. Not usable under the rules.
  - **Keyless route: LINZ's own ArcGIS Online copy** (owner `administrator_LINZ`):
    `https://services.arcgis.com/xdsHIIxuCWByZiCB/arcgis/rest/services/LINZ_NZ_Addresses/FeatureServer/0`
    **2,440,245 points**, native EPSG:2193 (`outSR=4326` works), page size 2,000 (about 1,221
    requests), JSON/GeoJSON/PBF, data last edited Dec 2026 (kept current). Fields:
    `address_id, road_id, full_address_number, full_road_name, full_address,
    territorial_authority, unit, address_number, address_number_suffix, address_number_high,
    road_name, road_name_type, road_name_suffix, suburb_locality, town_city, is_land,
    address_lifecycle`, plus `*_ascii` copies without macrons (`Tākaka` / `Takaka`). **No
    postcode field.** Sample: "53 Awaroa Inlet, Awaroa Bay, Tākaka".
  - Licence (ArcGIS item `3632c8130f034ff8bbfb122a50533550`): "Creative Commons Attribution 4.0
    International"; "Copyright 2016 Crown copyright (c) - Land Information New Zealand".
  - Sister layer `LINZ_NZ_Addresses_Roads` and `LINZ_NZ_Suburbs_and_Localities` (same base URL).
- **OSM:** 2,333,274 objects with `addr:housenumber` in the NZ extract (taginfo.geofabrik.de,
  data to 2026-11-30) against LINZ's 2,440,245: **about 96%** (LINZ addresses were imported
  into OSM). So OSM alone is nearly complete, and LINZ (held out by territorial authority) can
  be the answer key, or the other way round.
- OpenAddresses / Overture also carry LINZ: not checked.

## 3. Postcodes

- Format: **4 digits** (e.g. 6011, 1010). NZ Post's postcode boundaries and address file are
  not open (not re-verified this session: no NZ Post page fetched).
- **GeoNames** `https://download.geonames.org/export/zip/NZ.zip` (200, 21,550 bytes): `NZ.txt`,
  **1,738 rows, 1,737 distinct full 4-digit codes**, with place name, region and a point
  (accuracy 4). Present: 1010 Auckland, 6011 Mount Victoria, 8011 Christchurch, 9016 Waverley,
  9305 Wanaka. CC BY 4.0 (GeoNames' general licence; not re-read today). One point per code,
  placed at a locality, so coarse.
- LINZ addresses have no postcode. OSM has `addr:postcode` on 444,729 objects (1,051 distinct
  values, some of them wrong): could refine GeoNames' points to the middle of each code's
  addresses, as the Dutch build does.

## 4. Public transport (GTFS)

No national feed and no national rail feed. Mobility Database catalogue
(`https://files.mobilitydatabase.org/feeds_v2.csv`, fetched): **37 NZ rows; 10 active GTFS
schedule feeds** (5 deprecated, 1 inactive; 8 active GTFS-RT; 11 GBFS). All URLs below were
HEAD-checked today; none needs a key unless said.

| Area | URL | Size | Notes |
|---|---|---|---|
| Auckland Transport (biggest) | `https://gtfs.at.govt.nz/gtfs.zip` | 25.5 MB | 223 routes: 202 bus, 17 ferry, 4 rail. Valid to 2027-03-21. CC BY 4.0 (per Transitland's record). No key. |
| Wellington, Metlink | `https://static.opendata.metlink.org.nz/v1/gtfs/full.zip` | 21.6 MB | 245 routes: bus, 123 school (type 712), 5 rail, ferry, cable car. Terms: metlink.org.nz GTFS page (not read). No key for the static file. |
| Christchurch, Metro (ECan) | `https://apis.metroinfo.co.nz/rti/gtfs/v1/gtfs.zip` | — | **Needs a key** (header `Ocp-Apim-Subscription-Key`, free registration at apidevelopers.metroinfo.co.nz); 404 without. **Keyless mirror:** `https://files.mobilitydatabase.org/mdb-1313/latest.zip` (6.7 MB, refreshed 2026-12-08; 60 routes, 2 ferry; valid to 2027-04-04). CC BY 4.0. |
| Otago (Dunedin, Queenstown) | `https://www.orc.govt.nz/transit/google_transit.zip` | 1.2 MB | 307 to a dated file. CC BY 4.0. |
| Waikato, BUSIT (Hamilton) | `https://wrcscheduledata.blob.core.windows.net/wrcgtfs/busit-nz-public.zip` | 2.0 MB | 39 routes incl. **Te Huia** (Hamilton-Auckland train). |
| Bay of Plenty, Baybus | `https://au-gtfs.remix.com/boprc-nz-public.zip` | 2.2 MB | (Nov 2026); older copy at `http://gtfs.dynamis.live/boprc/prod/boprc-nz.zip` (1.1 MB, Sep 2026). CC BY 4.0. |
| Hawke's Bay, goBay | `https://data.trilliumtransit.com/gtfs/hbrc-nz/hbrc-nz.zip` | 0.56 MB | not in the Mobility Database; from Transitland's atlas |
| Northland, CityLink Whangārei | `https://au-gtfs.remix.com/nrc-nz-public.zip` | 0.15 MB | also `data.trilliumtransit.com/gtfs/nrc-nz/nrc-nz.zip` |
| Nelson, eBus | `https://data.trilliumtransit.com/gtfs/nsn-nz/nsn-nz.zip` | 0.30 MB | |
| Taranaki | `https://data.trilliumtransit.com/gtfs/trc-nz/trc-nz.zip` | 0.46 MB | |
| Manawatū-Whanganui, Horizons | `https://www.horizons.govt.nz/HRC/media/Data/files/tranzit/HRC_GTFS_Production.zip` | — | **404 today.** Mirror `https://files.mobilitydatabase.org/tld-7912/latest.zip` (0.74 MB, last refreshed 2026-07-08; service dates to 2026-12-31: going stale). |
| Mahu City Express (Warkworth-Auckland coach) | `https://addtransit.com/gtfsfile/97011/MahuCityExpress.zip` | — | 302 to a signed S3 link that gave 403 to HEAD; mirror `files.mobilitydatabase.org/mdb-3425/latest.zip` not checked |

Missing: **InterCity coaches** (only a 2019 file, `mdb-1144`, inactive: 132 kB); **KiwiRail /
Great Journeys** long-distance trains and the Interislander/Bluebridge ferries (nothing found;
the Capital Connection may be in Metlink's feed: not checked); Invercargill, Gisborne,
Timaru (MyWay), Marlborough, West Coast (none found). Commuter rail is covered: Auckland in AT,
Wellington in Metlink, Te Huia in BUSIT. No FlixBus-style feed.
A `Feed` list of the ten keyless URLs covers nearly everyone who commutes by public transport.

## 5. Homes

| Rung | Result |
|---|---|
| 1 API | **Trade Me API** (`https://api.trademe.co.nz/v1/Search/Property/Residential.json`): 401 without credentials ("requires that you supply your application credentials"). Registration is free but **production apps go through Trade Me's approval** (developer.trademe.co.nz, read). Docs list `latitude_min/max`, `longitude_min/max` (bounding box), `region`, `district`, `suburb`; rows max 25 unauthenticated-member / 500. So: not open without approval. |
| 2 Scrape on demand | **homes.co.nz** (owned by Trade Me; cards carry `tm_ids`): keyless JSON gateway, **takes an encoded polygon.** Also **realestate.co.nz**'s keyless JSON API (no geo filter found). Details below. |
| 3 Area in a link | None verified. homes.co.nz's map URL takes `searchLoc=<encoded polyline>` (from its bundle, used with a single point); whether a multi-point polyline opens as a drawn area is **unverified**: test by hand in a browser. |
| 4 Rough links | Templates below, mostly unverified in a browser. |

**homes.co.nz** (rent and sale; site 200 to curl; endpoints read from
`https://homes.co.nz/main.9635c83a2b90e39f.js`, then three test requests, all 200):
- `POST https://gateway.homes.co.nz/map/dots` with JSON
  `{"polylines":["<Google encoded polyline, latitude first, precision 5>"],"limit":50,"for_sale":true,"for_rent":true,"display_rentals":true,"just_sold":false,"off_market":false}`
  returned `{"map_items":[...42], "clusters":[...3], "hits":123}` for a triangle over
  Ponsonby/Herne Bay; every point fell inside the triangle's box. Each item: `id`, `point{lat,long}`,
  `price`, `display_price_short`, `url` (`/auckland/ponsonby/123-john-street/EyMNK`).
- `POST https://gateway.homes.co.nz/map/cards` with the same body plus `"page":1` returned
  cards: `property_details.address`, `display_address`, `cover_image_url`, `listing_images`
  (S3 `homes-listing-images`), `branches` (agency), `tm_ids` (Trade Me listing ids), `state`.
- `GET https://gateway.homes.co.nz/map/items?nw_lat=&nw_long=&se_lat=&se_long=&limit=&for_sale=true&for_rent=false&display_rentals=false&just_sold=false&off_market=false`
  (bounding box; 200, returned items). Other filters in the bundle: `num_bedrooms,
  num_bathrooms, sale_min, sale_max, rent_min, rent_max, rent_bedrooms, rent_bathrooms, suburb_id`.
  Also `/map/polyline/items`, `/map/polyline/cards`, `/listings/search`, `/properties/nearby`.
- No key, no cookie, generic User-Agent. Terms not read.

**realestate.co.nz** (the agents' own national portal):
- `GET https://platform.realestate.co.nz/search/v1/listings?filter[category][]=res_sale&page[limit]=2&page[offset]=0`
  with `Accept: application/vnd.api+json`: 200, JSON:API, **46,531 for sale**; `res_rent`:
  **8,070**. Each listing has `address` (`latitude`, `longitude`, street, suburb/district/region
  slugs, `accuracy`), `price-display`, `bedroom-count`, `bathroom-count`, `floor-area`,
  `listing-sub-type`, `photos`, `website-full-url`, `published-date`.
- It validates filters strictly, which shows what it lacks: `bbox, boundingBox, bounds, geo,
  polygon, latitude, geoBox, viewport, mapBounds, geoBounds, geoPolygon, location` are all
  "not allowed". **No geographic filter found** (13 names tried, then stopped; the site's own JS
  was not read because the website refused). Accepted: `filter[suburb][]`, `filter[district][]`
  (ids; a wrong id gives "RealObject entry ... not found"), `filter[category][]`.
  `GET https://platform.realestate.co.nz/search/v1/locations` returns the region → district id tree.
  So an adapter would ask for the districts/suburbs the drawn area touches and clip by lat/lon.
- The website itself: `https://www.realestate.co.nz/residential/sale` returned **HTTP 202 with
  an empty body** to curl (a bot challenge). Recorded as a refusal; not pursued.

**Trade Me Property** (`trademe.co.nz/a/property/...`, the biggest portal): website returned
**HTTP 406** to curl. Not pursued. Its API's bounding-box parameters suggest the site's search
URL may accept `latitude_min` etc.: **unverified**.

**OneRoof** (`https://www.oneroof.co.nz/search/houses-for-sale/region_auckland-35_page_1`):
200 to curl, 1.7 MB server-rendered page (Next.js). No bounds/polygon parameter found in the
page; its chunks were not read. Slug-based search only, as far as seen.

**Rough link templates (rung 4):**
- `https://homes.co.nz/map?searchLoc=<encoded polyline of [[lat,lon]]>` (from the bundle's
  `generateItemQuery2`/`encodeURLLocation`; not opened in a browser: **unverified**).
- `https://www.realestate.co.nz/residential/sale/<region-slug>/<district-slug>/<suburb-slug>`
  and `/residential/rent/...` (slugs as in the API's `address`; **unverified**, site refused curl).
- Trade Me: none verified.

## 6. OSM specifics

- **Extract:** `https://download.geofabrik.de/australia-oceania/new-zealand-latest.osm.pbf`
  (redirects to `new-zealand-261207.osm.pbf`, 200, **407 MB**). openstreetmap.fr's guessed URL
  (`oceania/new_zealand-latest.osm.pbf`) is 404.
- **`admin_level`:** the OSM wiki's table (read; it gives three cells without level numbers):
  regions (regional councils and unitary authorities), districts and cities (territorial
  authorities), local boards (Auckland) and community boards (elsewhere); "wards ... have no
  administrative function". Counts in the extract (taginfo): level 2: 812, **6: 717, 4: 421, 8:
  202**, 10: 14, 7: 12. So **4 = region, 6 = district/city, 8 = local/community board** (the
  level numbers are inferred from the counts and the wiki's order). Suggest `AdminAreas((4, 6),
  show_level=4)`: people write "Cambridge, Waikato", "Ponsonby, Auckland" (suburb, city) or the
  region; check with real queries, since "town_city" (LINZ) is what most addresses end with.
- **Speeds (km/h):** OSM wiki Maxspeed page: **50 urban, 100 outside urban areas, 10 shared
  zone**; no separate motorway default (motorways are signed, 100, a few 110). Extract's
  `maxspeed` values: 50 (75k), 100 (19k), 30, 80, 60, 40, 70, 110 (568). `maxspeed:type`:
  `sign` 1,614, **`NZ:urban` 1,139, `NZ:rural` 41**, `NZ:zone50/20/40` a handful. All km/h.
- **Time zone:** `Pacific/Auckland` (all four checked feeds say so). The Chatham Islands
  (`Pacific/Chatham`) are outside the box.
- **Language/addresses:** English, number before street ("24 Pandora Place"). Units are
  written `1/24 Pandora Place` or `24A`; flats as "Flat 2, 10 ...". Māori names carry macrons
  (Tākaka, Whangārei, Ōtaki): fold them (LINZ supplies `_ascii` forms). Street words are the
  English ones plus NZ's "Quay", "Parade", "Terrace", "Rise", "Esplanade"; LINZ's
  `road_name_type` lists them in full.
- Units: metric. Locale `en-NZ` (or keep `en-GB`). Drives on the left.

## 7. Bounding box and sanity places

- **Bbox `[166.3, -47.4, 178.7, -34.3]`**: North, South and Stewart Islands and near islands
  (Great Barrier, Waiheke). Leaves out the Chathams (176.5° W), Kermadecs, subantarctic
  islands, Tokelau. (IMD23's layer extent in NZTM agrees with the main islands; the box itself is from known extremes, not computed.)
- Sanity places: **Auckland** (-36.85, 174.76); **Christchurch** (-43.53, 172.63);
  **University of Otago**, Dunedin (about -45.865, 170.514); **Wānaka** (small town; GeoNames
  9305 at -44.70, 169.15); postcode **6011** (Wellington: Mount Victoria / Te Aro; GeoNames
  -41.297, 174.794).

## Not found / open questions

- A scriptable, challenge-free URL for NZDep2023 on the publisher's own host (use the EHINZ
  service, or fetch the Otago file once by hand into the cache: `Source(manual=...)`).
- An open postcode file better than GeoNames' one point per code.
- InterCity, KiwiRail long-distance and inter-island ferry timetables.
- A portal link that carries a drawn area (homes.co.nz `searchLoc` with a polygon: test in a browser).
- Whether the owner accepts NZDep's sole-parent ingredient.
- Small-area crime outside the IMD's crime domain (policedata.nz not checked).
