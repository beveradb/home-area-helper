# Six more countries from the queue, built in the cloud — 2026-12-09/10

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #116 Hong Kong, #117 Portugal, #118 Switzerland, #120 Estonia, #122 Mexico, #127 Austria, #128 Austria's live journey)   **Status:** done: six regions live and checked in production (app 2.45.0, listings 0.21.0)

## Summary
Andrew (2026-12-09, `/autonomous`): "add more countries from the queue in DATA-SOURCES.md ('At a
glance'), easiest first, building in the cloud". The lead ran one agent per country in its own
worktree (brief: build, validate and publish in the cloud; homes; app; docs; no versions, no PR, no
deploy). The lead then merged `origin/main` into each branch in turn (shared files: the CSP,
listings' config and catalogue, known places, the overview map, the docs' tables), bumped versions,
ran every test suite, `hah plausible`, a local code review, deployed the listings service from the
branch, opened the PR, merged after CI and checked the region on homearea.info (live corpus and the
region's live persona journey). Two waves: Hong Kong, Portugal, Switzerland; then Estonia, Mexico,
Austria.

## What is live
| Region | Measure | Addresses | Timetables | Homes | Search, first right |
|---|---|---|---|---|---|
| Hong Kong `/hk` | GHESI 2021, 2,252 areas, as published | 176,609 buildings (Address Lookup Service) + estates and villages; no postcodes | community GTFS + trams, 256,730 | Centaline on the map (box, clipped) | 93% of 379 |
| Portugal `/pt` (mainland) | own index per parish (INE 2021 + 2024 income) | 2.3M doors (INE via OpenAddresses) | 22 feeds, 210,463, date pinned 2026-12-15 | Casa Sapo on the map; Imovirtual links carry the area | 95% of 557 |
| Switzerland `/ch` | ESTV median equivalised income per commune | 2.47M (swisstopo directory), de/fr/it | national GTFS 2027, 371,913 | Flatfox on the map (mostly rent); Flatfox box links | 96% of 560 |
| Estonia `/ee` | own index: grid employment rate + unit's unemployment and education, tenths of people | 298,297 (ADS) | national, 60,115, pinned 2026-12-15 | City24 on the map (through Firecrawl, 60 a day) | 95% of 451 |
| Mexico `/mx` | CONAPO marginalisation per urban AGEB (50,790), as published | 12.75M doors (INEGI via OpenAddresses) | 13 feeds, 1,170,478, pinned 2026-12-15 | Inmuebles24 (Mexican proxy) then Casas y Terrenos on the map; Mercado Libre box links | 86% of 660 (villages 59%: shared names) |
| Austria `/at` | own index per commune, Vienna by district | 2.51M (BEV register) | every Verbund's GTFS via Andrew's account, 296,309 | willhaben on the map; willhaben links | 98% of 560 |

## Decisions (check these)
- **Portugal: mainland only** (Madeira and the Azores out, as Spain's Canaries); **own index**, since
  EDI-PT is from the 2011 census (Spearman 0.33 against ours).
- **Hong Kong: English names only** (OSM `name:en`); Chinese search would need its own index scheme.
- **Switzerland: one value per commune** (Zürich is one area), accepted in `plausible_accepted.json` as Germany's.
- **Estonia ranks in tenths of people**, not of areas (by area all of Tallinn was in the top fifth).
- **Mexico: Inmuebles24 first** (newest 60 a lookup, broad) then Casas y Terrenos (more in CDMX and
  Guadalajara, thin in Monterrey): one line in `listings/hah_listings/config.py` to swap.
- **Homes under the standing yes on blocks**, strict limits everywhere (≤150 lookups a day, 4 s pace):
  Casa Sapo (terms not read; a 429 after 9 requests), willhaben (robots.txt forbids), Inmuebles24 and
  Casas y Terrenos (terms forbid automated searching), City24 (Cloudflare challenge, via Firecrawl,
  terms not found).
- **Plausibility rules changed (engine):** a town under 200,000 where the land runs out (walk 30 <
  1.5 × walk 20: car-free Cheung Chau) isn't held to the bike and car rules; a city with **no
  timetabled stop within 5 km** warns `no-timetable` instead of failing (Tijuana, Puebla, Ecatepec
  publish no timetable; accepted with reasons). A city with stops and no service still fails.
- **Austria waited a day on Andrew's sign-up** (the Verbünde's platform has a reCAPTCHA; no city
  publishes a keyless timetable, and without them Linz failed `hah plausible`). Live since
  2026-12-10: see "Afterwards" below. Its own index (no published one); willhaben's robots.txt
  forbids automated access (standing yes, strict limits).

## Shared code changed
- `pipeline`: `english_names`, `named`, `context_kinds` (opt-in per region); address-points `rows`
  schema; `hah validate` accepts a region with no postcodes; `find.py` `street_group_key` by language
  and `group_streets(language, kinds)`; `LANGUAGE_ALT_TAGS` (Swiss name:de/fr/it/rm); `Feed.within`
  (a feed read on the same weekday a year earlier, inside its services: Mexico City's ended 2025-12-31).
- `app/src/geocode.ts`: `streetArticles` (pt), `ch` and `et` language entries, Mexican forms in the
  shared Spanish tidy-up, a street word that is also the town's last word no longer hides the street.
- `listings`: adapters `centaline`, `casasapo`, `flatfox`, `city24`, `inmuebles24`, `casasyterrenos`
  (0.16.0 → 0.20.0, each deployed from its branch with main merged; contract check passed each time).

## Learnings / gotchas
- **Agents' branches all touch the same shared files**: merge them one at a time and union by hand
  (the CSP line and `csp.test.ts` order must match; listings' adapter order follows the regions'
  order in `config.py`; `filters.json` lists; `known_places.json`; regenerate `overview-map.json` with
  `make_overview_map.py <cc>` rather than merging it).
- **A resolver script that opens a file for writing before building its text** empties the file on
  an exception (PRODUCT.md once): build first, then write. `git checkout -m <file>` brings the
  conflict back.
- **Sync only the region's cache** (`--cache "<cc> transit/<cc> corpus world osm"`): the whole cache
  is 134 GB, 6–9 minutes a run.
- **Push every commit at once while a cloud chain runs**: a spot retry checks out the latest pushed commit.
- **December timetables**: Portugal, Estonia and Mexico are pinned to 2026-12-15 (city feeds end
  2026-12-31); Switzerland's source is per year (`GTFS_YEAR` in `regions/ch.py`, change each December).
- **Indianapolis, Omaha, Little Rock and Tulsa have no stop within 5 km** in their state builds (IndyGo, Metro, Rock Region, Tulsa Transit feeds missing): known gaps in the plausibility baseline, now under `no-timetable@<town>`.
- The home-servers-config image tag for homearea-listings is still 0.3.2 (no session has bumped it since).
- A network drop killed two agents mid-build; `SendMessage` resumed them from their notes.

## Open threads
- **January:** rebuild transit for pt, ee, mx (and fr, es, de), drop the pinned dates. Austria and
  Switzerland read per-year files: check their year constants (`MVO_YEAR` in `regions/at.py`,
  `GTFS_YEAR` in `regions/ch.py`) each December.
- **hf2's LAN SSH** (`homefanless2local`, port 8922) refused connections on 2026-12-10 afternoon; the
  deploy went through `HAH_HF2_HOST=homefanless2`. Worth a look.
- Indianapolis, Omaha, Little Rock, Tulsa: no stops in their state builds (feeds missing): known in
  the plausibility baseline as `no-timetable@<town>`.
- TravelTime references for every new region (ask first).
- Mexico: timetables for Monterrey, Puebla, León, Tijuana, Juárez; adapters for Lamudi, Vivanuncios.
- Queue left ("At a glance"): Italy, Poland, Singapore, Brazil, Chile.

## Related docs
- `docs/research/2026-12-08-countries/{hk,pt,ch,ee,mx,at}-impl.md` (each build's report)
- `docs/DATA-SOURCES.md`, `docs/DATA.md`, `docs/ACCURACY.md`, `docs/TESTING.md` ("Plausibility")
- Previous: `docs/sessions/2026-Q4/2026-12-09-france-spain-germany.md`

## Afterwards: Austria live (2026-12-10)
Andrew registered on the Verbünde's platform; the licence was accepted in its web page (a
Playwright window, signed in by him); the account went to the builder's secrets
(`MOBILITAETSVERBUENDE_EMAIL`, `MOBILITAETSVERBUENDE_PASSWORD`). Two fixes on the way: the licence
must be accepted before any download (HTTP 451), and a token lasts five minutes, so the build now
logs in for each file (HTTP 401 on the second file otherwise). Review fix: "g." is Gasse only
before a number ("Salzburg." became "Salzburgasse"). Run `20261210-185737-4442`: 296,309
connections (Linz AG 10,343, Graz's trams 4,712), `hah validate` 26 checks passed, `hah plausible
at` 0 blocking, 0 warnings. Published as `at/2026-12-10` (run `20261210-195922-0fc9`); listings
0.21.0 deployed; merged as #127 (app 2.45.0); live corpus and the new Vienna persona journey (#128)
pass on homearea.info.

To push secrets from the Mac, both `.envrc` files are needed (the AWS keys are in the parent's, the
account in the repo's): `cd pipeline && direnv exec ~/Projects/beveradb bash -c 'source ../.envrc &&
uv run hah cloud secrets push NAME…'`.
