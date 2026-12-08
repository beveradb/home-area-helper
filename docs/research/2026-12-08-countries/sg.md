# Singapore (`sg`): data sources, researched 2026-12-08

Everything below was fetched in this session unless marked **unverified**. Scratch files:
`docs/research/2026-12-08-countries/sg/`.

**How data.gov.sg downloads work (applies to every data.gov.sg dataset below).** There is no
stable file URL. Ask `GET https://api-open.data.gov.sg/v1/public/api/datasets/<datasetId>/poll-download`
(no key); the JSON's `data.url` is a signed S3 link (valid a short time) to the CSV or GeoJSON.
The unsigned S3 path returns 403. Without a key the API rate-limits after about 3 calls in 10
seconds (`TOO_MANY_REQUESTS … sign up for an API key for higher rate limits`): space the calls.
Catalogue: `GET https://api-production.data.gov.sg/v2/public/api/datasets?page=N` (561 pages of
10; its `query` parameter is ignored, so list everything and filter: 5,601 datasets on
2026-12-08). Metadata: `…/v2/public/api/datasets/<id>/metadata`.
Licence for all of it: **Singapore Open Data Licence version 1.0**
(`https://data.gov.sg/open-data-licence`, read): commercial and non-commercial use, copying,
redistribution and derivatives allowed; a conspicuous notice naming the source and linking the
licence is required; must not imply endorsement.

## 1. Neighbourhood measure

**There is no published small-area deprivation index for Singapore.** What exists:

- The academic SEDI / SAI indices (Earnest et al. 2015, `https://pmc.ncbi.nlm.nih.gov/articles/PMC4721458`,
  read): 2010 census, **32 planning areas only**, scores printed in the paper's tables, no
  dataset. Too coarse and too old. Its ingredients are a useful recipe (below).
- The "Singapore Housing Index" (`https://pmc.ncbi.nlm.nih.gov/articles/PMC8489093`, read): a
  building-level 1-7 score that is just the weighted average number of rooms per HDB block
  (private = 6, landed = 7), rebuilt from HDB Property Information. Code in a Colab notebook, no
  dataset. It confirms that dwelling type is the accepted open proxy for socio-economic status.

**So: an own index from Department of Statistics tables. The catch is what is published at
which level.** Checked against the full data.gov.sg catalogue (19 datasets with "Subzone" in
the name, 88 "Planning Area" tables for 2020/2025):

| Level | Areas | Published there (General Household Survey 2025 and Census 2020) |
|---|---|---|
| **Subzone** (URA Master Plan 2019) | 332 (280 have residents; 223 have 500 or more) | **type of dwelling**; floor area of residence (by age group); age group and sex; ethnic group and sex. Nothing else. |
| **Planning area** | 55 (tables list about 30 populated ones plus "Others") | household income from work / employment income, market income, personal income, highest qualification, labour force status, occupation, industry, tenancy, household size and structure, transport mode, travel time, language, literacy, marital status, religion (2020), difficulty in basic activities |

Income and education are **not** published below planning area (Tampines planning area holds
about 270,000 people). Subzone populations (GHS 2025): median 9,260, 10th percentile 30, 90th
38,070, largest 126,910. That is 3 to 10 times coarser than the brief's 500-3,000 target, but it
is the finest official statistical geography with any socio-economic variable.

**Recommended: a subzone index from dwelling type, validated against planning-area income.**

- Subzone dwelling table, GHS 2025 (newest): dataset `d_59f9cd511cc4ba054f4007f9c3bbe405`
  "Resident Population by Planning Area/Subzone of Residence and Type of Dwelling (General
  Household Survey 2025)", CSV, 17.8 kB, 389 lines (1 total + 55 planning-area rows ending
  "- Total" + 332 subzone rows). Columns: `Number` (the area name), `Total`,
  `HDBDwellings_Total`, `HDBDwellings_HDB1_and2_RoomFlats1`, `HDBDwellings_HDB3_RoomFlats`,
  `HDBDwellings_HDB4_RoomFlats`, `HDBDwellings_HDB5_RoomandExecutiveFlats`,
  `CondominiumandOtherApartments`, `LandedProperties`, `Others`. Counts of residents, rounded to
  10; `-` means nil. Source table: `https://tablebuilder.singstat.gov.sg/table/CT/C020125` (not fetched).
