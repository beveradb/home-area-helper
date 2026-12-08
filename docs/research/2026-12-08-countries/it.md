# Italy (`it`): data sources, researched 2026-12-08

Everything here was fetched in this session unless it says "unverified". Downloads were looked at
under `docs/research/2026-12-08-countries/it/` and the big ones deleted.

Overall: **medium to hard.** Addresses turned out better than expected (ANNCSU is now open, with
coordinates for three quarters of the country). The neighbourhood measure is the hard part: there is
no national small-area deprivation index and no small-area income, so it would be our own index
from two or three census counts. Every big property portal blocked a plain fetch except Subito.

## 1. Neighbourhood measure

### What exists

| Candidate | Level | Verdict |
|---|---|---|
| ISTAT census variables 2021 by census section | 503,909 populated sections, national | **The only national small-area data.** Ingredients for an own index: education and employment only |
| ISTAT IDISE (Indice di disagio socio-economico) 2023 | sub-communal areas of 161 communes | An official index with good domains, but only the larger communes, coarse areas, and each commune scaled to itself. Use to validate |
| MEF income from tax returns | commune (7,897); postcode for 41 cities (606 rows) | Clean income measure, too coarse nationally; useful inside the 41 cities |
| ISTAT IFC (fragilità comunale), IVSM (vulnerabilità sociale e materiale) | commune | Too coarse (search results only; not downloaded). IVSM is built from 2011 census data |
| Agenzia delle Entrate OMI zones | property-value zones | Prices, not deprivation; not checked |

### A. ISTAT census sections 2021 (recommended base)

