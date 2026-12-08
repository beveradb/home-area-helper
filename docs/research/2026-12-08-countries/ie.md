# Ireland (Republic, `ie`): data sources

Researched 2026-12-08. "Verified" means fetched in this session with curl (or the tool named).
Scratch files: `docs/research/2026-12-08-countries/ie/`.

Headline: the lead "Small Area scores need a licence" is out of date in practice. Pobal's own
ArcGIS Online account now serves the 2022 index for all 18,919 Small Areas from a public
endpoint, with geometry. It carries no licence statement, and the composite has two
protected-characteristic ingredients (age dependency, lone parents), so there is a choice to make.

## 1. Neighbourhood measure

### 1a. Pobal HP Deprivation Index 2022, Small Area level (recommended to look at first)

- Publisher: Pobal (authors Trutz Haase and Jonathan Pratschke), from Census 2022.
- Endpoint (verified, public, no token):
  `https://services8.arcgis.com/AF8wcIoCeDo33LsM/arcgis/rest/services/PobalHPDeprivationIndexSmallArea2022/FeatureServer/84`
  - ArcGIS item `9e0e876cb65d420b91ef60aa07669e33`, owner `PobalMaps`, access `public`, created 2025-09-26.
  - Query-only feature layer, polygons, EPSG:2157 (ITM); formats JSON, GeoJSON, PBF; 2,000 rows a page, pagination supported.
  - No bulk file: page with `/query?where=1=1&outFields=*&resultOffset=N&resultRecordCount=2000&orderByFields=OBJECTID&f=json` (add `&f=geojson&outSR=4326` for geometry). I pulled all attributes in 10 requests: 11.5 MB of JSON.
