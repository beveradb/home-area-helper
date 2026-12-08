# Switzerland (`ch`): data sources, researched 2026-12-08

Everything below was fetched in this session with `curl` (generic User-Agent) unless marked
**unverified**. Downloads were inspected under `research/ch/` and the big ones deleted.

Overall: **medium**. Addresses, postcodes, boundaries and public transport are as easy as any
country (one keyless national file each). Homes have a keyless official-looking API for rentals
(Flatfox) but every big portal refused a plain fetch. The neighbourhood measure is the weak
point: nothing national and open is finer than the commune, and half the population lives in
communes of more than 10,000.

## 1. Neighbourhood measure

### What exists and what is open

| Candidate | Open? | Finest area | Verdict |
|---|---|---|---|
| **Swiss-SEP 3** (Swiss neighbourhood index of socioeconomic position, ISPM Bern / Swiss National Cohort) | **No.** BORIS record `https://boris-portal.unibe.ch/entities/product/8fb9dd20-d609-4b09-950b-ae74d242544a`: "Data Availability: Restricted", file `ssep3_user_geo.csv` (about 107 MB, 1,527,173 rows = one per building neighbourhood, with deciles) only by "Request a copy" after signing a data contract with the SNC, "free of charge for research purposes" (search result of the record page; the record page itself was not fetched by curl) | building | Ruled out by the agreement, not by the licence. Its ingredients (rent per m², education and occupation of the household head, crowding) are clean. Worth an email from Andrew if he wants it: it is exactly the right thing |
| **ESTV direct federal tax statistics, key figures per commune** | **Yes** | commune (2,131) | **Recommended base.** See below |
| ESTV income classes per commune | Yes | commune | Second ingredient (share of low incomes) |
| FSO STATPOP hectare grid | Yes | 100 m cell | No socio-economic variable: population by age, sex, **nationality, birthplace**, length of residence, household size. Useful only for population weights and for cutting empty land out of zones |
| FSO STATENT hectare grid | Yes | 100 m cell | Jobs and workplaces by sector. Not a deprivation measure |
| FSO GWS (buildings and dwellings) hectare grid | **unverified** (asset ids `ag-b-00.03-10-GWS2023/2024` returned 404; the right id was not found) | 100 m cell | Buildings by period, dwellings by rooms/area: housing-stock, not deprivation |
| FSO "City Statistics" quarters (`px-x-2105000000_302`, `_303`) | Yes (PxWeb API) | 269 quarters in the City Statistics cities | Demographic and housing indicators only (below). No income |
| Stadt Zürich median incomes per Stadtquartier | Yes, CC0 | 34 quarters | Verified, below |
| Basel-Stadt tax statistics per Wohnviertel (`data.bs.ch` dataset `100165`, CC BY) | Yes (catalogue entry seen; file not downloaded) | 21 Wohnviertel | Lead |
| Geneva CATI-GE (index of precarity per sous-secteur) | **unverified** (not fetched) | sous-secteur | Lead |
| FSO USPAT (new "space-related statistical base units") | Geometry open; **no statistics found published on it** | USPAT1: 3,607 units (about 2,500 people each); USPAT2: 751 | Would be the ideal zone geography; nothing to put in it yet. Watch it |
| ESTV by postcode | Not found. ESTV publishes cantons and communes only | — | — |

### Recommended: ESTV key figures per commune

- Publisher: Eidgenössische Steuerverwaltung (ESTV), "Statistische Kennzahlen direkte
  Bundessteuer, natürliche Personen". Index page (fetched):
  `https://www.estv.admin.ch/de/statistiken-zur-direkten-bundessteuer`
- File, tax year **2022** (the newest key-figures file linked on 2026-12-08), all taxpayers
  with and without a tax bill:
  `https://www.estv.admin.ch/dam/de/sd-web/amXSFCORT76a/statistik-dbst-np-kennzahlen-ohne-2022.xlsx`
  (200, 690,609 bytes, xlsx). Note the odd naming: this "ohne" file's own title reads "mit und
  ohne Belastung" (everyone); `…kennzahlen-mit-2022.xlsx`
  (`/dam/de/sd-web/7qDsxwrQmzdL/`) is taxpayers with a bill only.
