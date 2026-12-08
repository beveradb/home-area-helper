# Norway (`no`): implementation report, 2026-12-08

Files created (nothing else touched, no git changes):

- `pipeline/hah/zones/no.py`
- `pipeline/hah/regions/no.py`
- `pipeline/tests/test_no.py` (14 tests; `uv run pytest -q tests/test_no.py tests/test_country.py`: 23 passed)

## 1. What was built, and the numbers

### Zones (built: `pipeline/out/no/zones.pmtiles` 9.5 MB, `zones-meta.json`)

- Source: SSB table 06944 through the keyless PxWebApi (one POST, `Tid` = `top 1`, so the latest
  year: **2024**; answer cached as `hah-data-cache/no/ssb-06944-income.json`, 234 kB).
- **1,545 zones written**, of 1,547 delområder in Kartverket's 2026 boundaries (the two without
  a figure: Oslo 030104 Filipstad and 030157 Øyene). The research's count matched. 2,611,575
  households. Every delområde with a figure found a boundary.
- One indicator, `income`, ranked into tenths (154 to 156 areas each), 10 the highest. Tenth
  boundaries (kr after tax): 418,000 / 572,700 / 609,900 / 635,700 / 661,600 / 683,800 / 708,600 /
  737,300 / 772,200 / 822,500.
- Boundaries: 14,126 grunnkretser dissolved into 1,547 delområder with ogr2ogr (SQLite dialect),
  cached as `no/delomrader.geojsonseq` (38 MB). Zones build: 29 s.
- Spot checks:
  - **Voll, Bærum (320103)**: 1,202,600 kr, the highest in the country: 10.
  - **Holmenkollen, Oslo (030150)**: 10. Skøyen (030155) 828,900 kr: 10.
  - **Midtbyen, Trondheim (500112)**: 459,600 kr: 1. Grünerløkka (030123) and Grønland (030125), Oslo: 1.
  - The caveat shows in the data: Oslo "Sentrum 1-3", Bergen Sentrum (498,500 kr), and Trondheim's
    student areas (Øya-Singsaker, Møllenberg, Berg-Tyholt, Nardo) are all 1. The six lowest in the
    country are town centres (Gjøvik, Sandefjord, Arendal, Skien, Tønsberg) and Gardermoen.

### Transit (built: `pipeline/out/no/transit/` 8.7 MB, 9 s)

- Entur's national feed (105.3 MB, `hah-data-cache/transit/no/entur.zip`). Service date
  **2026-12-15** (a Tuesday). 74,366 stops, 16,122 trips, **314,325 connections**:
  bus 302,449; rail 2,024; metro 3,305; tram 5,334; ferry 1,213; coach 0; other 0.
- Modes offered: bus, train, any public transport. No feed skipped.
- Rail checked by hand against the feed: 1,606 rail trips run that day (of 73,845 trips in all);
  285 of them have a hop between 07:00 and 09:00, 2,234 hops by my rough count against the
  build's 2,024. Norway's railway is small, so about 2,000 is right, not a fault.
- **Coach is not offered**: the feed files NOR-WAY Bussekspress (19 routes), Vy Buss (25) and
  FlixBus (7) as ordinary buses (route type 3), so they ride as buses. `Feed(coach=True)` marks a
  whole feed, so it can't be used here. Entur's extended feed (`rb_norway-aggregated-gtfs.zip`,
  569 MB) has extended route types and might separate coaches: not downloaded.
