# Sweden (`se`): implementation report, 2026-12-08

Files created (nothing else touched, no git commands):

- `pipeline/hah/zones/se.py`
- `pipeline/hah/regions/se.py`
- `pipeline/tests/test_se.py` (15 tests; `uv run pytest -q tests/test_se.py tests/test_country.py`: 24 passed)

Built into `pipeline/out/se/`: `zones.pmtiles`, `zones-meta.json`, `transit/`, `transit-meta.json`.
Roads, geocode, walkability and basemap were not run.

## 1. What was built, and the numbers

### Zones: SCB's socio-economic index, worked out per DeSO

- **6,160 zones written of 6,160 DeSO 2025 areas** (SCB's published total). Every area has all
  three ingredients for 2024, so none is left out. `zones.pmtiles` 15.3 MB; the step takes 12 s
  once the boundaries are cached.
- **It was possible at DeSO level, with one stand-in.** Ingredients, all for 2024 on DeSO 2025:
  - V1 low economic standard: `TAB6685`, `000008AC`, all ages. SCB's own figure. Whole percentages.
  - V2 pre-secondary education only: `TAB6534`, level `21` over everyone aged 25 to 65 in the
    table (those with no level recorded included; that matches the official V2 better than
    leaving them out: 0.997 against 0.995).
  - V3 **stand-in**: unemployed as a share of the population aged 20 to 65 (`TAB6680`,
    `0000089W` / `0000089Y`, both sexes). SCB publishes nothing per DeSO on the length of social
    assistance or unemployment, which is what the official V3 measures.
  - Formula: SCB's, (V1 + V2 + V3) / 3, then ranked into tenths, 10 = lowest score = best conditions.
- **Validation against the official RegSO index** (`TAB6586`, 2024; DeSO figures added up to RegSO
  weighted by population; `zones_se.compare_with_official()` repeats it on the cached files):

  | | Pearson | Spearman | mean difference (points) | RegSO compared |
  |---|---|---|---|---|
  | **Index made here vs published index** | **0.997** | **0.997** | **0.56** | 3,362 |
  | V1 (low economic standard) | 0.9997 | | 0.20 | 3,363 |
  | V2 (pre-secondary education) | 0.997 | | 0.32 | 3,363 |
  | V3 stand-in (unemployed / population 20-65) | 0.92 | 0.87 | 1.73 | 3,362 |

  (One RegSO, `2523R011`, has no published figure.) The stand-in is the weak part on its own, but it
  is a third of the index and moves with the other two, so the index holds.
- **Other candidates for V3, measured the same way and not used:**

  | Candidate | vs official V3 (Pearson / Spearman) | index vs official (Pearson / Spearman) | why not |
  |---|---|---|---|
  | Share of adults with any social assistance in the year (`TAB6683`, component 170) | 0.92 / 0.83 | 0.997 / 0.993 | **suppressed in 690 of 6,160 DeSO**; whole percentages (24 distinct values) |
  | Unemployed / labour force 20-65 | 0.92 / 0.88 | 0.997 / 0.996 | slightly worse on the index than over the population |
  | Share with labour-market support (`TAB6683`, component 110) | 0.87 / 0.82 | 0.996 / 0.995 | worse |
  | Not employed / population 20-65 | 0.75 / 0.79 | 0.980 / 0.977 | counts students and the retired |
  | Unemployed + social assistance | 0.95 / 0.90 | 0.995 / 0.991 | needs the suppressed table |

- **Indicators** (4): `overall` "Socio-economic conditions" (chip "Conditions", scale "Greatest
  challenges" to "Best conditions"), `income` (V1), `education` (V2), `employment` (the stand-in).
  Featured: overall, income, education. Nothing for crime, health, housing, access: SCB has none at this level.
- **Spread:** overall, education and employment have 616 areas in every tenth. **Income is
  lumpy** (332 to 779 a tenth): V1 is published in whole percentages, 71 distinct values, and
  equal values share a tenth.
- **Score range:** 0.8 to 43.8, median 7.4 (official RegSO index: 1.2 to 38.2, median 7.45).
- **Spot checks:**
  - Rinkeby, Stockholm (six DeSO): score 25.9 to 33.0; overall, income, education, employment all 1.
  - Vivalla, Örebro (four DeSO): 35.2 to 38.4; all 1. Hammarkullen centrala, Göteborg: 29.8 and 36.2; all 1.
  - Djursholm södra, Danderyd (three DeSO): 1.7 to 2.7; overall 10. Ålsten, Bromma: 1.6 and 1.9; overall 10.
  - The five highest scores are in Gamlegården (Kristianstad), Rosengård's Herrgården and
    Törnrosen (Malmö) and Kronogården (Trollhättan); the lowest is Södra Ängby (Stockholm), 0.8.
- **Names:** a DeSO has no name, so each shows its RegSO's ("Rinkeby", "Djursholm södra"), from the
  WFS's RegSO attributes (a 166 kB CSV, no shapes). Several DeSO share a name. Malmö's 91 RegSO are
  published as "RegSO-Lindängen": the prefix is dropped.
- **Boundaries:** `stat:DeSO_2025` as a GeoPackage from `geodata.scb.se` (41.8 MB, about 2.5
  minutes; EPSG:3006 → WGS84 by `ogr2ogr`). Bounds 10.594, 55.137 to 24.178, 69.060.
- **Cache** (`hah-data-cache/se/`, 95 MB): the GeoPackage, its GeoJSON lines (51 MB), four SCB CSVs, the names CSV.

### Transit

- **Service date 2026-12-15** (a Tuesday), window 07:00 to 09:00.
- One feed, `sverige` (GTFS Sverige 2 from `https://api.resrobot.se/gtfs/sweden.zip`, 72.0 MB, no key asked today):
  **412,380 connections**: bus 387,762; tram 12,537; metro 5,833; rail 5,581; ferry 667; coach 0.
  43,540 stops, 24,485 trips. 10 MB written. Modes offered: bus, train, any public transport.
- **Rail checked against the raw feed:** 6,369 rail departures in the window (SL's commuter
  trains 2,606, Skånetrafiken 836, Västtrafik 751, Öresundståg 452, Mälartåg 352, SJ 300, and
  the rest), which fits 5,581 connections. It is right, not thin: the country has few trains outside the three cities.
- **Feeds skipped: none.** Not read on purpose: Trafiklab's key-only feeds (GTFS Sweden 3, GTFS
  Regional), and the Mobility Database's other Swedish feeds (each is one operator's part of the
  national feed and would count it twice). `gtfs_generic_se.zip` at FlixBus answers 403: no feed
  for Sweden; FlixBus is an agency inside the national feed.
