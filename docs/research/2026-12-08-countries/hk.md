# Hong Kong (`hk`): data sources for a new region

Researched 2026-12-08 with curl and firecrawl only (no browser, no paid API). Every URL below was
fetched in this session unless marked **unverified**. Downloads are under
`docs/research/2026-12-08-countries/hk/` (160 MB after clean-up; the big
intermediates were deleted).

Overall: **medium**. The data is unusually good (a published small-area economic index, official
bulk addresses, a Geofabrik extract, a portal whose search takes a box). What makes it more than
"easy" is search without postcodes and in two languages, a public-transport feed that needs care
(the official one has no MTR and untimed stops), and merged index areas that need dissolving.

---

## 1. Neighbourhood measure

### 1a. Recommended: General Household Economic Status Index (GHESI) 2021, by Small Subunit Group

- **Publisher:** Health Bureau, HKSAR Government (ArcGIS Online account `GHESI_HK`, organisation
  `hhb.maps.arcgis.com`), built with the Census and Statistics Department (C&SD) and the Rating and
  Valuation Department from 2021 Population Census household records. Method paper: BMC Public
  Health 2024, `https://link.springer.com/article/10.1186/s12889-024-21067-7` (read).
- **Dashboard:** `https://experience.arcgis.com/experience/b4c7643feb9043eb94b3add386c4b71c`
  (item metadata read through the ArcGIS sharing API; the dashboard itself was not opened).
- **Downloads (public ArcGIS items, no login, all returned 200 with an xlsx):**
  - Small Subunit Group: `https://www.arcgis.com/sharing/rest/content/items/cf9b4d7fbb3c4aca930095105b9f9720/data` (279,328 bytes, `GHESI_(Small_Subunit_Group).xlsx`, sheet `SSUG`)
  - Large Subunit Group: `https://www.arcgis.com/sharing/rest/content/items/5326e500a4634903a3c89027db67a8ce/data` (469,155 bytes, sheet `LSUG`)
  - All levels in one workbook: `https://www.arcgis.com/sharing/rest/content/items/35355cf09f17429cb6adec2a1232de86/data` (1,297,327 bytes; sheets `Overall`, `DC`, `LTPUG`, `STPUG`, `LSUG`, `SSUG`)
  - Items last modified 2024-10-10 (epoch 1728529383000).
- **Areas:** 2,252 Small Subunit Groups (SSUG), median study population 1,293, minimum 400.
  Or 1,738 Large Subunit Groups (LSUG), median 1,965, minimum 409 study population. SSUG is the
  right size for the app (500 to 3,000 people).
