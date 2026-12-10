# Estonia (`ee`): implementation report

2026-12-09. Branch `feat/sess-20261209-add-ee`, worktree `home-area-helper-ee`. Built only in the
cloud (`hah cloud`, small builders). The research this follows: `ee.md` beside this file.

## What was built

- `pipeline/hah/zones/ee.py`: our own index in two halves: the employment rate on Eurostat's
  2021 census grid (1 km), shared among areas by the address register's homes (flats counted),
  and Statistics Estonia's census figures (unemployment 15–64, basic and higher education 25–64)
  for each municipality, Tallinn district or town the census gives apart. Areas: settlement
  units, with 13 towns divided into the Land Board's asumid / unofficial districts. Ranked into
  tenths of people, not of areas (`people_deciles`).
- `pipeline/hah/regions/ee.py`: one `Country`; ADS extract 17 made into one row per door
  (`make_addresses`, L-EST97 to WGS84, x and y swapped as the file really has them); postcodes;
  the national GTFS with a pinned date (`TRANSIT_DATE`); City24 on the map.
- `pipeline/tests/test_ee.py` (20 tests, no network), road profile `ee`, `known_places.json`,
  `make_search_corpus.py` and `make_overview_map.py` lines (outline `app/src/data/outlines/ee.json`),
  `et` in the manifest schema.
- Language: an `et` entry in `LANGUAGES` (`app/src/geocode.ts`) and `LANGUAGE_GENERIC` (`find.py`):
  number after the street; "tn"/"tänav" dropped, "maantee" → "mnt", "puiestee" → "pst", "AÜ" →
  "aiandusühistu", as OpenStreetMap (and now the index) writes them.
- Listings: `adapters/city24.py` with two fixtures and 12 tests; settings (`budget_city24` 60,
  `city24_page_size` 100, `transports_city24` direct then firecrawl), region `ee` (EUR), probe CLI,
  filter catalogue (`objectType`, `minM2`, `maxM2`, `maxDays`), README.
- App: `/ee` in `REGIONS` and `_redirects`, `Europe/Tallinn` in `ZONE_REGIONS`, the Tartu example,
  `static.img-city24.ee/object/` in the CSP (photos), City24's name and € in `homes/format.ts`,
  named searches, corpus and floors, a Tartu student persona. The flag was already drawn.

## Decisions (for Andrew to check)

1. **Own index, two halves.** No published index exists; nothing socio-economic below the
   municipality except the grid's employed count. The census does give Tallinn's 8 districts and
   ~20 towns apart (more than the research expected), so the research's "blend" option was
   taken: area-level grid employment (half) and census-unit unemployment and education (half).
   One-ingredient grid-only was rejected as too thin; benefits (`RL21142`) were dropped because
   students' allowances count as benefits and mark Tartu.
2. **Tenths of people, not of areas.** Ranked by area, 4,000 small villages filled the tenths and
   all 84 Tallinn asumid landed in tenths 9–10 (useless inside the capital). By people aged 15–64
   each tenth holds 84,000 people; Tallinn's asumid now spread from 2 to 10, Tartu's from 2 to 10,
   Narva 1–2, Pärnu mostly 2–5.
3. **Homes through Firecrawl.** City24's API (box, own coordinates) is behind Cloudflare's managed
   challenge; direct and Estonian-IP requests are refused, Firecrawl gets the JSON. Standing yes on
   blocks; one credit a lookup, 60 lookups a day (shares the 200-credit Firecrawl day with Funda's
   fallback). City24's terms were not found.
4. **No portal links.** kv.ee (map API wants a token set by its browser check; `poly=` is a
   server-side hash) and kinnisvara24.ee (Turnstile on search; robots lists `polygons`, `bounds`)
   could not be confirmed; nothing shipped rather than an untested template.
5. **Transit pinned to 2026-12-15** until the new year's timetables are in the feed (see below).
6. **ADS file named in the module** (`vv17_20261120_004740.zip`): the extract list answered 500.

## Runs and publish

- First build `20261209-213223-1a65`: validated, but transit for 2027-01-12 had **0 rail, 0 tram**
  (Elron's and the trams' calendars end 2026-12-31): fixed with `TRANSIT_DATE`.
- Validated build `20261209-214231-181c`: 60,115 connections (bus 57,433, tram 2,191, rail 485,
  ferry 6); `hah validate` 0 failed; `hah plausible` 0 blocking, 0 warnings; corpus 95% of 451.
- Publish: `20261209-215039-a173` (`--publish --version 2026-12-09`).

## Not done

- Driving and transit unmeasured against TravelTime (not called).
- Rebuild transit in January 2027 (drop or move `TRANSIT_DATE`).
- No portal link; kv.ee (the largest portal) not on the map.
- Listings service needs a deploy (City24 adapter, `ee` region) before "Show homes" works.
