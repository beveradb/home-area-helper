# Belgium (`be`): data sources, researched 2026-12-08

Everything marked "verified" was fetched in this session with plain `curl` (generic User-Agent)
unless it says otherwise. Scratch files: `docs/research/2026-12-08-countries/be/`.

Overall: **easy to medium.** Addresses, postcodes, boundaries, a keyless national GTFS and homes
(Immoweb takes a drawn polygon in its URL and answers plain `curl`) are all there. The one
compromise is the neighbourhood measure: the only published multi-domain deprivation index is for
2011 on pre-2025 sector codes; the current official small-area figure is income only.

## 1. Neighbourhood measure

Belgium's small area is the **statistical sector** (Statbel): 20,781 polygons on 2026-01-01,
21,197 rows in the 2026 population file (incl. per-municipality "unknown" codes `…ZZZZ`),
population 11,867,634, **median 324 people per sector, mean 560**, max 9,471, 627 empty,
17,689 with 50+ people. Smaller than the brief's 500-3,000 target but the national standard.

### 1a. Recommended: Statbel fiscal income per statistical sector (current, official, income only)

- Publisher: Statbel. Page: https://statbel.fgov.be/en/open-data/fiscal-statistics-income-statistical-sector (verified, 200)
- File: https://statbel.fgov.be/sites/default/files/files/opendata/arbeid%20per%20sector/TF_PSNL_INC_TAX_SECTOR.zip
  (verified, downloaded: 12.3 MB zip, 37.9 MB pipe-delimited UTF-8-BOM `.txt`; an `.xlsx` sits beside it).
  Variable notes: `/sites/default/files/files/opendata/arbeid%20per%20sector/fiscales_variables_vers2.xlsx` (link seen, not opened).
- Columns: `CD_YEAR|CD_MUNTY_REFNIS|CD_SECTOR|MS_NBR_NON_ZERO_INC|MS_TOT_NET_TAXABLE_INC|MS_AVG_TOT_NET_TAXABLE_INC|MS_MEDIAN_NET_TAXABLE_INC|MS_INT_QUART_DIFF|MS_INT_QUART_COEFF|MS_INT_QUART_ASSYM|TX_SECTOR_DESCR_NL|TX_SECTOR_DESCR_FR`
  (number of non-zero declarations, total / mean / **median net taxable income per declaration**, interquartile difference, coefficient, asymmetry). Raw euros, not ranks or deciles; higher = better off.
- Years: `CD_YEAR` 2005 to **2024** (about 20,400-20,800 rows a year). Whether `CD_YEAR` is the income year or the tax year was not checked (read the variables xlsx).
- 2024: 20,453 rows = 20,148 real sectors + 305 `…ZZZZ` "sector unknown" rows. **2,235 rows are suppressed** (values are `.`; small counts, e.g. 1 to 4 declarations). Median 198 declarations per sector.
- **Join (measured):** `CD_SECTOR` (9 characters, e.g. `11001A00-`) joins the **2026** boundary file: 20,148 of 20,781 polygons match, **18,196 have a median**; those hold **99.7% of the 2026 population** (11,833,176). The 2024 file is already on the post-reform (2025) sector codes: against the 2024 boundaries only 10,664 match. Use boundaries 2025 or 2026, not 2024.
- Licence: **CC BY 4.0** (stated on the Statbel open-data pages; licence PDFs "Licence open data_FR/NL.pdf" ship inside the boundary zips).
- Protected characteristics: none (income only). Clean.
- Caveat: net taxable income per declaration, not per household or equivalised; sectors with students or pensioners read low. One ingredient, so it is an income map, not a deprivation index.

### 1b. BIMD 2011 (Belgian Indices of Multiple Deprivation): the only multi-domain index, old

