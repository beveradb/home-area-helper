# Mexico (`mx`): data sources, researched 2026-12-08

Everything marked "verified" was fetched in this session from this Mac with curl. "Unverified" means recalled or
seen only in a search result. Scratch files: `docs/research/2026-12-08-countries/mx/`.

**Overall: medium.** The neighbourhood index is the easy part (official, small-area, clean, joins 100%). Homes are
the hard part: every big portal refused a plain request, and Mercado Libre's API now needs a token.

## Size, split, and where people are

- Geofabrik `https://download.geofabrik.de/north-america/mexico-latest.osm.pbf`: **650 MB** (650,133,551 bytes,
  dated 2026-12-08; verified by HEAD). Geofabrik has **no sub-national extracts** for Mexico (the Mexico page lists
  only the country file; verified).
- **One region.** 650 MB is between California and Brazil's Sudeste; the index has 50,790 zones (GB has 42,000).
  No reason to split. If the build is too heavy, the natural cut is by metropolitan area, not by state.
- Where the users are (2020 census metro populations, from memory, not fetched): Valle de México (Mexico City +
  Estado de México + Hidalgo fringe, about 21.8M), Monterrey (5.3M), Guadalajara (5.3M), Puebla-Tlaxcala (3.2M),
  Toluca (2.4M), Tijuana (2.2M), León (1.9M), Querétaro (1.6M), Juárez (1.5M), La Laguna/Torreón (1.4M), Mérida
  (1.3M). Mexico City alone is about 9.1M of the 98.9M people the index covers (computed from the file).

## 1. Neighbourhood measure

### Recommended: CONAPO Índice de marginación urbana 2020, by urban AGEB

- Publisher: Consejo Nacional de Población (CONAPO). Page (verified, 200):
  `https://www.gob.mx/conapo/documentos/indices-de-marginacion-2020-284372`
- File (verified, 200): `https://conapo.segob.gob.mx/work/models/CONAPO/Datos_Abiertos/Marginacion/IMU_2020.zip`
  15,955,255 bytes; holds one `IMU_2020.xls` (39.9 MB, old Excel format: needs `xlrd`). Last-Modified 2024-08-07.
- Sheets: `Base de marginación 2020` (titles), **`IMU_2020`** (the data, header on row 1), `Diccionario`.
- Rows: **50,790 urban AGEBs**, all 32 states, every one with a grade. Population covered 98,932,031 (of 126M).
  AGEB population: median 1,512, 10th percentile 198, 90th percentile 4,240. Right size for the app.
- Columns: `CVE_AGEB` (13 characters: state 2 + municipality 3 + locality 4 + AGEB 4, e.g. `0100100010017`,
  `010010001006A`: the last character can be a letter, keep it as text), `ENT`, `NOM_ENT`, `MUN`, `NOM_MUN`,
  `LOC`, `NOM_LOC`, `AGEB`, `POB_TOTAL`, then eleven indicators (percentages), then `IM_2020` (score),
  `GM_2020` (grade), `IMN_2020` (score normalised 0 to 1).
- **Direction: a higher `IM_2020` means LESS marginalised** (the 2020 edition uses the DP2 distance method).
  Checked in the data: "Muy bajo" 123.71 to 127.95; "Bajo" 121.16 to 123.71; "Medio" 118.61 to 121.16;
  "Alto" 115.21 to 118.61; "Muy alto" 53.45 to 115.21. `IMN_2020` runs 0.417 to 0.9995, same direction.
- Form: a continuous score plus five classes (Muy bajo 9,292; Bajo 14,105; Medio 13,209; Alto 8,274; Muy alto
  5,910). No deciles: rank the score into tenths ourselves, as with the Leefbaarometer.
- Ingredients (the file has eleven, not nine; all are shares of people or of occupants):
  `P6A14NAE` children 6 to 14 not attending school; `SBASC` people 15+ without basic education; `PSDSS` people
  without entitlement to health services; `OVSDE` no drainage or toilet; `OVSEE` no electricity; `OVSAE` no piped
  water; `OVPT` earth floor; `OVHAC` overcrowding; `OVSREF` no refrigerator; `OVSINT` no internet; `OVSCEL` no
  mobile phone. (The dictionary sheet misspells two: `POB_TOT`, `OSCEL`.) There is no child-mortality ingredient
  in the 2020 file (it was in the 2010 one).