- The same for Census 2020: `d_7f243956483d5901f237e6f87b096636` (17.7 kB; column names differ
  slightly: `HDBDwellings_1_and2_RoomFlats1`, `CondominiumsandOtherApartments`).
- Floor area by subzone, GHS 2025: `d_10013e9a09698e0d6b3607b992f2f53a` (151 kB; columns
  `<band>_<agegroup>` such as `60sqm_Total`, `60_80sqm_Total`: use only the `_Total` columns, the
  rest are age bands).
- Planning-area tables to validate against (all GHS 2025, tiny CSVs, 32 lines):
  household employment income `d_f399acf41f283bc8d666880f31fe1d84` (columns `Total`,
  `NoEmployedPerson`, `Below_1_000` … `35_000andOver`); highest qualification
  `d_6ba57fb4cc8505f555cdfa04fa4466f2` (`BelowSecondary` … `University`); tenancy
  `d_b8a69e1cd91cd8504ee350d4e951889c` (`Owner_Occupied`, `Rented`); labour force status
  `d_b62044d14a936c751462233bda9b3fbf` (listed in the catalogue, not downloaded).
- **Trial run in this session:** a dwelling score (1-2 room = 1 … 5-room/executive = 4, condo = 5,
  landed = 6, weighted by residents) aggregated to the 29 planning areas with data correlates
  with the share of working households earning S$15,000 or more a month at **Spearman 0.74**, and
  with the university-graduate share at 0.46 (young graduates live in new HDB towns). Usable as a
  "housing affluence" measure; it must not be called a deprivation index.
- Direction: we would define it (higher = more affluent, to match "10 = least deprived"). Ranks or
  deciles are ours to compute over the 223-280 populated subzones. Subzones with under about 500
  residents (industrial estates, islands, the airport) should carry no score.
- **Protected characteristics:** dwelling type and floor area are clean. Do **not** use the other
  two subzone tables (ethnic group; age and sex), nor, at planning-area level, language, literacy
  language, religion, marital status, household structure, or difficulty in basic activities.
  Income, qualification, labour force status, occupation, tenancy are clean but only at planning area.

**A finer ingredient that is open: HDB block data** (about 77% of residents live in HDB flats).
- HDB Property Information, `d_17f5382f26140b1fdae0ba2ef6239d2f`, CSV, 948 kB, 13,392 blocks.
  Columns: `blk_no, street, max_floor_lvl, year_completed, residential, commercial, …,
  bldg_contract_town, total_dwelling_units, 1room_sold, 2room_sold, 3room_sold, 4room_sold,
  5room_sold, exec_sold, multigen_sold, studio_apartment_sold, 1room_rental, 2room_rental,
  3room_rental, other_room_rental`. The `*_rental` columns are HDB's public rental flats, the
  standard marker of low income in Singapore research. Updated 2026-10-08.
- HDB Existing Building, `d_16b157c52ed637edd6ba1232e026258d`, GeoJSON, 57.5 MB, 13,509 polygons,
  WGS84. Properties: `BLK_NO, ST_COD, ENTITYID, POSTAL_COD, …`. Gives each block a footprint and
  postal code (join to Property Information on block number + street; `ST_COD` is a street code,
  so the join needs a street-name lookup: not tested).
- Resale flat prices from Jan 2017, `d_8b84c4ee58e3cfc0ece0d773c8ca6abc`, CSV, 24.4 MB, 246,509
  rows to 2026-11. Columns: `month, town, flat_type, block, street_name, storey_range,
  floor_area_sqm, flat_model, lease_commence_date, remaining_lease, resale_price`.
- Renting Out of Flats from Jan 2021, `d_c9f57187485a850908655db0e8cfe651`, CSV, 10.7 MB,
  218,650 rows to 2026-11. Columns: `rent_approval_date, town, block, street_name, flat_type, monthly_rent`.
- With these a block- or street-block-level measure (share of public rental flats, room mix,
  price per m²) is possible for HDB estates; private condos and landed streets would take the
  subzone value. More work; the subzone index is the quick route.