- **Columns (two header rows, data from row 3; no machine names):** A area code (`11101S`),
  B area name (`111/01-02 and 111/37-38`), C to L share of study households in each territory-wide
  decile (1st = most well-off … 10th = least well-off), M **Mean GHESI decile** (1.0 to 9.8 in the
  SSUG sheet, median 4.5), N GHESI category (A "Strongly positive-skewed" … G "Strongly
  negative-skewed"), O study population, P study households, Q area in m². The LSUG sheet adds the
  distribution of each ingredient (income per member bands, live-in workers, owned outright,
  housing type, saleable area per member). Last row is `Overall`.
- **Direction and form:** a **higher mean decile means less well-off** (decile 10 = bottom 10%).
  It comes as a mean of household deciles plus the full decile distribution, not as a rank of
  areas: rank the mean into tenths ourselves and flip it (10 = best-off) as for other regions.
- **Ingredients (Table 1 of the paper, fetched):** (1) household income per household member,
  (2) number of live-in workers (domestic helpers, chauffeurs), (3) accommodation 100% owned,
  (4) type of housing (private / subsidised ownership / public rental / temporary), (5) subdivided
  unit, (6) saleable area per household member, (7) rateable value per saleable area. Weights by
  analytic hierarchy process (12 experts). **None measures a protected characteristic.**
  Education, occupation and employment were deliberately left out. Foreign domestic helpers and
  people in non-domestic households (about 0.49 million) are excluded from the study population.
  It is one composite: there are no separate domains to switch off, and none needs to be.
- **Licence:** none stated on the ArcGIS items (`licenseInfo` is null). The dashboard carries a
  general disclaimer only. The paper is CC BY-NC-ND 4.0 and says "the aggregate data for
  geographical units at different levels … are available for online public access via an
  interactive map dashboard". So: publicly reachable, no explicit reuse terms. Record as "no
  licence stated; Health Bureau, HKSAR"; usable under the standing decision, credit the Health
  Bureau and the paper.
- **Join to boundaries (checked):** 2,180 of the 2,252 SSUG codes match C&SD's `ssbg` codes
  directly. The other **72 are merged areas** with an `(A)` suffix and a name listing their parts,
  e.g. `11324S(A)` = `[113/24] & [113/25]`; they cover 162 C&SD SSUGs (41 share the base code, 121
  do not appear at all). The build has to parse those names and dissolve the parts. At LSUG level
  1,735 of 1,738 match directly and only 3 are merged (`26003L(A)`, `32802L(A)`, `42343L(A)`):
  LSUG is the low-effort fallback (1,746 polygons).

### 1b. Fallback or supplement: C&SD 2021 Population Census small-area tables (own index)

- **Publisher:** Census and Statistics Department. Catalogue pages on data.gov.hk
  (`hk-censtatd-census_geo-2021-population-census-by-{ssg,lsg,stpu,ltpu,dcca,dcd,mhe,hmabg}`).
- **Which geography has income and education:**

  | Geography | Areas | Income + education? | Download (verified 200) | Size |
  |---|---|---|---|---|
  | Small Subunit Group (min 400 people) | 2,342 | **No**: population, households, occupied quarters only (`t_pop`, `dh`, `oq`) | `https://www.census2021.gov.hk/doc/SSUG_21C.zip` | 36 kB (Big5 CSV) |
  | **Large Subunit Group** (min 1,000) | **1,746** | **Yes**, 100 columns | `https://www.census2021.gov.hk/doc/LSUG_21C.zip` | 298 kB (UTF-8 CSV, 719 kB) |
  | Building Group (min 1,000; residential buildings grouped by type and age, with Centamap) | 3,286 (+36 "other" records) | Yes, 109 columns incl. income quartiles | `https://www.census2021.gov.hk/doc/HMA_BG_21C.zip` | 1.1 MB |
  | Small TPU Group | 211 | yes | `https://www.census2021.gov.hk/doc/STPUG_21C.zip` | 96 kB |
  | District Council Constituency Area | 452 | yes | `https://www.census2021.gov.hk/doc/DCCA_21C.zip` | 198 kB |
  | Major housing estates | 540 | yes (CSDI only, not downloaded) | CSDI `censtatd_rcd_1695182015782_79001` | n/a |

  The smallest polygon geography with income and education is the **Large Subunit Group**: 1,746
  areas, total 7,411,945 people, median 2,161, minimum 1,000, maximum 39,767; 395 areas over
  5,000, 187 over 10,000, 34 over 20,000 (single large estates). **Building Groups are finer
  (median 2,021) but are published as points, not polygons** (CSDI layer `BG_21C` is
  `esriGeometryPoint`, 3,322 features; only Housing Market Areas, 173, are polygons), so they
  cannot be the zone layer.
- **LSUG columns** (5 header rows: Chinese, English, Chinese, English, then machine names; data
  from row 6; last data row `999999` "Land total"; `-` = nil, `**` = suppressed):
  - Clean: `ma_hh` (median monthly domestic household income, HK$; 1,744 of 1,746 filled, range
    9,630 to 290,150, median 30,085), `dhi_sb_1..4` (households by income band), `mearn_xfw_sb_1..3`
    (working population by employment income band), `edu_pri_be`, `edu_sec`, `edu_psec`
    (attainment, aged 15+), `t_wp` and `wp_a..wp_i` (occupation), `wp_j..wp_t` (industry),
    `dh_pub` / `dh_pri` / `dh_oth` (housing type), `dh_r0..dh_r6` (rooms), `ten_oc` / `ten_te`
    (tenure), `dm_r`, `dmr_ir` (median rent, rent-to-income), `dhm_loan`, `dhm_lr` (mortgage).
  - **Protected, leave out:** `age_1..age_5` and `sr` (age, sex), `born_hk` / `born_chi` /
    `born_else` (place of birth), `ethn_chi` / `ethn_phi` / `ethn_ind` / `ethn_wh` / `ethn_oth`
    (ethnicity), `ul_can` / `ul_put` / `ul_othchi` / `ul_eng` / `ul_oth` (language), `ms_em` /
    `ms_nm` (marital status), `dhz_*` and `dhc_nc` / `dhc_re` / `dhc_oth` (household size and
    composition: family status).
  - No unemployment count: the table has working population but not the labour force.
  - Building Group table adds, among protected ones, `dhn_c` / `dhn_nc` (nationality of household
    head), `ma_dhn`, `dh_old*` (older-person households), `t_ma` (median age).
- **Licence:** data.gov.hk Terms of Use (`https://data.gov.hk/en/terms-and-conditions`, read):
  "You are allowed to browse, download, distribute, reproduce, hyperlink to, and print the Data
  for both commercial and non-commercial purposes on a free-of-charge basis" on condition that you
  "identify clearly the source of the Data and acknowledge the Government['s] … ownership of the
  intellectual property rights", indemnify the Government, and "give proper attribution to the
  Government, the Relevant Organisations and DATA.GOV.HK". The Building Group / HMA zip carries
  its own notice (read, Chinese): free use including commercial, crediting C&SD for statistics,
  C&SD and Centamap for Building Group boundaries, Centamap for HMA boundaries, and stating any
  modification.
- An own index from `ma_hh` + post-secondary share + public-rental share at LSUG level is
  possible with `acs.py` as the template, and could be validated against GHESI's LSUG sheet.

### 1c. Boundaries

- **Publisher:** C&SD through the Common Spatial Data Infrastructure portal (CSDI). Each dataset
  has keyless GeoJSON, an ArcGIS FeatureServer (max 3,000 records a page, formats JSON, geoJSON,
  PBF) and WFS.
- **SSUG (for GHESI):**
  `https://portal.csdi.gov.hk/csdi-webpage/file-api?dataset_id=censtatd_rcd_1635933365202_19171&format=geojson&layer_name=SSUG_21C`
  : 200, 47.2 MB GeoJSON, 2,342 polygons, id `ssbg` (name `ssbg_eng`).
- **LSUG:**
  `https://portal.csdi.gov.hk/csdi-webpage/file-api?dataset_id=censtatd_rcd_1635933282224_58228&format=geojson&layer_name=LSUG_21C`
  : 200, 47.8 MB, 1,746 MultiPolygons, id `lsbg`; **all 100 census columns are in the
  properties** (one file is both table and boundary; numbers arrive as a mix of strings and
  integers). All 1,746 ids match the CSV.
- **CRS:** the GeoJSON downloads are **WGS84 (EPSG:4326)**, extent 113.835, 22.153 to 114.442,
  22.562. The FeatureServer's native CRS is HK1980 Grid (wkid 102140 / EPSG:2326). Vertices are
  very dense (sub-centimetre spacing): simplify before tiling.
- **Building Groups (points):** `…file-api?dataset_id=censtatd_rcd_1728978338390_76872&format=geojson&layer_name=BG_21C`
  : 200, 9.1 MB, 3,322 points, id `bg`. HMA polygons: `layer_name=HMA_21C` (**unverified**, not
  downloaded; FeatureServer layer 1 reports 173 polygons).
- **Metadata API:** `https://portal.csdi.gov.hk/geoportal/rest/metadata/item/<datasetId>` (JSON;
  lists SHP, FGDB, GML, GeoPackage, KML download hashes, not fetched).
- Raw subunit and TPU boundaries (Planning Department): CSDI `pland_rcd_1634022783366_65050`
  (**unverified**, catalogue entry only). 2021 uses "Subunits", not the Street Blocks of earlier
  censuses.
- CSDI's own terms page was not found (a guessed URL gave 404); the datasets are also listed on
  data.gov.hk, whose terms are quoted above.

### 1d. Other indices

- Academic indices exist but publish no data: a health-related Social Deprivation Index at Large
  TPU Group level from the 2016 by-census (Int J Equity Health 2021, search result only), and a
  contextualised index of multiple deprivation at TPU level (Applied Geography 2024, search result
  only). Both are coarser (about 150 to 290 areas) than GHESI.
- No official multi-domain index with health, crime or education domains was found. Crime by
  small area: not looked for beyond this (Police figures are by police district as far as I know:
  **unverified**).

---

## 2. Addresses

### Recommended: Address Lookup Service (ALS) bulk file

- **Publisher:** Digital Policy Office (formerly OGCIO), "aggregated from various Government
  Bureaux/Departments". data.gov.hk dataset `hk-dpo-als_01-als`, updated monthly.
- **Bulk download:** `https://www.als.gov.hk/data/ALS-GeoJSON.zip` : 200, **20,775,132 bytes**,
  Last-Modified 2026-11-19. 19 files, 832 MB unzipped: one GeoJSON per District Council district
  (18 files, about 210 MB together) plus `als_addresses_3d_(public_rental_housing).geojson`
  (622 MB: floor and unit records for public rental estates, not needed).
- **Rows:** **182,274** building-level address records in the 18 district files (3 without
  geometry). Bounds 113.849, 22.195 to 114.376, 22.557.
- **CRS:** WGS84 points in the geometry; HK1980 `Northing` / `Easting` in the properties.
- **Structure (nested, not flat columns):** `properties.Address.PremisesAddress.` then
  `EngPremisesAddress` and `ChiPremisesAddress` (same shape in English and Traditional Chinese),
  `GeoAddress` (id, e.g. `3019415502T20050430`), `BuildingCsuInformation.CsuId`. Inside the
  English part, with counts: `EngDistrict` and `Region` (HK / KLN / NT) on all 182,274;
  `EngVillage.VillageName` 96,185 (+ `BuildingNoFrom` 94,750, `LocationName` 68,391);
  `EngStreet.StreetName` 84,426 (+ `BuildingNoFrom` 85,362, `BuildingNoTo` 6,204, `LocationName`);
  `BuildingName` 43,704; `EngEstate.EstateName` 37,573 (+ `EngPhase.PhaseName` 3,950);
  `EngBlock.BlockNo` 21,529 (+ `BlockDescriptor`, e.g. `BLK`). 180,112 records carry a street or
  village number. English is upper case.
- **Licence:** data.gov.hk Terms of Use (above): free, commercial use allowed, attribution.
- A data specification PDF exists (`https://www.als.gov.hk/docs/Data_Specification_for_ALS_GeoJSON_EN.pdf`,
  200, 974 kB): downloaded, **not read**.

### The lookup API (not needed at runtime, useful for an answer key)

- `https://www.als.gov.hk/lookup?q=<text>&n=<max>` with `Accept: application/json` (XML by
  default). Keyless, `access-control-allow-origin: *`. 7 calls made, all 200: English and Chinese
  queries both work (`太古城` returned Cityplaza, Taikoo Shing), each result has bilingual
  address parts, latitude, longitude and a match score. No rate-limit headers; a documented limit
  was not found (not searched for in the PDF).
- Lands Department "Location Search API" (`https://geodata.gov.hk/gs/api/v1.0.0/locationSearch?q=`):
  one call got no response (connection failed): **unverified**.

### Other building and place name sources

- **iGeoCom** (Lands Department, building and facility names with coordinates):
  `https://open.hkmapservice.gov.hk/OpenData/directDownload?productName=iGeoCom&sheetName=iGeoCom&productFormat=CSV`
  : 200, 2.57 MB zip (HEAD only, contents not read). A candidate independent answer key for
  named places.
- Rating and Valuation Department "Names of Buildings" (`http://www.rvd.gov.hk/datagovhk/bnb-u.xml`,
  `bnb-nt.xml`; names, addresses, year of completion, no coordinates): catalogue entry only,
  **unverified**.
- Buildings Department "Building information and age records" CSV, Land Registry "Address (LR)",
  Lands Department "Building" polygons: catalogue entries only, **unverified**.

### OpenStreetMap completeness (counted in the Geofabrik extract of 2026-12-07)

- 65,762 objects with `addr:housenumber`, 47,971 with `addr:street`, 19,494 with `addr:housename`,
  21,518 with `addr:place`. Against ALS's 182,274 building addresses that is roughly **36%**
  (the extract includes a strip of Shenzhen, so the true share is a little lower). Use ALS.
- `addr:postcode`: effectively absent (not in the 30 commonest address keys).

---

## 3. Postcodes

- **Hong Kong has no postcodes.** Hongkong Post's own page (`https://www.hongkongpost.hk/en/about_us/tips/postcode/index.html`,
  read): "postcode system is not adopted in Hong Kong".
