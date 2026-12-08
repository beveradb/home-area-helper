# Norway (`no`): data sources, researched 2026-12-08

Everything below was fetched in this session unless marked **unverified**. Probes used plain
`curl` with a generic User-Agent. Small evidence files are in
`docs/research/2026-12-08-countries/no/` (SSB and FHI query results, GeoNames, Bring).

Overall: **medium**. Addresses, postcodes, boundaries, GTFS and homes are all easy (open, keyless,
one file each; Finn.no takes a drawn polygon in its URL and serves listings with coordinates to
plain curl). The neighbourhood measure is the hard part: no deprivation index exists, and the only
national small-area socio-economic figure that is open is median household income per delområde.

## 1. Neighbourhood measure

There is **no official small-area deprivation index** for Norway. What is open:

### 1a. Recommended now: SSB table 06944, median household income per delområde (national)

- Publisher: Statistisk sentralbyrå (SSB). Table `06944` "Inntekt for husholdninger, etter
  husholdningstype. Antall og median. Delområder (K) (B) 2005 - 2024", updated 2026-01-16.
- API (keyless PxWebApi v0): metadata `GET https://data.ssb.no/api/v0/no/table/06944`, data
  `POST` to the same URL. Verified query (203 kB JSON-stat2 answer, saved as `06944_2024.json`):
  `{"query":[{"code":"Region","selection":{"filter":"all","values":["*"]}},{"code":"HusholdType","selection":{"filter":"item","values":["0000"]}},{"code":"ContentsCode","selection":{"filter":"item","values":["InntSkatt","AntallHushold"]}},{"code":"Tid","selection":{"filter":"item","values":["2024"]}}],"response":{"format":"json-stat2"}}`
  (a `????????` wildcard is refused with "Parameter error": ask for `*` and keep the 8-character codes).
- Variables: `Region` (3,283 codes: 1 country, counties, 936 current and old kommuner, 4-city
  bydeler, and **2,247 eight-digit delområde codes**, current and historical); `HusholdType`
  (`0000` all households, `0001` living alone, `0002` couples without children, `0003` couples
  with children 0-17, `0004` single parent); `ContentsCode`: `SamletInntekt` (total income,
  median, kr), `InntSkatt` (income after tax, median, kr), `AntallHushold` (households); `Tid` 2005-2024.
- 2024 result: **1,545 delområder with a value, in all 357 kommuner**; 2,611,575 households;
  households per delområde: median 1,133 (min 45, max 16,350), so roughly 2,500 people in the
  typical area, but Oslo has only 60 delområder (about 12,000 people each). Median after-tax
  income: 5th percentile 540,700 kr, median 683,800, 95th 869,300. Two delområder in the
  boundaries have no value (Oslo `030104` Filipstad, `030157` Øyene).
- Direction: higher = better off. A value in kroner, not a rank: we would rank it into tenths ourselves.
- Ingredients: income only. Nothing protected in `InntSkatt` for `0000`. Caveat to state in the
  entry: it is not equivalised, so areas of single-person households (city centres, student
  areas) read poorer than they are. The household-type split (`0001`-`0004`) is family status:
  **leave it out as a filter**, though it could be used only to standardise (a judgment call for the owner).
- Licence: SSB's licence page (`https://www.ssb.no/diverse/lisens`, read): "Vi benytter lisensen
  Creative Commons Navngivelse 4.0 Internasjonal (CC BY 4.0)"; NLOD was used before and is compatible.
- Not at delområde level (checked in the API metadata): low income (06947, 12944), inequality
  (09114), overcrowding (14902/14903), education (09434): these stop at kommune plus the bydeler
  of Oslo, Bergen, Stavanger and Trondheim. Census 2011 grunnkrets tables (10182 activity status,
  10183 employed by industry, 10179 tenure, 10181 cars) exist but are discontinued ("avslutta serie") and 15 years old.

### 1b. Finer, but a price proxy, not deprivation: SSB table 14737 (per grunnkrets)

