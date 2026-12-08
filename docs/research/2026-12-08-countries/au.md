# Australia (`au`): data sources, researched 2026-12-08

Everything below was fetched in this session unless marked **unverified**. "Range-read" means the
zip's directory and a few rows were read over HTTP ranges without downloading the whole file.
Scratch files: `docs/research/2026-12-08-countries/au/` (about 60 MB left;
the SA1 and POA shapefiles were deleted after inspection).

## 1. Neighbourhood measure

### 1a. SEIFA 2021 at SA1 (ABS) — the published index

- **Publisher:** Australian Bureau of Statistics, Socio-Economic Indexes for Areas (SEIFA) 2021,
  released 27 April 2023, from the 2021 Census.
- **URL (200, 24,375,522 bytes, xlsx, downloaded and read):**
  `https://www.abs.gov.au/statistics/people/people-and-communities/socio-economic-indexes-areas-seifa-australia/2021/Statistical%20Area%20Level%201%2C%20Indexes%2C%20SEIFA%202021.xlsx`
- **Sheets:** `Contents`, `Table 1` (summary), `Table 2` IRSD, `Table 3` IRSAD, `Table 4` IER,
  `Table 5` IEO, `Table 6` excluded areas, `Table 7` geography, `Explanatory Notes`. Five header
  rows before the data; a copyright line after it.
  - Table 1 columns: `2021 Statistical Area Level 1 (SA1)` (11-digit code), then `Score` and
    `Decile` for each of the four indexes, `Usual Resident Population`. **National deciles only.**
  - Tables 2 to 5 columns: SA1, `Usual Resident Population`, `Score`, then "Ranking within
    Australia": `Rank`, `Decile`, `Percentile`; then "Ranking within State or Territory": `State`
    (NSW, VIC, … OT), `Rank`, `Decile`, `Percentile`. **So all four indexes come as score, rank,
    decile and percentile, both national and within-state.**
  - Table 7: SA1 → SA2 code/name, LGA code/name, SAL (suburb) code/name, POA (postcode area),
    state code/name, with "crosses boundary" flags.
- **Counts:** 59,421 SA1s with at least one score (IRSD 59,280; IRSAD 59,280; IER 59,303;
  IEO 59,410); 2,565 excluded (Table 6: no residents, population of ten or fewer, etc.). By state
  (first digit): NSW 18,979, VIC 15,040, QLD 12,073, SA 4,164, WA 6,064, TAS 1,401, NT 576,
  ACT 1,111, other territories 13. Population of a scored SA1: median 409, 5th to 95th percentile
  210 to 685 (sum 25.26 million). Smaller than GB's LSOAs, close to Scottish data zones: fine.
- **Direction:** low score = more disadvantaged; **decile 1 = most disadvantaged, 10 = most
  advantaged** (ABS methodology page). That is the same way round as the app's "10 = least deprived".