- **GeoNames** `https://download.geonames.org/export/zip/HK.zip` : 200, 1,501 bytes, **one row**:
  `HK 999077 Hong Kong Special Administrative Region 22.25 114.1667` (a placeholder code).
  Useless.
- **How search should work without them:** the region needs no postcode scheme (a new "none"
  value, or leave `geocode.postcode` out and make sure grid references and ZIP parsing stay off).
  What people type instead is an **estate or building name** ("Taikoo Shing", "Mei Foo Sun
  Chuen", "太古城"), sometimes with block and phase, or number + street, usually followed by a
  district or area ("Quarry Bay", "Sha Tin"). So index, from ALS, each distinct `EstateName`,
  `BuildingName` and `VillageName` as a named place with its centroid, in both English and
  Chinese, as well as number + street. Strip "Hong Kong", "HK", "Kowloon", "KLN", "New
  Territories", "NT", "香港", "九龍", "新界" from the end of queries. For the sanity check,
  use an estate name in place of a postcode.

---

## 4. Public transport (GTFS)

### Mobility Database

- `https://files.mobilitydatabase.org/feeds_v2.csv` (the copy already in the research folder,
  fetched earlier today by another session; I did not re-fetch it). **No row has country code
  `HK`.** Hong Kong's two feeds are filed under **`CN`** with subdivision "Hong Kong":
  `mdb-1924` (Transport Department) and `mdb-2933` (Just Use Wheels). Both active, no
  authentication. A country filter of `("HK",)` in `mobility_feeds` would find nothing.

### Official: Transport Department "Headway information of public transport services"

- `https://static.data.gov.hk/td/pt-headway-en/gtfs.zip` : 200, **13,782,564 bytes**,
  Last-Modified 2026-12-08, keyless, updated every two weeks (data.gov.hk dataset
  `hk-td-tis_11-pt-headway-en`; a Chinese copy at `…/pt-headway-tc/gtfs.zip`, HEAD not checked).
  Mirror `https://files.mobilitydatabase.org/mdb-1924/latest.zip` (200, 13.78 MB).
  Licence: data.gov.hk Terms of Use.
- **Contents (read):** 14 agencies: KMB (795 routes), green minibus (779), Citybus (480), joint
  KMB/Citybus (126), Long Win (90), New Lantao (61), ferries (58), MTR Bus (32), cross-boundary
  coaches (16), Discovery Bay and Ma Wan residents' buses (9 each), HK Tramways (6), joint
  LWB/CTB (3), Peak Tram (1). Route types: 2,400 bus, 58 ferry, 6 tram, 1 funicular.
- **No MTR heavy rail and no Light Rail. No red minibuses.**
- **Not frequencies-only, but close:** 82,396 trips, 76,404 of them with a `frequencies.txt` row
  (76,404 rows); 5,992 trips without (4,202 bus, 1,790 ferry) run at their listed time.
  `calendar.txt` 511 services, 2020-01-01 to 2099-12-31, plus `calendar_dates.txt`.
- **Problem for our build:** in `stop_times.txt` only the **first and last stop of each trip are
  timed** (164,800 timed rows of 1,381,267; 2,639 trips fully timed). `pipeline/hah/transit.py`
  skips untimed stops ("the vehicle runs straight from one timed stop to the next"), so as it
  stands every bus would run terminus to terminus. This feed needs stop times interpolated
  (by distance along the stop sequence) before it is usable. Stop names are multi-operator
  strings with `|` and `<BR>` in them.

### Recommended: Hong Kong Community GTFS (Wheels / "Just Use Wheels")

- `http://feed.justusewheels.com/hk.gtfs.zip` : 200, **19,147,364 bytes**, Last-Modified
  2026-12-08 (rebuilt daily: `feed_version` 20261208). Keyless. Mirror
  `https://files.mobilitydatabase.org/mdb-2933/latest.zip` (200, 19.1 MB).
  Source code `https://github.com/wheelstransit/hongkong-community-gtfs` (README read; last push
  2026-11-05). Built procedurally from data.gov.hk feeds and OpenStreetMap.
- **Licence:** code MIT; "the data produced by this project … is licensed under the Open
  Database License (ODbL)". Attribution: OpenStreetMap contributors and data.gov.hk.
- **Contents (read):** 8 agencies: KMB (771 routes), green minibus (396), Citybus (309), ferries
  (58), New Lantao (36), MTR Bus (14), **Light Rail (11)**, **MTR Rail (10 lines: Tung Chung,
  Tuen Ma, Tsuen Wan, Kwun Tong, Island, Tseung Kwan O, Disneyland Resort, East Rail, Airport
  Express, South Island)**. 4,878 trip patterns, 49,688 frequency rows (4,561 trips have them),
  **stop times fully timed** (104,352 of 104,435), shapes, pathways, translations.
- **Missing from it:** HK Tramways, Peak Tram, residents' buses, cross-boundary coaches, about
  half of the green minibus routes (396 against 779), red minibuses. A community project: watch
  for it going stale.
- **Suggested build:** this feed alone first. Then add trams and the remaining minibuses from the
  official feed once untimed stops can be interpolated (avoid double-counting the operators both
  have).

### MTR's own open data (no timetable)

- `https://opendata.mtr.com.hk/data/mtr_lines_and_stations.csv` (200, 14 kB; columns Line Code,
  Direction, Station Code, Station ID, Chinese Name, English Name, Sequence),
  `…/mtr_lines_fares.csv` (200, 744 kB), `…/light_rail_routes_and_stops.csv` (200, 14 kB).
  Lines, stations and fares only; MTR publishes no schedule, only next-train APIs
  (`rt.data.gov.hk/v1/transport/mtr/getSchedule.php`, not called). The community feed's MTR
  headways are therefore constructed, not official.

### Other

- No national rail beyond MTR. High Speed Rail and cross-boundary trains: not in either feed.
- FlixBus-style coaches: none in the catalogue for Hong Kong.
- Time zone in both feeds: `Asia/Hong_Kong`.

---

## 5. Homes

### Rung 1, official listings API: none found

No government or portal API with a free tier was found. Not searched exhaustively (no search of
RapidAPI-style marketplaces).

### Rung 2, a search endpoint that takes an area: Centaline (hk.centanet.com) works

- **Endpoint (found in the site's own JS bundle, then called):**
  `POST https://hk.centanet.com/mapproject/api/Post/Search`, JSON body, no key, no cookie.
  The list site has the same API under `/findproperty/api/Post/Search` (not called).
- **Body used:**
  `{"postType":"Rent","size":24,"offset":0,"pageSource":"search","geoFilter":{"points":["22.2900, 114.2220","22.2830, 114.2130","22.2900, 114.2130","22.2830, 114.2220"],"zoom":16}}`
  (`postType` `Rent` or `Sale`; points are `"lat, lng"` strings, the map's four corners).
- **Verified by real fetches (3 API calls, all 200):**
  1. Rent, a box over Taikoo Shing: `count` 96, 24 returned, every listing's `gMap.lat/lng`
     inside the box (22.2841 to 22.2876, 114.2138 to 114.2206).
  2. Sale, `size` 100, **three points (a triangle)**: `count` 547, 100 returned, 60 of them
     outside the triangle. So the filter is the **bounding box of the points, not a polygon**:
     send the drawn area's box and clip to the polygon ourselves. `size` 100 was honoured.
  3. `POST …/api/Post/CalculateHash` (same body) returned `{"q":"bvpala8p052q6"}`.
- **Gives per listing:** `gMap {lat,lng}`, `priceInfo.rent` or `.price` (HK$), `areaInfo.size` and
  `nSize` (gross and saleable sq ft), `bedroomCount`, `bigEstateName`, `estateName`,
  `buildingName`, `address`, `buildingAge`, `buildingType`, `detailUrl`, `thumbnail` (photo on
  `hkvrdata.centanet.com`), `publishDate`, `updateDate`. Also a `geoJson` of clustered points.
- **Caveats:** one agency's own listings (Centaline is one of the two largest), not the whole
  market. `robots.txt` on hk.centanet.com disallows `/centanetapi/api/` (a different path from
  the one used) and asks `crawl-delay: 1`. Terms not read. Probed from this Mac, not from hf2.

### Rung 3, a shareable link carrying the area: Centaline, as a box

- **Template:** `https://hk.centanet.com/mapproject/en/list/rent?q=<hash>` (and `/list/buy`),
  where `<hash>` comes from `POST https://hk.centanet.com/mapproject/api/Post/CalculateHash` with
  the search body above.
- **Verified:** fetching `…/mapproject/en/list/rent?q=bvpala8p052q6` returned 200 with the
  `geoFilter` in the page's server-rendered state and 44 listing coordinates in the Taikoo Shing
  box. Not opened in a browser, so whether the map view shows that exact box is **unverified**.
- It is a box, not a polygon, and the hash must be fetched from their API (the listings service
  can do that when it runs the lookup). No portal was found that takes an encoded polygon.

### The other portals

| Portal | Result |
|---|---|
| **Midland** (midland.com.hk) | List page 200. Its bundle shows `GET https://data.midland.com.hk/search/v2/properties` with `geo_bound`, `location`, `distance`, `tx_type` parameters. One call without a token: **401 Unauthorized**. The site sends a bearer token (a guest JWT, `BUILD_TOKEN`, is embedded in the page config). I stopped there and did not use the token: that is a decision for the owner. Format of `geo_bound` not established. No URL template with coordinates found. |
| **hkp.com.hk** (Hong Kong Property, Midland group) | List page 200; same robots file as Midland. Not probed further. |
| **28Hse** (28hse.com) | Rent page 200. Search is a form POST to `/en/property/dosearch` by district ids (`locations`), price, rooms and so on, with a `form_ts` field; its script has no bounds or coordinates and marks map search as app-only (`map_property_app_only`). District-level links only; no template verified. |
| **Squarefoot** (squarefoot.com.hk) | **403** on the first request (robots.txt). Stopped. |
| **Spacious** (spacious.hk) | robots.txt 200, then **403 Cloudflare "Just a moment"** on the rent page. Stopped. |
| **House730** (house730.com) | robots.txt 200, then **403 Cloudflare "Attention Required"** on the rent page. Stopped. |

### Rung 4, radius or box links

Only Centaline's (above). For the others no map URL with latitude/longitude was verified.

### Recommendation

Centaline through the listings service (rung 2: box query, clip to the polygon, cap and cache as
for homes.co.nz) plus the Centaline hash link (rung 3, a box). That meets "no region ships
without homes". It is one agency's stock; Midland would be the natural second source if the
owner approves using its page-embedded guest token.

---

## 6. OpenStreetMap specifics

- **Extract: Geofabrik has one.** `https://download.geofabrik.de/asia/china/hong-kong-latest.osm.pbf`
  : 200, **38,030,435 bytes**, data of 2026-12-07 (downloaded: 3.53M nodes, 422k ways, 15k
  relations; it reaches a little into Shenzhen). Alternatives: openstreetmap.fr
  `https://download.openstreetmap.fr/extracts/asia/china/hong_kong-latest.osm.pbf` (200, 44.1 MB,
  but dated 2026-12-01); Geofabrik Guangdong 176.7 MB (only needed for a buffer over the border,
  which a commuter region does not need); China 1.66 GB.
- **admin_level (counted in the extract; the wiki's `Template:Admin_level_10` had no Hong Kong
  row that I could find):** 2 = China (中国); **3 = Hong Kong** (`香港 Hong Kong`; the wiki's
  boundary page confirms "Hong Kong, special territory of China with admin_level=3"); 4 = a second
  Hong Kong relation (alongside Guangdong); 5 = Hong Kong Island, Kowloon, New Territories (3);
  **6 = the 18 districts** ("Central and Western District", "Sha Tin District"); 7 = a few
  sub-areas (Ma Tau Wai, To Kwa Wan, Kwun Tong, Ma On Shan; incomplete); 9 = two.
  Suggested `AdminAreas((3, 5, 6), show_level=6, home="Hong Kong")`, or show nothing: people
  write the neighbourhood ("Quarry Bay", "Mong Kok"), which is an OSM `place` node (215 suburbs,
  183 quarters, 156 neighbourhoods, 20 towns, 205 villages), more often than the district.
- **Names are bilingual in one tag.** `name` is "中文 English" (`黃竹坑道 Wong Chuk Hang Road`):
  36,043 of 36,082 named roads are written that way, with `name:en` (36,028) and `name:zh`
  (36,015) alongside. District relations likewise (`name:en` "Sha Tin District", `name:zh`
  "沙田區"). Address tags too: `addr:street` "英皇道 King's Road", with `addr:street:en` /
  `addr:street:zh` on about a third (16,693), and `addr:housename:en` / `:zh`, `addr:place:en` /
  `:zh`. The OSM wiki's Hong Kong tagging page (fetched; marked out of date) says the same:
  Traditional Chinese then English in `name`.
  **Search should index `name:en` and `name:zh` as two separate names** (falling back to splitting
  `name` at the first Latin letter), never the combined string, and show the English one in the
  English UI. Chinese needs no word splitting for exact and prefix matches but has no spaces:
  check how the tokenizer treats CJK.
- **Speed limits:** km/h, plain numbers. Default 50 where unsigned (OSM wiki "OSM tags for
  routing/Maxspeed", Hong Kong section: "Default maxspeed is 50 km/h, if not explicitly set on
  ways"; heavy vehicles capped at 70, minibuses at 80). Tagged values in the extract: 50 (6,285),
  70 (3,296), 80 (1,935), 100 (538), 110 (86), 30 (446). Motorways are tagged 80 (979), 70 (537),
  100 (463), 110 (72) and almost all carry a value (16 of 2,234 untagged); trunk 70 or 50.
  Secondary, tertiary and residential roads are mostly untagged: default 50. The implied-limit
  form is rare and sits in `maxspeed:type` (`HK:urban` 147, `HK:rural` 6, `HK:motorway` 1), not
  in `maxspeed`. Profile suggestion: urban 50, rural 50 to 70, motorway 80 to 100.
- **Left-hand traffic.** Does not matter to the router beyond roundabout direction, which OSM
  encodes in way direction. (Stated from general knowledge; not looked up.)
- **Time zone:** `Asia/Hong_Kong` (UTC+8, no daylight saving), as both GTFS feeds give.
- **Street words (from `name:en` endings in the extract):** Road 19,867, Street 6,419, Highway
  1,778, Lane 435, Avenue 307, Drive 266, Path 214, Bypass, Circuit, Terrace, plus directional
  suffixes after the type ("Des Voeux Road Central", "Queen's Road West": West 606, East 302,
  North 192, Central 163, South 152). Abbreviations as in English (Rd, St, Ave). Chinese street
  characters seen in the data: 道, 街 (others such as 里, 徑, 巷, 坊 are from my own knowledge,
  not counted).
- **Address style:** English: Flat / Floor / Block, building or estate (and phase), **number then
  street** ("18 Taikoo Shing Road"), area, district, "Hong Kong" / "Kowloon" / "New Territories".
  No postcode. Chinese runs the other way, largest first, with the **number after the street**
  and 號 ("太古城道18號"). Number ranges are common ("52-60", ALS `BuildingNoFrom` /
  `BuildingNoTo`). More than half of ALS records are village houses addressed by number + village
  name ("28 A Kung Ngam"), with no street. Many buildings are known only by name.

---

## 7. Bounding box and sanity places

- **Bounding box** `[113.81, 22.13, 114.51, 22.58]` (CSDI's metadata extent for the census layers
  is 113.815, 22.135 to 114.5, 22.565; the LSUG polygons span 113.835, 22.153 to 114.442, 22.562).
  Whole territory including Lantau and the outlying islands; excludes Shenzhen and Macau. The
  northern edge touches Shenzhen: clip there.
- **Sanity places** (coordinates from the ALS lookup API, called today):
  1. City: **Central** (Two International Finance Centre, 8 Finance Street): 22.28602, 114.15763
  2. City / new town: **Sha Tin** (Sha Tin Town Hall): 22.38151, 114.19106
  3. University: **The University of Hong Kong** (Main Building, Bonham Road): 22.28465, 114.13778
  4. Small town: **Mui Wo**, Lantau (ferry pier): 22.2651, 114.00232
  5. In place of a postcode, an estate name: **Taikoo Shing** / **太古城**: 22.28632, 114.21977
     (also **Mei Foo Sun Chuen** / 美孚新邨: 22.33677, 114.1376)

---

## What I did not get to

- GHESI: the dashboard was not opened; no reuse terms were found, and the Health Bureau was not
  searched for a terms page. The dissolve of the 72 merged SSUGs was sized, not done.
- CSDI's terms of use page; the ALS specification PDF (downloaded, unread) and any ALS rate limit.
- HMA polygon download, raw Subunit/TPU boundaries, major-housing-estate statistics, iGeoCom
  contents, RVD building names, Buildings Department and Land Registry address data: located,
  not downloaded.
- Small-area crime or school data: not researched.
- Homes: Midland's token-protected API and its `geo_bound` format; hkp.com.hk; any 28Hse URL
  template; Centaline's terms; a probe from hf2; whether the Centaline `?q=` link shows the box
  on its map in a real browser. Squarefoot, Spacious and House730 refused and were left alone.
- Transit: the Chinese copy of the official feed, the Transport Department's "Routes and fares"
  dataset, red minibuses, High Speed Rail; how accurate the community feed's MTR headways are.
- OSM: the wiki's admin_level table row for Hong Kong (levels above come from the data); Overture
  and OpenAddresses coverage; the Protomaps basemap size.
- The Mobility Database catalogue was read from the copy already in the research folder, not
  re-downloaded by me.
