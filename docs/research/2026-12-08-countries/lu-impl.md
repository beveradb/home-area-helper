# Luxembourg (`lu`): implementation report, 2026-12-08

Files created (nothing else touched, no git commands that change anything):

- `pipeline/hah/zones/lu.py`
- `pipeline/hah/regions/lu.py`
- `pipeline/tests/test_lu.py` (17 tests; `uv run pytest -q tests/test_lu.py tests/test_country.py`: 27 passed)

Also: copied the research's Geofabrik extract to `hah-data-cache/osm/luxembourg-latest.osm.pbf`
(48.1 MB, the 2026-12-07 file); the builds below put files in `hah-data-cache/lu/` (30 MB) and
`hah-data-cache/transit/lu/` (20 MB), and wrote `pipeline/out/lu/` (zones and transit only).

## Three things the lead should read first

1. **"L-1468" is not read as a postcode with the pattern as decided (`\d{4}`).** I ran the app's
   `postcodeInText` logic on it: the code must follow the start of the text, a space or a comma,
   and in "L-1468" it follows a hyphen. So "1468" and "1468 Luxembourg" work; "L-1468",
   "L1468", "L 1468", "L-1468 Luxembourg" and "13, rue Erasme, L-1468 Luxembourg" find no
   postcode (the brief assumed the digits after the hyphen would match). The region is built as
   decided (digits only, pattern `\d{4}`). Two fixes, pick one:
   - app: strip a leading `L[-\s]?` before four digits when the region's country is Luxembourg
     (or add an optional `prefix` to `PostcodeFormat` that `postcodeInText` allows and
     `patternKey` drops);
   - pipeline only: pattern `(?:L[-\s]?)?\d{4}` (I checked it reads all the forms above), and
     file every code under both keys ("1468" and "L1468", so shards "14" and "L1"), because
     `patternKey("L-1468")` is "L1468".
2. **athome.lu: a 100-point ring works; 200 and 300 points return nothing.** Details in "Homes".
   The link builder should keep to about 100 points (about 2,800 characters).
3. **The 10 km margin has no roads.** The box is the country plus about 10 km as decided, but
   Geofabrik's Luxembourg extract ends just past the border, so roads, places and walkability
   stop there; the basemap and the timetable's cross-border stops (Trier, Arlon) do reach into
   the margin. Lorraine, Rheinland-Pfalz, Saarland and Belgium extracts (same day) would fill it.

## 1. What was built, and the numbers

### Zones (`uv run hah build lu --only zones --out out`: 5 s)

- **100 communes written, of 100** in ACT's boundary file and 100 in each STATEC table for 2025.
  All 100 joined by name (one alias: "Redange-sur-Attert" = "Redange/Attert").
  `zones.pmtiles` 280 kB.
- Indicators: `overall` "Economic hardship" (chip "Hardship", hardship levels), `income`
  "Salaries" (chip "Salary", income levels), `employment` "Employment". All featured.
  Ten communes in each tenth of the overall index.
- Sources read: lustat `DF_C1600` indicator `M030` (median monthly salary) and `DF_X026`
  variable `C6` (unemployment rate %), each as one small CSV by plain GET
  (`…/rest/data/LU1,DF_C1600,1.1/M030..A?startPeriod=2020&format=csvfilewithlabels`, 84 kB;
  `…/LU1,DF_X026,1.1/C6..A?…`, 529 kB), so no Accept header and no 12 MB download. The latest
  year with figures for at least 90 communes is read (2025 for both). Boundaries:
  `limadmin.geojson` through the portal's permalink (redirect checked), its `communes`
  collection, already WGS84: no GDAL used.
- Spot checks (overall / salaries / employment; median salary EUR; unemployment %):
  - Esch-sur-Alzette 1 / 1 / 1 (3,691; 10.8%), Wiltz 1 / 1 / 1 (3,473; 8.6%), Differdange
    1 / 1 / 1 (3,800; 9.1%): the old steel towns and Wiltz at the hardship end, as expected.
  - Niederanven 10 / 10 / 5 (7,048; 4.9%), Weiler-la-Tour 10 / 10 / 10 (7,034; 2.5%),
    Schuttrange 10 / 10 / 7: the residential communes round the capital at the other end.
  - Luxembourg City 5 / 9 / 2 (6,000; 6.6%): high salaries, high unemployment, one figure for
    about 130,000 people. This is the weak point, and the note says so.
  - The held-out communes: Ettelbruck 1 / 1 / 1, Wincrange 4 / 2 / 7.