- **Protected characteristics: none.** No ethnicity, indigenous language, religion, disability, family status or
  migration. `P6A14NAE` is defined on an age band but measures schooling, like the school-age measures in GB's
  education domain. All eleven are clean; the overall score can be used as published.
- Only the overall score is published as an index (no domain scores), but the eleven percentages are there, so
  sub-scores (education, health cover, housing, goods) could be shown or built.
- Licence: the page is on gob.mx and the files sit under `Datos_Abiertos`; gob.mx's terms are "Libre Uso MX"
  (free use with attribution). I did **not** open the terms page itself (`https://www.gob.mx/terminos`, linked
  from the page): unverified wording. Source line in the file: "Fuente: Estimaciones del CONAPO con base en el
  INEGI, Censo de Población y Vivienda 2020."
- Method scripts are published too (`…/Marginacion/Indice_de_marginacion_por_AGEB_2020.rar`, 3 kB, verified 200).

### Same page, other levels (all verified 200)

- By colonia (named neighbourhoods, what people actually say): `…/Datos_Abiertos/Colonia/IMC_2020.zip` (43.4 MB)
  and its own polygons `…/Colonia/imc2020_shp.zip` (38.0 MB). Not opened. Could be better for labels than AGEBs;
  colonia boundaries are less official.
- **Rural: by locality**, `…/Datos_Abiertos/Localidad/IML_2020.zip` (13.6 MB; `IML_2020.xls`, 38.8 MB). Three data
  sheets (`IML_2020_AGS-MEX` 52,142 rows, `IML_2020_MICH-ZAC` 56,002, `IML_2020_LOC2viv` 2,095: about 110,000
  localities). Columns `CVE_LOC` (9 characters), `POB_TOT`, `ANALF` (illiteracy), `SBASC`, `OVSDE`, `OVSEE`,
  `OVSAE`, `OVPT`, `OVHAC`, `OVSREF`, `IM_2020`, `GM_2020`, `IMN_2020`. **A different index on a different scale**
  (values around 20 to 25, eight ingredients): it must not be mixed with the urban score on one ranking. Localities
  are points (`00lpr`) or small polygons (`00l`) in the boundary file. Suggest: urban AGEBs only at first; rural
  Mexico unshaded.

### Alternative: CONEVAL Grado de rezago social por AGEB urbana 2020

- Page (verified 200): `https://www.coneval.org.mx/Medicion/IRS/Paginas/Rezago_social_AGEB_2020.aspx`
- File (verified by download; HEAD reports text/html but GET returns the zip):
  `https://www.coneval.org.mx/Medicion/Documents/GRS_AGEB_2020/GRS_AGEB_urbana_2020.zip` (15.9 MB;
  `GRS_AGEB_urbana_2020.xlsx`, 16.0 MB, sheet `GRS 2020`, two header rows starting at row 4, data from row 7).
- **61,430 urban AGEBs** (10,640 more than CONAPO, because it grades tiny AGEBs too). **Grade only, five classes,
  no score** (Muy bajo 8,769; Bajo 16,874; Medio 21,576; Alto 10,264; Muy alto 3,947): too coarse to rank into
  tenths. Seventeen indicators (illiteracy, school attendance 6-14 and 15-24, incomplete basic education, no
  health cover, overcrowding, water, toilet, drainage, electricity, earth floor, no washing machine, fridge,
  landline, mobile, computer, internet). None protected. Key: column 8 "Clave de la AGEB" (13 characters).
- CONEVAL was dissolved in 2025 and its work moved to INEGI; the site still answers. Treat the URL as fragile.
- Use: a cross-check for CONAPO's ranking, or to fill the 10,640 AGEBs CONAPO leaves out (grade only).

### Ingredients, if we ever build our own

- INEGI Censo 2020, "Principales resultados por AGEB y manzana urbana", per state, e.g. (verified, 206)
  `https://www.inegi.org.mx/contenidos/programas/ccpv/2020/datosabiertos/ageb_manzana/ageb_mza_urbana_09_cpv2020_csv.zip`
  (13.0 MB for Mexico City). About 220 variables at block level. Not opened. No income in the Mexican census.