- Left out by the transit step itself: 2,015 trips of route type 1501 (taxi: on-demand services).

## 2. Decisions for the owner to check

1. **DeSO, with a stand-in for the third ingredient** (above). The alternative is the official
   index as published for 3,363 RegSO: exact, but areas twice the size. The figures above are the
   case for DeSO. The help text says "homearea.info works it out for each neighbourhood from the
   same statistics", and the attribution says SCB publishes it for larger areas only.
2. **"Employment" is plain unemployment**, not the official "long-term assistance and/or long-term
   unemployment". Its help says only "the share of people aged 20 to 65 who are unemployed".
3. **Protected characteristics:** none of the three ingredients is one. Not read, though in the
   same SCB folders: background, region of birth, citizenship, age, civil status, household type
   (`TAB6571`, `TAB6572`, `TAB6569`, `TAB6574`, `TAB6570`, `TAB6568`), `TAB5723`, `TAB5741`, and the
   sickness and disability benefit figure (`TAB5751`). The tables used also come by age band and
   sex; only "all ages" and "both sexes, 20 to 65" are requested, and the reader ignores any other row (tested).
4. **Reference year 2024 for everything**, the official index's latest. `TAB6534` and `TAB6680`
   also have 2025, but `TAB6685` does not, and from 2025 SCB adds random noise to counts.