### Transit (`uv run hah build lu --only transit --out out`: 3 s)

- Service date **Tuesday 2026-12-15**; window 07:00 to 09:00.
- One feed, `lu-gtfs` (`gtfs-20261202-20270702.zip`, 20.5 MB, resolved through the
  data.public.lu API): **52,304 connections: bus 50,126, rail 883, tram 1,295**; 2,745 stops,
  3,042 trips. No feed skipped. `out/lu/transit` 932 kB.
- The rail count looked low, so I checked it against the feed: on that Tuesday there are 992
  rail trips with 8,431 stop times in the whole day, 1,504 of them arriving between 06:00 and
  09:00. 883 connections in the two-hour window is right for a network of five CFL lines.
- The feed's agencies say `Europe/Berlin`; the region says `Europe/Luxembourg`; same clock
  (shift 0 s in the log).
- FlixBus: `gtfs_generic_lu.zip` answers 403, so no country feed. The Europe-wide file
  (`flix("eu")`, already in the cache for Spain) has five stops in the box. Left out, as decided
  ("one Feed"); adding `Feed("flix-eu", flix("eu"), coach=True)` is one line if wanted.

### Not run (the lead's): roads, walkability, geocode, basemap

What they will read, measured here through the same reader the build uses:

- Address register: 179,831 rows; **175,442 points indexed, 4,374 held out**, 15 have no
  number. 8,438 street + locality pairs indexed.
- Postcodes: 4,200 codes with a point (the register has 4,201; one has only a numberless
  address), in 76 shards.

## 2. Decisions for the owner to check

Made by the lead and recorded in the docstrings:

- **Own index per commune**, from median salary and unemployment rate, equal weights, both
  needed, ranked among the 100 communes, 10 = least hardship. Not called STATEC's.
- **The official 2017 socio-economic index is not used**: single-parent households (family
  status) are one of its five ingredients, and its values are a table in a PDF.
- Luxembourg City is one area. Said in the decile note and in each indicator's help.

Made by me:

- **Only two measures.** I looked through all 907 lustat dataflows for other commune tables:
  there is none for education, for people on REVIS / social assistance, or for occupations.
  Education and deprivation tables exist only nationally (by sex, age or education level).
  The census 2021 commune tables are all by age, sex, citizenship, country of birth, marital
  status or household type: not read.
- **`income` is a salary, so it is labelled "Salaries"** (chip "Salary"), not "Income". It
  leaves out pensions, benefits and the self-employed.
- **Whose salaries?** The table's notes don't say whether a commune's figure is for people
  living or working there. The ranking (Niederanven, Weiler-la-Tour, Schuttrange at the top)
  reads as residents, and the help text says "the commune's employees". Not confirmed from
  STATEC's documentation.
- **STATEC's own caution on the unemployment table** (in the file): IGSS and ADEM place people
  by postcode, some postcodes cross commune borders, STATEC "recommends very careful use".
  Kept, and recorded in the docstring.
- **Licence**: CC0 for STATEC's tables is taken from data.public.lu's catalogue entries;
  lustat's own licence page wasn't read. Recorded as "CC0 (as catalogued on data.public.lu)".
- **Join by name**, since STATEC's codes aren't LAU2. The build fails, naming the communes,
  if fewer than 98 of 100 find both figures (a merger or a renamed commune).
- **`show_level=8`** (the commune: "Kirchberg, Luxembourg", "Belval, Sanem"), cantons (6) kept
  for search. `home="Lëtzebuerg"` (checked in the extract: level 2 `name`=Lëtzebuerg; 13 areas
  at level 6 including the German-Luxembourg condominium; 104 at level 8; 198 at level 9).
- **Hold-outs: Ettelbruck (LAU2 0605, a northern town, 2,421 addresses) and Wincrange (0502,
  rural, 27 villages, Luxembourgish street names, 1,953 addresses).**
- **Address town = `localite`** (542 villages and towns), not the commune: it is what an
  address is written with.
