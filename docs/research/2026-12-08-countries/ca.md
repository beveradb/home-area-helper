# Canada (`ca`): data sources, researched 2026-12-08

Everything here was fetched in this session from a US IP address unless it says "unverified".
Scratch files: `docs/research/2026-12-08-countries/ca/` (24 MB kept; the
big downloads were inspected and deleted).

**One thing that shapes the whole country: Statistics Canada's web hosts challenge scripts.**
`www150.statcan.gc.ca` HTML pages and everything on `www12.statcan.gc.ca` (census boundary zips,
census profile bulk downloads) answered HTTP 403 with a Cloudflare managed challenge
(`cf-mitigated: challenge`, "We are validating your web browser"; the page printed "Country: US",
so a Canadian IP may be treated differently: untested). I did not try to get round it. What still
works without a browser:

| Host | Works from curl? |
|---|---|
| `www150.statcan.gc.ca/n1/pub/…/*.zip` (static files: CIMD, NAR, ODA) | **yes**, 200, range requests too |
| `www150.statcan.gc.ca/…/*.htm` (the pages that list those files) | no, 403 challenge (read through the Wayback Machine instead) |
| `www12.statcan.gc.ca` (2021 boundary files, census profile downloads) | no, 403 challenge, zips included |
| `api.statcan.gc.ca` (Census Profile SDMX API) | **yes**, no key |
| `ftp.maps.canada.ca`, `maps-cartes.services.geo.ca` (federal geospatial platform) | **yes** |
| `geo.statcan.gc.ca/geo_wa/rest/services` (ArcGIS) | metadata yes; every `query` timed out (504 after 60 s, three tries) |
| `www.statcan.gc.ca` (licence, ODA page) | yes |
| `open.canada.ca` CKAN API | yes |

## 1. Neighbourhood measure

### 1a. Canadian Index of Multiple Deprivation 2021 (CIMD): published, but no dimension is clean

- **Publisher:** Statistics Canada (Canadian Centre for Justice and Community Safety Statistics),
  catalogue 45-20-0001, released 2023-11-10, from the 2021 Census long form (microdata).
- **Geography:** dissemination areas (DAs), "populations generally range from 400 to 700". The ten
  provinces only: **the three territories are excluded**. 55,850 DAs in the user guide; scores
  suppressed for 545 DAs with fewer than 40 people. In the file I opened: 55,726 scored DAs,
  36.16 M people, mean 649 a DA (min 40, max 29,730).
- **Files (all verified):**
  - With geometry, the easiest: `https://ftp.maps.canada.ca/pub/statcan_statcan/Economic-indicators_Indicateur-economique/multiple_deprivation/2021/multiple_deprivation_2021.gdb.zip`
    (175,841,352 bytes, modified 2025-03-10; downloaded and opened with `ogrinfo`). File
    geodatabase, six polygon layers: `multiple_deprivation_can_DA` (55,726 features),
    `_on_DA` (20,159), `_qc_DA` (13,537), `_prairies_DA` (10,257), `_bc_DA` (7,357), `_atl_DA`
    (4,416). CRS "NAD83 Statistics Canada Lambert" (EPSG:3347). Fields: `DAUID` (8 chars),
    `DGUID`, `LANDAREA`, `PRUID`, `Province`, `DA_Population`, and for each of the four
    dimensions `<Dimension>_Q` (quintile 1-5) and `<Dimension>_S` (score):
    `Residential_instability_*`, `Ethno_cultural_composition_*`, `Economic_dependency_*`,
    `Situational_vulnerability_*`.
  - CSV, national: `https://www150.statcan.gc.ca/n1/pub/45-20-0001/2023001/csv/can_scores_quintiles_csv-eng.zip`
    (835,038 bytes; HEAD 200; contents read from the Wayback copy of the same URL: 55,850 rows,
    columns `PRCDDA, Province, Dissemination area (DA) Population, Residential instability
    Quintiles, Residential instability Scores, Economic dependency Quintiles, … Scores,
    Ethno-cultural composition Quintiles, … Scores, Situational vulnerability Quintiles, … Scores`).
    Regional files beside it: `on_`, `qc_`, `bc_`, `prairies_`, `atl_scores_quintiles_csv-eng.zip`
    (and `…/xlsx/…_xlsx-eng.zip`).
  - Map service: `https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/StatCan/multiple_deprivation_2021/MapServer/1`
    (same fields, 10,000 records a request, EPSG:3978; metadata read, not paged).
  - User guide (read from the Wayback copy, the live page is challenged):
    `https://www150.statcan.gc.ca/n1/pub/45-20-0001/452000012023002-eng.htm`.
- **Form:** principal-component scores and quintiles per dimension. **Higher = more deprived**
  ("A value of 1 corresponds to DAs that were the least deprived … 5 … the most deprived").
  **There is no overall score**: the guide suggests averaging the four quintiles only if they
  move the same way for the question asked. National and regional indexes are separate
  analyses with different ingredients: use the national one to compare provinces.
- **Licence:** Open Government Licence – Canada (open.canada.ca record
  `ec6dc8e7-2fa0-4e49-8969-38541ca0a34d`). Citation asked: "Statistics Canada. (2023). The
  Canadian Index of Multiple Deprivation, 2021. Statistics Canada Catalogue no. 45-20-0001."
