# Poland (`pl`): data sources, researched 2026-12-08 (third priority: less deep than ee and cz)

"Verified" = fetched in this session (curl HEAD/GET, HTTP range reads of zips, or WebFetch).
"Unverified" = memory or a search snippet only. What was not reached is listed at the end.

Overall: **medium to hard**. Addresses with postcodes are one open national file (8.65 million
points, big). Rail is one community GTFS; city transit is a patchwork of about 25 feeds with
gaps (Wrocław refused, Łódź not found). No published small-area index; the census grid has
population only, so the measure must be built from gmina/district statistics plus the Eurostat
grid's employment count. Homes: Otodom's pages are readable but its list has no coordinates
and its map box did not filter on the server; nothing bounding-box-shaped was confirmed.

## 1. Neighbourhood measure

**No official small-area deprivation index found** (not searched in depth: one search for GUS
grid/census downloads).

### 1a. GUS census 2021 (NSP 2021) 1 km grid: population only

- Publisher: Główny Urząd Statystyczny, INSPIRE "Population distribution" ATOM feed
  (verified): `https://geo.stat.gov.pl/atom-web/atom/PD` → dataset `PD.GRID.2021`.
- File (downloaded): `https://geo.stat.gov.pl/atom-web/download/?fileId=2795b7ed9098f86ab761352519ba1d85&name=GRID_NSP2021_RES.zip`
  23.5 MB zip (97 MB shapefile), EPSG:2180, **315,857 cells**. Columns: `CODE`
  (`CRS3035RES1000mN3431000E4595000`), `PL_CODE`, `RES` (residents), `RES_MALE`, `RES_FEM`,
  `RES_0_14`, `RES_15_64`, `RES_65_`. **No education, employment or income.** (The same feed
  also offers the cells as per-tile zips `StatisticalDistribution_GRID_N..E..zip`.)
- Rights as written in the feed: "Brak warunków dostępu i użytkowania; Brak ograniczeń w
  publicznym dostępie" (no conditions of access and use; no restrictions on public access).

### 1b. Eurostat Census 2021 grid, 1 km (adds the employed count)

- `https://gisco-services.ec.europa.eu/census/2021/Eurostat_Census-GRID_2021_V3.zip` (verified;
  columns, licence and how it was read: see
  `docs/research/2026-12-08-countries/ee.md` section 1a).
- Poland (my count): 314,181 cells, **197,439 populated**, population 37,092,675. `EMP`
  (employed) positive in 168,972 populated cells, **not available (-9999) in 28,320**, zero in
  147. Cell population: median 43, 90th percentile 293, max 26,043; 2,196 cells over 3,000
  people hold 13.4M (36%). Same cell ids as GUS's `CODE`.
- Usable: employment rate `EMP / Y_1564`. Leave out age, sex, birthplace (`NAT/EU_OTH/OTH`).

### 1c. GUS Local Data Bank (BDL): gmina and big-city district statistics

- API (verified, keyless for light use): `https://bdl.stat.gov.pl/api/v1/…`
  (`/subjects`, `/variables/search?name=…`, `/units?level=6&parent-id=…`, `/data/by-variable/<id>?unit-level=6&year=…`).
- Level 6 has **4,198 units**: gminas (with the urban and rural parts of mixed gminas) and
  city districts; Warsaw's 18 dzielnice are there (verified: `071412865058 Mokotów - district`,
  parent `071412865011`). Level 7 (statistical localities) exists for some census variables
  (a search for "bezrobotn" returned 589 variables, some at level 7, e.g. subject `P1950`
  "aktywni zawodowo bezrobotni").
- **Not done: choosing the variables.** Candidates to look up: registered unemployed as a share
  of working-age population (monthly/yearly, gmina), NSP 2021 education level, share of
  dwellings with bathroom/central heating, social assistance recipients, gmina own income per
  head (PIT share). Leave out: nationality/ethnicity, religion, language, age structure,
  disability, household type.
- Gminas are coarse in cities (Kraków, Łódź, Wrocław, Poznań, Gdańsk are one gmina each;
  whether BDL carries their old "delegatury" districts was not checked).
- Licence: not read (GUS data is generally free to reuse with the source named: unverified).

### Recommendation

Own index: gmina/district base from BDL (unemployment, education, housing standard, benefits),
refined inside cities by the Eurostat grid's employment rate. Honest about being one variable
below gmina level. Nothing published to validate against at small-area level.

