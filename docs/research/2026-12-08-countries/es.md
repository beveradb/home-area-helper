# Spain (`es`): data sources, researched 2026-12-08

Everything marked "verified" was fetched in this session with curl (generic User-Agent) or WebFetch.
Scratch files: `docs/research/2026-12-08-countries/es/` (61 MB left; big files deleted),
helper scripts in `docs/research/2026-12-08-countries/es_scripts/`
(`fc.py` Fotocasa polygon encoder, `poly.py` Google polyline, `rzip.py` reads a remote zip's head by range).

**Scope recommendation.** One region `es` = peninsula + Balearics (+ Ceuta and Melilla if the area is drawn,
not boxed). **Canaries: a second region later** (`es-cn`): 1,000+ km away, own time zone
(`Atlantic/Canary`), a separate Geofabrik extract, and they would triple the box. Every national source
below (ADRH, sections, CartoCiudad, GeoNames, Fotocasa) already covers the Canaries, Ceuta and Melilla, so
adding them later costs only a bbox and an OSM extract. Ceuta and Melilla are inside Geofabrik's Spain
extract and have ADRH tables, but a rectangle reaching them (south to 35.2) takes in northern Morocco:
include them only with a drawn area, otherwise leave them out of the first build.

## 1. Neighbourhood measure

**No current official deprivation index exists at small-area level.** Recommended: an own index from INE's
section-level tables (the `acs.py` pattern), validated against the SEE's 2011 index. Zones: **secciones
censales** (36,554 at 2025-01-01; typically 1,000-2,500 people: neighbourhood-sized).

### 1a. INE "Atlas de distribución de renta de los hogares" (ADRH): income, poverty, inequality (recommended core)

- Publisher: INE (experimental statistic, from tax records). Index page (verified):
  `https://www.ine.es/dynt3/inebase/index.htm?padre=7132`. **Latest year: 2024** (series 2015-2024).
- **No single national file: 52 provinces, 10 tables each.** Table ids (all 52 scraped into
  `es/tables.tsv`: columns capsel, table id, title). The "Indicadores de renta media y mediana" tables:
  Albacete 30656, Alicante 30833, Almería 30842, Araba 30851, Asturias 30860, Ávila 30869, Badajoz 30878,
  Balears 30887, Barcelona 30896, Bizkaia 30917, Burgos 30926, Cáceres 30935, Cádiz 30944, Cantabria 30953,
  Castellón 30962, Ciudad Real 30971, Córdoba 30980, A Coruña 30989, Cuenca 30998, Gipuzkoa 31007,
  Girona 31016, Granada 31025, Guadalajara 31034, Huelva 31043, Huesca 31052, Jaén 31061, León 31070,
  Lleida 31079, Lugo 31088, Madrid 31097, Málaga 31106, Murcia 31115, Navarra 31124, Ourense 31133,
  Palencia 31142, Las Palmas 31151, Pontevedra 31160, La Rioja 31169, Salamanca 31178, S.C. Tenerife 31187,
  Segovia 31196, Sevilla 31205, Soria 31214, Tarragona 31223, Teruel 31232, Toledo 31241, Valencia 31250,
  Valladolid 31259, Zamora 31268, Zaragoza 31277, Ceuta 31286, Melilla 31295.
  From Alicante on, a province's tables are consecutive: base = income, +1 income sources, +2 fixed
  thresholds by sex, +3 by sex and age, +4 by sex and nationality, +5 relative thresholds by sex, +6 by
  sex and age, +7 by sex and nationality, +8 demographic indicators (Barcelona 30896…30904, Madrid
  31097…31105). Albacete is irregular (30656, 30813, 30657, 30659-30663, 30814). The Gini/P80-P20 table
  has its own id per province (Albacete 37678, Barcelona 37686, Madrid 37727): take it from `tables.tsv`.
- **Download URLs (verified, no login):**
  - CSV, all years: `https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/<id>.csv` (`;`-separated, UTF-8 with
    BOM, decimal comma, thousands dot, `.` = suppressed). Also `…/csv_bd/<id>.csv` (tab) and `…/px/<id>.px`.
    No Content-Length. Sizes: income table Albacete 3.4 MB, Madrid 37 MB; **relative-thresholds table
    Madrid > 147 MB** (sex x 6 thresholds x 10 years) and slow (about 1 MB/s; one download stalled).
  - **Better: JSON API, latest year only, with codes:**
    `https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/<id>?nult=1&tip=AM` (verified for 30661, 30813,
    30814: 1.5-7 MB each for Albacete). Each series has `MetaData[]` with `T3_Variable: "Secciones"`,
    `Codigo: "0200301001"` (the CUSEC) and `Data[0].Valor`, `Anyo: 2024`. Without `tip=AM` the series has
    only a name ("Albacete sección 01001. …"), no code.
- CSV columns: `Municipios;Distritos;Secciones;<indicator dimension>;Periodo;Total`. Rows exist for
  municipalities (5-digit code + name), districts (7 digits) and sections (**10-digit CUSEC + name**, e.g.
  `2800101001 Acebeda, La sección 01001` = province 28 + municipality 001 + district 01 + section 001).
- Indicators seen (2024):
  - income table: `Renta neta media por persona`, `Renta neta media por hogar`, `Media de la renta por
    unidad de consumo`, `Mediana de la renta por unidad de consumo`, `Renta bruta media por persona`,
    `Renta bruta media por hogar` (euros; higher = better off). Madrid sections: min 5,828, median 17,145,
    max 40,089 euros net per person.
  - relative thresholds (`Sexo` = Total/Hombres/Mujeres): `Población con ingresos por unidad de consumo
    por debajo 40% / 50% / 60% de la mediana`, `por encima 140% / 160% / 200% de la mediana` (percent;
    "below 60%" is the at-risk-of-poverty rate: higher = more deprived).
  - fixed thresholds (same shape, euro thresholds; not downloaded).
  - Gini table: `Índice de Gini`, `Distribución de la renta P80/P20`.
  - income sources (percent): `salario`, `pensiones`, `prestaciones por desempleo`, `otras prestaciones`,
    `otros ingresos` (the unemployment-benefit share is a usable employment-deprivation proxy).
  - demographic indicators: `Edad media de la población`, `Población`, `Porcentaje de hogares
    unipersonales`, `Porcentaje de población de 65 y más años`, `Porcentaje de población española`,
    `Porcentaje de población menor de 18 años`, `Tamaño medio del hogar`.
- Coverage: Madrid 2024: 4,518 sections with a value (68-75 listed codes are empty: sections that no
  longer exist, or suppressed for small populations). National count not downloaded: expect about 36,000.
- **Section vintage: ADRH 2024 uses the sections of 2025-01-01.** Checked for Madrid: every one of the
  4,518 sections with a 2024 value is in `seccionado_2025` and vice versa (0 unmatched either way);
  against `seccionado_2026`, 30 polygons have no value.
- Licence (INE "Aviso legal", `https://www.ine.es/dyngs/AYU/index.htm?cid=125`, read): **CC BY 4.0**;
  cite "Fuente: Sitio web del INE: www.ine.es" or "Elaboración propia con datos extraídos del sitio web
  del INE: www.ine.es"; give the date of last update; don't suggest INE endorses the reuse.
- **Protected characteristics:** leave out the tables by nationality (+4, +7) and by age (+3, +6), the
  Hombres/Mujeres rows (use `Total`), and from the demographic table `Porcentaje de población española`
  (nationality), `% 65 y más`, `% menor de 18`, `Edad media` (age), `hogares unipersonales` and `Tamaño
  medio del hogar` (family status); `Población` is fine as a weight. `pensiones` share is an age proxy:
  leave out. **Clean:** income (mean/median), poverty shares (Total), Gini/P80-P20, unemployment-benefit share.

### 1b. INE "Censo anual de población 2021-2024": education and unemployment by section (recommended second and third domains)

- Page (verified): `https://www.ine.es/dynt3/inebase/index.htm?padre=10608&capsel=10614` ("Educación y
  Relación con la actividad", national files by section; "sólo se ofrecen las descargas"; sections under
  50 inhabitants suppressed; last modified 2026-04-29).
- National CSVs (verified 200, same URL pattern, `;`-separated):
  - **66592** `Población de 15 y más años por sexo y nivel de estudios (agrupado)`: columns `Total
    Nacional;Provincias;Municipios;Secciones;Sexo;Nivel de formación alcanzado;Periodo;Total`; levels
    `Educación primaria e inferior`, `Primera etapa de Educación Secundaria y similar`, `Segunda etapa de
    Educación Secundaria y Educación Postsecundaria no Superior`, `Educación superior`, `Total` (counts).
  - **66594** `Población de 16 y más años por sexo y relación con la actividad (agrupado)`: categories
    `Ocupado/a`, `Parado/a`, `Perceptor/a pensión de incapacidad, jubilación, prejubilación`, `Otra
    situación de inactividad`, `Estudiante`, `Total` (counts; unemployment rate = Parado / (Ocupado + Parado)).
  - 66593 and 66595 are the same by country of birth: **protected, don't use.**
  - Size: large and slow. 66594 was cut off at 185 MB with 17,615 of about 36,000 sections (4 years x 3
    sexes x 6 categories): **expect about 380 MB each.** Years 2021-2024. Try
    `servicios.ine.es/wstempus/js/ES/DATOS_TABLA/66594?nult=1&tip=AM` to get 2024 only (not tried on
    these two: unverified). Section vintage of the 2024 figures not checked (probably 2025-01-01 like ADRH).
  - Also there (not used): `padre=11676` occupation, industry and professional status by section (70004-70006).
- Licence: INE, CC BY 4.0 (same notice).
- The 2021 census's own section indicator file (`/censos2021/C2021_Indicadores.csv`, linked from INE's
  census results page) returned **404** today, as did `Cartografia_secc.zip` there. Not needed.