- Authors: Martina Otavova et al. (UCLouvain / UHasselt / Sciensano, ELLIS project, BELSPO). Sciensano project page (verified): https://www.sciensano.be/en/projects/belgian-index-multiple-deprivation ("scores, ranks and decile … available for download"). Interactive tool bimd.sciensano.be (not fetched).
- Openly downloadable, no login: GitHub `bimd-project/bimd` (verified via the GitHub API; last push 2023-10-11). **The repo has no licence file.** The paper (Spatial and Spatio-temporal Epidemiology 2023, doi 10.1016/j.sste.2023.100587) is CC BY 4.0; its data statement says the raw inputs are not public.
- File (verified, downloaded, 3.4 MB): `https://raw.githubusercontent.com/bimd-project/bimd/main/FILE%202%20BIMD2011%20DOMAINS%20(SCORES%2C%20RANKS%2C%20DECILES)/BIMD2011_DOMAINS_STATISTICAL_SECTOR_ELLIS_WIDE.csv`
  - 18,764 sectors (sectors with 10 or fewer inhabitants were excluded).
  - Columns: `CD_RES_SECTOR`, then for each of `income`, `employment`, `edu`, `hous`, `crime`, `health`: `exp_score_<d>_domain`, `rank_<d>_domain`, `deciles_<d>_domain`; then `BIMD2011_score`, `BIMD2011_rank`, `BIMD2011_deciles_domain`.
  - Direction: **decile 1 = most deprived, 10 = least**; rank 1 = most deprived; higher score = more deprived. Deciles are even (about 1,876 each).
  - Also `BIMD_2011_WITHOUT_HEALTH_ELLIS_WIDE.csv` (`CD_RES_SECTOR,score,rank,deciles`; verified), long-format versions, municipality summaries, `population_2011`, and BIMD2001 equivalents. Shapefiles: `FILE 3 SHAPEFILES/SHAPE_FILES_2011.zip` (15.5 MB, listed, not opened).
- Ingredients 2011 (paper, Table 1, read from the PDF):
  - Income: share of individuals in the lowest income decile; share of households with net taxable income below the minimum living wage.
  - Employment: working-age unemployed; **working-age not working due to disability** (measures disability: flag).
  - Education: early school leavers; NEET; working-age adults without qualification.
  - Housing: tenants; under 0.5 room per person; no central heating; no bathroom.
  - Health: standardised mortality ratio; standardised suicide rate; preventable mortality fraction (age-standardised health outcomes; borderline, and the authors publish a "without health" version).
  - Crime: rates of property crime, violent crime, family violence, fraud (Federal Police). **Crime is at municipality level**: every sector in a municipality has the same crime score (measured: 589 distinct crime scores for 18,764 sectors). Not a neighbourhood crime measure.
  - Clean domains: income, education, housing. Employment has the disability-benefit ingredient baked in (cannot be removed from the published score). No race, nationality, religion or language ingredient.
- **Join (measured):** `CD_RES_SECTOR` matches Statbel's **2024** boundaries (18,754 of 18,764) but only 10,295 of the 2026 polygons: the 2025 sector reform recoded about half. Using BIMD means using the 2024 boundary file, or a crosswalk (Statbel's 2025 page links `reform of the statistical sectors in 2025.pdf`; no machine-readable crosswalk found).
- Verdict: usable as a validation target (correlate an own index against it) and as the only source of an education/employment/housing picture, but it is 15 years old. No BIMD 2021 was found.

### 1c. Other Statbel sector-level tables (ingredients for an own index)