- **Ingredients of the national index (22 variables; from the guide's Figure 1) and the protected
  ones:**

| Dimension | Ingredients | Protected ingredients | Clean? |
|---|---|---|---|
| Residential instability | apartment-building dwellings; persons living alone; owned dwellings (reversed); movers in past 5 years; married/common-law (reversed); median household income (reversed) | **married/common-law** and **living alone** (family/marital status) | **no** |
| Ethno-cultural composition | foreign-born; visible minority; no knowledge of English or French; persons per room; recent immigrants | all but persons-per-room (**race, immigration, language**) | **no, leave out entirely** |
| Economic dependency | labour-force participation (reversed); **aged 65+**; employment-to-population ratio (reversed); **dependency ratio** (0-14 and 65+ over 15-64); government transfer recipients | **age** (two of five, and the employment ratios largely track age too) | **no** |
| Situational vulnerability | **Indigenous identity**; aged 25-64 without high-school diploma; homes needing major repairs; **single-parent families**; median dwelling value (reversed) (corrected 2026-12-11: median income is in residential instability, not here) | **Indigenous identity** (race/ethnicity), **single-parent families** (family status) | **no**, though it is the closest to a "how well-off" measure |

  The regional versions are no better (Ontario's ethno-cultural dimension adds "no religious
  affiliation"; the Prairies' situational vulnerability leads with Indigenous identity; the
  Atlantic residential-instability dimension is children and youth shares).
- **Verdict:** every published dimension is a principal component with at least one protected
  characteristic loaded into it, and the scores can't be un-mixed. **Don't ship a CIMD dimension
  as the "better area" measure.** Use it as the validation target (correlate an own index against
  `Situational_vulnerability_S`), exactly as the US index was checked against SVI theme 1. This
  needs the owner's decision; it is the main judgement call for Canada.
- Also seen, not examined: StatCan's **Canadian Index of Social Resilience / Social Vulnerability
  2021** (DA level, quintiles; made for natural-hazard planning),
  `https://maps-cartes.services.geo.ca/server2_serveur2/rest/services/StatCan/social_resilience_and_vulnerability_indexes_2021/MapServer`
  (metadata read). Its ingredients were not read; social-vulnerability indexes normally include
  age and disability.

### 1b. Recommended: an own index from the 2021 Census Profile at DA level (the `acs.py` pattern)

- **Source that works without a browser: the Census Profile SDMX API**,
  `https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest/` (no key, no login).
  Dataflows listed by `…/dataflow/STC_CP`: `DF_DA`, `DF_ADA`, `DF_CT`, `DF_CSD`, `DF_CD`,
  `DF_FSA`, `DF_PR`, …
- **Verified bulk query:** `…/rest/data/STC_CP,DF_DA/A5..1.2230+331+230.` with
  `Accept: text/csv` returned **all 57,936 DAs** (territories included) for three characteristics:
  44 MB, 123 s, HTTP 200. Key order: frequency `A5` . area (blank = all; one DA is its DGUID,
  e.g. `2021S051235204831`) . gender (`1` = total) . characteristic ids joined by `+` . statistic
  (blank = all; rows come back with `STATISTIC` 1 and 4, same value for rates and medians).
  CSV columns: `DATAFLOW, FREQ, TIME_PERIOD, REF_AREA, GENDER, CHARACTERISTIC, STATISTIC,
  OBS_VALUE, DECIMALS, FLAG, TOPIC, NOTE, RELEASE_DATE, GEO_LEVEL, ALT_GEO_CODE, GEO_DESC,
  PROV_TERR, DATA_QUALITY_FLAG, TNR_LF, TNR_SF, CI_LOW, CI_HIGH`. `ALT_GEO_CODE` is the 8-digit
  `DAUID` that joins to the boundaries; `TNR_SF`/`TNR_LF` are the non-response rates (filter on them).
- **Characteristic ids** (from `…/rest/codelist/STC_CP/CL_CHARACTERISTIC`, 2,631 codes, read):
  `230` median after-tax income of household in 2020 ($); `229` median total household income;
  `115` median after-tax income among recipients; `331` prevalence of low income, LIM-AT (%);
  `346` prevalence of low income, LICO-AT (%); `2230` unemployment rate; `2229` employment rate;
  `2228` participation rate; `1999` and `2015` "No certificate, diploma or degree" (two
  education universes, 15+ and 25-64: check which is which by the parent row and divide by its
  total); `1437` dwellings needing major repairs; `1471` / `1479` % of owner / tenant households in core
  housing need; `1470` / `1478` % of owner / tenant households spending 30%+ on shelter; `1474` median dwelling value;
  `144`/`226` government transfers (%).
- **Clean ingredients to propose:** median after-tax household income, LIM-AT rate, unemployment
  rate, share of 25-64 without a high-school diploma, major repairs, core housing need. None is a
  protected characteristic. (Avoid government transfers: mostly pensions and child benefits, so age
  and family status by proxy.)
- **Caveats:** income is for 2020 (pandemic benefits flattened low incomes) and the labour figures
  are for May 2021 (pandemic unemployment). Median household income was blank for 3,745 of 57,936
  DAs (6.5%: suppressed or tiny). Long-form figures are a 25% sample: small DAs are noisy (the API
  gives `CI_LOW`/`CI_HIGH`). The **2026 Census** was taken in May 2026; its DA boundaries are
  already on StatCan's ArcGIS server (`…/geo_wa/rest/services/2026/Cartographic_boundary_files`,
  layer `lda_000b26s_e`), but income and labour tables normally follow about 14-18 months after
  census day (unverified for 2026): build on 2021 now, expect to redo in late 2027.
- **Licence:** Statistics Canada Open Licence (read at `https://www.statcan.gc.ca/en/reference/licence`):
  use, reproduce, publish, distribute or sell the information and value-added products;
  no implied endorsement; no linking to identify a person. Credit for a derived product:
  "Adapted from Statistics Canada, *name of product*, *reference date*. This does not constitute
  an endorsement by Statistics Canada of this product."
- Bulk CSV alternative (catalogue 98-401-X2021006, DA level by region): on `www12`, challenged,
  not fetched; no Wayback copy found.

### 1c. Boundaries (dissemination areas, `DAUID`)

