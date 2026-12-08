# Ireland (`ie`): implementation report

2026-12-08. Worktree `the repo`.

Files created (nothing else touched, no git commands):

- `pipeline/hah/zones/ie.py`
- `pipeline/hah/regions/ie.py`
- `pipeline/tests/test_ie.py` (13 tests; `uv run pytest -q tests/test_ie.py tests/test_country.py`: 22 passed)

Built into `pipeline/out/ie/`: zones and transit only (15 MB). Roads, geocode, walkability and
basemap were not run.

## 1. What was built, and the numbers

### Zones

- **18,899 zones written of 18,919 Small Areas** (Census 2022). The 20 without a figure have
  too few people in work, with a completed education, or in households for any rate (fewer than
  20 in the denominator): seven of them are UCD's Belfield campus (Clonskeagh-Belfield), others
  Maynooth, the University of Limerick (Ballysimon), halls and institutions.
- `zones.pmtiles` 12.7 MB, built in 10 s. Sources cached in `hah-data-cache/ie/`: SAPS CSV
  39.6 MB, boundaries GeoJSON 38.6 MB (+ the WGS84 lines made from it): 97 MB in all.
- Indicators (all three featured): `overall` "Economic hardship" (chip "Hardship", scale Most
  hardship → Least hardship, the US states' hardship levels: "Avoid the highest 30%", "Lower
  half"…), `education`, `employment`. 18,899 / 18,887 / 18,906 areas have each.
- The index: five rates from SAPS, standardised, equal weights, an area needs three of the five;
  ranked into tenths among Ireland's Small Areas, 10 = least hardship.
  1. unemployed (incl. looking for a first job) / labour force (theme 8)
  2. education ceased at lower secondary or before / adults who answered (theme 10)
  3. no ordinary degree or higher / adults who answered (theme 10)
  4. semi-skilled + unskilled social class / everyone with a class (theme 9)
  5. households renting from a local authority / households who answered (theme 6)
  `education` = 2 and 3 together; `employment` = 1 alone.
- **Validation: Spearman correlation with Pobal HP 2022 over the 18,899 scored Small Areas =
  0.916** (education alone 0.893, unemployment alone 0.736). Pobal's scores were the research
  session's one fetch from Pobal's public ArcGIS layer (`research/ie/pobal_sa_2022.json`); they
  are not in the cache, the build or the module.
- Spot checks (overall tenths of the Small Areas in each Electoral Division):
  - Foxrock-Carrickmines (Dublin): 18 of 20 areas are 10, the others 9 and 7.
  - Blackrock-Carysfort: 16 of 20 are 10. Clontarf East B: 17 of 28 are 10.
  - Ballymun B (Dublin): 13 of 15 are 1, two are 2. Priorswood B (Darndale): all 7 are 1.
  - Knocknaheeny (Cork): 11 of 13 are 1. Galvone B and Ballynanty (Limerick): 1s.
  - Tallaght-Jobstown: 21 areas at 1 but the rest spread up to 9 (the ED also holds newer estates): a reminder that the ED name on a zone is not the zone.
- Zone names: Small Areas have none, so each carries its Electoral Division's name in sentence
  case ("Arran Quay B", "Dún Laoghaire-East Central", "Carrick-on-Suir Urban"). All 18,919
  match Pobal's own spelling of the ED name, ignoring case.

### Transit

`uv run hah build ie --only transit --out out` (14 s; the feed is 187 MB in
`hah-data-cache/transit/ie/nta-all.zip`).

- Service date **Tuesday 2026-12-15**, window 07:00 to 09:00.
- One feed, `nta`: **96,878 connections: bus 92,549, rail 1,320, tram 3,009**; 12,112 stops,
  4,301 trips. Modes offered: bus, train, transit. No coach mode: the feed files Expressway,
  Citylink, Aircoach and the rest as ordinary buses (route type 3), so they are in "bus".
- The rail number looked small, so I counted it straight from the feed: on that day there are
  880 train trips (Irish Rail, which includes the DART), 1,225 Luas trips and 22,239 bus trips;
  hops lying wholly inside 07:00 to 09:00 are exactly 1,320 rail (160 trains), 3,009 tram (186
  trams) and 92,549 bus. All-day rail hops: 10,436. So the build reads all of it; Ireland's
  railway is that small.
- Feeds skipped: none. `agency_timezone` is Europe/London for every agency (same clock; shift 0).
- **FlixBus: no feed.** `https://gtfs.gis.flix.tech/gtfs_generic_ie.zip` answers 403 (the
  bucket's "not there"), so no `flix-ie`.
- Not included: Translink's services inside Northern Ireland (the box covers the north, so
  Belfast-to-Lisburn by bus isn't in this region's timetables; the cross-border Enterprise and
  coaches are, with 252 stops in the north). If the `nir` module reads Translink's feed, adding
  the same `Feed` to `ie.feeds()` would fill it. Also not included: the Arranmore ferry's own
  feed (the only active Irish feed in the Mobility Database that isn't an NTA file).

## 2. Decisions for the owner to check

Made by the lead session (recorded in both docstrings):

1. **Own index from CSO SAPS, not Pobal HP.** Pobal's Small Area scores carry no licence
   statement, and age dependency and lone-parent ratio are ingredients of its one score.
2. **The whole island as the box**; the measure covers the Republic only; coverage note:
   "Economic hardship is only measured in the Republic of Ireland. Northern Ireland has its own
   map on this site and no figures here, so places north of the border are left out when you use it."
3. No addresses beyond OSM; Eircode routing keys only; NTA feed alone; no homes.

Made by me while implementing:

4. **Five measures, not six.** Dropped after measuring:
   - households without a car: rank correlation with Pobal only 0.35 (it says "city centre" as
     much as "hardship"); with it as a sixth measure the index fell from 0.916 to 0.873;
   - households without internet (0.58): follows the age of the residents, so left out as a
     proxy for age even though it is not itself protected;
   - persons per room (0.07 here): follows household size, so family status.
   Kept: council renting (tenure; the lead allowed it). Borderline in principle: it is where
   social housing is, which is what a hardship index is expected to show; say if it should go
   (without it and with four measures the correlation is 0.926).
5. **Social class** (semi-skilled and unskilled) is occupation-based, not a protected class.
   Denominator: people with a class (the "all others gainfully occupied and unknown" class,
   17% of people, is left out of it).
6. **`education` is two measures** (left school early; no degree), not one: the lead's note said
   "from their single measures". `employment` is the unemployment rate alone.
7. Education in SAPS is "people aged 15+ whose education has ceased", so areas of older people
   score lower on it. That is inherent in the census table and is the same in Pobal's index.
8. No clipping of extreme rates (the US index clips at ±3 standard deviations; `combine` in
   `zones/index.py` doesn't, and I couldn't edit it). With a 20-person minimum denominator the
   effect is small.
9. Only the overall indicator has the hardship wording for its levels ("Lowest 30%"); education
   and employment keep the shared "Best 30%" levels. `index_meta` has no way to set levels per
   indicator, so `hardship_meta` replaces them on the first indicator after the call. A
   `levels=` field on `Indicator` would be cleaner (shared file: not edited).
10. **Admin levels (2, 4, 6), show 6, home "Éire / Ireland"**, read from the extract: level 2 has
    "Éire / Ireland", "United Kingdom" and "Isle of Man"; 4 "Northern Ireland / Tuaisceart
    Éireann" (and Scotland); 5 the four provinces; 6 exactly the 26 counties ("County Meath");
    7 a mix of the Republic's city/county councils and Northern Ireland's 11 districts; 8
    municipal districts; 9 Electoral Divisions (3,627); 10 townlands (61,173). So a place in the
    north shows no county and has "Northern Ireland / Tuaisceart Éireann" among its names.
    **To check when geocode is built:** the county relations have no `short_name`, so "Kells,
    Meath" and "Kells, Co. Meath" may not match "County Meath" (`ALSO_TAGS` in `admin.py` reads
    official/short/alt names and name:en, which is also "County Meath"). If they don't, the fix
    is in shared code (strip "County "/"Co. " when matching), not here.
11. Road profile `ie` exists (`roads/profiles.py`): used as is.
12. `language=None`: addresses are written the English way. Townland addresses with no street
    or number can only be found by the townland's name (they are in OSM as places).

Canonical ids: nothing left out for want of one. The index has no income, crime or health domain
(SAPS has no income; recorded crime is by Garda station; general health sits with disability).

## 3. Snippets for the lead session

### `pipeline/hah/known_places.json`

All checked in the extract (name tags as shown):

```json
"ie": [
  {"index": "names", "name": "Dublin", "kind": "city"},
  {"index": "names", "name": "Cork", "kind": "city"},
  {"index": "names", "name": "Galway", "kind": "city"},
  {"index": "names", "name": "Trinity College Dublin", "kind": "university"},
  {"index": "pc", "code": "D02"},
  {"index": "pc", "code": "F12"},
  {"index": "find", "name": "Guinness Storehouse"},
  {"index": "addr", "name": "Grafton Street", "town": "Dublin"}
]
```

(The University of Galway is `Ollscoil na Gaillimhe - University of Galway` in OSM, with
`name:en` "University of Galway": a good search case, a poor known-place.)

### `app/src/config.ts` REGIONS

```ts
ie: { path: "/ie", blurb: "All 26 counties" },
```

### `app/src/examples.ts`

```ts
ie: {
  caption: "Within a 20 minute bike ride of Trinity College Dublin, avoiding the areas with the most hardship",
  image: trinity, // import trinity from "./assets/example-ie.jpg" (to be captured)
  search: {
    targets: [newTarget({ id: "example", label: "Trinity College Dublin", at: [-6.2546, 53.3438], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: { overall: 4 }, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

### `make_overview_map.py` COUNTRY_REGIONS

```python
"ie": ("IRL", (-11.0, 51.2, -5.3, 55.6)),
```

Natural Earth's IRL is the Republic only, so the shape drawn is the Republic although the
region's box is the island. Northern Ireland is part of GBR there: check how `great_britain()`
treats it, and what the `nir` agent proposes, so the two shapes meet at the border.

### `make_search_corpus.py` COUNTRIES

```python
"ie": lambda: country_cases("ie", "IE", bbox=[-10.7, 51.3, -5.3, 55.5]),
```

ISO code `IE`. The built postcodes are three-character routing keys, shown as they are ("D02",
"D6W": no space, so the default `show` is right). A whole Eircode is written "D02 PN40", after
the town or county: "College Green, Dublin 2, D02 PN40". GeoNames `IE` places are the Republic
only, so the corpus has no places in the north (the box has them). People write "Co. Meath" and
"Dublin 8" (a postal district: level 8 in OSM, not kept).

### `app/src/search.data.test.ts`

```ts
ie: [
  { q: "Dublin", expect: { label: "Dublin", kind: "city" }, near: [-6.2603, 53.3498], km: 5 },
  { q: "Cork", expect: { label: "Cork" }, near: [-8.4756, 51.8985], km: 5 },
  { q: "University of Galway", expect: (r) => /Galway|Gaillimhe/.test(r.label), near: [-9.0605, 53.279], km: 2 },
  { q: "D02", expect: (r) => /D02/.test(r.label), near: [-6.2543, 53.34], km: 2 },
  { q: "D02 PN40", expect: (r) => /D02/.test(r.label), near: [-6.2543, 53.34], km: 2 }, // falls back to the routing key
  { q: "Kells, County Meath", expect: (r) => /Kells/.test(r.label), near: [-6.879, 53.727], km: 3 }, // not Kells in Kilkenny or Antrim
  { q: "Clifden", expect: { label: "Clifden" }, near: [-10.019, 53.489], km: 3 },
  { q: "Grafton Street, Dublin", expect: (r) => /Grafton/.test(r.label), near: [-6.2597, 53.3418], km: 1 },
],
```

(Coordinates from the research report, GeoNames and the extract; none run against a build,
since geocode isn't built yet. "Kells, Co. Meath" is the one people would really type: add it
once decision 10's check is done.)

### `docs/DATA-SOURCES.md`

Replace the three "Ireland" rows in the to-verify table (lines 1526-1528) with sections:

**Ireland: CSO Census 2022 Small Area Population Statistics (SAPS)**: adopted (2026-12-08).
`https://www.cso.ie/en/media/csoie/census/census2022/SAPS_2022_Small_Area_UR_171024.csv` (39.6 MB,
795 columns of counts, 18,919 Small Areas and a national row; page:
`cso.ie/en/census/census2022/census2022smallareapopulationstatistics/`). Licence CC BY 4.0 as
data.gov.ie lists CSO data (the CSO's own copyright page returned 404 on the day: its wording is
unread). Used for homearea.info's own hardship index (`zones/ie.py`): five rates (unemployment,
early school leaving, no degree, semi- and unskilled class, council renting), equal weights,
18,899 areas scored. Themes on age, families, migration, ethnicity, religion, Irish, disability,
carers and health are not read. No income or crime at this level.