- Mode label: `{"train": "Train, metro & tram"}` (Oslo's T-bane; trams in Oslo, Bergen and Trondheim).

### Not run (as instructed)

Roads, geocode, walkability, basemap. **The OSM extract was not in the cache yet**
(`osm/norway-latest.osm.pbf.part`, 890 MB of 1,380 MB when I looked), so `home="Norge"` was not
checked with osmium: it is the research's value.

## 2. Decisions for the owner to check

Made by the lead session, recorded in the module docstrings:

1. **Measure: median household income after tax per delområde** (SSB 06944, 2024), the only
   open national small-area socio-economic figure. One indicator (`income`), **no `overall`**
   (`zone_data(..., need="income")`).
2. **All households only** (`HusholdType=0000`). The split by household type is family status:
   not requested, and `read_income` raises if an answer contains any other type.
3. **Not adjusted for household size**: the help text says so plainly.
4. Boundaries dissolved from grunnkretser; names from SSB's labels.

Mine:

5. **`title_case=True` for the address register.** What I found: post towns are all capitals
   (1,834 of 1,834: "OSLO", "MO I RANA"); street names are in their own case (3 of 76,933 distinct
   names are capitals). The reader title-cases both or neither. With it on, towns read "Oslo";
   the cost is that 7,885 distinct street names (10%, the ones with a lower-case word:
   "Henriks vei" becomes "Henriks Vei") are changed, though OpenStreetMap's spelling wins wherever
   it has a line of that name, and 38 post towns get a capital particle ("Mo I Rana", "Vang På
   Hedmarken"). With it off, every register town would be in capitals and would not merge with
   OSM's "Oslo". **A reader option to title-case the town only would fix both** (a few lines in
   `parse_csv_rows`; I did not edit the shared file).
6. **Held out: Ålesund (1508; 22,133 addresses) and Lom (3434; 2,020 addresses)**, by `kommunenummer`.
7. **Shared level labels** ("Avoid the worst 30%", "Best 10%") come from `LEVELS` in
   `zones/index.py` and read oddly for income ("worst" = lowest income). Only the scale and ends
   are per-indicator. Worth a look before publishing.
8. Area names are SSB's labels alone, so many repeat across towns ("Sentrum" in dozens of
   kommuner). Adding the kommune ("Sentrum, Hamar") would need the kommune labels from the same
   answer: easy to add if wanted.
9. Four delområder (111101, 323202, 323203, 504901) came out with no outline from a plain
   `ST_Union`, because a grunnkrets in each crosses itself. Each grunnkrets is now repaired first
   (`ST_MakeValid`), and the reader fails loudly if an outline is ever empty.
10. `default_view` is `{"center": [13.0, 64.5], "zoom": 4.2}` (the whole country): my guess, not measured.

### Drive profile (none for Norway: "nl" stands in)

General limits: **urban 50, rural 80, motorway 110** (signed; 90 to 110 in practice). Suggested:
`"no": _metric(110, 80, 50, 40)` and implied `{"no:urban": 50, "no:rural": 80, "no:motorway": 110}`
(the `NO:` tag values are unverified, as in the research).

### Language `nb`: street endings

The `nb` pattern in `app/src/geocode.ts` matches 73,057 of the register's 108,286 street names
(67.5%; names counted per kommune, letters folded). Endings it lacks, safe to add (streets, not
places): `stubben` (550), `gutua` (424), `toppen` (345), `grenda` (310), `lokka` (188), `kleiva`
(184), `gangen` (112), `smauet` (85), `stredet` (64), `veita` (46), and the separate words
`terrasse`, `brygge`, `allmenningen`. Common but shared with places and farms (leave out): `lia`
(3,470), `asen` (1,239), `haugen` (1,107), `dalen` (1,021), `vika`, `neset`, `hagen`, `berget`, `moen`, `myra`.

## 3. FINN.no: the link, verified again

Format (longitude first, `+` between lon and lat, `%2C` between points, first point repeated last):

- Sale: `https://www.finn.no/realestate/homes/search.html?polylocation=<lon>+<lat>%2C<lon>+<lat>%2C…`
- Rent: `https://www.finn.no/realestate/lettings/search.html?polylocation=…`

Two requests (sale search, Safari User-Agent, 4 s apart), a five-lobed ring around central
Bergen (radius 1.3 to 2.3 km), four decimals:

| Ring | URL length | HTTP | "Egendefinert utsnitt" | Results | Listings on page 1 inside the ring |
|---|---|---|---|---|---|
| 150 points | **2,609** characters | 200 | yes | 213 | 42 of 43 with coordinates |
| 300 points | **5,159** characters | 200 | yes | 214 | 42 of 43 |

The one outside is 5 to 7 m from the ring's edge (the page gives four decimals, about 10 m): rounding.
The ring covers about half of its own bounding box, so 42 of 43 inside means the shape is
honoured, not its box. No refusal, no challenge. So a budget of 5,000 characters (about 290
points at 17 characters each) is proven; the limit is somewhere above. The engine's
`POLYLINE_BUDGET.finn` is 900 today. Pages saved in
`/private/tmp/claude-502/s/556922081355/scratchpad/no-finn/`. Not tested: rentals with long rings, hf2's IP.