- **Works today:** the CIMD geodatabase above carries the 2021 cartographic DA polygons (land only,
  `LANDAREA` field) for the 55,726 scored provincial DAs, in EPSG:3347, id `DAUID`. It lacks the
  territories (222 DAs, counts below) and the unscored provincial DAs: 57,936 DAs in the census
  profile against 55,726 here, so 2,210 DAs (3.8%, mostly tiny populations or reserves with
  high non-response) would have no polygon.
- **The complete file, blocked to scripts:** 2021 cartographic boundary file
  `https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/files-fichiers/lda_000b21a_e.zip`
  (shapefile, EPSG:3347, fields `DAUID, DGUID, LANDAREA, PRUID` per the ArcGIS layer of the same
  file): **403 challenge** from curl. Needs one manual browser download (`Source(manual=…)`), or
  a run from a machine the challenge lets through. The Wayback Machine holds only the *digital*
  (not coast-clipped) version, `lda_000a21a_e.zip`, 96.6 MB, captured 2026-04-22 (seen in its
  index, not downloaded).
- **ArcGIS alternative, currently unusable:** `https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/12`
  (`DA - lda_000b21s_e`; fields `DAUID, DGUID, LANDAREA, PRUID`; 6,000 records a request;
  GeoJSON supported): layer metadata read, but every `query` returned 504 after 60 s.
- **Not this one:** `ftp.maps.canada.ca/…/Census_Recensement/dissemination_areas/dissemination_areas_en.gdb.zip`
  (48.8 MB) has 56,590 features: the **2016** DAs (downloaded, counted, deleted).
- DAs per province in the profile API: ON 20,468; QC 13,806; BC 7,848; AB 6,203; SK 2,625;
  MB 2,223; NS 1,670; NB 1,470; NL 1,082; PE 319; NT 98; YT 74; NU 50.

## 2. Addresses

### National Address Register (NAR): recommended

