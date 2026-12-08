# Brazil (`br`): data sources, researched 2026-12-08

Done after Mexico, less thoroughly. "Verified" means fetched in this session with curl. Scratch files:
`docs/research/2026-12-08-countries/br/`.

**Overall: medium, and big.** Data is the best of the three (a full open address list with coordinates and
postcodes; census income by small area; a working keyless listings endpoint). The difficulty is size: 468,000
census sectors, 2.1 GB of OSM, about 5 GB of zipped addresses. No published small-area deprivation index that is
current: we would build our own from the 2022 census.

## Size, split, and where people are

Geofabrik (all verified by HEAD, dated 2026-12-07/08):

| Extract | URL | Size |
|---|---|---|
| Brazil | `https://download.geofabrik.de/south-america/brazil-latest.osm.pbf` | **2,112 MB** |
| Sudeste (SP, RJ, MG, ES) | `…/south-america/brazil/sudeste-latest.osm.pbf` | 865 MB |
| Nordeste | `…/brazil/nordeste-latest.osm.pbf` | 447 MB |
| Sul (PR, SC, RS) | `…/brazil/sul-latest.osm.pbf` | 433 MB |
| Centro-Oeste (DF, GO, MT, MS) | `…/brazil/centro-oeste-latest.osm.pbf` | 209 MB |
| Norte | `…/brazil/norte-latest.osm.pbf` | 162 MB |

- **Split it, by IBGE's five regions** (the Geofabrik extracts match them): `br-sudeste`, `br-sul`, `br-nordeste`,
  `br-centro-oeste`, `br-norte`. One country file is three times California's. Ship **Sudeste first** (about 85M
  people, 42% of the country, both biggest metros), then Sul.
- Metro areas (2022 census, from memory, not fetched): São Paulo (about 21M), Rio de Janeiro (12M), Belo
  Horizonte (5.7M), Brasília (4.2M), Porto Alegre (4.1M), Fortaleza (3.9M), Recife (3.8M), Salvador (3.4M),
  Curitiba (3.6M), Campinas (3.2M), Goiânia (2.6M), Manaus (2.3M), Belém (2.2M).

## 1. Neighbourhood measure

### No current published small-area index

- **IPEA's Índice de Vulnerabilidade Social (IVS)** and **Atlas Brasil's IDHM** exist for "Unidades de
  Desenvolvimento Humano" (UDHs) in about 20 metro regions, **from the 2010 census**. `https://ivs.ipea.gov.br/`
  answers but is a JavaScript app; the old spreadsheet page (`/index.php/pt/planilha`) is 404. **Download not
  found or verified.** Twelve to sixteen years old, metro areas only, and one of IVS's sixteen ingredients is
  households headed by women with young children (family status). Not recommended except as a check.

### Recommended: our own index from IBGE Censo 2022, "Agregados por Setores Censitários"

Publisher IBGE; everything on `https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/` (directory listings
verified). National CSVs, semicolon-separated, Latin-1, key **`CD_SETOR`** (15 digits; some end in a letter, e.g.
`530010805110090P`: keep as text). Suppressed cells are `X`.

| Table | URL (under `…/Censo_Demografico_2022/`) | Size | Use |
|---|---|---|---|
| **Income of the household head** (published 2026-05-08) | `Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/Agregados_por_setores_renda_responsavel_BR_20260508_csv.zip` | 8.9 MB (CSV 30.6 MB) | **downloaded.** `V06001` heads of household, `V06002` residents, `V06003` variance, **`V06004` mean monthly income of heads with income (R$)**, `V06005` variance, **`V06006` median**. 458,772 rows; 449,531 with a value, 9,241 suppressed. Mean across sectors: median R$2,103, 10th percentile R$1,072, 90th R$5,170 |
| Basic | `Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/Agregados_por_setores_basico_BR_20260520.zip` | 15 MB (CSV 141 MB) | **downloaded.** 468,099 sectors (354,965 urban, 112,031 rural). `v0001` people, `v0002`…`v0007` dwellings; names of municipality, district, bairro; `SITUACAO`, `AREA_KM2` |
| Dwelling characteristics 1, 2, 3 | `…/Agregados_por_Setor_csv/Agregados_por_setores_caracteristicas_domicilio1_BR_20261021.zip` (23 MB), `…domicilio2_BR_20250417.zip` (80 MB), `…domicilio3_BR_20250417.zip` (50 MB) | | not opened. From the dictionary: mains water (`V00111`), no bathroom or toilet (`V00238`), sewer connection (`V00309`…), rubbish collection, dwelling type, tenure |
| Literacy | `…/Agregados_por_Setor_csv/Agregados_por_setores_alfabetizacao_BR.zip` (name verified in the listing; not downloaded) | 136 MB | 362 variables, literacy by age band |
| Demography, deaths, kinship | `…demografia_BR.zip` (22 MB), `…obitos_BR.zip` (20 MB), `…parentesco_BR.zip` (60 MB) | | not needed |
| Colour or race; indigenous; quilombola | `…cor_ou_raca_BR.zip` and four more | | **protected: do not use** |
| Dictionary | `Agregados_por_Setores_Censitarios/dicionario_de_dados_agregados_por_setores_censitarios_20261113.xlsx` | | downloaded; 1,411 variables in the main sheet |

