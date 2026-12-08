# Sweden (`se`): data sources, researched 2026-12-08

Everything below was fetched in this session with curl, WebFetch, WebSearch or the firecrawl CLI
unless it says "unverified". Downloads and probe outputs are in
`docs/research/2026-12-08-countries/se/` (22 MB; the big files were deleted
after inspection).

**Overall: medium.** The neighbourhood measure, boundaries and public transport are easy (official,
CC0, keyless). Addresses and postcodes are the weak spot (the national register needs a login and a
legal review), and the two portals for homes to buy both answer plain curl with a Cloudflare challenge.

---

## 1. Neighbourhood measure

### 1a. Recommended: SCB "Socioekonomiskt index efter RegSO" (official, published index)

There **is** an official index. It is the one behind the Segregationsbarometern (Delmos designed it;
SCB now publishes it in the Statistikdatabasen).

- **Publisher:** Statistics Sweden (SCB), table `TAB6586`, "Socioekonomiskt index efter RegSO. År 2011-2024",
  subject path `LE/LE0105/LE0105E`, updated 2026-06-23. Not flagged as official statistics
  (`official-statistics: false` in the metadata).
- **Areas:** 3,363 RegSO (regional statistical areas), version RegSO 2025 for the year 2024; years
  2011-2023 are on RegSO 2020. About 3,100 people each on average (10.35 M / 3,363).
- **Query that worked** (API v2, GET, no key, CSV, 139 kB, 3,363 rows):
  `https://statistikdatabasen.scb.se/api/v2/tables/TAB6586/data?lang=sv&valueCodes[Region]=*&codelist[Region]=vs_RegSO2025&valueCodes[ContentsCode]=*&valueCodes[Tid]=2024&outputFormat=csv`
  (the response is ISO-8859-1). Metadata: `https://statistikdatabasen.scb.se/api/v2/tables/TAB6586/metadata?lang=sv`.
- **Columns (ContentsCode):**
  - `000008IT` Socioekonomiskt index: a score. **Higher = worse** socio-economic conditions. 2024: min 1.2, median 7.45, max 38.2.
  - `000008IU` Områdestyp: classes 1-5. **1 = "stora socioekonomiska utmaningar" (worst), 5 = "mycket goda förutsättningar" (best).**
    2024 counts: type 1: 163, type 2: 295, type 3: 811, type 4: 1,809, type 5: 284.
  - `000008IV` share with only pre-secondary education (V2), percent
  - `000008IW` share with low economic standard, any age (V1): household below 60% of the national median, percent
  - `000008IX` share with social assistance for 10+ months and/or unemployed over 6 months (V3), percent