- Private-home transactions and rents by project come from the URA Data Service API, which needs
  a registered access key: not usable keyless.

**Crime:** only "Selected Major Offences Recorded By Neighbourhood Police Centre, Annual"
(`d_5767147db6e5b4c4cfa874db132fef39`, listed, not downloaded): about 35 NPC areas, far too coarse.

**Boundaries.** URA "Master Plan 2019 Subzone Boundary (No Sea) (GEOJSON)",
`d_8594ae9ff96d0c708bc2af633048edfb`, GeoJSON, 3.18 MB, **332 polygons, WGS84** (lon/lat, no CRS
member). Properties: `SUBZONE_NO, SUBZONE_N` (name, upper case), `SUBZONE_C` (code, e.g. `BMSZ12`),
`PLN_AREA_N, PLN_AREA_C, REGION_N, REGION_C, CA_IND`. **The join is by name:** the statistics
tables have only names ("Ang Mo Kio Town Centre"); upper-cased they match `SUBZONE_N` for all
332 rows of both the 2025 and 2020 tables (tested, no misses, no duplicate names). Both surveys
state they use Master Plan 2019 areas. Master Plan 2025 has planning-area and region boundaries
in the catalogue (`d_2cc750190544007400b2cfd5d7f53209`, `d_4ce0038f7ac689652350bb91b7fb92ed`) but
**no 2025 subzone file**; not needed. Planning areas 2019: `d_4765db0e87b9c86336792efe8a1f7a66` (listed, not downloaded).

## 2. Addresses

- **No open bulk national address register.** The register is SLA's OneMap. Its search API
  (`https://www.onemap.gov.sg/api/common/elastic/search?searchVal=…`) and reverse geocoder now
  return **401 Unauthorized without a token** (tested); a token needs a free account. Ruled out by
  the brief's rule (login).
- **OpenStreetMap is good here: use it.** From the openstreetmap.fr extract of 2026-12-07, clipped
  to the subzone polygons: **166,435 objects with `addr:housenumber`, 160,898 with number and
  street**, 125,182 building ways. OneMap's last public dump held 141,726 address records
  (121,361 distinct postal codes), so OSM's building-level address coverage is of the same order
  as the register (no exact match rate computed). HDB blocks are tagged with the block number as
  the house number ("123", "338B"), which matches how people write them.
- Community dump of OneMap, for reference or as an answer key:
  `https://raw.githubusercontent.com/xkjyeah/singapore-postal-codes/master/buildings.json`
  (57.2 MB JSON, 141,726 records; fields `ADDRESS, BLK_NO, BUILDING, ROAD_NAME, POSTAL,
  LATITUDE, LONGITUDE, X, Y` (SVY21), `SEARCHVAL`). Data scraped 2017-2020 (last data commit
  2020-01), so it lacks six years of new blocks. The repo states the data is under OneMap's Open
  Data Licence; the repo has no licence of its own.
- HDB blocks only: the HDB Existing Building file above (13,509 blocks with postal code, current
  to 2026-11) is an official, current address source for public housing.

## 3. Postcodes

- Format: **6 digits, one per building** (first two digits are the postal sector; "Singapore 560123").
  People search by postal code constantly; it identifies a building.
- **GeoNames `https://download.geonames.org/export/zip/SG.zip`** (200, 765 kB): **121,154 rows,
  121,135 distinct full 6-digit codes**, each with a street name and a point; CC BY 4.0. Checked
  against OSM: of 28,392 distinct postcodes in OSM, 25,964 are in GeoNames, at a **median 20 m**
  from OSM's object (90th percentile 56 m, 99th 186 m). 2,428 OSM codes are not in GeoNames: it is
  a snapshot of about 2020 (the count matches the community OneMap dump), so recent buildings are missing.
- Top up with **OSM `addr:postcode`** (63,350 objects, 28,362 distinct valid codes: only about 23%
  of all codes, so OSM alone is not enough) and **HDB Existing Building** (`POSTAL_COD` for every
  current HDB block). Together: GeoNames as the base, HDB and OSM for what was built since.
- SingPost publishes no open file (not searched further).

## 4. Public transport timetables