### 1c. Published deprivation index: SEE "Índice de Privación 2011" (validation only)

- Publisher: Sociedad Española de Epidemiología, Grupo de Determinantes Sociales de la Salud
  (`https://seepidemiologia.es/determinantes-sociales-de-la-salud/`, read). Paper: Duque et al., Gac
  Sanit 2021;35:113-122.
- File (verified, 2.7 MB): `https://www.seepidemiologia.es/documents/dummy/IP2011_RE.xlsx` (also `.ods`;
  manual `…/ManualIP2011.pdf`). One sheet, **35,960 sections**, columns `CUSEC, manuales, desempleo,
  eventuales, instr_insuf, instr_insuf_jov, sin_internet, IP2011` (percentages; `IP2011` is a
  standardised score, **higher = more deprived**; no deciles). 2011 census, 2011 sections.
- Ingredients: manual workers, unemployment, temporary workers, low education (all, and ages 16-29), no
  internet. `instr_insuf_jov` is age-restricted but measures education: all six are clean.
- Licence: **none stated** on the page.
- **IP2021 is not published:** the group's plan for the year lists "Actualizar índice de privación 2021".
  The Basque Government has a 2021 MEDEA-style index for Euskadi only (euskadi.eus; not fetched).
- Use: correlate the own index against IP2011 on sections whose code is unchanged (as SC used SVI). Too
  old to ship.