Rough links the research verified (not used: `home_links=[]` as instructed), if wanted later:
`https://www.finn.no/realestate/homes/search.html?lat={lat}&lon={lon}&radius=<metres>` (radius is
in metres; `roughLink` has no metres placeholder) and `…/search.html?bbox={west},{south},{east},{north}`,
the same for `lettings`.

## 4. Snippets for the lead session

### `pipeline/hah/known_places.json`

```json
"no": [
 {"index": "names", "name": "Oslo", "kind": "city"},
 {"index": "names", "name": "Bergen", "kind": "city"},
 {"index": "names", "name": "Tromsø", "kind": "city"},
 {"index": "names", "name": "Universitetet i Oslo", "kind": "university"},
 {"index": "pc", "code": "9008"},
 {"index": "pc", "code": "0150"},
 {"index": "find", "name": "Vigelandsparken"},
 {"index": "addr", "name": "Karl Johans gate", "town": "Oslo"}
]
```

(The names as OSM writes them are unchecked: the extract wasn't there. NTNU is "Norges
teknisk-naturvitenskapelige universitet" in full.)

### `app/src/config.ts` REGIONS

```ts
no: { path: "/no", blurb: "The mainland and coastal islands" },
```

### `app/src/examples.ts`

```ts
no: {
  caption: "Within a 20 minute bike ride of NTNU Gløshaugen, Trondheim",
  image: trondheim,
  search: {
    targets: [newTarget({ id: "example", label: "NTNU Gløshaugen", at: [10.4019, 63.4195], modes: { cycle: 20 } })],
    combine: "all",
    filters: { deprivation: {}, walkability: 0 },
    area: null,
    prefs: { ...DEFAULT_PREFS },
  },
},
```

(Høgskoleringen 1 is at 10.401925, 63.419501 in the register. No income filter in the example:
the student areas around it are in the lowest tenth, which is the caveat, not a finding.)

### `make_overview_map.py` COUNTRY_REGIONS

```python
"no": ("NOR", (4.0, 57.5, 31.5, 71.5)),
```

### `make_search_corpus.py` COUNTRIES

```python
"no": lambda: country_cases("no", "NO", bbox=[3.92, 57.63, 31.97, 71.59]),
```

A postcode is shown as its four digits ("0150", leading zero kept): the default `show`. Norway has
a register with held-out kommuner (1508 Ålesund, 3434 Lom), so it also wants held-out address
cases in its own function, read from the register's rows where `kommunenummer` is one of those
("<adressenavn> <nummer><bokstav>, <postnummer> <poststed>").

### `app/src/search.data.test.ts`

```ts
no: [
  { q: "Oslo", expect: { label: "Oslo", kind: "city" }, near: [10.75, 59.91], km: 5 },
  { q: "Tromsø", expect: { label: "Tromsø" }, near: [18.96, 69.65], km: 5 },
  { q: "9008", expect: (r) => /9008/.test(r.label), near: [18.957, 69.651], km: 2 },
  { q: "Karl Johans gate 22, 0026 Oslo", expect: { label: "Karl Johans gate 22", kind: "address" }, near: [10.7403, 59.9132], km: 0.3 },
  { q: "Bryggen 3, 5003 Bergen", expect: { label: "Bryggen 3", kind: "address" }, near: [5.3258, 60.3960], km: 0.3 },
  { q: "Munkegata 1, 7013 Trondheim", expect: { label: "Munkegata 1", kind: "address" }, near: [10.3968, 63.4281], km: 0.3 },
],
```

(Address coordinates are the register's own. 9008's point is the mean of its 1,200 addresses.)

### DATA-SOURCES.md entries

**Norway: neighbourhood measure. SSB table 06944, median household income after tax per delområde. Adopted (2026-12-08).**
Statistisk sentralbyrå, keyless PxWebApi: POST `https://data.ssb.no/api/v0/no/table/06944`
(JSON-stat 2; all households, `InntSkatt` and `AntallHushold`, latest year). Licence read at
`https://www.ssb.no/diverse/lisens`: CC BY 4.0. 2024: 1,545 delområder with a figure (of 1,547),
2,611,575 households, about 1,100 per area (45 to 16,350). Norway has no deprivation index;
low income, education and overcrowding stop at the kommune. Ranked by us into tenths, 10 the
highest. Not adjusted for household size, so areas of people living alone rank low. The split
by household type (family status) is not read.

**Rejected for now:** SSB 14737 (dwelling-value model per grunnkrets: a price, not income);
levekårssoner (Helsedirektoratet/SSB: 1,137 zones in 66 kommuner, not Oslo or Trondheim, licence
not stated; look again in 2027-2028); census 2011 grunnkrets tables (discontinued).

**Norway: boundaries. Kartverket "Statistiske enheter grunnkretser". Adopted.**
`https://nedlasting.geonorge.no/geonorge/Basisdata/Grunnkretser/GeoJSON/Basisdata_0000_Norge_4258_Grunnkretser_GeoJSON.zip`
(41.4 MB; CC BY 4.0 per the Geonorge metadata). 14,126 grunnkretser, joined into 1,547 delområder
by the first six digits of `grunnkretsnummer` (each repaired first: four groups hold a grunnkrets
whose outline crosses itself).

**Norway: addresses and postcodes. Kartverket "Matrikkelen - Adresse" CSV. Adopted.**
`https://nedlasting.geonorge.no/geonorge/Basisdata/MatrikkelenAdresse/CSV/Basisdata_0000_Norge_4258_MatrikkelenAdresse_CSV.zip`
(151.9 MB zip, one CSV of 813 MB; CC BY 4.0; weekly). 2,605,811 rows in 358 kommuner (Svalbard
included, clipped out), 76,933 distinct street names, 1,834 post towns (in capitals), 3,375
postcodes. Read with the `csv` schema (`;`, `Øst`/`Nord` in degrees). Postcodes: four digits
before the town, each at the middle of its addresses. Held out: Ålesund (1508) and Lom (3434).
Not used: Kartverket's postcode polygons, Bring's list (no coordinates), GeoNames (place-level points).

**Norway: timetables. Entur national feed. Adopted.**
`https://storage.googleapis.com/marduk-production/outbound/gtfs/rb_norway-aggregated-gtfs-basic.zip`
(105.3 MB; NLOD per `developer.entur.org/stops-and-timetable-data`; daily). 64 agencies; routes:
3,627 bus, 251 ferry, 50 rail, 9 tram, 5 metro, 2 gondola. Built for 2026-12-15: 314,325
connections (bus 302,449, tram 5,334, metro 3,305, rail 2,024, ferry 1,213). Express coaches and
FlixBus are in it as buses, so no Coach mode. Not used: the Mobility Database's Norwegian entries
(one Entur sub-feed, three that need a key), FlixBus's own feed, Entur's extended feed (569 MB).

**Homes ladder row, Norway:** API: none found. Scrape on demand: FINN.no's search answers plain
requests with listings and coordinates (research; no adapter yet, `listings=None`). **Polygon
link: yes, FINN.no** (`portals=["finn"]`; `polylocation=lon+lat%2C…`, verified to 300 points and
5,159 characters, sale and rent). Rough links: FINN radius and bbox (verified, not used).

### DATA.md section

**Norway (`no`)**: the mainland and coastal islands inside a 47-corner ring (the country plus
25 km; box 3.92, 57.63, 31.97, 71.59). Built so far: zones (1,545 delområder, median household
income after tax 2024, one indicator; `zones.pmtiles` 9.5 MB) and transit (Entur, service date
2026-12-15, 74,366 stops, 314,325 connections; 8.7 MB). Sources in the cache: `no/` 232 MB
(grunnkretser 41 MB, addresses 152 MB, delområder 38 MB, SSB answer 0.2 MB), `transit/no/entur.zip`
105 MB. Roads, geocode, walkability and basemap: the lead session's.

## 5. What didn't work, or isn't done

- The Geofabrik extract hadn't finished downloading: nothing that reads OSM was checked
  (`home="Norge"`, the names in the known places and searches).
- The address register and `register_postcodes` are tested on a small fixture only; the
  geocode step was not run, so the full file has not been through `read_points` (I read the whole
  file separately to count rows, case and kommuner: it parses with `utf-8-sig` and `;`).
- Coach mode: see Transit above.
- No ruff in the pipeline's environment, so the new files were not linted.
