# Austria (`at`): implementation report

2026-12-09. Branch `feat/sess-20261209-add-at`, worktree `home-area-helper-at`. Built only in the
cloud (`hah cloud`, a small builder). The research this follows: `at.md` beside this file.

## What was built

- `pipeline/hah/zones/at.py`: our own index of economic hardship per commune, Vienna by district
  (Statistik Austria's commune table, 2024: unemployment, tertiary education, compulsory schooling
  only), on Statistik Austria's communes of 1 January 2024; indicators `overall`, `education`,
  `employment`.
- `pipeline/hah/regions/at.py`: one `Country`; the address converter (`make_addresses`: BEV's
  register, three Gauss-Krüger zones projected with pyproj on the builder); postcodes from the
  register; Wiener Linien, ÖBB 2026 and FlixBus; the transit day pinned (`TRANSIT_DATE`); willhaben
  homes and links.
- `pipeline/tests/test_at.py` (no network), road profile `at` and its implied limits,
  `known_places.json`, `make_search_corpus.py` and `make_overview_map.py` lines (outline
  `app/src/data/outlines/at.json`), `plausible_accepted.json` (the commune-level measure).
- Language `at` (`app/src/geocode.ts` `LANGUAGES`, `tidyAustrian`; `find.py` `LANGUAGE_GENERIC`):
  German streets plus Vienna's kinds, "Str."/"…g." written out, a flat's parts after the number
  dropped ("12/3/14", "Stiege 2", "Top 5", "Tür 7"), "A-1070".
- Listings: `adapters/willhaben.py` with fixtures and tests; settings, region `at` (EUR), probe
  CLI, filter catalogue, README.
- App: `/at` in `REGIONS` and `_redirects`, `Europe/Vienna` in `ZONE_REGIONS`, the Vienna example
  (Hauptbahnhof, 30 min by public transport), `cache.willhaben.at/mmo/` in the CSP, willhaben's
  name and euro sign in `homes/format.ts`, named searches, corpus and floors. The flag existed.

## Decisions (for Andrew to check)

1. **Measure: our own index per commune** (no published small-area index; everything finer is
   sold). Unemployment, tertiary share and compulsory-only share, equal weights; the employment
   rate left out (an age effect). No income (not open per commune). Spearman 0.84 against
   Vienna's district incomes. One value per commune: Graz, Linz, Salzburg, Innsbruck are each one
   area; accepted in `plausible_accepted.json`.
2. **2024 boundaries**, which carry Vienna's 23 districts and match the 2024 figures exactly
   (2,115 of 2,115).
3. **Addresses:** the register's numbered addresses; plot-number addresses ("GNR …") left out; a
   range filed under its first number; the commune's name as the town.
4. **Timetables: keyless only.** Wiener Linien + ÖBB 2026 + FlixBus. **Both Austrian files end on
   12 December 2026**, so the day is pinned to Thursday 2026-12-10. Missing: every bus outside
   Vienna and the trams of Graz, Linz, Innsbruck and Gmunden. The national data platform
   (data.mobilitaetsverbuende.at) has all of it for the 2027 year, but its sign-up has a
   reCAPTCHA: **Andrew could register (two minutes in a browser), accept its free licence, and
   put `MOBILITAETSVERBUENDE_EMAIL`/`MOBILITAETSVERBUENDE_PASSWORD` in `.envrc`**; a build can then get a token by the password
   grant (realm `dbp-public`, client `dbp-public-ui`) and read each Verbund's GTFS from
   `/api/public/v1/data-sets/{id}/{year}/file` (ids 52–58 for the Verbünde, 66 rail, 69 Linz AG).
   **Written** (`mvo_account`, `mvo_download`, `feeds()` in `regions/at.py`; stubbed tests): with
   `MOBILITAETSVERBUENDE_EMAIL` and `MOBILITAETSVERBUENDE_PASSWORD` set (`hah cloud secrets push MOBILITAETSVERBUENDE_EMAIL MOBILITAETSVERBUENDE_PASSWORD`) the build
   reads the eight Verbünde's files and the rail file for 2027 on Tuesday 2027-01-12 instead of the
   keyless ones. Untested against the real service (no account); check on the first build that
   VOR's file holds Wiener Linien (Transitland treats it as replacing Wiener Linien's).
