# France (`fr`): data sources for homearea.info

Researched 2026-12-08. Scope: metropolitan France including Corsica. Every URL below was fetched
in this session with curl unless marked **unverified**. "Looked inside" means the file was
downloaded and its columns/rows read. Scratch files: `docs/research/2026-12-08-countries/fr/`.

Overall difficulty: **medium**. Addresses, boundaries, GTFS discovery and a homes source are all
good. The two pieces of real work are (a) there is no official multi-domain deprivation index, so
the index is ours, made from INSEE tables, and (b) there is no national GTFS: about 500 feeds have
to be gathered from the national access point.

---

## 1. Neighbourhood measure

### What exists (summary)

| Candidate | Areas | Clean? | Verdict |
|---|---|---|---|
| INSEE Filosofi 2021, 200 m grid | 2,298,582 inhabited cells, all of metro France | income fields yes | **Recommended income source** (aggregate cells to IRIS) |
| INSEE census 2022, IRIS bases (activity, diplomas) | 48,569 metro IRIS (every commune) | totals yes | **Recommended employment + education source** |
| INSEE Filosofi 2021 at IRIS | 16,026 IRIS in file, 14,490 with a median | yes | Good, but covers only communes of 5,000+; needs commune fallback |
| INSEE Filosofi 2021 at commune | 34,909 communes, 31,304 with a median | yes | The fallback for communes with no IRIS |
| FDep20 (Cnam / Santé publique France) | 34,910 communes | **yes (4 clean ingredients)** | Published index, but commune level only, one score |
| F-EDI 2021 (MapInMed) | 48,577 IRIS | **no** | Published IRIS index, but 4 of 10 ingredients are protected characteristics and it is one score |
| SSMSI recorded crime | 34,920 communes x 15 indicators | yes | Optional crime domain, commune level, heavily suppressed |

There is **no official French deprivation index with domains** (nothing like the English IMD).
The two published indices are academic/health ones with a single score each.

