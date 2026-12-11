# Poland (`pl`): implementation report

2026-12-10. Branch `feat/sess-20261210-add-pl`, worktree `home-area-helper-pl`. Built only in the
cloud (`hah cloud`, large builders, one step a run). The research this follows: `pl.md` beside
this file.

## What was built

- `pipeline/hah/zones/pl.py`: our own hardship index. Per unit (PRG's 3,227 cadastral units:
  gminas, the town and rural parts of mixed gminas, Warsaw's 18 districts, Kraków's and Łódź's
  delegatury) from GUS's Local Data Bank: registered unemployment (2024), census 2021 education
  (higher; primary or less), the gmina's PIT share per person (2023). Area by area from
  Eurostat's 2021 grid (employment rate), shared by PRG's address points; in towns with 30,000
  or more people of working age each 1 km square is an area of its own. Indicators `overall`,
  `employment`, `education`, `income`; tenths of people aged 15 to 64. `zones/ee.py`'s grid reader
  takes a country now.
- `pipeline/hah/regions/pl.py`: one `Country`; the address converter (`make_addresses`: PRG's
  shapefile out of its Deflate64 zip with `7z`, `ogr2ogr` to WGS84); postcodes from the register;
  36 timetables (rail, WKD, 33 city networks, FlixBus); Otodom homes and area links.
- `pipeline/scripts/bdl_variables.py` (lists BDL variables; how the measures were chosen).
- `pipeline/tests/test_pl.py` (no network), road profile `pl` and implied limits, `known_places.json`,
  `make_search_corpus.py` and `make_overview_map.py` lines (outline `app/src/data/outlines/pl.json`),
  `manifest.schema.json` (language `pl`).
- Language `pl` (`app/src/geocode.ts`: `tidyPolish`, `streetKinds`, a new optional field used only
  by Polish; `find.py` `LANGUAGE_GENERIC["pl"]` and `street_group_key`): "ul."/"ulica" droppable,
  "al./aleja/aleje", "pl./plac", "os./osiedle" either way, a flat after "/", "m.", "lok." dropped,
  streets named after dates ("3 Maja 12"), "00-001 Warszawa", diacritics typed without accents.
- Listings: `adapters/otodom.py` with fixtures and tests; settings, region `pl` (PLN), probe CLI,
  filter catalogue, README. Engine: `otodomUrl` in `portals.ts`.
- App: `/pl` in `REGIONS` and `_redirects`, `Europe/Warsaw` in `ZONE_REGIONS`, the Kraków example,
  `ireland.apollo.olxcdn.com/v1/files/` in the CSP, Otodom's name and "zł" in `homes/format.ts`
  and `HomesSheet.tsx`, named searches, corpus and floors. The flag existed.

## Decisions (for Andrew to check)

1. **Measure: our own index.** No published small-area index (GUS's poverty maps stop at the
   powiat). Unit figures plus the grid's employment rate, as Estonia; the big towns as 1 km
   squares so Wrocław, Poznań or Gdańsk aren't one value.
2. **PIT per head from 2023, not 2024:** the 2024 financing law changed the shares and small
   gminas jump. Cities with powiat rights cut to the gmina's 38.34 of 48.59.
3. **Education of people aged 13 and over** (the only census table per gmina): pupils dilute
   "higher" and add to "primary or less" in young places; kept, as the best open figure.
4. **A free BDL key** registered with `ANDREW_SIGNUP_EMAIL` (`BDL_API_KEY`, in the parent
   `.envrc` and the builder's secrets): BDL's anonymous variables list refused every client on
   2026-12-10.
5. **Timetables from community mirrors** where the city publishes none or a moving address
   (mkuran.pl, ODT, kasznia.net, zbiorkom.live; licences recorded as found, some none).
6. **Otodom under the standing yes:** robots.txt disallows `/api/query`; 150 lookups a day.

## Numbers

{{NUMBERS}}

## Left undone

{{UNDONE}}