### Boundaries

- Grid: no file needed (cell id gives the square), or the GUS shapefile above.
- **Census enumeration areas and statistical regions (BREC)**, GUS, yearly (verified HEAD 200):
  `https://geo.stat.gov.pl/atom-web/atom/SU` → `SU.BREC.2021`:
  `…/download/?fileId=c023afa3ae3a109ea6c41544bdb91a04&name=SU_BREC_2021_OBW.zip` (obwody
  spisowe, 205 MB) and `…fileId=66b1a03df03ad2f0db5eb77891dfe10a&name=SU_BREC_2021_REJ.zip`
  (rejony statystyczne, 124 MB); EPSG:2180, shapefile; editions for every year to 2026. Not
  opened. These are the natural small areas (a rejon holds up to about 2,700 people), **but no
  open statistics for them were found**, so they are only useful if GUS data per rejon turns up.
- Gmina / district polygons: PRG "jednostki administracyjne" (GUGiK; not fetched) or OSM
  (`admin_level` 7 gminas, 9 districts).

## 2. Addresses: PRG address points (GUGiK). Open, national, with postcodes.

- **Shapefile, whole country (verified by range reads): `https://opendata.geoportal.gov.pl/prg/adresy/PunktyAdresowe/POLSKA.zip`**
  565 MB zip (7.8 GB unzipped: the DBF alone is 7.08 GB because of wide text fields),
  Last-Modified 2026-12-07 (rebuilt often). Layers: `PRG_PunktyAdresowe_POLSKA` (**8,651,893
  points**), `PRG_Ulice_POLSKA` (streets), `PRG_Miejscowosci_POLSKA` (localities),
  `PRG_Place_POLSKA` (squares). The zip uses **Deflate64** for the big members: Python's
  `zipfile` cannot read them; `unzip`/`funzip`/7z can.
- Address point fields (DBF header read): `ID_IIP, NUMER_PORZ` (house number), **`KOD_POCZT`
  (postcode, "97-300")**, `DATA_NAD, NAZWA_ULC` (street name, without "ul."), `ID_ULIC,
  NAZWA_GMI` (gmina), `TERYT_GMI, NAZWA_MSC` (locality), `ID_SIMC`. Example: Rodzinna 4,
  97-300 Piotrków Trybunalski. Encoding UTF-8 (records decoded cleanly; `.cpg` not read).
- CRS: EPSG:2180 (PUWG 1992) in the GML; the shapefile's `.prj` not read (expected the same).
- **GML, per voivodeship in one zip: `https://opendata.geoportal.gov.pl/prg/adresy/PRG-punkty_adresowe.zip`**
  805 MB zip, 16 files (`16_opolskie_<date>.gml` 294 MB … `14_mazowieckie_….gml` 1.6 GB; 10.8 GB
  in all), schema `prgad` 1.0 (`AD_Miejscowosc`, `AD_Ulica`, `AD_PunktAdresowy` features);
  `gml:pos` is **northing then easting** in EPSG:2180 (e.g. `274352 391551`). The shapefile is
  the easier one.
- The directory `https://opendata.geoportal.gov.pl/prg/adresy/` itself returns 404 (no listing);
  per-voivodeship shapefile names were not found.
- Licence (geoportal.gov.pl, via search summary; page not opened): "Dane PRG są dostępne
  bezpłatnie i do dowolnego wykorzystania" (free, for any use).
- Completeness: unknown; PRG is fed by gminas and is known to have gaps and duplicates in some
  (unverified). 8.65M points for about 15M dwellings / 6.5M buildings looks plausible.
- Cost warning: 8.65M points is three times the Netherlands' BAG; check shard sizes and R2 budget.

## 3. Postcodes

- Format `NN-NNN` ("00-001"), before the town: "ul. Marszałkowska 12, 00-590 Warszawa".
- Poczta Polska's list is not open data, **but PRG carries `KOD_POCZT` on each address point**:
  build postcode centres from it (share of points with a code not measured).
- GeoNames `https://download.geonames.org/export/zip/PL.zip` (verified, 988 kB): 72,899 rows,
  **20,299 distinct full codes** (one row per code + locality). Usable as a fallback/cross-check.

## 4. Public transport (GTFS): no national feed