The unit: **IRIS** (INSEE's "Ilots Regroupés pour l'Information Statistique"). Communes of 10,000+
and most of 5,000-10,000 are cut into IRIS of about 2,000 residents; every other commune is one
IRIS (code = commune code + `0000`). Metro France, geography 2024: 48,569 IRIS = 14,429 type H
(habitat) + 819 A (activity) + 321 D (diverse) + **33,000 type Z (a whole uncut commune)**, in
34,848 communes. Median 15-64 population per IRIS is about 500, because most are small rural
communes; cut urban IRIS are around 2,000 people in total.

### 1a. Filosofi 2021, 200 m grid (recommended for income)

- Publisher: INSEE. Page: https://www.insee.fr/fr/statistiques/8735162 (published 12/02/2026).
- Download (CSV): https://www.insee.fr/fr/statistiques/fichier/8735162/Filosofi2021_carreaux_200m_csv.zip
  — 91.6 MB zip (page says 87 Mo), three CSVs inside: `carreaux_200m_met.csv` (467.7 MB,
  2,298,582 rows), `carreaux_200m_mart.csv`, `carreaux_200m_reun.csv`. Downloaded and read.
  Also `..._gpkg.zip` (294 Mo) and `..._shp.zip` (240 Mo) on the same page (listed, not downloaded).
  insee.fr downloads are slow (about 0.5-1 MB/s here).
- Year: incomes of 2021. **2021 is the last Filosofi vintage**: INSEE states the 2022 vintage will
  not be produced because source quality was insufficient (found via search of insee.fr; the
  statement is on INSEE's 2021 income pages).
- Columns (34): `idcar_200m, idcar_1km, idcar_nat, i_est_200, i_est_1km, lcog_geo, ind, men,
  men_pauv, men_1ind, men_5ind, men_prop, men_fmp, ind_snv, men_surf, men_coll, men_mais,
  log_av45, log_45_70, log_70_90, log_ap90, log_inc, log_soc, ind_0_3 … ind_80p, ind_inc`.
- What matters: `ind` (people), `men` (households), `men_pauv` (poor households, below 60% of
  the median), `ind_snv` (sum of winsorised standard of living, euros). So per area:
  **mean standard of living = sum(ind_snv)/sum(ind)** and **poverty share = sum(men_pauv)/sum(men)**.
  National check from the file: 62.59 M people, mean 25,123 euros, 15.0% poor households.
- No geometry needed from the CSV: the id carries the cell's lower-left corner in **EPSG:3035**
  (`CRS3035RES200mN2029400E4259000` = northing 2029400, easting 4259000, 200 m square).
  `lcog_geo` gives the commune code(s) (geography 1 Jan 2021).
- Suppression: cells with fewer than 11 fiscal households carry **imputed** values, flagged
  `i_est_200 = 1`. In the 2021 metro file 78.7% of cells are imputed but they hold only 19.7% of
  the people. Summing cells up to IRIS smooths this out; values are raw counts (not
  deciles/ranks): we rank them ourselves.
- Direction: higher `ind_snv/ind` = better off; higher `men_pauv/men` = more deprived.
- Licence: Licence Ouverte / Open Licence 2.0 (Etalab), credit "Source : Insee" with the date
  (INSEE's legal page https://www.insee.fr/fr/information/2008466, read).
- **Protected fields to leave out:** the age bands (`ind_0_3` … `ind_80p`), `men_fmp`
  (single-parent households), `men_1ind`, `men_5ind` (household size / family status). Clean:
  `ind, men, men_pauv, ind_snv` (and the housing fields `men_prop, log_soc, men_surf` if wanted).
- The 2019 vintage (https://www.insee.fr/fr/statistiques/7655475, the lead given) has the same
  columns; I read it too (2,287,884 metro cells, 78.9% imputed holding 19.8% of people). Use 2021.

### 1b. Census 2022 IRIS bases (recommended for employment and education)

- Publisher: INSEE, "Recensement de la population – Base infracommunale (Iris)", published 16/10/2025,
  geography 1 Jan 2024. The files hold every IRIS **and** one row per uncut commune, so all of
  France is covered: 49,276 rows, 48,569 in metro France, exactly matching the 2024 IRIS boundaries.
- Activity: page https://www.insee.fr/fr/statistiques/8647006 ;
  https://www.insee.fr/fr/statistiques/fichier/8647006/base-ic-activite-residents-2022_csv.zip
  (35.9 MB zip, CSV 79.9 MB, `;` separated, 119 columns). Looked inside.
  Columns: `IRIS, COM, TYP_IRIS, LAB_IRIS, P22_POP1564, P22_ACT1564, P22_CHOM1564, …`.
  **Unemployment rate = P22_CHOM1564 / P22_ACT1564** (higher = more deprived).
- Diplomas: page https://www.insee.fr/fr/statistiques/8647010 ;
  https://www.insee.fr/fr/statistiques/fichier/8647010/base-ic-diplomes-formation-2022_csv.zip
  (13.1 MB zip, CSV 27.6 MB, 42 columns). Looked inside.
  Columns: `P22_NSCOL15P` (people 15+ out of education), `P22_NSCOL15P_DIPLMIN` (no diploma),
  `_BEPC, _CAPBEP, _BAC, _SUP2, _SUP34, _SUP5`.
  **Low education = (DIPLMIN + BEPC) / NSCOL15P**, or share with at least the bac (as FDep uses).
- Counts, not ranks. Small IRIS values are estimates (census sampling): INSEE advises caution under
  about 200 people. `LAB_IRIS` is a quality label.
- Protected: the files also break everything down by sex (`P22_H…`, `P22_F…`) and age band
  (`1524`, `2554`, `5564`): use the totals only. The other IRIS bases (population: nationality,
  immigrants; couples-families-households) are not needed and should be left out.
- Licence: Licence Ouverte 2.0, as above.
- A 2023 census edition exists (published 15/10/2026, geography 2025,
  https://www.insee.fr/fr/statistiques/9040873) but only in INSEE's new "harmonised" long format
  with csv/parquet; the 2022 files are the last in the simple wide format. Not downloaded.

### 1c. Filosofi 2021 at IRIS and commune (alternative for income)

- IRIS page https://www.insee.fr/fr/statistiques/8229323 (31/07/2024). Files:
  https://www.insee.fr/fr/statistiques/fichier/8229323/BASE_TD_FILO_IRIS_2021_DISP_CSV.zip (0.9 MB;
  disposable income) and `..._DEC_CSV.zip` (0.86 MB; declared income). Looked inside.
- 16,026 rows, key `IRIS` (9 characters). Covers **only IRIS of communes of 5,000+** (10,000+ up to
  2019), in 1,887 communes. Geography 1 Jan 2022.
- DISP columns: `DISP_TP6021` (poverty rate), `DISP_Q121, DISP_MED21` (median disposable income per
  consumption unit), `DISP_Q321, DISP_D121…DISP_D921` (deciles in euros), `DISP_RD21, DISP_S80S2021,
  DISP_GI21` (Gini), `DISP_PACT21, DISP_PTSA21, DISP_PCHO21` (share of unemployment benefits),
  `DISP_PPEN21, DISP_PPSOC21, DISP_PPMINI21` (minimum social benefits), `DISP_PPLOGT21`, …
  Decimal comma. All ingredients are income: clean (skip `DISP_PPFAM21`, family benefits, as a
  family-status proxy).
- Suppression: 14,490 rows have a median; 1,536 are `so`/`ns`/`nd` (too small or not available).
- Commune file: page https://www.insee.fr/fr/statistiques/7756729 ;
  https://www.insee.fr/fr/statistiques/fichier/7756729/base-cc-filosofi-2021-geo2024_csv.zip (1.2 MB,
  also a `geo2025` version). `cc_filosofi_2021_COM.csv`: 34,909 communes, `CODGEO, NBMENFISC21,
  NBPERSMENFISC21, MED21, PIMP21, TP6021, …, D121, D921, RD21`. `MED21` present for 31,304
  communes; **`TP6021` (poverty rate) for only 4,397** (suppressed in small communes). It also has
  poverty by age band (`TP60AGE*`): leave out.
- Coverage if used instead of the grid (computed against the 48,569 metro IRIS): 14,098 IRIS get
  their own median (58.4% of the 15-64 population), 30,866 take the commune's (41.3%; of these,
  1,471 are cut IRIS whose own value is suppressed), **3,605 tiny communes get nothing (0.4%)**.
  And no poverty rate outside big communes. This is why the grid is the better income source:
  one method everywhere, poverty included, no holes.

### 1d. FDep20 (published index, commune only)

- Publisher: Cnam update of Inserm CépiDc's FDep, hosted by Santé publique France on Odissé.
  Page https://odisse.santepubliquefrance.fr/explore/dataset/indice-de-defavorisation-sociale-fdep-par-commune/
- Download: https://odisse.santepubliquefrance.fr/api/explore/v2.1/catalog/datasets/indice-de-defavorisation-sociale-fdep-par-commune/exports/csv
  (2.56 MB, `;` separated, 34,910 rows). Looked inside.
- Columns: `codgeo` (commune, geography 2023), `p20_pop`, `fdep20` (score), `fdep20_quint`,
  `fdep20_quint_pop` (population-weighted quintile), `libgeo, reglib, dep, reg`.
- Higher score = **more deprived**. Score plus quintiles (no deciles, no domains).
- Ingredients (2020 data), all clean: median declared income per consumption unit, share with at
  least the bac among 15+ out of education, share of manual workers in the active 15-64, unemployment
  rate 15-64. First principal component, population weighted.
- Licence: **none stated** in the dataset's metadata (the API's `license` field is empty).
- **FDep at IRIS level: not found as a national open file.** Search results point at an Odissé
  dataset `indice-de-defavorisation-sociale-fdep-par-iris`, but its page redirects (301) to an
  assets path and the API answers 404 "dataset does not exist"; the Odissé catalogue search returns
  only the commune file. data.gouv.fr has an IRIS FDep for Seine-Saint-Denis only.
- Use: a sanity check for our own index (rank correlation at commune level), not the index itself.

### 1e. F-EDI 2021 (published index at IRIS, not clean)

- Publisher: MapInMed / Anticipe (Inserm U1086, Caen), on Odissé.
  https://odisse.santepubliquefrance.fr/api/explore/v2.1/catalog/datasets/french-european-deprivation-index-f-edi-2021-par-iris/exports/csv
  (5.6 MB, 48,577 rows, no blanks). Looked inside. Commune version also listed (34,848 rows).
- Columns: `iris` (geography 2023), `typ_iris`, `edi` (score), `quintile` (text: "entre 1 à 20%" …),
  `millesime_edi`, `commune`, `commune_code`, …. Positive / higher = more deprived; Q5 = most.
- Licence: Licence Ouverte 2.0.
- Ingredients (10): households without a car, overcrowded households, non-owners, unemployed,
  not managers/intermediate professions, below higher education — and **four protected ones:
  households of 6+ people, single-parent households (family status), foreign nationality
  (immigration/national origin), unmarried people (marital/family status)**.
  It is published as one score, so the protected parts cannot be removed. **Do not use.**

### 1f. Crime (optional domain, commune level)

- Publisher: SSMSI (Interior Ministry statistics service), "Bases statistiques communale,
  départementale et régionale de la délinquance enregistrée par la police et la gendarmerie".
  https://www.data.gouv.fr/datasets/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales
- File (July 2026 edition, years 2016-2025, geography 2026):
  https://static.data.gouv.fr/resources/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales/20260709-115942/donnee-data.gouv-2025-geographie2026-produit-le2026-06-25.csv.gz
  (39.9 MB gz; a 16.1 MB parquet too). Looked inside. The URL changes with each edition: resolve
  it through the data.gouv.fr API (`/api/1/datasets/<slug>/`).
- 5,238,000 rows = 34,920 communes x 15 indicators x 10 years. Columns: `CODGEO_2026, annee,
  indicateur, unite_de_compte, nombre, taux_pour_mille, est_diffuse, insee_pop, insee_pop_millesime,
  insee_log, insee_log_millesime, complement_info_nombre, complement_info_taux`.
- Indicators: domestic violence, other violence, sexual violence, armed robbery, violent robbery,
  theft from persons, **burglary of homes**, vehicle theft, theft from vehicles, theft of vehicle
  accessories, **criminal damage**, drug use (two), drug trafficking, fraud.
- Suppression: `est_diffuse = ndiff` where counts are small (2025: burglary published for 10,670
  of 34,920 communes, damage for 11,195); for those, `complement_info_*` gives an average for
  similar unpublished communes. Counted by place of offence. Higher = worse.
- Licence: Licence Ouverte 2.0. No protected characteristics.
- Limits: commune level only (Paris/Lyon/Marseille: check whether arrondissements are separate;
  not checked), so within a city every IRIS would share one value. Recorded crime, not victimisation.

### Recommended index

Our own, three clean domains per IRIS, ranked into tenths as for the US regions:
1. **Income** from the 2021 grid summed into IRIS (mean standard of living, poverty share);
2. **Employment**: unemployment rate from the 2022 census IRIS base;
3. **Education**: share with no diploma (or below the bac) from the 2022 census IRIS base;
4. optionally **crime** at commune level (burglary + damage per 1,000), flagged as coarser.

Vintage note: grid = geography 2021 by commune code but placed by coordinates (so vintage does not
matter); census 2022 = IRIS geography 2024, which matches the 2024 boundaries below exactly.

### Boundaries: Contours… IRIS (IGN + INSEE)

- Catalogue (Atom feed, 53 entries): https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS
- **Edition 2024, metro France, GeoPackage** (matches census 2022):
  https://data.geopf.fr/telechargement/download/CONTOURS-IRIS/CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2024-01-01/CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2024-01-01.7z
  — 42.3 MB `.7z` (needs 7z; `tar -xf` on macOS also opened it), `contours-iris.gpkg` 167 MB inside.
  Downloaded and read with ogrinfo.
- Layer `contours_iris`, MultiPolygon, **48,569 features**, CRS **RGF93 / Lambert-93 (EPSG:2154)**.
  Fields: `cleabs, code_insee` (commune), `nom_commune, iris` (4 digits), **`code_iris`** (9
  characters, joins to INSEE's `IRIS`), `nom_iris, type_iris` (H/A/D/Z).
- Other editions verified in the feed: 2025 and 2026 GPKG for FXX (2026: 42.3 MB), 2026 whole
  France in WGS84 as GPKG (88.3 MB), FlatGeobuf and GeoParquet; 2023 SHP (34.2 MB, matches F-EDI);
  2022 SHP (43.2 MB, matches Filosofi IRIS 2021); back to 2009.
- A larger-scale product `CONTOURS-IRIS-PE` also exists (listed, not examined).
- Licence: Licence Ouverte 2.0 (data.gouv.fr record `lov2`,
  https://www.data.gouv.fr/datasets/contours-iris-r-2). Credit IGN and INSEE.

---

## 2. Addresses: Base Adresse Nationale (BAN)

- Publisher: DINUM / IGN / ANCT, built from the communes' own address files.
  https://www.data.gouv.fr/datasets/base-adresse-nationale
- **National CSV: https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-france.csv.gz**
  — HEAD 200, **948.6 MB gz**, regenerated daily (Last-Modified 08 Dec 2026). Not downloaded (too
  big for the scratch limit).
- Per-département files in the same folder, e.g. `adresses-2A.csv.gz` (2.1 MB, 57,594 rows):
  downloaded and read, columns as follows.
- Format: CSV, `;` separated, UTF-8. Columns (23): `id; id_fantoir; numero; rep; nom_voie;
  code_postal; code_insee; nom_commune; code_insee_ancienne_commune; nom_ancienne_commune; x; y;
  lon; lat; type_position; alias; nom_ld; libelle_acheminement; nom_afnor; source_position;
  source_nom_voie; certification_commune; cad_parcelles`.
  `numero` + `rep` (bis/ter…) is the house number; `x,y` are in the local legal projection
  (Lambert-93, EPSG:2154, in metro France); `lon,lat` are WGS84. Street names keep their own
  language (Corsican in the sample).
- Rows: **26,130,034 addresses** in all of France incl. overseas, 19.7 M certified by their
  commune, all 35,011 communes covered (https://plateforme.adresse.data.gouv.fr/ban/stats, fetched).
  The overseas départements (97x) need filtering out by bounding box or code.
- Licence: **Licence Ouverte / Etalab 2.0** (data.gouv.fr record and description).
- So OSM addresses are not needed. A national register this complete is as good as the Dutch BAG.

## 3. Postcodes

- Format: **5 digits** (`75011`); the first two are the département (20xxx for Corsica, 2A/2B in
  INSEE codes). One postcode can span several communes and one commune can have several.
  CEDEX codes are business delivery codes, not places.
- **Recommended: derive from BAN** (`code_postal` with `lon, lat`): the middle of each postcode's
  addresses, as done for the Netherlands (`build_nl_postcodes`). Same licence as BAN.
- La Poste "Base officielle des codes postaux" (Hexasmal):
  https://data.laposte.fr/data-fair/api/v1/datasets/laposte-hexasmal/raw (1.56 MB CSV, Latin-1,
  `;`). Downloaded: 39,192 rows, columns `Code_commune_INSEE; Nom_de_la_commune; Code_postal;
  Libellé_d_acheminement; Ligne_5`. 6,328 distinct postcodes (6,051 outside 97/98).
  **No coordinates**: it is a postcode-to-commune table (useful for names, not points).
  Licence on data.gouv.fr: Licence Ouverte 2.0
  (https://www.data.gouv.fr/datasets/base-officielle-des-codes-postaux).
- GeoNames: https://download.geonames.org/export/zip/FR.zip (648 kB) → `FR.txt`, 51,611 rows,
  full 5-digit codes, 20,418 distinct, but 14,332 rows are CEDEX and coordinates are commune
  centroids at low accuracy. Last resort only; not needed.

## 4. Public transport (GTFS)

- **No national aggregated GTFS exists.** The national access point is transport.data.gouv.fr;
  its API https://transport.data.gouv.fr/api/datasets (2.6 MB JSON, no key) lists 820 datasets, of
  which 501 are public transit; **495 datasets carry a GTFS resource (568 GTFS files)**. Each
  resource has a stable redirect (`https://www.data.gouv.fr/api/1/datasets/r/<uuid>` or
  `https://transport.data.gouv.fr/resources/<id>/download`) and the dataset's licence
  (319 Licence Ouverte 2.0, 160 ODbL, 11 unspecified, 3 older Licence Ouverte, 2 "mobility licence").
  28 resource URLs embed an API key published in the URL itself (they work as given, no sign-up).
  Publishers: 401 local transport authorities, 67 regions, 33 companies.
- Mobility Database (`feeds_v2.csv`, 3.2 MB): 799 French GTFS feeds, **506 active**, none marked
  as needing authentication. It mostly mirrors transport.data.gouv.fr; use the French API as the source.
- National rail, **one feed for TGV, Intercités and TER** (SNCF, ODbL):
  https://eu.ftp.opendatasoft.com/sncf/plandata/Export_OpenData_SNCF_GTFS_NewTripId.zip — 200, 5.8 MB.
  (dataset https://transport.data.gouv.fr/datasets/horaires-sncf)
- Paris region, Île-de-France Mobilités (metro, RER, Transilien, bus, tram; "mobility licence",
  an ODbL-style licence): https://eu.ftp.opendatasoft.com/stif/GTFS/IDFM-gtfs.zip — 200, 161 MB.
  SNCF Transilien alone: https://eu.ftp.opendatasoft.com/sncf/gtfs/transilien-gtfs.zip — 200, 11.2 MB (ODbL).
- Regional aggregates (each bundles the region's urban and interurban networks; all HEAD 200):
  - Nouvelle-Aquitaine: https://www.pigma.org/public/opendata/nouvelle_aquitaine_mobilites/publication/naq-aggregated-gtfs.zip (76.9 MB, ODbL)
  - Grand Est: https://tsi.grandest2.cityway.fr/ftp/opendata/REGION_GRANDEST.gtfs.zip (94.3 MB, LO 2.0)
  - Pays de la Loire: https://mobi-iti-pdl.okina.fr/static/mobiiti_technique/gtfs_global.zip (54.9 MB, ODbL)
  - Bretagne: https://www.korrigo.bzh/ftp/OPENDATA/KORRIGOBRET.gtfs.zip (63.9 MB, ODbL)
  - Normandie: dated file on static.data.gouv.fr (48.8 MB, LO 2.0); stable form https://transport.data.gouv.fr/resources/81942/download
  - Centre-Val de Loire: https://fr.ftp.opendatasoft.com/centrevaldeloire/OKINAGTFS/GTFS_AGREGE/JVMALIN.zip (38.3 MB, ODbL)
  - Auvergne-Rhône-Alpes (Oùra): https://api.oura3.cityway.fr/dataflow/offre-tc/download?provider=OURA&dataFormat=GTFS&dataProfil=OPENDATA (200, size not given by HEAD, ODbL)
  - No aggregate seen for Occitanie, Provence-Alpes-Côte d'Azur (separate ZOU! feeds, 4.6-13.4 MB
    each on datasud.fr), Hauts-de-France, Bourgogne-Franche-Comté, Corsica (three small feeds):
    those come feed by feed from the API.
- Big cities checked: Lyon TCL https://gtech-transit-prod.apigee.net/v1/google/gtfs/odbl/lyon_tcl.zip?apikey=…
  (200, 44.3 MB, key is in the published URL; Grand Lyon's own URL answers **401**, needs an
  account); Lille ilévia https://media.ilevia.fr/opendata/gtfs.zip (200, 9.9 MB); Toulouse Tisséo
  (200); Marseille RTM and the Aix-Marseille networks via mecatran URLs with published keys (not
  fetched). One IDFM alternate (itoworld) answers 403: ignore it.
- Coaches: FlixBus/FlixTrain Europe https://gtfs.gis.flix.tech/gtfs_generic_eu.zip (200, 34.5 MB,
  ODbL); BlaBlaCar Bus, a Google Drive link (200, about 174 kB reported; ODbL):
  https://www.data.gouv.fr/api/1/datasets/r/fd54f81f-4389-4e73-be75-491133d011c3 .
  Also listed: Eurostar, Trenitalia France, Renfe AVE feeds (not fetched).
- Work implied: a fetcher that reads the API, takes every public-transit GTFS resource inside the
  box, and de-duplicates (regional aggregates overlap the cities' own feeds and SNCF's TER; IDFM
  overlaps Transilien). This is the main cost of the country.

## 5. Homes

### Rung 1, an official listings API: none found
No open listings API. (France's open property data, DVF, is sold prices, not listings; not examined.)

### Rung 2, scraping on demand: **Bien'ici works, with the polygon** (tested)

- Endpoint: `GET https://www.bienici.com/realEstateAds.json?filters=<URL-encoded JSON>`; no key, no
  cookie, plain curl with a Safari User-Agent. Two requests made, both 200.
- Filters used: `{"size":24,"from":0,"filterType":"rent"|"buy","propertyType":["house","flat"],
  "page":1,"sortBy":"relevance","sortOrder":"desc","onTheMarket":[true],"limit":"<encoded polyline>"}`.
- **`limit` is a Google encoded polyline (precision 5, latitude first) of the area's corners**, as
  the site's own bundle builds it (`getEncodedLimitForKarto` → `polyline.encode` of 4 `[lat,lng]`
  corners of the map view).
  - Test 1, a 4-corner box over Lyon Croix-Rousse, rent: `total: 65`, 26 ads returned, every
    position inside the box.
  - Test 2, a **6-point L-shaped polygon** over central Lyon, buy, `size: 100`: `total: 1893`,
    100 ads, all inside the L, **none in the cut-out corner** (a dense quarter of the box). So an
    arbitrary polygon is honoured, not just its bounding box. How many points it accepts is untested.
- Each ad has: `id, city, postalCode, price, surfaceArea, roomsQuantity, bedroomsQuantity,
  propertyType, adType, transactionType, title, description, photos, publicationDate,
  energyClassification, isFurnished, floor, hasElevator, …` and `blurInfo.position {lat, lon}` with
  `blurInfo.type` `exact` (62 of 100) or `disk` (38: position blurred to a disc).
- Paging: `from` / `size`; other filters in the bundle: `minPrice, maxPrice, minRooms, maxRooms,
  minArea, maxArea, minBedrooms, maxBedrooms, isFurnished, newProperty, …`.
- Terms: robots.txt (fetched) disallows `/recherche/*&*`, `/recherche/*,*`, `/*?mode=*`,
  `/annonces-*` for crawlers; it does not mention `realEstateAds.json`. The site's terms were not read.
- Bien'ici is a consortium of French estate agents: professional listings, rent and sale, national.
  It lacks private-seller ads (Leboncoin, PAP).

Other portals, one request each, **all refused; stopped there**:

| Portal | Result |
|---|---|
| SeLoger (`seloger.com/classified-search?...`) | 403, DataDome captcha |
| Leboncoin (`leboncoin.fr/recherche?category=10&lat=&lng=&radius=`) | 403, DataDome captcha |
| Logic-Immo (same group and search as SeLoger) | 403, DataDome captcha |
| PAP.fr | 403, Cloudflare "Just a moment" challenge |
| Figaro Immobilier | 403, Cloudflare block |
| Ouest-France Immo | 403, "site unavailable" page |
| ParuVendu | 200 on the home page only; search not examined |
| Jinka | an app that aggregates other sites; marketing site only, no web search |

Getting past DataDome/Cloudflare would need the owner's explicit yes and the service's proxy
transports; not attempted.

### Rung 3, a link that carries the drawn area: **Bien'ici, from its bundle, not browser-tested**

- The bundle's URL map has `limit: "limite"` and `camera: "camera"`, and a location type
  `zone-recherchee` ("searched zone on the map") whose geometry is the `limite` parameter. Template:
  `https://www.bienici.com/recherche/{location|achat}/zone-recherchee?limite={encoded polyline, lat first}&camera={zoom}_{lon}_{lat}`
  The site itself only ever writes 4 corners there (the visible map). The JSON endpoint accepted 6
  points, so a polygon in `limite` probably works on the site too, but that needs one check in a
  real browser (the page is a single-page app: curl returns the same 15 kB shell for any URL, 200).
- The site's own "draw an area" tool does **not** put the shape in the URL: it POSTs the polygon to
  `/saveDrawnZone` and the URL becomes `/recherche/location/dessin-<id>` (from the bundle; the POST
  was not tried, since it writes to their server).
- SeLoger, Leboncoin, PAP: whether they take a shape in a URL is **unverified** (blocked to curl).

### Rung 4, rough links

- Bien'ici box link: the template above with the box's 4 corners (this is exactly what the site writes).
- Leboncoin: `https://www.leboncoin.fr/recherche?category=10&lat={lat}&lng={lon}&radius={metres}`
  (category 10 = rentals, 9 = sales) — **unverified** (403 to curl); test in a browser before use.
- SeLoger / PAP: place-id based URLs; no lat/lon template verified.

## 6. OpenStreetMap specifics

- Extract: Geofabrik https://download.geofabrik.de/europe/france-latest.osm.pbf — **5.13 GB**
  (HEAD, after redirect, updated daily). openstreetmap.fr:
  https://download.openstreetmap.fr/extracts/europe/france-latest.osm.pbf — 5.90 GB (dated 23 Nov
  2026). Both cover metro France with Corsica. Regional extracts exist on both for development builds.
- Admin levels (OSM wiki, Tag:boundary=administrative, read via WebFetch): 2 country; 3 territorial
  areas (metropolitan France as one, each overseas territory); **4 régions; 6 départements**;
  5 the Rhône special case; 7 arrondissements; **8 communes** (`ref:INSEE` holds the INSEE code);
  9 arrondissements municipaux (Paris, Lyon, Marseille) and merged "communes déléguées"; 10 quartiers.
  Suggested `AdminAreas((3 or 2, 4, 6, 8), show_level=6)`: people disambiguate a place by its
  **département** ("Saint-Denis, Seine-Saint-Denis"; often written with the number, "Vienne (38)"),
  not by the région.
- Default speed limits, cars, km/h (OSM wiki "Default speed limits", France row, raw text read):
  **urban 50; rural single carriageway 80**; rural road with 2+ lanes each way 90; dual carriageway
  110; **motorway 130** (wet: 80 / 100 / 110); living street 20. Many départements have put some
  roads back to 90: signed, so tagged.
- `maxspeed` conventions: taginfo for France shows `source:maxspeed` = `FR:zone30` (103,663),
  `FR:urban` (65,901), `FR:rural` (26,506), `FR:motorway` (3,814). The wiki also lists `FR:30`,
  `FR:living`, `FR:walk`.
- Time zone: `Europe/Paris` (one zone for metro France and Corsica).
- Addresses: **number before the street**, then postcode before the town: `12 bis rue de la Paix,
  75002 Paris`. Suffixes `bis`, `ter`, `quater` (BAN column `rep`).
- Street-type words and usual abbreviations (from general knowledge, cross-checked against BAN's
  `nom_voie` / `nom_afnor` sample; not from one authoritative list): rue (r.), avenue (av.),
  boulevard (bd, boul.), chemin (ch., che.), allée (all.), impasse (imp.), place (pl.), quai (q.),
  cours (crs), route (rte), square (sq.), passage (pass.), voie, sentier (sent.), montée (mtée),
  rond-point (rd-pt), faubourg (fbg, fg), lotissement (lot.), résidence (rés.), hameau (ham.),
  lieu-dit (ld), cité, villa, esplanade (esp.), promenade (prom.), traverse (trav.), ruelle, venelle,
  chaussée (chée), parvis, mail, clos, côte, domaine (dom.), zone artisanale / industrielle (ZA / ZI).
  Also saint/sainte (st, ste), général (gal), maréchal (mal), docteur (dr), président (pdt).
  Search must fold accents and treat hyphens and apostrophes as spaces (`nom_afnor` is BAN's own
  upper-case, accent-free form: `VIALE DI L ALUETU`). Corsican, Breton, Basque, Alsatian and Occitan
  street words appear in BAN as written locally (viale, stretta, straed, karrika…).

## 7. Bounding box and sanity places

- Box [west, south, east, north]: **[-5.3, 41.3, 9.7, 51.2]** (mainland, Ouessant, Corsica; leaves
  out the overseas territories). The IRIS layer's Lambert-93 extent, x 99,041–1,242,424, y
  6,046,547–7,110,497, sits inside it. Default view: centre about [2.5, 46.6], zoom 5.3.
- Sanity places:
  1. Paris (city; arrondissements at admin level 9; IRIS `751…`).
  2. Lyon (city; where both Bien'ici tests ran, around 45.76, 4.84).
  3. Université de Strasbourg (university, central campus "Esplanade").
  4. Pézenas, Hérault (small town of about 8,000; check it reads "Pézenas, Hérault").
  5. Postcode `20167` (Alata / Ajaccio area, Corsica: seen in the BAN sample) and, for a mainland
     one, `33000` (Bordeaux).

---

## What could not be found or was not done

- An official multi-domain deprivation index: does not exist. FDep at IRIS: not openly downloadable nationally.
- A national GTFS: does not exist.
- The national BAN file was sized by HEAD, not downloaded; its columns were read from a département file.
- Bien'ici's `limite` URL with a polygon needs one look in a real browser; its terms of use were not read.
- SeLoger, Leboncoin, Logic-Immo, PAP: blocked at the first request; no URL templates verified.
- Whether SSMSI crime data separates the arrondissements of Paris, Lyon and Marseille: not checked.
- The 2023 census IRIS files (new long format) were not downloaded.
