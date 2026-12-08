# Luxembourg (`lu`): data sources, researched 2026-12-08

Everything marked "fetched" was downloaded or requested in this session with curl (generic
User-Agent). Downloads are in `docs/research/2026-12-08-countries/lu/`
(119 MB). "Unverified" means I did not fetch it or could not.

Short version: addresses, postcodes, boundaries, timetables and homes are all easy and open.
The neighbourhood measure is the weak point: nothing socio-economic is published below the
commune (100 areas, one of which is the capital with about a fifth of the country).

---

## 1. Neighbourhood measure

### 1a. What exists

**No published small-area deprivation index.** The official index is by commune only, and its
values were not found as a data file.

**STATEC "indice socio-économique par commune" (2017): not usable as published.**
- Source read: press release N° 22-2017,
  `https://statistiques.public.lu/dam-assets/fr/actualites/conditions-sociales/conditions-vie/2017/07/20170727/20170727.pdf`
  (fetched, 816 kB PDF, read with pdftotext). News page:
  `https://statistiques.public.lu/en/actualites/conditions-sociales/conditions-vie/2017/07/20170727.html` (fetched).
- Made by STATEC with the Ministère de l'Intérieur, for sharing out the communes' "fonds de
  dotation globale". Method "the same as the UN Human Development Index".
- Five ingredients, quoted from the release:
  1. share of people receiving the revenu minimum garanti (RMG, now REVIS): income, clean
  2. unemployment rate: clean
  3. median salary: clean
  4. share of employed residents in "low-level" ISCO occupations: clean
  5. **share of single-parent households among all households: family status, protected. Must be left out.**
- The per-commune values: only a map/table inside the Bulletin du STATEC n° 2/2017 (page
  `https://statistiques.public.lu/en/publications/series/bulletin-statec/2017/bulletin-02-17.html`,
  linked from the news page, **not fetched**). No CSV/XLSX found on data.public.lu (searches for
  "indice socio-économique", "socio-économique", "LISER", "REVIS" returned 0 datasets) or among
  lustat's 907 dataflows. No newer edition found by web search. Whether a higher value means
  better off: not stated in the release (unverified).
- Licence line in the release: "La reproduction totale ou partielle du présent bulletin
  d'information est autorisée à condition d'en citer la source."
- LISER: `https://www.liser.lu/ise` now just serves LISER's home page (fetched); no index download found.

**Commune-level ingredients that are open and current (recommended, to build an own index):**

| Table | URL (fetched, HTTP 200) | Size | What |
|---|---|---|---|
| Monthly salaries by municipality, `DF_C1600` | `https://lustat.statec.lu/rest/data/LU1,DF_C1600,1.1/all` with header `Accept: application/vnd.sdmx.data+csv;version=1.0.0;labels=both` | 1.1 MB CSV, 10,010 rows | indicators `M010` average, `M020` P10, `M030` **median**, `M040` P90, `M050` P90/P10, `M060` P50/P10, `M070` P90/P50; years 2013-2025; all 100 current communes have a 2025 median (range 3,473 to 7,048 EUR, middle 5,106; Luxembourg city 6,000) |
| Employment and unemployment by canton and municipality, `DF_X026` | `https://lustat.statec.lu/rest/data/LU1,DF_X026,1.1/all` (same header) | 11.9 MB CSV, 17,250 rows | variables `C1` employed, `C2` wage-earners, `C3` non-wage-earners, `C4` unemployed, `C5` active population, `C6` **unemployment rate %**; years 2001-2025; 100 communes in 2025 (rate 2.5% to 10.8%, middle 4.8%) |

- Columns (labels=both): `INDICATOR: Indicator`, `MUNICIPALITY: Municipality` (e.g. `C580: Luxembourg`),
  `TIME_PERIOD: Time period`, `OBS_VALUE` for C1600; `VARIABLE: Variable`,
  `SPECIFICATION: Specification` (`CM11004: Luxembourg`, cantons `CT11`, country `LU`),
  `TIME_PERIOD: Time period`, `OBS_VALUE` for X026.