- Sheet `Gemeinden - Communes`: 2,148 rows (header + communes), one row per commune with
  `Einheit ID = T` (total). Columns: `Kantonsnummer`, `Kanton`, `Gemeindenummer` (FSO commune
  number: the join key), `Gemeinde`, `Einheit ID`, `Einheit`, `stpf` (taxpayers), `snpstbetr`,
  `mean_stbetr`, `median_stbetr`, `gini_stbetr`, `mean_steink`, **`median_steink`** (median
  taxable income), `gini_steink`, `mean_steinka`, `median_steinka` (equivalised), `gini_steinka`,
  `mean_reink`, `median_reink` (median net income), `gini_reink`, `mean_reinka`,
  **`median_reinka`** (median equivalised net income: the best single figure), `gini_reinka`.
  Cantons and Switzerland sheets add percentiles.
- Scores, CHF. **Higher = better off.** We would rank into tenths ourselves.
- Second file, tax year **2023**, income classes per commune:
  `https://www.estv.admin.ch/dam/de/sd-web/krlJTZvG3JLA/statistik-dbst-np-gemeinden-2023-500.xlsx`
  (200, 1,654,431 bytes). Sheets `511`…`524`; sheet `511` = number of taxpayers per commune by
  class of net income (`0`, `1 - 30'000`, `30'001 - 40'000`, `40'001 - 50'000`,
  `50'001 - 75'000`, `75'001 - 100'000`, `100'001 - 200'000`, `200'001 - 500'000`,
  `500'001 - 1'000'000`, `1'000'001 - u.m.`, `Total`), 2,166 rows; cells under the disclosure
  limit are `- `. Gives "share of taxpayers under CHF 30,000/40,000" as a low-income ingredient.
  Landing page for commune files (fetched with WebFetch):
  `https://www.estv.admin.ch/de/statistiken-natuerliche-personen-gemeinden-1983-bis-heute`
- Licence: **no licence statement found on the ESTV pages** (only a generic "Rechtliches" link).
  Federal administration content; record as "© ESTV, terms not stated".
- Protected characteristics: none (income only; the split by married/single-parent/other exists
  in the canton sheets, use the total).
- Caveats: persons taxed at source (many foreign workers) are excluded; a taxpayer is a tax
  unit, not a household; tax-haven communes (Zug, Schwyz, Vaud lakeside) have extreme means: use
  medians.

### How coarse is the commune? (from STATPOP 2024, computed here)

2,131 communes, 9,051,029 residents; **median commune 1,717 people** (so most of the country is
already at neighbourhood size); but **177 communes over 10,000 hold 4.49 million (50%)**, and
Zürich is one commune of about 440,000. So: commune-level works for villages and small towns,
and says nothing within any city.

### Filling the cities (optional, city by city)