- Page: `https://www.istat.it/notizia/basi-territoriali-e-variabili-censuarie/` (HTTP 200; updated 14 May 2026).
- **Variables:** `https://esploradati.istat.it/databrowser/DWL/PERMPOP/SUBCOM/Dati_regionali_2021.zip`
  (200; 254.5 MB zip; slow, about 1 MB/s). Holds 20 workbooks `R01_indicatori_2021_sezioni.xlsx` …
  `R20_…` (1.2 to 37.6 MB each, one sheet) and `TRACCIATO FILE REGIONALI.xlsx` (the record layout).
  Downloaded and read. **503,909 rows** in total (sections with residents; Lombardy 67,724,
  Piedmont 49,069, Sicily 41,526, Lazio 39,670, Valle d'Aosta 2,471).
- **130 columns.** Keys: `CODREG, REGIONE, CODPRO, PROVINCIA, CODCOM, COMUNE, PROCOM, SEZ21_ID,
  COM_ASC1, COM_ASC2, COM_ASC3`. Then counts (not rates, no suppression seen in the two regions read):
  - `P1` to `P3` population by sex; `P14` to `P82` five-year age bands by sex.
  - **Education** (people aged 9+, `P83`): `P86` no qualification, `P87` primary, `P88` lower
    secondary, `P89` upper secondary diploma, `P90` tertiary (and the same by sex, `P91` to `P100`).
  - **Employment:** `P101` employed aged 15 to 64 (`P102`, `P103` by sex). No unemployed or
    inactive counts.
  - `IT1` to `IT12` Italian citizens by age and employment; `ST1` to `ST33` foreign citizens by
    sex, age, EU / non-EU, employment. **Protected: leave out.**
  - `PF1`, `PF3` to `PF8` households by size (family status: leave out).
  - `A2` dwellings occupied by residents, `A3` empty or occupied only by non-residents, `A8` all
    dwellings, `E3` residential buildings.
- **Not published for 2021 at section level:** income, unemployment, tenure, housing condition,
  overcrowding, health, crime. The 2011 file
  (`https://www.istat.it/storage/cartografia/variabili-censuarie/dati-cpa_2011.zip`, 52.4 MB, HEAD 200,
  not opened) had the fuller set, but is 15 years old.
- **Clean ingredients for an own index:** share of adults with low education (`(P86+P87+P88)/P83`),
  share with a degree (`P90/P83`), employment rate (`P101` over the 15 to 64 bands, `P17` to `P26`).
  Age appears only as a denominator. `A3/A8` (empty dwellings) is ambiguous (holiday homes): leave out.
  That is a two-domain index (education, work), thinner than any other region's.
- **Size of the areas is a problem:** sections are tiny. In Liguria (13,205 sections, 1.51 M people)
  the median section has 52 people, a tenth have 2 or fewer, and 6,442 have under 50. Rates need
  sections merged to something like 500 to 1,500 people (within a commune, neighbours first), or
  smoothed. ISTAT's own sub-communal areas (below) exist for only 75 communes.
- **Licence:** CC BY 4.0 ("Licenza CC-by Creative Commons 4.0", in
  `https://www.istat.it/wp-content/uploads/2024/07/Descrizione-dei-dati-Basi-territoriali.pdf`, read).
- Higher = more people; an index built from it would be ours (rank within Italy, 10 = least deprived).

**Boundaries**
- Per region: `https://www.istat.it/storage/cartografia/basi_territoriali/2021/R01_21.zip` … `R20_21.zip`
  (HEAD 200; Valle d'Aosta 3.9 MB, Lombardy 61.9 MB). Downloaded `R02_21.zip`: shapefile
  `SHP/R02_21_WGS84.shp` plus tables (`TAB/SEZ_R02_21.csv`, UTF-16, and xlsx/ods).
- CRS **WGS 84 / UTM zone 32N (EPSG:32632)** for the whole country. Attributes UTF-8.
- Columns: `COD_REG, COD_UTS, PRO_COM, SEZ21, SEZ21_ID, COD_TIPO_S, TIPO_LOC, LOC21_ID, COD_ZIC,
  COD_ISAM, COD_ACQUE, COD_ISOLE, COD_MONT_D, COD_AREA_S, COM_ASC1, COM_ASC2, COM_ASC3, POP21, FAM21,
  ABI21, EDI21, SHAPE_Leng, SHAPE_Area`. **Join on `SEZ21_ID`** (e.g. `70010000001`).
- Valle d'Aosta has 4,485 polygons against 2,471 rows of variables: unpopulated sections have no row.
- Sub-communal areas: `https://www.istat.it/wp-content/uploads/2025/04/ASC_21.zip` (9.4 MB, read):
  three levels, 650 areas in 75 communes at level 1, 543 in 11 at level 2, 468 in 5 at level 3
  (columns `PRO_COM, COM_ASC1, COD_ASC1, DEN_ASC1, TIPO_ASC1, POP21 …`). Too few communes to be the geography.
- National point file of sections: `…/2021/SezioniPuntuali_21.zip` (216.5 MB, HEAD only).

### B. IDISE 2023 (validation, and a possible city layer)

- Page: `https://www.istat.it/comunicato-stampa/dati-disagio-socio-economico-livello-sub-comunale-idise/` (200).
- Files: `https://www.istat.it/wp-content/uploads/2026/10/R01_Piemonte_IDISE_2023.zip` … `R20_Sardegna_IDISE_2023.zip`
  (Lazio downloaded: 26.5 MB; a folder per commune with `<procom>_<name>.xlsx`, a record layout and an HTML map).
  2021 edition: 25 communes, e.g. `…/2025/12/Roma_IDISE_2021.zip`.
- Coverage: **161 communes** (provincial capitals and communes of 50,000+). Not national.
- Sheets `ASC_2023` (Rome: 171 rows, one per sub-communal area, about 17,000 people each), `ADU_2023`
  (clusters of high-disadvantage sections) and `ADU_SEZ` (section to cluster, Rome 755 rows).
- Columns: `PRO_COM, COMUNE, COD_ASC, ASC, DIS1 … DIS9, IDISE, POP_TOT, POP_FAM, FAM, SUP, CON1 … CON15`.
- Nine ingredients: `DIS1` people 70+ living alone without owning their home (**age: protected**),
  `DIS2` households with nobody in work or on a work pension, `DIS3` low equivalent income, `DIS4`
  employment rate 25 to 64, `DIS5` low work intensity, `DIS6` unstable employment, `DIS7` low
  education 25 to 64, `DIS8` young people not in work or study (age-defined), `DIS9` school drop-out
  or repeated year. `CON4`, `CON5`, `CON11` (foreign population) and the age and household `CON`
  columns are context, not in the index.
- Score, composite (Adjusted Mazziotta-Pareto), **commune mean = 100, higher = more disadvantaged,
  comparable only within one commune and year** (ISTAT's own words). So it cannot rank Milan against
  Naples, and the composite includes `DIS1`. Section-level values are not published (only the list
  of sections in each cluster).
- Licence: ISTAT, CC BY 4.0 (site-wide; not restated on the page).

### C. MEF income (Dipartimento delle Finanze)

- Index page: `https://www1.finanze.gov.it/finanze/analisi_stat/public/index.php?opendata=yes` (200).
- By commune: `https://www1.finanze.gov.it/finanze/analisi_stat/public/v_4_0_0/contenuti/Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_2024.zip`
  (1.0 MB; CSV 2.3 MB, `;`, Latin-1, **7,897 communes**, tax year 2024; years 2000 to 2024).
- By postcode: `…/Redditi_e_principali_variabili_IRPEF_su_base_subcomunale_CSV_2024.zip` (90 kB;
  **606 rows, 41 communes**: Rome 72 CAPs, Genoa 43, Palermo 43, Milan 38, Turin 33, Venice 28, Naples 25;
  years 2011, 2015, 2019 to 2024).
- Columns: `Anno di imposta; CAP; Codice catastale; Codice Istat Comune; Denominazione Comune; Sigla
  Provincia; Regione; Numero contribuenti; … Reddito complessivo - Frequenza; Reddito complessivo -
  Ammontare in euro;` then bands `Reddito complessivo da 0 a 10000 euro - Frequenza` … `oltre 120000`.
  Mean income = amount / frequency; a low-income share from the bands. Small counts are blanked.
- No CAP boundaries are published (Poste Italiane's are not open); a CAP in a big city holds
  20,000 to 40,000 people. Licence not found on the page (unverified; MEF open data is usually CC BY).

### What to build
An own index per merged group of census sections from education and employment, validated against
IDISE inside the 161 communes and against MEF income by commune and by CAP. Decide with the owner
whether two domains are enough to call it a neighbourhood measure, or whether Italy ships with
income by commune (and CAP in 41 cities) shown beside it.

## 2. Addresses

**ANNCSU (Archivio Nazionale dei Numeri Civici delle Strade Urbane) is open**, monthly, since the
December 2024 specifications. Agenzia delle Entrate and ISTAT.
- Pages: `https://www.anncsu.gov.it/it/consultazione-dellarchivio/open-data/` and
  `…/open-data/Accedi-ai-servizi-di-dowload-massivo-in-Open-data/` (both 200).
- National addresses: `https://anncsu.open.agenziaentrate.gov.it/age-inspire/opendata/anncsu/getds.php?INDIR_ITA`
  (**336.7 MB zip, one CSV of 2.2 GB**, `INDIR_ITA_20261201.csv`). HEAD returns 403: use GET.
  Per region: `…getds.php?INDIR_LOMB`, `INDIR_LAZI`, `INDIR_CAMP`, `INDIR_VALL` … (20 files).
  Street lists: `…getds.php?STRAD_ITA` and per region.
- Format: `;` separated, UTF-8, **decimal comma** in coordinates. Columns: `CODICE_COMUNE;
  CODICE_ISTAT; PROGRESSIVO_NAZIONALE; CODICE_COMUNALE; ODONIMO; LOCALITA'; DIZIONE_LINGUA1;
  DIZIONE_LINGUA2; PROGRESSIVO_ACCESSO; CODICE_COMUNALE_ACCESSO; CIVICO; ESPONENTE; SPECIFICITA;
  METRICO; PROGRESSIVO_SNC; COORD_X_COMUNE; COORD_Y_COMUNE; QUOTA; METODO`. Field notes:
  `https://www.anncsu.gov.it/.allegati/metadata_indirizzario.json`.
  `ODONIMO` is the full street ("ARCO DEGLI ACETARI"), `CIVICO` the number, `ESPONENTE` the letter,
  `SPECIFICITA` e.g. ROSSO/NERO (Florence and Genoa's red numbers), `DIZIONE_LINGUA1/2` the second
  language (French in Aosta, German in Bolzano). X = longitude, Y = latitude, degrees, national
  geodetic system (ETRS89-based RDN2008, as good as WGS84 here). `METODO` 1 to 5 = how the commune
  located it (1 field survey under 5 m …).
- **Counts (whole national file read):** 27,427,853 rows; **20,742,931 with coordinates (75.6%)**;
  815,463 without a standard number (`PROGRESSIVO_SNC`); 7,891 communes, of which **5,511 have any
  coordinates**. By region: Lazio 86.9%, Campania 72.7%, Lombardy 66.0%, Valle d'Aosta 20.5%.
  Rome 516,530 of 516,536, Milan 66,461 of 66,463, Naples 126,715 of 126,716.
- **No postcode (CAP) and no commune name** in the file: join `CODICE_ISTAT` to ISTAT's commune list.
- Licence: **CC BY 4.0** (dati.gov.it entry "Stradari ed indirizzari regionali e nazionali da ANNCSU",
  read through its API; the ANNCSU site itself states no licence).
- Rows without coordinates still give a street's house-number range for its commune.

**OSM:** 4,679,436 `addr:housenumber` objects in Italy (taginfo.geofabrik.de, today), about 17% of
ANNCSU's 27.4 M. `addr:postcode` on 2.74 M.

Answer key: hold out communes from ANNCSU (it would be in the index), or use it only as the key
and index OSM. Some communes and regions publish their own civic numbers (not checked).

## 3. Postcodes

- CAP: five digits, written before the town: "Via Roma 12, 20121 Milano MI". Big cities have many
  CAPs; most communes have one.
- **GeoNames** `https://download.geonames.org/export/zip/IT.zip` (257 kB): 18,415 rows, **4,736
  distinct CAPs**, full five digits, one row per place name with that place's point (accuracy 4).
  Rome and Milan rows sit at the city centre, so city CAPs need better points. CC BY 4.0.
- Eurostat GISCO postal code points 2020, `https://gisco-services.ec.europa.eu/tercet/Various/PCODE_2020_PT_SH.zip`
  (50 MB, all of Europe, read): **4,463 Italian CAPs**. CC BY-SA 4.0. A 2024 edition is described on
  the GISCO page but its URL was not found.
- Poste Italiane's CAP data is not open. No CAP polygons.
- Better city points: average the coordinates of OSM `addr:postcode` (2.74 M tagged) per CAP.

## 4. Public transport (GTFS)

No national feed. The national access point is behind a login: `https://www.cciss.it/nap/`
redirects to an SSO login page; `nap.mit.gov.it` and `dati.mit.gov.it` returned 503 today.

- **Mobility Database** (`https://files.mobilitydatabase.org/feeds_v2.csv`): 174 Italian GTFS
  rows, **106 active**, none needing a key. 56 are Tuscany's (one per Autolinee Toscane network, on
  dati.toscana.it), Sardinia 7, Apulia 7, Veneto 6, Emilia-Romagna 6, Lombardy 4, Lazio 4. Sicily has 1.
- **BusOne proxy** `https://proxy.busone.app/` (a third party's catalogue, 36 feeds as
  `https://proxy.busone.app/<slug>/gtfs.zip`): `trenitalia, italo, flixbus, arriva, cotral, toscana,
  gtt, anm, tper, sta, trentino, TPLFVG, actv-aut, actv-nav, amtab, amts, aosta, asf, atv,
  autoguidovie, biv, brescia, calabria, contram, ctm, dolomitibus, foggia, giachino, grandabus,
  messina, miccolis, seta-mo, seta-pc, seta-re, start, tep`. Terms (page and response headers read):
  free for personal and non-profit use, redistribution and derivatives allowed, credit "BusOne
  (https://busone.app) e fonte originale"; Italo, Arriva and FlixBus free for any use. **Its headers
  warn that requests will soon need `X-BusOne-Client` and `X-BusOne-Use` (personal|nonprofit|commercial)
  headers**: not a key, but an identification step. It ignores Range requests.
- Verified today (all 200/206, no key):

| Feed | URL | Size |
|---|---|---|
| **Trenitalia, national** (built from the NAP's NeTEx) | `https://proxy.busone.app/trenitalia/gtfs.zip` | 25.5 MB; 5,413 stops, 3,239 routes (REG, RV, FR, IC, ICN, EC, FB, FA, buses), 17,613 trips, valid 2026-10-17 to 2027-12-11 |
| Trenitalia (a volunteer's build) | `https://raw.githubusercontent.com/deryclem/trenitalia-gtfs/refs/heads/main/gtfs-trenitalia.zip` | 7.0 MB |
| Italo | `https://proxy.busone.app/italo/gtfs.zip` | 20.5 MB |
| Trenord (Lombardy rail) | `https://www.dati.lombardia.it/download/3z4k-mxz9/application%2Fzip` | 1.7 MB |
| ATM Milano | `https://dati.comune.milano.it/gtfs.zip` | 27.5 MB |
| Roma (ATAC and others) | `https://romamobilita.it/sites/default/files/rome_static_gtfs.zip` | 57.2 MB |
| Cotral (Lazio buses) | `https://proxy.busone.app/cotral/gtfs.zip` | 31.2 MB |
| GTT Torino | `https://www.gtt.to.it/open_data/gtt_gtfs.zip` | 17.9 MB |
| ANM Napoli | `https://www.anm.it/google/google-transit.zip` | 6.2 MB |
| EAV (Campania rail) | `https://www.wimob.it/cfile/download.php?file=google-transit.zip` | 200, size not given |
| AMT Genova | `http://opendatagoogletransit.comune.genova.it/downloads/google_transit.zip` | 8.4 MB |
| Autolinee Toscane, whole region | `https://proxy.busone.app/toscana/gtfs.zip` | 197 MB |
| ACTV Venezia (buses) | `http://actv.avmspa.it/sites/default/files/attachments/opendata/automobilistico/actv_aut.zip` | 27.8 MB |
| STA Alto Adige | `https://proxy.busone.app/sta/gtfs.zip` | 59.2 MB |
| Calabria (region) | `https://mobilita.regione.calabria.it/gtfs/otp_gtfs.zip` | 2.4 MB |
| TPER Bologna | the Mobility Database URL returned a 39 kB page, not a zip: use `https://proxy.busone.app/tper/gtfs.zip` (not fetched) | |
| FlixBus, Europe | `http://gtfs.gis.flix.tech/gtfs_generic_eu.zip` | 34.5 MB |

- Itabus: no feed found (not in the Mobility Database). Gaps to expect: Sicily (1 feed), most of the
  south's regional buses, Lombardy's buses outside Milan, Liguria outside Genoa.

## 5. Homes

1. **API:** none found that is open without approval (Immobiliare.it and Idealista have partner
   APIs: not checked further; Idealista's needs an application).
2. **Scraping on demand** (one plain `curl` each, Safari user agent, from this Mac, not hf2):
   - **Immobiliare.it** (the biggest): `GET /search-list/?vrt=…&idContratto=2&idCategoria=1` returned
     **403 with a DataDome captcha** (`geo.captcha-delivery.com`). Stopped. `robots.txt` disallows
     `/search-list`, `/search-map`, `/ricerca-mappa/`.
   - **Idealista.it:** 403 on `/affitto-case/milano-milano/` (its `robots.txt` 200). Stopped.
   - **Casa.it:** 403, DataDome ("Please enable JS and disable any ad blocker"). Stopped.
   - **Subito.it** (classifieds, many private landlords): **200**. `https://www.subito.it/annunci-lombardia/affitto/appartamenti/milano/milano/`
     returned 610 kB with `__NEXT_DATA__`: 2,504 rentals, 30 a page, and each item has
     `map: {address, latitude, longitude}` (street-level). Search is by region, province and town
     slugs; a radius search exists in its state (`radiusSearch`) but its URL form was not found.
     Its `robots.txt` says automatic access is forbidden without permission. The best rung-2 candidate:
     fetch the towns the area touches and filter to the polygon.
3. **Drawn area in a URL:**
   - **Immobiliare.it: `https://www.immobiliare.it/search-list/?idContratto=1&idCategoria=1&vrt=45.45,10.99;45.44,10.98;45.43,10.97`**:
     `vrt` = `lat,lng` pairs separated by `;` (`idContratto` 1 sale, 2 rent; `idCategoria` 1 homes,
     4 rooms). Source: a third-party scraper's documentation (apify.com/skebby/immobiliare-scraper),
     which gives that example and calls it the polygon search URL. **Not confirmed on the site**
     (captcha): maximum points, whether the ring must close, and whether the map view
     (`/search-map/`) takes the same parameter need one check by hand in a normal browser.
   - Idealista.it: `…/aree/affitto-case/?shape=<encoded polyline>` by analogy with its other
     countries: **unverified**.
   - Casa.it, Subito: none found.
4. **Rough links:** none verified (the three portals blocked, and Subito's radius URL is unknown).
   Town-slug links are certain to work: `https://www.immobiliare.it/affitto-case/<comune>/`,
   `https://www.subito.it/annunci-<regione>/affitto/appartamenti/<provincia>/<comune>/` (the Subito one fetched).

So: links with `vrt` on Immobiliare (after a hand check) for rung 3; Subito for rung 2; Immobiliare
through the listings service's transports only with the owner's yes (it is an active block).

## 6. OSM

- Geofabrik `https://download.geofabrik.de/europe/italy-latest.osm.pbf`: **2.26 GB** (redirects to
  `italy-261207.osm.pbf`). Five sub-extracts: `…/europe/italy/nord-ovest`, `nord-est`, `centro`, `sud`,
  `isole` `-latest.osm.pbf`. openstreetmap.fr: `https://download.openstreetmap.fr/extracts/europe/italy-latest.osm.pbf`, 2.58 GB.
  The extract includes San Marino and Vatican City.
- `admin_level` (OSM wiki `Template:Admin_level`, read): **4 regioni, 6 province** (and metropolitan
  cities), 7 comunità montane and unions of communes, **8 comuni**, 10 circoscrizioni or località.
  People write the province's two letters after the town ("Rho MI", "Sesto San Giovanni (MI)"):
  show level 6; pass `(4, 6, 8)`. Sardinia's and Sicily's level-6 bodies have been reorganised: check them.
- Speeds, km/h: urban 50, rural 90, `strada extraurbana principale` 110 (90 in rain), motorway 130
  (110 in rain) (wiki `Default_speed_limits`: 110 and 130 read there; 50 and 90 from its Italy rows as
  summarised, the raw cells were not all captured). `maxspeed` values: `IT:urban`, `IT:rural`,
  `IT:trunk`, `IT:motorway`. Many ZTL (limited-traffic zones) in centres: `access`/`motor_vehicle` restrictions matter for driving.
- Time zone: `Europe/Rome`.
- Addresses: **number after the street**, postcode before the town, province letters last:
  "Via Roma 12, 20121 Milano MI". Bilingual names in Alto Adige (German), Valle d'Aosta (French), parts of Friuli (Slovene).
- Street words (they come first): via, viale, vicolo, vico, piazza, piazzale, piazzetta, largo, corso,
  strada, stradone, contrada, salita, discesa, lungomare, lungotevere, lungarno, lungadige, calle
  and campo and fondamenta (Venice), borgo, rione, traversa, circonvallazione, galleria, passeggiata,
  rampa, vicoletto, località, frazione, strada statale / provinciale (SS, SP).
  Abbreviations: v., v.le, vic., p.za / p.zza / pza, p.le, l.go, c.so, str., c.da, loc., fraz., trav., circ.ne, lung.
  Saints: S., San, Sant', Santa, SS. Dates as names ("Via XX Settembre", "Via 4 Novembre").
  Country names to drop: Italia, Italy, IT.
- ANNCSU writes street names in capitals without accents ("FRAZIONE BISOUS").

## 7. Box and sanity places

- Box `[6.6, 35.4, 18.6, 47.1]` (mainland, Sicily, Sardinia, Pantelleria and Lampedusa; without the
  two southern islands `[6.6, 36.6, 18.6, 47.1]`). It takes in corners of France, Switzerland,
  Austria, Slovenia, Croatia, Corsica and Tunisia's sea: draw the area rather than box it.
- Places: Milano (45.464, 9.190); Napoli (40.852, 14.268); Università di Bologna, Via Zamboni 33
  (44.497, 11.352); Orvieto, a small town in Umbria (42.718, 12.110); postcode 00118 (Roma, 41.892, 12.511 per GeoNames).

## What was not found or not checked

- No national small-area index; no small-area income; no CAP boundaries.
- ISTAT's 1 km population grid and the "sezioni per macro-aree" page were not opened.
- IFC and IVSM downloads were not fetched (commune level).
- OMI zones were not looked at.
- Portal links are unverified because every portal but Subito blocked a plain fetch.