- The version must be `1.1` (`1.0` gives 404). The dataflow list:
  `https://lustat.statec.lu/rest/dataflow/LU1/all/latest` with
  `Accept: application/vnd.sdmx.structure+json;version=1.0` (fetched, 907 flows).
- **Join to boundaries is by name, not by code:** STATEC's `C580` / `CM11004` codes are not the
  LAU2 codes in the boundary file. After folding case, accents and punctuation all 100 names
  match for salaries; for unemployment 99 match and one needs an alias
  ("Redange-sur-Attert" vs the boundary file's "Redange/Attert").
- STATEC's own caution on X026 (in the file's note): IGSS and ADEM define communes by
  postcode, some postcodes span communes, "STATEC therefore recommends very careful use".
- Licence: STATEC's tables are catalogued on data.public.lu as **CC0** (`cc-zero`, from the
  portal's API for the census and labour-market datasets). lustat's own licence page not read.
- Direction: higher salary = better off; higher unemployment = worse. Scores, not ranks.
- Not found as open commune tables (would complete the STATEC recipe): REVIS recipients by
  commune, low-skill occupation share by commune. I did not search lustat beyond dataflow
  names containing commune/municipality/canton.
- Census 2021 by canton and commune (all on lustat, CC0 per data.public.lu, flow ids seen in
  the dataflow list, data not downloaded): `DSD_CENSUS_GROUP1_3@DF_B1607` (sex, age),
  `…@DF_B1608` (household status), `…@DF_B1609` (marital status),
  `DSD_CENSUS_GROUP7_10@DF_B1625` (citizenship), `…@DF_B1626` (country of birth),
  `DSD_CENSUS_MENAGE_PV@DF_B1702` (household type), `DSD_CENSUS_NB_FAMILLE@DF_B1704/5`,
  `DSD_CENSUS_NB_LOG_CLA@DF_B1707` (dwellings by building type and tenure),
  `DSD_CENSUS_NB_L_HAB@DF_B1711`. **Almost all of these are protected characteristics (age,
  nationality, birth country, family/household type, marital status); only tenure/building
  type is clean.** Education and occupational status exist in the census but only nationally
  (crossed with household position), not by commune.

### 1b. Is the commune too coarse? Yes, for the capital and the south

- 100 communes for about 680,000 people: most hold 1,000-10,000, fine for villages. But
  Luxembourg city is one commune (21,226 address points; about 130,000+ people), and Esch,
  Differdange, Dudelange are 20,000-37,000 each. The index cannot say "this side of town".