- **`language="fr"`**: of the register's 8,744 street + locality pairs, **60.9% start with a
  French kind of street the `fr` entry knows (75.9% of addresses)**. The rest are
  Luxembourgish and not covered by any entry: a preposition and a field name (`am` 363, `op`
  342, `an` 241, `um` 238, `om` 59, `a` 58, `beim` 54, `bei` 51) or one word (about 1,500
  streets, 20,500 addresses, end in `-strooss`, `-wee`, `-gaass`, `-bierg`, `-berg`, `-pad`;
  only 8 end in a German ending the `de` entry has). Missing French first words: `montée`
  (51), `val` (13), `domaine` (11), `zone` / `z.a.e.` (29), `grand-rue` (27, one word with a
  hyphen). A combined `lu` entry like Belgium's would be: `fr`'s `streetStart` plus `montee
  val domaine`, and `streetEnd` `(?:strooss|wee|gaass|bierg|pad|plaz|weg)$`; the number comes
  first, but people also type it after ("rue Erasme 13").
- House numbers keep the register's capital letter ("2A"); Norway's reader lower-cases its
  separate letter column ("5b"). If the index compares numbers case-sensitively, say so and
  I'd lower-case here too (it needs a `csv` option, which is a shared file).
- **Profile `be` stands in.** Luxembourg: 50 built-up, **90** open roads, **130** motorways
  (110 in the wet); Belgium's profile has 50 / 80 / 120. Tags to map in a `lu` profile:
  `LU:urban` 50, `LU:rural` 90, `LU:motorway` 130, `LU:zone30` 30, `LU:zone20` 20.
- Box `[5.59, 49.36, 6.67, 50.27]`: Arlon, Bastogne, Bitburg, Trier Hbf and Thionville's
  centre are inside; Metz, Saarlouis, Saarbrücken and Liège are not.

## 3. Homes: athome.lu's drawn-area link (for the lead's builder)

**Format** (three requests today, 20 s apart, plain curl with a desktop browser User-Agent):

```
https://www.athome.lu/en/srp/?tr=rent&geopolygon=<encodeURIComponent(JSON)>
https://www.athome.lu/en/srp/?tr=buy&geopolygon=<encodeURIComponent(JSON)>
JSON = {"polygon":[[lat,lon],[lat,lon],…,[lat,lon]]}
```

- **Latitude first.** Compact JSON (no spaces), then percent-encode everything
  (`encodeURIComponent`): `{` `%7B`, `"` `%22`, `:` `%3A`, `[` `%5B`, `,` `%2C`, `]` `%5D`.
- **Ring closed**: the first point repeated last (as sent in every request that worked; an
  open ring was not tried).
- Five decimals used. No holes (one ring).
- `tr=rent` or `tr=buy`; `page=N` for more (research). The page is server-rendered with the
  results in `window.__INITIAL_STATE__` (`search.total`, `search.list`), and echoes the
  polygon in `search.apireq` as `pathPolygon:[{lat,lng}…]`.

**Test vectors** (ring as `[lon, lat]`, as the app holds it → URL). JavaScript writes `6.0`
as `6`; either is fine.

1. `[[6.12,49.6],[6.14,49.6],[6.13,49.62]]`, rent →
   `https://www.athome.lu/en/srp/?tr=rent&geopolygon=%7B%22polygon%22%3A%5B%5B49.6%2C6.12%5D%2C%5B49.6%2C6.14%5D%2C%5B49.62%2C6.13%5D%2C%5B49.6%2C6.12%5D%5D%7D`
2. `[[5.96,49.51],[6,49.51],[6,49.485],[5.96,49.485],[5.96,49.51]]`, buy (the research's Esch
   rectangle, which returned 684 homes for sale, all in Esch) →
   `https://www.athome.lu/en/srp/?tr=buy&geopolygon=%7B%22polygon%22%3A%5B%5B49.51%2C5.96%5D%2C%5B49.51%2C6%5D%2C%5B49.485%2C6%5D%2C%5B49.485%2C5.96%5D%2C%5B49.51%2C5.96%5D%5D%7D`