### Boundaries: INEGI Marco Geoestadístico, Censo 2020

- National (verified, downloaded): 
  `https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/geografia/marcogeo/889463807469/mg_2020_integrado.zip`
  **257,527,530 bytes**. INEGI sends no Content-Length on HEAD; a range request gives the size.
- Inside: `conjunto_de_datos/00a.shp` (**AGEBs, urban and rural in one layer**, 204 MB), `00ent` (states), `00mun`
  (municipalities), `00l` (locality polygons), `00lpr` (rural locality points), plus catalogues and metadata.
- `00a`: **81,451 polygons** (63,982 "Urbana", 17,469 "Rural"). Fields `CVEGEO`, `CVE_ENT`, `CVE_MUN`, `CVE_LOC`,
  `CVE_AGEB`, `Ambito`. **`CVEGEO` (13 characters for urban AGEBs, 9 for rural) joins to `CVE_AGEB` in the CONAPO
  file: 50,790 of 50,790 matched** (checked).
- CRS: Lambert Conformal Conic, datum ITRF2008 ("MEXICO_ITRF_2008_LCC": standard parallels 17.5 and 29.5, origin
  12 N 102 W, false easting 2,500,000). No EPSG code in the .prj (it is EPSG:6372); ogr2ogr reprojects it from
  the .prj. Encoding of names: Latin-1 (.cpg present). File names inside the zip have accented letters in a legacy
  encoding: `unzip` complains about one metadata file; extract only `conjunto_de_datos/00a.*`.
- Per state also exists: `…/889463807469/09_ciudaddemexico.zip` (83.2 MB), `…/01_aguascalientes.zip` (36.8 MB)
  (both verified 206). These add block (`m`) and street layers. Newer editions exist (2023:
  `…/889463770541/mg_2023_integrado.zip`; 2024: `…/794551132173/mg_2024_integrado.zip`, 284 MB; both verified
  206) but AGEB codes change between editions: **use the 2020 one** to match the index.
- Licence (read on `https://www.inegi.org.mx/inegi/terminos.html`, "Términos de libre uso"): may copy,
  distribute, publish, adapt, extract and "explotar comercialmente la información"; must credit "Fuente: INEGI,
  <product name>", tell the end user of any transformation, and not imply INEGI's endorsement. The file's own
  metadata: "Restricciones de uso: Ninguna".

## 2. Addresses

- **No open national address register.** INEGI publishes businesses with addresses and coordinates (DENUE) and
  street segments and block fronts (in the per-state Marco Geoestadístico and the Inventario Nacional de
  Viviendas), not house numbers. Not investigated further in this session.
- So: OSM addresses. **Completeness figure not obtained**: `taginfo.geofabrik.de` answered 429 on the first call
  and again later. From general knowledge OSM house numbers in Mexico are sparse (well under 5% of dwellings);
  street names are good in cities. Expect searches to resolve to street + colonia + postcode, not to a door.
- OpenAddresses and Overture address coverage for Mexico: not checked.
- DENUE (about 6M business points with street, number, colonia, postcode) could give numbered points along
  streets and an answer key. Lead only; URL not fetched.

## 3. Postcodes

- Format: five digits ("06700"); the first two are the state/zone. People write it after the colonia:
  "…, Col. Roma Norte, 06700 Ciudad de México".
- **GeoNames has full codes** (verified, downloaded): `https://download.geonames.org/export/zip/MX.zip`, 2.0 MB,
  CC BY 4.0. 144,655 rows (one per colonia/settlement), **32,448 distinct postcodes**, 83,225 distinct points.
  16,002 codes have more than one point (average them, or keep the colonia rows: they give colonia names with
  postcodes, which is useful for search on its own). Accuracy flags: 79,434 rows "4", 45,232 "3", 19,989 "1".
  Example: `06700 Roma Norte … Cuauhtémoc … 19.4181 -99.1634`.
- SEPOMEX's own download (`https://www.correosdemexico.gob.mx/SSLServicios/ConsultaCP/CodigoPostal_Exportar.aspx`,
  page answers 200) is a form that returns the catalogue without coordinates; not downloaded.

