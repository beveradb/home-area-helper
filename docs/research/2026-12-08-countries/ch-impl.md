# Switzerland (`ch`): implementation report

2026-12-09. Branch `feat/sess-20261209-add-ch`, worktree `home-area-helper-ch`. Built only in the
cloud (`hah cloud`, small builders). The research this follows: `ch.md` beside this file.

## What was built

- `pipeline/hah/zones/ch.py`: the ESTV's median equivalised net income per commune (tax year
  2022, `median_reinka`), ranked into tenths, on swisstopo's swissBOUNDARIES3D of January 2022.
- `pipeline/hah/regions/ch.py`: one `Country`; the address converter (`make_addresses`, LV95 to
  WGS84 with pyproj, run inside the geocode step on the builder); postcodes; the national GTFS
  by timetable year; Flatfox homes and links.
- `pipeline/tests/test_ch.py` (15 tests, no network), road profile `ch`, `known_places.json`,
  `make_search_corpus.py` and `make_overview_map.py` lines (outline `app/src/data/outlines/ch.json`).
- Languages: a `ch` entry in `LANGUAGES` (`app/src/geocode.ts`) and `LANGUAGE_GENERIC`
  (`find.py`), as Belgium's `be`; `geocode.LANGUAGE_ALT_TAGS` makes places' `name:de/fr/it/rm`
  searchable in Switzerland only (other regions' builds are unchanged).
- Listings: `adapters/flatfox.py` with fixtures and 15 tests; settings, region `ch` (CHF), probe
  CLI, filter catalogue (`objectType`, `minM2`, `maxM2`, `roomShare`, `maxDays`), README.
- App: `/ch` in `REGIONS` and `_redirects`, `Europe/Zurich` in `ZONE_REGIONS`, the Bern example,
  `flatfox.ch/thumb/` in the CSP (photos), Flatfox's name and CHF in `homes/format.ts`, named
  searches, corpus and floors, a newcomer persona (ETH Zürich) in the live suite.

## Decisions (for Andrew to check)

1. **Measure: median equivalised net income per commune.** No open index exists (Swiss-SEP needs a
   signed contract). Median rather than mean (tax-haven communes); equivalised net rather than
   taxable income (comparable across household sizes; the two rank almost the same). One value
   per commune: Zürich, Geneva, Basel, Bern are each one area; help text says so. City quarters
   (Zürich's 34, CC0) were not mixed in.
2. **2022 boundaries**, to match the ESTV's commune list exactly (2,148 of 2,148 joined); merged
   communes show their pre-2023 parts and names.
3. **Addresses: real addresses with a door number**; the register's sub-numbers ("31.1", mostly
   non-official second buildings) and planned addresses are left out. Bilingual streets are filed
   under both names.
4. **One `ch` language for German, French and Italian** (the code allows one per region).
5. **Transit date: Tuesday 2027-01-12**, the step's own choice, inside the 2027 timetable file
   (which starts 13 December 2026). `GTFS_YEAR` must change each December.
6. **Homes: Flatfox's API** (open, documented, keyless). Its terms page was not found (`/en/terms/`
   is 404 behind a cookie wall); limits as every portal (150 lookups a day, 4 s pace). Sale
   listings are thin (18 in a box over Zürich); no Swiss portal link carries a drawn shape.

## Numbers

- Zones: 2,148 communes, one indicator (`income`), 5.3 MB.
- Addresses: 3,310,801 rows in the directory; 2,466,671 points kept; 10,866 held out (Langnau
  im Emmental, Delémont, Biasca). OSM adds 2,244,847 addresses. 3,190 postcodes.
- Transit (2027-01-12, 07:00–09:00): 371,913 connections from the national feed (bus 314,456,
  tram 29,358, rail 18,421, other 8,035, metro 1,499, ferry 135), FlixBus 21. No feed at zero.
  Transit 30 from Zürich HB reaches 89.7 km² against 13.4 walking (table in `ACCURACY.md`).
- Search corpus: 560 cases, 96% first right (addresses 93–97% by form, towns 98%, villages 95%,
  postcodes 100%); misses are OSM numbers missing in held-out Delémont.
- Flatfox probe (central Zürich, rent): 100 homes placed (cell capped at 400 pins), 81 with a
  photo, 34 rooms in shared flats.

## Gotchas

- `hah cloud --step-by-step` syncs the whole S3 cache (134 GB) for each step: 6–9 minutes each.
- A spot retry resolves `HEAD` again: an unpushed local commit made mid-chain killed the chain
  ("isn't on GitHub yet"). Push every commit at once while a chain runs.
- OSM's country name is "Schweiz / Suisse / Svizzera / Svizra" (spaces round the slashes).
- Known search weak spot: "ETH Zürich" ranks an office of that name in Glattbrugg first.

## Left undone

- Zürich's own quarter incomes (would split the biggest flat area).
- A sale source beyond Flatfox (Homegate, ImmoScout24.ch, Newhome, Comparis refused plain fetches
  in research; not retried).