- `14737` "Modell for beregning av boligverdi - koeffisientverdier (G) 2024" (published 2026-06-24):
  the coefficients of SSB's dwelling-value model per **grunnkrets** (34,097 codes including old
  ones), by `Boligtype` (`01` detached, `02` small houses, `03` flats) and `Boligalder` (4 age
  bands); `ContentsCode`: `Konstantledd`, `Log`, `GrKretsKoeff` (grunnkrets coefficient),
  `KorrFaktor`, `AldersKoeff`. Verified with a query for Oslo (`"Grunnkretser":{"filter":"all","values":["0301*"]}`):
  617 grunnkretser returned, constant about 12.4-13.1 (log kr), many grunnkrets coefficients 0
  (price zones group grunnkretser). It gives a modelled housing price level for areas of a few
  hundred people. Clean of protected characteristics. Usable as a second ingredient or as the
  fine-grained shape inside a delområde; it is a price measure, so it must not be called deprivation.
- `04317` population per grunnkrets 1999-2026 and `04362` age and sex per grunnkrets are open
  (population for weighting only; age and sex are protected, not for the index). Verified: Oslo 2026, 617 rows.

### 1c. Best quality, partial coverage: levekårssoner (LKS), Helsedirektoratet + SSB

- A new official sub-municipal geography built from grunnkretser for living-conditions statistics.
  Explained at `https://www.helsedirektoratet.no/forebygging-diagnose-og-behandling/forebygging-og-levevaner/folkehelsestatistikk-og-profiler/levekarssoner-bedre-stotte-til-kommunene` (read).
