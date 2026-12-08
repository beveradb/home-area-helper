# Chile (`cl`): data sources, researched 2026-12-08

Done last, least thoroughly. "Verified" means fetched in this session with curl. Scratch files:
`docs/research/2026-12-08-countries/cl/`.

**Overall: medium.** A fresh census (2024) with open small-area tables and boundaries makes an own index
straightforward; Santiago has a good keyless timetable. Weak spots: no income anywhere at small-area level, no
address register, postcodes nobody uses, timetables for Santiago only, and the main portal (Portal Inmobiliario)
sits behind Mercado Libre's captcha wall.

## Size, split, and where people are

- Geofabrik `https://download.geofabrik.de/south-america/chile-latest.osm.pbf`: **353 MB** (353,420,015 bytes,
  2026-12-07; verified). No sub-extracts (verified on the Chile page).
- **One region.** Small data; the awkwardness is the shape (4,300 km long): the default view should open on
  Santiago, not the whole country.
- People (2024 census: 18.48M enumerated): Greater Santiago about 7M (40%); Greater Valparaíso (Valparaíso, Viña
  del Mar, Quilpué, Villa Alemana) about 1M; Greater Concepción about 1M; then La Serena-Coquimbo, Antofagasta,
  Temuco, Rancagua, Iquique, Puerto Montt, Talca (0.25M to 0.5M each). Metro figures from memory.

## 1. Neighbourhood measure

### Recommended: our own index from INE Censo 2024, by "zona censal"

- Publisher: Instituto Nacional de Estadísticas (INE). Published 2025-12-16 (block and zone tables plus
  cartography). The catalogue behind `https://censo2024.ine.gob.cl/resultados/` is
  `https://brave-grass-0c5df3c0f.3.azurestaticapps.net/datos.json` (verified; 1,663 file links, all in the public
  bucket `https://storage.googleapis.com/bktdescargascenso2024/`).
- **Zone table (downloaded):** `https://storage.googleapis.com/bktdescargascenso2024/Datos_agregados/Base_zona_localidad_CPV24.zip`
  2.9 MB → `Base_zona_localidad_CPV24.csv` (8.7 MB, semicolon-separated, UTF-8 with BOM, suppressed cells `*`)
  and `Diccionario_variables_geograficas_CPV24.xlsx`.
  **15,006 rows, 205 columns: 5,161 urban zones (`AREA_C` = 1; 16,018,474 people; median 2,936, 10th percentile
  861, 90th 5,210) and 9,845 rural localities (`AREA_C` = 2; 2,461,958 people; median 106).** Urban zones are
  the right size for the app.
- Keys: `CUT` (commune code, 4 or 5 digits), `COD_DISTRITO`, `COD_ZONA`, `COD_LOCALIDAD`, and composite ids
  `ID_ZONA`, `ID_LOCALIDAD`, `ID_DISTRITO`, `ID_ENTIDAD`.
- **Usable ingredients (all counts; divide by the right total):**
  education: `prom_escolaridad18` (mean years of schooling, adults), `n_cine_primaria`/`n_cine_secundaria`/
  `n_cine_terciaria_maestria_doctorado`, `n_analfabet`;
  work: `n_ocupado`, `n_desocupado`, `n_fuera_fuerza_trabajo`, occupation groups `n_ciuo_1`…`9` (managers and
  professionals vs elementary occupations: the usual stand-in for income in Chilean indices);
  housing: `n_viv_hacinadas` (overcrowded), `n_viv_irrecuperables`, `n_hog_allegados` (doubled-up households),
  `n_deficit_cuantitativo`, wall/roof/floor materials (`n_mat_paredes_precarios`, `n_mat_techo_precarios`,
  `n_mat_piso_tierra`…), `n_tipo_viv_mediagua` (shacks), water source and sanitation (`n_serv_hig_*`,
  `n_fuente_agua_*`), `n_basura_*`;
  goods: `n_serv_compu`, `n_serv_internet_fija`, `n_internet`;
  tenure: `n_tenencia_*`; commuting mode `n_transporte_*`.