**Ireland: Pobal HP Deprivation Index 2022**: rejected for publishing, used once to validate.
Small Area scores are on Pobal's public ArcGIS layer
(`services8.arcgis.com/AF8wcIoCeDo33LsM/…/PobalHPDeprivationIndexSmallArea2022/FeatureServer/84`,
18,919 rows) with no licence statement (its CC BY 4.0 files stop at Electoral Division), and
the single score includes age dependency and lone-parent ratio. Our index's Spearman correlation
with it: 0.916.

**Ireland: Small Area boundaries 2022 (Tailte Éireann)**: adopted. "CSO Small Areas - National
Statistical Boundaries - 2022 - Generalised 20m", ArcGIS item `9472cff586d74f2ba3c240d4344c5720`,
GeoJSON 38.6 MB in EPSG:2157
(`data-osi.opendata.arcgis.com/api/download/v1/items/9472cff586d74f2ba3c240d4344c5720/geojson?layers=0`).
CC BY 4.0 (the item's own text). `SA_PUB2022` = SAPS `GEOGID` for all 18,919; `ED_ENGLISH`
names each zone.

**Ireland: addresses**: none open (Eircode's ECAD and GeoDirectory are sold; no OpenAddresses
source). OSM only: about 17% of dwellings on the island have a house number.

**Ireland: Eircode routing keys (GeoNames)**: adopted. `download.geonames.org/export/zip/IE.zip`,
CC BY 4.0, 139 routing keys, one point each. No open file of whole Eircodes; the app falls back
to the routing key.

**Ireland: NTA `GTFS_All.zip`**: adopted.
`https://www.transportforireland.ie/transitData/Data/GTFS_All.zip`, 187 MB, rebuilt daily, no
key; "This data is licensed under CC BY 4.0" (`transportforireland.ie/transitData/PT_Data.html`).
102 agencies, 831 routes. Row for the transit feeds table:

| Region | Feed | Licence and terms | Numbers (2026-12-15 timetables) |
|---|---|---|---|
| ie | NTA / Transport for Ireland, `GTFS_All.zip` (every licensed operator: Dublin Bus, Bus Éireann, Go-Ahead, Irish Rail with DART, Luas, Local Link, private coaches; cross-border services) | CC BY 4.0 (publisher's page) | 96,878 connections 07:00-09:00: bus 92,549, rail 1,320, tram 3,009; 12,112 stops; coaches are filed as buses. FlixBus has no Irish feed (403). Translink's services within Northern Ireland are not in it |

**Ireland: OSM**: Geofabrik `europe/ireland-and-northern-ireland` (420 MB; no separate file for
either part). Admin levels as in decision 10 above.

Homes ladder row ("What each region has today"):

| Region | 1 API | 2 Scraped | 3 Area links | 4 Apology |
|---|---|---|---|---|
| ie | none open to us: Daft's documented API (`api.daft.ie/doc/v3/`) gives keys to advertisers through an account manager, and has no geographic filter beyond named areas (2026-12-08) | not built. daft.ie, rent.ie, property.ie (one owner) and myhome.ie all answered plain requests with 403 on the first try, and we stopped there. **Lead for Andrew to approve:** Daft's own gateway (`gateway.daft.ie`, POST `/api/v2/ads/listings`, headers `brand: daft`, `platform: web`) takes a box (`geoFilter` `MAP_SEARCH`: top, left, right, bottom) or a point and radius, per two public clients on GitHub; not called by us. A box plus our own point-in-polygon filter would do, through the listings service's transports (an Irish proxy), as Funda's was | none found: no URL form on Daft or MyHome is known to carry a drawn shape (neither site could be loaded to check) | **what the region ships with**: the "no homes to show here yet" apology, with no links at all, because no radius or box link could be verified either (Daft's known URLs take its own area slugs, not coordinates). Someone opening a Daft map search in a real browser and copying the address bar would settle rungs 3 and 4 |

### `docs/DATA.md` section

**Ireland (`ie`)**: the whole island as the box `[-10.7, 51.3, -5.3, 55.5]`; figures for the
Republic only.

- Zones: homearea.info's economic-hardship index from CSO Census 2022 SAPS (CC BY 4.0) on
  Tailte Éireann's Small Areas 2022 (CC BY 4.0, generalised 20 m). 18,899 of 18,919 Small Areas
  (about 270 people each); indicators overall, education, employment; `zones.pmtiles` 12.7 MB;
  built in 10 s. Spearman 0.916 against Pobal HP 2022. Spot checks: Foxrock-Carrickmines 18 of
  20 areas in the top tenth; Ballymun B 13 of 15 and Priorswood B 7 of 7 in the bottom tenth.
- Transit: NTA `GTFS_All.zip` (CC BY 4.0), service date 2026-12-15: 96,878 connections (bus
  92,549, rail 1,320, tram 3,009), 12,112 stops; 1.7 MB of tiles; built in 14 s.
- Postcodes: 139 Eircode routing keys (GeoNames, CC BY 4.0).
- Roads, places, walkability, basemap: Geofabrik "Ireland and Northern Ireland" (420 MB), road
  profile `ie`: to be built by the lead session (sizes and counts to add).
- Addresses: OpenStreetMap only. Homes: none (the apology).

## 4. What didn't work, or is left

- **FlixBus** has no Irish feed (403).
- **Homes**: nothing; see the ladder row. The region can't be called done under the "no region
  ships without homes" rule until the Daft gateway lead is approved and built, or a link is
  verified in a browser.
- **Levels wording** needed a post-edit of the meta (decision 9).
- `ruff` isn't installed in the pipeline's environment, so the files weren't linted; the tests pass.
- Not measured: search (no geocode build), driving speeds (`ie` profile is untuned; the 60 km/h
  rural local limit of February 2025 is in the profile's `ie:local`), transit accuracy against
  TravelTime (needs the owner's go-ahead).
- The coverage note assumes a `nir` region will be published. If Ireland ships first, the
  sentence "Northern Ireland has its own map on this site" is false until then.
- The overview map: Natural Earth has no all-island shape; see the note under COUNTRY_REGIONS.