- **No official GTFS.** LTA DataMall's static-data page
  (`https://datamall.lta.gov.sg/content/datamall/en/static-data.html`, 200) offers facts-and-figures
  zips, no GTFS. The DataMall API (`datamall2.mytransport.sg/ltaodataservice/…`: BusStops,
  BusRoutes with first/last buses, BusServices with peak and off-peak headways) **needs an
  AccountKey** (free registration); without one the endpoint answered 404.
- **Mobility Database: 2 active feeds for SG.**
  - `mdb-1076`, unofficial, by RushOwl from LTA data: `https://cdn.rushowl.app/rushtrail-app/gtfs-feed/gtfs-feed-lta.zip`
    (200, **7.04 MB**, keyless; mirror `https://files.mobilitydatabase.org/mdb-1076/latest.zip`, same
    size). 5 agencies (SMRT, SBST, LTA, GAS, TTS), 558 routes (545 bus, 13 rail/LRT), 5,251 stops,
    1,772 trips, **frequency-based** (`frequencies.txt` 7,545 rows, one template trip per pattern),
    calendar 2012-2099, no licence stated. **Stale: `Last-Modified` 2021-12-08.** It has Thomson-East
    Coast stage 1 (TE1 Woodlands North) but not Maxwell (2022) or anything later; no Punggol Coast,
    no bus changes for five years. Note its transfers file is misnamed `transfer.txt`.
  - `mdb-2938` Mandai Wildlife Reserve shuttle (`https://www.mandai.com/content/dam/mandai/misc/gtfs.zip`, not fetched).
- **Fresh, keyless bus network (no headways): busrouter.sg data** (`github.com/cheeaun/sgbusdata`,
  MIT licence for the repo, pushed 2026-12-02, rebuilt from LTA by a scheduled action):
  `https://data.busrouter.sg/v1/stops.min.json` (317 kB, 5,210 stops: lon, lat, name, road),
  `services.min.json` (257 kB, 605 services with their stop sequences per direction),
  `routes.min.json` (291 kB, encoded polylines), `firstlast.min.json` (893 kB: first and last bus
  per stop and service for weekdays, Saturdays, Sundays). All returned 200. It has no headways.
  LTA's own keyless XML that it reads: `https://www.lta.gov.sg/map/busService/bus_stops.xml` (200).
