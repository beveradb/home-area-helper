# Iceland (`is`): data sources, researched 2026-12-08

Everything below was fetched in this session unless marked **unverified**. Downloads are in
`docs/research/2026-12-08-countries/is/` (58 MB; the OSM extract and the GTFS zip were deleted after
reading). No browser, no paid API.

Overall: **easy to medium.** Every need has an open, keyless, verified source. The two soft spots:
there is no published deprivation index (an own index from census tables is needed, on only 205
areas), and homes for sale can only be searched by postcode list (rentals take a bounding box).

---

## 1. Neighbourhood measure

### No published deprivation index

Searched (WebSearch, English and Icelandic): nothing official or academic for small areas. The
nearest things are a Reykjavík City report, "Félagslegt landslag í Reykjavík" (Kolbeinn H.
Stefánsson, January 2024; a PDF about income, wealth and segregation in the capital, not a
dataset; found by search, **not fetched**), and Statistics Iceland's own census releases. So:
build an own index from the census tables below (the `acs.py` pattern).

### Recommended: Statistics Iceland 2021 census tables by smásvæði

- **Publisher:** Hagstofa Íslands (Statistics Iceland). Register-based census, reference date
  1 January 2021.
- **Geography:** smásvæði, "minor statistical output areas" (MSOA). The 2020 news release says
  206 areas of 900 to 3,500 people; the published 2021 tables and the boundary file have **205**
  areas plus `s9999` (people who could not be located) and `IS` (total). Population per area in
  the data: min 821, median 1,700, max 3,166 (sum 359,122). Households: min 268, median 614,
  max 1,308. Above them are 42 talningarsvæði (codes `t01`…, "statistical output areas").
  205 areas is the right size per area but few of them: whole towns are one or two zones outside
  the capital region.
- **Licence (read on `https://statice.is/publications/open-data-access`):** "All published
  content on the Statistics Iceland website may be reused, copied, and shared in any format or
  medium for any purpose as long as Statistics Iceland is credited as the author in accordance
  with the Creative Commons Attribution 4.0 International (CC BY 4.0) license." Also: "If
  statistics from Statistics Iceland are altered in any way, the institution should not be
  credited as the source for the changes made to the data" (so: credit the inputs, call the
  index ours).
- **How to fetch.** Two keyless routes, both verified:
  - Whole table as a PC-Axis file (simplest, one GET each, ISO-8859-15):
    `https://px.hagstofa.is/pxen/Resources/PX/Databases/Ibuar/manntal/2021/<folder>/<TABLE>.px`
  - PX-Web API (GET for metadata, POST a JSON query for data):
    `https://px.hagstofa.is/pxen/api/v1/en/Ibuar/manntal/2021/<folder>/<TABLE>.px`
    A POST for `s0101`, `s0301` × `TOTAL`, `QUINT1` on CEN1604 returned JSON (200).
    **Caveat:** the API answered `429 Too many requests` to every call for the first ~10 minutes
    of the session (including the very first one, `Retry-After: 10`), then worked. The `.px` file
    route never refused. Use the file route in the pipeline.
  - Table list (HTML): `https://px.hagstofa.is/pxen/pxweb/en/Ibuar/Ibuar__manntal__2021__6_tekjurheimila/`
    (and `__1_kynogaldur`, `__2_bakgrunnur`, `__3_menntun`, `__4_vinnumarkadur`,
    `__5_fjolskyldan`, `__7_husnaedi`).
- **Area id:** variable `Smásvæði` (English "Minor statistical output area"), codes `s0101` …
  `s4203` style (`s` + 2-digit talningarsvæði + 2-digit serial). Joins exactly to the boundary
  file's `smsv` (checked: 205 of 205).

Tables by smásvæði (all 2021, all downloaded and parsed; sizes are the `.px` files):