## 4. Public transport (GTFS)

No national feed, no national rail passenger network worth the name. Mobility Database (`feeds_v2.csv`, fetched
today): **17 Mexican GTFS entries: 6 active, 5 inactive, 6 deprecated.**

Best single source: **Codeando México's "Hub de Datos de Transporte Público"** (`https://hdtp.codeandomexico.org/`,
verified): 25 schedule feeds from 9 states, each with a licence field, mirrored at
`https://hdtp.codeandomexico.org/gtfs/<code>.zip` (keyless; all refreshed 2026-12-04). Verified by HEAD:

| Area | URL | Size | Notes |
|---|---|---|---|
| Mexico City (SEMOVI: Metro, Metrobús, RTP, trolebús, tren ligero, Cablebús, suburban rail, El Insurgente, concession corridors, Pumabús) | `https://hdtp.codeandomexico.org/gtfs/mex-cdmx-cdmx.zip` (same bytes as `https://files.mobilitydatabase.org/mdb-1830/latest.zip`) | 2.4 MB | CC BY 4.0 per the hub. File dated 2026-02-16. **Frequency-based** (`frequencies.txt`; 1,205 trips, 301 routes). **12 of its 13 calendar rows end 2025-12-31**: the build must ignore end dates or it will find no service. Mobility Database marks it "inactive". |
| Mexico City Metrobús (operator's own) | `…/gtfs/mex-cdmx-cdmx-metrobus.zip` | 7.5 MB | ODC-By 1.0 |
| Tren El Insurgente | `…/gtfs/mex-cdmx-elinsurgente.zip` | 24 kB | ODC-By 1.0 |
| Guadalajara metro area (SETRAN) | `…/gtfs/mex-jal-guadalajara-setran.zip`; publisher `https://ualabee.com/api/v3/cities/35/gtfs-feeds/public` (302 to a zip, 53.1 MB, 2026-12-03) | 48.6 MB | licence not stated. Whole Jalisco: `…/mex-jal-jalisco-setran.zip` (52.7 MB); Puerto Vallarta 2.2 MB |
| Mérida and Yucatán (Va y Ven) | `https://transit-scheduler.com/api/export-gtfs/latest` | 11.3 MB | 2026-12-07 |
| Querétaro (Qrobús) | `https://qrobus.gob.mx/gtfs/latest` | 9.5 MB | |
| Toluca | `https://datos.movimex.gob.mx/gtfs/toluca.gtfs.zip` | 7.4 MB | 2025-11-25; made from OSM (ODbL) |
| Oaxaca (BinniBus; concession routes) | `…/gtfs/mex-oax-oaxaca-binnibus.zip`, `…/mex-oax-oaxaca-transporteconcesionado.zip` | 3.4 MB, 0.4 MB | |
| Aguascalientes | `https://www.aguascalientes.gob.mx/portalgea/file/otros/gdeda-aguascalientes-mx.zip` | 0.4 MB | CC BY-SA 4.0 |
| Small: Jilotepec, Zamora, Uruapan, Zitácuaro, Salina Cruz, Huatulco, Puerto Escondido, Cabo San Lucas, Lagos de Moreno, Tepatitlán, Tizimín, Valladolid | on the hub | under 1 MB each | |

- `datos.cdmx.gob.mx` (the official portal for the Mexico City feed) **reset the connection** on every try from
  this Mac (three requests, HTTP/2 and HTTP/1.1). Use the hub or the Mobility Database mirror.
- **Missing, no feed found: Monterrey (5.3M people), Puebla, León, Tijuana, Juárez, Torreón.** One web search for
  Monterrey found nothing. That is a real gap: public-transport answers will exist for Mexico City, Guadalajara,
  Mérida, Querétaro, Toluca and Oaxaca only. Mexican buses outside the BRT lines are mostly informal concessions;
  many feeds are frequency-based estimates.
- Intercity coaches (ADO, ETN, Primera Plus): no open feed known. FlixBus started in Mexico in 2024; not checked.

## 5. Homes

**Rung 1, an API: none open.**
- Mercado Libre's public search API: `https://api.mercadolibre.com/sites/MLM/search?category=MLM1459&limit=2`
  returned **403 `{"message":"forbidden"…}` keyless today** (and `/sites/MLM/categories` 403
  `PA_UNAUTHORIZED_RESULT_FROM_POLICIES`). It now needs an OAuth token from a registered application. Registering
  is free, but whether an app token may read `/sites/…/search` is not verified. Same answer for Chile (`MLC`).
- EasyBroker has a documented API but it serves a broker's own listings with that broker's key (from memory).

**Rung 2, portal search endpoints. Every large portal refused one plain request (curl, browser User-Agent,
one request each, stopped there):**

| Portal | Result |
|---|---|
| Inmuebles24 (`inmuebles24.com`, the largest; Navent/QuintoAndar group) | 403, Cloudflare "Attention Required" |
| Vivanuncios (`vivanuncios.com.mx`) | 403, Cloudflare challenge |
| Lamudi (`lamudi.com.mx`) | 401 |
| Propiedades.com | 403 "Acceso Denegado" |
| Mercado Libre Inmuebles / Metros Cúbicos | redirect to a captcha wall (`/captcha/wall/web-risk-verification`) |
| Segundamano | redirects to Inmuebles24 (403) |
| Century 21 México | 403, Cloudflare challenge |
| Trovit | 401 |
| EasyBroker public search | redirects to pincali.com, "Human Verification" (405) |
| La Haus (`lahaus.com/mx/…`) | 200, but new developments only (49 results for all of Mexico City) |

- **One that answered: Casas y Terrenos** (`casasyterrenos.com`, Guadalajara-based, national but strongest in
  Jalisco). `https://www.casasyterrenos.com/buscar/jalisco/guadalajara/casas-y-departamentos/renta` returned 200
  (790 kB): 2,184 rentals for Guadalajara, and the page's embedded state holds up to 240 listings with
  `_geo: {lat, lng}`, price (`priceRent`/`priceSale`, MXN), rooms, bathrooms, parking, surface, type, photo URLs
  (`cyt-media.s3.amazonaws.com`, `cdn.casasyterrenos.com`), page slug. URL pattern
  `/buscar/<state>/<municipality>/<types>/<renta|venta>?page=N`. Its own search state has
  `searchBox: [north, east, south, west]` and is run as a Next.js server action (Meilisearch behind it): a box
  search exists but its call (a POST with a `Next-Action` id that changes on each deploy) was **not tried**. Terms
  not read. A municipality page clipped to the drawn area would work today for Jalisco; whether it has enough
  listings in Mexico City and Monterrey is not checked.
- Through the listings service's Firecrawl or proxy transports the blocked portals might answer, as Funda does.
  I did not try: the brief says stop at the first refusal.

**Rung 3, a drawn area in a link: none verified.** No Mexican portal is known to take a polygon in a URL.

**Rung 4, links with a box or place (all unverified: the sites refused the fetch, and searches found no
documentation):**
- Mercado Libre map view (from memory of its URL scheme, the same on every Mercado Libre site):
  `https://inmuebles.mercadolibre.com.mx/renta/_DisplayType_M_item*location_lat:<south>*<north>,lon:<west>*<east>`
  (and `/venta/`). **Unverified.** Check by hand in a browser first.
- Inmuebles24 (Navent platform, shared with Imovelweb, Zonaprop): map search is said to take
  `?coordenates=<lat1>,<lon1>,<lat2>,<lon2>` (their spelling). **Unverified**; a search found only a scraper that
  mentions coordinate search.
- Fallback that certainly works: place slugs, e.g.
  `https://www.inmuebles24.com/departamentos-en-renta-en-roma-norte.html`,
  `https://www.vivanuncios.com.mx/s-renta-inmuebles/<colonia>/…`,
  `https://www.lamudi.com.mx/<estado>/<municipio>/<colonia>/departamento/for-rent/` (shapes only; each returned
  a block page, so the slugs themselves are untested).

**What to do:** have Andrew open Inmuebles24, Mercado Libre and Propiedades.com map views in a normal browser,
move the map and read the URL (five minutes; settles rungs 3 and 4). Then decide whether the listings service
should try Inmuebles24 through Firecrawl. Casas y Terrenos is the only keyless source found.

## 6. OSM specifics

- Extract: Geofabrik Mexico, 650 MB (above).
- `admin_level` (OSM wiki table, read today; the row is marked "proposed by OSM México"): **4 states, 6
  municipalities** (Mexico City's alcaldías are municipalities), 8 city/town limits, 9 district limits /
  delegaciones, 10 colonias (city sectors). Suggest `AdminAreas((4, 6), show_level=4, home="México")`: people write
  the state after the place ("Zapopan, Jalisco"; "León, Guanajuato", often abbreviated "Jal.", "Gto.", "N.L.",
  "CDMX"). Level 10 colonias are worth indexing as places where mapped: the colonia is the unit people search by.
- Address style: **number after the street**: "Av. Insurgentes Sur 123, Col. Roma Norte, 06700 Ciudad de México,
  CDMX". Also "Calle 5 de Mayo No. 12", "#12", "Int. 4" (interior/flat), "Mz. 3 Lt. 14" (manzana/lote, common in
  Estado de México and Cancún), "s/n" (no number), "Km 12.5 Carretera …". Streets are often dates or numbers
  ("Calle 60" in Mérida, "16 de Septiembre").
- Street words: Calle (C., Cll.), Avenida (Av., Avda.), Boulevard/Bulevar (Blvd., Blvr.), Calzada (Calz.),
  Privada (Priv.), Cerrada (Cda.), Callejón (Cjón.), Andador (And.), Prolongación (Prol.), Circuito (Cto.),
  Retorno (Rtno.), Paseo (Pº, Pso.), Carretera (Carr.), Camino, Periférico, Eje (Eje Central, Eje 5 Sur), Viaducto,
  Autopista, Libramiento (Lib.), Diagonal (Diag.), Plaza. Area words: Colonia (Col.), Fraccionamiento (Fracc.),
  Unidad Habitacional (U.H.), Barrio, Pueblo, Ejido, Delegación/Alcaldía, Municipio.
- Speeds: km/h. No national urban default in law; states set them. Working defaults (from memory, not read from
  the OSM wiki's default-speed page today): urban 50 (Mexico City: primary 50, secondary 40, local 30, school
  zones 20, controlled-access 80), rural two-lane 80 to 90, motorway/autopista 110. `maxspeed` values are plain
  numbers; `MX:urban`-style values are rare.
- Time zones (after the 2022 law ending daylight saving in most of the country): `America/Mexico_City` (most,
  UTC-6 all year); `America/Cancun` (Quintana Roo, UTC-5); `America/Mazatlan`, `America/Chihuahua`,
  `America/Hermosillo` (UTC-7); `America/Tijuana` (Baja California, UTC-8 with US daylight saving); border towns
  `America/Matamoros`, `America/Ojinaga`, `America/Ciudad_Juarez` follow US dates. One region needs a zone per
  feed, which GTFS `agency_timezone` gives; `region_tz` would be `America/Mexico_City`.

## 7. Bounding box and sanity places

- Box (mainland, Baja California, near islands such as Cozumel and Isla Mujeres; leaves out the Revillagigedo
  islands and Guadalupe): **[-118.6, 14.3, -86.5, 32.8]**. (From knowledge; the boundary file's extent would
  confirm it after reprojection.)
- Places: Ciudad de México (19.433, -99.133); Guadalajara (20.677, -103.347); UNAM Ciudad Universitaria
  (19.332, -99.187); San Miguel de Allende, Guanajuato (20.914, -100.744), a small town; postcode 06700 (Roma
  Norte, GeoNames 19.4181, -99.1634).

## Not done

- OSM address completeness: no figure (taginfo refused).
- CONAPO's licence wording (gob.mx terms page not opened).
- Colonia-level index and polygons not opened; rural locality index only skimmed.
- DENUE, Inventario Nacional de Viviendas, OpenAddresses, Overture for addresses: not checked.
- SEPOMEX file not downloaded.
- Portal URL templates (rungs 3 and 4): none verified; no portal's terms read.
- Monterrey, Puebla, León, Tijuana timetables: one search for Monterrey only.
- FlixBus Mexico feed: not checked.
- Speeds not checked against the OSM wiki.