- **Publisher:** Statistics Canada, catalogue 46-26-0002. Twice a year; latest **June 2026**.
- **URL (verified, HEAD 200 and range reads):** `https://www150.statcan.gc.ca/n1/pub/46-26-0002/2022001/202606.zip`,
  **1,665,944,959 bytes** (1.67 GB), modified 2026-06-26. Earlier: `202512.zip`, `202507.zip`
  (2.0 GB), `202412.zip`, `2024.zip`, `2023.zip`, `2022.zip` in the same folder (names from the
  archived listing page `462600022022001-eng.htm`; the live page is challenged, so the next
  release's name has to be guessed as `YYYYMM.zip` or read through the Wayback Machine).
- **Format:** a zip of CSVs (UTF-8 with BOM), split by province code and into parts:
  `Addresses/Address_<PR>[_part_N].csv` (36 files, about 3.9 GB unzipped) and
  `Locations/Location_<PR>[_part_N].csv` (22 files, about 2.0 GB), plus the guides. Province
  codes: 10 NL, 11 PE, 12 NS, 13 NB, 24 QC, 35 ON, 46 MB, 47 SK, 48 AB, 59 BC, 60 YT, 61 NT, 62 NU.
  The zip can be read member by member with HTTP range requests (done here), so one province
  doesn't need the whole 1.7 GB.
- **Columns (read from the file):**
  - Address: `LOC_GUID, ADDR_GUID, APT_NO_LABEL, CIVIC_NO, CIVIC_NO_SUFFIX, OFFICIAL_STREET_NAME,
    OFFICIAL_STREET_TYPE, OFFICIAL_STREET_DIR, PROV_CODE, CSD_ENG_NAME, CSD_FRE_NAME,
    CSD_TYPE_ENG_CODE, CSD_TYPE_FRE_CODE, MAIL_STREET_NAME, MAIL_STREET_TYPE, MAIL_STREET_DIR,
    MAIL_MUN_NAME, MAIL_PROV_ABVN, MAIL_POSTAL_CODE, BG_DLS_* (six prairie land-survey fields),
    BG_X, BG_Y, BF_REPPOINT_X, BF_REPPOINT_Y, BU_N_CIVIC_ADD, BU_USE`
    (`BG_X/Y` and `BF_REPPOINT_X/Y` are in EPSG:3347; `BU_USE` 1 residential, 2 partly, 3 non-residential, 4 unknown).
  - Location: `LOC_GUID, CSD_CODE, FED_CODE, FED_ENG_NAME, FED_FRE_NAME, ER_CODE, ER_ENG_NAME,
    ER_FRE_NAME, BG_LATITUDE, BG_LONGITUDE, BF_REPPOINT_LATITUDE, BF_REPPOINT_LONGITUDE` (EPSG:4326).
  - One location is a building; one address is a unit in it (`APT_NO_LABEL`). `BG_*` is the
    building's point ("may represent the road access point or driveway"); `BF_REPPOINT_*` is the
    centre of the block face, a fallback.
- **Coordinates: yes. Postal codes: yes** (`MAIL_POSTAL_CODE`, six characters without the space).
- **Counts:** Prince Edward Island, read whole: 87,085 addresses on 72,211 locations; 98.0% of
  addresses have a building point, 99.2% a point of either kind, 98.9% a postal code (4,107
  distinct codes). National totals **estimated** from the CSV sizes at PEI's bytes per row: about
  **16.9 M addresses on about 12.5 M locations** (not counted).
- **Quirks seen:** some rural Ontario rows have no coordinates at all; street type is a separate
  abbreviated column (`RD`, `ST`, `AVE`, `CRES`; Quebec `RUE`, `AV`, `CH`, `BOUL`), and a few rows
  carry the type inside the name ("5th Line Ehs", "du Lac-Barnabé" with the type only in the
  mailing columns).
- **Licence:** Statistics Canada Open Licence ("made available for free under the Statistics
  Canada Open Licence. The NAR also contains information licensed under the Open Government
  Licence – Yukon"). DOI `https://doi.org/10.25318/46260002-eng`.
- Needs a new reader (`schema="nar"`: join Address to Location on `LOC_GUID`, collapse units to
  one point per civic number).

### Open Database of Addresses (ODA): superseded, useful only as an answer key

- StatCan, catalogue 46-26-0001, version 1.0, compiled January-April 2021 from 99 municipal and
  provincial open datasets, "approximately 10 million records". Open Government Licence – Canada
  (page `https://www.statcan.gc.ca/en/lode/databases/oda`, read).
- Files (all HEAD 200): `https://www150.statcan.gc.ca/n1/en/pub/46-26-0001/2021001/ODA_<XX>_v1.zip`:
  ON 162.0 MB, AB 73.6, NS 53.7, QC 39.0, NB 35.5, BC 27.9, MB 11.7, SK 6.1, PE 3.3, NT 0.8.
  **No file for NL, YT or NU**, and coverage inside provinces is only where a council published.
- Columns (PEI file read): `latitude, longitude, source_id, id, group_id, street_no, street,
  str_name, str_type, str_dir, unit, city, postal_code, full_addr, city_pcs, str_name_pcs,
  str_type_pcs, str_dir_pcs, csduid, csdname, pruid, provider`. `postal_code` is mostly empty.
- Its sources fed the NAR's validation, so it is not independent of the NAR; but it is a
  different compilation with the councils' own points, so it can serve as a held-out answer key
  where a council's file exists.

### OSM addresses

- 6.36 M objects with `addr:housenumber` in Canada (Geofabrik taginfo, read): about **half** of
  the NAR's estimated 12.5 M locations. Uneven: PEI's extract has 73,592 against the NAR's 72,211
  locations (an import), big cities are good, most of rural Canada is thin. Only 1,205 of PEI's
  carry a postcode.

## 3. Postcodes

- **Format:** `A1A 1A1` (letter digit letter, space, digit letter digit). The first three are the
  forward sortation area (FSA); the first letter is the province or region (`M` Toronto, `H`
  Montréal, `V` BC, `K`/`L`/`N`/`P` Ontario, `G`/`J` Quebec, `T` Alberta…). A `0` second
  character marks a rural FSA. Letters D, F, I, O, Q, U never appear; W and Z never lead. People
  type it with or without the space, in either case.
- **Canada Post's file is not open** (licensed; StatCan's PCCF conversion file is licensed too).
- **Recommended: build postcode points from the NAR** (the `build_nl_postcodes` pattern: the
  middle of each code's addresses), since `MAIL_POSTAL_CODE` is 99% filled. Rural codes cover a
  whole village or route, so they will be coarse: correct, that's what they are.
- **GeoNames (CC BY 4.0), verified by download:**
  - `https://download.geonames.org/export/zip/CA.zip` (37,559 bytes): **1,657 rows, FSAs only**
    (1,653 distinct three-character codes; ON 530, QC 422, BC 193, AB 155…).
  - `https://download.geonames.org/export/zip/CA_full.csv.zip` (6,397,769 bytes):
    **900,676 rows, 899,779 distinct full six-character codes**, all accuracy 6; ON 298,607,
    QC 226,822, BC 122,424, AB 92,722, NB 61,082, NS 30,188, MB 27,061, SK 23,750, NL 11,975,
    PE 4,366, YT 1,055, NT 571, NU 53. Columns as every GeoNames postal file (tab-separated:
    country, code, place, province, province code, …, lat, lon, accuracy). Spot checks all present
    and plausible: `M5V 3L9` 43.642, -79.386; `K1A 0A6` 45.4238, -75.6974; `H3A 0G4`; `V6T 1Z4`;
    `B0J 2C0` Lunenburg. Origin of the full file isn't documented: use it to fill codes the NAR
    lacks and as a cross-check (PEI: 4,366 here, 4,107 in the NAR).
- **FSA boundaries:** StatCan 2021 Census FSA cartographic boundary file,
  `https://www12.statcan.gc.ca/census-recensement/2021/geo/sip-pis/boundary-limites/files-fichiers/lfsa000b21a_e.zip`:
  **403 challenge** (manual download only). Same layer on ArcGIS: `…/2021/Cartographic_boundary_files/MapServer/14`
  (`FSA - lfsa000b21s_e`; fields `CFSAUID, DGUID, PRUID, PRNAME, LANDAREA`; metadata read,
  queries time out). Not needed if FSA points come from the NAR or GeoNames.

## 4. Public transport (GTFS)

- **No national feed and no national journey planner.** Every agency publishes its own.
- **Mobility Database** (`https://files.mobilitydatabase.org/feeds_v2.csv`, 3.2 MB, downloaded):
  **134 active GTFS schedule feeds for Canada**, all marked official, **none needing a key**
  (`urls.authentication_type` 0 for all). By province: BC 41 (33 of them BC Transit systems),
  ON 39, QC 31 (10 exo), AB 8, NB 4, MB 3, SK 2, NS 2, and one each YT, NL, PE, NT. (Also 83
  deprecated, 17 inactive, 4 future, and 216 active GTFS-realtime.) Each has a stable mirror at
  `https://files.mobilitydatabase.org/<id>/latest.zip`: use it where the agency's own URL
  moves (two had: see below). This is the US pattern (`Mobility Database feeds + Flix`) unchanged.
- **Direct URLs checked today (HEAD or GET, no key):**

| Agency | URL | Size | Modified |
|---|---|---|---|
| TTC (Toronto) | `http://opendata.toronto.ca/toronto.transit.commission/ttc-routes-and-schedules/OpenData_TTC_Schedules.zip` | 29.0 MB | 2026-11-05 |
| STM (Montréal) | `https://www.stm.info/sites/default/files/gtfs/gtfs_stm.zip` | 69.1 MB | 2026-11-03 |
| TransLink (Vancouver) | `https://gtfs-static.translink.ca/gtfs/google_transit.zip` | 16.2 MB | 2026-12-04 |
| OC Transpo (Ottawa) | `https://oct-gtfs-emasagcnfmcgeham.z01.azurefd.net/public-access/GTFSExport.zip` | 43.8 MB | 2026-12-08 |
| Calgary Transit | `https://data.calgary.ca/download/npk7-z3bj/application%2Fzip` | 21.6 MB | HEAD gives 403, GET 200 |
| Edmonton (ETS) | `https://gtfs.edmonton.ca/TMGTFSRealTimeWebService/GTFS/GTFS.zip` | 19.1 MB | 2026-11-30 |
| GO Transit (Metrolinx) | `https://assets.metrolinx.com/raw/upload/Documents/Metrolinx/Open%20Data/GO-GTFS.zip` | 10.9 MB | 2026-12-03 |
| UP Express | `https://assets.metrolinx.com/raw/upload/Documents/Metrolinx/Open%20Data/UP-GTFS.zip` | 0.9 MB | 2026-12-03 |
| VIA Rail (national rail) | `https://www.viarail.ca/sites/all/files/gtfs/viarail.zip` | 1.0 MB | 2026-11-20 |
| exo trains (Montréal commuter rail) | `https://exo.quebec/uploads/ressources-telechargeables/a-propos/donnees-ouvertes/trains/google_transit.zip` | 0.1 MB | 2026-12-01 |
| RTC (Québec City) | `https://cdn.rtcquebec.ca/Site_Internet/DonneesOuvertes/googletransit.zip` | 27.3 MB | 2026-12-07 |
| Winnipeg Transit | `http://gtfs.winnipegtransit.com/google_transit.zip` | 10.9 MB | 2026-12-08 |
| Halifax Transit | `http://gtfs.halifax.ca/static/google_transit.zip` | 7.6 MB | 2026-11-18 |
| MiWay (Mississauga) | `https://www.miapp.ca/GTFS/google_transit.zip` | 12.7 MB | 2026-11-17 |
| BC Transit, Victoria | `https://bct.tmix.se/Tmix.Cap.TdExport.WebApi/gtfs/?operatorIds=48` | 11.5 MB | GET only (HEAD 405) |
| BC Ferries | `http://data.trilliumtransit.com/gtfs/bcferries-bc-ca/bcferries-bc-ca.zip` | 0.08 MB | 2026-11-26 |
| Ontario Northland (coach, rail) | `https://ontarionorthland.tmix.se/gtfs/gtfs.zip` | 0.7 MB | 2026-12-07 |

- **Stale in the catalogue:** exo's `https://exo.quebec/xdata/<network>/google_transit.zip` now
  returns an HTML page (200, not a zip): the current ones are under
  `https://exo.quebec/uploads/ressources-telechargeables/a-propos/donnees-ouvertes/<network>/google_transit.zip`
  (11 networks listed on exo's open-data page: `trains, citcrc, citla, citpi, citso, citsv, citvr,
  lrrs, mrclasso, mrclm, omitsju`). York Region Transit's `https://www.yrt.ca/google/google_transit.zip`
  is 404; the mirror `https://files.mobilitydatabase.org/mdb-728/latest.zip` (4.2 MB, 2026-12-01) works.
- **Gaps in the active list:** Saskatoon Transit and Réseau de transport de Longueuil are
  "future" (URLs `https://apps5.saskatoon.ca/data/gtfs/google_transit.zip`,
  `https://www.rtl-longueuil.qc.ca/transit/latestfeed/RTL.zip`, not checked); Rider Express
  (prairie coaches) is inactive. Also present and active: REM (`https://gtfs.gpmmom.ca/gtfs/gtfs.zip`),
  STL Laval, STO Gatineau, Lévis, Sherbrooke, Trois-Rivières, GRT (Waterloo), HSR (Hamilton),
  Durham, Brampton, Niagara, Windsor, London, Kingston, Regina, Maritime Bus, Orléans Express.
- **Coaches:** FlixBus's North America feed `http://gtfs.gis.flix.tech/gtfs_generic_us.zip`
  (7.8 MB, 2026-12-06; already used for the US) includes Canada: 124 of its 1,029 stops are in
  Canadian time zones (Ontario, Alberta, Saskatchewan, Manitoba; Banff, Calgary, Edmonton,
  Kingston, London…). Amtrak's feed (`https://content.amtrak.com/content/gtfs/GTFS.zip`, from the
  catalogue, not fetched) reaches Vancouver, Toronto and Montréal.
- Licences vary by agency (mostly each city's open-data licence, modelled on OGL-Canada); the
  catalogue's `urls.license` column has them. Not read one by one.

## 5. Homes

### Rung 1: an official API. None open to us

- **CREA's DDF** (the national MLS feed behind REALTOR.ca) is not self-serve: a member agent has
  to opt a feed in and the developer signs a data agreement with CREA as a technology provider
  (secondary sources only; CREA's own page 404'd: **unverified**). RentCast is US only.

### Rung 2: on our own map. Sales: Redfin.ca works with the existing adapter. Rentals: Kijiji.

| Portal | What it has | Probe today (curl, desktop Chrome User-Agent, US IP) |
|---|---|---|
| **Redfin.ca** | sales, national (data source "CREA"); **no rentals** | `https://www.redfin.ca/stingray/api/gis?…&market=ontario&…&poly=<ring>&user_poly=<ring>` with the US adapter's exact parameters: **200, 350 homes (the cap), all 350 inside the test box** in central Toronto. Each has `latLong`, `streetLine`, `city`, `state` "ON", `postalCode` "M4J 2C1", `price`, `beds`, `baths`, `mlsId`, `url`, `photos`, `countryCode` "CA". Without `market` and `user_poly` the polygon was ignored (20 homes, some outside), as in the US. The rentals endpoint (`/stingray/api/v1/search/rentals?…market=ontario…`) answered 200 with `{"homes":[],"numMatchedHomes":0}`. The HTML page `https://www.redfin.ca/on/toronto` got an AWS WAF challenge (202): only the API was reachable. Four requests in all. `market=ontario` is the only slug tried: confirm one per province from hf2. |
| **Kijiji** | rentals (and private sales), national, the biggest rental classifieds | `https://www.kijiji.ca/b-apartments-condos/canada/c37l0?address=Kitchener%2C+ON&ll=43.4516%2C-80.4925&radius=3.0`: **200, "608 Apartments, Condos & Houses For Rent"**, 43 listings on the page, **every one within 3.0 km** of the point. The page's `__NEXT_DATA__` (Apollo state, `RealEstateListing:<id>`) has title, description, `imageUrls`, `url`, price, and `location.address` ("130 Avalon, Kitchener, ON, N2M 4N7") with `coordinates.latitude/longitude` and `distance`. Circle, not polygon: fetch the circle round the drawn area and clip. Two requests. |
| REALTOR.ca | sales and rentals, national, the official MLS site | **403 "Sorry, you have been blocked"** on both `https://www.realtor.ca/map` and the one POST to `https://api2.realtor.ca/Listing.svc/PropertySearch_Post`. Stopped. |
| Centris (Quebec's MLS site) | sales and rentals, Quebec | `https://www.centris.ca/en/properties~for-sale~montreal-island`: 200, 683 KB, server-rendered results. Its map/marker endpoint was not probed. Worth an adapter for Quebec rentals and sales. |
| Zillow | Canadian sales | `https://www.zillow.com/toronto-on/`: 200, `__NEXT_DATA__` with 82 `zpid`s, `latLong` and `mapBounds`. One request; Zillow's US pages have shown a human check before. |
| DuProprio (Quebec, private sales) | sales | `https://duproprio.com/en/search/list?search=true&regions%5B0%5D=6`: 200, 1.35 MB. Not examined. |
| Royal LePage | sales | `https://www.royallepage.ca/en/on/toronto/properties/`: 200. Not examined. |
| HouseSigma | sales, sold prices (ON, BC, AB) | `https://housesigma.com/on/map/?lat=43.65&lon=-79.38&zoom=14`: 200 but an empty app shell; its data API was not probed. |
| Zolo | sales, rentals | 403, Cloudflare "Just a moment..." |
| Rentals.ca | rentals | 403, Cloudflare "Just a moment..." |
| Zumper, PadMapper | rentals | 200 with a "Client Challenge" page (bot check), no content |
| Point2Homes | sales, rentals | 403, Cloudflare "Just a moment..." |
| REW.ca (BC) | sales, rentals | 403, Cloudflare "Attention Required!" |

  So: **Redfin.ca for buying** (the US adapter with `ORIGIN` and `market` changed, currency CAD)
  and **Kijiji for renting** (a new adapter, radius search). Probes were from this Mac, not hf2:
  repeat from hf2 before building. Getting round the blocked ones (REALTOR.ca, Rentals.ca,
  Zumper) needs the owner's explicit yes, as for Funda.

### Rung 3: a link that carries the drawn shape. None found

- No Canadian portal was seen to take a polygon in a URL. REALTOR.ca and HouseSigma let people
  draw on the map, but whether the shape reaches the URL could not be tested (blocked / app
  shell): check by hand in a normal browser. Redfin drops a drawn shape from its URLs (the US finding).

### Rung 4: links with a box or a radius

- **REALTOR.ca, bounding box in the URL hash (from third-party scraper documentation; not
  verified on the site, which blocks us):**
  `https://www.realtor.ca/map#ZoomLevel={zoom}&Center={lat}%2C{lon}&LatitudeMax={north}&LongitudeMax={east}&LatitudeMin={south}&LongitudeMin={west}&view=list&Sort=6-D&PropertyTypeGroupID=1&TransactionTypeId={2|3}&PropertySearchTypeId=1&Currency=CAD`
  Example as published: `https://www.realtor.ca/map#ZoomLevel=13&Center=43.653226%2C-79.383184&LatitudeMax=43.68&LongitudeMax=-79.33&LatitudeMin=43.62&LongitudeMin=-79.43&view=list&Sort=6-D&PropertyTypeGroupID=1&TransactionTypeId=2&PropertySearchTypeId=1&Currency=CAD`.
  `TransactionTypeId`: 2 = for sale, 3 = for rent (most sources; one package disagrees).
  `PropertyTypeGroupID=1` residential; `Sort=6-D` newest first; `Center` is "lat,lon" with the
  comma escaped. **Open it by hand in a browser before adding it to `homeLinks`.**
- **Kijiji, point and radius (verified above):**
  `https://www.kijiji.ca/b-apartments-condos/canada/c37l0?ll={lat}%2C{lon}&radius={km}` for
  rentals (the `address=` label is optional text; category `c37` is long-term rentals, `l0` all
  of Canada). Houses for sale are category `c35` (`b-house-for-sale`): unverified.
- Redfin.ca box link (the US pattern, province page plus `/filter/viewport=N:S:E:W`): **unverified**
  for redfin.ca; its HTML pages gave a WAF challenge to curl.
- Zillow's `searchQueryState` with `mapBounds` (west, east, south, north seen in its page data):
  template not tested.

## 6. OSM specifics

- **Extracts (Geofabrik, sizes from its index page today):** all of Canada
  `https://download.geofabrik.de/north-america/canada-latest.osm.pbf` **6.49 GB** (6,493,678,121
  bytes, 2026-12-07). Provinces, `https://download.geofabrik.de/north-america/canada/<name>-latest.osm.pbf`:

| Province / territory | File name | Size | People (scored DAs, 2021) |
|---|---|---|---|
| Ontario | `ontario` | 972 MB | 14.02 M |
| Quebec | `quebec` | 1.1 GB | 8.30 M |
| British Columbia | `british-columbia` | 1.2 GB | 4.90 M |
| Alberta | `alberta` | 337 MB | 4.16 M |
| Manitoba | `manitoba` | 207 MB | 1.30 M |
| Saskatchewan | `saskatchewan` | 113 MB | 1.10 M |
| Nova Scotia | `nova-scotia` | 95.2 MB | 0.96 M |
| New Brunswick | `new-brunswick` | 63.7 MB | 0.76 M |
| Newfoundland and Labrador | `newfoundland-and-labrador` | 248 MB | 0.50 M |
| Prince Edward Island | `prince-edward-island` | 11.1 MB | 0.15 M |
| Northwest Territories | `northwest-territories` | 377 MB | (about 41,000) |
| Yukon | `yukon` | 55.9 MB | (about 40,000) |
| Nunavut | `nunavut` | 1.4 GB | (about 37,000) |

  (Territory populations are from memory, not checked; they are not in the CIMD.) The big files
  for BC, Quebec, Nunavut and the NWT are mostly lakes, coast and forest, not roads.
  openstreetmap.fr mirrors them at `https://download.openstreetmap.fr/extracts/north-america/canada/<name>-latest.osm.pbf`
  (underscores in names; Ontario 1.06 GB, HEAD 200), the fallback used for the Netherlands.
- **One region or by province? By province**, the US-state pattern:
  1. Size: 6.5 GB of OSM and a basemap of the second-largest country on earth is far beyond one
     region's budget; Ontario alone is the size of Texas's data.
  2. People search and commute within a province; nobody needs Vancouver and Halifax in one index.
  3. Every source splits cleanly by province code (`PRUID`/`PROV_CODE` 35, 24, 59…): NAR files,
     the profile API's `PROV_TERR`, the CIMD layers, GTFS by agency, Geofabrik.
  4. Redfin's `market` is per province.
  Use a drawn area, not the box (`make_area.py` pattern): the populated strip of each province is
  a fraction of its rectangle (clip Ontario and Quebec at about 51°N to drop the empty north, or
  size the basemap first).
  **Order by population:** Ontario (38% of Canadians), Quebec (23%), British Columbia (13%),
  Alberta (11%): those four are 86%. Then Manitoba, Saskatchewan, Nova Scotia, New Brunswick,
  Newfoundland and Labrador, PEI. Suggest Ontario first (English, Toronto, best transit data),
  **Quebec second** because it brings all the French work (street words, Centris); Nova Scotia,
  New Brunswick and PEI could ship as one "Maritimes" region (170 MB together). The territories
  have no CIMD and no portal coverage worth the name: last, or never.
  **Ottawa-Gatineau straddles Ontario and Quebec**: each region needs the other's extract in its
  commuting margin (the `merge_and_clip` case), as do Lloydminster (AB/SK) and the US border
  cities (Windsor-Detroit, Niagara).
- **`admin_level` (counted today from Overpass: 11,441 administrative relations in Canada):**
  2 country; **4 province or territory** (13); 5 Quebec's administrative regions and Nova
  Scotia's counties (69); **6** counties, regional municipalities, Quebec's MRCs, census divisions
  and single-tier cities such as Toronto (1,542); 7 (3 oddities); **8 municipalities** (cities,
  towns, townships, villages: 5,599); 9 boroughs and wards (Québec City's arrondissements, 1,564);
  10 neighbourhoods and Montréal's boroughs (2,634). **People write the province after a place**,
  as its two-letter code: "Kingston, ON", "Laval, QC". So `AdminAreas((4, 6, 8), show_level=4,
  home=<province>)`, with the `ISO3166-2` suffix as the alternative name, as for US states.
  Names can be bilingual in OSM ("New Brunswick / Nouveau-Brunswick").
- **Speed limits:** km/h everywhere; `maxspeed` is a bare number (top values in Canada: 50, 80,
  40, 30, 60, 100, 70, 90, 110; a few thousand stray "25 mph"). Implied-limit tags are rare:
  `maxspeed:type` has `sign` 16,715, `CA:urban` 4,444, `CA-BC:urban` 1,458, `CA-AB:zone40` 1,148,
  `CA:rural` 320, `CA-AB:urban`, `CA-SK:urban`, `CA-ON:urban` (Geofabrik taginfo). So the pattern
  is `CA:urban`/`CA:rural` and `CA-<PR>:urban`. Statutory defaults differ by province (OSM wiki
  "Default speed limits", read in part): urban 50 everywhere; rural 80 in Ontario, BC, New
  Brunswick, Nova Scotia, Newfoundland and Saskatchewan; 90 in Quebec (70 on gravel), Manitoba
  and the territories; Alberta 80 on roads and 100 on provincial highways; PEI's page says 100
  (doubtful: check). Motorways are signed: 100 in Ontario (110 on some stretches) and Quebec,
  110 in Alberta, Saskatchewan, Manitoba, Nova Scotia and New Brunswick, up to 120 in BC (from
  memory: unverified, and the signs are tagged anyway). A `ca` roads profile: km/h, urban 50,
  rural 80, motorway 100, with Quebec's rural 90 if profiles go per province.
- **Highway classes (OSM wiki "Canadian tagging guidelines", read):** `motorway` controlled
  access; `trunk` "limited access and is part of the national highway system"; `primary` "a major
  highway linking large towns"; `secondary` provincial secondary and county roads.
- **Time zones (six):** `America/St_Johns` (Newfoundland, UTC-3:30), `America/Halifax` (NS, NB,
  PEI, Labrador), `America/Toronto` (Ontario, Quebec, eastern Nunavut), `America/Winnipeg`
  (Manitoba), `America/Regina` (Saskatchewan: no daylight saving), `America/Edmonton` (Alberta),
  `America/Vancouver` (BC). Exceptions inside provinces: north-west Ontario on Central, BC's Peace
  River and East Kootenay on Mountain, Lloydminster on Alberta time, `America/Whitehorse` (Yukon:
  permanent UTC-7). From memory, not fetched; BC legislated an end to clock changes: check
  current tzdata before relying on Vancouver's offset.
- **Street words.** English Canada writes "123 Main St W": number first, type after the name,
  direction last (`N`, `S`, `E`, `W`), unit before the number with a hyphen ("12-123 Main St")
  or as "Unit 12". **Quebec (French): the number still goes first, but the type goes before the
  name**: "1234 rue Sainte-Catherine Ouest", "2150, rue Saint-Marc" (often a comma after the
  number), then direction (`E` Est, `O` Ouest, `N` Nord, `S` Sud). Linking words belong to the
  name: "chemin de la Côte-des-Neiges", "boulevard des Laurentides", "rue du Parc". Ordinals:
  "1re Avenue", "3e Rue", "25e Avenue". The NAR's Quebec sample (68,811 addresses) by type:
  `RUE` 41,785; `AV` 9,798; `CH` 5,565; `BOUL` 5,347; `ROUTE` 1,771; `RANG` 1,627; `PLACE` 840;
  `MONTÉE` 452; `PROM` 305; `CROIS` 164; `TSSE` 153; `CAR` 132; `IMP` 129; `CÔTE` 98; `ALLÉE` 81.

| French | Abbreviations | English |
|---|---|---|
| rue | r. | street |
| avenue | av., ave | avenue |
| boulevard | boul., bd, blvd | boulevard |
| chemin | ch. | road |
| route | rte | highway, route |
| rang | rg | range road (rural) |
| montée | mtée | (rural road up a slope) |
| place | pl. | place |
| promenade | prom. | drive |
| croissant | crois. | crescent |
| terrasse | tsse | terrace |
| carré | car. | square |
| impasse | imp. | dead end, court |
| côte | — | hill |
| allée | — | lane |
| ruelle | rle | alley |
| autoroute | aut. | motorway |
| cercle, cours, sentier, quai, parc | — , — , sent., — , — | circle, court, trail, quay, park |

  English abbreviations as Canada Post writes them (from the NAR): `ST, AVE, RD, DR, BLVD, CRES,
  CRT, LANE, WAY, PL, HWY, RTE, CIR, TERR, TRAIL, LINE, CONC` (Ontario's rural "Concession" and
  "Line" roads, "Sideroad", and the Prairies' "Range Road 123" / "Township Road 456"). Saints are
  hyphenated in Quebec ("Saint-Denis", "Sainte-Foy"); people also type "St-Denis" and "Ste-Foy":
  the search must fold `St-`/`Ste-`/`Saint-`/`Sainte-`, and must not read Quebec's "St" as "Street".
  Country names to strip from the end of a query: "Canada", "CA", and the province's name and
  code in both languages ("Québec", "Quebec", "QC", "Ontario", "ON", "Colombie-Britannique", "BC").

## 7. Bounding box and sanity places

- **Country:** `[-141.0, 41.68, -52.62, 83.11]` (Yukon-Alaska border to Cape Spear; Pelee Island
  to Ellesmere Island). Not a region box: use per-province areas. The populated band is roughly
  `[-128.5, 41.68, -52.62, 55.0]`.
- **Rough province boxes** (from memory, for sizing only; draw real areas): Ontario
  `[-95.16, 41.68, -74.32, 56.86]` (populated south: `[-84.0, 41.68, -74.32, 47.0]`); Quebec
  `[-79.76, 44.99, -57.10, 62.59]` (populated: `[-79.6, 44.99, -64.0, 49.5]`); British Columbia
  `[-139.06, 48.30, -114.03, 60.00]`; Alberta `[-120.00, 49.00, -110.00, 60.00]`.
- **Five places:**
  1. Toronto, ON: city hall about 43.6534, -79.3841 (a city; `admin_level` 6 in OSM).
  2. Montréal, QC: about 45.5019, -73.5674 (French names, boroughs at level 10).
  3. University of British Columbia, Vancouver: about 49.2606, -123.2460; postcode `V6T 1Z4`
     (GeoNames: 49.2611, -123.2502).
  4. Lunenburg, NS: a small town, about 44.3770, -64.3183; rural postcode `B0J 2C0`
     (GeoNames: 44.3764, -64.3099).
  5. Postcode `M5V 3L9` (the CN Tower's, Toronto): GeoNames 43.642, -79.386. And `K1A 0A6`
     (Parliament, Ottawa: 45.4238, -75.6974) for the Ottawa-Gatineau border case.
  (City coordinates are from memory; the postcode points were read from GeoNames today.)

## What I could not find or verify

- A published small-area index free of protected characteristics: none exists (the CIMD's four
  dimensions each include one).
- A scriptable source for the complete 2021 DA cartographic boundary file (`www12` challenged;
  ArcGIS queries timing out). The CIMD geodatabase covers 96% of DAs.
- Whether StatCan's challenge also applies from hf2 or a Canadian IP.
- Any portal that takes a drawn polygon in a link; the REALTOR.ca hash format on the live site.
- Rentals from an unblocked national source other than Kijiji (Rentals.ca, Zumper, PadMapper,
  Zolo and REALTOR.ca all refused; Centris covers Quebec and looked reachable).
- Redfin market slugs for provinces other than Ontario; each agency's GTFS licence text;
  national NAR row counts (estimated from file sizes, not counted).