5. **Admin levels are (2, 4, 7), not (4, 7).** `AdminAreas` marks a place "away" unless the
   `home` name is among the areas it sits in (`admin.py`, `_entry`), so the country's own level
   has to be collected for `home="Sverige"` to match. **`regions/no.py` has (4, 7) with
   `home="Norge"`: by that code every Norwegian place would be marked away. Worth a look.**
   `show_level=4` (län) as told; the research notes Swedes disambiguate by kommun at least as often.
   "Sverige" as the level 2 name was not checked in the extract (it was still downloading).
6. **Profile `no`** stands in. Sweden's general limits: **urban 50, rural 70, motorway 110** km/h.
   Implied tags to add with a Swedish profile: `SE:urban` 50, `SE:rural` 70, `SE:motorway` 110, `SE:zone30` 30.
7. **Homes: rentals only.** See the ladder row below.
8. **The ring includes Copenhagen and the Danish side of the Øresund** (inside the 25 km margin),
   with roads and places from the Swedish extract's margin only, and no neighbourhood figure.
9. `default_view` is centre 16.0, 62.0 at zoom 4.2 (my choice; Sweden is 1,570 km tall).

## 3. Snippets for the lead session

### `pipeline/hah/known_places.json`

```json
"se": [
 {"index": "names", "name": "Stockholm", "kind": "city"},
 {"index": "names", "name": "Göteborg", "kind": "city"},
 {"index": "names", "name": "Lunds universitet", "kind": "university"},
 {"index": "pc", "code": "752 37"},
 {"index": "find", "name": "Vasamuseet"},
 {"index": "addr", "name": "Drottninggatan", "town": "Stockholm"}
]
```