Rail (community, daily; verified HEAD 200):
- **`https://mkuran.pl/gtfs/polish_trains.zip`** (33.9 MB): PolRegio, PKP Intercity, Koleje
  Mazowieckie, SKM Trójmiasto, Koleje Śląskie, Koleje Dolnośląskie, Koleje Wielkopolskie, SKM
  Warszawa, ŁKA, Koleje Małopolskie, Arriva RP, RegioJet, Leo Express. Source: PKP PLK.
  Licence as written on `https://mkuran.pl/gtfs/`: "PKP PLK public sector data usage terms" and
  "Koleje Mazowieckie public sector data usage terms" (Polish; not read). The older per-operator
  files are gone (`polregio.zip` 404).
- `https://mkuran.pl/gtfs/wkd.zip` (0.5 MB, CC0).

Cities (all verified HEAD 200 unless said; keyless):

| City | URL | Size | Licence as stated |
|---|---|---|---|
| Warsaw ZTM (bus, tram, metro, SKM) | `https://mkuran.pl/gtfs/warsaw.zip` | 106.6 MB | ZTM Warszawa terms + ODbL shapes; show `attributions.txt` |
| Upper Silesia GZM (Katowice) | `https://mkuran.pl/gtfs/gzm.zip` (45.2 MB) or `https://github.com/gtfs-proxies/24-ZTM-Katowice/releases/latest/download/24-ZTM-Katowice.zip` (59.2 MB) | | CC BY 4.0 |
| Kraków | `https://gtfs.ztp.krakow.pl/GTFS_KRK_A.zip` (bus, 10.1 MB), `…/GTFS_KRK_T.zip` (tram, 5.0 MB), `…/GTFS_KRK_M.zip` (not checked) | | not read |
| Poznań | `https://www.ztm.poznan.pl/pl/dla-deweloperow/getGTFSFile` | 200, no length | not read |
| Szczecin | `https://www.zditm.szczecin.pl/storage/gtfs/gtfs.zip` | 5.3 MB | CC0 (Mobility Database) |
| Gdynia | `http://api.zdiz.gdynia.pl/pt/gtfs.zip` | 18.7 MB | CC BY (MDB) |
| Gdańsk | `https://ckan.multimediagdansk.pl/dataset/c24aa637-3619-4dc2-a171-a23eec8f2172/resource/30e783e4-2bec-4a7d-bb22-ee3e3b26ca96/download/gtfsgoogle.zip` | not checked | CC0 (MDB) |
| Lublin, Kielce, Bydgoszcz, Radom, Rzeszów, Toruń, Elbląg, Ełk, Wejherowo | `https://mkuran.pl/gtfs/<lublin|kielce|bydgoszcz|radom|rzeszow|torun|elblag|elk|wejherowo>.zip` | lublin 4.5 MB, kielce 5.3 MB checked | CC0 mostly; Rzeszów has its own attribution terms |
| Białystok | `https://komunikacja.bialystok.pl/cms/File/download/gtfs/google_transit.zip` | 4.2 MB | not read |
| **Wrocław** | `https://www.wroclaw.pl/open-data/87b09b32-…/OtwartyWroclaw_rozklad_jazdy_GTFS.zip` | **403** to curl | inactive in MDB |
| **Łódź** | none found (the old `przyjazdy.pl/latest/lodz.zip` is deprecated; only a suburban community feed on GitHub) | | |

- Mobility Database: 74 GTFS entries tagged PL, **36 active**, 18 inactive, 20 deprecated;
  biggest: Warsaw, Polish Trains, GZM, Kraków (three feeds), Poznań, the Tricity.
- Regional/rural buses (PKS): almost nothing (PKS Rzeszów has a feed). Expect rural gaps.
- mkuran.pl notes three feeds removed in October 2026 for failing to refresh: feeds here go stale.
- FlixBus: not checked.

## 5. Homes (probed lightly)

