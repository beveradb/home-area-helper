# Northern Ireland (`nir`): data sources

Researched 2026-12-08. "Verified" means fetched in this session with curl (or the tool named).
Scratch files: `docs/research/2026-12-08-countries/nir/`.

Headline: the data side is easy (an official index with a crime domain, at two area sizes, with
boundaries, all OGL). Two things are not: **Rightmove and OnTheMarket accept the drawn-area link
for Belfast but hold almost no Northern Ireland homes**, and Translink publishes timetables as
TransXChange, not GTFS.

## 1. Neighbourhood measure

### 1a. NIMDM 2017 (Northern Ireland Multiple Deprivation Measure)

- Publisher: NISRA. Still the official measure: NISRA's deprivation page says it is only seeking resources for exploratory work on an update for the 2021 Census and new geographies (search result, 2026; no date announced).
- Dataset record (verified via the CKAN API at `admin.opendatani.gov.uk`): "Northern Ireland Multiple Deprivation Measures 2017", **UK Open Government Licence**.
- Files (all verified, downloaded):
  - Super Output Areas: `https://admin.opendatani.gov.uk/dataset/e202fde9-7f0b-4d88-8711-e18a8817cff8/resource/60f31f62-53e7-424c-8fb5-d3b1c66ea277/download/nimdm2017-soa.csv`, 375 kB, **890 rows**, 93 columns.
  - Small Areas: `.../resource/b29fa439-a314-4573-889e-648d3a118691/download/nimdm2017-sa.csv`, 466 kB, **4,537 rows**, 15 columns.
  - Variable list: `.../resource/a73471bf-7047-4d34-9542-8d7eea92ae46/download/nimdm2017-variables.csv`, 8 kB.
- Form: **ranks, 1 = most deprived** (out of 890 or 4,537), plus percentages and rates for the indicators at SOA level. No deciles or scores: rank to decile ourselves (`rank_to_decile` in `zones/canonical.py` already does this).
- SOA columns: `SOA2001` (key), `SOA2001name`, `LGD2014code`, `LGD2014name`, `UR2015`, `MDM_rank`, and seven domains with their indicators:
  - `D1_Income_rank`, `Income_perc` (share of people in households under 60% of the NI median); also `Income_child_*`, `Income_65_*`.
  - `D2_Empl_rank`, `Empl_perc`.
  - `D3_Health_rank` ("Health Deprivation and Disability") with `PD`, `PB`, `Canc`, `EA`, `LBW`, `Dental`, `Presc`, `LTHP`, `Mental` ranks and ratios.
  - `P4_Education_rank` with `Pr_SEN`, `Pr_abs`, `PP_GCSE`, `PP_NEETs`, `PP_HE`, `PP_SEN`, `PP_Abs`, `WA_LQ`.
  - `P5_Access_rank` with `TT_priv_rank`, `TT_publ_rank`, `Broadband_rank`.
  - `D6_LivEnv_rank` with sub-domains `D6a_Qual_rank` (unfit, disrepair, energy), `D6b_Access_rank` (overcrowding, adaptations), `D6b_Outdoor_rank` (local area problems, road defects, collisions, flood risk).
  - **`D7_CD_rank` Crime and Disorder**, with `D7a_Crime_rank` (`Violent_rate`, `Burglary_rate`, `Theft_rate`, `Veh_crime_rate`, `Drim_Dam_rate`, per 1,000 people) and `D7ab_Disorder_rank` (`Delib_fire_rate`, `ASB_rate`).
- Small Area columns: `SA2011` (key), `SOA2001name`, `MDM_rank`, `D1_Income_rank`, `Income_perc`, `D2_Empl_rank`, `Empl_perc`, `D3_Health_rank`, `P4_Education_rank`, `P5_Access_rank`, `D6_LivEnv_rank`, `D7_CD_rank`. The seven domain ranks and the overall rank, no indicators.
- Size of areas: SOAs average about 2,100 people (like England's LSOAs); Small Areas about 400.
- **Protected characteristics:**
  - Clean: Income (D1, whole population), Crime and Disorder (D7), Access to Services (P5), and Living Environment's housing-quality and outdoor sub-domains.
  - Flag: `Income_child_*` and `Income_65_*` are age-specific cuts (supplementary columns, not the domain: leave them out). Health domain is "Health Deprivation and Disability" and includes `LTHP` (long-term health problem or disability) and a physical-health benefit ratio. Education includes special educational needs (`Pr_SEN`, `PP_SEN`). Living Environment's `Adapt` is "population with disability without adaptations". Employment counts people on incapacity-type benefits (as England's does).
  - This is the same family of index as England's IMD, which the GB region already uses by domain, so the same treatment applies. `MDM_rank` blends all seven.