- Rows: **18,919** (every 2022 Small Area). Population sums to 5,149,139 (the Census 2022 total). Area population: min 37, median 259, max 2,777. Smaller than the brief's 500 to 3,000, but it is the national small-area unit.
- Columns: `small_area_id` (join key), `ed_english`, `county_eng`, `pobal_hp_index_2022` (double), `pobal_hp_description_2022`, `population`, `population_change__`, `age_dependacy_ratio_2022__`, `lone_parent_ratio_2022__`, `unemployment_rate___male`, `unemployment_rate___female`, `prop__primary_education_only_20`, `proportion_at_third_level_educa`, `con_seat_`.
- Form: a **score**, mean 0.00, standard deviation 10.0 (measured), range -56.1 to +29.4. **Higher = more affluent.** No deciles or ranks: we would rank them ourselves. Categories as published: Extremely Disadvantaged 132, Very Disadvantaged 619, Disadvantaged 2,058, Marginally Below Average 5,818, Marginally Above Average 7,542, Affluent 2,565, Very Affluent 185.
- No domains. One composite only, plus the six ingredient rates above. No crime, income or health domain.
- **Licence: none stated** on the layer or its ArcGIS item (licence and description fields are empty). It is not among the 18 items on Pobal's download hub (`https://datadownload-pobal.hub.arcgis.com`, verified via its search API), all of which are marked CC-BY-4.0 and stop at Electoral Division. The data.gov.ie record ("Pobal HP - Deprivation Index Scores - 2022", CC BY 4.0, verified through the CKAN API) says "at the level of electoral division". Third-party pages (INOU 2024, a CYPSC slide deck; search results only) say Small Area data is "on licence with authors". So: publicly reachable, no login or key, terms unstated and probably meant to be restricted. Under the owner's standing rule this is usable; record it as "no licence stated; ED level is CC BY 4.0".
- **Protected characteristics:** the HP index is built from ten census indicators (population change, age dependency, lone parents, primary education only, third-level education, persons per room, professional classes, semi/unskilled classes, male and female unemployment; from the authors' method, recalled not re-fetched). **Age dependency ratio (age) and lone-parent ratio (family status) are ingredients of the composite and cannot be taken out of it.** The layer also publishes them as columns: drop those. Clean columns in the layer: male and female unemployment, primary-education-only, third-level education.
- pobal.ie itself (`www.pobal.ie`, `maps.pobal.ie`, `data.pobal.ie`) timed out from this machine on every attempt, so the ED-level CSV (`https://www.pobal.ie/wp-content/uploads/2024/01/hp-deprivation-index-scores-2022.csv`, URL from data.gov.ie) is **unverified**. Not needed: ED level is too coarse.
- A second public copy, joined to census health columns: `https://services-eu1.arcgis.com/O9Fhl6zee1qyfSx3/arcgis/rest/services/Pobal_HP_Deprivation_SmallArea_LEAS_2022/FeatureServer/0` (owner `compass_healthyireland`, 18,919 rows, verified). It has both `pobal_hp_i` and `pobal_hp_s`. A fallback if Pobal's layer goes away.

### 1b. Fallback, or the clean route: CSO Census 2022 Small Area Population Statistics (SAPS)

- Publisher: Central Statistics Office. Page (verified): `https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/`
- File (verified, downloaded): `https://www.cso.ie/en/media/csoie/census/census2022/SAPS_2022_Small_Area_UR_171024.csv`, CSV, **39.6 MB**, 795 columns, 18,919 Small Areas plus one national row.
- Glossary (verified): `https://www.cso.ie/en/media/csoie/census/census2022/Glossary_Saps_2022_REVISED_21102024.xlsx`. Everything in one zip: `.../census2022/Complete_set_of_Census_2022_SAPs.zip` (linked on the page, not fetched).
- Keys: `GUID`, `GEOGID` (= boundary `SA_PUB2022`), `GEOGDESC`, `UR_Category`, `UR_Category_Desc`.
- Counts, not rates. Columns that could make an index without protected characteristics:
  - Theme 8 principal status: `T8_1_WT` at work, `T8_1_LFFJT` looking for first job, `T8_1_STUT` short-term unemployed, `T8_1_LTUT` long-term unemployed, `T8_1_TT` total.
  - Theme 10 education: `T10_4_NFT` no formal, `T10_4_PT` primary, … `T10_4_HDPQT` honours degree, `T10_4_PDT`, `T10_4_DT`, `T10_4_TT`.
  - Theme 9 social class: `T9_1_PWT` professional … `T9_1_UST` unskilled, `T9_1_TT`.
  - Theme 6 housing: `T6_3_RLAH` rented from local authority, rooms (`T6_4_*`), central heating (`T6_5_NCH` none), bedrooms (`T6_9_*`).
  - Theme 15: `T15_1_NC` households with no car.
  - Theme 12 general health (`T12_3_BT` bad, `T12_3_VBT` very bad): usable with care; the same theme holds disability and carers, which are protected.
- Leave out themes 1 (age, marital status), 2 (migration, ethnicity, religion, languages), 3 (Irish language), 4 (families), and disability and carers in 12.
- **No income at Small Area level.** CSO's income profiles stop at Electoral Division (not checked this session). No small-area crime: recorded crime is by Garda station (not checked).
- Licence: CC BY 4.0 (as data.gov.ie lists CSO datasets; the CSO copyright page I tried returned 404, so the CSO's own wording is unverified).

### 1c. Boundaries: CSO Small Areas 2022 (Tailte Éireann)

- Generalised 20 m (recommended): item `9472cff586d74f2ba3c240d4344c5720`.
  - GeoJSON: `https://data-osi.opendata.arcgis.com/api/download/v1/items/9472cff586d74f2ba3c240d4344c5720/geojson?layers=0` (verified: 302 to a cached file, **38.6 MB**). File geodatabase: same URL with `filegdb`. `shapefile` returned 400.
  - Feature service: `https://services-eu1.arcgis.com/BuS9rtTsYEV5C0xh/arcgis/rest/services/SMALL_AREA_2022_Genralised_20m_view/FeatureServer/0`, EPSG:2157, 18,919 features.
- Ungeneralised: item `70a33cbb8bd7406da0d571be28624721`, GeoJSON 317 MB (verified by HEAD).
- Join column: **`SA_PUB2022`**. Checked: all 18,919 values match Pobal's `small_area_id` and SAPS `GEOGID` exactly. Ids are 9 digits, or with a suffix or joined pair (`017002003/01`, `017008002/017008001`; 2,082 of them), so treat as strings.
- Other columns: `SA_GUID_2022`, `SA_GEOGID_2022`, `SA_URBAN_AREA_NAME`, `ED_ENGLISH`, `ED_GAEILGE`, `ED_ID_STR`, `COUNTY_ENGLISH`, `COUNTY_GAEILGE`, `CSO_LEA`.
- Licence (from the item's own text): "Tailte Éireann content published as open data is licenced under a Creative Commons Attribution 4.0 International (CC BY 4.0) licence".
- Pobal's layer already carries the same polygons, so one source can give both if wanted.

## 2. Addresses

- **No open national register.** Eircode's address database and GeoDirectory are sold. OpenAddresses has no `ie` folder (checked the repository's `sources/` list).
- OSM will be used. Geofabrik taginfo for the island (data to 2026-11-30, verified): `addr:housenumber` 494,423 objects, `addr:street` 774,117, buildings 4,099,769. Against roughly 2.1 million dwellings in the Republic and 0.8 million in Northern Ireland (my figures, not fetched), that is about **17% of dwellings with a house number**. Many rural Irish addresses have no number or street at all (townland addresses), so street-and-number search will be thin outside towns.

## 3. Postcodes

- Eircode: 7 characters, routing key + unique identifier, written `A65 F4E2` (`D6W` is the one routing key with a letter third). One Eircode per address, so there is no small-area meaning beyond the routing key.
- GeoNames (verified): `https://download.geonames.org/export/zip/IE.zip`, 3.7 kB, **139 rows, routing keys only** (3 characters, e.g. `F12 Knock`). No full Eircodes anywhere open.
- OSM `addr:postcode`: 29,837 objects island-wide (includes BT postcodes). Negligible.
- Result: postcode search can only resolve the routing key to a town-level point.

## 4. Public transport (GTFS)

- **National feed (recommended):** National Transport Authority / Transport for Ireland, `https://www.transportforireland.ie/transitData/Data/GTFS_All.zip` (verified, downloaded, then deleted): **187 MB** zipped, no login or key, rebuilt daily (Last-Modified 2026-12-07).
  - 102 agencies, 831 routes (793 bus, 36 rail, 2 tram), 14,194 stops, calendar 2026-12-06 to 2027-12-07. Largest: Bus Éireann 196 routes, Dublin Bus 117, Go-Ahead Ireland 64, Irish Rail 36, the TFI Local Link networks, Luas.
  - `stop_times.txt` 594 MB, `shapes.txt` 387 MB unzipped. `agency_timezone` is `Europe/London` for every agency (same clock as Dublin).
  - Reaches into Northern Ireland: 252 stops in a rough NI box (Belfast Grand Central, Derry), i.e. cross-border services.
- Licence, from `https://www.transportforireland.ie/transitData/PT_Data.html` (verified): "This data is licensed under CC BY 4.0". The API portal that page mentions is for realtime only.
- Per-operator files at the same place (verified by HEAD): `GTFS_Irish_Rail.zip` 10.1 MB, `GTFS_Realtime.zip` 151 MB (the subset of operators with realtime). `GTFS_All` is the superset.
- Mobility Database (`feeds_v2.csv`, verified): 68 GTFS entries for IE: 22 active, 4 inactive, 42 deprecated (the old `google_transit_*.zip` files). All active ones are NTA files except West Cork Connect (addtransit.com, also inside GTFS_All) and the Arranmore Ferry (`https://api.thearranmoreferry.com/gtfs/the-arranmore-ferry-gtfs-static.zip`, not fetched).
- FlixBus: no Irish feed in the catalogue.

## 5. Homes

Every main portal refused plain curl on the first request, so nothing below about their URLs is verified by a live fetch. I stopped at each refusal and did not try another transport.

| Site | Request | Result |
|---|---|---|
| daft.ie | `/property-for-rent/dublin-city?mapView=true` | 403 "Security Check" page (also on `/robots.txt`) |
| rent.ie (same owner) | `/houses-to-let/renting_dublin/` | 403 "Security Check" |
| property.ie (same owner) | `/property-for-sale/dublin/` | 403 "Security Check" |
| myhome.ie | `/residential/dublin/property-for-sale` | 403 "Service unavailable" (robots.txt returned 200) |

- **Rung 1, official API: none open to us.** Daft has a documented API (`https://api.daft.ie/doc/v3/`, read with WebFetch): `search_sale`, `search_rental`, `search_sharing` and others, but keys come from a Daft account manager (it is for advertisers), and its search has no geographic filter beyond named areas and counties.
- **Rung 2, scraping on demand: possible in principle, blocked to plain requests.** Daft's site and apps use `https://gateway.daft.ie` (POST `/api/v2/ads/listings` or `/old/v1/listings`, headers `brand: daft`, `platform: web`). Its `geoFilter` takes, per two public clients I read on GitHub (`AnthonyBloomer/daftlistings`, last push 2026-05; `lortonx/daft-adverts-mcp`, types taken from the Android app):
  - `MAP_SEARCH`: `top`, `left`, `right`, `bottom`, `mapView: true` (a bounding box);
  - `POINT_AND_RADIUS`: `lat`, `lon`, `rad`;
  - `STORED_SHAPES` / `CUSTOM_SHAPES`: `storedShapeIds` (Daft's own named areas).
  **Not called by me** (the site had already refused). The second repository ships Cloudflare diagnostic scripts, which suggests the gateway is protected too. A box plus our own point-in-polygon filter would do; it needs the listings service's proxy transports and the owner's yes, as for Funda.
- **Rung 3, a drawn area in a link: not found.** Daft has a draw tool on its map, but I found no URL form carrying a polygon; no free-polygon filter appears in the API types either (only stored shape ids). MyHome: not found. Unverified both ways, since neither site could be loaded.
- **Rung 4, rough links: unverified.** Forms seen only in search results and third-party pages: `https://www.daft.ie/property-for-sale/<area-slug>?priceFrom=&priceTo=&numBeds_from=` and `https://www.daft.ie/property-for-rent/<area-slug>`. These take Daft's area slugs, not coordinates. No latitude/longitude or radius URL was confirmed for Daft or MyHome. Someone must open a map search in a real browser and copy the address bar (needs the owner's OK under the no-pop-up rule).
- Other sites: PropertyPal lists the Republic as well as Northern Ireland and documents a place-name search URL (see `nir.md`); coverage in the Republic not measured. sherryfitz.ie (an agency) answered 200.

## 6. OSM specifics

- Extracts (verified by HEAD):
  - Geofabrik, whole island: `https://download.geofabrik.de/europe/ireland-and-northern-ireland-latest.osm.pbf`, **420 MB**. Geofabrik has no separate Republic or NI file (`.../united-kingdom/northern-ireland-latest.osm.pbf` is 404).
  - openstreetmap.fr, Republic only: `https://download.openstreetmap.fr/extracts/europe/ireland-latest.osm.pbf`, 377 MB.
  - Use the whole-island file so the border counties get Northern Ireland's roads.
- `admin_level` (OSM wiki table, read with WebFetch; the level numbers are my mapping of the cells in order, so confirm against the extract): 5 province, 6 county, 7 administrative county / county city, 8 borough and town councils and Dublin postal districts, 9 electoral division, 10 townland. Level 4 is "reserved for compatibility with UK states (eg Northern Ireland)". People write the **county** after a place name ("Kells, Co. Meath"); in Dublin the postal district ("Dublin 8").
- Speed limits, km/h: built-up 50; rural local roads **60 since 7 February 2025** (was 80); regional roads 80; national roads 100; motorways 120. A second phase (national secondary 100 to 80, urban 50 to 30) was announced: whether it has started is unconfirmed. The OSM wiki's default-limits page lists urban 50, national 100, motorway 120 and road classes by ref (`N…` national on `trunk`/`primary`, `R…` regional on `secondary`, `L…` local on `tertiary`/`unclassified`); it does not show the 60 km/h change. `maxspeed` is numeric km/h; `IE:urban`, `IE:rural`, `IE:motorway` style values: usage not counted.
- Time zone: `Europe/Dublin`.
- Language: English street types (Road, Street, Avenue, Terrace, Close…), house number before the street. Irish names in `name:ga`; in Gaeltacht areas `name` is Irish only. Townland addresses have no street.

## 7. Bounding box and sanity places

- `[-10.7, 51.35, -5.9, 55.45]` (mainland with the Blaskets, Aran, Tory and Arranmore; it necessarily covers Northern Ireland too).
- Dublin 53.3498, -6.2603; Cork 51.8985, -8.4756; University of Galway 53.2790, -9.0605; Clifden, Co. Galway 53.4890, -10.0190; routing key `F12` (Knock; GeoNames 53.7939, -8.9196).

## What is missing

- A licence statement for the Small Area index, and a composite free of protected-characteristic ingredients (build our own from SAPS if that matters more than using the official index).
- Income and crime at small-area level.
- Open addresses and full postcodes.
- Any verified portal URL template, and any portal link that carries a drawn area.