- **Formula (from the table's own notes):** index = (V1 + V2 + V3) / 3, all three as percentages.
  Scores and five classes; no deciles or ranks (rank the score ourselves into tenths).
- **Region codes:** `0114R001_RegSO2025` (strip the suffix to get `regsokod` `0114R001`). Names are in the metadata labels.
- **Missing:** 1 of 3,363 RegSO has `..` for 2024 (`2523R011`).
- **Protected characteristics:** none of the three ingredients is one (income, education, assistance/unemployment). Clean as published.
- **Licence:** CC0. The API's `/config` returns `"license":"https://creativecommons.org/share-your-work/public-domain/cc0/"`,
  and `https://www.scb.se/vara-tjanster/oppna-data/` says "Vi använder licensen CC0 för dessa data ... utan krav på att ange källa"; it suggests "Källa: SCB".
- **API limits** (from `https://statistikdatabasen.scb.se/api/v2/config`): 150,000 cells a request, 30 calls per 10 seconds. Formats: json-stat2, csv, px, xlsx.
- **Weakness:** RegSO is coarser than DeSO, and it is three indicators with no domains (no crime, health, housing).

### 1b. Finer option: our own index from SCB's DeSO tables (6,160 areas)

DeSO 2025 has 6,160 areas; population 232 to 3,041, median 1,657 (from `TAB6685`, 2024, total 10,346,800).
That is the neighbourhood size the site wants. Two of the official index's three ingredients exist at DeSO level, and close stand-ins for the third.

All queried for real with `codelist[Region]=vs_DeSO2025` (each returned 6,160 rows, no missing values in the one checked):

| Table | Path | Content at DeSO | Latest | Use |
|---|---|---|---|---|
| `TAB6685` | `HE/HE0110/HE0110I` (v1 id `Tab4InkDesoRegso`) | `000008AC` low economic standard %, `000008AD` high economic standard %, `000008AE` persons; by age (`tot`, `0-19`, `20-65`, `66+`) | 2024 | V1 exactly (use `Alder=tot`) |
| `TAB6684` | same folder (`Tab3InkDesoRegso`) | `000008AB` median economic standard (tkr), `000008AA` mean, `000008A6`..`A9` share in national quartiles 1-4 | 2024 | median income |
| `TAB6683` | same folder (`Tab2InkDesoRegso`) | net income by component: `170` ekonomiskt bistånd (social assistance), `110` arbetsmarknadsstöd, `160` bostadsbidrag; mean (tkr) and "Andel med inkomstslag, procent" | 2024 | stand-in for V3 |
| `TAB6679` | same folder (`Tab1InkDesoRegso`) | share of population per income class | 2024 | (metadata not read) |
| `TAB6534` | `UF/UF0506/UF0506D` | population 25-65 by education: `21` pre-secondary, `3+4` secondary, `5` post-secondary under 3 years, `6` 3 years or more, `US` unknown | 2025 | V2 (pre-secondary / total) |
| `TAB6680` | `AM/AM0210/AM0210G` | `0000089X` employed, `0000089W` unemployed, `0000089V` labour force, `0000089Z` outside labour force, `0000089Y` total; by sex and age band | 2025 | unemployment rate (use `Kon=1+2`, `Alder=20-65`) |
| `TAB6638` | `BO/BO0104/BO0104D` | dwellings by tenure | 2025 | housing (not queried) |
| `TAB6589` | `TK/TK1001/TK1001Z` | cars registered | 2025 | (not queried) |

Example that worked (232 kB): `https://statistikdatabasen.scb.se/api/v2/tables/TAB6685/data?valueCodes[Region]=*&codelist[Region]=vs_DeSO2025&valueCodes[Alder]=tot&valueCodes[ContentsCode]=*&valueCodes[Tid]=2024&outputFormat=csv`
First rows: `"0114A0010_DeSO2025","tot",7,15,879`.

- The table list came from `https://statistikdatabasen.scb.se/api/v2/tables?query=DeSO&pageSize=200&lang=sv` (29 tables) and `?query=RegSO` (48).
- The old API still serves the same tables: `https://api.scb.se/OV0104/v1/doris/sv/ssd/START/HE/HE0110/HE0110I` listed the four income tables (fetched). Its `?query=` search returned 400; use v2.
- `https://api.scb.se/OV0104/v2beta/api/v2/...` also answers, but `statistikdatabasen.scb.se/api/v2` is the current one.
- **Validation:** aggregate a DeSO index to RegSO (DeSO rows carry `regsokod`) and correlate with `TAB6586`.
- **Statistical disclosure:** from reference year 2025 SCB adds small random noise to counts (note on `TAB6574`), and `TAB6680` warns totals may not equal the sum of parts. Percentages in the income tables are whole numbers.

**Leave out (protected characteristics), all present in the same folders:** `TAB6571` Swedish/foreign background,
`TAB6572` region of birth, `TAB6569` citizenship, `TAB6574` age, `TAB6570` civil status, `TAB6568` household type,
`TAB5723` foreign-born demographics, `TAB5741` Swedish-for-immigrants pass rate, and the "bakgrundsvariabel" /
"födelseregion" dimensions of `TAB6694`, `TAB6766`, `TAB7018`, `TAB7024`, `TAB7025`, `TAB7046`.
`TAB5751` Ohälsotalet (sickness and disability benefit days) touches disability: leave out too.

**Other RegSO tables worth knowing** (RegSO 2020, years to 2023, not queried): `TAB5725` share eligible for
upper-secondary school and university (an education domain), `TAB5750` income variables, `TAB5749` transfers,
`TAB5744` housing variables, `TAB5748` election turnout.

**Not found:** small-area crime, health or school-quality data. Nothing at DeSO or RegSO level turned up in SCB's catalogue; BRÅ and the police were not searched.

### 1c. Boundaries (SCB open geodata)

- **Pages:** `https://www.scb.se/vara-tjanster/oppna-data/oppna-geodata/demografiska-statistikomraden-deso/` and `.../oppna-geodata/regso/`.
- **WFS:** `https://geodata.scb.se/geoserver/stat/wfs` (capabilities fetched; Fees and AccessConstraints both "NONE").
  Layers: `stat:DeSO_2025`, `stat:DeSO_2018`, `stat:RegSO_2025`, `stat:RegSO_2020` (also tätorter, 1 km population grids).
- **GeoPackage, the page's own link:**
  `https://geodata.scb.se/geoserver/stat/wfs?service=WFS&REQUEST=GetFeature&version=1.1.0&TYPENAMES=stat:DeSO_2025&outputFormat=geopackage`
  returned 200, 41.8 MB, in 117 s. Swap in `stat:RegSO_2025` for RegSO.
- **GeoJSON in WGS84:** `...?service=WFS&version=2.0.0&request=GetFeature&typeNames=stat:DeSO_2025&outputFormat=application/json&srsName=EPSG:4326`
  returned 62 MB, 6,160 polygons, in 163 s. RegSO the same way: 50.7 MB, 3,363 features. **The server is slow (about 0.4 MB/s): set a long timeout.**
- **CRS:** SWEREF99 TM, EPSG:3006 natively; `srsName=EPSG:4326` reprojects on the server.
- **Columns, DeSO_2025:** `objectid`, `objektidentitet`, `objekttyp`, **`desokod`** (e.g. `1280C1070`), **`regsokod`**, `lanskod`, `kommunkod`, `version` (`2025_v2`), `ansvarig_organisation`, `referensdatum` (`20250101`).
  RegSO_2025: **`regsokod`**, `regsonamn`, `lanskod`, `kommunkod`, same version fields.
- **Join:** table code minus the `_DeSO2025` / `_RegSO2025` suffix = `desokod` / `regsokod`. Since DeSO carries `regsokod`, RegSO polygons could also be made by dissolving DeSO.
- **Versions:** DeSO 2018 (5,984 areas) and RegSO 2020 for statistics up to 2023; **DeSO 2025 (6,160) and RegSO 2025 (3,363) from 2024 on**. Tables carry both code sets (codelists `vs_DeSO2018`, `vs_DeSO2025`, `vs_RegSO2020`, `vs_RegSO2025`). Use the 2025 versions.
- **Lookups:** `https://www.scb.se/contentassets/923c3627a8a042a5b9215e8ff3bde0a3/koppling-deso2025-regso2025_2026-03-25.xlsx` (linked from the page; not downloaded).
- **Licence:** CC0 (SCB open data page, as above).
- **Extent of DeSO 2025:** lon 10.594 to 24.178, lat 55.137 to 69.060. The polygons cover the whole country including water, so they will need clipping to land for display.

---

## 2. Addresses

- **National register: Lantmäteriet "Belägenhetsadress Nedladdning, vektor". Free, but needs a login. Ruled out by the brief's rule.**
  - Product page `https://geotorget.lantmateriet.se/geodataprodukter/belagenhetsadress-nedladdning-vektor-api` (read with firecrawl):
    "Avgift: Nej", terms "Användningsvillkor för avgiftsfria geodataprodukter som innehåller personuppgifter",
    **"Juridisk prövning: Ja"** (a legal review of the applicant), "Logga in i Geotorget för att beställa behörighet till API". Format GeoPackage, access by STAC.
  - The catalogue is public: `https://api.lantmateriet.se/stac-vektor/v1/collections` lists `belagenhetsadresser`
    (also `byggnader`, `ortnamn`, `fastighetsindelning`, `marktacke`, `kommun-lan-rike`), each marked **`"license":"CC-BY-4.0"`**.
    290 items, one zip per municipality, 324.7 MB in total, EPSG:3006, refreshed 2026-12-07.
  - The files are not public: `https://dl1.lantmateriet.se/adress/belagenhetsadresser/belagenhetsadresser_kn2584.zip` returned
    **401, `www-authenticate: Basic realm="Authorization Server"`**. Column names could not be read.
  - Lantmäteriet's open-data page (`https://www.lantmateriet.se/sv/geodata/vara-produkter/avgiftsfria-produkter/oppna-data/`) says its open data is CC0;
    the address product is free but sits outside that, under the personal-data terms.
  - Size of the register: about 3.7 million addresses (OSM community thread and a 2019 Lantmäteriet document found by search; not counted by me).
  - If the owner registers a Geotorget account and passes the review, this becomes the source: scriptable over STAC with Basic auth.
- **OpenStreetMap:** 1,010,072 objects with `addr:housenumber` in Sweden (taginfo.geofabrik.de, data to 2026-11-30), so roughly **27% of 3.7 M**.
  564,205 have `addr:postcode`. An import of the Lantmäteriet addresses has been proposed on the OSM forum
  (`https://community.openstreetmap.org/t/lantmateriet-belagenhetsadress/127427`) and is contested; not started as far as the thread shows.
- **OpenAddresses:** 18 municipal sources under `sources/se` (GitHub listing fetched): Stockholm, Göteborg, Malmö, Uppsala, Västerås, Helsingborg,
  Borås, Gävle, Nacka, Kalmar, Alingsås, Österåker, Sävsjö, Höganäs, plus Gislaved, Kristinehamn, Vaxholm, Växjö (those four last ran in 2020).
  Most were processed 2026-10-30 (`https://batch.openaddresses.io/api/data`). The biggest cities, so a useful share of the population, but 18 of 290 municipalities. Row counts not checked (downloads need the OpenAddresses account).
- **Overture addresses:** Sweden is not in its attribution list (`https://docs.overturemaps.org/attribution/` fetched; Norway and the Netherlands are, Sweden is not).
- **Recommendation:** OSM plus the OpenAddresses municipal files now; Lantmäteriet if the owner gets an account. Not checked: Lantmäteriet's INSPIRE address download.

---

## 3. Postcodes

- **Format:** five digits written "123 45" (space after the third). People also type "12345" and "SE-123 45".
- **No open national postcode file found.** PostNord's is not open; Lantmäteriet's addresses carry postcodes but need the login above.
- **GeoNames** `https://download.geonames.org/export/zip/SE.zip` (96.6 kB; `SE.txt` 1.2 MB): **18,887 rows, all full five-digit codes** ("624 66"),
  with place, län and sometimes kommun code. **But only 1,613 distinct points**: codes share their town's point (1,141 Stockholm codes sit at 59.3326, 18.0649).
  Accuracy field: 16,115 rows "4", 389 "1", 2,383 blank. CC BY 4.0 (its readme). Good for "which town", poor for "where in the city".
- **Better points:** the middle of each postcode's addresses, from OSM `addr:postcode` (564k objects, 13,280 distinct values on taginfo, some malformed)
  and the OpenAddresses files, with GeoNames filling the codes they miss. Nominatim already resolves "752 37" to a postcode point in Uppsala (59.8449, 17.6390), built this way.

---

## 4. Public transport (GTFS)

- **National feed, no key needed today: GTFS Sverige 2.**
  `https://api.resrobot.se/gtfs/sweden.zip` returned **200 without a key**: 72.0 MB zip (629 MB unzipped), `feed_version` 2026-12-07,
  publisher Samtrafiken i Sverige AB, last-modified 2026-12-07 23:10.
  - 75 agencies (SJ, SL, Västtrafik, Skånetrafiken, every county operator, Mälartåg, Öresundståg, Snälltåget, Vy, VR, Arlanda Express, **Flixbus**, ferries),
    8,847 routes, 49,054 stops, service dates 2026-12-04 to 2027-12-04, time zone Europe/Stockholm.
  - Files: `agency`, `calendar`, `calendar_dates`, `feed_info`, `routes`, `stops`, `stop_times` (579 MB), `transfers`, `trips`. **No `shapes.txt`.**
  - Extended route types: 700 bus (3,447 routes), 106 regional rail (2,284), 102 long-distance rail (1,427), 101 high-speed (468), 1501 taxi (463), 702 express bus (459), 1000 water (268), 900 tram (24), 401 metro (7). The transit step must map these.
  - **Licence: CC0 1.0** (`https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/`). Updated at most daily; status "stable".
  - **Caveat:** Trafiklab's page documents the URL with `?key={apikey}` and says a key is required (Bronze: 50 calls a month). It answered without one today; that may not last.
    Fallback with no key: the Mobility Database's copy, `https://files.mobilitydatabase.org/mdb-2661/latest.zip` (200, 71,972,568 bytes, the same size, dated 2026-12-08).
  - Trafiklab says this feed "lacks the details which are included in the GTFS Regional dataset".
- **Key required (confirmed):** `https://opendata.samtrafiken.se/gtfs-sweden/sweden.zip` (GTFS Sweden 3) and
  `https://opendata.samtrafiken.se/gtfs/sl/sl.zip` (GTFS Regional) both returned **403 "This API cannot be called with an empty API key"**. Keys are free with a Trafiklab account.
- **Keyless mirrors of those:** the Mobility Database stores each feed. Checked: `https://files.mobilitydatabase.org/mdb-2939/latest.zip` (GTFS Sweden 3, 970.6 MB, 2026-12-08),
  `mdb-3237` (SL, 60.2 MB), `mdb-3273` (SJ, 0.6 MB).
- **Catalogue count** (`https://files.mobilitydatabase.org/feeds_v2.csv`, 3.2 MB): 158 Swedish feeds; **58 GTFS schedule feeds, 48 active**, every active one marked as needing a key (`authentication_type` 1).
  They are the two national feeds plus about 46 GTFS Regional feeds on `opendata.samtrafiken.se/gtfs/<operator>/` (SL, Västtrafik `vt`, Skånetrafiken `skane`, UL, SJ, Flixbus, ...). 88 GTFS-realtime and 12 GBFS feeds besides.
- **Rail:** inside both national feeds (SJ and the regional rail operators). No separate rail feed is needed.
- **FlixBus:** inside GTFS Sverige 2 as an agency. Europe-wide feed, keyless: `http://gtfs.gis.flix.tech/gtfs_generic_eu.zip` (redirects to https; 200, 34.5 MB, 2026-12-06).
- **Recommendation:** GTFS Sverige 2 from api.resrobot.se, Mobility Database copy as fallback. Consider GTFS Sweden 3 (via the mirror or a free key) later for stop-level detail; its contents were not inspected.

---

## 5. Homes

| Rung | Result |
|---|---|
| 1. Official API, free, no approval | **None found.** Booli's API still answers (`https://api.booli.se/listings?bbox=...` returned 403 "Request must contain callerId, unique, time and hash"): it needs a registered caller id and key. Whether new keys are issued is unverified. HomeQ's documented API (`https://api.homeq.se/api-docs/`) gives keys to landlords only. |
| 2. Search fetched for a drawn area | **Rentals: yes (HomeQ, verified). For sale: blocked to plain curl.** Details below. |
| 3. Portal takes a polygon in a URL | **Not found / unverified.** Hemnet and Booli could not be read. |
| 4. Link at a box or radius | **HomeQ box link (from its JS bundle).** Hemnet and Booli by location id only (unverified). |

**Verified, works without a key**

- **HomeQ** (first-hand rental flats from landlords). `POST https://api.homeq.se/api/v3/search`, JSON body
  `{"sorting":"publish_date.desc","geo_bounds":{"min_lat":59.25,"min_lng":17.90,"max_lat":59.40,"max_lng":18.20},"zoom":11,"page":1,"amount":20}`
  returned 200 JSON: `total_hits` 132, each result with `location.lat/lon`, `title` (street address), `rent`, `rooms`, `area`, `date_access`, `municipality`, `city`, `images[]`, `uri` (`/lagenhet/<id>-...`).
  The bundle also sends `shapes`, `min_rent`/`max_rent` and room/area filters. A bounding box, not a polygon: filter to the drawn area ourselves.
  **Link template (rung 4):** `https://www.homeq.se/search?min_lat={south}&max_lat={north}&min_lng={west}&max_lng={east}&zoom={z}`: the page's own code parses exactly these parameters (`pages/search-*.js`); not opened in a browser.
- **Bostadsförmedlingen i Stockholm** (the Stockholm region's rental queue): `https://bostad.stockholm.se/AllaAnnonser/` returned 200 JSON, 491 listings, each with
  `KoordinatLatitud`, `KoordinatLongitud`, `Gatuadress`, `Kommun`, `Stadsdel`, `Hyra`, `AntalRum`, `Yta`, `Url`, and flags (`Student`, `Senior`, `Ungdom`, `Korttid`). Stockholm county only; queue time is needed to get these homes.
- **Bovision** (for sale and rent, a smaller portal): server-rendered pages by place, e.g. `https://bovision.se/sverige/kopa/bostadsratt/skane/malmo/`; `https://bovision.se/sverige/` returned 200 with
  20 listings carrying `latitude`, `longitude`, `road`, `houseNumber`, `postcode`. Its search state has `polygons`, `arrPointsJson`, `geoLat`, `geoLon`, `maxDistanceMeters`,
  but `?geoLat=&geoLon=&maxDistanceMeters=` in the URL was **ignored** (tested once). By-municipality scraping is possible; no area link found.
- **Bostadsportal** (rentals, second-hand heavy): `https://bostadsportal.se/hyresbostäder/stockholm/` returned 200 (218 homes), paged with `?offset=18`; no coordinates or map parameters seen in the HTML. By-city only.

**Refused (stopped at the first refusal, nothing retried)**

- **Hemnet** (the dominant for-sale portal): `https://www.hemnet.se/bostader?location_ids[]=17744` → **403, Cloudflare "Just a moment..."**. robots.txt is permissive for search pages.
  Third-party scraper docs (search only) give `location_ids[]=<id>`, `item_types[]=villa|radhus|bostadsratt|fritidshus|tomt|gard`, `rooms_min`, `price_max`. Whether its map search puts a box or a drawn area in the URL is **unverified**.
- **Booli** (for sale, sold prices, some rentals): `https://www.booli.se/sok/till-salu?areaIds=1` → **403, Cloudflare challenge**. `areaIds` and any `bbox` parameter are **unverified**.
- **Qasa / Blocket Bostad** (the main second-hand rental marketplace): `https://qasa.se/find-home?...` and `https://bostad.blocket.se/find-home` → **429, "Vercel Security Checkpoint"**. URL parameters unverified.

**What this means:** rentals can ship on our own map from HomeQ (plus Stockholm's queue). Homes for sale need Hemnet or Booli, which is the Funda situation again:
the owner's explicit yes to use the listings service's other transports (browser TLS fingerprint, Swedish proxy, Firecrawl), and one look in a real browser (with his OK) to see whether Hemnet's or Booli's map URL carries a box or a drawn shape.
Until then the honest state for buying is rung 4 at best, by location id, unverified. Not probed: Boneo (the path tried was a 404), the big brokers' own sites (Fastighetsbyrån, Svensk Fastighetsförmedling), Boplats Göteborg, Boplats Syd.

---

## 6. OpenStreetMap specifics

- **Extract:** `https://download.geofabrik.de/europe/sweden-latest.osm.pbf`: 1,076.7 MB, dated 2026-12-08. Alternative: `https://download.openstreetmap.fr/extracts/europe/sweden-latest.osm.pbf`: 1,171.8 MB, 2026-12-07.
- **Admin levels** (OSM wiki, `Tag:boundary=administrative`, Sweden row): 2 country; **4 län** (county, 21); 6 sameby (Sámi village, not for search); **7 kommun** (municipality, 290); 8 distrikt (former parish); 9 stadsdelsområde (Stockholm, Göteborg); 10 stadsdel. Levels 3, 5, 11 unused.
  Suggest `AdminAreas((2, 4, 7), show_level=7 or 4, home="Sverige")`: Swedes write "Place, Kommun" or the län ("Hagfors, Värmland"); kommun is the more common disambiguator. Decide with a few corpus queries.
- **Implied speed limits** (OSM wiki `Default_speed_limits`, citing Trafikförordning 1998:1276): **urban 50 km/h, rural 70 km/h (the base speed), motorway 110 km/h**; living street and pedestrian zone walking pace; cycle street 30. All km/h.
- **`maxspeed` conventions** (taginfo, Sweden): almost always numeric (30: 115k, 70: 109k, 50: 100k, 40: 76k, 60, 80, 100, 110, 120 present). Implicit values are rare and sit in `maxspeed:type` / `source:maxspeed`:
  `SE:urban` (1,055 + 83), `SE:rural` (125 + 17, and 26 as a `maxspeed` value), `SE:motorway` (236 in `source:maxspeed`), `SE:zone30` (289). A profile needs `SE:urban` 50, `SE:rural` 70, `SE:motorway` 110, `SE:zone<N>` N.
- **Time zone:** `Europe/Stockholm` (one zone; the GTFS agrees).
- **Addresses in Swedish:** the number comes **after** the street ("Storgatan 1", "Drottninggatan 12 B", entrance letters and "lgh 1101" for flats). Order: street number, postcode, town ("Storgatan 1, 111 22 Stockholm").
- **Street words**, mostly written as one word with the street's name and in the definite form (so match by ending, as for Dutch):
  `-gatan` / `gata` (abbr. `g.`), `-vägen` / `väg` (`v.`), `-gränd`, `-stigen` / `stig`, `-allén` / `allé`, `-torget` / `torg`, `-backen` / `backe`, `-leden` / `led`, `-platsen` / `plats` (`pl.`),
  `-plan`, `-kajen`, `-bron`, `-esplanaden`, `-promenaden`, `-slingan`, `-ringen`, `-liden`, `-stråket` (this list is from general knowledge, not a fetched source). Also two-word forms ("Norra Stationsgatan", "Sankt Eriksgatan" written "S:t Eriksgatan").
  Take care with endings towns share: `-torp`, `-by`, `-berg`, `-vik`, `-holm` are place endings, not street endings. Letters å, ä, ö are distinct letters; people also type a, a, o.
  Country names to drop from the end of a query: "Sverige", "Sweden", "SE".

---

## 7. Bounding box and sanity places

- **Bbox:** `[10.5, 55.1, 24.2, 69.1]` (west, south, east, north). Geofabrik's polygon spans 10.54, 55.03, 24.22, 69.07; DeSO 2025 spans 10.594, 55.137, 24.178, 69.060. Gotland and Öland are inside. No distant territories.
  It is a very tall region (about 1,570 km north to south): size the basemap and road tiles before building.
- **Sanity places** (coordinates from Nominatim, fetched):
  1. Stockholm (city): 59.3251, 18.0711
  2. Göteborg (city): 57.7072, 11.9670
  3. Lunds universitet (university): about 55.710, 13.214 (Nominatim returned its School of Economics; the main building is a few hundred metres south)
  4. Trosa (small town): 58.8331, 17.5000 (the municipality's point; check the town centre itself)
  5. Postcode "752 37" (Uppsala): 59.8449, 17.6390
  Extra, far north: Kiruna 67.8496, 20.3063.

---

## What could not be found or checked

- Lantmäteriet address columns and row count (files behind Basic auth).
- An open national postcode-to-point file.
- Hemnet, Booli and Qasa URL or API parameters (all refused the first request).
- Whether Booli issues new API keys.
- Small-area crime, health or school data.
- The contents of GTFS Sweden 3 and the per-operator regional feeds (sizes only).
- RegSO population range; row counts of the OpenAddresses files.