- **Nothing socio-economic was found below commune level:**
  - STATEC census 2021 1 km grid (2,795 cells): on the geoportal as map layers only
    (theme list fetched: `https://migration.geoportail.lu/themes?limit=30&partitionlimit=5&interface=main&cache_version=0&background=background`,
    theme `atlas_demographique`, layers `statec_population_grid`, `statec_census_etrangers`,
    `…_portugais`, `…_francais` etc.). Population and nationality only: nationality is
    protected, and there is no income. No file download found on data.public.lu (search for
    "grille 1km population": 0). STATEC's page `…/en/recensement/repartition-par-km2.html` returned 404.
  - Eurostat/GISCO Census 2021 grid: `https://gisco-services.ec.europa.eu/census/2021/Eurostat_Census-GRID_2021_V3.zip`
    (HEAD 200, 566 MB, **not downloaded**: over the size limit). Its variables are population by
    sex, age band, employed persons, place of birth and residence a year before (from
    Eurostat's documentation, unverified here): **no income**; the employed count is the only
    clean socio-economic one.
  - Ville de Luxembourg: its open-data ArcGIS service (23 layers, fetched) has quartier
    polygons but no statistics. The "Observatoire social" reports with LISER (income by
    quartier from IGSS data, per web search) are PDFs:
    `https://www.vdl.lu/sites/default/files/media/document/Rapport3-final.pdf` answered
    **503 to both curl and WebFetch: not read, stopped**. Even if readable, that is a table in
    a PDF for 24 quartiers of one commune, once.
  - Population by locality (RNPP, CTIE, CC0, quarterly CSV on data.public.lu, dataset
    `registre-national-des-personnes-physiques-rnpp-population-par-localite-population-per-locality`):
    counts only. Listed, not downloaded.
- **A price proxy does exist by quartier** (not deprivation, but it separates the capital's
  24 quartiers): Observatoire de l'Habitat, CC0, on data.public.lu:
  - "Loyers annoncés des logements - A Luxembourg-Ville, par quartier":
    `https://download.data.public.lu/resources/loyers-annonces-des-logements-a-luxembourg-ville-par-quartier/20260924-085714/vdl-location-appartements-2025-26.xlsx`
    (fetched, 44 kB; columns Quartier, Nombre d'offres, Loyer moyen annoncé, Loyer moyen annoncé au m²;
    24 quartiers; July 2025 to June 2026; made with IMMOTOP.LU's adverts).
  - Sibling datasets seen in the catalogue (not downloaded): `prix-annonces-des-logements-a-luxembourg-ville-par-quartier`,
    `loyers-annonces-des-logements-par-commune`, `prix-annonces-des-logements-par-commune`,
    `prix-de-vente-des-appartements-par-commune` (all `cc-zero`).
  - Advertised rent per m² is a housing-cost measure; using it as "better area" is a product
    decision for the owner, and it must not be given a deprivation index's name.

### 1c. Recommendation

Build an own commune index from median salary 2025 and unemployment rate 2025 (both clean,
both current, both CC0), standardised, equal weights, ranked into tenths, as `acs.py` does.
Say plainly in the app that Luxembourg's areas are whole communes. Optionally split
Luxembourg city into its 24 quartiers using advertised rent per m² as the only within-city
signal (owner's decision). Leave out single-parent households and everything from the census
by nationality, age or household type. There is no published index file to validate against
(the 2017 values are in a PDF bulletin, not fetched).

### 1d. Boundaries

**Communes, cantons, country: ACT "Limites administratives du Grand-Duché de Luxembourg".**
- Dataset: `https://data.public.lu/api/1/datasets/limites-administratives-du-grand-duche-de-luxembourg/` (fetched). Licence **CC0** (`cc-zero`). Updated monthly (last 2026-12-05).
- `limadmin.geojson`: `https://download.data.public.lu/resources/limites-administratives-du-grand-duche-de-luxembourg/20261205-040014/limadmin.geojson`
  (fetched, 1.2 MB). **Not a FeatureCollection**: a JSON object with four FeatureCollections
  under keys `cantons` (12), `communes` (100), `districts` (3), `pays` (1). Coordinates are
  already WGS84 longitude/latitude (no `crs` member). Commune properties: `COMMUNE`, `CANTON`,
  `DISTRICT`, `LAU2` (4 digits, e.g. Roeser `0211`). MultiPolygons, generalised.
- `communes4326.geojson` (fetched, 1.0 MB, 100 MultiPolygons, same four properties, dated
  2023-11-23): a plain FeatureCollection, older.
- `limadmin-shp.zip`: `…/20261205-041955/limadmin-shp.zip` (HEAD 200, 9.9 MB; full-detail
  shapefiles, CRS expected LUREF EPSG:2169: **not opened**). Also `limadmin.dxf` (52.6 MB).
- The dated folder in these URLs changes with each update. Stable way: read the dataset API
  above and take the resource whose title is `limadmin.geojson`, or use the portal's
  permalink `https://data.public.lu/fr/datasets/r/39af91a6-9ce4-4c18-8271-313b3ad7c7f5`
  (permalink id taken from the API; I verified this redirect pattern on the address CSV only).
- Join: by commune name to STATEC tables (see 1a); `LAU2` joins to the address register's `lau2`.

**Luxembourg city's 24 quartiers: Ville de Luxembourg, CC BY** (`cc-by` on data.public.lu,
dataset `carte-topographique-quartiers-de-la-ville-de-luxembourg`, dated 2023-03-14).
- `https://maps.vdl.lu/arcgis/rest/services/OPENDATA/GEOJSON/FeatureServer/24/query?where=1%3D1&outFields=*&outSR=4326&f=geojson`
  (fetched, 340 kB, 24 Polygons, properties `OBJECTID`, `FK_QUART_NAME` e.g. "Beggen").
  `outSR=2169` gives LUREF.
- The 24 names match the Observatoire de l'Habitat's quartier table by eye (Beggen, Belair,
  Bonnevoie…); the rent table has "Bonnevoie" and others as single rows where the city has
  Nord/Sud splits: **the exact name join was not tested**.
- Also on the portal, not fetched: "Quartiers Differdange" (CC0), "Limites des quartiers de
  la Ville d'Esch-sur-Alzette" (CC0). OSM has 198 `admin_level=9` polygons (quartiers such as
  Gasperich, Cessange, Pfaffenthal; what the rest are was not checked).

---

## 2. Addresses

**ACT "Adresses géoréférencées (BD-Adresses)": adopt.** A national register with coordinates.
- Dataset: `https://data.public.lu/api/1/datasets/adresses-georeferencees-bd-adresses/` (fetched).
  Publisher: Administration du cadastre et de la topographie. Licence **CC0** (`cc-zero`). Weekly (last 2026-12-07).
- CSV: `https://download.data.public.lu/resources/adresses-georeferencees-bd-adresses/20261207-033124/addresses.csv`
  (fetched, 28.2 MB). Stable permalink that redirects to the newest file:
  `https://data.public.lu/fr/datasets/r/5cadc5b8-6a7d-4283-87bc-f9e58dd771f7` (fetched, 200, same bytes).
- Also `addresses.geojson` (80.9 MB) and `addresses-shp.zip` (19.7 MB), sizes from the API, not downloaded.
- Format: UTF-8 with BOM, **semicolon**-separated, header:
  `rue;numero;localite;code_postal;id_caclr_rue;id_caclr_bat;lat_wgs84;lon_wgs84;coord_est_luref;coord_nord_luref;id_geoportail;commune;lau2`
- **179,831 rows.** Both WGS84 (`lat_wgs84`, `lon_wgs84`) and LUREF EPSG:2169 (`coord_est_luref`, `coord_nord_luref`).
  100 communes, 542 localities, 4,201 postcodes, 8,744 street+locality pairs. 15 rows have no
  number; none lacks a postcode. `code_postal` is the four digits without "L-". `numero` can
  carry a letter ("2A").
- Publisher's caveats (dataset description): points sit on the cadastral parcel or its largest
  building, not the door; several addresses can share a point; "un certain nombre d'adresses
  ne sont pas encore géoréférencées"; completeness not guaranteed.
- Street names are as the commune registers them, in one language each (French "Rue du
  Knapp", Luxembourgish "Kaesfurterstrooss"), no alternates.
- OSM for comparison: 171,920 objects with `addr:housenumber` in the Geofabrik extract
  (55,051 nodes, 116,772 ways, 97 relations), about 96% of the register's count (the extract
  includes a sliver over the border, so slightly less in truth). An OSM-only answer key or
  held-out communes (via `lau2`) both work.
- ACT also runs a keyless geocoder (`https://apiv3.geoportail.lu/geocode/search`, listed as a
  resource, not called): not needed.

---

## 3. Postcodes

- Format: `L-1234` (four digits; people also write "1234" or "L1234"). Very fine-grained:
  4,201 codes for 179,831 addresses, median 28 addresses a code, **3,019 of 4,201 codes cover a
  single street**.
- **Recommended: derive points from the address register** (middle of each code's addresses,
  as `build_nl_postcodes` does). CC0, complete, current.
- GeoNames: `https://download.geonames.org/export/zip/LU.zip` (fetched, 45 kB): 4,519 rows,
  4,330 distinct full codes written `L-4968`, with place, canton, commune (admin3 code is the
  LAU2) and one point each (accuracy 6). CC BY 4.0. Against the register: 5 register codes
  missing from GeoNames, 134 GeoNames codes not in the register (PO boxes/company codes or
  retired ones, not checked). Fine as a cross-check or answer key; not needed as the source.

---

## 4. Public transport (GTFS)

**One national feed: "Horaires et arrêts des transport publics (GTFS)", Administration des
transports publics. Keyless. CC BY** (`cc-by` on data.public.lu). Weekly.
- Dataset API: `https://data.public.lu/api/1/datasets/horaires-et-arrets-des-transport-publics-gtfs/` (fetched; 348 resources, every weekly file kept).
- Newest file: `https://download.data.public.lu/resources/horaires-et-arrets-des-transport-publics-gtfs/20261203-062736/gtfs-20261202-20270702.zip`
  (fetched, 20.5 MB zipped).
- **The file name and resource id change every week**, so there is no fixed URL: read the
  dataset API and take the resource with the latest `last_modified`. (That is why the Mobility
  Database's two entries are dead, below.)
- Contents: `agency`, `calendar`, `calendar_dates`, `frequencies` (header only), `routes`,
  `shapes` (51.7 MB), `stop_times` (38.5 MB, 769,936 rows), `stops` (2,823), `transfers`, `trips`. No `feed_info.txt`.
- Agencies and trips: RGTR (Régime Général des Transports Routiers) 630 bus routes, 15,723
  trips; Ville de Luxembourg Service Autobus (AVL) 57 routes, 9,010 trips; **CFL rail** 5
  routes (TGV, TER, RE, RB, IC) 3,720 trips; **Luxtram** T1, 2,722 trips; CFL buses (agency
  171) 24 routes, 2,596 trips; TICE 10 routes, 1,753 trips. So: rail, tram, national, city and
  southern buses in one feed.
- Calendar: 2026-12-02 to 2027-07-02, with `calendar_dates` exceptions.
- **Cross-border:** 106 of the 2,823 stops lie outside the country's box (Trier, Saarburg,
  Merzig, Saarlouis, Konz, Bastogne…): the RGTR cross-border lines and trains are in. Stops
  span latitude 48.95-50.28, longitude 5.71-6.99.
- Quirk: `agency_timezone` is `Europe/Berlin` for every agency (same clock as Europe/Luxembourg).
- Public transport is free in Luxembourg (second class, since 2020): no fares to model
  (from general knowledge, not checked this session).
- Mobility Database (`https://files.mobilitydatabase.org/feeds_v2.csv`, fetched): Luxembourg
  has **0 active GTFS feeds**: `mdb-1108` and `mdb-3132` are both this same feed, both
  `inactive` (their data.public.lu resource ids are stale); mirrors at
  `https://files.mobilitydatabase.org/mdb-3132/latest.zip` not fetched. One active GBFS (Vel'OH! bikes).
- **FlixBus:** `https://gtfs.gis.flix.tech/gtfs_generic_eu.zip` (fetched, 34.5 MB, the same
  file `country.flix("eu")` already uses): stops in the box are Luxembourg Gare Centrale,
  Luxembourg P+R Bouillon, Esch-sur-Alzette, Differdange, Rodange (and Arlon Gare just over the border).

---

## 5. Homes

**Rung 1 (official API, free, no approval): none found.** Not searched in depth; nothing
turned up on data.public.lu beyond the Observatoire de l'Habitat's price statistics.

**Rungs 2 and 3: athome.lu does both, verified.** atHome is the main portal (rent and sale;
it also carries listings just over the borders, e.g. Thionville, Metz).
- A search page is server-rendered with the results as JSON in `window.__INITIAL_STATE__`
  (replace bare `undefined` with `null` to parse). `search.total`, `search.list` (20 a page),
  each with `id`, `price`, `geo` {`lat`, `lon`, `cityName`, `streetAddress`, `postalCode`,
  `country`}, `propertyType`, `propertySubType`, `bedroomsCount`, `roomsCount`,
  `bathroomsCount`, `propertySurface`, `media.items[].uri` (photos under
  `https://i1.static.athome.eu/` per the page's config), `meta.permalink` per language,
  `publisher`, `isNewBuild`, `hasFurnished` and more.
- **Drawn area in a shareable URL (rung 3), template:**
  `https://www.athome.lu/en/srp/?tr=rent&geopolygon={"polygon":[[lat,lng],[lat,lng],…]}`
  (URL-encode the JSON; **latitude first**; I closed the ring by repeating the first point).
  `tr=buy` for sale. `page=N` for more.
  - Verified by real fetches (2026-12-08, curl, desktop Chrome User-Agent, HTTP 200): a
    rectangle round the centre of Esch-sur-Alzette, `[[49.510,5.960],[49.510,6.000],[49.485,6.000],[49.485,5.960],[49.510,5.960]]`:
    rent → `total` 453, all 20 on the page in Esch-sur-Alzette with lat 49.4897-49.5050,
    lon 5.9722-5.9869 (inside the box); buy, `page=2` → `total` 684, 20 results, all Esch.
    The page's own `apireq` echoes the polygon as `where:[{geo:{pathPolygon:[{lat,lng}…]}}]`.
  - Also verified from the site's own script (`/portal-srp/search-f77ccab34cde2967f968.js`,
    fetched): it reads `geopolygon` (`{"polygon":[[lat,lng]…]}`), `geocircle`
    (`{"circle":[…]}`, shape not tested), `geopoint` (`{"coords":[[lat,lng]…]}`), `geobounds`
    (`{"bbox":…,"zoom":…}`, bbox order not tested) and `distance=<lat>,<lon>,<km>` (rung 4
    template `…/srp/?tr=rent&distance=49.6116,6.1319,5`, **from the script, not fetched**).
    Filters in the same script: `ptypes`, `price_min`, `price_max`, `srf_min`, `srf_max`,
    `bedrooms_min`, `bedrooms_max`, `rooms_min`…; `q` = place keys.
  - How a human browser shows a `geopolygon` link (map drawn, "Drawn area" token) was not
    seen: no browser used. The UI strings "Drawn area"/"Zone dessinée" exist, so it is a real feature.
  - A polygon the size of a whole travel-time area and a long vertex list were not tested (URL length limit unknown).
- Behind it: `apigw.prd.athomegroup.lu/api-listings/listings` (named in the page config; **not called**).
- robots.txt (fetched): `Crawl-delay: 1`; disallows `/search/`, `/recherche/`, `/suchen/`,
  `/myathome/` and others, **not `/srp/`**. Terms of use not read.
- Requests made to athome.lu: 8 (robots, home, 1 wrong URL that 404'd, /en/rent, the script, 2 polygon searches, none refused).

**immotop.lu: refused.** `https://www.immotop.lu/en/location-maisons-appartements/luxembourg-pays/`
→ **403 with a captcha page** on the first request. Stopped. robots.txt (200) disallows
`/search-map`, `/search-list`. It is an Immobiliare.it group site (Italian paths in robots);
whether it takes a drawn area in a URL is unverified and needs a look by hand in a normal browser.

**wortimmo.lu: place + radius only, unverified as a link.** `https://www.wortimmo.lu/en/rent`
fetched (200, 626 kB). Search form is `GET /en/property/search` with `qs[adType]`,
`qs[locId]`/`qs[locationId]`/`qs[locIds]`/`qs[locData]` (its own location ids) and
`qs[radius]` (2, 5, 10, 15, 20, 50 km), plus price, bedrooms, surface filters. No
latitude/longitude or polygon field seen. No template built (location ids unknown). 2 requests.

**vivi.lu: no linkable area found.** `https://www.vivi.lu/en/rent` and `/en/search` fetched
(200). The search is a **POST** form (`/en/search`) with hidden `latitude`, `longitude`,
`locationType`, `locationValue`, `locationReference` and radius buttons (2, 5, 10, 20 km).
A GET with `?latitude=49.4958&longitude=5.9806&radius=2` returned the same shell page with
"0 results" in the HTML (results load by script): **not confirmed either way**. robots.txt
disallows `/api/`. 4 requests.

**immoweb (Belgian):** not checked.

**Recommendation:** athome.lu for both the link (encoded polygon as JSON, latitude first) and
the listings service adapter (the same `/srp/` page, parsed from `__INITIAL_STATE__`; probe
again from the service's own machine, and read the terms). Luxembourg reaches "both" on the ladder.

---

## 6. OSM specifics

- **Extract:** `https://download.geofabrik.de/europe/luxembourg-latest.osm.pbf` (fetched;
  redirects to `…/europe/luxembourg/luxembourg-261207.osm.pbf`, **48.1 MB**). Alternative:
  `https://download.openstreetmap.fr/extracts/europe/luxembourg-latest.osm.pbf` (HEAD 200, 56.5 MB).
- **Cross-border buffer** (about 200,000 people commute in daily from France, Belgium and
  Germany; that figure is from memory): the country is 82 km tall and 57 km wide, so any
  useful buffer needs the neighbours. Geofabrik files (HEAD 200, sizes today):
  `europe/france/lorraine-latest.osm.pbf` 172.6 MB (Thionville, Metz, Longwy),
  `europe/belgium-latest.osm.pbf` 701 MB (Arlon, Bastogne; no smaller Belgian extract was checked),
  `europe/germany/rheinland-pfalz-latest.osm.pbf` 278 MB (Trier, Bitburg),
  `europe/germany/saarland-latest.osm.pbf` 55.3 MB (Merzig, Saarlouis). Same-day files, then
  `merge_and_clip`. The national GTFS already reaches Trier, Saarburg, Merzig, Bastogne. The
  neighbours' addresses, postcodes and index would be missing in the buffer (not researched, as instructed).
  Without a buffer the region still works for people living inside Luxembourg.
- **admin_level** (counted in the extract; the OSM wiki table's Luxembourg row was not
  reached, the page was cut off before "L"): 2 = country (1; `name`=Lëtzebuerg, `name:fr`
  Luxembourg, `name:de` Luxemburg); **6 = cantons** (12, named "Canton Vianden", plus the
  German-Luxembourg condominium); **8 = communes** (100 plus a few neighbours' in the
  extract); 9 = 198 polygons (city quartiers and similar); no level 4. The 3 districts were
  abolished in 2015.
  - What people write after a place: nothing administrative. Addresses are "street, L-1234
    Locality". For `show_level` use 8 (the commune: "Belval, Sanem", "Kirchberg,
    Luxembourg"), with 6 as the second level; `home` = "Lëtzebuerg" (also strip "Luxembourg",
    "Luxemburg", "Lëtzebuerg", "Grand-Duché de Luxembourg", "LU" from the end of queries,
    taking care that "Luxembourg" is also the city).
- **Names:** `name` is usually French for communes ("Weiler-la-Tour") with `name:lb`
  ("Weiler zum Tuer") and `name:de` ("Weiler zum Turm") alongside; quartiers often have only
  `name` + `name:lb` (Gasperich / Gaasperech). The country's `name` is Luxembourgish. Index
  `name`, `name:fr`, `name:lb`, `name:de` (and `name:en` for the country and capital).
- **Speeds** (counted on highways in the extract): explicit `maxspeed` is common: 50 (12,493
  ways), 30 (10,154), 90 (4,945), 70 (1,705), 20 (1,201), 130 (839), 110 (92). Implied-limit
  tags are used: `maxspeed:type` = `LU:urban` (195), `LU:rural` (166), `LU:zone30` (83),
  `LU:zone20` (6); `source:maxspeed` = `LU:motorway` (157). Motorways carry
  `maxspeed:conditional = 110 @ wet` (854 ways). Defaults for a profile: **urban 50, rural
  90, motorway 130 (110 in rain)**, living street 20, km/h. (OSM wiki "Default speed limits",
  fetched: Luxembourg urban 50, motorway 130 / 110 wet, living street and pedestrian zone 20,
  cycle street 30; the rural 90 comes from the tag counts.) A few `DE:` and `BE-WAL:` values
  appear on over-the-border ways.
- **Time zone:** Europe/Luxembourg (CET/CEST). The GTFS says Europe/Berlin: same clock.
- **Street words** (counted over the register's 8,744 street+locality pairs, first word):
  French: `rue` (4,540), `route` (213), `cité` (146), `place` (128), `avenue` (69),
  `boulevard` (51), `montée` (51), `impasse` (47), `chemin` (41), `grand-rue` (27), `allée`
  (21), `val`, `domaine`, `zone`, `z.a.e.`; Luxembourgish prepositions as first word, for
  field names used as streets: `am` (363), `op` (342), `an` (241), `um` (238), `om`, `a`,
  `beim`, `bei`, `im`, `hannert`. Luxembourgish/German one-word names recognised by their
  ending: `-wee` (373), `-strooss` (365), `-bierg` (141), `-gaass` (121), `-berg` (77),
  `-pad` (26), `-plaz` (7), `-weg` (4) ("Haaptstrooss", "Duerfstrooss", "Millewee",
  "Kierchewee"). `-strasse` did not occur in the register.
  Abbreviations people use (from general knowledge, not measured): r. (rue), rte (route), av.
  (avenue), bd / bvd / boul. (boulevard), pl. (place), imp. (impasse), ch. (chemin), all.
  (allée), mtée (montée), str. (Strooss/Strasse).
- **Number position:** French style, number first, usually with a comma: "13, rue Erasme,
  L-1468 Luxembourg". The register stores `rue` and `numero` separately. People also type
  "rue Erasme 13" (German/Belgian habit): accept both.

---

## 7. Bounding box and sanity places

- Country outline (from ACT's `pays` polygon, fetched): west 5.7357, south 49.4479, east
  6.5309, north 50.1828. **Suggested box: `[5.70, 49.42, 6.56, 50.21]`** (no buffer). With a
  commuting buffer of roughly 30 km: about `[5.30, 49.15, 6.95, 50.45]` (needs the four neighbouring extracts).
- Sanity places (coordinates are the mean of the register's address points unless said):
  1. **Luxembourg** (city): 49.6113, 6.1307 (21,229 addresses in the locality)
  2. **Esch-sur-Alzette** (second city): 49.4999, 5.9779
  3. **University of Luxembourg, Belval campus**: "2, place de l'Université, L-4365
     Esch-sur-Alzette": 49.5044, 5.9490 (register row)
  4. **Vianden** (small town, 694 addresses): 49.9346, 6.2098; or Clervaux 50.0561, 6.0268
  5. **L-1468** (rue Erasme, Kirchberg; STATEC's own address is 13, rue Erasme): 49.6238, 6.1499 (9 addresses)

---

## What I did not get to / could not verify

- The STATEC index's per-commune values (Bulletin 2/2017 not fetched; no data file found) and its direction.
- REVIS recipients and low-skill occupation share by commune as open tables (not found; search was by dataflow name only).
- Ville de Luxembourg's Observatoire social reports (503 to scripts); any quartier income table.
- The Eurostat 2021 grid's columns for Luxembourg (566 MB, not downloaded).
- The full-detail boundary shapefile (CRS and fields not opened); the quartier-name join to the rent table.
- lustat's and STATEC's own licence page (CC0 taken from data.public.lu's catalogue entries).
- athome.lu: terms of use; `geocircle`/`geobounds`/`distance` shapes; behaviour in a real browser; large polygons; probing from the service's machine.
- immotop.lu (403 + captcha at first request), vivi.lu (GET search unconfirmed), wortimmo.lu (no template), immoweb (not checked).
- The OSM wiki's admin_level row for Luxembourg (levels were counted from the extract instead); what all 198 level-9 areas are.
- Commuter numbers and free-transport facts are from memory, not checked.