3. `[[6.1319,49.63408],[6.15156,49.63478],[6.17701,49.6116],[6.15101,49.60136],[6.1319,49.58912],[6.09412,49.59814],[6.10761,49.6116],[6.09412,49.62506]]`, rent →
   `https://www.athome.lu/en/srp/?tr=rent&geopolygon=%7B%22polygon%22%3A%5B%5B49.63408%2C6.1319%5D%2C%5B49.63478%2C6.15156%5D%2C%5B49.6116%2C6.17701%5D%2C%5B49.60136%2C6.15101%5D%2C%5B49.58912%2C6.1319%5D%2C%5B49.59814%2C6.09412%5D%2C%5B49.6116%2C6.10761%5D%2C%5B49.62506%2C6.09412%5D%2C%5B49.63408%2C6.1319%5D%5D%7D`

Vectors 1 and 3 were not fetched (built by the same code as the fetched ones).

**Size test over Luxembourg City** (a five-lobed ring, 2.5 km across on average, centred on
49.6116, 6.1319; the lobes make the inside test mean something):

| Ring | Channel | URL length | HTTP | Result |
|---|---|---|---|---|
| 100 points (+1 closing) | rent | **2,784** | 200 | `total` 3,134; **20 of 20 on the page inside the ring** (Gare, Belair, Clausen, Hollerich, Kirchberg, Bonnevoie…) |
| 300 points | buy | **8,128** | 200 | `total` 0, empty list, empty title: the page loads and echoes all 301 points, but the search behind it returned nothing |
| 200 points, with `price_max=1000000&bedrooms_min=2` | buy | **5,499** | 200 | `total` 0, the same empty page |

- So the limit is between 2,784 and 5,499 characters (or 100 and 200 points); I had three
  requests and could not narrow it further. Not a refusal: no block, no captcha, HTTP 200
  each time. **Budget: about 100 points, 2,800 characters.** A user with a too-long link would
  see an empty results page, not an error, so the builder should simplify rather than hope.
- Because the third request had both a long ring and the filters, **the filter names are still
  unverified by a fetch**. They are in the site's own search script (research): `price_min`,
  `price_max`, `bedrooms_min`, `bedrooms_max`, `rooms_min`, `srf_min`, `srf_max`, `ptypes`.
  One request with a short ring and `price_max` would settle them.
- The full URLs sent are saved at
  `docs/research/2026-12-08-countries/lu/portals/athome_ring100_rent.url.txt`,
  `docs/research/2026-12-08-countries/lu/portals/athome_ring300_buy.url.txt` and
  `docs/research/2026-12-08-countries/lu/portals/athome_ring200_buy_filters.url.txt`.
- Requests to athome.lu today from this session: 3 (the research made 8 earlier).

## 4. Snippets for the lead session

### `pipeline/hah/known_places.json`

```json
"lu": [
  {"index": "names", "name": "Luxembourg", "kind": "city"},
  {"index": "names", "name": "Esch-sur-Alzette", "kind": "city"},
  {"index": "find", "name": "Université du Luxembourg"},
  {"index": "pc", "code": "1468"},
  {"index": "pc", "code": "4365"},
  {"index": "find", "name": "Philharmonie Luxembourg"},
  {"index": "addr", "name": "Avenue de la Liberté", "town": "Luxembourg"}
]
```

(In the extract: `place=city` "Luxembourg" at 6.1298, 49.6113; "Université du Luxembourg"
`amenity=university` at 5.9505, 49.5042; "Philharmonie Luxembourg" `building=concert_hall` at
6.1419, 49.6187. I didn't check Esch-sur-Alzette's `place` value: it may be `town`.)

### `app/src/config.ts` REGIONS

```ts
lu: { path: "/lu", blurb: "The whole Grand Duchy, all 100 communes" },
```

### `app/src/examples.ts`

