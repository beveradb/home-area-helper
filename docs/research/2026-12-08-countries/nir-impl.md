# Northern Ireland (`nir`): implementation report

Written 2026-12-08. Worktree `the repo`.

New files (nothing existing was edited, no git commands run):

- `pipeline/hah/zones/nir.py`
- `pipeline/hah/regions/nir.py`
- `pipeline/tests/test_nir.py` (13 tests; `uv run pytest -q tests/test_nir.py tests/test_country.py`: 20 passed)

Built: `pipeline/out/nir/zones.pmtiles` (6.2 MB), `zones-meta.json`, `transit/` (184 kB), `transit-meta.json`.
Not run, as instructed: roads, geocode, walkability, basemap, manifest.

## 1. What was built, with numbers

### Zones

- NIMDM 2017 at Small Area level. **4,537 zones written of 4,537 published** (`min_share=1.0`: the build fails if any Small Area lacks a boundary, or if the file doesn't have exactly 4,537 overall ranks).
- 8 indicators: overall (chip "Deprivation"), crime, education (those three featured), income, employment, health, access, environment. Level words are `zones/index.py` LEVELS (the test checks they equal `GB_LEVELS`).
- Direction checked: rank 1 = most deprived, `rank_to_decile(rank, 4537)` gives 1 for the most deprived tenth and 10 for the least. No turning round. Each tenth has 453 or 454 areas (ranks 1-453 are 1; 4084-4537 are 10). No ties and no blanks in any rank column.
- Boundaries: `sa2011.json` (142 MB), read as Irish Grid with `s_srs="EPSG:29902"`; reprojected bounds are -8.178, 54.023 to -5.433, 55.313, which is Northern Ireland. Cached as `hah-data-cache/nir/sa2011.geojsonseq` (97 MB). Zones step takes 46 s.
- Names: Small Areas have none, so each shows its Super Output Area's name from the index file, underscores turned to spaces ("Malone 1"). Several Small Areas share a name.
- Spot checks (point in polygon on the built boundaries):

| Place | Small Area | Overall | Crime | Education | Access |
|---|---|---|---|---|---|
| Shankill Road, Belfast | N00001122 "Crumlin 1" | 1 | 1 | 1 | 7 |
| Falls Road (Divis), Belfast | N00001156 "Falls 3" | 1 | 1 | 1 | 9 |
| Creggan, Derry | N00002466 "Creggan Central 1" | 1 | 2 | 1 | 10 |
| Malone Park, Belfast | N00001326 "Malone 1" | 10 | 10 | 10 | 7 |
| Hillsborough | N00003395 "Hillsborough 2" | 10 | 5 | 10 | 7 |
| Cultra, Holywood | N00004242 "Cultra" | 9 | 6 | 10 | 3 |
| Belleek, Fermanagh | N00002924 "Belleek and Boa" | 2 | 4 | 5 | 2 |

  These are as expected at both ends, and the rural area ranks low on access.

### Transit

- Feed: the NTA's `GTFS_All.zip` only, clipped to the box. Service date **2026-12-15** (a Tuesday). No feed skipped, no errors.
- **1,442 connections: 1,426 bus, 16 rail, 0 coach.** 781 stops, 228 trips. Modes switched on by the step: `bus` and `transit` ("Train" and "Coach" will show "No timetables for this here").
- **Almost none of it is in Northern Ireland.** Counting by the Small Area boundaries:

| | Connections | Bus | Rail | Trips |
|---|---|---|---|---|
| Both stops inside Northern Ireland | 41 | 33 | 8 | 18 |
| Crossing the border | 31 | 29 | 2 | 27 |
| Both stops in the Republic's part of the box | 1,370 | 1,364 | 6 | 220 |

  Only 38 of the 781 stops are in Northern Ireland. So the 1,426 bus connections that clear the 200 threshold are Donegal, Monaghan, Cavan and Louth's local buses. **"Bus" and "Any public transport" would be offered for the whole region while Belfast, Derry and every Translink route have nothing behind them.** See decision 2 below.

### Postcodes

- GeoNames `GB_full.csv.zip` (15 MB, 1.84 million rows, read in 4.8 s as it streams): **48,990 BT postcodes, 80 districts**, all with a point inside the box. `BT7 1NN` is at -5.9344, 54.5848 (Queen's University).

## 2. Decisions for the owner to check

1. **Disability-related ingredients kept (lead's decision).** Health Deprivation and Disability (long-term health problem or disability; a physical-health benefit ratio), Employment (incapacity-type benefits), Education (special educational needs, 2 of 8 measures) and Living Environment (disabled people in homes without adaptations, 1 measure) are all shown, as the same domains are for England in the Great Britain region. Only domain ranks exist per Small Area, so an ingredient could not be removed anyway. The age cuts of the Income domain (children, over-65s) exist only in the Super Output Area file and are not read. This departs from the brief's general rule (leave out protected characteristics) on purpose, for consistency inside the UK; it is recorded in both docstrings.
2. **Transit: consider shipping with no feed until Translink is converted.** I followed the instruction (`feeds=[Feed("nta", NTA)]`), but the result switches Bus on with 41 connections inside Northern Ireland. Someone in Belfast choosing "Bus" would get a walking-sized area with no explanation. Setting `feeds=None` in `regions/nir.py` (one line) makes the public transport modes show as not available instead. My recommendation is `feeds=None` until the TransXChange step exists; the lead or owner should choose.
3. **What is shown after a place name: the district, not the county, for now.** In the extract (checked with `osmium tags-filter`):
   - level 2: "United Kingdom", "Éire / Ireland", "Isle of Man"
   - level 4: "Northern Ireland / Tuaisceart Éireann" (and "Alba / Scotland")
   - level 5: the four provinces
   - level 6, `boundary=administrative`: the Republic's 26 counties only
   - level 7: Northern Ireland's 11 districts ("Lisburn and Castlereagh District", "Belfast City District", "Derry and Strabane District", ...) and some of the Republic's councils
   - **Northern Ireland's six counties are `boundary=historic` with `admin_level=6`** ("County Antrim", "County Londonderry" with `alt_name=County Derry`). `AdminAreas.wants` (`pipeline/hah/admin.py`) accepts `boundary=administrative` only, so they are not read.

   People write the county ("Lisburn, County Antrim"), but it can't be had without changing a shared file. So: `admin_levels=(4, 6, 7)`, `show_level=7`, `home="Northern Ireland / Tuaisceart Éireann"`. A place shows as "Lisburn, Lisburn and Castlereagh District"; places over the border carry "County Donegal" in their names (level 6), and those in Monaghan and Louth, which have no level 7 area, show nothing after the name. **Suggested fix for the lead:** let `AdminAreas` take the boundary kinds to accept (for `nir`: administrative and historic), then set `show_level=6`; both sides of the border would show their county. I checked the six by name, not every `boundary=historic` object at level 6 in the box.
4. **Box `[-8.3, 53.9, -5.3, 55.4]`** as the lead gave it. Inside: Belfast, Derry, Enniskillen, Newry, Ballycastle, Rathlin, Belleek, Portaferry, Kilkeel; over the border Letterkenny, Donegal town, Monaghan, Cavan, Dundalk. Outside: Sligo, Dublin, Stranraer. The north-east corner holds the tip of Kintyre (Scotland, around -5.7, 55.3), which the island's extract doesn't cover: blank land on the map, no roads. Dropping the north edge to 55.35 would not remove it (Rathlin reaches 55.31 and Malin Head 55.38).
5. **Postcodes from GeoNames, not the ONS directory.** The ONS Postcode Directory has 50,148 BT codes with better points but its BT rows are licensed by Land & Property Services for internal business use only. GeoNames labels its file CC BY 4.0 and doesn't say where the BT points come from. Not used now; the owner's "include all" rule on address licences may apply here, so worth a decision.
6. **Mode label:** `{"train": "Train"}` (the default is "Train, Tube & tram").
7. **Zoopla not re-tested.** The research had a 403 and I was told not to retry, so I made no request. `portals=[]`, `home_links=[]`, `listings=None`: the region shows the apology.
8. `default_view`: centre -6.7, 54.65, zoom 7.3 (my choice; not seen on screen).

## 3. Snippets for the lead session

### `pipeline/hah/known_places.json`

Names checked against the extract ("Derry/Londonderry" is the city node's `name`).

```json
 "nir": [
  {"index": "names", "name": "Belfast", "kind": "city"},
  {"index": "names", "name": "Lisburn", "kind": "city"},
  {"index": "names", "name": "Queen's University Belfast", "kind": "university"},
  {"index": "pc", "code": "BT7 1NN"},
  {"index": "find", "name": "Titanic Belfast"},
  {"index": "addr", "name": "Ormeau Road", "town": "Belfast"}
 ]
```

### `app/src/config.ts` REGIONS

```ts
  nir: { path: "/nir", blurb: "All six counties, and just over the border" },
```

(Also `app/public/_redirects` for `/nir`, a flag in `Flag.tsx`, and `ZONE_REGIONS` in `data/region.ts` for Europe/London. Northern Ireland has no official flag of its own; the Union flag is the only official one. That is a choice for the owner.)

### `app/src/examples.ts`

```ts
  nir: {
    caption: "Within a 20 minute cycle of Queen's University Belfast, in the better half for deprivation",
    image: belfast, // app/src/assets/example-nir.jpg, to be made
    search: {
      targets: [newTarget({ id: "example", label: "Queen's University Belfast", at: [-5.9342, 54.5844], modes: { cycle: 20 } })],
      combine: "all",
      filters: { deprivation: { overall: 6 }, walkability: 0 },
      area: null,
      prefs: { ...DEFAULT_PREFS },
    },
  },
```

### `pipeline/scripts/make_overview_map.py` COUNTRY_REGIONS

```python
    "nir": ("GBR", (-8.3, 53.9, -5.3, 55.4)),
```

Northern Ireland is part of `GBR` in Natural Earth; `home_land` keeps the parts whose middle is in the box, and `great_britain()` already removes the same part from `gb`. Not run: check that the part comes out alone.

### `pipeline/scripts/make_search_corpus.py` COUNTRIES

```python
    "nir": lambda: country_cases("nir", "GB", bbox=[-8.3, 53.9, -5.3, 55.4], admin1={"NIR"},
                                 show=lambda k: f"{k[:-3]} {k[-3:]}"),
```

Postcodes are shown as "BT7 1NN" (a space before the last three characters). I did not read `geonames_places` to confirm what `admin1` expects for the UK ("NIR" is the admin1 code in GeoNames' postcode file; the places file may use a different one): check before running.

### `app/src/search.data.test.ts`

```ts
  nir: [
    { q: "Belfast", expect: { label: "Belfast", kind: "city" }, near: [-5.93, 54.597], km: 4 },
    // OpenStreetMap names the city "Derry/Londonderry": both halves should find it
    { q: "Derry", expect: (r) => /Derry/.test(r.label), near: [-7.32, 54.998], km: 4 },
    { q: "Londonderry", expect: (r) => /Derry/.test(r.label), near: [-7.32, 54.998], km: 4 },
    { q: "BT7 1NN", near: [-5.9344, 54.5848], km: 1 },
    { q: "Queen's University Belfast", near: [-5.934, 54.584], km: 1 },
    // the county is how people write it; it isn't in the admin areas yet (decision 3)
    { q: "Lisburn, County Antrim", expect: (r) => /Lisburn/.test(r.label), near: [-6.047, 54.511], km: 4 },
    { q: "Enniskillen", near: [-7.64, 54.344], km: 4 },
  ],
```

The two I would expect to fail on a first build are "Londonderry" / "Derry" (a slash in the name) and "Lisburn, County Antrim". Neither was run: no geocode build exists yet.

### `docs/DATA-SOURCES.md` entries

**NIMDM 2017 (NISRA): adopted.** The Northern Ireland Multiple Deprivation Measure 2017, Small Area file: `https://admin.opendatani.gov.uk/dataset/e202fde9-7f0b-4d88-8711-e18a8817cff8/resource/b29fa439-a314-4573-889e-648d3a118691/download/nimdm2017-sa.csv` (466 kB, 4,537 rows). Licence: UK Open Government Licence, as the OpenDataNI record states. Ranks only (1 = most deprived) for the overall measure and seven domains; ranked into tenths here. The Super Output Area file (890 areas, 93 columns with each ingredient) was not used: Small Areas are five times finer. From 2017 on 2011 areas; no replacement announced. Disability-related ingredients in four domains, kept as England's are.

**NISRA Small Area boundaries 2011: adopted.** `https://admin.opendatani.gov.uk/dataset/519e5019-6726-445d-8821-12d88f164c1e/resource/b64d8909-883e-42b1-bc79-50dc43f6769e/download/sa2011.json` (GeoJSON, 142 MB, 4,537 polygons, all matched). OGL. **Irish Grid (EPSG:29902) with no CRS declared**: pass `s_srs`. The host answers GET only. NISRA's shapefile links return 404.

**GeoNames `GB_full` for BT postcodes: adopted (fallback).** `https://download.geonames.org/export/zip/GB_full.csv.zip` (15 MB; member `GB_full.txt`). CC BY 4.0 as GeoNames states. 48,990 BT codes in 80 districts, all inside the box. Origin of the BT points not stated.

**ONS Postcode Directory, BT rows: not used, owner to decide.** 50,148 BT codes (49,337 with coordinates). ONS's licences page: BT rows come with "a Northern Ireland End User Licence (for internal business use only)"; commercial use needs a licence from Land & Property Services.

**Code-Point Open: not applicable.** Great Britain only.

**NTA `GTFS_All.zip` (Republic of Ireland): adopted for now, see the warning.** `https://www.transportforireland.ie/transitData/Data/GTFS_All.zip`, CC BY 4.0, 187 MB. Clipped to the Northern Ireland box for 2026-12-15: 1,442 connections (1,426 bus, 16 rail), of which 41 are between two stops in Northern Ireland and 31 cross the border. Not a substitute for Translink.

**Translink TransXChange (OpenDataNI): not yet usable, next job.** OGL, no login. Three packages (Metro and Glider 1.7 MB zipped; Ulsterbus and Goldliner 4.4 MB; NI Railways and Enterprise 111 kB). Needs a converter (below).

**Mobility Database: nothing for Translink.** Only a Belfast bike share entry.

**OSM admin boundaries.** Northern Ireland level 4, districts level 7; the six counties are `boundary=historic` (level 6) and are not read by `AdminAreas`.

**Homes ladder row:**

| Region | 1 API | 2 Scraped | 3 Area links | 4 Apology |
|---|---|---|---|---|
| nir | none found (Daft's partner API has a `ni` country value but keys are for advertisers) | not built. PropertyPal is the only portal with real stock, and it and PropertyNews answered plain requests with a Cloudflare challenge (403), so it would need the listings service's proxy transports and the owner's yes; PropertyPal's `llms.txt` asks agents not to use its map endpoints or internal APIs or build a property database | none usable. Rightmove and OnTheMarket accept the GB polygon links but hold almost nothing (Greater Belfast, about 600,000 people: 5 and 2 homes for sale, 2 and 3 to rent, 2026-12-08). Zoopla's polygon link returned 403 to curl once and was not retried: untested in a browser | **what ships now**: the apology, with no links. The one documented link is PropertyPal's place-name search, `https://www.propertypal.com/search?pt=residential&st=sale|rent&q=<town>&min=&max=&minbeds=&maxbeds=` (from its `llms.txt`; never loaded here). It takes a place name, not coordinates, so `roughLink` would need a `{place}` value (the nearest town to the middle of the area) |

Two things the owner could try by hand in a browser: whether Zoopla's GB polygon link shows Northern Ireland homes (if so, `portals=["zoopla"]` is a one-line change), and how PropertyPal's draw tool writes a drawn shape into its URL.

### `docs/DATA.md` section

```markdown
## Northern Ireland (`nir`)

Built 2026-12-08 (zones and transit only so far).

### Extent
The box -8.3, 53.9 to -5.3, 55.4: Northern Ireland and the Republic's side of the border
(Letterkenny, Donegal town, Monaghan, Cavan, Dundalk). The neighbourhood measure stops at the border.
Miles; UK postcodes (BT).

### Sources and licences
| What | Source | Licence |
|---|---|---|
| Neighbourhood measure | NIMDM 2017, NISRA, Small Area file | OGL v3 |
| Boundaries | NISRA Small Areas 2011 (GeoJSON, Irish Grid) | OGL v3 |
| Roads, places, addresses, walkability | Geofabrik "Ireland and Northern Ireland" | ODbL |
| Postcodes | GeoNames GB_full (BT rows) | CC BY 4.0 |
| Timetables | NTA GTFS_All (cross-border and border counties only) | CC BY 4.0 |

### Outputs (`pipeline/out/nir`)
| File | Size | Count |
|---|---|---|
| zones.pmtiles | 6.2 MB | 4,537 Small Areas, 8 indicators |
| transit/ | 184 kB | 1,442 connections, 781 stops (service date 2026-12-15) |
| postcodes (not yet built) | | 48,990 codes, 80 districts expected |

### Spot checks
Shankill, Falls and Creggan are in the most deprived tenth; Malone and Hillsborough in the least;
Belleek ranks 2 of 10 on access to services.
```

## 4. What didn't work, and loose ends

- **Two copies of the NTA feed in the cache.** I was told to use `Source(key="transit/ie/gtfs-all.zip", ..., attribution="National Transport Authority (Transport for Ireland)")` and did. The Ireland agent's `regions/ie.py` uses `key="transit/ie/nta-all.zip"` and an attribution ending "timetables". Both files now exist in `hah-data-cache/transit/ie/` (187 MB each). The lead should make the two modules agree and delete the spare.
- **The county after a place name** needs a change to `pipeline/hah/admin.py` (decision 3).
- **A TransXChange converter is the real transit job.** What it needs, from the research (the XML was not opened in this session):
  - Discovery: file names carry dates and resource URLs change with each upload, so find the current files through `https://admin.opendatani.gov.uk/api/3/action/package_search?q=translink` (a small fetch function with its own cache file, like the paged ArcGIS ones), not fixed `Source` URLs.
  - Files: Metro and Glider (1.7 MB zip, one 101 MB XML, valid 2026-11-12 to 2027-06-30); Ulsterbus and Goldliner (4.4 MB zip, two XML files, 156 MB); NI Railways and Enterprise (111 kB zip, 5.6 MB XML). **The rail file is valid only to 2026-12-13, before the build's service date of 2026-12-15**: a newer one is needed.
  - Stops: `StopPoint` elements carry `Longitude` and `Latitude` inline (2,090 in the Metro file, 115 in rail), so no NaPTAN join.
  - Times: in TransXChange a `VehicleJourney` has a departure time and points to a `JourneyPattern`, whose timing links give run and wait times between stops; stop times are the running sum.
  - Calendars: each service has an `OperatingPeriod` and each journey an `OperatingProfile` (days of the week, bank holiday rules, special days, and often school-day rules through `ServicedOrganisation`). The build only needs one date, so the reader can evaluate "does this journey run on the service date" directly rather than writing a full calendar.
  - Output: the simplest fit is to write a small GTFS zip per package into `hah-data-cache/transit/nir/` (stops, routes, trips, stop_times, a one-day calendar) so `Feed` and the transit step work unchanged. Route types: Metro and Ulsterbus bus (3), Glider bus, Goldliner as coach (`Feed(..., coach=True)` on its own file, or route type 200), NI Railways and Enterprise rail (2).
  - Existing tools to try first: planarnetwork's `transxchange2gtfs` (the author of the GB rail GTFS the region already uses); `gtfsni` on PyPI (unofficial, untried). 258 MB of XML wants a streaming parser.
- The profile "gb" exists and fits (mph; 30/60/70; `maxspeed` tagged in mph). Not measured against any reference.
- The overview-map and corpus snippets were written from reading the scripts, not run.
- `ruff` isn't installed in the pipeline environment, so the new files were not linted.