- **What a build would need:** bus stop sequences and first/last times from busrouter.sg (fresh),
  headways either from the 2021 feed's `frequencies.txt` (old but the pattern holds) or from
  DataMall BusServices with a free key (Andrew would need to register: a key, so outside the
  brief's keyless rule). **Rail (MRT/LRT) has no fresh keyless timetable source**: station
  positions from OSM or the URA "Master Plan 2025 Rail Station" layers; headways are published
  only as ranges on operator pages (2-3 minutes peak, 5-7 off-peak; not fetched). Travel times
  between stations would have to come from the 2021 feed for old lines and be estimated for new
  ones. Honest status: **public transport for Singapore needs a hand-built frequency feed.**
- Transitland: its website answered 403 to curl (not pursued). No FlixBus. Cross-border buses to
  Johor Bahru (Causeway Link, 160/170/950) are partly in the LTA data.

## 5. Homes

Ladder results:

1. **Official API with a free tier: none found.** HDB resale *transactions* and rental
   *approvals* are open (section 1) but they are records of past deals, not homes on the market.
   URA's API (private transactions, rentals) needs a registered key and is also past deals.
   - **HDB Flat Portal (`https://homes.hdb.gov.sg/home/finding-a-flat`)**: the government's own
     resale-flat listing service, a map search open without login. Its JS bundle (read:
     `/home/landing/assets/index-JOc3aSMx.js`, `FindAFlat-CgRf1G3y.js`) calls
     `POST https://api.homes.hdb.gov.sg/flatback/public/v1/map/getCoordinatesByFilters` with a JSON
     body of `location`, `coordinates: [x, y]`, `range` (a radius), `town`, `flatType`,
     `priceRangeLower/Upper`, `remainingLeaseRangeLower/Upper`, `modeOfSale`, `fullResult`, and
     `?sort=`. (The body also has `ethnicGroup` and `citizenship` fields, for quota eligibility:
     never send them.) **One direct POST from curl returned 403 with an empty body: stopped there.**
     Sale only (HDB resale and new flats), no rentals, no private homes. Deep link to a listing:
     `https://homes.hdb.gov.sg/home/resale/<listingId>` (from the bundle, unverified).
2. **Portals and whether search can be fetched** (one request each from the Mac with a browser
   User-Agent, 2026-12-08):
   - **PropertyGuru** (`propertyguru.com.sg`, the largest): **403, Cloudflare "Just a moment"**. Stopped.
   - **99.co**: **403, Cloudflare challenge**. Stopped.
   - **SRX** (`srx.com.sg`): 403 Cloudflare. **EdgeProp** (`edgeprop.sg`): 403 Cloudflare.
     **Carousell** (`carousell.sg/categories/property-102/`): 403 Cloudflare. All stopped.
   - **PropNex** (`https://propnex.com/rent/condo`, the largest agency's own site): **200** to plain
     curl, server-rendered (Next.js), paged (`?page=N&market=residential`; 163 pages of condo
     rentals). List pages carry no coordinates; a listing page
     (`https://propnex.com/listing/for-rent-<slug>-<id>`, 200) carries
     `nearbyCenter: {lat, lng}`, title, address, district. Filters are district, MRT, school: **no
     bounding box or polygon**. Scraping it for a drawn area would mean walking districts and
     opening each listing: poor fit, one agency's stock only.
   - ERA (`era.com.sg`), Huttons, OrangeTee, Mogul.sg, Ohmyhome, rentinsingapore.com.sg: home
     pages answered 200; their search pages were not examined.
   - Conclusion: **no portal with a fetchable bounds/polygon search was found.** The two that
     matter (PropertyGuru, 99.co) refuse automated fetches outright. Whether the listings
     service's other transports (Firecrawl, a Singapore proxy) may be used on them is Andrew's
     call; nothing was tried.
3. **Drawn area in a shareable URL: unverified, needs a check by hand in a normal browser.**
   99.co has a map search and (from memory) a draw tool. A web search's snippet of a 99.co article
   confirms that 99.co rent-search links carry `query_coords`, `radius_max` and `map_bounds`
   parameters (e.g. an HDB rental search with a 1,000 m radius round a point); the exact string was
   not retrievable because 99.co blocks fetches.
4. **Templates (all unverified, to test by hand):**
   - 99.co, point and radius: `https://www.99.co/singapore/rent?query_coords=<lat>,<lng>&radius_max=<metres>&map_bounds=<lat1>,<lng1>,<lat2>,<lng2>&zoom=<z>`
     (and `/singapore/sale?…`). Parameter names seen in a search snippet; order and the need for
     `query_type`/`query_ids` not confirmed.
   - PropertyGuru: no coordinate parameters could be confirmed (a search for `center_lat` /
     `center_long` found nothing). What indexed URLs show is path-style place filters:
     `https://www.propertyguru.com.sg/property-for-rent/at-<building-slug>-<id>`, `…/in-<district-slug>-d<NN>`,
     `…/near-<line><n>-<station>-mrt-station-<id>`, plus `/with-3-bedrooms`, `/priced-under-3k-sgd`.
     A link builder would need a lookup from our area to PropertyGuru's MRT-station or district ids.
   - Fallback that always works: 99.co and PropertyGuru place pages by planning area or MRT
     station name (e.g. `https://www.99.co/singapore/rent/<area-slug>`, seen in search results as
     `/singapore/rent/None/pasir-ris`: the exact form is unverified).
   - **Postal-code or MRT links are the natural Singapore fallback**: every listing names its
     district (D01-D28) and nearest MRT; neither portal's link format for them was verifiable here.

**Status against "no region ships without homes": not met by research alone.** The next step is a
by-hand browser session on 99.co and PropertyGuru (does a drawn area or `map_bounds` survive in
the URL?), and a decision on whether the listings service may read them through its other transports.

## 6. OpenStreetMap specifics

- Extract: **`https://download.openstreetmap.fr/extracts/asia/singapore-latest.osm.pbf`** (200,
  **38.2 MB**, dated 2026-12-07; it reaches a little into Johor and the Riau islands: clip to the
  box). Geofabrik has no Singapore-only file:
  `https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf` (200, 254 MB).
- `admin_level` as found in the extract (counted from its boundary relations): **2** the country,
  **5** the five regions (Central, East, North, North-east, West), **6** planning areas (57
  relations; 55 official), **7** subzones (331). There is no level 4 or 8. People write the
  estate or planning area after a place ("…, Tampines") or just "Singapore" and the postal code:
  suggest `AdminAreas((2, 6, 7), show_level=6, home="Singapore")` (not built).
- Drives on the **left**. Speed limits: 50 km/h default on roads, 70-90 on expressways (80-90
  typical), 40 in school and silver zones, 50-80 in tunnels. `maxspeed` is tagged numerically in
  km/h; counts on highways in the extract: 50 (45,310), 40 (13,064), 60 (12,581), 70 (5,504), 90
  (1,139), 80 (530). No `SG:urban`-style values appear among the common ones. A profile: 50
  urban default, 90 motorway, 70 trunk.
- Time zone: `Asia/Singapore` (UTC+8, no daylight saving).
- Language: English throughout (names also carry `name:zh`, `name:ms`, `name:ta`). **Number before
  the street**, English style. Address forms to handle: "Blk 123 Ang Mo Kio Ave 3", "123 Ang Mo
  Kio Avenue 3 #05-67 Singapore 560123" (`#floor-unit`), "Block 123", "S(560123)", "Singapore
  560123". Drop "Blk"/"Block" before the number, drop `#..-..` units.
- Street words and their heavy abbreviations (official ones, used in HDB data: "BEDOK STH AVE 1",
  "BT BATOK WEST AVE 9"): Ave = Avenue, Rd = Road, St = Street, Dr = Drive, Cres = Crescent, Cl =
  Close, Ctrl = Central, Nth/Sth = North/South, Bt = Bukit, Jln = Jalan, Lor = Lorong, Kg =
  Kampong, Tg = Tanjong, Upp = Upper, Pk = Park, Pl = Place, Ter = Terrace, Hts = Heights, Gdns =
  Gardens, Sq = Square, C'wealth = Commonwealth, Toa Payoh "Lor 1". **Malay generics come first**
  ("Jalan Besar", "Lorong 6 Toa Payoh", "Lengkok Bahru"): `GENERIC_STREET`/`STREET_WORDS` need
  Jalan/Jln, Lorong/Lor, Lengkok, Persiaran, Taman, Bukit/Bt, Kampong/Kg, Tanjong/Tg.
- Many numbered streets share a stem ("Ang Mo Kio Avenue 1" … "Avenue 10", "Tampines Street 11"
  … "Street 96"): the trailing number is part of the street name, not a house number.

## 7. Bounding box and sanity places

- Extent of the subzone polygons: 103.6057, 1.1587, 104.0885, 1.4708. **Box: `[103.59, 1.15,
  104.10, 1.48]`** (leaves out Pedra Branca at 104.41 E; includes a sliver of Johor Bahru's
  waterfront: clip to Singapore or accept it. Commuters from Johor Bahru exist, but Malaysia is
  another region.)
- Sanity places: **Tampines** (town, about 1.353, 103.945); **Jurong East** (town, 1.333, 103.742);
  **National University of Singapore, Kent Ridge** (1.2966, 103.7764; postal 119077 is Lower Kent
  Ridge Road in GeoNames at 1.2968, 103.7795); **Changi Village** (small, far east, 1.389,
  103.988); **postcode 018956** (10 Bayfront Avenue, Marina Bay Sands: GeoNames 1.2824, 103.8584);
  extra: 238801 (ION Orchard, 1.3042, 103.8318), 529510 (Tampines Central 5).

## Not done

- No table was fetched from SingStat's Table Builder itself (only the data.gov.sg copies).
- The HDB block join (Property Information to Existing Building) was not tested.
- No exact match rate of OSM addresses against a register.
- No rail timetable source found; operator headway pages not read.
- Portal URL templates (rungs 3 and 4) are all unverified: every major portal blocked fetches.
- Search pages of ERA, Huttons, OrangeTee, Mogul, Ohmyhome not examined.
- Schools: not researched (catalogue has pre-school and kindergarten locations only).