- A sound index: income (mean or median of household heads), adult illiteracy, no bathroom, no sewer or mains
  water, no rubbish collection. Standardise, equal weights, rank within the region (`acs.py` is the template).
  Income alone would already be a strong measure, and IBGE publishes it officially.
- **Protected, leave out:** colour or race, indigenous and quilombola tables; and inside the dwelling tables many
  variables are split by the head's colour/race or sex (e.g. `V00143`…`V00147`, `V00183`, `V00184`): use only the
  unsplit totals. Kinship (family status) and demography (age) are not needed.
- **Sector size:** median **414 people** (10th percentile 82, 90th 795), total 203,080,756. Smaller than the
  500-3,000 target, so ranks are noisy for the small ones and there are a lot of polygons: Sudeste alone is
  about 190,000 sectors (five times GB's zone count; expect a zones tileset of a few hundred MB per region
  unless simplified). Options: use sectors as they are; or aggregate to **bairro** where one exists (IBGE
  publishes the same tables by bairro, `Agregados_por_Bairro_csv/`, and income by bairro) which is the unit
  people know, but bairros exist only in some municipalities.
- Licence: IBGE's data is free to use with the source cited ("Fonte: IBGE, Censo Demográfico 2022"). I did not
  open IBGE's terms page in this session: wording unverified.
- Also on the FTP, not opened: `Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/`
  (street surroundings: paving, lighting, pavements, trees, open sewage, by sector) and
  `Favelas_e_comunidades_urbanas_*` (favela outlines and counts). Both are plausible neighbourhood criteria.

### Boundaries: IBGE "malha de setores censitários 2022, com atributos"

- `https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/malha_com_atributos/setores/gpkg/`
  - National: `BR/BR_setores_CD2022.gpkg`, **1.4 GB** (listing).
  - Per state: `UF/<UF>/<UF>_setores_CD2022.gpkg`, **not zipped** (a `.zip` URL returns a 196-byte error page).
    São Paulo 174 MB; Distrito Federal 6.1 MB (**downloaded**: 5,418 polygons).
  - Shapefiles under `…/setores/shp/`. Bairro, distrito and subdistrito layers alongside.
- Layer `<UF>_setores_CD2022`, polygons, **EPSG:4674 (SIRGAS 2000, geographic; treat as WGS84)**. Fields
  `CD_SETOR` (joins the tables), `SITUACAO`, `CD_SIT`, `CD_TIPO`, `AREA_KM2`, `CD_MUN`/`NM_MUN`, `CD_DIST`/
  `NM_DIST`, `CD_BAIRRO`/`NM_BAIRRO`, `CD_FCU`/`NM_FCU` (favela), `CD_CONCURB`…, and `v0001`…`v0007` (the basic
  counts are already in the geometry file).

## 2. Addresses: CNEFE 2022 (a full national address list, open)

- IBGE, "Cadastro Nacional de Endereços para Fins Estatísticos", Censo 2022.
  `https://ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF/<code>_<UF>.zip`
  (27 files, verified listing; also per municipality under `CSV/Municipio/`, and GeoJSON).
- Sizes zipped: SP 1.0 GB, MG 512 MB, BA 380 MB, RJ 322 MB, RS 236 MB, PR 231 MB, PE 144 MB, CE 132 MB, GO 115
  MB, SC 113 MB … AC 6.7 MB; **about 4.8 GB in all**. Sudeste: about 1.9 GB. Unzipped is roughly 12 times larger
  (DF: 19 MB → 236 MB).