### 1b. Boundaries (NISRA, OGL)

- Super Output Areas 2001 (verified, downloaded): `https://admin.opendatani.gov.uk/dataset/678697e1-ae71-41f3-abba-0ef5f3f352c2/resource/80392e82-8bee-42de-a1e3-82d1cbaa983f/download/soa2001.json`, GeoJSON, **85.8 MB**, 890 polygons. Properties `SOA_CODE`, `SOA_LABEL`. **`SOA_CODE` matched all 890 `SOA2001` values.**
- Small Areas 2011 (verified, downloaded): `https://admin.opendatani.gov.uk/dataset/519e5019-6726-445d-8821-12d88f164c1e/resource/b64d8909-883e-42b1-bc79-50dc43f6769e/download/sa2011.json`, GeoJSON, **141.7 MB**, 4,537 polygons. Properties `SA2011`, `SOA2011`, `X_COORD`, `Y_COORD`, `Hectares`. **`SA2011` matched all 4,537.**
- **CRS: Irish Grid (EPSG:29902), with no `crs` member in the files** (coordinates like 315795, 380324). Reproject explicitly; a reader that assumes WGS84 will fail.
- Both are full resolution and heavy: simplify.
- The shapefile links in the catalogue records (`https://www.nisra.gov.uk/sites/nisra.gov.uk/files/publications/SOA2011_Esri_Shapefile_0.zip`, `.../SA2011_Esri_Shapefile.zip`) return **404**. Use the GeoJSON.
- The download host answers GET only: a HEAD on the redirected storage URL gives 403.

**Recommendation:** Small Areas (4,537) for the map, with the seven domain ranks; SOA file only if indicator detail (crime rates) is wanted.

## 2. Addresses

- **No open register.** Land & Property Services' Pointer is licensed. OpenDataNI has only street names and place names ("OSNI OpenData - Gazetteer - Streetnames" and "Place Names", OGL, CSV; seen in the catalogue, not downloaded). OpenAddresses has no `gb` or `ie` folder (checked).
- OSM will be used. Island-wide OSM has 494,423 `addr:housenumber` objects against roughly 2.9 million dwellings (about 17%); no Northern Ireland-only count was found.

## 3. Postcodes

- Format: UK postcodes, all in the `BT` area (`BT7 1NN`); 80 districts.
- **ONS Postcode Directory (best data):** November 2026 edition, `https://www.arcgis.com/sharing/rest/content/items/c30935856807445cb57da840abf54b29/data` (verified by HEAD: `ONSPD_NOV_2026.zip`, **254 MB**, whole UK).
  - The live table (`https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/Online_ONS_Postcode_Directory_Live/FeatureServer/0`, verified) has **50,148 BT postcodes, 49,337 with coordinates**. Columns `PCDS`, `DOTERM`, `LAT`, `LONG`, `EAST1M`, `NORTH1M` (Irish Grid for BT), and, usefully, `OA11CD` (= the Small Area 2011 code, e.g. `N00001022`) and `LSOA01CD` (= the SOA code, e.g. `95GG12S4`).
  - **Licence, from `https://www.ons.gov.uk/methodology/geography/licences` (verified):** "If you also use the Northern Ireland data (postcodes starting with 'BT'), you need a separate licence for commercial use direct from Land and Property Services. We only issue a Northern Ireland End User Licence (for internal business use only) with the data." So BT rows are not OGL. No login or key is needed to download.
- **GeoNames (fallback):** `https://download.geonames.org/export/zip/GB_full.csv.zip` (verified, 15 MB; 1,839,678 rows) holds **48,990 full BT postcodes**, all accuracy 6. CC BY 4.0 as GeoNames states it; where GeoNames got BT coordinates is not stated.
- Code-Point Open (what the GB region uses) does not cover BT, as the lead said: not re-checked.