```ts
lu: {
  caption: "Within a 20 minute cycle of Luxembourg station, in the lower half for hardship",
  image: luxembourg, // app/src/assets/example-lu.jpg, to be made
  search: {
    targets: [newTarget({ id: "example", label: "Luxembourg station", at: [6.1342, 49.6], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: { overall: 6 }, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

Careful: within 20 minutes' cycle of the station nearly everything is Luxembourg City, which
is one commune in tenth 5, so `overall: 6` would leave little. Better for the picture: the
University of Luxembourg at Belval, `at: [5.9490, 49.5044]`, "Within 30 minutes by public
transport of the University of Luxembourg, Belval" with no neighbourhood filter, or
`deprivation: { overall: 4 }` at the station.

### `pipeline/scripts/make_overview_map.py` COUNTRY_REGIONS

```python
"lu": ("LUX", (5.6, 49.3, 6.7, 50.3)),
```

### `pipeline/scripts/make_search_corpus.py` COUNTRIES

```python
"lu": lambda: country_cases("lu", "LU", bbox=[5.59, 49.36, 6.67, 50.27]),
```

A postcode is shown as its four digits ("1468"): GeoNames writes Luxembourg's as "L-4968", so
its codes need the "L-" taken off to match the index (`show=` / a strip in `country_cases`),
or all of them will miss until the "L-" fix above is in.

### `app/src/search.data.test.ts`

```ts
lu: [
  { q: "Luxembourg", expect: { label: "Luxembourg", kind: "city" }, near: [6.1298, 49.6113], km: 4 },
  { q: "Esch-sur-Alzette", expect: { label: "Esch-sur-Alzette" }, near: [5.9779, 49.4999], km: 3 },
  { q: "1468", expect: { label: "1468", kind: "postcode" }, near: [6.1499, 49.6238], km: 0.5 },
  // French: the number first, with a comma; the postcode before the town
  { q: "13, rue Erasme, 1468 Luxembourg", expect: { label: "Rue Erasme 13", kind: "address" }, near: [6.1485, 49.6245], km: 0.3 },
  { q: "2, place de l'Université, Esch-sur-Alzette", expect: { kind: "address" }, near: [5.949, 49.5044], km: 0.3 },
  // a Luxembourgish street: a preposition and a field name
  { q: "Um Reebou 20, Useldange", expect: { kind: "address" }, near: [5.9814, 49.7726], km: 0.3 },
  { q: "Philharmonie Luxembourg", expect: { label: "Philharmonie Luxembourg" }, near: [6.1419, 49.6187], km: 0.5 },
  // fails until the app reads "L-": see the report
  // { q: "L-1468 Luxembourg", expect: { label: "1468", kind: "postcode" }, near: [6.1499, 49.6238], km: 0.5 },
],
```

Coordinates are the register's own rows (Rue Erasme 13: 6.14854, 49.62453; Place de
l'Université 2: 5.94902, 49.50438; Um Reebou 20: 5.98143, 49.77264) and the middle of the
code's nine addresses for 1468. How the app writes an address label for an `fr` region
("Rue Erasme 13" or "13 Rue Erasme") I did not check: adjust the `label`.

### `docs/DATA-SOURCES.md`

```markdown
### Luxembourg