(Not run against a geocode build: none exists yet. The university's exact `name` tag in OSM should be checked there.)

### `app/src/config.ts` REGIONS

```ts
se: { path: "/se", blurb: "All 21 counties" },
```

### `app/src/examples.ts`

```ts
se: {
  caption: "Within a 20 minute bike ride of Stockholm Central, in the better half for socio-economic conditions",
  image: stockholm,
  search: {
    targets: [newTarget({ id: "example", label: "Stockholm Central", at: [18.0586, 59.3303], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: { overall: 6 }, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

(The coordinates are from memory, not fetched: check them against the build. Needs a picture, `example-se.jpg`.)

### `pipeline/scripts/make_overview_map.py` COUNTRY_REGIONS

```python
"se": ("SWE", (10.0, 55.0, 25.0, 69.5)),
```

### `pipeline/scripts/make_search_corpus.py` COUNTRIES

```python
"se": lambda: country_cases("se", "SE", bbox=[10.58, 55.0, 24.88, 69.42]),
```

A postcode is shown as "123 45" (a space after the third digit); people also type "12345". I did not
read `country_cases` to see how it takes a display format: check it writes the space.

### `app/src/search.data.test.ts`

```ts
se: [
  { q: "Stockholm", expect: { label: "Stockholm", kind: "city" }, near: [18.07, 59.33], km: 5 },
  { q: "Göteborg", expect: (r) => /Göteborg|Gothenburg/.test(r.label), near: [11.97, 57.71], km: 5 },
  { q: "Lunds universitet", expect: (r) => /Lunds universitet/i.test(r.label), near: [13.2, 55.71], km: 3 },
  { q: "752 37", expect: (r) => /752\s?37/.test(r.label), near: [17.645, 59.858], km: 6 },
  { q: "Kiruna", expect: { label: "Kiruna" }, near: [20.3, 67.85], km: 8 },
],
```

Stockholm, Göteborg, Kiruna and the university are the research's Nominatim points; "752 37" is
GeoNames' point for the code (59.8585, 17.6454, Uppsala's town point: GeoNames puts every code at
its town). Kiruna's centre is being moved, hence 8 km.

### `docs/DATA-SOURCES.md`

```markdown
### Sweden (`se`)

**SCB socio-economic index, worked out per DeSO: adopted.** Statistics Sweden publishes a
"Socioekonomiskt index" (table `TAB6586`; the Segregationsbarometern's measure) for 3,363 RegSO
areas: the mean of three percentages (low economic standard; pre-secondary education only;
social assistance for ten months or more and/or unemployed over six), higher = worse. We make
the same index for the 6,160 DeSO 2025 areas (232 to 3,041 people, median 1,657) from SCB's DeSO
tables for 2024: `TAB6685` (low economic standard, exact), `TAB6534` (education 25 to 65, exact)
and, as a stand-in for the third, the unemployed as a share of people aged 20 to 65 (`TAB6680`):
SCB publishes nothing per DeSO on long-term assistance or unemployment. Added up to RegSO it
correlates 0.997 with the published index (Pearson and Spearman; mean difference 0.56 points;
the stand-in alone 0.92). API: `https://statistikdatabasen.scb.se/api/v2/tables/<table>/data?…&outputFormat=csv`
(no key; ISO-8859-1; 150,000 cells a request, 30 calls per 10 seconds). Licence as read on
`https://www.scb.se/vara-tjanster/oppna-data/`: CC0 ("Vi använder licensen CC0 för dessa data");
SCB suggests "Källa: SCB". 6,160 zones written. No ingredient is a protected characteristic.

**The official index per RegSO (`TAB6586`): used as the check only.** Exact, but areas twice the
size, and no finer domains. The fallback if the DeSO version is not wanted.

**Social assistance per DeSO (`TAB6683`, component 170): rejected** as the third ingredient:
suppressed in 690 of 6,160 areas, and whole percentages.

**Not read (protected characteristics):** SCB's DeSO tables by Swedish or foreign background,
region of birth, citizenship, age, civil status and household type (`TAB6571`, `TAB6572`,
`TAB6569`, `TAB6574`, `TAB6570`, `TAB6568`), `TAB5723`, `TAB5741`, and Ohälsotalet (`TAB5751`,
sickness and disability benefit days).

**DeSO 2025 boundaries: SCB open geodata**, CC0. WFS `https://geodata.scb.se/geoserver/stat/wfs`
(no fees, no constraints), layer `stat:DeSO_2025` as a GeoPackage (41.8 MB, EPSG:3006, about 2.5
minutes: the server is slow). RegSO names from `stat:RegSO_2025` with `propertyName=regsokod,regsonamn&outputFormat=csv`
(166 kB, a second). The polygons include lakes and coastal water; not clipped to land.

**Addresses: none adopted.** Lantmäteriet's Belägenhetsadress is free (CC BY 4.0 in its STAC
catalogue) but needs a Geotorget account and a legal review: its files answer 401. OpenStreetMap
has 1,010,072 house numbers, about 27% of some 3.7 million. OpenAddresses has 18 municipal
sources (Stockholm, Göteborg, Malmö, Uppsala and others): not read yet. Overture has none for Sweden.

**Postcodes: GeoNames `SE.zip`**, CC BY 4.0: 18,887 five-digit codes ("123 45") but only 1,613
distinct points (a code sits at its town's point). No open national file exists.

**GTFS Sverige 2: adopted.** Samtrafiken through Trafiklab, CC0 1.0
(`https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/`). `https://api.resrobot.se/gtfs/sweden.zip`
answers without a key (72.0 MB, 75 agencies) although the page documents `?key=`; the Mobility
Database keeps the same file at `https://files.mobilitydatabase.org/mdb-2661/latest.zip`. Stop
areas, not platforms; no shapes. 2026-12-15: 412,380 morning connections (bus 387,762, tram
12,537, metro 5,833, rail 5,581, ferry 667), 43,540 stops.

**GTFS Sweden 3 and GTFS Regional: rejected for now.** `opendata.samtrafiken.se` answers 403
without a key (free with a Trafiklab account). Keyless copies are in the Mobility Database
(`mdb-2939`, 970.6 MB): more detail (platforms), not inspected.

**FlixBus:** no feed for Sweden (`gtfs_generic_se.zip`: 403); it is an agency in GTFS Sverige 2,
filed as buses, so there is no Coach mode.
```

Homes ladder row:

```markdown
| se | none: Booli's API needs a registered caller id; HomeQ's documented API gives keys to landlords only | not built. HomeQ's search (`POST api.homeq.se/api/v3/search` with `geo_bounds`; 242 rentals in a box over Göteborg, all 50 returned inside it, 2026-12-08) and Bostadsförmedlingen i Stockholm (`bostad.stockholm.se/AllaAnnonser/`, 491 listings with coordinates) answer plain requests: candidates for a rentals adapter. For sale: Hemnet and Booli answer 403 (Cloudflare), Qasa 429 | none found: no Swedish portal was seen to take a drawn shape (Hemnet and Booli could not be read) | **rentals: HomeQ box link** (`/search?min_lat=&max_lat=&min_lng=&max_lng=`; read in the page's own code, which takes the four from the query or the hash and needs no `zoom`; not opened in a browser). **Buying: nothing verified** |
```

### `docs/DATA.md`

```markdown
## Sweden (`se`)

The whole country plus 25 km, as a ring of 48 corners (box 10.58, 55.0 to 24.88, 69.42). Gotland
and Öland are inside; so is the Danish shore of the Øresund, without a neighbourhood figure.

- **Zones:** 6,160 DeSO 2025 areas (about 1,700 people each) with Statistics Sweden's
  socio-economic index worked out per DeSO for 2024: socio-economic conditions (overall), income,
  education, employment. `zones.pmtiles` 15.3 MB. Named by their RegSO.
- **Roads, places, walkability, addresses:** Geofabrik `europe/sweden` (1,077 MB), speed profile
  `no` standing in (Sweden: 50, 70, 110). No address register: OSM has about 27% of Sweden's addresses.
- **Postcodes:** 18,887 five-digit codes from GeoNames, at 1,613 distinct points.
- **Timetables:** GTFS Sverige 2 (every operator); 412,380 morning connections, 43,540 stops,
  10 MB. Bus, train (rail, metro, tram) and any public transport; no Coach mode.
- **Homes:** a box link to HomeQ for rentals. Nothing for buying yet.
```

### Swedish street endings (`LANGUAGES.sv` in `app/src/geocode.ts`)

Today: `gatan|gata|vagen|vag|stigen|grand|granden|torget|allen|backen|leden|kajen|esplanaden|plan|platsen`.
Missing from the research's list: `stig`, `torg`, `alle`, `backe`, `led`, `plats`, `bron`,
`promenaden`, `slingan`, `ringen`, `liden`, `straket`. (The research's list is from general
knowledge, not counted in the data: count endings in the extract before adding. `torp`, `by`,
`berg`, `vik`, `holm` are place endings and must stay out.)

## 4. What didn't work, and what is open

- **Nothing verified for buying a home.** By the project's rule the region is not done until that is settled.
- **The HomeQ link was not opened in a browser.** The page's code (saved by the research) reads
  the four box parameters from the query or the hash and moves them to the hash; `zoom` is a
  separate, optional parameter. The one request made was to its search API without `zoom`: 200, 242 hits, every result inside the box.
- **api.resrobot.se may start asking for a key** (Trafiklab documents one). The mirror URL is in `regions/se.py` as `GTFS_MIRROR`; it is not wired in as an automatic fallback.
- **No Coach mode:** the feed files express coaches and FlixBus as buses (types 700 and 702). Counting type 702 as coach would be a change to `transit.py`'s `route_category` (shared: not made).
- **Zones cover water.** DeSO polygons run over lakes and out to sea. Nothing in the zones build clips to land.
- **Postcodes find the town, not the street** (GeoNames). Better points would come from OSM `addr:postcode` (564k objects) or Lantmäteriet with an account.
- **Income tenths are uneven** (whole-percentage source).
- **Not checked:** the level 2 name "Sverige" and the known places in a real extract; basemap size at zoom 12; `country_cases` for the corpus.
- Scratch files of mine in `/private/tmp/claude-502/s/556922081355/scratchpad/se-work/` (2.5 MB) can go.