- **Downloaded Distrito Federal (`53_DF.zip`): 1,318,887 rows.** Semicolon-separated, Latin-1, WGS84-compatible
  decimal degrees. Columns: `COD_UNICO_ENDERECO`, `COD_UF`, `COD_MUNICIPIO`, `COD_DISTRITO`, `COD_SUBDISTRITO`,
  `COD_SETOR`, `NUM_QUADRA`, `NUM_FACE`, **`CEP`** (8 digits, no hyphen), `DSC_LOCALIDADE` (bairro/locality),
  **`NOM_TIPO_SEGLOGR`** (street type: RUA, AVENIDA, EDF…), `NOM_TITULO_SEGLOGR` (title: DOUTOR, SANTA…),
  **`NOM_SEGLOGR`** (name), **`NUM_ENDERECO`** (0 with `DSC_MODIFICADOR` = `SN` means no number),
  `NOM_COMP_ELEM1`…`5`/`VAL_COMP_ELEM1`…`5` (complements: APARTAMENTO 4D, BLOCO, LOTE, QUADRA),
  **`LATITUDE`, `LONGITUDE`**, `NV_GEO_COORD`, `COD_ESPECIE`, `DSC_ESTABELECIMENTO`, …, `COD_TIPO_ESPECI`.
- `NV_GEO_COORD` (geocoding level): 1 = "Endereço - coordenada original do Censo 2022" (97.0% in DF: 1,278,702);
  2 to 6 are progressively coarser (37,982; 1,314; 837; 34; 18). Keep 1 and 2 (check the dictionary for 2).
- `COD_ESPECIE`: 1 = private dwelling (1,172,001 in DF); 6, 7, 8 and others are establishments, buildings under
  construction, etc. Every flat is its own row (same coordinates, different complement): deduplicate on street +
  number + point.
- National total: IBGE reports about 106.8 million addresses (from memory; not recounted).
- Dictionary: `…/Arquivos_CNEFE/CSV/Dicionario_CNEFE_Censo_2022.xls` (downloaded).
- A slimmer product with coordinates only: `…/Censo_Demografico_2022/Coordenadas_enderecos/UF/<code>_<UF>.zip`
  (SP 114 MB, MG 68 MB; no street names, so not useful for search).
- Licence: IBGE open data, cite the source (wording unverified, as above).
- This is both the address index and, with municipalities held out, the answer key.
- OSM addresses in Brazil are sparse by comparison (figure not obtained: taginfo refused).

## 3. Postcodes (CEP)

- Format: eight digits written **"01310-100"** (five, hyphen, three). In cities a CEP is one side of one street
  block; small towns have a single CEP ending "-000".
- **GeoNames is truncated for Brazil** (verified): `BR.zip` has only 5,525 rows, one "-000" code per
  municipality. Not usable beyond town level. Correios' own directory (DNE) is paid.
- **Build them from CNEFE**: every address row has its `CEP`, so the postcode point is the middle of its
  addresses, exactly as for the Netherlands. DF alone has 26,292 distinct CEPs.
- IBGE also publishes `…/Agregados_por_CEP/Agregados_por_CEP_CNEFE_Censo_2022.zip` (8.6 MB; counts per CEP, with
  a dictionary). Not opened; probably no coordinates.

## 4. Public transport (GTFS)

No national feed; no national passenger rail. Mobility Database: **19 Brazilian GTFS entries: 7 active, 5
inactive, 7 deprecated.** Verified today:

| Area | URL | Size | Notes |
|---|---|---|---|
| São Paulo city (SPTrans buses; metro and CPTM lines appear as 9 routes of type 1 and 7 of type 2) | `https://www.sptrans.com.br/umbraco/Surface/PerfilDesenvolvedor/BaixarGTFS?memberName=sptrans` | 14.3 MB | **keyless at this URL** (200, today's date), despite the developer site asking for registration. Mirror `https://files.mobilitydatabase.org/mdb-8/latest.zip` (identical size). **Frequency-based** (`frequencies.txt` 1.7 MB); calendar valid to 2027-07-01. 1,367 routes |
| Rio de Janeiro city (SMTR) | publisher URL `https://dados.mobilidade.rio/gtfs/schedule` **404**; mirror `https://files.mobilitydatabase.org/mdb-3721/latest.zip` | 25.3 MB | mirror dated 2026-11-27 |
| Belo Horizonte (BHTRANS) | `https://ckan.pbh.gov.br/dataset/af0c47bb-5a82-4ae1-874f-e45dea1397ff/resource/b2a9341e-4471-45cc-a8c0-11be805590bc/download/gtfsfiles.zip` | 3.8 MB | 200 after a redirect, dated 2026-12-07. A second BHTRANS entry (`…/77764a7e-…/gtfsfiles.zip`) did not answer; its mirror `mdb-9` is 46 MB from March 2026 |
| Curitiba (URBS) | `https://github.com/benaytms/urbs-gtfs/releases/download/latest/gtfs_curitiba.zip` | 11.5 MB | a volunteer's conversion, refreshed 2026-12-01 |
| Fortaleza metro (METROFOR) | `https://info.metrofor.ce.gov.br/gtfs_file` | 30 kB | rail only; Fortaleza's bus feed (Etufor) is "inactive" |
| Recife (Grande Recife) | `https://www.granderecife.pe.gov.br/gtfs/gtfs.zip` | | **no answer** from here; mirror `mdb-3704` exists (not checked) |

- **Missing or stale:** Porto Alegre (EPTC, "inactive"), **Brasília, Salvador, Campinas, Goiânia, Manaus, Belém:
  no feed in the catalogue.** São Paulo's **EMTU** (intercity metropolitan buses) and the Metrô/CPTM's own feeds:
  not found keyless (EMTU's is behind registration, from memory). Rio's metro, trains (SuperVia), ferries and
  intermunicipal buses are not in the city feed as far as I know: not checked.
- Coaches: FlixBus runs in Brazil; feed not checked.

## 5. Homes

**Rung 1, an API:** Mercado Livre's API is closed to keyless use (403 on the Mexican and Chilean sites today;
the Brazilian one, `MLB`, not tried separately). None other known.

**Rung 2, a search endpoint for a box: QuintoAndar works, keyless (verified with one request).**
- `POST https://apigw.prod.quintoandar.com.br/house-listing-search/v2/search/list`, JSON body with
  `filters.businessContext` (`RENT` or `SALE`), `filters.location.viewport` `{north, south, east, west}`,
  `filters.location.coordinate` `{lat, lng}`, `filters.location.countryCode: "BR"`, `pagination` `{pageSize,
  offset}`, `fields: [...]`. Headers used: a browser User-Agent, `Content-Type: application/json`, `Origin` and
  `Referer` of `https://www.quintoandar.com.br`.
- One request for Consolação, São Paulo (box -23.5615…-23.5441, -46.6633…-46.6389): **200**, `hits.total.value`
  **1,903**, 12 returned, each with `id`, `type`, `area`, `bedrooms`, `parkingSpaces`, `rent`, `totalCost`,
  `iptuPlusCondominium`, `salePrice`, `address` (street), `neighbourhood`, `city`, **`location {lat, lon}`**,
  `coverImage`, `forRent`, `forSale`. All twelve points were inside the box.
- The ordinary page also answers (200, `__NEXT_DATA__` with the listings and the viewport):
  `https://www.quintoandar.com.br/alugar/imovel/<bairro>-<cidade>-<uf>-brasil` (and `/comprar/imovel/…`).
- QuintoAndar is strongest for rentals in the big cities (São Paulo, Rio, Belo Horizonte, Porto Alegre, Curitiba,
  Brasília, Campinas…), thin elsewhere. Terms not read.
- **Chaves na Mão** also answered a plain request (200, 1.3 MB,
  `https://www.chavesnamao.com.br/apartamentos-para-alugar/sp-sao-paulo/consolacao/`; coordinates appear in the
  page). Not examined further.
- **Refused (one request each, stopped):** ZAP Imóveis page and its `glue-api.zapimoveis.com.br/v2/listings`
  (403, Cloudflare "Attention Required"), VivaReal (403, same), OLX (403), Imovelweb (403, Cloudflare challenge),
  Loft (403 "Verificação de Segurança"), Mercado Livre Imóveis (captcha wall). So the lead about ZAP's glue API
  taking a viewport could not be confirmed from here.

**Rung 3, a drawn area in a link:** none verified. QuintoAndar's site has no polygon in its URL as far as seen.

**Rung 4, links (unverified unless said):**
- QuintoAndar by place: `https://www.quintoandar.com.br/alugar/imovel/consolacao-sao-paulo-sp-brasil` (verified
  200; the slug is bairro-city-state). Whether a URL can carry a viewport was not found.
- ZAP and VivaReal by place: `https://www.zapimoveis.com.br/aluguel/apartamentos/sp+sao-paulo+centro+consolacao/`,
  `https://www.vivareal.com.br/aluguel/sp/sao-paulo/centro/consolacao/apartamento_residencial/` (shapes from
  memory; both returned the block page).
- Mercado Livre map view: `https://imoveis.mercadolivre.com.br/aluguel/_DisplayType_M_item*location_lat:<s>*<n>,lon:<w>*<e>`
  (from memory, **unverified**).

**What to do:** a QuintoAndar adapter in the listings service (the homes.co.nz pattern: POST a box, clip to the
polygon) covers rent and sale in the metros; then ask Andrew whether to try ZAP/VivaReal through Firecrawl for
breadth, and to check the ZAP and Mercado Livre map URLs by hand.

## 6. OSM specifics

- `admin_level` (OSM wiki table, read today, but the page's columns came through flattened, so the level numbers
  below are from the brief and general knowledge): 3 regions (Sul, Sudeste…), **4 states and the Distrito
  Federal**, 5 intermediate regions / mesoregions / metropolitan regions, 6 immediate regions, 7 microregions (?),
  **8 municipalities** (and Brasília's administrative regions), 9 districts and sub-prefectures, 10 bairros and
  subdistritos. Suggest `AdminAreas((4, 8), show_level=4, home="Brasil")`: people write "Campinas, SP" or
  "Campinas - SP" (the two-letter state code is `ISO3166-2`'s suffix, already handled as an alternative name).
  Bairros (10) matter for search.
- Address style: **number after the street, bairro after a hyphen**: "Rua Augusta, 123 - Consolação, São Paulo -
  SP, 01305-000". Also "Av. Paulista, 1578, apto 42", "s/n", "km 12". Brasília is different: "SQN 308 Bloco A",
  "QI 23 Lote 5", "CLN 110" (CNEFE shows these as street names, e.g. type `EDF`).
- Street words: Rua (R.), Avenida (Av.), Travessa (Tv., Trav.), Alameda (Al.), Praça (Pç., Pça.), Estrada
  (Estr.), Rodovia (Rod.), Largo (Lgo.), Viela, Beco, Ladeira (Ld.), Passagem, Via, Servidão (Santa Catarina),
  Quadra (Q., Qd.), Conjunto (Cj.), Lote (Lt.), Bloco (Bl.), Setor. Titles inside names are abbreviated: Dr.,
  Prof., Eng., Pres., Gov., Mal., Gen., Cel., Sta., Sto., N. Sra. CNEFE spells types and titles out in separate
  columns, in capitals, without accents in some states: fold accents.
- Speeds (Código de Trânsito Brasileiro art. 61, from memory): urban: local 30, collector 40, arterial 60,
  "trânsito rápido" 80; rural roads: single carriageway 100 (cars), dual 110; unpaved 60. `maxspeed` plain
  numbers in km/h; `BR:urban`/`BR:rural` are used a little.
- Time zones: `America/Sao_Paulo` (UTC-3: Sudeste, Sul, Goiás, DF, most of Nordeste, with the Nordeste states
  under `America/Bahia`, `America/Recife`, `America/Fortaleza`, `America/Maceio`, `America/Belem`, all UTC-3);
  UTC-4: `America/Manaus`, `America/Cuiaba`, `America/Campo_Grande`, `America/Porto_Velho`, `America/Boa_Vista`;
  UTC-5: `America/Rio_Branco`; UTC-2: `America/Noronha`. No daylight saving since 2019.

## 7. Bounding box and sanity places

- Whole country, mainland and coastal islands, without Fernando de Noronha and Trindade:
  **[-74.0, -33.8, -34.7, 5.3]** (from knowledge). Sudeste alone: about [-51.1, -25.4, -39.6, -14.2].
- Places: São Paulo (-23.550, -46.633); Rio de Janeiro (-22.907, -43.173); Universidade de São Paulo, Cidade
  Universitária (-23.561, -46.731); Paraty, RJ (-23.218, -44.713), a small town; postcode 01310-100 (Avenida
  Paulista, about -23.565, -46.652).

## Not done

- IVS and Atlas Brasil downloads: not found; not verified.
- IBGE's licence wording: not read.
- Dwelling and literacy tables: not opened (variables taken from the dictionary).
- CNEFE row total and `NV_GEO_COORD` level meanings beyond level 1: not checked. Only DF downloaded.
- OSM address completeness: no figure.
- GTFS for Porto Alegre, Brasília, Salvador, EMTU, Metrô/CPTM, SuperVia, Recife: not found or not answering;
  only one catalogue searched. Feed contents checked for São Paulo only.
- ZAP/VivaReal/OLX/Imovelweb endpoints: refused at the first request; nothing learnt about their parameters.
  QuintoAndar's terms, rate limits and sale-side coverage: not checked (one rental request only).
- Speeds and `admin_level` numbers not confirmed against the OSM wiki.