- **No income** (the Chilean census doesn't ask). Schooling + occupation + housing is the accepted substitute.
- **Protected, leave out:** `n_inmigrantes`, `n_nacionalidad`, `n_pueblos_orig`, `n_afrodescendencia`,
  `n_lengua_indigena`, `n_religion`, every `n_dificultad_*` and `n_discapacidad` (disability), marital status
  (`n_estcivcon_*`), age bands and `prom_edad`, `n_hombres`/`n_mujeres`, `n_jefatura_mujer`, `n_hog_60`,
  `n_hog_menores`, `n_hog_unipersonales`, `n_tipo_viv_indigena`.
- Block level also exists: `…/Datos_agregados/Base_manzana_entidad_CPV24.zip` (25.5 MB; verified by HEAD, not
  opened) and per commune `…/Datos_agregados/manzana_entidad/<CUT>_manzana_entidad_CPV24.xlsx`. Blocks are too
  small (and more cells suppressed): zones are the right level. Variable glossary:
  `…/Datos_agregados/diccionario_variables_glosas_censo2024.xlsx` (2.8 MB, downloaded, not read).
- **Licence (read on `https://www.ine.gob.cl/terminos-de-uso-y-licencia-de-datos-abiertos`): "Creative Commons
  Reconocimiento-CompartirIgual 4.0 Internacional", CC BY-SA 4.0.** Share-alike: what we derive from it (the
  index, the zone tiles) would have to be offered under the same licence. Flag for Andrew; under his standing
  decision it does not block use.

### Published index, as a check or a stopgap: ISMT (Observatorio de Ciudades UC)

- "Índice Socio Material y Territorial", 2022 method update on **2017 census** data. Keyless ArcGIS feature
  service (verified): `https://services9.arcgis.com/kKJR3Qt68ohAWuet/arcgis/rest/services/ISMT_2022_actualizado/FeatureServer`.
  Layer **20, `ismt_pais_zonas`: 4,846 urban census zones** (count verified), 2,000 a page, polygons in Web
  Mercator (EPSG:3857). Layer 0 is 9,270 rural localities; per-region layers too.
- Fields: `region`, `cod_region`, `provincia`, `comuna`, `cod_comuna`, `nombre`, `zona`, **`ismtpn`** (the zone's
  score), `Q1`…`Q5`, `Alto`/`Medio`/`Bajo`, `AB`/`C1`/`C2`/`C3`/`D`/`E` (counts of households in each
  socio-economic group), and the ingredients: `ind_hac`, `hacin_cri`/`hacin_med`/`hacin_no` (overcrowding),
  `alleg` (doubling-up), `escolar` (schooling of the household head), `mat_acept`/`mat_recup`/`mat_irrec`,
  `ind_mat` (dwelling materials). Four ingredients, **none protected**. Direction of `ismtpn` not checked
  (higher is believed to be better off).
- **Licence on the hub: CC BY-NC 4.0.** Its zones are the 2017 ones, which do not match the 2024 cartography.
  An R package (`ismtchile`, CRAN) reproduces the method, which could be re-run on 2024 data.
- The Ministry of Social Development's "Índice de Prioridad Social" is by commune, Santiago region only: too
  coarse. Not fetched.

### Boundaries: INE Cartografía Censo 2024