## 4. Public transport

- **No GTFS.** Translink is not in the Mobility Database catalogue (checked `feeds_v2.csv`; only Beryl bike share for Belfast), and no official static GTFS turned up in search.
- Translink publishes **TransXChange 2.4** on OpenDataNI, OGL, no login (all three verified and downloaded; GET only):
  - Metro and Glider (Belfast): `https://admin.opendatani.gov.uk/dataset/6d9677cf-8d03-4851-985c-16f73f7dd5fb/resource/f2c58049-7ca9-4576-b3bd-1b3d8a8674e0/download/metro-and-glider-txc-11th-nov-26.zip`, 1.7 MB (one 101 MB XML), valid 2026-11-12 to 2027-06-30.
  - Ulsterbus and Goldliner: `https://admin.opendatani.gov.uk/dataset/c1acee5b-a400-46bd-a795-9bf7637ff879/resource/291cbb54-7bb3-4df7-8599-0c8f49a20be6/download/combined-ulsterbus-and-goldliner-txc-11th-nov-26.zip`, 4.4 MB (two XML files, 156 MB).
  - NI Railways and Enterprise: `https://admin.opendatani.gov.uk/dataset/e41b1057-b0bd-4419-95eb-77057c8ad6b0/resource/ff8c5dd8-dcfd-4141-a270-df242f114215/download/nir-and-enterprise-10-sept-26.zip`, 111 kB (5.6 MB XML), **valid only 2026-09-10 to 2026-12-13**: about to expire, so expect a new file.
  - Stops carry `Longitude`/`Latitude` inline (2,090 stop points in the Metro file, 115 in rail), so no separate stop file is needed.
  - **The file names carry dates and the resource URLs change with each upload**: discover the current file through `https://admin.opendatani.gov.uk/api/3/action/package_search?q=translink` rather than fixing URLs.
- So the region needs a TransXChange-to-GTFS step (an existing converter, or our own reader). `gtfsni` on PyPI is an unofficial generator for Translink (search result only, not tried).
- The Republic's national GTFS (`https://www.transportforireland.ie/transitData/Data/GTFS_All.zip`, CC BY 4.0, 187 MB, see `ie.md`) has 252 stops in a rough NI box (Belfast Grand Central, Derry bus station): cross-border coaches only.
- BODS (the GB bus feed) covers Great Britain only, per the repo's own notes. FlixBus GB (`gtfs_generic_gb.zip`, in the catalogue): not checked for NI stops.
- Translink's API (`https://www.translink.co.uk/api`, listed on OpenDataNI) is a journey-planner API: not looked at.

## 5. Homes

### The GB portals do not cover Northern Ireland (tested)

I built the same drawn-area links the GB region uses (`engine/src/portals.ts`) for two boxes and fetched them with curl:

| Area | Rightmove for sale | Rightmove to rent | OnTheMarket for sale | OnTheMarket to rent |
|---|---|---|---|---|
| South and west Belfast (-5.99, 54.56 to -5.87, 54.62) | 1 | not fetched | 1 | not fetched |
| Greater Belfast (-6.10, 54.50 to -5.75, 54.70), about 600,000 people | **5** | **2** | **2** | **3** |

- Rightmove: `https://www.rightmove.co.uk/property-for-sale/find.html?locationIdentifier=USERDEFINEDAREA^{"polylines":"<encoded>"}` returned 200 with `resultCount` in the page data. The one listing in the small box was from an English "covering nationwide" agent.
- OnTheMarket: `https://www.onthemarket.com/for-sale/property/uk/?polygons0=<encoded>&view=map-list` returned 200; same listing.
- Zoopla: `https://www.zoopla.co.uk/for-sale/map/property/uk/?…&polyenc=<encoded>` returned **403 (Cloudflare "Just a moment")**. Not tested further.
- **Conclusion: the polygon links work mechanically but would show an almost empty map. Do not offer Rightmove or OnTheMarket for this region.** Zoopla unknown.

### Northern Ireland's own portals