- **Zürich** (verified): `https://data.stadt-zuerich.ch/dataset/fd_median_hhaequeinkommen_quartier_od100a/download/WIR100OD100A.csv`
  (308 kB, CC0 per the city's CKAN): `StichtagDatJahr` (2013…2023), `QuarSort`, `QuarCd`,
  `QuarLang`, `HHtypSort`, `HHtypCd`, `HHtypLang`, `aequEK_p50`, `aequEK_p25`, `aequEK_p75`
  (equivalised household income, 34 Stadtquartiere). Also `…/fd_median_einkommen_quartier_od1003/download/WIR100OD1003.csv`.
  Quarter boundaries: the city's geodata portal (**unverified**).
- **Basel**: `data.bs.ch` datasets `100165` (tax key figures per Wohnviertel since 1991, CC BY)
  and `100543` (household income distribution per Wohnviertel, CC BY 4.0): catalogue seen, files
  not opened.
- **FSO City Statistics quarters** (PxWeb API, verified:
  `https://www.pxweb.bfs.admin.ch/api/v1/de/px-x-2105000000_303/px-x-2105000000_303.px`): 268
  quarters, 2013–2023; indicators: households, persons per household, share of one-person
  households, share of lone pensioners, share of households with children, dwellings, share of
  single-family houses, persons per dwelling, **m² living space per person**, **share of
  overcrowded dwellings (>1 person per room)**. Table `_302` is demographic (age, **nationality,
  birthplace**: leave out). Only crowding and space per person are usable, and they are weak.
  Boundaries: "Quartiergrenzen von Schweizer Städten" on opendata.swiss (asset `30487002`, not downloaded).
- Geneva (CATI-GE), Bern, Lausanne, Winterthur, Lucerne, St. Gallen: each city or canton has
  its own statistics office; not researched.

A mixed map (communes plus quarters in three or four cities, from different years and
definitions) needs care in how it is described: the quarter figures are not comparable with the
ESTV commune medians without rescaling within the city.

### Boundaries

- **Communes: swissBOUNDARIES3D** (swisstopo), release 2026-01:
  `https://data.geo.admin.ch/ch.swisstopo.swissboundaries3d/swissboundaries3d_2026-01/swissboundaries3d_2026-01_2056_5728.gpkg.zip`
  (200, 37,361,779 bytes; also `.shp.zip`, `.gdb.zip`, `.xtf.zip`). CRS **EPSG:2056** (LV95;
  heights LN02). Layer and column names not opened here: the commune layer is
  `tlm_hoheitsgebiet` with `bfs_nummer` (**unverified, from memory**), which joins ESTV's
  `Gemeindenummer`. New releases each January: find them in the STAC collection
  `https://data.geo.admin.ch/api/stac/v1/collections/ch.swisstopo.swissboundaries3d/items`
  (16 items; the newest id sorts last).
- Lighter alternative: FSO generalised commune boundaries,
  `https://dam-api.bfs.admin.ch/hub/api/dam/assets/34367751/master` (200; "ag-b-00.03-875-gg25",
  opendata.swiss terms "BY").
- Commune mergers: ESTV 2022 uses the commune list of its tax year; boundaries of 2026 have
  fewer communes (2,131 in STATPOP 2024 vs 2,147 ESTV rows). A merge table (FSO "historisiertes
  Gemeindeverzeichnis") is needed: **not fetched**.
- **USPAT** (if statistics ever appear):
  `https://dam-api.bfs.admin.ch/hub/api/dam/assets/32013008/master` (29,063,889 bytes zip;
  `USPAT1.gpkg`: layer `USPAT1`, 3,607 multipolygons, columns `U1_ID`, `U1_NAME`, `KT_ID`,
  `U1_TYP`, `U1_GR_TYP`, `U1_GR_JR`; `USPAT2.gpkg`: 751, `U2_ID`, `U2_NAME`, `KT_ID`), LV95.
- Licence, swisstopo free geodata (page read:
  `https://www.swisstopo.admin.ch/en/terms-of-use-free-geodata-and-geoservices`): data "may be
  used, distributed and made accessible … enriched and processed and also used commercially";
  "A reference to the source is mandatory": "©swisstopo" or "Federal Office of Topography swisstopo".

### Hectare grids (for reference)

- STATPOP 2024: `https://dam-api.bfs.admin.ch/hub/api/dam/assets/36171301/master` (200,
  13,156,696 bytes zip): `STATPOP2024.csv` (68 MB, 347,736 inhabited hectares, `;`),
  `STATPOP2024_GMDE.csv` (per commune, 2,131 rows), `STATPOP2024_NOLOC.csv`, variable list xlsx.
  Columns: `ERHJAHR`, `PUBJAHR`, `RELI`, `E_KOORD`, `N_KOORD` (LV95, south-west corner),
  `BBTOT` (permanent residents), `BB11`–`BB16` (nationality), `BB21`–`BB30` (birthplace),
  `BBMTOT`, `BBM01`–`BBM19`, `BBWTOT`, `BBW01`–`BBW19` (five-year ages by sex), `BB41`–`BB46`
  (length of residence), `BB51`–`BB56` (residence a year ago), `HPTOT`, `HP01`–`HP06`
  (households by size), `HPI`. Values under 3 are published as 3. Page:
  `https://www.bfs.admin.ch/asset/de/ag-b-00.03-vz2024statpop` (redirects to statistik.admin.ch).
- STATENT 2023: `https://dam-api.bfs.admin.ch/hub/api/dam/assets/36073031/master` (200,
  13,614,222 bytes zip; `STATENT_2023.csv` 307 MB).
- Licence: opendata.swiss "terms_by" (free use, source must be named: "BFS/OFS").

## 2. Addresses

**Amtliches Verzeichnis der Gebäudeadressen** (swisstopo, from the federal register of buildings
and dwellings and cadastral surveying).

- URL: `https://data.geo.admin.ch/ch.swisstopo.amtliches-gebaeudeadressverzeichnis/amtliches-gebaeudeadressverzeichnis_ch/amtliches-gebaeudeadressverzeichnis_ch_2056.csv.zip`
  (200, **143,648,252 bytes**, last-modified 2026-12-07: updated daily or weekly). One CSV,
  469 MB, UTF-8 with BOM, `;`. Also `.gdb.zip` (149,952,412 bytes) and `.xtf.zip`. **LV95
  (EPSG:2056) only: there is no WGS84 version of the address file**, so the reader must project
  (swisstopo publishes approximate formulas; `pyproj`/`ogr2ogr` do it exactly).
- Columns: `ADR_EGAID` (address id), `STR_ESID` (street id), `BDG_EGID` (building id),
  `ADR_EDID`, `STN_LABEL` (street name), `ADR_NUMBER` (house number, can be `31.1`, `12a`),
  `BDG_CATEGORY`, `BDG_NAME`, `ZIP_LABEL` ("4052 Basel": postcode and locality together),
  `COM_FOSNR` (commune number), `COM_NAME`, `COM_CANTON`, `ADR_STATUS` (`real`/`planned`),
  `ADR_OFFICIAL` (`true`/`false`), `ADR_MODIFIED`, `ADR_EASTING`, `ADR_NORTHING`.
- Rows: **3,310,801**; all have coordinates; `real` 3,259,632, `planned` 51,169; official
  2,465,314; residential 1,607,634, partly residential 84,783, other residential 221,131,
  non-residential 1,262,042; 77,939 without a house number; 4,060 distinct `ZIP_LABEL`s.
- A Liechtenstein file exists beside it (`…_li_2056.csv.zip`).
- Licence: swisstopo free geodata terms (above): attribution "©swisstopo".
- Hold-out for the corpus: by `COM_FOSNR` (a town and a rural commune).

## 3. Postcodes

- Format: **4 digits**, written before the locality ("8001 Zürich"). One postcode can cover
  several localities and several communes; Liechtenstein uses the same scheme (9485–9498).
- **Best: postcode points from the address file** (middle of each postcode's addresses), as for
  the Netherlands: `ZIP_LABEL`'s first four characters.
- Official locality/postcode directory (**Amtliches Ortschaftenverzeichnis**, swisstopo):
  - points, WGS84: `https://data.geo.admin.ch/ch.swisstopo-vd.ortschaftenverzeichnis_plz/ortschaftenverzeichnis_plz/ortschaftenverzeichnis_plz_4326.csv.zip`
    (200, 193,504 bytes); LV95: `…_2056.csv.zip` (132,748 bytes). CSV `;`: `Ortschaftsname`,
    `PLZ4`, `Zusatzziffer`, `ZIP_ID`, `Gemeindename`, `BFS-Nr`, `Kantonskürzel`, `Adressenanteil`,
    `E`, `N` (in the 4326 file: longitude, latitude), `Sprache`, `Validity`. 5,719 rows, **3,190
    distinct 4-digit codes**.
  - polygons: `…_2056.shp.zip` (200, 40,794,887 bytes): `AMTOVZ_ZIP` and `AMTOVZ_LOCALITY`
    layers (LV95). Not needed unless postcode areas are drawn.
  - Licence: swisstopo free geodata terms.
- GeoNames `https://download.geonames.org/export/zip/CH.zip` (200, 87,247 bytes): 4,526 rows,
  3,358 distinct codes, full 4-digit codes with commune and canton. Not needed.

## 4. Public transport (GTFS)

- **One national feed, keyless:** `https://data.opentransportdata.swiss/dataset/timetable-2026-gtfs2020/permalink`
  → 302 to a signed object-storage URL valid 60 seconds (`gtfs_fp2026_20261205.zip`); a ranged
  GET returned 206, **total 289,582,593 bytes**. A HEAD on the signed URL returns 403: fetch
  with GET. Updated about twice a week. Covers SBB and every other operator in the national
  timetable (rail, PostAuto, city networks, boats, cable cars).
- The timetable year changes on 2026-12-13: the next feed is
  `https://data.opentransportdata.swiss/en/dataset/timetable-2027-gtfs2020/permalink`
  (listed as "future" in the Mobility Database; **not fetched**). The dataset name carries the
  year, so the `Source` URL must change each December.
- Terms (page read, `https://opentransportdata.swiss/en/terms-of-use/`): "Users are not required
  to register or pay in order to obtain and use the file-based data"; data may be "processed,
  analysed and published, including incorporating additional data"; "The URL
  opentransportdata.swiss must be cited as the source for raw data"; raw data kept must be
  updated as often as the source.
- Mobility Database (`feeds_v2.csv` already in `research/`): active GTFS schedule feeds tagged
  CH: the national aggregate (2026), a GTFS-Flex aggregate, and four French cross-border
  networks (Annemasse, Pays de Gex, Distribus Saint-Louis). Nothing else is needed.
- FlixBus: not in the Swiss feed's scope for international coaches; the existing Flix feed
  handling applies (**not checked for Switzerland**).

## 5. Homes

### Rung 1: an API

**Flatfox** (`flatfox.ch`, part of SMG Swiss Marketplace Group) has a public JSON API that
answered every request here without a key, cookie or special headers. Its docs page exists
(`https://flatfox.ch/en/docs/api/`, 200, JavaScript-rendered: terms not read, **licence
unverified**); `robots.txt` allows everything but account paths.

- **Pins in a box (verified):**
  `https://flatfox.ch/api/v1/pin/?west=8.46&south=47.33&east=8.60&north=47.42&max_count=1000`
  → JSON array of `{pk, smg_id, latitude, longitude, price_display, price_display_type,
  price_unit, selling_price, is_in_region, …}`. `max_count` above 1000 → 400 "Cannot exceed
  1000". Filters that worked: `offer_type=RENT|SALE`, `object_category=APARTMENT` (also seen:
  `HOUSE`, `INDUSTRY`). An unknown parameter (`polygon=`) was ignored: **box only, no polygon**;
  clip to the drawn area ourselves from the pin coordinates.
- **Details by id (verified):** `https://flatfox.ch/api/v1/public-listing/?pk=86617217&pk=86616969`
  → `{count, next, results:[…]}` with `pk`, `url`, `offer_type`, `object_category`,
  `object_type`, `price_display`, `price_unit`, `rent_net`, `rent_charges`, `rent_gross`,
  `number_of_rooms`, `livingspace`, `floor`, `street`, `zipcode`, `city`, `public_address`,
  `latitude`, `longitude`, `year_built`, `is_furnished`, `moving_date`, `images`,
  `cover_image`, `agency`, `description`, `attributes`, `published`, `status` … The list
  endpoint ignores the box parameters (`count` stayed 38,906 = all listings), so: pins first,
  then details by `pk`.
- Coverage: 38,906 public listings nationally, including commercial space and parking.
  **Mostly rentals**: the Zürich box above returned 1,000+ rental pins and 18 for sale. Good
  for "rent"; thin for "buy".

### Rung 2: portals' own search (all refused a plain fetch on 2026-12-08; stopped there)

| Portal | Probe | Result |
|---|---|---|
| Homegate (`homegate.ch`, SMG) | `/rent/real-estate/city-zurich/matching-list` | **403**, Cloudflare "Just a moment..." |
| ImmoScout24 (`immoscout24.ch`, SMG) | `/en/real-estate/rent/city-zuerich` | **403** |
| Newhome (`newhome.ch`, cantonal banks) | `/en/rent/search/flat/city-zurich/list` | **403**, Cloudflare "Just a moment..." |
| Comparis (`comparis.ch`, aggregator) | `/immobilien/result/list?requestobject=…` | **403** |

One request each; nothing further was tried. A scraped adapter for sale listings would need
Andrew's yes to go through the service's transports (Swiss proxy, Firecrawl), as for Funda.
Homegate and ImmoScout24 share an owner and a back end with Flatfox (`smg_id` in Flatfox's pins).

### Rung 3: a drawn area in a link

None verified. Flatfox's own search page takes a **box** in its URL, found in its client bundle
(`main.326de63eb657.js`: the search URL is built from `{north, east, south, west, lat, lng,
query, offerType, objectCategory}`), and the page answered 200:

`https://flatfox.ch/en/search/?west={west}&south={south}&east={east}&north={north}`

(optionally `&offerType=RENT`: the parameter's exact spelling in the URL is from the bundle,
its effect **unverified** without a browser). Whether Homegate, ImmoScout24 or Comparis take a
drawn polygon in a URL could not be tested (blocked): check by hand in a normal browser.

### Rung 4: rough links

- Flatfox box link above (verified to load; the box's effect on the map is from the bundle).
- Homegate / ImmoScout24 / Newhome / Comparis place links: templates **unverified** (blocked), so
  none should be added until tested in a browser.

## 6. OSM specifics

- Extract: `https://download.geofabrik.de/europe/switzerland-latest.osm.pbf` (307 →
  `switzerland-261207.osm.pbf`, **553,106,517 bytes**). Liechtenstein is a separate extract;
  border regions (Konstanz, Basel's German and French suburbs, Geneva's French ring, Como) are
  in the neighbours' extracts.
- `admin_level` (OSM wiki `Template:Admin_level`, fetched): **4** cantons; 5 administrative
  regions (Bern's); **6** districts (Bezirke/Ämter/districts; Schaffhausen, Neuchâtel and Geneva
  have none); 7 circles; **8** communes; 9 city districts (Stadtkreise, "Kreis 7"); 10 quarters.
  People write the **canton** after a place, usually as its two letters ("Buchs SG", "Buchs AG",
  "Wil ZH"): pass `(4, 8)`, show 4, and accept the two-letter canton codes as alternative names
  (the `ISO3166-2` suffix, as for US states). Level 2 is "Schweiz/Suisse/Svizzera/Svizra".
- Speeds (OSM wiki `Default_speed_limits`, fetched; `Key:maxspeed` lists the tags): urban
  **50**, rural **80**, motorroad (Autostrasse) **100**, motorway **120** km/h; living street
  (Begegnungszone) 20. Tags: `CH:urban`, `CH:rural`, `CH:trunk`, `CH:motorway`. Zone 30 is
  widespread and is signed, so tagged.
- Time zone: `Europe/Zurich`.
- Street words, **number after the street in all three languages** ("Bahnhofstrasse 12", "Rue
  du Rhône 8", "Via Nassa 5"); Swiss German spelling has no ß ("Strasse", not "Straße"):
  - German: `-strasse`/`Strasse` (`-str.`, `Str.`), `-weg`, `-gasse` (`-g.`), `-platz` (`-pl.`),
    `-allee`, `-ring`, `-rain`, `-halde`, `-matte`, `-acker`, `-steig`, `-quai`, `-promenade`;
    often one word, like Dutch (recognise by ending). "Im …", "Am …", "Auf der …" street names
    without a street word are common ("Im langen Loh 19" is in the address file).
  - French: `rue` (`r.`), `avenue` (`av.`), `chemin` (`ch.`), `route` (`rte`), `boulevard`
    (`bd`), `place` (`pl.`), `quai`, `ruelle`, `impasse` (`imp.`), `passage`, `sentier`,
    `allée`. Unlike France, the number comes **after**.
  - Italian: `via`, `viale` (`v.le`), `vicolo`, `piazza` (`p.za`), `strada`, `corso`,
    `salita`, `contrada`.
  - Romansh (Graubünden): `via`, `veia`, `voa`, `plazza`, `streda`.
  - Country names to drop: Schweiz, Suisse, Svizzera, Svizra, Switzerland, CH.
- Places have names in two languages (Biel/Bienne, Genève/Genf/Geneva, Fribourg/Freiburg):
  index `name:de`, `name:fr`, `name:it`, `name:en`.

## 7. Bounding box and sanity places

- Bbox `[5.90, 45.80, 10.55, 47.85]` (the whole country; Liechtenstein falls inside it).
- Sanity places: Zürich (47.3769, 8.5417); Genève (46.2044, 6.1432); ETH Zürich Hauptgebäude,
  Rämistrasse 101, 8092 Zürich (47.3764, 8.5481); Appenzell (small town, 47.3310, 9.4086);
  postcode **3011** (Bern old town, about 46.948, 7.447). Second-language checks: "Rue du Rhône
  8, 1204 Genève"; "Via Nassa 5, 6900 Lugano"; "Buchs SG" vs "Buchs AG".

## What could not be found or checked

- No open national index or income figure below the commune. Swiss-SEP needs a signed contract.
- No licence text on ESTV's statistics pages.
- GWS hectare data: asset id not found.
- The swissBOUNDARIES3D layer and column names were not opened (37 MB file sized only).
- Every large portal blocked a plain fetch, so their URL templates are untested.
- Flatfox's API terms (docs page is rendered by JavaScript).