5. **Homes: willhaben's search pages**, nearest first from the cell's middle. Its robots.txt
   forbids automated access outright: used under the standing yes on blocks with strict limits
   (150 lookups a day, 3 requests each, 4 s apart). No price or size parameters are sent (robots
   disallows them).

## Numbers

- Run `20261209-215556-2f4d` (on demand; two spot runs before it were reclaimed during roads):
  `hah validate` 0 failed, 0 warnings (26 checks).
- Zones: 2,115 (all scored areas joined). Addresses: 2,529,222 register rows, 2,509,832 kept
  (17,553 plot-number addresses out), 17,938 held out; 2,232 postcodes.
- Transit, Thursday 2026-12-10, 07:00–09:00: 86,552 connections: Wiener Linien 79,107 (bus 45,408,
  tram 25,302, metro 8,397), ÖBB 7,381 (rail), FlixBus 64. No feed at zero; every stop served.
  Transit 30 from Vienna 87.2 km² against 13.4 walking.
- Search corpus: 560 cases, **97.9% first right** (addresses 97–99% by form, towns 98%, villages
  96%, postcodes 100%).
- **`hah plausible`: 1 FAIL, 1 WARN** (`transit-region`, `transit-beats-walk@Linz`): Linz has no
  city transit in the keyless data (transit 30 5.3 km² against walk 30 11.0). A FAIL can't be
  accepted, so **the data is not published**: it needs the Verbünde's timetables (decision 4).
- willhaben probe (central Vienna): see `listings/README.md`.

## Gotchas

- Statistik Austria's commune layer of 2026 has Vienna as one polygon (`90001`); 2024's has its 23
  districts. The 2025 layer has Söchau merged into Fürstenfeld.
- BEV's product page answers 403 to curl; the `data.bev.gv.at` download works.
- ÖBB's GTFS sits in a folder inside the zip (the reader already looks by file name).
- The data platform's dataset list is public (`?tagFilterModeInclusive=true` is required, or it
  answers 400), the files are not.

## City feeds checked after the first build (2026-12-10)

None keyless: Linz AG (GML lines and stops, and the EFA trip-planner API; no timetable file), Graz
(TRIAS by e-mailed agreement), Salzburg and Innsbruck (nothing), the Mobility Database (Wiener
Linien only), Transitland (token-gated mirrors of the Verbünde's files). Details in
`DATA-SOURCES.md`, "Austria". The Verbünde's platform stays the one source that fixes Linz.

## Left undone

- **Publishing.** Blocked by `hah plausible` (Linz). Once Andrew has the account: `hah cloud
  secrets push MOBILITAETSVERBUENDE_EMAIL MOBILITAETSVERBUENDE_PASSWORD`, then `hah cloud build at --corpus --size small --on-demand`,
  check the transit log and `hah plausible`, then `--publish --version <date>`. The app's `/at`
  must not be deployed before the data is published.
- The Verbünde's timetables (needs the account, above).
- ÖBB's and Wiener Linien's 2027 files: rebuild transit after 13 December 2026 with
  `OEBB_YEAR = 2027` and a new `TRANSIT_DATE`.
- A second homes source (ImmoScout24.at, derStandard) and a link that carries the drawn area.

## Afterwards (2026-12-10)
Andrew registered and the licence was accepted; the build reads every Verbund's file (296,309
connections), `hah plausible at` passes with no warnings, and Austria is published as
`at/2026-12-10`. See `DATA-SOURCES.md`, Austria, "Used (since 2026-12-10)".