### 1d. Boundaries: INE census sections

- `https://www.ine.es/prodyser/cartografia/seccionado_2025.zip` (verified: 60,298,555 bytes, modified
  2025-05-12): **use this one, it matches ADRH 2024.** Also `seccionado_2026.zip` (65,414,784 bytes,
  2026-03-23), `seccionado_2024.zip` (65.7 MB), `seccionado_2023.zip` (64.9 MB).
- Format: one ESRI Shapefile, `SECC_CE_20250101.shp` (110 MB unzipped), polygons. **CRS: ETRS89 / UTM zone
  30N (EPSG:25830) for the whole country**, Canaries included (x down to -1,004,502).
- Features: **36,554** (2025), 36,669 (2026); 52 provinces.
- Fields: `CUSEC` (10 digits: **the join key**), `CUMUN` (5), `CSEC`, `CDIS`, `CMUN`, `CPRO`, `CCA`,
  `CUDIS` (7), `CLAU2`, `NPRO`, `NCA`, `CNUT0-3`, `NMUN` (municipality name). No section names (use
  "Sección 001, distrito 01, <NMUN>").
- Gotcha: the 2025 zip's folder name has a non-UTF-8 "ñ" (`Espa?a_Seccionado2025_ETRS89H30/`): macOS
  `unzip` fails with "Illegal byte sequence"; `unzip -j` (or Python's zipfile) works.
- Licence: INE, CC BY 4.0. Also served as WFS (`https://www.ine.es/geoserver/WMS_INE_SECCIONES_G01/wms?service=WFS`, not tried).

## 2. Addresses

**Recommended: CartoCiudad (IGN/CNIG), through OpenAddresses' countrywide copy.**

- **CartoCiudad** (`portalpk_publi`: portales and kilometre points). Publisher: Sistema Cartográfico
  Nacional / CNIG. Official download: `https://centrodedescargas.cnig.es/CentroDescargas/cartociudad`
  (read): one GeoPackage per province (A Coruña 51 MB, Barcelona 142 MB; dated 11/2026), layers
  `portalpk_publi` and `manzana`. **Not scriptable:** the download is a POST to `descargaDir` behind a
  "human" check (honeypot field, `nav_signature`, reCAPTCHA v3); a plain POST got **403 `X-Action:
  Block-Bot`**. Stopped there. By hand it is 52 files through the basket.
- **OpenAddresses' copy of the same data (verified, public, no login):**
  `https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-11-11-5r8yr/es_addresses.csv.zip`
  (**481,514,459 bytes**, modified 2026-11-11; one file `es_addresses.csv`, **3.53 GB** unzipped; source
  JSON `sources/es/countrywide.json` in the openaddresses repo: "52 regional packages in gpkg … merged
  into one layer, and converting to CSV"). Read by HTTP range, not downloaded whole.
  - Columns: `X,Y,id_porpk,tipo,tipo_vial,nombre_via,numero,extension,id_pob,poblacion,cod_postal,ine_mun,
    municipio,provincia,comunidad_autonoma,fuente_datos,fecha_modificacion`.
  - CRS: **EPSG:4258** (ETRS89 lon/lat; X = longitude). `tipo` is `PK` (road kilometre points: drop) or
    portal. Street = `tipo_vial` + `nombre_via` ("CALLE" "MAYOR"). `cod_postal` on every row. `ine_mun` is
    the 5-digit municipality code (hold-out key). Includes the Basque Country and Navarre.
  - Rows: not counted; **about 17-18 million by size** (3.53 GB at about 200 bytes a row), PK points included.
  - Licence (CNIG page and the source JSON): **CC BY 4.0**, attribution "scne.es" ("obliga a reconocer y
    mencionar el origen y la propiedad"); terms PDF `https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf` (not read).
  - Upkeep: an upload by an OpenAddresses contributor, not a scheduled product: the URL is fixed to
    2026-11-11. For a refresh, the CNIG files by hand, or the WFS below.
- **CartoCiudad INSPIRE WFS (verified, open):** `https://www.cartociudad.es/wfs-inspire/direcciones`
  (WFS 2.0, `ad:Address`, EPSG:4258, paged with `count`/`startIndex`; "CC BY 4.0 scne.es", no fees).
  Paging 17M features is slow: a fallback, or for refreshing one province.
- **Catastro INSPIRE addresses (verified, awkward):** ATOM
  `https://www.catastro.hacienda.gob.es/INSPIRE/Addresses/ES.SDGC.AD.atom.xml` (681 kB) → one feed per
  provincial office (`…/Addresses/28/ES.SDGC.ad.atom_28.xml`; 52 offices) → **one zip per municipality**
  (`…/Addresses/28/28900-MADRID/A.ES.SDGC.AD.28900.zip`, 7.1 MB; Madrid province has 169). GML 3.2 INSPIRE
  AD; `Address` points with `designator`, street name and postcode in separate `ThoroughfareName` /
  `PostalDescriptor` features joined by `xlink:href` (OGR does not resolve them); CRS **per municipality**
  (EPSG:25829/25830/25831, Canaries 32628). **No Basque Country or Navarre** (offices 01, 20, 31, 48
  absent: own cadastres). The server's TLS chain is incomplete: curl needs `-k` or the FNMT intermediate.
  Metadata says "No conditions apply"; the feed says "Copyright … all rights reserved". Use as the
  **answer key** (independent of CartoCiudad only in part: CartoCiudad takes portals from Catastro).
- **OSM:** 2,271,436 objects with `addr:housenumber` in Geofabrik's Spain extract (taginfo, today):
  roughly **13% of CartoCiudad's count**. OSM alone is not enough.

## 3. Postcodes

- Format: **5 digits**; the first two are the province (28 Madrid, 08 Barcelona, 07 Balears, 35/38
  Canaries, 51 Ceuta, 52 Melilla); leading zeros matter. About 11,000 codes. Correos' own boundaries are
  not open (CNIG no longer distributes a postcode layer: the CartoCiudad page lists none).
- **Recommended: build points from CartoCiudad's `cod_postal`** (the middle of each code's addresses,
  as `build_nl_postcodes` does from the BAG).
- GeoNames `https://download.geonames.org/export/zip/ES.zip` (verified, 555,876 bytes): `ES.txt` 37,867
  rows, **11,150 distinct full 5-digit codes**, Canaries (368), Balearics, Ceuta and Melilla included.
  But most rows sit on the municipality's centre (accuracy 4: 21,258 rows; 3: 13,257; 1: 3,352), so every
  code of a city shares one point, and some are wrong (37008 Salamanca is placed in Carbajosa de la
  Sagrada). CC BY 4.0. Fallback or cross-check only.
- INE's "Callejero del Censo Electoral" (street sections with postcodes, no coordinates) exists
  (`/prodyser/callejero/…`): not needed.

## 4. Public transport (GTFS)

- **National access point: `https://nap.transportes.gob.es` needs a free account and an API key**
  (`/api/Fichero/download/<id>` → **401 "Api Key was not provided"**, verified). Licence: "Licencia de
  datos abiertos del Ministerio de Transportes y Movilidad Sostenible" (page read in part). It is the only
  source for most Spanish operators.
- **Mobility Database** (`feeds_v2.csv`, today): Spain has **129 active GTFS feeds** (plus 29 GTFS-RT, 62
  GBFS); **90 of the 129 point at the NAP (key needed)**, 38 need no authentication. NAP-only: TUSSAM and
  Metro de Sevilla, Zaragoza bus and tram, Bilbobus, Euskotren, dBus, Lurraldebus, Palma, Granada,
  Córdoba, Valladolid, Murcia, Alicante bus, Asturias, Cantabria, Xunta de Galicia buses, Generalitat de
  Catalunya intercity buses, **ATM Barcelona**, ALSA, Ouigo, FGV, ferries.
- **National rail, open (Renfe, CC BY 4.0 per `data.renfe.com`, CKAN API read):**
  - Cercanías (all commuter networks): `https://ssl.renfe.com/ftransit/Fichero_CER_FOMENTO/fomento_transit.zip`
    (verified, 15.8 MB, updated today; 281 routes, 1,152 stops).
  - AVE, Larga and Media Distancia: `https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip`
    (verified, 732 kB, updated today; 683 routes: Regional 392, Intercity 130, AVE 92, AVANT 36, AVLO 24;
    1,006 stops; fields are space-padded: strip them).
  - No open feed found for the former FEVE narrow gauge (a guessed URL 404'd), Iryo (an unofficial
    GitHub feed only) or Ouigo (NAP).
- **Open without a key (each verified by a ranged GET today):**
  - Madrid CRTM (ArcGIS items, public): interurban buses
    `https://crtm.maps.arcgis.com/sharing/rest/content/items/885399f83408473c8d815e40c5e702b7/data` (73.6 MB);
    Cercanías `…/items/1a25440bf66f499bae2657ec7fb40144/data` (3.7 MB); Metro Ligero
    `…/items/aaed26cc0ff64b0c947ac0bc3e033196/data` (0.4 MB); urban buses of other towns
    `…/items/357e63c2904f43aeb5d8a267a64346d8/data` (8.8 MB); EMT `…/items/868df0e58fca47e79b942902dffd7da0/data`
    (listed, not fetched). EMT Madrid's own: `https://servicios.emtmadrid.es:8443/gtfs/transitemt.zip` (17.7 MB).
    **Metro de Madrid: `…/items/5c7f2951962540d69ffe8f640d94c246/data` responds (1.5 MB) but is stale:**
    version 20250527, calendar ends 2026-05-27, item not modified since 2025-05-30. A gap.
  - Barcelona: FGC `https://www.fgc.cat/google/google_transit.zip` (1.2 MB). **TMB (metro and bus) needs
    `app_id`/`app_key`** (`api.tmb.cat` → 401); AMB `ambmobilitat.cat/OpenData/google_transit.zip` → 401;
    TRAM `opendata.tram.cat/GTFS/zip/TBX.zip` → 500 today.
  - Valencia: EMT `https://opendata.vlci.valencia.es/dataset/ab058cf8-ad3e-4d9c-ac89-0c6367ecf351/resource/c81b69e6-c082-44dc-acc6-66fc417b4e66/download/google_transit.zip`
    (6.6 MB); Metrovalencia `http://www.metrovalencia.es/google_transit_feed/google_transit.zip` (1.7 MB);
    Generalitat Valenciana intercity `https://gvinterbus.gva.es/estatico/gtfs.zip` (16.6 MB).
  - Bilbao: Bizkaibus `https://baliabideak.bizkaia.eus/Bizkaibus/GTFS/Bizkaibus.zip` (25.2 MB); Metro
    Bilbao `https://ctb-gtfs.s3.eu-south-2.amazonaws.com/metrobilbao.zip` (2.6 MB).
  - Málaga EMT `https://gtfs.emtmalaga.es/GTFS/google_transit.zip` (6.7 MB); Mallorca TIB
    `https://www.tib.org/documents/20124/478141/ctm-mallorca-es.zip` (4.7 MB); Vigo
    `https://datos.vigo.org/data/transporte/gtfs_vigo.zip` (16.6 MB); Tenerife TITSA
    `http://www.titsa.com/Google_transit.zip` (19.1 MB). In the catalogue, not fetched: Vitoria TUVISA,
    TRAM Alicante, Guaguas (Las Palmas), EMT Palma (GitHub), Granada Rober, Fuenlabrada, Reus.
- Coaches: FlixBus Europe `http://gtfs.gis.flix.tech/gtfs_generic_eu.zip` (verified, 34.5 MB, 2026-12-06).
  ALSA: NAP only.
- **Bottom line:** without a NAP key: Renfe everywhere, Madrid except the Metro, Valencia, Bilbao (not
  Bilbobus), Málaga, Mallorca, Vigo; **Barcelona has only FGC and Rodalies, Seville and Zaragoza only
  Cercanías.** One free NAP registration (the owner's decision: it is a login) fixes nearly all of it.

## 5. Homes

| Rung | Result |
|---|---|
| 1 API | **None open without approval.** Idealista's Search API: `https://developers.idealista.com/access-request` (read): "To receive an API key get in touch and tell us a bit about your project" (a form; approval). Its quota and its centre-plus-radius search are from memory: unverified. |
| 2 Scrape on demand | **Fotocasa works with plain curl** (Safari User-Agent, no cookies, 3 fetches, all 200). The search page for a drawn area embeds the results as JSON: `count`, and per home `coordinates {latitude, longitude}`, `address` (district, neighbourhood, `zipCode`, municipality), `features` (rooms, bathrooms, surface, floor…), price, description, `detail` URL, agency, date. About 30 homes a page (`/l/2` …). |
| 3 Area links | **Fotocasa: yes, verified.** Idealista: format known from a public example, own fetch blocked. |
| 4 Rough links | Not needed for Fotocasa. Idealista/Pisos.com radius or box templates: unverified. |

- **Fotocasa (Adevinta), rent and sale: a drawn polygon in the URL. Verified end to end.**
  - `https://www.fotocasa.es/es/alquiler/viviendas/espana/todas-las-zonas/l?searchArea=<code>` (rent)
  - `https://www.fotocasa.es/es/comprar/viviendas/espana/todas-las-zonas/l?searchArea=<code>` (sale)
  - `<code>` is the site's own point compression (its `encodePoints`, in
    `frtassets.fotocasa.es/_sui/main.*.js`: the Bing Maps algorithm): points as **[longitude, latitude]**,
    x 1e5, rounded, delta from the previous point, zig-zag (`n<<1 ^ n>>31`), the pair combined as
    `(a+b)(a+b+1)/2 + a`, written in base 32, low digits first, +32 on every digit but the last, alphabet
    `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-`. Close the ring (first point
    again). Python port: `es_scripts/fc.py`. URL-safe: no escaping needed.
  - Test: the box -3.710..-3.690, 40.415..40.430 (central Madrid) → `-xin50iujBwrq0HkippEvum0H8-rpE`.
    The page's `initialSearch.params.searchArea` came back as
    `-3.71,40.43;-3.69,40.43;-3.69,40.415;-3.71,40.415;-3.71,40.43`, `initialDrawnPolygon` held the same
    ring, `count` was 1,341 rentals (8,456 for the whole city without it) and 1,088 for sale, and all 31
    listing coordinates on each page were inside the box. The `espana` path works (no place slug needed).
  - Also in the bundle: `mapBoundingBox=<code>` (four corners, same encoding); untested.
  - `robots.txt` disallows `/search/` and `searchOriginId`, not these paths. Terms not read.
  - Longest ring accepted: untested (start with about 100 points).
- **Habitaclia** (same group, now on the same platform: `/alquiler/viviendas/madrid-provincia/madrid-capital/s`):
  200 to curl; `?searchArea=<same code>` is carried into the page's own map link (`…/sm?searchArea=…`),
  but **whether it filters the results is unverified** (no count or coordinates found in the HTML).
- **Idealista** (the biggest portal): `https://www.idealista.com/areas/alquiler-viviendas/?shape=<x>` and
  `/areas/venta-viviendas/?shape=<x>`, where `<x>` is `((` + a **Google encoded polyline (precision 5,
  latitude first, ring closed)** + `))`, URL-escaped. Format confirmed by decoding a public example
  (an idealista.it `/aree/vendita-case/?shape=%28%28i%7CitGelfbA…%29%29` URL in a scraper's docs: it
  decodes to a closed 17-point ring in Verona). **My one fetch of the Spanish URL got 403 (Cloudflare
  "Attention Required")**: not confirmed on idealista.com itself; stopped. `robots.txt` disallows
  `/areas/`. As a link for people (rung 3) it is very likely right; check once by hand in a browser.
  Scraping it would mean getting round a block (needs the owner's yes).
- **Pisos.com:** list pages 200 to curl (`https://www.pisos.com/alquiler/pisos-madrid_capital_zona_urbana/`,
  with coordinates in the page), a map at `/mapa/alquiler/pisos-<slug>/` (robots-disallowed), DataDome
  script present. No polygon or box parameter found: unverified.
- Recommendation: **Fotocasa for both rungs 2 and 3** (adapter + `fotocasaUrl` link builder); add the
  Idealista link after a by-hand check.

## 6. OSM specifics

- Extract: `https://download.geofabrik.de/europe/spain-latest.osm.pbf` (verified, **1,510,083,413 bytes**,
  2026-12-08). Its polygon spans -9.78, 35.26, 5.10, 44.15: peninsula, Balearics, **Ceuta and Melilla; no
  Canaries.** Canaries: `https://download.geofabrik.de/africa/canary-islands-latest.osm.pbf` (60.9 MB).
  Alternative: `https://download.openstreetmap.fr/extracts/europe/spain-latest.osm.pbf` (1.72 GB, 2026-12-07).
- `admin_level` (checked on live objects through the OSM API): **4 comunidad autónoma** (Andalucía,
  relation 349044, `ISO3166-2=ES-AN`), **6 provincia** (Sevilla, 349008, `ES-SE`), **8 municipio**
  (Sevilla, 342563, `ine:municipio=41091`); 7 comarca (Barcelonès shows as "county"); 9 distrito, 10
  barrio (from memory: unverified); 2 the country. People write the **province** after a place
  ("Alcalá de Henares, Madrid"; "Mérida, Badajoz"): `AdminAreas((4, 6, 8), show_level=6, home="España")`.
  Seven comunidades have one province of the same or another name (Madrid, Murcia, Asturias, Cantabria,
  La Rioja, Navarra, Illes Balears): expect level 4 and 6 duplicates.
- Speed limits, km/h (OSM wiki "Default speed limits", read in part): urban **30** on streets with one
  lane each way, **20** on single-platform streets, **50** with two or more lanes each way (since
  2021-05); rural **90**; motorway (autopista/autovía) **120**; living street 10 on the wiki (20 in the
  traffic code, from memory). `maxspeed:type` / `source:maxspeed` values in use (taginfo, worldwide
  counts today): `ES:urban` 7,409 / 6,206, `ES:zone30` 3,327 / 1,184, `ES:zone20` 1,388, `ES:rural` 819 /
  943, `ES:living_street` 452, `ES:motorway` 446, `ES:zone50` 239, `ES:zone40` 200, `ES:trunk` 39;
  `maxspeed=ES:urban` 287, `ES:rural` 194. `ES:urban` is ambiguous (50, 30 or 20): default it by lanes.
- Time zones: `Europe/Madrid` (peninsula, Balearics), `Africa/Ceuta` (Ceuta and Melilla, same clock),
  `Atlantic/Canary` (one hour behind).
- Street words: the **type comes first, the number after the street**, a comma often between
  ("Calle Mayor 12", "Calle de Alcalá, 45", "C/ Mayor, 12, 3º B"); postcode before the town
  ("28013 Madrid"). CartoCiudad writes the type in capitals in its own column (`tipo_vial`), without
  "de"/"del": match with the particles (de, del, de la, de los, de las, d', dels, do, da) optional.
  - Spanish: calle (c/, c., cl., cll.), avenida (av., avda., avd.), plaza (pl., pza., plza.), paseo (pº,
    po., pso.), carretera (ctra., crta., carr.), camino (cno., cmno.), travesía (trav., tva.), ronda
    (rda.), glorieta (gta.), callejón (cjón.), pasaje (pje.), bulevar (blvr.), urbanización (urb.),
    polígono (pol., pol. ind.), cuesta, costanilla, rambla, vía, senda, barrio (bº), s/n (no number),
    km (road addresses: "Ctra. N-340 km 12").
  - Catalan/Valencian: carrer (c/, c.), avinguda (av., avda.), plaça (pl., pça.), passeig (pg.), rambla
    (rbla.), carretera (ctra.), camí, travessera (trav.), ronda (rda.), passatge (ptge.), via, baixada, riera.
  - Basque (the type comes **after** the name, often suffixed): kalea (k.), etorbidea (etorb.), plaza,
    pasealekua, bidea, errepidea ("Autonomia kalea 12"); bilingual pairs are common ("Calle Mayor / Kale Nagusia").
  - Galician: rúa (r/), avenida (av.), praza (pr.), paseo, estrada, camiño, travesía, ronda.
  - Country names to drop at the end: España, Spain, Espanya, Espainia, ES.
  - Bilingual place names with a slash or hyphen ("Donostia / San Sebastián", "Vitoria-Gasteiz",
    "Alacant/Alicante", "A Coruña"/"La Coruña"): index both halves.

## 7. Bounding box and sanity places

- **Peninsula + Balearics: `[-9.40, 35.90, 4.40, 43.85]`** (Tarifa 36.00 N, Menorca's east tip 4.33 E,
  Estaca de Bares 43.79 N, Cabo Touriñán -9.30). It also contains Portugal, Andorra, Gibraltar, a strip
  of France and (just) Ceuta at 35.89: draw the area from the country polygon rather than the box.
- With Ceuta and Melilla: south to 35.20 (Melilla 35.29, -2.94). Canaries (separate):
  `[-18.25, 27.55, -13.30, 29.50]`.
- Sanity places:
  1. Madrid, Puerta del Sol: 40.4169, -3.7035
  2. Barcelona, Plaça de Catalunya: 41.3870, 2.1700
  3. Universidad de Salamanca (Patio de Escuelas): 40.9614, -5.6667 (coordinates from memory: unverified)
  4. Albarracín, Teruel (about 1,000 people): 40.408, -1.444 (GeoNames 44100)
  5. Postcode 41004 (Sevilla centre): 37.3877, -5.9905 (GeoNames, municipality-level accuracy)

## Not found or not done

- No current official small-area deprivation index (IP2021 unpublished; IP2011 only).
- No crime or school-quality data at section level (not searched beyond the leads).
- National ADRH and census files were not downloaded whole (size cap): national section counts with
  values, and the section vintage of tables 66592/66594, are unconfirmed.
- CartoCiudad row count is an estimate; the 481 MB OpenAddresses file was only sampled by range.
- NAP feeds were not listed or downloaded (key needed). Current Metro de Madrid GTFS not found.
- Idealista not confirmed on its own site (403); Habitaclia and Pisos.com polygon support unverified;
  no portal's terms of use were read.
