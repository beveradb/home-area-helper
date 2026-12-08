# Belgium (`be`): implementation report, 2026-12-08

Files created (nothing else touched, no git commands that change anything):

- `pipeline/hah/zones/be.py`
- `pipeline/hah/regions/be.py`
- `pipeline/scripts/make_best_csv.py`
- `pipeline/tests/test_be.py`

`uv run pytest -q tests/test_be.py tests/test_country.py`: all pass. Built: `zones` and `transit`
into `pipeline/out/be/` (19 MB). Not run: roads, geocode, walkability, basemap.

## 1. What was built, and the numbers

### Zones: Statbel median net taxable income per declaration, income year 2024

- `CD_YEAR` is the **income year** (Statbel's variable notes, `fiscales_variables_vers2.xlsx`: "Income year"). Latest in the file: 2024.
- **18,196 zones written** of 20,781 sector polygons (2026-01-01). Every sector with a published median found its boundary (0 without). The 2,585 polygons left out are sectors with no figure (Statbel prints `.`: too few declarations) or with nobody living there. The written zones hold **99.68% of the 2026 population** (11,829,296 of 11,867,634).
- One indicator, `income`, featured; no `overall`. Tenths are even (1,817 to 1,821 sectors each), ranked among the sectors that have both a figure and a boundary.
- `zones.pmtiles` 13.8 MB, `zones-meta.json` 2 kB. Build takes 22 s (the first run reprojects the boundaries into `hah-data-cache/be/statistical-sectors-2026.geojsonseq`, 89 MB).
- Spot checks:
  - **Molenbeek (Brussels)**: 34 of its 44 scored sectors are in tenth 1, the rest 2 or 3 (medians about €20,000 to €26,000); the canal-side sectors all 1.
  - **Seraing (Liège's old steel town)**: Cockerill, Molinay, Fond de Seraing all 1 (about €21,500 to €22,500); its one suburb "Air Pur" 8.
  - **Sint-Martens-Latem (the wealthy village outside Ghent)**: Hooglatem, Rosdam, Achterbrakel 10 (about €44,000 to €47,000); its centre 3. Likewise Lasne (Walloon Brabant) runs from 1 to 10 by sector: this is the "per declaration" caveat showing (pensioners and single filers read low).
  - Municipalities by average tenth: lowest Sint-Jans-Molenbeek 1.3, Sint-Gillis 1.4, Sint-Joost-ten-Node 1.5, Colfontaine 1.7, Farciennes 1.9; highest Attert 9.3 (Luxembourg commuters), Oud-Heverlee 9.2, Keerbergen 9.1.
- **BIMD 2011 check (sanity only)**: 9,588 of our 18,196 sectors still carry a code that is in BIMD's file (the 2025 reform recoded the rest). On those, Spearman rank correlation between our income tenth and BIMD's overall decile is **0.67** (0.51 against BIMD's own income domain, which counts low-income shares, not the median). Same direction, 13 years apart. A matching code is not proof the area is unchanged.

### Transit: GTFS.be national feed

- Service date **2026-12-15** (a Tuesday). One feed, none skipped.
- **303,553 connections**: bus 268,071, tram 24,067, rail 6,192, metro 5,223; coach 0, ferry 0. 52,344 stops, 14,701 trips. Modes offered: bus, train, transit. Output 5.5 MB, built in 13 s.
- Rail at 6,192 in the two-hour window is about what SNCB's roughly 550 stations at a few trains an hour each way would give; not the "few hundred" failure.
- Agencies in the feed: NMBS/SNCB, De Lijn, LETEC (TEC), STIB, Eurostar, NS International, GoVolta. Feed valid 2026-12-05 to 2027-12-11, rebuilt daily.
- **Licence as I read it** (`https://data.gtfs.be/LICENSE.txt`, fetched today): commercial and non-commercial use; explicitly permits "Providing passenger information, journey planning, accessibility information and other derived services"; forbids using it to build or supply a database competing with the publisher's "EPIAP Database". No attribution clause; we credit it anyway. Our use is permitted, so the four operators' own feeds were not needed.
- **No coach feed**: `https://gtfs.gis.flix.tech/gtfs_generic_be.zip` answers **403** (no such file). `gtfs_generic_eu.zip` (34.5 MB, 200) exists and has 41 stops in Belgium's box; not added, since the instruction was "only if that URL exists". With no coach connections the Coach mode isn't offered.
- The Mobility Database catalogue is not read: its other active Belgian rows are the same four operators and two French border networks.

### Addresses: BeST, converted by `scripts/make_best_csv.py`

The `csv` schema can't read three zips (one `Source`), so the converter was written. It took 57 s.

| Region | Rows in BOSA's file | Not current | No position / number | Boxes and repeats dropped | Rows written |
|---|---|---|---|---|---|
| Flanders | 4,228,009 | 338,844 | 35 | 1,124,265 | 2,764,865 |
| Brussels | 849,470 | 185,658 | 0 | 437,066 | 451,195 (226,746 addresses, most written twice: French and Dutch) |
| Wallonia | 2,110,479 | 0 | 134,186 | 456,549 | 1,519,744 |

- **`hah-data-cache/be/best-addresses.csv`: 4,735,804 rows, 305 MB** (nl 2,989,314, fr 1,711,881, de 34,609). Columns `NUMBER, STREET, CITY, POSTCODE, LON, LAT, NIS, REGION, LANG`.
- Read back through the pipeline: **4,698,436 points indexed, 38,250 held out** (Mechelen, NIS 12025: 33,320; Vielsalm, NIS 82032: 4,930). **1,143 postcodes**; centres look right (9000 at 3.7186, 51.0517; 3000 at 4.7033, 50.8776; 1000 at 4.3588, 50.8456; 6940 Durbuy at 5.47, 50.34).
- Source zips in `hah-data-cache/be/best/` (153 + 18 + 59 MB). Whole `hah-data-cache/be/` is 685 MB; `transit/be/` 167 MB.

### Immoweb checks for the link builder (3 requests, 7 s apart, Safari User-Agent, all 200)

All three fetched the **HTML link itself** (`/en/search/house-and-apartment/for-rent?countries=BE&geoSearchAreas=…&page=1&orderBy=relevance`) and read the page's `:results` list.

| Test | Ring | Polyline | Whole URL | Result |
|---|---|---|---|---|
| (a) | 151 points, uneven outline about 1.6 km round Ghent's Korenmarkt | 576 chars | **861 chars** | 213 rentals; the 60 on page 1 all inside the ring (all postcode 9000) |
| (a) | 401 points, same outline | 1,354 chars | **2,311 chars** | 213 rentals, the same 60, all inside |
| (b) | 41 points, about 2.5 km, with `minPrice=900&maxPrice=1300&minBedroomCount=2` | 188 chars | 434 chars | 110 rentals; page 1's 60 all inside, rents €900 to €1,300, bedrooms 2 to 3 |

- So a 2,311-character URL works: the `immoweb` budget in `POLYLINE_BUDGET` (1,450, Funda's) can go up to at least 2,300 for the whole URL. Nothing longer was tried. URL lengths are with Python's percent-encoding; `encodeURIComponent` leaves `!*'()` alone, so the app's are the same or slightly shorter.
- **Parameters confirmed: `minPrice`, `maxPrice`, `minBedroomCount`**, placed before `page`. Unfiltered, the same city's results ran €471 to €4,600 and 0 to 4 bedrooms, so the filter did the work. They were tested together, on rentals only; `for-sale` was not fetched.
- No refusal met. Seven Immoweb requests in total today from this Mac (four in research, three here).

## 2. Decisions for the owner to check

Made by the lead session and recorded in the docstrings:

1. **Income only, no overall indicator.** Median net taxable income per declaration, ranked into tenths. Help text says it is per declaration, not per household or adjusted for household size, and that small sectors have no figure.
2. **BIMD 2011 not used** (2011; pre-reform sector codes; employment domain includes people not working because of a disability; crime is per municipality). Used as a check only (0.67).
3. **No protected characteristic** is in the measure.
4. Language `nl`, profile `nl`, GTFS.be, Immoweb as the only portal, no listings.

Made by me, please check:

5. **`admin_levels=(2, 4, 6, 8)`, not `(4, 6, 8)`.** `AdminAreas` marks a place `away` unless `home` is among its areas' names, and `home` is the level-2 relation's name. Without level 2 every Belgian place would rank as abroad. (nz does the same; nl uses level 3.)
6. **`schema="csv"`, not `"openaddresses"`.** The `openaddresses` reader title-cases every street ("Rue De La Loi", "Chaussée D'Ixelles"). The file still has OpenAddresses' column names, so either schema reads it.
7. **A missing address file raises `ManualDownloadRequired`** from `be.postcodes()` (which `build_geocode` calls first). `Source.url` is BOSA's page, so without that guard `fetch` would have saved an HTML page as the CSV.
8. **Hold-outs: Mechelen (12025) and Vielsalm (82032)**: one Dutch-speaking city of about 90,000, one French-speaking rural municipality of villages.
9. **Sector names**: the file's name in ordinary capitals plus the municipality ("Kuip, Gent"), because hundreds of sectors are called "Centrum" or "Centre". Outside Brussels the file's Dutch, French and German name columns are identical (0 differences in 20,032 sectors). Municipality in Dutch in Flanders, French in Wallonia, German in the nine German-speaking municipalities. **Brussels: both, French first**: "Grand-Place / Grote Markt, Bruxelles / Brussel". These get long (the longest is 104 characters: "De Broqueville (Avenue)-Nord / De Broquevillelaan-Noord, Woluwe-Saint-Lambert / Sint-Lambrechts-Woluwe"). An alternative is to drop the municipality in Brussels.
10. **Town in an address** = the postal name where the file gives a postcode one ("Heverlee", "Kessel-Lo"), else the municipality. BOSA's files list every postal name of a shared postcode ("HERSELT/Ramsel", 2.17 million Flemish rows): those take the municipality. Wallonia's "Liège_" and "Cuesmes (7033)" are cleaned.
11. **House numbers kept as written** ("40A", not "40a" as the Dutch build writes). 36 Flemish numbers have forms like "58_2".
12. **Boxes dropped by first-seen**: the first row for a number gives the point.
13. **Statbel blocks curl's default User-Agent** (an F5 bot-check page, HTTP 200 HTML). The pipeline's own User-Agent (`sources.USER_AGENT`) gets the files, so `fetch` works as it is; both sources also carry `manual=` instructions.

## 3. Snippets for the lead session

### `pipeline/hah/known_places.json`

```json
"be": [
  {"index": "names", "name": "Antwerpen", "kind": "city"},
  {"index": "names", "name": "Liège", "kind": "city"},
  {"index": "names", "name": "Gent", "kind": "city"},
  {"index": "names", "name": "KU Leuven", "kind": "university"},
  {"index": "pc", "code": "9000"},
  {"index": "pc", "code": "6940"},
  {"index": "find", "name": "Atomium"},
  {"index": "addr", "name": "Bondgenotenlaan", "town": "Leuven"},
  {"index": "addr", "name": "Rue de la Loi", "town": "Bruxelles"},
  {"index": "addr", "name": "Wetstraat", "town": "Brussel"}
]
```

(OSM's own `name` for the cities and the university was not checked in the extract: "Antwerpen", "Liège" and "Gent" are the local names; adjust if the build says otherwise.)

### `app/src/config.ts` REGIONS

```ts
be: { path: "/be", blurb: "Flanders, Wallonia and Brussels" },
```

### `app/src/examples.ts`

```ts
be: {
  caption: "Within a 20 minute bike ride of Leuven station, in the higher-income half",
  image: leuven,  // needs app/src/assets/example-be.jpg
  search: {
    targets: [newTarget({ id: "example", label: "Leuven station", at: [4.7158, 50.8814], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: { income: 6 }, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

(Belgium has no `overall`, so the filter is on `income`. Station coordinates from memory of the map, to about 100 m: check against the built index.)

### `make_overview_map.py` COUNTRY_REGIONS

```python
"be": ("BEL", (2.4, 49.4, 6.5, 51.6)),
```

### `make_search_corpus.py` COUNTRIES

```python
"be": lambda: country_cases("be", "BE", bbox=[2.4, 49.4, 6.5, 51.6]),
```

Postcodes are shown as four digits, no spacing (no `show=`).

### `app/src/search.data.test.ts` (coordinates from the BeST file or the postcode centres built today)

```ts
be: [
  { q: "Bondgenotenlaan 20, 3000 Leuven", expect: { label: "Bondgenotenlaan 20", kind: "address" }, near: [4.7047, 50.8794], km: 0.3 },
  { q: "Rue de la Loi 16, 1000 Bruxelles", expect: (r) => /Rue de la Loi/.test(r.label), near: [4.3665, 50.8462], km: 0.3 },
  { q: "Wetstraat 16, 1000 Brussel", expect: (r) => /Wetstraat/.test(r.label), near: [4.3665, 50.8462], km: 0.3 },
  { q: "Gospertstraße 1, Eupen", expect: (r) => /Gospertstra(ß|ss)e/.test(r.label), near: [6.0347, 50.6315], km: 0.3 },
  { q: "9000", expect: (r) => /9000/.test(r.label), near: [3.7186, 51.0517], km: 3 },
  { q: "Place Saint-Lambert, Liège", expect: (r) => /Saint-Lambert/.test(r.label), near: [5.5744, 50.6448], km: 0.5 },
],
```

(The label shape is a guess from the nz and nl cases. The two Brussels lines are the test of "either spelling is found".)

### `docs/DATA-SOURCES.md`

**Belgium: Statbel fiscal income per statistical sector. Adopted.**
https://statbel.fgov.be/en/open-data/fiscal-statistics-income-statistical-sector (`TF_PSNL_INC_TAX_SECTOR.zip`, 12 MB; one pipe-delimited table, income years 2005 to 2024). Licence CC BY 4.0. Median net taxable income per declaration (`MS_MEDIAN_NET_TAXABLE_INC`), income year 2024: 20,453 rows, 18,196 sectors with a published median, all of which join the 2026 boundaries; they hold 99.68% of the population. Ranked into tenths, 10 the highest. Per declaration, not per household. Statbel's server answers the pipeline's User-Agent; curl's default gets a bot-check page.

**Belgium: Statbel statistical sectors 2026. Adopted.**
https://statbel.fgov.be/en/open-data/statistical-sectors-2026 (`sh_statbel_statistical_sectors_3812_20260101.sqlite.zip`, 38 MB; the zip holds a folder named `….sqlite`). CC BY 4.0. 20,781 polygons, EPSG:3812. Sector names differ by language only in Brussels (567 of 749 sectors).

**Belgium: BIMD 2011 (Otavova et al.). Rejected as the measure, used as a check.**
https://github.com/bimd-project/bimd (no licence file; the paper is CC BY 4.0). 2011 data on pre-2025 sector codes; employment domain includes disability; crime is per municipality. 9,588 of today's 18,196 scored sectors match by code; rank correlation of our income tenth with its overall decile 0.67.

**Belgium: BeST Address (BOSA). Adopted.**
https://opendata.bosa.be, three regional zips (153, 18, 59 MB), weekly, "Creative Commons 4.0 Attribution". 7,187,958 rows; 4,735,804 after `scripts/make_best_csv.py` (current only, one row per house number, Brussels in French and Dutch). Found: 524,502 rows not current (Flanders 338,844, Brussels 185,658); **134,186 Walloon rows have no position** (written at Lambert 0, 0, which is 44.50° N 3.78° W) and are dropped, about 99,000 distinct addresses, 6% of Wallonia's; OpenStreetMap covers those where mapped. 1,143 postcodes, each put at the middle of its addresses.

**Belgium: GTFS.be national feed. Adopted.**
https://data.gtfs.be/belgium/gtfs/be-gtfs.zip (175 MB, daily). Licence at `data.gtfs.be/LICENSE.txt`: any use including journey planning; not for a database competing with the publisher's. 2026-12-15: 303,553 connections (bus 268,071, tram 24,067, rail 6,192, metro 5,223). Fallback if it goes: the four keyless Belgian Mobility Company feeds in the research (`be.md` section 4), licences unread.

**Belgium: FlixBus. Not available.** `gtfs_generic_be.zip` returns 403. The Europe-wide `gtfs_generic_eu.zip` has 41 stops in Belgium's box and could be added as a coach feed.

**Homes ladder row:**

| Region | 1 API | 2 Scraped on demand | 3 Area link | 4 Rough links | Status |
|---|---|---|---|---|---|
| Belgium | None found | Immoweb's `search-results` JSON answers plain requests with the polygon (not built) | **Immoweb `geoSearchAreas`** (encoded polyline, latitude first): verified to a 401-point ring, URL 2,311 chars; `minPrice`, `maxPrice`, `minBedroomCount` verified | Not needed | Link shipped (`portals=["immoweb"]`); listings on the map not built. Zimmo blocked (Cloudflare); Immoscoop's and Immovlan's area parameters unverified |

### `docs/DATA.md`

**Belgium (`be`)**. Box [2.4, 49.4, 6.5, 51.6], metric, Europe/Brussels.
- Zones: Statbel median net taxable income per declaration 2024 on statistical sectors 2026; 18,196 zones, one indicator (`income`); `zones.pmtiles` 13.8 MB.
- Timetables: GTFS.be; 52,344 stops, 303,553 connections; 5.5 MB.
- Addresses: BeST via `scripts/make_best_csv.py`; 4,698,436 points indexed, 38,250 held out (Mechelen, Vielsalm); 1,143 postcodes.
- Roads, places, walkability, basemap: Geofabrik `europe/belgium` (701 MB); not built yet.
- Homes: Immoweb area link.

### Street-name styles in BeST (for a possible `be` entry in LANGUAGES)

Counted over 149,161 distinct streets (name, municipality, language), names folded as the app folds them:

| Rows' language | Streets | Dutch-style (ends in an `nl` ending) | French-style (starts with an `fr` word) | German-style (ends in a `de` ending not in `nl`) | Neither |
|---|---|---|---|---|---|
| Dutch | 85,881 | 68,499 (80%) | 10 | 40 | 17,332 |
| French | 61,729 | 29 | 52,300 (85%) | 15 | 9,385 |
| German | 1,551 | 199 | 0 | 513 | 839 (mostly a village's name used as its street) |

So with `language="nl"` about 46% of Belgium's streets (the Dutch-style ones) are recognised as streets when typed without a number, and none of the 52,300 French-style ones are. A `be` entry with `numberAfter: true`, the `nl` `streetEnd` (plus `strasse|gasse|platz|ring` from `de`) and the `fr` `streetStart` would cover 81%. Note `fr` today has no `numberAfter`, and Belgian French puts the number after the street.

Words missing from the current lists, commonest first:
- French first words: `clos` (1,149), `ruelle` (655), `chaussee` (544), `dreve` (292), `cite` (241), `cour` (176), `venelle` (127), `thier` (126), `hameau` (84), `tienne` (81), `quartier` (81), `parc` (69).
- Dutch endings: `-berg` (several hundred), `-kouter` (249), `-plaats` (175), `-gaarde` (159), `-straatje` (155), `-hoek`, `-veld`, `-dries` (130), `-hof`, `-heide`; and `steenweg` as a first word ("Steenweg op Brussel", 90). `-berg`, `-veld`, `-hoek` and `-heide` are also town endings, so probably not safe.
- `pipeline/hah/find.py` `LANGUAGE_GENERIC` has no `nl` entry, so with `language="nl"` the French kinds ("rue", "avenue") are treated as words to look a street up by; a `be` entry there would want the `fr` set.

### Roads profile: Belgium's general limits (none exists; `nl` stands in)

| | Flanders | Wallonia | Brussels |
|---|---|---|---|
| Motorway | 120 | 120 | 120 |
| Open road | 70 | 90 | 70 |
| Built-up | 50 | 50 | 30 (whole region since 2021) |
| Living street / cycle street | 20 / 30 | 20 / 30 | 20 / 30 |

From the research (OSM wiki "Default speed limits"; the motorway figure from general knowledge, consistent with 11,758 `maxspeed=120` ways). The `nl` profile has motorways at 100 and open roads at 80, so it will be slow on Belgian motorways and fast on Flemish rural roads. Implied tags seen in the extract: `BE:urban`, `BE:rural`, `BE:motorway`, `BE-VLG:urban`, `BE-VLG:rural`, `BE-WAL:urban`, `BE-WAL:rural`, `BE-BRU:urban`, `BE:zone30`, `BE:zone50`, `BE:living_street`, `BE:cyclestreet`. One profile per country can't hold the 70/90 split unless the regional tags are used.

### Admin areas, checked in the extract (`osmium tags-filter`)

- Level 2: `name` = **"België / Belgique / Belgien"** (ISO BE). Confirmed.
- Level 4: "Vlaanderen", "Wallonie", "Région de Bruxelles-Capitale - Brussels Hoofdstedelijk Gewest".
- Level 6: the ten provinces (Antwerpen, Limburg, Oost-Vlaanderen, Vlaams-Brabant, West-Vlaanderen, Brabant wallon, Hainaut, Liège, Luxembourg, Namur). **Brussels has none**, so a Brussels place gets no `show`: it appears as "Ixelles" with nothing after it, while its `names` still hold the municipality, the region and the country for matching. If something should be shown, the region's long bilingual name is what there is.
- The extract also holds neighbours' level 4 and 6 areas (Noord-Brabant, Nord, Nordrhein-Westfalen), which will be marked `away`.

## 4. What didn't work, and what is not done

- **Not verified in a build**: geocode, roads, walkability and basemap were not run, so the address file has been read by the pipeline's reader but not indexed, and the search snippets above are untested.
- **Brussels streets will exist three times** in the street index: BeST's French row, BeST's Dutch row, and OpenStreetMap's bilingual `name` ("Rue de la Loi - Wetstraat"), which doesn't group with either. Either spelling is found; whether the label shown is tidy needs a look after the geocode build.
- **99,000 Walloon addresses have no position** in BeST and are absent unless OSM has them.
- **`flix-be` doesn't exist** (403); no coach mode.
- **First run of `geojson_features` failed**: a `Path` folds `/vsizip//Users/…` to one slash. Fixed with GDAL's brace form (`/vsizip/{archive}/inner`); the build needs GDAL with SQLite/SpatiaLite (Homebrew's has it).
- Immoweb: `for-sale` and anything longer than 2,311 characters untested; the three filters were tested together, not one at a time.
- The example's station coordinates and the known-places names are unchecked against the built index.