**STATEC commune tables (lustat): adopted, as the ingredients of our own index.**
`https://lustat.statec.lu/rest/data/LU1,DF_C1600,1.1/M030..A?startPeriod=2020&format=csvfilewithlabels`
(median monthly salary by municipality, 84 kB) and `…/LU1,DF_X026,1.1/C6..A?…` (unemployment
rate by municipality, from IGSS and ADEM, 529 kB). Keyless; the dataflow version must be 1.1.
Licence: CC0 as catalogued on data.public.lu (lustat's own licence page not read). 100
communes each for 2025; joined to the boundaries by name (STATEC's codes are its own).
Ranked by homearea.info into tenths: salary and unemployment standardised, equal weights.
STATEC's caution on the unemployment table: communes are assigned by postcode and some
postcodes cross commune borders. Nothing finer than the commune is open: Luxembourg City
(about 130,000 people) is one area. No commune table exists for education, REVIS or occupations
(all 907 dataflows checked, 2026-12-08).

**STATEC "indice socio-économique par commune" (2017): rejected.** One of its five ingredients
is the share of single-parent households (family status), and its values are published only as
a table in a PDF bulletin.

**Census 2021 by commune (lustat) and the 1 km census grid: rejected.** By age, sex,
citizenship, country of birth, marital status and household type; no income.

**ACT "Limites administratives du Grand-Duché de Luxembourg": adopted (commune boundaries).**
`https://data.public.lu/fr/datasets/r/39af91a6-9ce4-4c18-8271-313b3ad7c7f5` (permalink to
`limadmin.geojson`, 1.2 MB, monthly). CC0. One JSON object with a collection per level; the
`communes` one has 100 MultiPolygons in WGS84 with `COMMUNE`, `CANTON`, `LAU2`.

**ACT "Adresses géoréférencées (BD-Adresses)": adopted (addresses and postcodes).**
`https://data.public.lu/fr/datasets/r/5cadc5b8-6a7d-4283-87bc-f9e58dd771f7` (permalink to
`addresses.csv`, 28 MB, weekly). CC0. Semicolons, UTF-8 with a BOM, WGS84 and LUREF
coordinates. 179,831 rows: 175,442 indexed, 4,374 held out (Ettelbruck, LAU2 0605; Wincrange,
0502), 15 without a number. 4,200 postcodes, each at the middle of its addresses. The points
sit on the parcel or its largest building, not the door (publisher's note). Streets are in
one language each, as the commune registers them: 61% start with a French kind of street.

**Administration des transports publics, national GTFS: adopted.**
`https://data.public.lu/api/1/datasets/horaires-et-arrets-des-transport-publics-gtfs/` (the
file's name changes weekly: the newest zip among the dataset's resources is read; 20.5 MB).
CC BY as catalogued. CFL trains, Luxtram, RGTR, AVL, TICE and cross-border lines in one feed.
Tuesday 2026-12-15, 07:00 to 09:00: 52,304 connections (bus 50,126, rail 883, tram 1,295),
2,745 stops. The Mobility Database's two entries are stale copies (inactive). FlixBus has no
Luxembourg feed (403).

**GeoNames postcodes (LU): not needed.** The register has every code.
```

Homes ladder row:

```markdown
| Luxembourg | API: none found. Scrape on demand: athome.lu's `/en/srp/` pages carry the results as JSON (not built yet). **Polygon link: athome.lu**, `geopolygon={"polygon":[[lat,lon],…]}` URL-encoded, ring closed, rent and buy; 100 points (2,784 characters) returned homes inside the ring, 200 and 300 points returned an empty page (2026-12-08). immotop.lu answers 403 with a captcha; wortimmo.lu and vivi.lu have no linkable area. | link shipped; listings to do |
```

### `docs/DATA.md`

```markdown
## Luxembourg

The whole country as one region, with about 10 km round it (`[5.59, 49.36, 6.67, 50.27]`).

- **Neighbourhoods**: 100 communes, each with three figures ranked among Luxembourg's
  communes: economic hardship (homearea.info's own index: median salary and unemployment
  rate, STATEC, 2025, equal weights), salaries and employment. `zones.pmtiles` 280 kB.
  A commune is the finest area Luxembourg publishes figures for: all of Luxembourg City is
  one area. The figures stop at the border.
- **Addresses and postcodes**: BD-Adresses (ACT, CC0): 175,442 address points in the index,
  two communes held out for testing (Ettelbruck, Wincrange: 4,374 addresses), 4,200 postcodes.
- **Timetables**: the national feed (Administration des transports publics, CC BY): trains,
  tram and every bus network, with the cross-border lines to Trier, Arlon and Thionville.
  52,304 connections on the service day (2026-12-15), 932 kB. Public transport is free in
  Luxembourg, so journeys cost nothing to compare.
- **Roads, places, walkability, basemap**: OpenStreetMap (Geofabrik's Luxembourg extract, 48 MB),
  basemap to zoom 14. Driving uses Belgium's speed defaults for now (Luxembourg: 50 / 90 / 130).
- **Homes**: a link to athome.lu with the drawn area.
```

## 5. What didn't work, or isn't done

- "L-1468" isn't read by the app with the decided pattern (top of this report).
- athome.lu rings of 200 and 300 points return an empty page; the exact limit and the price
  and bedroom parameter names are not verified by a fetch.
- The margin has no roads (one extract).
- No Luxembourg drive profile, and no language entry for Luxembourgish street names.
- Whether the salary table is by commune of residence is inferred, not read from STATEC.
- lustat's own licence page, and athome.lu's terms of use, were not read.
- `ruff` isn't installed in the pipeline's environment, so the new files were not linted.
- A first attempt to run the app's postcode function through vitest hung (my mistake in how I
  called it) and was killed; the check was then done with the same function copied into a
  node one-liner. Nothing in the repo was affected.