1. **API with a free tier: none known**; not searched.
2. **Portals**:
   - **Otodom** (the main one): search pages fetched with plain curl (three requests, all 200).
     URL: `https://www.otodom.pl/pl/wyniki/<wynajem|sprzedaz>/<mieszkanie|dom>/<voivodeship>/<powiat>/<gmina>/<city>`
     (e.g. `…/wynajem/mieszkanie/mazowieckie/warszawa/warszawa/warszawa`: 7,528 rentals;
     `…/cala-polska`: 25,680). `__NEXT_DATA__` → `props.pageProps.data.searchAds.items` (36 a
     page): id, title, slug, price, area, rooms, floor, `location.address.street.name`,
     `location.reverseGeocoding.locations` (voivodeship → district names), images; **no
     latitude/longitude in the list**; `searchAds.geometries` holds the searched place's polygon.
   - **A map box in the URL did not filter**: `…/cala-polska?viewType=map&mapBounds=50.075,19.96,50.045,19.91`
     is accepted (the page reports `urlViewType: map` and echoes `mapBounds`) but the embedded
     results were the whole country (25,679). The map's pins must come from a client-side
     (GraphQL) call that was not found; whether a browser honours `mapBounds` is **unverified**.
   - **OLX** `https://www.olx.pl/nieruchomosci/mieszkania/wynajem/warszawa/`: 200, 50 listing
     cards in the HTML; parameters for distance/map not examined.
   - Morizon, Gratka, Nieruchomosci-online: **not probed**.
3. **Drawn area in a link: not found** (Otodom has a draw tool in the browser, from memory:
   unverified; not testable without a browser).
4. **Rough links**: only the place-slug form is verified (above); it needs Otodom's own
   location slugs, not a latitude/longitude. No verified radius or box template. So today Poland
   would ship on the apology plus a slug link, unless the Otodom map call is worked out in a
   browser or a scraper of the per-place list (placed by street via PRG) is accepted.

## 6. OSM specifics

- Extract (verified): `https://download.geofabrik.de/europe/poland-latest.osm.pbf`, **2.13 GB** (2026-12-07).
  Geofabrik also has per-voivodeship extracts (not checked).
- `admin_level` (OSM wiki, verified): 2 country; **4 voivodeships (województwa)**; **6 powiats**
  (cities with powiat status have two relations); **7 gminas**; 8 cities, towns and villages;
  9 city districts (dzielnice); 10 hamlets (przysiółki); 11 neighbourhoods (osiedla). People
  write "Piaseczno, mazowieckie" or "…, powiat piaseczyński": show 4, with (4, 6) or (4, 7).
- Implied speeds (OSM wiki, verified): living street 20; **urban 50**; **rural 90**; rural dual
  carriageway 100; expressway (motorroad) 100 single / 120 dual carriageway; **motorway 140**.
  `maxspeed` values `PL:urban`, `PL:rural`, `PL:motorway`, `PL:living_street`: unverified.
- Time zone: Europe/Warsaw.
- Streets: the type word comes first and is usually abbreviated, **number after**: "ul.
  Marszałkowska 12", flat after a slash or "m.": "12/5", "12 m. 5". Words: `ulica` (ul.), `aleja`
  / `aleje` (al.), `plac` (pl.), `osiedle` (os.), `rondo`, `skwer`, `bulwar`, `rynek`,
  `droga`, `szosa`. PRG's `NAZWA_ULC` has the bare name ("Rodzinna"); OSM names often carry no
  "ulica" either, so "ul." must be droppable. Villages without streets: "Wierzbiec 12".
  Letters: ą ć ę ł ń ó ś ź ż (fold; ł → l). Country names to drop: Polska, Poland, PL.

## 7. Box and sanity places

- Box [west, south, east, north]: **[14.07, 49.00, 24.15, 54.85]** (from memory of the
  country's extremes; not computed).
- Places: Warszawa (52.230, 21.011); Kraków (50.062, 19.938); Uniwersytet Jagielloński (Gołębia
  24, Kraków; about 50.061, 19.933) or Uniwersytet Warszawski (Krakowskie Przedmieście 26/28);
  small town Kazimierz Dolny (51.322, 21.948); postcode 97-300 (Piotrków Trybunalski, seen in
  PRG) or 00-001 (Warszawa). Coordinates from memory.

## Not done (time)

- BDL: the variable ids for an index; whether delegatury of the other big cities are units.
- PRG: the shapefile was not downloaded (565 MB); only its DBF header and first records were
  read; share of points with a postcode, duplicates and gaps unmeasured; licence page not opened.
- GTFS: licences mostly taken from mkuran.pl and the Mobility Database rather than each agency;
  Wrocław (403), Łódź, Gdańsk's file, Kraków's third feed, PKS feeds and FlixBus unchecked.
- Homes: Otodom's map/pins call, OLX parameters, Morizon, Gratka; terms of use of any portal.
- No search for a published Polish deprivation index beyond the GUS sources above.
- BREC (rejony / obwody) files not opened; gmina boundary file not fetched.
