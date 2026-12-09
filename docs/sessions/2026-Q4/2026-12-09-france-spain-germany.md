# France, Spain and Germany, built in the cloud — 2026-12-09

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #97 Spain, #98 France, #105 Germany)   **Status:** all three live and checked in production (app 2.37.0, listings 0.15.0); Canada as one region shipped alongside by the cloud-build session (#100)

## Summary
Andrew (2026-12-08, evening): carry on with the "still open" items now that `hah cloud` builds
regions on AWS. The cloud-build session took Canada as one region; this session took France, Spain
and Germany, one agent and one worktree each, building only in the cloud. The lead published each
from its validated cloud run, merged, and checked it on homearea.info.

## Decisions (check these)
- **Germany's measure: GISD 2023 (RKI) per municipality, as published**, under Andrew's
  published-index rule. It is one value per municipality: it can't tell districts apart inside
  Berlin, Hamburg or Munich, and its help text says so. The Zensus rent grid was left out (rent is
  price, not deprivation). No caution: no protected ingredient.
- **France's measure: F-EDI 2021 per IRIS (Santé publique France), as published, with a caution**
  (large households, single parents, foreign nationality, unmarried people). Insee's income,
  education and employment beside it.
- **Spain keeps our own index**: no current small-area index is published (IP2011 is the 2011
  census, IP2021 unpublished).
- **Spain's search answer key moved** to Valladolid and Tàrrega: OSM numbers 2–16% of doors in the
  old pair (Logroño, Cangas de Onís), so the test measured OSM, not search.
- **Homes, under the standing yes with strict limits** (150 lookups a day, 4 s pace, 12 h cache):
  Fotocasa (Spain, listings 0.14.0), ImmoScout24 (Germany, its app's JSON API, 0.15.0; its terms
  §8.2 forbid automated queries); Bien'ici already served France. Links that carry the drawn area:
  Bien'ici, Fotocasa, ImmoScout24.

## What is live
| Region | Measure | Homes | Search, first right |
|---|---|---|---|
| France `/fr` | F-EDI 2021 per IRIS, with a caution | Bien'ici on the map and links | 86% of 560 (addresses 73–76%: OSM holds a quarter of the held-out towns' addresses) |
| Spain `/es` | own index per census section | Fotocasa on the map and links | 91% of 548 |
| Germany `/de` | GISD 2023 per municipality | ImmoScout24 on the map and links | 96% of 560 |

Each: journey, corpus and named searches against homearea.info after the deploy.

## What changed (beyond the region modules)
- **Search, every region's next build:** street words found in thousands of towns are also filed
  under word-town (`leglise-colmar`, `hauptstrasse-…`) and looked up from the town typed; the app
  counts each address shard lookup once; names shards over 3 MB split by three letters
  (`geocode.namesSplit`), over 4.5 MB keep their best-ranked entries; stop words les/des/du/aux and
  Spanish/Catalan articles (by language); Spanish address forms (C/, Avda., nº, s/n, 3º 2ª);
  "Str." = Straße; umlauts also written out (Koeln, Muenchen).
- **Timetables:** Spain gained Madrid's metro, Vigo and Andalusia's consortia (read on the same
  weekday inside their dates; CSVs read with the comma given, not strictly).

## Learnings / gotchas
- **Spot reclaims are the norm**: France's geocode was taken back four times, Germany's
  walkability four times (always a reclaim, never memory). Use `--step-by-step`, and on-demand for
  any step that keeps getting reclaimed (quotas are 64 on-demand / 96 spot vCPU since 2026-12-09).
- **`--from` layers runs**: files an earlier run wrote and a later one no longer writes come back
  (stale transit tiles, old street shards) and fail validation. Rebuild a step in a run that
  starts from the steps before it, or delete the stale files.
- **Transit date in December**: the picker skips 20 Dec–6 Jan; feeds end early January. #103 picks
  the best Tuesday around; `HAH_TRANSIT_DATE` pins it (Germany needs it until January). France's
  timetables are for Tuesday 2026-12-08 (validate warns it has passed): rebuild `transit` in January.
- **A watcher must not grep `hah cloud status`'s list for a run**: old runs scroll off it; use
  `hah cloud status <run>`.
- `hah cloud fetch` leaves basemap files as links into the builder's cache: re-link them before
  serving a fetched build on the Mac.
- Le Puy-en-Velay's feeds (France) time out: skipped.

## Open threads
- France's addresses score 73–76% in the corpus (OSM coverage of the held-out towns); real users get
  the whole BAN. A fairer held-out pair, as Spain did, would measure search instead.
- Rebuild `transit` for France, Spain and Germany in January (winter timetables).
- Next countries (researched): Italy, Portugal, Switzerland, Austria, Estonia, Poland, Hong Kong,
  Singapore, Mexico, Brazil, Chile (`DATA-SOURCES.md`, "Researched on 2026-12-08, not yet shipped").

## Related docs
- `docs/sessions/2026-Q4/2026-12-08-countries-overnight.md`, `2026-12-08-cloud-build-and-ci.md`
- `docs/DATA-SOURCES.md` (France, Spain, Germany), `docs/DATA.md`, `docs/ADDING-A-REGION.md`