- Population per sector 2026: https://statbel.fgov.be/sites/default/files/files/opendata/bevolking/sectoren/OPENDATA_SECTOREN_2026.zip (verified, 1 MB; `CD_REFNIS|CD_SECTOR|TOTAL|DT_STRT_SECTOR|DT_STOP_SECTOR|OPPERVLAKTE IN HM²|TX_DESCR_SECTOR_NL|TX_DESCR_SECTOR_FR|TX_DESCR_NL|TX_DESCR_FR`).
- Cars per household per sector: `…/opendata/Aantal%20wagens%20per%20statistische%20sector/TF_CAR_HH_SECTOR_2024.zip` (link found on https://statbel.fgov.be/en/open-data/number-cars-household-statistical-sector-2025; not downloaded). Households without a car is a classic deprivation ingredient (Townsend) but confounded by city living.
- **Census 2021 unemployment / education by sector: not found** as an open download. Statbel's open-data catalogue search and two web searches turned up only housing-type census tables by sector on Statbel's wiki (wiki.statbel.fgov.be: TLS certificate mismatch, then "Page not found"; unread). The census theme pages give labour-market and education figures at municipality level. Say plainly: not found, may exist on request.
- Regional alternatives not researched: Brussels "Monitoring des Quartiers" (IBSA, 145 quartiers), Flanders "provincies.incijfers.be", Wallonia IWEPS/WalStat (municipality level). Unverified.

Recommendation: ship the **median net taxable income 2024 ranked into tenths** (10 = highest), named for what it is ("income"), with BIMD 2011 as a check, not as the product. A two- or three-ingredient own index (income + cars + ?) is possible but thin.

### Boundaries

- Statbel statistical sectors 2026: https://statbel.fgov.be/en/open-data/statistical-sectors-2026 (verified). CC BY 4.0.
- Files (verified with HEAD; the sqlite one downloaded and opened with `ogrinfo`):
  - `https://statbel.fgov.be/sites/default/files/files/opendata/Statistische%20sectoren/sh_statbel_statistical_sectors_3812_20260101.sqlite.zip` (38 MB; the zip holds a *folder* named `….sqlite` containing the 94 MB SpatiaLite file, licence PDFs and readmes)
  - `…_3812_20260101.shp.zip` (40 MB), `…_3812_20260101.geojson.zip` (59 MB); the same three in `31370`.
  - CRS: **EPSG:3812** (Belgian Lambert 2008) or **EPSG:31370** (Lambert 72). No WGS84 file: reproject.
  - Layer `sh_statbel_statistical_sectors_3812_20260101`, MultiPolygon, **20,781 features**. Id: `cd_sector`. Also `tx_sector_descr_nl/fr/de`, `cd_quarter`, `cd_sub_munty`, `cd_munty_refnis`, `tx_munty_descr_nl/fr/de`, `cd_dstr_refnis`, `cd_prov_refnis`, `cd_rgn_refnis`, NUTS codes, `dt_situation`.
- 2024 (pre-reform, for BIMD): `…/sh_statbel_statistical_sectors_3812_20240101.sqlite.zip` (35 MB, 19,795 features, same id column; verified). 2025 files exist too (links seen).
- Code lists: `Nis9_Nis6_refnis_names_01012026.xlsx`, `Columns description_2026.xlsx` on the 2026 page (links seen).

## 2. Addresses

- **BeST Address** (BOSA, the federal merge of the three regional registers: Flanders' Adressenregister, Brussels' Paradigm/UrbIS, Wallonia's ICAR). Page: https://opendata.bosa.be/index.nl.html (verified, read).
- Licence, as written on that page: **"Creative Commons 4.0 Attribution"** (CC BY 4.0). This settles the conflict noted in DATA-SOURCES.md for the BOSA files. (The NGI GeoPackage derivative listed on the same page is "non-commercial use only": avoid it, use BOSA's CSVs.)
- CSVs derived from the XML, weekly (verified HEAD, last modified 2026-12-06):
  - Flanders `https://opendata.bosa.be/download/best/openaddress-bevlg.zip` 153 MB
  - Brussels `https://opendata.bosa.be/download/best/openaddress-bebru.zip` 18 MB (downloaded: 127 MB CSV, **849,470 rows**)
  - Wallonia `https://opendata.bosa.be/download/best/openaddress-bewal.zip` 59 MB
  - Flanders downloaded and counted: 623 MB CSV, **4,228,009 rows**: `status` current 3,889,165, retired 286,658, proposed 48,799, rejected 3,387 (**filter on `status=current`**); 517 postcodes; no row without coordinates; 2,872,420 distinct street + house number (the rest are boxes).
  - Wallonia downloaded and counted: 313 MB CSV, **2,110,479 rows**, all `current`; 600 postcodes; no row without coordinates; 1,618,895 distinct street + house number; 48,040 rows carry a German street name.
  - Total: about 7.19 million rows, 6.85 million current; about 4.5 million distinct street + number in Flanders and Wallonia, plus Brussels (849,470 rows, not de-duplicated).
  - Language columns are filled per region: a Flemish row has only `streetname_nl` (the municipality may still have `_fr`/`_de` names, e.g. Gent/Gand); a Walloon row `streetname_fr` (and `_de` in the east); Brussels both.
- Columns (Brussels file, verified): `EPSG:3812_x,EPSG:3812_y,EPSG:4326_lat,EPSG:4326_lon,address_id,box_number,house_number,municipality_id,municipality_name_de,municipality_name_fr,municipality_name_nl,postcode,postname_fr,postname_nl,street_id,streetname_de,streetname_fr,streetname_nl,region_code,status`. WGS84 and Lambert 2008 both present. One row per address **including box numbers** (flats), so de-duplicate on street + number for points. `status` = `current` etc.
- Streets by postcode: `https://opendata.bosa.be/download/best/postalstreets-latest.zip` (2.2 MB, verified; `postal_id,postal_nl,postal_fr,postal_de,street_nl,street_fr,street_de,city_nl,city_fr,city_de,…`). An approximation, per BOSA: streets have no postcode of their own.
- Also: full XML (about 290 MB), a free hosted API (`best.pr.fedservices.be`, "no guarantees"; not needed), and the data is on OpenAddresses.
- BOSA's own caveat on the page: quality is not yet sufficient for every use; errors go to the regional partner.
- OSM for comparison: 4,167,631 objects with `addr:housenumber` in Geofabrik's Belgium extract (taginfo.geofabrik.de, data to 2026-11-30): OSM alone is already strong (Flanders was imported from the register), so BeST can be both index and, with held-out municipalities, the answer key.

## 3. Postcodes

- Format: **4 digits** (1000-9992), no letters. One code can cover several localities; one municipality several codes.
- No open postcode-centroid file from bpost found (not researched beyond the brief's note). Two routes:
  1. **Derive from BeST** (recommended, the NL pattern): every address row has `postcode` and WGS84 coordinates; take the middle of each code's addresses.
  2. GeoNames `https://download.geonames.org/export/zip/BE.zip` (verified, 45 kB, CC BY 4.0): **2,785 rows, 1,147 distinct 4-digit codes, full codes**, one row per locality name with a point (e.g. `9000 Gent 51.05 3.7167`, `3000 Leuven 50.8796 4.7009`, five rows for `6940`). Fine as a fallback or cross-check.

## 4. Public transport (GTFS)

- **National feed, keyless (recommended): GTFS.be** `https://data.gtfs.be/belgium/gtfs/be-gtfs.zip` (verified: 175 MB, modified 2026-12-08; downloaded and opened). Mobility Database id `mdb-3685`, marked active.
  - Contents: `agency.txt` = Eurostar, NMBS/SNCB, STIB, De Lijn, LETEC (TEC), NS International, GoVolta; 3,945 routes (De Lijn 2,059, SNCB 921, TEC 847, STIB 88, Eurostar 28); route types bus 3,093, rail 782, tram 63, metro 7; 86,654 stops; `stop_times.txt` 741 MB; `shapes.txt` 252 MB; `translations.txt`; calendar 2026-12-01 to 2027-02-23; feed_info: publisher "GTFS.be", `feed_lang=mul`, timezone Europe/Brussels.
  - Per-operator files on the same host (verified 200): `…/sncb/gtfs/be-sncb-gtfs.zip` 7.6 MB, `…/tec/gtfs/be-tec-gtfs.zip` 92 MB, `…/delijn/gtfs/be-delijn-gtfs.zip` 187 MB, `…/stib/gtfs/be-stib-gtfs.zip` 17 MB; folders for `eurostar`, `dewaterbus`; GTFS-RT under `/rt/`.
  - Who runs it: unnamed on gtfs.be ("beta", info@gtfs.be); it republishes operators' data, updated daily. Mobility Database calls its per-operator feeds "unofficial feed with data quality" fixes.
  - **Licence** (`https://data.gtfs.be/LICENSE.txt`, verified, read): a custom text. Commercial and non-commercial use allowed, including journey planning and derived services; forbidden: using it to build or sell a database that competes with the publisher's "EPIAP Database". No attribution clause in the text read. Our use (derive travel times) is a permitted use as written.
- **Official feeds, keyless (verified 200 `application/zip`): Belgian Mobility Company** endpoints listed in the Mobility Database as active, no authentication:
  - `https://api-management-opendata-production.azure-api.net/api/gtfs/feed/nmbssncb/static/` 8.3 MB
  - `…/feed/stibmivb/static/` 17 MB
  - `…/feed/tec/static/` 89 MB
  - `…/feed/delijn/static/` 180 MB (the first 136 MB arrived before my 40 s timeout)
  - Their realtime endpoints need a key (Mobility Database `authentication_type` 2). Licences not read.
- Other verified URLs: SNCB's own `https://sncb-opendata.hafas.de/gtfs/static/c21ac6758dd25af84cca5b707f3cb3de` (7.1 MB, 200); `https://gtfs.irail.be/nmbs/gtfs/latest.zip` (8.1 MB, 200; Mobility Database marks it deprecated); TEC `https://opendata.tec-wl.be/Current%20GTFS/TEC-GTFS.zip` (93 MB, 200). De Lijn's own `api.delijn.be/gtfs/static/v3/gtfs_transit.zip` **needs a key** (and is marked deprecated). `transportdata.be` (the national access point) was not fetched.
- Mobility Database (`feeds_v2.csv`, verified, 3.2 MB): **69 rows for BE**: 34 GBFS (bike/scooter share), 19 GTFS schedule rows, 16 GTFS-RT. Of the 19 schedule rows, **9 are active** and Belgian (national, SNCB x2, TEC x3, STIB, De Lijn; plus Eurostar and two French border networks filed under BE), the rest deprecated/inactive. Biggest: De Lijn, then TEC.
- Coaches: FlixBus `https://gtfs.gis.flix.tech/gtfs_generic_eu.zip` (verified, 34.5 MB, keyless): 2,135 stops in Europe, 41 inside Belgium's box (some just over the border), incl. Brussels North/South, Antwerp, Ghent, Bruges, Liège, Leuven, Charleroi, Namur, Mons, Kortrijk.
- Recommendation: `be-gtfs.zip` alone (one `Feed`, like OVapi for nl) plus Flix; the four Belgian Mobility Company feeds as the official fallback.

## 5. Homes

| Rung | Result |
|---|---|
| 1 API | None found (not researched in depth; no official open listings API is known for Belgium). |
| 2 Scraped on demand | **Immoweb works with plain `curl`** (no block met): a JSON endpoint that takes the polygon. |
| 3 Area link | **Immoweb `geoSearchAreas`** = encoded polyline. Verified by real fetches. |
| 4 Rough links | Not needed if 2 and 3 hold; Immovlan / Immoscoop postcode pages as extras. |

### Immoweb (the main portal; rent and sale)

- **Link (rung 3), verified:**
  `https://www.immoweb.be/en/search/house-and-apartment/for-rent?countries=BE&geoSearchAreas=<polyline>&page=1&orderBy=relevance` (and `/for-sale`).
  `<polyline>` is a **Google encoded polyline, precision 5, latitude first**, the ring closed, URL-encoded.
  - Test: a box round central Leuven (50.870-50.885 N, 4.690-4.715 E), `opnuHo_s[?g{Cw|A??f{Cv|A?`. The page returned **154 rentals**, the 60 on page 1 all in postcode 3000 with coordinates inside the box (lat 50.8704-50.8844, lon 4.6920-4.7141).
  - The same ring encoded longitude-first returned 0 results; a nonsense string was ignored (9,960 results, all Belgium). So: latitude first, and a bad polygon fails open.
  - Maximum polygon length / point count: not tested.
- **Search JSON (rung 2), verified:** `https://www.immoweb.be/en/search-results/house-and-apartment/for-sale?countries=BE&geoSearchAreas=<polyline>&page=1&orderBy=relevance` with `Accept: application/json` returned 200 `application/json`: `totalItems` 393, `itemsPerPage` 60, `range`, `results[]`. Each result: `id`, `property.type/subtype/bedroomCount/netHabitableSurface/landSurface`, `property.location` (`street`, `number`, `box`, `postalCode`, `locality`, `province`, **`latitude`, `longitude`**), `transaction.type`, `transaction.rental.monthlyRentalPrice/monthlyRentalCosts` or `sale`, `transaction.certificate` (EPC), `price.mainValue`, `media.pictures[].mediumUrl` (host `media-resize.immowebstatic.be`), `customerName`, `publication.lastModificationDate`. The HTML search page carries the same list in a `:results='…'` attribute.
- Four requests in all, spaced 4 s, Safari User-Agent, from this Mac (not from hf2): all 200. `robots.txt` (verified) disallows `*countries=*`, `*orderBy*`, `*/map*` for crawlers; terms of use not read. The image host would need adding to the CSP.

### Others

- **Zimmo** (`zimmo.be`): **403, Cloudflare "Just a moment..."** on the first request. Stopped. **Logic-Immo.be** redirects to `zimmo.be/fr` (same 403): it is no longer a separate portal.
- **Immoscoop** (`immoscoop.be`, the brokers' portal): `https://www.immoscoop.be/zoeken/te-huur/3000-leuven` returned 200 (149 results, listings with latitude/longitude in the page). Its JS has a draw-on-map feature (route `/teken-op-kaart`, `/draw-on-map`, `/dessiner-sur-la-carte`) that puts the area in a **`geoShape`** query parameter as an encoded polyline (precision 5; the UI refuses more than 15 points). My two direct tests of `/zoeken/te-huur?geoShape=<polyline>` (lat-first and lon-first) returned pages with 0 results, so **the exact URL shape is unverified**: it probably needs another parameter or path. Worth one check by hand in a browser.
- **Immovlan** (`immovlan.be`): `https://immovlan.be/en/real-estate?transactiontypes=for-rent&towns=3000-leuven&noindex=1` returned 200 (67 results). Its page state has `boundingBox` and `radius.radiusInKilometers` fields; the URL parameters that fill them are unverified.
- **Realo** (`realo.be`): `…/en/search/for-rent?bounds=…` returned 200 but I did not confirm the parameter does anything. Unverified.
- Rough-link templates that were actually fetched: Immoscoop `https://www.immoscoop.be/zoeken/te-huur/<postcode>-<slug>`; Immovlan `…/real-estate?transactiontypes=for-rent&towns=<postcode>-<slug>`. Both need a postcode and place slug, not a lat/lon, so they don't fit `roughLink` as it stands.

## 6. OSM specifics

- Extract: Geofabrik `https://download.geofabrik.de/europe/belgium-latest.osm.pbf` (verified; redirects to `belgium-261207.osm.pbf`, **701 MB**); openstreetmap.fr `https://download.openstreetmap.fr/extracts/europe/belgium-latest.osm.pbf` (verified, 828 MB).
- `admin_level` (OSM wiki table, read): 2 Belgium; **4 regions** (Flanders, Wallonia, Brussels); **6 provinces**; 7 administrative arrondissements; **8 municipalities**; 9 deelgemeenten / sections (former municipalities); 10 wijken / quartiers. 3 and 5 unused; language communities are `boundary=political`. Counts in the extract (taginfo, includes neighbours' edges): level 4: 16 relations, 6: 44, 7: 61, 8: 768, 9: 2,708.
  - What people write after a place name: the postcode and municipality ("3000 Leuven"); the province is rarely written. Suggest `AdminAreas((4, 6, 8), show_level=6)` like nl, and test it: Brussels has no province (its 19 municipalities sit directly under the region), so level 4 must stand in there. Level 9 names (deelgemeenten such as "Heverlee", "Berchem") are what people actually say and would be worth indexing as places.
- Speed limits (km/h). OSM wiki "Default speed limits" (read, but the table came through garbled for motorways): urban 50 in Flanders and Wallonia, **30 in Brussels**; rural **70 in Flanders and Brussels, 90 in Wallonia**; living street 20; cycle street 30. Motorway **120** (my knowledge of Belgian law, consistent with 11,758 `maxspeed=120` ways; not confirmed from the wiki text).
- `maxspeed` conventions seen in the extract (taginfo, verified), mostly in `source:maxspeed` and `maxspeed:type`: `BE:urban`, `BE-VLG:urban`, `BE-WAL:urban`, `BE-BRU:urban`, `BE-VLG:rural`, `BE-WAL:rural`, `BE:rural`, `BE:motorway`, `BE:zone30`, `BE:zone50`, `BE:living_street`, `BE:cyclestreet`; `zone:maxspeed=BE:30`. A `be` roads profile needs the regional rural split (70 vs 90) and Brussels' 30.
- Time zone: `Europe/Brussels` (one zone).
- Language and addresses:
  - Order: **street then number** in all three languages ("Bondgenotenlaan 20", "Rue de la Loi 16", "Gospertstraße 1"), then "postcode municipality". Flats use "bus"/"boîte"/"bte" + box number (BeST `box_number`).
  - Where: Dutch in Flanders, French in Wallonia, German in nine municipalities in the east of Liège province (Eupen, Sankt Vith, …), Dutch and French both in the 19 Brussels municipalities; some "facility" municipalities have official names in two languages. BeST carries `streetname_nl`, `streetname_fr`, `streetname_de` and the municipality in all three (verified in the Brussels file: "Chaussée de Mons" / "Bergense Steenweg" for the same `street_id`): index every language's name for the same point.
  - OSM in Brussels writes `name` bilingually, "Rue X - Xstraat", with `name:fr` and `name:nl` (OSM convention; not checked in the data this session).
  - Dutch street words (as nl, usually one word, suffix): straat (str.), laan (ln.), weg, steenweg (stwg., stw.), plein (pl.), dreef, lei (Antwerp), baan, kaai, markt, vest, singel, ring, gracht, pad, hof, square.
  - French (separate word, first): rue (r.), avenue (av.), boulevard (bd, boul.), chaussée (chée, ch.), place (pl.), chemin (ch.), allée, impasse (imp.), quai, clos, drève, square (sq.), route (rte), sentier, venelle, cours, parvis, galerie.
  - German: Straße/Strasse (Str.), Weg, Platz (Pl.), Gasse, Allee, Ring.
  - Country names to drop from the end of a query: België, Belgique, Belgien, Belgium, BE.

## 7. Bounding box and sanity places

- Box [west, south, east, north]: **[2.52, 49.49, 6.41, 51.51]** (mainland; no distant territories). For reference the sector file's extent in Lambert 2008 is x 521,990-795,172, y 521,173-744,030. With the usual margin: about [2.4, 49.4, 6.5, 51.6].
- Sanity places: Antwerp (51.2194, 4.4025); Liège (50.6326, 5.5797); KU Leuven, central Leuven (50.878, 4.700); Durbuy, a small town (50.3529, 5.4563; GeoNames, postcode 6940); postcode **9000** = Gent (51.05, 3.7167; GeoNames). A bilingual test: "Rue de la Loi 16, 1000 Bruxelles" = "Wetstraat 16, 1000 Brussel".

## What I could not find or verify

- Any deprivation index newer than BIMD 2011, or a sector-level crime measure (BIMD's crime domain is municipal).
- Census 2021 employment / education tables by sector as an open file.
- A machine-readable crosswalk between pre-2025 and post-2025 sector codes.
- A licence on the BIMD data files (repo has none).
- An official listings API; Immoweb's terms of use; the limit on Immoweb's polygon length; Immoscoop's exact drawn-area URL; Immovlan's and Realo's box parameters.
- `transportdata.be` and the licences of the Belgian Mobility Company feeds (not read).
- Who operates GTFS.be.