| Table | Folder | What | Variables and codes | Size | Use |
|---|---|---|---|---|---|
| **CEN1604** | `6_tekjurheimila` | Equivalised total household income by quintile | `Tekjufimmtungur`: TOTAL, QUINT1…QUINT5; `Eining`: HHOLD (households), INC (mean equivalised monthly income, ISK), LIM (lower quintile limit) | 56 kB | **income: clean** |
| **CEN1402** | `4_vinnumarkadur` | Current activity status | status: POP, EMP, UNE, LT_MWA (<16), INC (pension/capital income), EDUC, INAC_OTH; age: TOTAL, Y0-15, Y16-74, YGE75; sex T/M/F. Note: "Unemployment is based on registered unemployment" | 113 kB | **employment: clean if only the 16-74 total is used** (don't use the age or sex splits as measures) |
| **CEN1304** | `3_menntun` | Educational attainment, 25+ | TOTAL, PRIMARY ("Basic education"), SECONDARY, TERTIARY, UNK; age bands; sex | 134 kB | **education: clean** using `Y_GE25` total |
| **CEN1612** | `6_tekjurheimila` | Households by employed adults | TOTAL, ALLEMP, 1EMP, NEMP (no adult employed), NAP (no working-age adult) | 26 kB | employment (workless households): clean; NAP is an age proxy, leave it out of the rate |
| **CEN1608** | `6_tekjurheimila` | Households by tenure | TOTAL, OWN, RENT, OTH | 25 kB | housing: clean |
| **CEN1707** | `7_husnaedi` | Dwelling characteristics | DW, DW_RES_GE3 (% in buildings of 3+ dwellings), DW_VAC_R (vacancy %), DW_RENT (%), DW_DENS ("Less than 15 m² per person (%)", i.e. overcrowding), DW_NEW, DW_SIZE, DW_POP, average age of dwellings | 41 kB | housing (overcrowding): clean |
| **CEN1616** | `6_tekjurheimila` | Households by number of cars | TOTAL, CAR1, CAR2, CAR3, CAR_GE4, NO_ACC | 27 kB | clean, but in central Reykjavík no car is a choice, not hardship: don't use |
| CEN1104 | `1_kynogaldur` | Population by single year of age and sex, 2011 and 2021 | | 659 kB | denominators only. **Age: protected, not a measure** |
| CEN1515, CEN1510 | `5_fjolskyldan` | Average household size; households by size | | 21 kB | not needed |
| CEN1204 | `2_bakgrunnur` | Immigrants and natives by sex and age | | not downloaded | **PROTECTED (immigration/origin): leave out** |
| CEN1410 | `4_vinnumarkadur` | Employed persons by background | | not downloaded | **PROTECTED: leave out** |
| CEN1501, CEN1502 | `5_fjolskyldan` | Family nuclei by type; family status | | not downloaded | **PROTECTED (family status, lone parents): leave out** |
| CEN1403, CEN1407, CEN1413 | `4_vinnumarkadur` | Employed by age group / education / sector | | CEN1403 54 kB | optional |

What the clean tables give, measured across the 205 areas:

| Ingredient | From | min / median / max | Higher means |
|---|---|---|---|
| Mean equivalised monthly household income (ISK) | CEN1604 TOTAL × INC | 490,631 / 686,043 / 1,205,000 | better off |
| Share of households in the national bottom income quintile | CEN1604 QUINT1/TOTAL × HHOLD | 0.082 / 0.187 / 0.424 | more deprived |
| Registered unemployment, 16-74: UNE / (EMP + UNE) | CEN1402 | 0.010 / 0.062 / 0.433 (the max is probably `s9999`, not excluded in that run) | more deprived |
| Tertiary share of people 25+ | CEN1304 | 0.132 / 0.344 / 0.655 | better off |
| Basic education only, share of 25+ | CEN1304 | 0.078 / 0.285 / 0.514 | more deprived |

Values are raw counts and means (not deciles or ranks); no cell was suppressed in the tables
checked apart from `LIM` on totals. Suggested own index: bottom-quintile share (or mean income),
unemployment, basic-education share, households with no adult employed, overcrowding; standardise,
equal weights, rank into tenths (10 = least deprived). Domains present: income, employment,
education, housing. **Missing: health and crime.**

Limits to state honestly: 2021 only (the next census-style release is not scheduled that I
found); the data is from the first COVID winter, so unemployment is unusually high and uneven
(tourism areas such as Reykjanesbær, the Statistics Iceland release names an area there at 42.4%
in the bottom quintile); 2011 exists only for talningarsvæði plus a separate 183-area 2011
small-area set.

### Coarser alternative

CEN1603 (`6_tekjurheimila`, 34 kB): the same income measure by **deciles** for the 42
talningarsvæði (codes `t01`…), 2011 and 2021. Too coarse (about 8,500 people each); useful only
to show change over time.

### Crime: nothing usable at small-area level

The Statistics Iceland WFS has crime layers (`Hagstofan:minor_assault`,
`Hagstofan:sexual_assault`, `Hagstofan:all_sexual_offence_per_10000`), but they are per
**landshluti** (the sample returned 9 features, one per region, field `ct_2024`). Not usable.
Police-district or neighbourhood crime data was not searched for further.

### Boundaries: smásvæði 2021

- **Publisher:** Hagstofa Íslands, served from the national geoserver. Catalogue record:
  `https://gatt.lmi.is/geonetwork/srv/api/records/26cf063e-51b3-459e-afd2-934b55250d48`
  ("Smásvæði 2021 / Minor Statistical Output Areas (MSOA)"); its constraint field says
  "No conditions apply to access and use" (INSPIRE `noConditionsApply`). Statistics Iceland's
  CC BY 4.0 statement covers it as well.
- **Download (one GET, verified, 5.5 MB as GeoJSON in WGS84):**
  `https://gis.is/geoserver/Hagstofan/wfs?service=WFS&version=1.1.0&request=GetFeature&typeName=Hagstofan:smasvaedi_2021&outputFormat=application/json&srsName=EPSG:4326`
- **Native CRS:** EPSG:3057 (ISN93 / Lambert 1993); the server reprojects on request. Other
  layers on the same service use EPSG:8088 (ISN2016).
- **Features:** 205 MultiPolygons. **Id column: `smsv`** (`s0101`…). Other columns: `smsv_label`,
  `smsv_label_en` ("Southwest excl. Reykjanesbaer - 3101"), `tlsv` (talningarsvæði, `31`),
  `tlsv_label`, `tlsv_label_en`, `hxsv`, `hxsv_label_en`, `nuts3`, `nuts3_label_en`, `dataset`,
  `pubdate` (2022-11-14).
- Capabilities: `https://gis.is/geoserver/Hagstofan/wfs?service=wfs&request=getcapabilities&version=1.1.0`
  (28 layers; also `Hagstofan:smasvaedi_manntal_2011` and `Hagstofan:thettbylisstadir`, urban
  localities; neither fetched).
- Not checked: whether polygons are clipped to the coastline (coordinates looked coastal, but no
  visual check was made).

---

## 2. Addresses: Staðfangaskrá (HMS). Open, complete, verified

- **Publisher:** Húsnæðis- og mannvirkjastofnun (HMS; the register moved there from Þjóðskrá /
  Registers Iceland). Municipalities do the registering.
- **The old CSV URLs are dead:** `https://www.skra.is/Stadfangaskra.csv` 404;
  `https://fasteignaskra.is/Stadfangaskra.csv` no response;
  `https://www.fasteignaskra.is/gogn/grunngogn-til-nidurhals/stadfangaskra/` (the catalogue's
  "HMS download service" link) 404. `hms.is` answered 429 to the one request made; its pages were
  not read.
- **Current download, verified: the HMS geoserver WFS, whole register as CSV in one GET**
  (38.4 MB, 35 s, UTF-8, no key):
  `https://gis.fasteignaskra.is/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=public:Stadfangaskra&outputFormat=csv`
  (`outputFormat=application/json` also works; capabilities at
  `https://gis.fasteignaskra.is/geoserver/wfs?request=getcapabilities`, layer title
  `STADFANGASKRA_v0101`.)
- **Rows: 140,094** (the server's own `numberMatched` agrees). One row per staðfang (an address
  point: a building entrance, a plot, a farm, a summer house), **not per flat**. 115,816 have a
  house number; 14,160 a letter; all have coordinates and a name; 11 lack a postcode;
  176 distinct postcodes; 61 municipalities; 20,616 distinct street/name + postcode pairs.
  Live: newest `DAGS_LEIDR` was 2026-12-08 (today).
- **CRS:** geometry column `HNIT` is WKT in EPSG:3057 (ISN93); WGS84 is already in two columns,
  so no reprojection is needed.
- **Columns:** `FID, HNITNUM, SVFNR, BYGGD, LANDNR, HEINUM, MATSNR, POSTNR, HEITI_NF, HEITI_TGF,
  HUSNR, BOKST, VIDSK, SERHEITI, DAGS_INN, DAGS_LEIDR, GAGNA_EIGN, TEGHNIT, YFIRFARID,
  YFIRF_HEITI, ATH, NAKV_XY, HNIT, N_HNIT_WGS84, E_HNIT_WGS84, NOTNR, LM_HEIMILISFANG,
  VEF_BIRTING, HUSMERKING`
  - `HEITI_NF` street or place name, nominative ("Laugavegur"); `HEITI_TGF` the same in the
    dative, as addresses are written ("Laugavegi"). They differ on 104,201 of 140,094 rows.
  - `HUSNR` number, `BOKST` letter, `VIDSK` suffix ("lóð", "land", "frístundalóð"), `SERHEITI`
    building name (874 rows), `HUSMERKING` the number as displayed ("8", "34B").
  - `POSTNR` postcode (3 digits), `SVFNR` municipality number (4 digits; hold-out key),
    `BYGGD` settlement number within it.
  - `N_HNIT_WGS84` latitude, `E_HNIT_WGS84` longitude.
  - `HEINUM` address id (7 digits), `LANDNR` land parcel, `HNITNUM` coordinate id.
  - `TEGHNIT` coordinate type (0: 80,244; 4: 32,808; 1: 17,042; 2: 7,900; 5: 1,468; 3: 538;
    the catalogue record explains the codes, not transcribed), `YFIRFARID` reviewed flag.
  - Example: `Laugavegur | Laugavegi | 26 | 101 | 64.14537755, -21.92824802`.
- **Licence**, as written in the catalogue record
  (`https://gatt.lmi.is/geonetwork/srv/api/records/%7BA879D973-CA98-49D7-AA50-7BC35047E461%7D`):
  "Leiðbeiningar varðandi endurnot opinberra upplýsinga": the Icelandic government's open
  licence, modelled on the UK Open Government Licence v3 (the record links to it). Perpetual,
  free, commercial use allowed, may copy, publish, adapt and combine. Must state the source;
  the default wording is "Byggir á upplýsingum frá" + the rights holder, i.e.
  **"Byggir á upplýsingum frá HMS"**. Access: "no limitations to public access".
- **OSM comparison:** the Geofabrik extract has 104,516 objects with `addr:housenumber` and
  118,412 with `addr:postcode`, against 115,816 numbered points in the register: roughly 90%.
  OSM in Iceland evidently carries an import of this register, so it is not an independent
  answer key. Hold out municipalities by `SVFNR` instead (as `nl.py` does with the BAG).

---

## 3. Postcodes

- **Format:** three digits, written before the town: "101 Reykjavík". First digit is the region
  (1 Reykjavík, 2 capital suburbs and Suðurnes, 3 West, 4 Westfjords, 5 North-west, 6 North-east,
  7 East, 8 South, 9 Vestmannaeyjar).
- **Points, recommended: derive from Staðfangaskrá** (`POSTNR`, the middle of each code's
  addresses, as `build_nl_postcodes` does). 176 codes with addresses. Medians computed here:
  101 → 64.1457, -21.9355 (3,250 points); 600 → 65.6766, -18.1012 (3,561); 870 → 63.4185, -19.0068 (338).
- **Polygons (open, verified):** Byggðastofnun (the Icelandic Regional Development Institute,
  which now administers postcodes), layer `byggdastofnun:postnumer`:
  `https://gis.natt.is/geoserver/byggdastofnun/wfs?service=WFS&version=1.1.0&request=GetFeature&typeName=byggdastofnun:postnumer&outputFormat=application/json&srsName=EPSG:4326`
  5.8 MB GeoJSON, 201 MultiPolygons, 176 distinct codes. Columns: `postnumer` (integer),
  `stadur` (town), `flokkun_postnumera` (class, e.g. "Þéttbýli"), `dagsheimildar`,
  `dagsleidrettingar` (latest 2025-01-17 in the sample), `heimild`, `tengidalkur_hagstofan`
  ("580 Siglufjörður"), `uuid`. Licence, from the catalogue record
  (`https://gatt.lmi.is/geonetwork/srv/api/records/22e98d21-a86b-4b62-ad58-a6d17703b612`):
  "Öllum er heimilt að afrita, endurnýta og birta gögnin að vild", with the credit
  **"Byggt á gögnum frá Byggðastofnun"**. Useful for homes (below): turning a drawn area into a
  postcode list.
- **GeoNames** `https://download.geonames.org/export/zip/IS.zip` (3.5 kB, 200): 195 rows, full
  3-digit codes, but only **82 distinct points** (26 codes share one Reykjavík point: 101 to 105
  all sit at 64.1355, -21.8954). It has about 19 codes the register lacks (probably PO-box codes
  such as 121 to 130; not checked one by one). Not good enough on its own; use it at most to
  fill codes with no addresses.

---

## 4. Public transport (GTFS)

- **Mobility Database** (`feeds_v2.csv`, the copy in the shared research folder): **1 GTFS feed
  for IS**, active and official (`tld-4056`, "Strætó BS, Reykjanesbær, Akureyri"), plus one GBFS
  (Donkey Republic bikes, Reykjavík).
- **Strætó GTFS, keyless, verified:** `https://opendata.straeto.is/data/gtfs/gtfs.zip`
  (http and https both 200; 20.8 MB; Last-Modified 2026-12-01). Mirror:
  `https://files.mobilitydatabase.org/tld-4056/latest.zip` (same 20,756,533 bytes, 2026-12-03).
  - Contents: 3 agencies (Strætó BS; Reykjanesbær; Akureyri), all `Atlantic/Reykjavik`;
    70 routes, all buses (`route_type` 3); 1,284 stops; 22,034 trips; 672,167 stop times;
    `calendar.txt` 2026-11-19 to 2027-03-14 plus `calendar_dates.txt`. No `feed_info.txt`.
  - **It does cover the countryside buses:** capital routes 1 to 36 and night routes 101 to 106;
    regional routes 50 to 96 (51 Reykjavík–Selfoss–Vík–Höfn, 55 KEF airport, 56 Egilsstaðir–Akureyri,
    57 Akureyri–Reykjavík, 59 Borgarnes–Hólmavík, 66 Patreksfjörður–Bíldudalur, 78 Siglufjörður,
    79 Húsavík, 82 Snæfellsnes, 91 to 96 the East fjords); Akureyri town buses A1 to A6;
    Reykjanesbær R1, R3, R4; P25 to P92 (on-demand routes, not examined). Stops span
    -23.98 to -13.67, 63.42 to 66.15.
  - **Licence** (read on `https://www.straeto.is/en/open-data`): modelled on the UK Open
    Government Licence; "a perpetual licence for the permanent use of the information anywhere,
    free of charge"; may copy, publish, adapt, use commercially; credit the source. Real-time
    data needs an application; timetables do not.
- **Not in any feed found:** Ísafjörður and the northern Westfjords (no stop matching Ísafjörður),
  Vestmannaeyjar town buses and the Herjólfur ferry, the Baldur ferry (Breiðafjörður), Hrísey and
  Grímsey ferries, airport coaches (Flybus, Airport Direct), highland and tourist buses, domestic
  flights. No rail exists. No FlixBus. I did not search operators' own sites for these.
- One feed, one `Feed(...)`, `region_tz="Atlantic/Reykjavik"`.

---

## 5. Homes

**Rung 1, an official or free API:** none found. HMS publishes sale and lease registers
(transactions), not homes on the market. Not searched exhaustively.

**Portals probed (plain curl, a browser-like User-Agent, 2 to 6 requests each):**

### myigloo.is (rentals): keyless JSON with a bounding box. Rung 2 and rung 4, both verified

- Igloo (formerly Leiguskjól), the main rental marketplace. 938 listings nationwide today.
- **Search API** (found in the site's own page payload, then called directly, 200, JSON, no key
  or cookie):
  `https://rent-api.myigloo.is/api/listings/?include_locations=true&order_by=-published_at&page=1&page_size=12&sw_lat=64.135&sw_lng=-21.96&ne_lat=64.155&ne_lng=-21.90`
  returned `count: 210` for central Reykjavík, 12 items, all inside the box
  (lat 64.1365 to 64.1524, lng -21.9528 to -21.9194).
  - Response: `count`, `next`, `previous`, `items[]`, `locations[]` (with
    `include_locations=true`: **every** match, not just the page: `listing_id`, `location_lat`,
    `location_lng`), `regions`, `boundaries`, `meta`.
  - Item fields: `id`, `price.price` ("310000.00"), `price.currency.code` (ISK),
    `price_formatted`, `size` (m²), `rooms`, `bedrooms`, `bathrooms`, `available_from`,
    `listing_type.tag` (apartment…) and `.category.tag` (residential), `short_address`,
    `address.street_name`, `.street_number`, `.postal_code.code`, `.city.name`,
    `address.location.lat/lng`, `images[].image.file_field` (and `smaller`, `card_sized`, on
    `myigloo.is/media/…`), `published_at`, `pet_friendly`, `is_new`.
  - Other filter names seen in the site's state (not exercised): `min_rooms`, `max_rooms`,
    `min_bedrooms`, `max_bedrooms`, `min_bathrooms`, `max_bathrooms`, `min_size`, `max_size`,
    `min_price`, `max_price`, `listing_type`, `amenity`, `regions`, `area`, `allowed_pets`,
    `available_from`, `contract_duration`, `furniture`, `order_by`.
  - No polygon parameter seen: fetch the drawn area's box and clip to the polygon ourselves.
- **Shareable link (rung 4), verified:**
  `https://myigloo.is/listings?sw_lat={s}&sw_lng={w}&ne_lat={n}&ne_lng={e}`
  The server-rendered page for the box above carried `count 210` and the matching API URL in its
  payload, so the page honours the box. Listing pages: `https://myigloo.is/listings/{id}`.
- Terms: `https://myigloo.is/legal/user-terms` exists, **not read**. Igloo sells an API product
  (`/products/api`, page fetched but not read through); the endpoint above is the website's own.

### fasteignir.visir.is (branded "Fasteignir.is"; sale and rent): postcode lists only

- The biggest for-sale portal reachable. No map-bounds, radius or polygon search: the site's JS
  bundle (`/minify/?g=v2-js…`, read) has no `bounds`, `polygon` or `radius`, only `zip`.
- **Results endpoint** (from the bundle, `resultRequestBaseurl:'/ajaxsearch/getresults'`; called
  with `X-Requested-With: XMLHttpRequest`, 200): returns an **HTML fragment**, 25 cards a page.
  `https://fasteignir.visir.is/ajaxsearch/getresults?stype=sale&zip=101` → "563" results;
  `…?stype=rent&zip=101,105,107` → "361" results (comma-separated postcodes work; the rent tab
  mixes in commercial property and some sale-priced cards, so filter by `category`).
  Parameters (the hidden `tracker-*` inputs): `stype` (sale | rent), `zip`, `category`, `price`
  (from,to), `area` (from,to m²), `room`, `bedroom`, `bathroom`, `age`, `tag`, `keyword`,
  `description`, `timespan`, `sort`, `page`, `viewmode`.
  Categories: 2 Fjölbýli (flat), 1 Einbýli (detached), 4 Raðhús/Parhús, 7 Parhús, 17 Hæð,
  3 Atvinnuhúsnæði (commercial), 6 Sumarhús, 35 Hesthús, 8 Jörð/lóð, 36 Óflokkað.
- Cards give: property id (`/property/{id}`), street and number, postcode and town, type, m²,
  rooms, bathrooms, bedrooms, price ("68.900.000 kr." or "Tilboð" = offers), one photo
  (`https://api-beta.fasteignir.is/pictures/{id}/…-640x400.jpg`). **No coordinates in the
  results**; the property page has them (`/property/1104509` contained
  `64.14178029&lon=-21.9303747`). Cheaper: geocode the card's street + number + postcode against
  Staðfangaskrá.
- **Shareable link (rung 4 by postcode), from the bundle's submit handler, not opened in a
  browser:** `https://fasteignir.visir.is/search/results/?stype=sale#/?zip=101,105,107&category=2,1`
  (and `stype=rent`; also `price=a,b`, `area=a,b`, `room=a,b`, `bedroom=a,b`). The filters live in
  the URL fragment and are applied by the page's script; the plain page
  `…/search/results/?stype=sale&zip=101` returned no cards server-side.
- `robots.txt` disallows `/system/`, `/modules/`, `/admin/`, `/agency/` and similar, not
  `/search/` or `/ajaxsearch/` (first 9 lines read).
- So: turn the drawn area into the postcodes it touches (Byggðastofnun polygons), ask for those,
  geocode, clip. Reykjavík postcodes are small (101, 102, 103, 104, 105, 107, 108…); outside the
  capital a postcode is a whole town plus countryside, which is still a fair match for a commute area.

### Refused or not usable

- **mbl.is/fasteignir** (Morgunblaðið's portal, the other big one): `403`, Cloudflare
  "Just a moment…" challenge on the first request. Stopped. Its URL scheme and any map search
  are **unverified**.
- **leiga.is:** 200, but it is "Skráning leigusamninga" (lease registration), not listings.
- **fasteignaleit.is:** no connection (curl 000). Probably not a live site.
- Not probed: bland.is (classifieds), Facebook groups (a large share of Icelandic rentals),
  individual agencies, leigulistinn.is.

**Recommendation:** rent → Igloo API (bbox) plus the Igloo link; buy → fasteignir.visir.is by
postcode list plus its link. Both rungs 2 and 4 are met for both channels; rung 3 (a polygon in a
URL) exists nowhere. `LISTINGS` would need two sources by channel.

---

## 6. OSM specifics

- **Extract:** `https://download.geofabrik.de/europe/iceland-latest.osm.pbf` (redirects twice,
  200; **65.0 MB**; data to 2026-12-07T17:49Z). openstreetmap.fr has no
  `extracts/europe/iceland-latest.osm.pbf` (404). Downloaded, counted with osmium, deleted.
- **Admin levels** (counted in the extract; names match the OSM wiki's Iceland row: Regions
  "Landshlutar", Municipalities "Sveitarfélög", Districts "Hverfi", Neighbourhoods "Hverfahlutar"):
  - 2: Ísland (1)
  - 5: 8 regions (Höfuðborgarsvæðið, Suðurnes, Vesturland, Vestfirðir, Norðurland vestra,
    Norðurland eystra, Austurland, Suðurland)
  - 6: 61 municipalities (Akureyrarbær, Borgarbyggð, Bláskógabyggð…): matches the register's 61
  - 8: 1 (Álftanes, a leftover)
  - 9: 16 districts (Breiðholt, Grafarvogur, Hlíðar, Laugardalur…, in Reykjavík and Kópavogur)
  - 10: 105 neighbourhoods
  - Nothing at 3, 4 or 7.
  - **What people write after a place:** the postcode and the postal town ("Laugavegur 26,
    101 Reykjavík"), not a region or municipality. The postal town often differs from the
    municipality (Selfoss is in Árborg, Akureyri in Akureyrarbær). Suggest levels `(2, 5, 6)`,
    showing 6, `home="Ísland"`; and take a place's label from the postcode's town
    (`stadur` in the postcode polygons) where possible.
- **Speeds** (OSM wiki "Default speed limits", Iceland row, citing Umferðarlög 77/2019 arts. 37-38;
  km/h): urban **50**; rural **80** (gravel and other); rural with asphalt or concrete surface
  **90**; living street 10; pedestrian zone 10; parking lot 15. **No motorway class** in law, and
  the extract has no `highway=motorway` at all (trunk 1,695 ways, primary 2,908).
  - In the data: `maxspeed` on 22,167 ways, plain numbers only (30: 9,099; 50: 5,130; 90: 2,452;
    40: 1,621; 80: 1,180; 15: 1,099; 60; 70). **No `maxspeed=IS:urban` style values.** The
    implied-limit convention exists only as `maxspeed:type` and barely: `IS:rural` 93,
    `IS:urban` 66, `IS:zone30` 29, `IS:trunk` 10, `sign` 136.
  - A profile needs: default 50 in built-up areas, 90 on paved rural roads, 80 on unpaved
    (`surface=gravel` 14,695 ways, `unpaved` 5,733), and something much lower for `highway=track`
    (13,874) and F-roads (highland roads, closed in winter, 4x4 only: tag conventions for these
    were not researched). Many residential streets are signed 30.
- **Time zone:** `Atlantic/Reykjavik`, UTC+0 all year, no daylight saving (the GTFS agencies
  use it).
- **Street words.** Names are one word, the generic part is the ending, and there are no
  abbreviations in use. Endings counted in the register's `HEITI_NF` (rows): -gata 10,393;
  -braut 9,793; -vegur 9,278; -holt 5,116; -tún 3,878; -hlíð 3,702; -ás 3,677; -land 3,239;
  -staðir 3,006 (farms, not streets); -gerði 2,768; -vellir 2,665; -stígur 2,129; -sel 2,022;
  -bakki 1,933; -hraun 1,919; -byggð 1,844; -nes 1,734; -lundur 1,673; -berg 1,459;
  -stræti 1,398; -brekka 1,360; -mýri 1,303; -hólar 1,273; -grund 1,170; -rimi 1,023; -hagi 992;
  -teigur 990; -garður 929; -flöt 904; -tröð 847; -fold 823; -sund 746; -gil 744; -tangi 734;
  -hvarf 726; -vangur 652; -melur 591; -lind 567; -engi 550; -mói 539; -kór 518; -hamrar 490;
  -hjalli 463; -borgir 443; -salir 433; -kvísl 398; -heimar 363; -leiti 308; -torg 106.
  Many of these are also town and farm endings (-nes, -holt, -staðir, -bær, -vík), so only
  -gata, -vegur, -braut, -stígur, -stræti, -tröð, -sund, -torg are safe as "this is a street".
- **Number after the street:** "Laugavegur 26", letters attached ("Bragagata 34B"), flats
  written after ("Ægisgata 5 - íb. 203").
- **The declension problem (real, measured):** addresses are written in the dative. 74% of
  register rows have `HEITI_TGF` ≠ `HEITI_NF`: Laugavegur → Laugavegi, Sæmundargata →
  Sæmundargötu, Austurvegur → Austurvegi, Höfði → Höfða. OSM `name` and `addr:street` hold the
  nominative; people type either. **Index both columns** for every address and street. For OSM
  streets not in the register, the regular patterns cover most: -gata → -götu, -vegur → -vegi,
  -braut → -braut, -stígur → -stíg, -stræti → -stræti, -tún → -túni, -holt → -holti,
  -bakki → -bakka, -hlíð → -hlíð, -sund → -sundi, -tröð → -tröð, -ás → -ási, -gerði → -gerði,
  -vellir → -völlum, -hagi → -haga, -melur → -mel, -teigur → -teigi, -garður → -garði
  (these patterns are from knowledge of the language, spot-checked against only the four register
  examples above; the register itself is the authority).
- **Letters:** þ, ð, æ, ö and the accented vowels á é í ó ú ý. Without an Icelandic keyboard
  people type þ → th, ð → d, æ → ae, ö → o, and drop accents ("Thingvellir", "Hafnarfjordur",
  "Saebraut"). Statistics Iceland's own English labels do this ("Vesturbaer", "Breidholt",
  "Reykjanesbaer", "Haaleiti"). Accent folding alone won't map þ → th or æ → ae: the folding
  table needs those four added (and ð → d, which Unicode decomposition does not give).
- Country names to drop from the end of a query: "Ísland", "Island", "Iceland", "IS".

---

## 7. Bounding box and sanity places

- **Box:** `[-24.7, 63.2, -13.3, 66.7]` (west, south, east, north). Register addresses span
  -24.5316 to -13.5125, 63.3177 to 66.5645 (Grímsey in the north, Vestmannaeyjar in the south);
  Geofabrik's own box is wider (-25.74, 62.85, -12.42, 67.50) because of sea. No distant
  territories to leave out.
- **Places** (coordinates from the register unless noted):
  1. City: **Reykjavík**: Laugavegur 26, 101 → 64.14538, -21.92825
  2. City: **Akureyri**: postcode 600's middle → 65.6766, -18.1012
  3. University: **Háskóli Íslands** main building, Sæmundargata 2, 102 Reykjavík
     (dative "Sæmundargötu 2") → 64.14052, -21.94930
  4. Small town: **Vík í Mýrdal**: Austurvegur 1, 870 Vík → 63.42189, -19.01259
  5. Postcode: **640** (Húsavík) → 66.0424, -17.3397 (955 address points)

---

## What I did not get to

- Health and crime measures for small areas (none found; crime only by region).
- Reading HMS's own web pages for the address register (hms.is gave 429 once; the licence text
  is from the national metadata catalogue record instead).
- mbl.is/fasteignir (Cloudflare 403 on first request): nothing known about its search.
- The terms of use of myigloo.is and fasteignir.visir.is (not read).
- Opening the two portal link templates in a real browser (Igloo's was confirmed from the
  server-rendered payload; visir's is from its JS only).
- Ferries, Westfjords and Vestmannaeyjar local buses, airport coaches: no feeds looked for
  beyond the Mobility Database.
- F-road and winter-closure tagging; the `TEGHNIT` code meanings; whether the 19 extra GeoNames
  codes are PO boxes; whether smásvæði polygons are cut at the coast.
- Overpass was down (502), so OSM counts come from the Geofabrik extract instead (done).
- Protomaps basemap sizing for the box (not run).