- Zone list: SSB Klass classification 745 "Kodeliste for levekårssoner (LKS)" ("Pilotprosjekt -
  inndelingen er fortsatt under arbeid"), version 2026-05. `GET https://data.ssb.no/api/klass/v1/classifications/745/codesAt?date=2026-12-01`
  (Accept: application/json) returned **1,137 zones in 66 kommuner** (10-digit codes, kommune
  number first). Grunnkrets-to-zone correspondence: `https://www.ssb.no/klass/klassifikasjoner/745/versjon/3490/korrespondanser/2901` (URL from the page, not fetched). So boundaries = dissolve grunnkretser.
- **Not yet covered: Oslo, Trondheim, Lillestrøm, Nordre Follo, Gjøvik** and about 290 smaller
  kommuner. Rollout by county through autumn 2027 (statistics for the last by autumn 2028).
- Statistics: Helsedirektoratet's Folkehelsestatistikk statbank, open keyless API
  `https://statistikk-data.fhi.no/api/open/v1/nokkel/Table` (118 tables). Zone-level tables found:
  `181` Utdanningsnivå, `583` Vedvarende lavinntekt (by immigration category: use `INNVKAT=0` "totalt"),
  `403` Vedvarende lavinntekt (municipal median), `809` NEET by education, `379` NEET by immigration
  background, `358` Gjeld (debt), `664`/`752` Sosialhjelpsmottakere, `335` children of social-assistance
  recipients; plus school results, cancer, overweight at 17.
  Dimensions: `GET …/Table/<id>/dimension`; query template `GET …/Table/<id>/query`; data
  `POST …/Table/<id>/data` with that template edited (`"response":{"format":"csv2"}`).
  Verified: table 181, 2025, age 25+, both sexes, `UTDANN=1` (primary school only): 1,134 of 1,137
  zones have a value (5th percentile 8.8%, median 18.8%, 95th 29.3%). Semicolon CSV with names, not
  codes ("Halden LKS 01"): the code is in the dimension list. Figures under 4 cases are hidden.
- Clean ingredients: education level, persistent low income (total), NEET, debt, social assistance.
  **Protected, leave out:** every split or table by immigration background / world region, age bands, sex.
- Licence: not stated on the Helsedirektoratet page; table metadata says the source figures are SSB's. **Unverified.**
- Use: not for a first build (a third of the population at most). Worth re-checking in 2027-2028,
  when it could replace 1a with a proper multi-domain index.

### 1d. Not usable

- SSB grid statistics (250 m, 1 km; `nedlasting.geonorge.no/geonorge/Basisdata/StatistiskRutenett250m/`
  for the grid; population, dwellings, buildings and businesses on it per data.norge.no): no income
  or education on the grid (search only).

### Boundaries (for 1a, 1b and 1c)

- Kartverket "Statistiske enheter grunnkretser", **CC BY 4.0** (Geonorge metadata
  `https://kartkatalog.geonorge.no/api/getdata/51d279f8-e2be-4f5e-9f72-1a53f7535ec1`, read;
  metadata updated 2025-12-11, names valid from 2026-01-01). Keyless files:
  `https://nedlasting.geonorge.no/geonorge/Basisdata/Grunnkretser/GeoJSON/Basisdata_0000_Norge_4258_Grunnkretser_GeoJSON.zip`
  (41.4 MB zip; last-modified 2025-12-11; also `_25833_` (UTM 33N) and `_3035_`; GML, FGDB, PostGIS, SOSI
  under `…/Grunnkretser/<format>/`; dated copies in `…/Grunnkretser2026/`, identical size).
  The lead's name `StatistiskeEnheterGrunnkretser` in the path is a 404: the folder is `Grunnkretser`.
- Inside: `…_Grunnkrets_GeoJSON.geojson` (172 MB, UTF-8 **with BOM**, CRS EPSG:4258 = ETRS89
  lon/lat, near enough WGS84) with **14,126 MultiPolygon features**; properties `grunnkretsnummer`
  (8 digits: kommune 4 + delområde 2 + krets 2), `grunnkretsnavn`, `kommunenummer`; and a `…_Grense_…` line file (124 MB, not needed).
- Join, verified: `grunnkretsnummer[:6]` gives **1,547 delområder in 357 kommuner**; SSB's code is
  those six digits + `00`; all 1,545 delområder with 2024 income matched. Delområde names come from the SSB table.

## 2. Addresses

- **Kartverket "Matrikkelen - Adresse"**, the official register, **CC BY 4.0** ("Ingen
  begrensninger på bruk"; Geonorge metadata `…/api/getdata/f7df7a18-b30f-4745-bd64-d0863812350c`, read; updated 2026-12-07, weekly).
- `https://nedlasting.geonorge.no/geonorge/Basisdata/MatrikkelenAdresse/CSV/Basisdata_0000_Norge_4258_MatrikkelenAdresse_CSV.zip`
  (151.9 MB zip, one CSV of 813 MB; also `_25833_`, 157.2 MB; per-county and per-kommune files in the same folder). Keyless.
- CSV: `;`-separated, UTF-8 with BOM, **2,605,811 rows** (2,571,521 `vegadresse`, 34,290
  `matrikkeladresse` without a street), 108,286 distinct street names per kommune, 3,375 postcodes,
  14,053 grunnkretser. Includes Svalbard (latitudes to 78.3): clip to the bbox.
- Columns that matter: `adressetype`, `adressenavn` (street), `nummer`, `bokstav` (letter: 470,934
  rows, "Storgata 5B"), `adresseTekst` ("Grorudveien 88"), `Nord` (latitude in the 4258 file,
  northing in 25833), `Øst` (longitude / easting), `EPSG-kode`, `postnummer`, `poststed`,
  `kommunenummer`, `kommunenavn`, `grunnkretsnummer`, `grunnkretsnavn`, `tettstednavn`,
  `adressetilleggsnavn` (farm or building name), `lokalid`, `oppdateringsdato`. All 46 column names are in the session log.
- One row per address (entrance). A unit-level file also exists (`…/MatrikkelenAdresseLeilighetsniva/`, not needed).
- Hold-out for the answer key: by `kommunenummer` (e.g. a town and a rural kommune).

## 3. Postcodes

- Format: **4 digits** ("0150", leading zero kept), then the post town in capitals ("0150 OSLO").
- **Best: derive points from the address register** (`postnummer` on every address: 3,375 codes,
  the NL approach), or polygons from **Kartverket "Postnummerområder"**, CC BY 4.0 (source "Posten Norge/Kartverket"; metadata `…/api/getdata/462a5297-33ef-438a-82a5-07fff5799be3`, read; updated monthly):
  `https://nedlasting.geonorge.no/geonorge/Basisdata/Postnummeromrader/GeoJSON/Basisdata_0000_Norge_4258_Postnummeromrader_GeoJSON.zip`
  (9.0 MB zip, 62.9 MB GeoJSON, EPSG:4258): layer `postnummeromrader.postnummeromrade`, 3,450
  polygons, 3,382 distinct codes; properties `postnummer`, `poststed`, `kommune`. (GML: 15.1 MB.)
- Names and the full list: Bring/Posten `https://www.bring.no/postnummerregister-ansi.txt` (149 kB,
  ISO-8859-1, tab-separated, no header, no coordinates): 5,112 codes with post town, kommune number,
  kommune name and category (3,322 `G` street, 1,726 `P` PO box, 60 `B` both, 4 `S` service). Licence not read (**unverified**).
  PO-box codes have no area: place them at the post town if wanted.
- GeoNames `https://download.geonames.org/export/zip/NO.zip` (48.7 kB): 5,132 rows, full 4-digit
  codes, but place-level coordinates (1300, 1301, 1302 Sandvika share one point). Last resort only.

## 4. Public transport (GTFS)

- **Entur national feed** (every operator, including rail), licence **NLOD** ("License: NLOD",
  `https://developer.entur.org/stops-and-timetable-data`, read), keyless, rebuilt daily (last-modified 2026-12-08):
  - `https://storage.googleapis.com/marduk-production/outbound/gtfs/rb_norway-aggregated-gtfs-basic.zip`
    **105.3 MB** (943 MB unzipped; standard route types; no shapes): downloaded and read: 64 agencies
    (Ruter, Vy, SJ, SJ Nord, Go-Ahead, Flytoget, Skyss, AtB, Kolumbus, Brakar, Hurtigruten, Norled,
    Fjord1, NOR-WAY Bussekspress, Vy Buss, **FlixBus**, …), routes: 3,627 bus, 251 ferry, 50 rail,
    9 tram, 5 metro, 2 other; `agency_timezone` Europe/Oslo; files agency, routes, trips,
    stop_times (846 MB), stops, calendar, calendar_dates (dates to 2029), transfers, feed_info (`ENTUR`).
  - `…/rb_norway-aggregated-gtfs.zip` **569.4 MB** (extended route types, with shapes): HEAD only.
  - Per-operator files follow the same pattern (`rb_vkt-aggregated-gtfs.zip` is in the Mobility Database).
- Mobility Database catalogue (`https://files.mobilitydatabase.org/feeds_v2.csv`, fetched): 94
  entries for NO, of which 88 are bike/scooter/car-share GBFS; GTFS: one active Entur sub-feed
  (Vestfold), three Samtrafiken feeds (SJ Norge, Vy) that need an API key, two deprecated. The
  national Entur file is not in the catalogue: use the URL above.
- Coaches: FlixBus, NOR-WAY, Vy Buss and airport coaches are inside the Entur feed. FlixBus's own
  Europe feed `http://gtfs.gis.flix.tech/gtfs_generic_eu.zip` answers 301 to https (not downloaded).

## 5. Homes

- **Rung 1 (official API): none found.** FINN has partner/import APIs for agents and advertisers,
  not an open read API (**unverified**: not researched beyond that `https://www.finn.no/api/search-qf?…`,
  an endpoint named in old scrapers, returns 404).
- **Rung 2 (fetch the portal's search for the drawn area): FINN.no works with plain curl.**
  FINN is the dominant portal for both sale and rent. Its search pages are server-rendered and
  carry each listing in the page's streamed data (ad id, address, `coordinates`, price fields,
  area, bedrooms, property type, agent, image URLs on `images.finncdn.no`, canonical URL
  `https://www.finn.no/realestate/homes/ad.html?finnkode=<id>`), 50 per page (paging in the data).
  Five requests, 4-5 s apart, Safari User-Agent, all HTTP 200, no challenge:
  1. `…/realestate/homes/search.html?lat=59.9225&lon=10.7585&radius=700`: 147 results, described by FINN as "Kart: 700 m".
  2. `…/realestate/homes/search.html?polylocation=10.752+59.920%2C10.765+59.920%2C10.765+59.928%2C10.752+59.928%2C10.752+59.920`:
     **75 results, "Egendefinert utsnitt"** (custom area); every coordinate in the page fell inside the polygon (lat 59.92012-59.92799, lon 10.7522-10.7647).
  3. `…/realestate/lettings/search.html?polylocation=<same>`: **107 rentals**, all inside.
  4. `…/realestate/homes/search.html?bbox=10.752,59.920,10.765,59.928`: 74 results, all inside.
  The data is a React Router "turbo-stream" (values referenced by index), so an adapter must decode that format.
  Not tested: from hf2's IP, longer polygons, paging (`page=`), filters. `robots.txt` fetched (200).
  Terms not read: assume they forbid scraping (the owner's standing decision applies).
- **Rung 3 (a link that carries the drawn area): yes, FINN.**
  - Sale: `https://www.finn.no/realestate/homes/search.html?polylocation=<lon>+<lat>%2C<lon>+<lat>%2C…` (**longitude first**, space between lon and lat, comma between points, ring closed by repeating the first point).
  - Rent: `https://www.finn.no/realestate/lettings/search.html?polylocation=…`.
  - Verified by the real fetches above, and by FINN's own filter list in the page (`MAP_AREA_FILTER` = `polylocation`, `MAP_BBOX_FILTER` = `bbox`, `MAP_RADIUS_FILTER` = `lat`/`lon`/`radius`). The maximum number of points is untested: try a 300-point ring before settling a budget.
- **Rung 4 (rough links):** `…/search.html?lat={lat}&lon={lon}&radius={metres}` (verified) and `…/search.html?bbox={west},{south},{east},{north}` (verified), for `homes` and `lettings`.
- Hybel.no (rentals, second portal): `https://hybel.no/bolig-til-leie/Oslo/` (200; place slug in the
  path; filters such as `rent_lte`, `rooms_in`; a `bounds=` parameter appears in the page but was not tested). No polygon found. One request.
- Not probed: Eiendom.no (the agents' new rival to FINN), Krogsveen, Husleie.no.

## 6. OSM specifics

- Extract: `https://download.geofabrik.de/europe/norway-latest.osm.pbf`, **1,380 MB** (HEAD 200 after redirects, 2026-12-08). Whether it includes Svalbard was not checked: clip to the bbox.
- `admin_level` (OSM wiki table, read): **4 fylke** (county, 15 today), **7 kommune** (357),
  9 bydel (city districts). No level 8. People write the kommune or post town after a place
  ("Storgata 1, 2000 Lillestrøm"; "Nes, Akershus" uses the county to tell namesakes apart): suggest levels `(4, 7)`, showing 4 (the NL pattern: province shown). Country name `home="Norge"` (also "Noreg", "Norway").
- Speed limits (OSM wiki "Default speed limits", read; partly inferred from a flattened table):
  urban 50, rural 80, motorway signed (wiki default 110; 90-110 in practice), living street walking pace. km/h.
  Conventions `maxspeed:type`/`source:maxspeed` = `NO:urban`, `NO:rural` (**unverified**: not on the page read).
- Time zone: `Europe/Oslo` (as in the GTFS).
- Street words (counted in the address register's 108,286 street names): number **after** the
  street ("Storgata 1", letter attached "5B"); most streets are **one word with the type as an
  ending**: `-vegen` 26,651, `-veien` 26,099, `-vei` 4,198, `-gate` 3,145, `-bakken` 3,094, `-gata`
  2,620, `-veg` 2,144, `-lia`, `-stien`, `-åsen`, `-haugen`, `-svingen`, `-kroken`, `-faret`,
  `-tunet`, `-terrasse`, `-gaten`, `-plass`/`-plassen`, `-ringen`, `-allé`/`-alle`, `-smauet`, `-torget`;
  22% end in none of these (plain place names). Bokmål and Nynorsk both occur (`veien`/`vegen`,
  `gate`/`gata`): treat them as the same word. 14,049 names are several words with a genitive
  ("Henriks vei", "Reidulvs gate", "Madam Hertels veg"). Abbreviations people type: "gt.", "g.",
  "v.", "vn.", "pl." (the register itself has a few, "Trygve Gulbranssens v."). Endings shared
  with towns and farms (`-vika`, `-neset`, `-moen`, `-haugen`, `-åsen`) should not be used to recognise a street.
- Letters æ, ø, å (people also type ae, o/oe, aa).

## 7. Bounding box and sanity places

- Mainland and coastal islands: **[4.0, 57.8, 31.5, 71.4]** (addresses span lon 4.62-31.12, lat
  from 57.98; North Cape 71.2). Leaves out Svalbard, Jan Mayen, Bouvet. It takes in much of Sweden
  and Finland: draw an area rather than a box (`scripts/make_area.py` pattern).
- Places: Oslo (59.9139, 10.7522); Bergen (60.3913, 5.3221); NTNU Gløshaugen, Trondheim (63.4195,
  10.4021); Røros, a small town (62.5747, 11.3842); postcode 9008 TROMSØ (in Kartverket's polygons, kommune 5501).
  Coordinates from memory, not fetched.

## Could not find / open questions

- Any open national figure finer than delområde for income, education or employment (none in Statbank).
- A licence statement for Folkehelsestatistikk and for Bring's postcode file.
- FINN's polygon length limit, and whether hf2's IP gets the same 200s.
