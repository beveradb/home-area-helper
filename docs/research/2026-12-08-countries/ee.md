# Estonia (`ee`): data sources, researched 2026-12-08

Everything marked "verified" was fetched in this session with curl (HEAD or GET) or WebFetch.
"Unverified" means from memory or a search snippet only.

Overall: **medium**. Addresses, postcodes, transit and OSM are as easy as any country (one
national file each, no keys). The neighbourhood measure is the weak spot: Estonia publishes no
deprivation index and no socio-economic census table below municipality / Tallinn city district;
the only fine-grained socio-economic figure is the employed count on Eurostat's 1 km census grid.
Homes: all three portals bot-check plain requests, but City24 runs an official keyless MCP
endpoint that returns listings by place name.

## 1. Neighbourhood measure

**No published small-area deprivation index was found** (one search for an index at settlement
unit / "asum" level: nothing; Statistics Estonia's poverty tables are survey-based, county level).

What exists, best first:

### 1a. Eurostat Census 2021 grid, 1 km (the only sub-municipal socio-economic source)

- Publisher: Eurostat GISCO, from Statistics Estonia's register-based census (31 Dec 2021).
- URL (verified, HEAD 200): `https://gisco-services.ec.europa.eu/census/2021/Eurostat_Census-GRID_2021_V3.zip`
  (V3, 2026-05-30). The zip holds `ESTAT_Census_2021_V3.csv` (340 MB, 49 MB compressed),
  `.parquet` (76 MB), `.gpkg` (1.3 GB), tiffs, and `ESTAT_Census_2021_country.csv.zip` (raw
  per-country CSVs). I read the CSV by HTTP range requests without downloading the whole zip
  (script: `docs/research/2026-12-08-countries/common/rzip.py`).
- CRS: ETRS89-LAEA (EPSG:3035); the cell id encodes its corner
  (`CRS3035RES1000mN4285000E5160000`), so no boundary file is needed: build the squares from the id.
- Columns (from the zip's `read.me`, verified): `GRD_ID, T, M, F, Y_LT15, Y_1564, Y_GE65, EMP, NAT,
  EU_OTH, OTH, SAME, CHG_IN, CHG_OUT, LAND_SURFACE, POPULATED, CNTR_ID`. `-8888` confidential,
  `-9999` not available.
- Estonia (my count, `CNTR_ID` contains `EE`): 47,400 cells, **16,530 populated**, population
  1,333,711. `EMP` is positive in 12,167 populated cells, 0 in 4,326 (tiny cells; disclosure
  control), not available in 37. Cell population: median 9, 90th percentile 66, max 17,429;
  only 839 cells have 200+ people; 85 cells over 3,000 people hold 544,263 people (41%).
  So the grid is too fine in the countryside (needs aggregating or a population floor) and
  coarse in Tallinn's densest blocks (Lasnamäe, Mustamäe cells of 10,000+).
- Usable ingredient: **employment rate = EMP / Y_1564** (higher = better off). That is one
  domain only. `Y_*` (age), `NAT/EU_OTH/OTH` (country of birth: immigration) and `M/F` are
  protected characteristics: **leave out**. `SAME/CHG_IN/CHG_OUT` (moved in the last year) is
  not a deprivation measure.
- Licence (read.me, verified): "Copyright European Union 2026. The source needs to be indicated
  and when re-use involves modifications to the data or text, this must be stated clearly."
- Comes as counts, not ranks: we would rank it ourselves.

### 1b. Statistics Estonia census 2021 tables, municipality + city district (too coarse alone)

- API (PxWeb, keyless, verified): `https://andmed.stat.ee/api/v1/en/stat/rahvaloendus/rel2021/<folder>/<table>`
  (GET for metadata, POST a JSON query for data; I listed all 139 tables of the 2021 census).
- "Place of residence (administrative unit)" has 245 values: country, counties, the 79
  municipalities, **Tallinn's 8 city districts** (Haabersti, Kesklinn, Kristiine, Lasnamäe,
  Mustamäe, Nõmme, Pirita, Põhja-Tallinn) and Kohtla-Järve's 5. Tartu (97,000) is one unit.
- Clean tables at that level:
  - `haridus/RL21302.px` educational attainment (15+): basic or less / secondary / tertiary (16 categories).
  - `rahvastiku-majanduslik-aktiivsus/majanduslik-aktiivsus-elatusallikad/RL21132.px` activity status: employed, **unemployed**, inactive.
  - `…/RL21142.px` main source of subsistence: wages, pension, **support/benefit**, maintained by others.
  - `elamistingimused/RL21803.PX` tenure (owner / tenant) by dwelling type; `eluruumid/RL21217.px` dwellings by comfort characteristics.
  - `tervis/RL21601.px`, `RL21611.px` long-term illness and activity limitation: **disability: leave out**.
- The only table at settlement level (4,705 settlement units) is population by sex and age
  (`rahvastiku_paiknemine/elukoht-ja-soo-vanusjaotus/RL21003.px`) and `RL21004` (share of
  Estonians: ethnicity, **leave out**). Education, employment and income are **not** published
  per settlement unit. Tables titled "(settlement region)" mean the urban/town/rural classes,
  not places. Many census tables cross with ethnic nationality, mother tongue, citizenship,
  religion: never use those.
- No income table in the census at all (income is in the wage statistics, municipality level; not checked further).
- Licence (footer of andmed.stat.ee, verified): "Statistics Estonia's open data can be shared
  under Creative Commons (CC) licence BY-SA 4.0". Note the share-alike.

### 1c. Statistics Estonia's own 1 km population grid: population only

- `https://www.stat.ee/sites/default/files/2026-06/2026_3301.zip` (verified HEAD 200, 1.35 MB;
  the 2025 file I opened: `https://www.stat.ee/sites/default/files/2025-10/2025_3301_0.zip`,
  1.34 MB, shapefile + CSV, EPSG:3301, 45,668 cells). Columns: `GRD_INSPIR, RAHVAARV, MEHED,
  NAISED, KUNI_18, Q_18-64, Q_65_VANEM` (total, men, women, three ages). No socio-economic field.
  Useful only as a fresher population weight.
- Statistics Estonia's old map application (which had more grid layers) is closed:
  `https://estat.stat.ee/StatistikaKaart/VKR` redirects to a notice "Statistikaamet sulgeb
  kaardirakenduse"; the replacement is on the Land Board's X-GIS
  (`https://xgis.maaamet.ee/xgis2/page/app/statistika`, not explored: a viewer, not a download).

### Recommendation

Build an own index. Two honest options:
1. **Grid employment rate** (1a) as the neighbourhood measure, on cells aggregated to a
   population floor (e.g. merge 1 km cells into their settlement unit where the unit has fewer
   than ~300 people; keep the cells inside towns). One ingredient; say so.
2. **Blend**: the municipality / city-district index from 1b (education, unemployment, benefit
   dependence, renting: the `acs.py` recipe) as the base, modulated inside each municipality by
   the grid employment rate. More defensible than one variable, but two geographies.
Either way there is nothing published to validate against; and it must not be given another
index's name. Crime and schools: nothing small-area found (not searched in depth).

### Boundaries (all verified by download; EPSG:3301 L-EST97; Statistics Estonia, CC BY-SA 4.0)

| File | URL | Size | Features | Join columns |
|---|---|---|---|---|
| Settlement units 2021 | `https://www.stat.ee/sites/default/files/2023-04/SA_ASULAD_2021.zip` | 16.6 MB | 4,712 polygons | `AKOOD` (4-digit EHAK settlement code, as in RL21003 "9588 Võrusoo village"), `ANIMI`, `TYYP`, `OKOOD/ONIMI` (municipality), `MKOOD/MNIMI` (county), `Nimi_et`, `Nimi_en` |
| Administrative units 2021 | `https://www.stat.ee/sites/default/files/2023-04/SA_HALDUSYKSUSED_2021.zip` | 12.5 MB | 127 (counties, municipalities, city districts) | `AKOOD`, `OKOOD`, `MKOOD`, `Nimi_et` (the census guide says join tables on `Nimi_et`) |
| "Paikkonnad" (built-up localities) | `https://www.stat.ee/sites/default/files/2023-04/SA_PAIKKONNAD_2021.zip` | 10.8 MB | 355 | `SKOOD`, `ELANIKKE` (residents), `ELUHOONEID` |
| Settlement regions | `https://www.stat.ee/sites/default/files/2023-04/SA_ASUTUSPIIRKONNAD_2021.zip` | 22.1 MB | 53 | `YKOOD`, `TYYP` |
| Tallinn "asum" sub-districts etc. | `https://aks.geoportaal.ee/aks-open-api/public/ruumiandmed/mitteametlikud_piirkonnad.shp.zip` (Land Board, "Unofficial areas") | 3.9 MB | 301 | `nimi` ("Lilleküla asum"), `aadress` (its district), `liik_nimi` |
| Current settlement cover (EHAK) | `https://aks.geoportaal.ee/aks-open-api/public/ruumiandmed/ehak_kate.shp.zip` | 8.9 MB | not opened | Land Board, refreshed daily |

## 2. Addresses: ADS (Aadressiandmete süsteem), the national register. Excellent.

- Publisher: Maa- ja Ruumiamet (Land and Spatial Development Board; until 2025 Maa-amet).
- The old page `https://xgis.maaamet.ee/adsavalik/extracts` now 301s to a new app,
  `https://aks.geoportaal.ee/aks` (a JavaScript app). Its public API (found in its bundle, verified):
  - list of extracts: `https://aks.geoportaal.ee/aks-open-api/public/valjav6te` (JSON, send
    `Accept: application/json`; 792 entries: each extract nationally and per municipality, with
    `fail` (file name), `suurus` (bytes), `arv` (rows), `stampcre`, and the column list in `struktuur`);
  - a file: `https://aks.geoportaal.ee/aks-open-api/public/valjav6te/<fail>`;
  - shapefiles: `…/public/ruumiandmed` (list) and `…/public/ruumiandmed/<fail>`.
  File names carry the build time, so **read the list first** each time (monthly: "CSV extracts
  are produced once in every 30 days").
- The files that matter (national, as of the 2026-11-20 build):
  - **Extract 17 "Valid addresses with postal code"**: `vv17_20261120_004740.zip`, 29.7 MB zip /
    153 MB CSV, **1,375,834 rows** (downloaded and read). Semicolon-separated, UTF-8 with BOM,
    quoted text. Columns: `adr_id; sihtnumber; lahiaadress; taisaadress; viitepunkt_x; viitepunkt_y`.
    `sihtnumber` = postcode; `lahiaadress` = short address ("Uus tn 15"); `taisaadress` = full
    ("Harju maakond, Tallinn, Kesklinna linnaosa, Uus tn 15"). **Careful: `viitepunkt_x` is the
    northing (7 digits, e.g. 6589698) and `viitepunkt_y` the easting (6 digits, 542868)**: the
    file's own description has them the other way round. Every row has coordinates. Includes
    land parcels with names ("Rava metskond 146"), not only buildings.
  - **Extract 1 "Active address objects with addresses"**: `vv1_20261120_014336.zip`, 239.7 MB
    zip (HEAD 200, not downloaded), 2,455,286 rows. Adds `adob_liik` (object type: building,
    building part/flat, cadastral parcel…), `hoone_oid` (the building a flat is in), and the
    address split into 8 levels `tase1_…tase8_` (`_kood`, `_nimetus`, `_nimetus_liigiga`: county,
    municipality, settlement/district, small place, street, name, number, flat). Use this to keep
    buildings only and to get street and number as fields.
  - Extract 5 "Active address objects" (90 MB, 2,445,433 rows, one row per object), 9 (with
    history, 182 MB), 12 (components), 20 (place-name objects with points: 365,997, a non-OSM
    gazetteer for an answer key), 18 (17,172 points of interest).
- CRS: L-EST97, EPSG:3301.
- Licence (Land Board address-data page, WebFetch): "ADS data is open data, so there is no
  license agreement"; they ask to be named as the provider of Estonian address data. (Their
  general open-data licence, `https://geoportaal.maaruum.ee/opendata-licence`, a PDF dated
  2025-01-01, asks for credit with the data's date; read through a search summary only.)
- Hold-out for an answer key: per-municipality files exist for every extract (`…_784.zip` is
  Tallinn, `_793` Tartu linn): hold out two municipalities, as nl does.
- Estonian addresses in OSM were imported from ADS (OSM wiki "Address data import from ADS",
  search only), so OSM is not independent of it.

## 3. Postcodes

- Format: 5 digits ("10111"), written before the town: "Narva mnt 5, 10117 Tallinn".
- **Use ADS extract 17**: 5,436 distinct postcodes over 1.38M addresses; take the middle of each
  code's addresses (the `build_nl_postcodes` approach). 10111 → 1,886 addresses, centre
  59.437, 24.740 (Tallinn old town); 51003 → 2,181 (Tartu, Raekoja plats); 67404 → 566 (Otepää).
- GeoNames `https://download.geonames.org/export/zip/EE.zip` (verified, 110 kB): 5,398 rows,
  5,293 distinct full 5-digit codes. Fine as a cross-check; not needed.
- Omniva's own postcode file: not looked for.

## 4. Public transport (GTFS): one national feed, keyless

- **The lead URL is dead**: `https://peatus.ee/gtfs/gtfs.zip` now 302s to
  `/reitti/gtfs/gtfs.zip`, which returns a 1.3 kB HTML page (Mobility Database marks that feed,
  mdb-1095, deprecated).
- **Current national feed (verified, downloaded): `https://eu-gtfs.remix.com/estonia_unified_gtfs.zip`**
  (mdb-3235), 49.3 MB zip, rebuilt daily (Last-Modified 2026-12-07). `feed_info`: publisher
  "Regionaal- ja Põllumajandusministeerium" (agri.ee), contact peatus@agri.ee. 63 agencies,
  2,377 routes (2,331 bus, 27 rail, 11 ferry, 6 tram, 2 other), 18,299 stops, timezone
  Europe/Tallinn, calendars to 2027 and beyond. stop_times 161 MB, shapes 166 MB unzipped.
  It includes Tallinn's city transport (agency "Tallinna…" present) and rail (27 route_type 2
  routes; the agency name isn't literally "Elron" in the unified file: check the name at build).
- The same host has the parts, all keyless (verified HEAD 200): `…/elron.zip` (1.3 MB, trains),
  `…/tallinn.zip` (5.5 MB), `…/kaugliinid.zip` (6.1 MB, long-distance coaches), and per-county
  files (`harjumaa.zip`, `tartu.zip`, `parnu.zip`, `saaremaa.zip`, `tslaevad.zip` ferries, …).
  Use the unified file only (the parts would duplicate it).
- Mobility Database: 29 feeds tagged EE, 27 active; 25 of them are these remix.com files, the
  others are Latvian feeds that cross the border (`vivi.lv`, a community Latvia feed).
- Licence: the ministry's page
  (`https://agri.ee/regionaalareng-uhistransport/uhistransport-ja-reisimine/uhistranspordiregistri-avaandmed`,
  WebFetch) names no licence; it says "Avaandmed on kasutamiseks vabalt kättesaadavad kõigile
  huvilistele" (open data freely available to anyone) and that requests are not registered. No
  key or registration.
- Coaches: Lux Express and domestic long-distance lines are in `kaugliinid`; FlixBus's own feed
  not checked.

## 5. Homes

Rung by rung:

1. **API: yes, of a kind. City24 runs an official public MCP server**, `https://mcp.city24.ee/_mcp`
   (streamable HTTP, JSON-RPC; **no key, no login**; verified: `initialize`, `tools/list` and one
   `tools/call`). Server info: "city24_mcp 1.0.0: Search City24 real estate listings". One tool,
   `search-listings`: required `unitType` (Apartment, House, Land, Commercial, Garage) and
   `transactionType` (sale, rent); optional `priceMin/Max`, `roomCount` (1…5+), `areaMin/Max`,
   `floorMin/Max`, `projectType`, `lotAreaMin/Max`, and **`locationName`** ("the lowest available
   level: street, district, or city"). One call (rent, Apartment, "Kalamaja") returned 50
   listings, each `{id, title ("Kotzebue tn, Põhja-Tallinna linnaosa, Tallinn"), unitType,
   transactionType, price, currency, url (https://www.city24.ee/real-estate/<id>), image}`.
   **Limits: no coordinates, no house number, no bounding box or polygon, no paging parameter,
   50 results.** To use it for a drawn area: query the settlement units / city districts / asum
   names the area covers (from ADS), place each result at its street (ADS has street geometry:
   `liikluspind.shp.zip`, 5.3 MB) and keep those inside the polygon. Its terms of use were not
   found (the site itself is behind a bot check); ask the owner before relying on it.
2. **Scraping the portals: all three refuse plain requests** (each tried once or twice with
   curl and a browser User-Agent, then stopped):
   - `kv.ee` (the largest): **403**, a 1.2 MB bot-check page ("Vabandame, meie süsteem tuvastas
     võimaliku tõrke teie veebilehitsejas"), even for `/robots.txt`.
   - `city24.ee` and its JSON API `api.city24.ee/et_EE/search/realties?…`: **403**, Cloudflare
     managed challenge. (Third-party scraper listings say that API returns up to 500 listings a
     page with latitude and longitude; unverified, and blocked for us.)
   - `kinnisvara24.ee`: home page **403** "Just a moment..." (Cloudflare); its `robots.txt` is
     served and disallows price-filtered URLs and `/kuulutuste-andmed`.
   Getting further needs the owner's yes to the listings service's transports (as for Funda).
3. **Drawn area in a URL: unknown.** None of the sites could be loaded, so their map-search
   parameters could not be read. To check by hand in a normal browser: kv.ee's map search
   ("kaardiotsing") and city24's map view.
4. **Rough links: none verified.** I could not fetch any portal page, so I am not giving URL
   templates as fact. Leads to test by hand: `https://www.kv.ee/search?deal_type=<1 sale|2 rent>&county=<id>&parish=<id>`
   (from memory; unverified), `https://www.city24.ee/real-estate/<id>` (listing page, from the
   MCP results; real). Until one is tested, the fallback is the City24 MCP route or the apology.

## 6. OSM specifics

- Extract (verified): `https://download.geofabrik.de/europe/estonia-latest.osm.pbf`, 125.0 MB (2026-12-07).
- `admin_level` (OSM wiki table, verified; the Estonian row is marked "proposed"): 2 country;
  **6 counties (maakonnad)**; **7 municipalities (vallad, linnad)**; 8 Tallinn and Kohtla-Järve
  as settlement units; **9 settlement units (külad, alevikud, alevid, linnad) and city districts
  (linnaosad)**; 10 sub-districts (asumid) in Tallinn. People write "Otepää, Valga maakond" or
  "…, Valgamaa": show level 6; use (6, 7). ADS full addresses run county, municipality,
  settlement, street + number.
- Implied speeds (OSM wiki "Default speed limits", verified): living street 20; **urban 50**;
  **rural 90**. No motorways in law; dual carriageways are signed 110 in summer (the lead's 110
  is a signed limit, not a default). `maxspeed` conventions `EE:urban` / `EE:rural`: unverified
  (not looked up in taginfo).
- Time zone: Europe/Tallinn (also in the GTFS).
- Street words, type after the name, **number after the street**: "Narva mnt 5", "Uus tn 15",
  flat after a hyphen "Raekoja plats 2-3". Seen in ADS: `tn` (tänav, street), `tee` (road),
  `mnt` (maantee, highway), `pst` (puiestee, avenue), `plats` (square); also `põik` (lane),
  `väljak` (square), `allee` (unverified in the data, common). Villages often have a farm name
  and no street ("Kapu küla, Mastialuse"). Place types: `küla`, `alevik`, `alev`, `linn`,
  `vald`, `maakond`, `linnaosa`. Country names to drop: Eesti, Estonia, EE.
- Letters: õ ä ö ü š ž (fold as usual).

## 7. Box and sanity places

- Box [west, south, east, north]: **[21.66, 57.47, 28.28, 59.84]** (the corners of Statistics
  Estonia's national grid extent, converted from EPSG:3301 with gdaltransform; takes in Saaremaa,
  Hiiumaa and the small islands).
- Places: Tallinn (59.437, 24.745); Tartu (58.378, 26.729); University of Tartu main building
  (Ülikooli 18, Tartu; about 58.381, 26.720) or TalTech (Ehitajate tee 5, Tallinn; about 59.395,
  24.672); small town Otepää (58.058, 26.497; postcode 67404); postcode 10111 (Tallinn old
  town, centre of its 1,886 ADS addresses: 59.437, 24.740). City coordinates from memory; the
  postcode centre computed from ADS.

## Not done / open

- Terms of City24's MCP endpoint; portal URL templates (sites blocked).
- Whether Statistics Estonia sells or publishes finer socio-economic grids on request.
- `EE:urban`-style tags; Omniva postcode file; FlixBus feed; Statistics Estonia wage data by municipality.
- ADS extract 1 (240 MB) was not downloaded: its columns are from the API's own description.