- **PropertyPal** (the main one; it describes itself as covering "Northern Ireland and Ireland, with especially strong coverage in Northern Ireland").
  - `https://www.propertypal.com/property-for-sale/belfast`: **403, Cloudflare challenge**. Stopped.
  - It publishes `https://www.propertypal.com/llms.txt` (verified, 13 kB), which documents a search URL for agents to build:
    `https://www.propertypal.com/search?pt=residential&st=sale|rent&q=<place or phrase>&min=<price>&max=<price>&minbeds=<n>&maxbeds=<n>`
    (`pt`: residential, commercial, land, auctions, newhomes, student). "The site will interpret the parameters and then normalise the request into the most appropriate friendly search URL."
  - This is a **place-name link, not coordinates**: `q` takes a town, area or county. No latitude/longitude, radius, box or polygon parameter is documented. Its help pages describe a draw tool on the map (search results); how a drawn shape appears in the URL is unknown.
  - The same file asks crawlers to avoid "map endpoints … internal APIs" and not to build "a competing property portal [or] bulk property database"; `robots.txt` (verified) disallows `/search`, `/map/*`, `/wapi/*` for general crawlers and allows everything for `Claude-User` and `ChatGPT-User`.
- **PropertyNews:** `https://www.propertynews.com/property-for-sale/belfast`: **403, Cloudflare challenge**. Stopped.

### Ladder

1. Official API: none found. (Daft's partner API has a `country` value `ni`, but keys are for advertisers: see `ie.md`.)
2. Scraping on demand: PropertyPal is the only source with real coverage, and it is behind Cloudflare. It needs the listings service's proxy transports and the owner's explicit yes. Endpoint shapes unknown (nothing could be loaded).
3. Drawn-area links: Rightmove and OnTheMarket take them but have no stock. PropertyPal: unknown.
4. Rough links, the only thing ready today: PropertyPal's documented `/search?pt=residential&st=…&q=<nearest town>`. This needs a **place name** placeholder; the repo's `roughLink` templates fill `{lat}`, `{lon}`, `{km}` and box values, so a `{place}` value (the nearest town to the area's middle) would have to be added. Documented by the site, not test-loaded (403 to curl; a browser should open it).

## 6. OSM specifics

- Extracts (verified by HEAD):
  - Geofabrik, whole island: `https://download.geofabrik.de/europe/ireland-and-northern-ireland-latest.osm.pbf`, **420 MB**. There is no Geofabrik NI-only file (404).
  - openstreetmap.fr, NI only: `https://download.openstreetmap.fr/extracts/europe/united_kingdom/northern_ireland-latest.osm.pbf`, **93 MB**.
  - Use the whole-island file clipped to the box: Derry, Strabane, Enniskillen and Newry commute across the border, and the GB extract does not include NI.
- `admin_level` (OSM wiki UK row, read with WebFetch; the wiki text gave the cells in order without level numbers, so confirm against the extract): Northern Ireland itself at 4; a level "reserved for compatibility with counties in Ireland"; local government district; electoral division; townland (probably 6, 8, 9, 10). People write the **county** ("Bangor, County Down") or just the town; the 11 districts are rarely used in addresses. Whether the six counties are mapped as admin boundaries needs checking in the extract.
- Speed limits, **mph**, as Great Britain: 30 restricted (built-up), 60 single carriageway, 70 dual carriageway and motorway. `maxspeed` values carry ` mph`. The GB road profile should apply unchanged.
- Time zone: `Europe/London`.
- English street types; house number before the street. Rural addresses often use townland names.

## 7. Bounding box and sanity places

- `[-8.2, 54.0, -5.4, 55.35]` (includes Rathlin; takes in parts of Donegal, Monaghan, Cavan and Louth).
- Belfast 54.5973, -5.9301; Derry/Londonderry 54.9966, -7.3086; Queen's University Belfast 54.5844, -5.9342; Ballycastle, Co. Antrim 55.2050, -6.2390; postcode `BT7 1NN` (in the ONS directory, Belfast district N09000003, Small Area `N00001022`).

## What is missing

- A portal with Northern Ireland stock that can be fetched or linked by area: PropertyPal blocks plain requests and documents only place-name links.
- GTFS (conversion from TransXChange needed), and a current rail file after 2026-12-13.
- Open addresses.
- An open licence for BT postcode coordinates (ONS: internal use only; GeoNames is the open-labelled fallback).
- The index is from 2017 on 2001/2011 geographies; no replacement is scheduled.