- National GeoPackage (verified by HEAD): `https://storage.googleapis.com/bktdescargascenso2024/Cartografia/GPKG/Cartografia_censo2024_Pais.zip`
  **765 MB**. GeoParquet `…/Cartografia/GEOPARQUET/Cartografia_censo2024_Pais.zip` (795 MB); file geodatabase
  `…/Cartografia/GDB/Cartografia_censo2024_Pais.gdb.zip`. Per region: `…/GPKG/Cartografia_censo2024_R01.zip` …
  `R16.zip` (note: the GDB and GeoParquet per-region names have an accent, `Cartograf%C3%ADa_censo2024_R01…`;
  the GPKG ones don't).
- **Downloaded region 15 (Arica y Parinacota, 4.7 MB zip → 9.2 MB .gpkg).** Layers: `Regional_CPV24`,
  `Provincial_CPV24`, `Comunal_CPV24`, `Distrital_CPV24`, **`Zonal_CPV24`** (72 here), `Localidades_CPV24`,
  `Entidades_CPV24`, `Aldeas_CPV24`, `Manzanas_CPV24` (3,377 here), `Limite_Urbano_CPV24`.
- `Zonal_CPV24`: multipolygons in geographic coordinates (extent in degrees; EPSG not read from the file,
  expected SIRGAS-Chile/WGS84), with `CUT`, `COD_DISTRITO`, `COD_ZONA`, `ID_ZONA` **and the census counts already
  attached** (`n_per`, `prom_escolaridad18`, …): for urban zones the geometry file alone may be enough. Rural
  rows join `Localidades_CPV24` on `ID_LOCALIDAD`. Join on `ID_ZONA` not verified row-for-row.
- Manual: `…/Datos_agregados/Manual_uso_cartografia_CPV2024.pdf` (not read).

## 2. Addresses

- **No open national address register.** (The census has an address frame, and a technical note
  `N4_Nota_Tecnica_Ajuste direcciones_CPV2024.pdf` is in the bucket, but no address file is published.)
- OSM addresses will be used. Completeness figure **not obtained** (taginfo refused). From general knowledge,
  Santiago and Concepción have had sizeable address imports and mapping; the rest is thin.
- OpenAddresses/Overture for Chile: not checked.

## 3. Postcodes

- Format: seven digits ("7500000", sometimes written "750-0000"). Rarely used: people give street, number and
  commune. Not worth a search scheme at first.
- GeoNames `https://download.geonames.org/export/zip/CL.zip` (verified, 10 kB): **346 rows, one code per
  commune** ("2340000 Valparaíso"). Truncated to commune level, CC BY 4.0. Correos de Chile's lookup is not open.

## 4. Public transport (GTFS)

- **Santiago: DTPM (Red Metropolitana de Movilidad), keyless.** Current file (verified, downloaded):
  `https://www.dtpm.cl/descargas/gtfs/GTFS_20261114_v2.zip` **12.8 MB**, valid 2026-11-14 to 2026-12-31
  (`feed_info`: version V171.20261114). The file name changes with each service plan (about every two months):
  read the link from `https://www.dtpm.cl/index.php/noticias/gtfs-vigente` each time (the Mobility Database's
  entry `mdb-3357` still points at `GTFS_20260704.zip`, which also still answers).
- Contents: agencies `RM` Red buses (415 routes), `M` Metro de Santiago (7 lines), `MT` EFE trains (2: Tren Nos
  and Rancagua services), `BAA` airport bus. Full `stop_times.txt` (51 MB) **plus** `frequencies.txt`; pathways
  and levels for stations. Licence not stated on the page (not found).
- Mobility Database: **11 Chilean GTFS entries: 2 active, 3 inactive, 6 deprecated.** The other active one is
  Temuco, a 2016 file on datos.gob.cl (`…/temuco24nov16.zip`): stale. Rancagua, Talca, a southern group: inactive.
- **Missing: Valparaíso (buses, the Tren Limache-Puerto), Concepción (buses, Biotrén), every other city, and
  intercity coaches.** One web search found only a 2019 Concepción file in a third-party catalogue and DTPR
  material aimed at operators. `datos.gob.cl`'s search API returned no results for "gtfs". So: public transport
  for Santiago only.
- FlixBus runs in Chile; feed not checked.

## 5. Homes

**Rung 1, an API:** Mercado Libre's `https://api.mercadolibre.com/sites/MLC/search?category=MLC1459&limit=2`
returned **403 `forbidden` keyless** (verified). Portal Inmobiliario is Mercado Libre's, so the same applies.

**Rung 2, portal pages (one request each, stopped at a refusal):**

| Portal | Result |
|---|---|
| Portal Inmobiliario (`portalinmobiliario.com`, the largest) | redirect to Mercado Libre's captcha wall |
| Yapo (`yapo.cl`) | 403, Cloudflare challenge |
| TocToc (`toctoc.com`) | **200**: `https://www.toctoc.com/resultados/mapa/arriendo/departamento/metropolitana/providencia/` returns a 100 kB shell (title "Busca y arriendo en mapa…"); a JavaScript app with reCAPTCHA loaded; its data endpoint (`https://www.toctoc.com/api…`) was not identified from the 180 kB bundle I read |
| Goplaceit (`goplaceit.com/cl/…`) | 200, a 5.7 kB app shell; nothing learnt |
| Económicos (El Mercurio classifieds) | 200, 183 kB of server-rendered listings (`https://www.economicos.cl/rm/departamento-en-arriendo`); no coordinates seen |
| Houm (`houm.com/cl/…`) | 404 on the guessed path; the site is a Next.js app; not pursued |

No keyless JSON endpoint was confirmed for Chile.

**Rung 3, a drawn area in a link:** none verified. TocToc's map has a draw tool (from memory) and its map route
`/resultados/mapa/<arriendo|compra>/<tipo>/<region>/<comuna>/` answers; whether the URL carries the drawn shape or
a `viewport` is **unverified**: check by hand.

**Rung 4, links:**
- TocToc map by commune (verified 200): `https://www.toctoc.com/resultados/mapa/arriendo/departamento/metropolitana/providencia/`
  (`compra` for sale; `casa` for houses).
- Portal Inmobiliario by commune: `https://www.portalinmobiliario.com/arriendo/departamento/providencia-metropolitana`
  (`/venta/…`): shape from memory, the fetch hit the captcha wall. Its map view is believed to take a box,
  `…/_DisplayType_M_item*location_lat:<south>*<north>,lon:<west>*<east>` (Mercado Libre's scheme): **unverified.**
- Yapo: `https://www.yapo.cl/region-metropolitana/arriendo-departamentos` (shape only; blocked).

**What to do:** check Portal Inmobiliario's and TocToc's map URLs by hand in a browser (settles rungs 3 and 4);
find TocToc's map data call in the browser's network panel (the most likely rung 2 source, since its pages
answer); decide whether to try Portal Inmobiliario through Firecrawl.

## 6. OSM specifics

- `admin_level` (OSM wiki table, read today): **4 regiones, 6 provincias, 8 comunas.** Nothing at 5, 7, 9, 10.
  Suggest `AdminAreas((4, 8), show_level=8 or 4, home="Chile")`: within a city people write the **commune**
  ("Av. Providencia 1234, Providencia, Santiago"), and for towns the region ("Pucón, Araucanía"). Greater
  Santiago is 30-odd communes with no single boundary at level 8: "Santiago" is both a commune and the city;
  check how `place=city` and the province/region resolve.
- Address style: **number after the street**: "Av. Providencia 1234, Providencia, Santiago"; flats "Depto. 502",
  "Of. 301"; "s/n"; rural "Parcela 12", "Km 5 Camino a …"; housing estates "Villa", "Población" (Pobl.),
  "Block 3 Depto 21".
- Street words: Avenida (Av., Avda.), Calle, Pasaje (Pje., Psje.), Camino, Carretera, Ruta (Ruta 5, Ruta 68),
  Autopista, Costanera, Paseo, Alameda, Diagonal, Circunvalación, Callejón, Pasarela, Plaza. Honorifics
  abbreviated: Pdte., Gral., Dr., Sta., Sto., Card., Alc.
- Speeds (Ley de Tránsito, from memory): urban **50** (since 2018), rural roads 100, two-or-more-lane
  motorways/autopistas 120; buses and trucks lower. `maxspeed` plain km/h; `CL:urban`/`CL:rural` exist but are
  uncommon. Not checked against the OSM wiki today.
- Time zones: `America/Santiago` (UTC-4, daylight saving UTC-3 roughly September to April);
  **`America/Punta_Arenas` (Magallanes, UTC-3 all year)**; Aysén moved to UTC-3 all year in 2025
  (`America/Coyhaique`, a new zone: needs a recent tz database); `Pacific/Easter` (outside the box).

## 7. Bounding box and sanity places

- Continental Chile with Chiloé and the southern archipelagos, without Easter Island, Juan Fernández and the
  Desventuradas: **[-76.0, -56.1, -66.3, -17.4]** (from knowledge). The box takes in a strip of Argentina and
  bits of Peru and Bolivia: clip to the country polygon (`make_area.py`) rather than the rectangle.
- Places: Santiago (-33.449, -70.669); Valparaíso (-33.047, -71.613); Pontificia Universidad Católica, Campus
  San Joaquín (-33.498, -70.612); Pucón, Araucanía (-39.272, -71.977), a small town; postcode 7500000
  (Providencia: GeoNames has it at commune level only).

## Not done

- The zone table's join to `Zonal_CPV24` not verified row-for-row; only region 15's cartography opened; the CRS
  code not read; national file not downloaded (765 MB).
- The variable glossary and the cartography manual not read; exact definitions (e.g. the denominators for
  `n_desocupado`, what `n_viv_hacinadas` counts) need it.
- ISMT's score direction and its relation to 2024 zones not checked; Índice de Prioridad Social not fetched.
- OSM address completeness: no figure. OpenAddresses/Overture not checked.
- Regional timetables: one search only; EFE's own feeds, Metro Valparaíso, Biotrén not looked for individually.
  DTPM's licence not found.
- Portals: nothing verified beyond the status codes above; no terms read; no URL template for a box verified.
- Speeds not confirmed against the OSM wiki.