- **Licence:** CC BY 4.0 ("All material presented on this website is provided under a Creative
  Commons Attribution 4.0 International licence", abs.gov.au/website-privacy-copyright-and-disclaimer).
  Credit the ABS; the workbook says "© Commonwealth of Australia 2023".
- **Ingredients** (ABS methodology page, `abs.gov.au/methodologies/socio-economic-indexes-areas-seifa-australia-methodology/2021`).
  Each index is a single principal-component score, so an ingredient cannot be removed from it.
  - **IRSD:** INC_LOW, CHILDJOBLESS, NOYEAR12ORHIGHER, LOWRENT, UNEMPLOYED, OCC_LABOUR,
    **DISABILITYU70** (disability), **ONEPARENT** (family status), OVERCROWD, OCC_DRIVERS,
    **SEPDIVORCED** (marital/family status), NOEDU, OCC_SERVICE_L, NOCAR, **ENGLISHPOOR** (language).
    **Not clean.**
  - **IRSAD:** IRSD-like disadvantage set (with **DISABILITYU70, SEPDIVORCED, ONEPARENT**; no
    ENGLISHPOOR) plus INC_HIGH, OCC_PROF, HIGHMORTGAGE, OCC_MANAGER, HIGHRENT, DIPLOMA, HIGHBED,
    ATUNI. **Not clean.**
  - **IER (economic resources):** INC_LOW, LOWRENT, NOCAR, **LONE** (lone-person households),
    **ONEPARENT**, OVERCROWD, UNEMPLOYED_IER, GROUP (group households), HIGHBED, MORTGAGE,
    HIGHMORTGAGE, INC_HIGH, UNINCORP, OWNING. **Not clean** (family/household status).
  - **IEO (education and occupation):** NOYR12ORHIGHER, OCC_SKILL5, OCC_SKILL4, CERTIFICATE,
    UNEMPLOYED, OCC_SKILL1, ATUNI, DIPLOMA. **Clean: no protected characteristic.** It has no
    income or housing ingredient, though.
  - None of the four uses Indigenous status, ancestry, country of birth, religion or age directly.
- **Decision needed:** the headline indexes (IRSD, IRSAD) each carry disability and family-status
  ingredients inside one score. Options: (a) use IEO alone as published (clean, official, but
  education/occupation only); (b) build an own index from census tables (1b) and validate against
  IRSAD; (c) owner accepts IRSAD/IRSD as an official composite, as GB's IMD is used whole.
- **Next edition:** the 2026 Census was in August 2026; SEIFA 2026 is not out (2021 is current).
  G-NAF already carries 2026 mesh blocks, so ASGS Edition 4 boundaries exist: don't mix editions.

### 1b. Ingredients for an own index: Census 2021 General Community Profile DataPack, SA1

- **URL (206, 382,276,358 bytes, zip; range-read):**
  `https://www.abs.gov.au/census/find-census-data/datapacks/download/2021_GCP_SA1_for_AUS_short-header.zip`
- 129 members, 119 CSVs (`2021Census_G01_AUST_SA1.csv` … ), 2.35 GB unzipped; `Metadata/` and
  `Readme/CreativeCommons_Licensing_readme.txt` inside (CC BY 4.0).
- `G02` (2.8 MB) columns: `SA1_CODE_2021, Median_age_persons, Median_mortgage_repay_monthly,
  Median_tot_prsnl_inc_weekly, Median_rent_weekly, Median_tot_fam_inc_weekly,
  Average_num_psns_per_bedroom, Median_tot_hhd_inc_weekly, Average_household_size`.
  Other useful tables seen in the listing: `G16A/B` (highest year of school), `G33` (household
  income bands), `G43` (labour force), `G46A/B`. Join key `SA1_CODE_2021` = SEIFA's SA1 code.
- No crime or health domain at SA1 anywhere national; crime is per state police force (not researched).

### 1c. Boundaries: ASGS Edition 3 (2021) SA1

- **URL (200, 100,630,598 bytes, zipped shapefile; downloaded, inspected with ogrinfo, deleted):**
  `https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/digital-boundary-files/SA1_2021_AUST_SHP_GDA2020.zip`
  (the older `…/australian-statistical-geography-standard-asgs-edition-3/jul2021-jun2026/…` path
  301-redirects here). `.shp` 154 MB.
- **CRS:** GDA2020 geographic, EPSG:7844 (within about 1.8 m of WGS84 today; reproject or accept).
  A GDA94 version: `SA1_2021_AUST_SHP_GDA94.zip` (200).
- **61,845 features**; columns `SA1_CODE21` (join key, 11 characters, equals SEIFA's code),
  `CHG_FLAG21`, `CHG_LBL21`, `SA2_CODE21`, `SA2_NAME21`, `SA3_CODE21`, `SA3_NAME21`, `SA4_CODE21`,
  `SA4_NAME21`, `GCC_CODE21`, `GCC_NAME21` (more columns follow: state, area). No SA1 name: use
  `SA2_NAME21` as the label. Extent 96.8 to 168.0 E, 43.7 to 9.1 S (includes Cocos, Christmas,
  Norfolk: clip by state code 1 to 8).
- All main-structure layers in one GeoPackage: `…/digital-boundary-files/ASGS_2021_MAIN_STRUCTURE_GPKG_GDA2020.zip`
  (200, 529,319,427 bytes; not downloaded).
- **Licence:** CC BY 4.0 (ABS).

## 2. Addresses: G-NAF (Geoscape Geocoded National Address File)

- **Publisher:** Geoscape Australia, on data.gov.au; quarterly (Feb, May, Aug, Nov).
- **Dataset page / API:** `https://data.gov.au/data/dataset/geocoded-national-address-file-g-naf`;
  `https://data.gov.au/data/api/3/action/package_show?id=geocoded-national-address-file-g-naf`
  lists the current file (the file name changes every quarter: read the API, don't hard-code).
- **Current release, November 2026 (200, `accept-ranges: bytes`, 1,729,231,216 bytes, zip; range-read):**
  `https://data.gov.au/data/dataset/19432f89-dc3a-4ef3-b943-5326ef1dbecc/resource/f489b44e-2ed5-4937-81e2-7d6808f9ac80/download/g-naf_nov26_allstates_gda2020_psv_121.zip`
  (GDA2020; a GDA94 twin is 1,725,462,011 bytes).
- **Format:** 194 members, pipe-separated (`.psv`), a normalised set of tables per state under
  `G-NAF/G-NAF NOVEMBER 2026/Standard/<STATE>_<TABLE>_psv.psv` (states ACT, NSW, NT, OT, QLD, SA,
  TAS, VIC, WA), plus `Authority Code/` lookup tables and SQL scripts
  (`G-NAF/Extras/GNAF_View_Scripts/address_view.sql` shows the join). 7.85 GB unzipped.
- **Rows:** 15,997,619 addresses, 15,133,268 (94.72%) principal (dataset notes, Nov 2026).
- **CRS:** GDA2020 (or GDA94) longitude/latitude in decimal degrees.
- **Columns (read from the ACT files):**
  - `ADDRESS_DETAIL`: `ADDRESS_DETAIL_PID|DATE_CREATED|DATE_LAST_MODIFIED|DATE_RETIRED|BUILDING_NAME|LOT_NUMBER_PREFIX|LOT_NUMBER|LOT_NUMBER_SUFFIX|FLAT_TYPE_CODE|FLAT_NUMBER_PREFIX|FLAT_NUMBER|FLAT_NUMBER_SUFFIX|LEVEL_TYPE_CODE|LEVEL_NUMBER_PREFIX|LEVEL_NUMBER|LEVEL_NUMBER_SUFFIX|NUMBER_FIRST_PREFIX|NUMBER_FIRST|NUMBER_FIRST_SUFFIX|NUMBER_LAST_PREFIX|NUMBER_LAST|NUMBER_LAST_SUFFIX|STREET_LOCALITY_PID|LOCATION_DESCRIPTION|LOCALITY_PID|ALIAS_PRINCIPAL|POSTCODE|PRIVATE_STREET|LEGAL_PARCEL_ID|CONFIDENCE|ADDRESS_SITE_PID|LEVEL_GEOCODED_CODE|PROPERTY_PID|GNAF_PROPERTY_PID|PRIMARY_SECONDARY`
  - `ADDRESS_DEFAULT_GEOCODE`: `ADDRESS_DEFAULT_GEOCODE_PID|DATE_CREATED|DATE_RETIRED|ADDRESS_DETAIL_PID|GEOCODE_TYPE_CODE|LONGITUDE|LATITUDE`
  - `STREET_LOCALITY`: `STREET_LOCALITY_PID|DATE_CREATED|DATE_RETIRED|STREET_CLASS_CODE|STREET_NAME|STREET_TYPE_CODE|STREET_SUFFIX_CODE|LOCALITY_PID|…` (street type spelled out: `STREET`, `PLACE`)
  - `LOCALITY`: `LOCALITY_PID|DATE_CREATED|DATE_RETIRED|LOCALITY_NAME|PRIMARY_POSTCODE|LOCALITY_CLASS_CODE|STATE_PID|…`
  - Also `ADDRESS_MESH_BLOCK_2021` / `_2026` and `MB_2021` / `MB_2026` (address → ABS mesh block,
    hence → SA1), `ADDRESS_ALIAS`, `PRIMARY_SECONDARY` (unit ↔ building).
  - A reader needs a four-table join per state (detail + default geocode + street locality +
    locality); keep `ALIAS_PRINCIPAL = 'P'` and `DATE_RETIRED` empty.
- **Size by state (ADDRESS_DETAIL, unzipped MB):** NSW 688, VIC 590, QLD 479, WA 218, SA 175,
  TAS 48, ACT 39, NT 16.
- **Licence:** "Open G-NAF End User Licence Agreement": CC BY 4.0 terms plus one restriction (not
  to be used to compile addresses for sending mail without checking against another source).
  Attribution asked: "G-NAF © Geoscape Australia licensed by the Commonwealth of Australia under
  the Open Geo-coded National Address File (G-NAF) End User Licence Agreement."
- "G-NAF Core" (one flat table) is on Geoscape's own site: **unverified**, not fetched (likely a sign-up).
- **Answer key:** G-NAF will be the index, so hold out areas (the NL pattern), e.g. one LGA in a
  city and one rural. view.com.au listings carry a `gnafId` (section 5), an independent sample of
  addresses as people write them.

## 3. Postcodes

- **Format:** 4 digits (`2042`); NT and some ACT codes start with 0 (`0800`): keep as strings.
  Written after the suburb and state: "Newtown NSW 2042".
- **Best: derive from G-NAF** (`POSTCODE` on every address → middle of its addresses, as for NL).
- **ABS Postal Areas 2021 (polygons, an approximation of postcodes):**
  `https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-3-july-2021-june-2026/access-and-downloads/digital-boundary-files/POA_2021_AUST_GDA2020_SHP.zip`
  (200, 55,939,167 bytes; downloaded). 2,644 features; `POA_CODE21`, `POA_NAME21`, `AREASQKM21`;
  GDA2020; CC BY 4.0. No PO-box-only codes.
- **GeoNames** `https://download.geonames.org/export/zip/AU.zip` (200, 287,732 bytes; downloaded):
  18,566 rows (one per locality and postcode), **3,170 distinct full 4-digit postcodes**, with
  state code and LGA; CC BY 4.0. Complete codes, but one point per locality, accuracy mixed
  (e.g. `2042 Newtown NSW -33.8981 151.1799`). A fallback only.

## 4. Public transport (GTFS)

No national feed and no national rail feed: one feed per state agency. Mobility Database
(`https://files.mobilitydatabase.org/feeds_v2.csv`, 3.16 MB, downloaded): **119 Australian rows:
32 active GTFS schedule feeds, 42 active GTFS-realtime, 35 deprecated and 9 inactive schedule.**
Every URL below answered a ranged GET with a zip (`PK`) and no key, unless stated.

| State | Feed | URL | Size | Licence (as catalogued) |
|---|---|---|---|---|
| NSW | Transport for NSW "Timetables Complete GTFS" (all operators statewide; `agency.txt` is 57 kB; trains, metro, buses, ferries, light rail, regional) | `https://opendata.transport.nsw.gov.au/data/dataset/d1f68d4f-b778-44df-9823-cf2fa922e47f/resource/67974f14-01bf-47b7-bfa5-c7f2f8a950ca/download/full_greater_sydney_gtfs_static_0.zip` | 277,364,413 (1.38 GB unzipped; `shapes.txt` 934 MB, `stop_times.txt` 404 MB) | "Creative Commons Attribution". **No key needed for this file** (the TfNSW API route needs one; the CKAN download does not). Updated daily |
| VIC | Transport Victoria "GTFS Schedule" (all metro and regional trains, buses, coaches, trams) | `https://opendata.transport.vic.gov.au/dataset/3f4e292e-7f8a-4ffe-831f-1953be0fe448/resource/8af7737c-5c9e-4022-aa98-911aa04370a7/download/gtfs.zip` | 275,885,031 | CC BY 4.0. **A zip of zips**: `1/` … `6/`, `10/`, `11/` each hold a `google_transit.zip` (one per mode). The old `http://data.ptv.vic.gov.au/downloads/gtfs.zip` also still answers (274,884,095) |
| QLD (south-east) | Translink SEQ (Brisbane, Gold Coast, Sunshine Coast: bus, train, ferry, tram) | `https://gtfsrt.api.translink.com.au/gtfs/SEQ_SCH_GTFS.zip` | 55,795,212 | data.qld.gov.au (CC BY 4.0 **unverified**: licence page not read) |
| QLD (regional) | 18 Translink regional feeds, same host: `https://gtfsrt.api.translink.com.au/GTFS/<CODE>_GTFS.zip`, codes CNS (Cairns, 680 kB), TSV (Townsville, 599 kB), TWB (Toowoomba), MHB, WHT, MKY, BUN, GYM, GLT, KIL, NSI, MAG, MAL, INN, BOW, WAR, MIF | all 206 | 5 kB to 680 kB each | as above |
| WA | Transperth (also regional town buses: TransCollie, TransCarnarvon … in `agency.txt`) | `http://www.transperth.wa.gov.au/TimetablePDFs/GoogleTransit/Production/google_transit.zip` | 28,528,677 | Transperth's own terms (`transperth.wa.gov.au/About/Spatial-Data-Access`, **not read**) |
| SA | Adelaide Metro | `https://gtfs.adelaidemetro.com.au/v1/static/latest/google_transit.zip` | 17,854,660 | not in the catalogue (**unverified**) |
| TAS | Metro Tasmania: Hobart, Launceston, Burnie | `http://www.metrotas.com.au/wp-content/uploads/transit/Hobart/google_transit.zip` (7,061,073; found by pattern, not in the catalogue), `…/Launceston/google_transit.zip` (2,860,288), `…/Burnie/google_transit.zip` (990,130) | | not stated (**unverified**) |
| NT | Darwin (and Alice Springs per the publisher) buses | `https://dipl.nt.gov.au/data-feeds/bus-gtfs/google-transit-darwin.zip?v=0.16.0` | 1,360,948 | `dipl.nt.gov.au/data/bus-timetable-data-and-geographic-information` (**not read**) |
| ACT | Transport Canberra buses | `https://transport.api.act.gov.au/gtfs/data/gtfs/v2/gtfs.zip` | **401: needs an API key** (registration, "MyWay+ GTFS developer access guide") | — |
| ACT | Canberra light rail | `https://www.transport.act.gov.au/googletransit/google_transit_lr.zip` | **403 from here**; the Mobility Database mirror `https://files.mobilitydatabase.org/mdb-935/latest.zip` works (188,088 bytes) | CC BY 4.0 |
| small | SkyBus Melbourne and Hobart (signed Azure URLs expiring 2027-02-28), Byron Bay Express, Bruny Island Ferry | in the catalogue | tiny | |

- **Gaps:** Canberra's buses (key needed; the old keyless `google_transit.zip` is 403 and marked
  inactive); long-distance coaches (Greyhound, Firefly: no feed found); Transwa and Queensland
  Rail long-distance trains (**not checked** whether they are inside the state feeds);
  Tasmanian private operators.
- **Flix:** `http://gtfs.gis.flix.tech/gtfs_generic_au.zip` → 403 (no such file); no FlixBus feed
  for Australia in the catalogue.
- Biggest by size: NSW (277 MB), VIC (276 MB), SEQ (56 MB), Transperth (29 MB), Adelaide (18 MB).

## 5. Homes

**Rung 1, official API: none open without approval.**
- **Domain API** (`developer.domain.com.au`, pages read): has `POST /v1/listings/residential/_search`
  in the "Agents & Listings" package; results carry `propertyDetails.latitude/longitude`; "Search
  results are limited to the first 1000 results". But sign-up asks for "your corporate email
  address", and packages are added "once you have agreed on the API packages with your account
  manager"; plans and limits are behind "reach out to us". No self-service free tier is documented
  any more (the old free "Innovation" plan is not mentioned anywhere on the current docs). The
  search body documented today takes `locations` (state, suburb, postCode); a `geoWindow`
  (box/circle/polygon) is **unverified** (from memory of the older docs; not on the page read).
- realestate.com.au (REA) has no public listings API (partner feeds only): **unverified**, not researched further.

**Rung 2, portal search pages fetched for an area** (one plain `curl` each, desktop Chrome User-Agent, from this Mac in the US, 2026-12-08; stopped at each refusal):

| Portal | Result |
|---|---|
| **view.com.au** (formerly realestateview; rent and sale, national) | **200, works.** See below |
| realestate.com.au | **429**, Kasada bot check (`KPSDK` script) |
| domain.com.au | **403** "Access Denied" (Akamai) |
| allhomes.com.au (Domain's, Canberra) | **403** |
| homely.com.au | **403**, Cloudflare "Just a moment..." |
| flatmates.com.au (rooms; REA's) | **429** |
| rent.com.au | **403**, Cloudflare "Just a moment..." |
| property.com.au (REA's) | **429** |
| onthehouse.com.au | 404 for the guessed URL (URL scheme not found; page content showed agents with coordinates); not pursued |

**view.com.au, verified by real fetches:**
- **Bounding box in the URL:** `https://view.com.au/for-rent/?topLeft=<lat>,<lon>&bottomRight=<lat>,<lon>`
  and `https://view.com.au/for-sale/?topLeft=…&bottomRight=…` (north-west corner, then south-east).
  (`topLeftValue=`/`bottomRightValue=`, the names in its JS bundle, redirect to these.)
  - Rent, inner-west Sydney box (`topLeft=-33.885,151.165&bottomRight=-33.905,151.195`): 200,
    `filterTotal` 138, 25 listings and 138 map pins, every one inside the box (Newtown, Enmore,
    Erskineville, Camperdown, Stanmore…).
  - Sale, inner Melbourne box (`topLeft=-37.79,144.95&bottomRight=-37.815,144.99`): 200,
    `filterTotal` 690, 25 listings, 200 pins (pins cap at 200), all inside the box.
- **Data:** a Next.js page; `<script id="__NEXT_DATA__">` → `props.pageProps.data`: `listings`
  (25 a page) and `pins` (up to 200, same fields): `id`, `location {lat, lon}`, `streetNumber`,
  `streetName`, `suburbName`, `state`, `postcode`, `priceText` ("$700 per Week"), `bedrooms`,
  `bathrooms`, `carparks`, `primaryPropertyType`, `saleMethod` (Lease/Sale), `landSize`,
  `heroImageUrl` and `images[].url` (relative, `pics/259/…jpg`; image host not resolved),
  `listingDetailLink`, `agency`, `createdAt`, `updatedAt`, **`gnafId`**. Query params also seen in
  the bundle: `bathrooms`, `cars`, `keywords`, `sort`, `page`, `size`, `propertyTypes`, `loc`.
- **No polygon**: a box only (clip to the drawn area ourselves). Suburb URLs look like
  `/for-rent/nsw/in-sydney-2000/` (from its own links; my one test of that form timed out, and a
  wrong slug silently fell back to the whole state: 14,603 NSW rentals, which sizes its stock).
- A third request in a minute timed out (000): space requests; possible rate limiting.
- It is a second-tier portal: fewer listings than REA or Domain (comparison not measured).
- Terms not read.

**Rung 3, a drawn area in a shareable URL: none found.** No portal's polygon parameter could be
verified (the two big portals refuse automated fetches; needs a hand test in a normal browser,
with the owner's OK).

**Rung 4, map links (lose the area's shape):**
- **Verified:** view.com.au box links above (`{north},{west}` / `{south},{east}`).
- **Unverified leads (from memory; neither a fetch nor a web search confirmed them, both sites blocked):**
  - Domain: `https://www.domain.com.au/rent/?startloc={north}%2C{west}&endloc={south}%2C{east}&displaymap=1` (and `/sale/`).
  - realestate.com.au: `https://www.realestate.com.au/rent/map-1?boundingBox={north},{west},{south},{east}` (and `/buy/map-1`).
  - Suburb pages (well-known forms, not fetched successfully): `realestate.com.au/rent/in-newtown,+nsw+2042/list-1`,
    `domain.com.au/rent/newtown-nsw-2042/`, `flatmates.com.au/rooms/newtown-2042`.
  Test each by hand before adding a template.

**Where that leaves the ladder:** rung 2 on view.com.au works today without getting round
anything; REA and Domain (where most homes are) both actively block, so adapters for them need
the owner's explicit yes plus the listings service's transports (an Australian proxy IP), as for Funda.

## 6. OSM specifics

- **Extract:** Geofabrik `https://download.geofabrik.de/australia-oceania/australia-latest.osm.pbf`
  (redirects to a dated file; **980,910,538 bytes**, 2026-12-07). Geofabrik has **no state
  extracts** for Australia. openstreetmap.fr has both: whole country
  `https://download.openstreetmap.fr/extracts/oceania/australia-latest.osm.pbf` (1,081,953,916)
  and states under `https://download.openstreetmap.fr/extracts/oceania/australia/<state>-latest.osm.pbf`:
  new_south_wales 309 MB, victoria 272 MB, queensland 219 MB, western_australia 127 MB,
  south_australia 75 MB, tasmania 58 MB, australian_capital_territory 21 MB, northern_territory 19 MB
  (all HEAD 200, dated 2026-12-07).
- **admin_level** (OSM wiki `Template:Admin_level`, Australia row): 2 country; **4 state/territory**;
  **6 Local Government Areas** and unincorporated areas; 7 districts (ACT only); **9 localities
  (suburbs)**; 3, 5, 8, 10 unused. People write the **state abbreviation** after a place
  ("Newtown NSW", "Richmond VIC"; there is a Richmond in five states), so `show_level=4` with
  levels `(4, 6)` and 9 for suburbs; the state's `ISO3166-2` suffix (NSW, VIC, QLD, SA, WA, TAS,
  NT, ACT) is the form to show.
- **Speed limits, km/h** (`osm-legal-default-speeds` data, fetched; OSM wiki Australian roads
  page): built-up default **50** everywhere; rural default **100**, but **110 in NT and WA**
  (Tasmania 80 on unsealed rural roads); motorways are signposted (100 to 110; NT up to 130), no
  separate default. `maxspeed` is a plain number in km/h; implicit limits are tagged
  `maxspeed:type=AU:urban` / `AU:rural` (the wiki says 60 for NT urban, the legal-defaults data
  says 50: NT changed). School zones: `maxspeed:conditional=40 @ (…)` (25 in SA). Drives on the left.
- **Time zones:** Australia/Sydney, Melbourne, Hobart, Canberra (UTC+10, DST), Australia/Brisbane
  (UTC+10, no DST), Australia/Adelaide and Broken_Hill (UTC+9:30, DST), Australia/Darwin
  (UTC+9:30, no DST), Australia/Perth (UTC+8, no DST), Australia/Eucla (+8:45), Australia/Lord_Howe.
  In summer five different offsets on the mainland.
- **Language:** English. House number before the street ("12 King Street"); units as
  "3/12 King Street" or "Unit 3, 12 King St"; address ends "SUBURB STATE POSTCODE". Street types
  as in GB/US (St, Rd, Ave, Dr, Ct, Pl, Cres, Tce, Pde, Hwy, Cl, Cct "Circuit", Esp "Esplanade").
  G-NAF's `Authority Code` folder has the official street-type list with abbreviations.

## 7. Bounding box, sanity places, and one region or many

- **Bounding box** (mainland, Tasmania, Torres Strait and near islands; without Lord Howe,
  Norfolk, Christmas, Cocos, Macquarie): **[112.8, -43.8, 153.8, -9.0]**.
- **Sanity places:** Sydney (-33.8688, 151.2093); Melbourne (-37.8136, 144.9631); University of
  Queensland, St Lucia (-27.4975, 153.0137); Bright, Victoria, a small town (-36.729, 146.960);
  postcode 6000 Perth (-31.9511, 115.8606; GeoNames) and 0800 Darwin (-12.461, 130.842) for the
  leading zero. (Coordinates other than the postcodes are from memory, not fetched.)

### One region or by state?

- **Data size is not the obstacle.** The whole-country OSM extract is 0.98 GB: smaller than the
  Netherlands' (1.65 GB) and Great Britain's (2.2 GB) already built as single regions. 61,845
  zones (GB has about 42,000) and 16.0 million addresses (the heaviest part: G-NAF is 1.7 GB
  zipped, 7.8 GB unzipped).
- **What argues for states:** (1) **time zones**: `transit.py` shifts every feed to one
  `region_tz` and uses one "arrive by 09:00"; in one region, 09:00 Sydney time is 06:00 in Perth
  in summer, so Perth, Adelaide, Brisbane and Darwin timetables would be read at the wrong hour;
  (2) drive-speed defaults differ (NT, WA 110); (3) every source splits cleanly by state: SEIFA has
  within-state ranks and deciles ready-made, G-NAF is one set of files per state, GTFS is one
  agency per state, openstreetmap.fr has state extracts, portals put the state in the URL; (4)
  nobody commutes between capitals (the nearest pair, Sydney and Canberra, are 3 hours apart);
  (5) builds and republishing stay small, as with US states.
- **What argues for one:** the owner's "whole countries" decision (2026-12-04); border towns
  (Canberra/Queanbeyan, Gold Coast/Tweed Heads, Albury/Wodonga) need a buffer otherwise; one
  entry in the region list instead of seven.
- **Suggestion: by state, seven regions, like US states**, each with a 30 to 50 km buffer over the
  border: **NSW with the ACT inside it** (OSM 309 + 21 MB; 20,090 SA1s; about 5.6 M addresses),
  **Victoria** (272 MB; 15,040), **Queensland** (219 MB; 12,073), **Western Australia** (127 MB;
  6,064), **South Australia** (75 MB; 4,164), **Tasmania** (58 MB; 1,401), **Northern Territory**
  (19 MB; 576). Use SEIFA's national deciles so the measure means the same in every state (or the
  state ones to match how GB ranks within nations: a choice to make once). If one region is
  preferred, the single change needed is a time zone per feed/zone for "arrive by".

## What could not be found or verified

- A published SA1 index that is both broad and free of protected characteristics (only IEO is clean).
- Small-area crime, national.
- A listings API open without approval; any portal accepting a drawn polygon in a URL; working
  fetches of REA, Domain, Homely, Allhomes, Flatmates, rent.com.au (all refused).
- Domain and REA map-bounds URL parameters (leads only).
- Keyless GTFS for Canberra's buses; coach operators' feeds.
- Licences of the Transperth, Adelaide Metro, Metro Tasmania, NT and Translink feeds (their pages were not read).
- G-NAF Core's download terms; view.com.au's terms of use and image host.
