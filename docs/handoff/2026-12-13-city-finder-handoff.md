# Handoff: City Finder — choose which city, then find the area — 2026-12-13

Lane **F** of round two. Read `2026-12-13-round2-coordination.md` first.

## The goal

Help someone who doesn't yet know **which city or town** to live in, in a country they may not
know, choose by what matters to them, then hand the chosen place to the area search. Andrew's
intent (2026-11-28, `docs/roadmap/06-city-finder.md`): filter cities on criteria (minimum
population, access to services, internet speed, lifestyle, and "at least three specialty coffee
shops": he loves a pour-over), plot the matches on a map, then "search areas in this city".

## Where things stand

- Designed, not built: `docs/roadmap/06-city-finder.md` and the original spec §12
  (`docs/superpowers/specs/2026-11-28-static-rebuild-design.md`). The legacy "Target Cities"
  page was retired.
- What already exists to build on, per region: walkability's POI layer from OSM
  (`pipeline/hah/walkability/`), the neighbourhood measure per small area, place names and towns
  (geocode index, `known_places.json`, GeoNames `cities15000` in `engine/plausible/towns.json`),
  extent-based search in the app ("Where to look": a place and radius, or the map view).
- 80 regions, built and refreshed by the pipeline on a schedule (`docs/REFRESH.md`): anything
  City Finder needs per region must be a pipeline step so the refresh keeps it current, and
  published **additively** (a new file in each region's version, as the `*-meta.json` backfill
  did on 2026-12-13) so the first release needs no republish of every region.

## Design questions (brainstorm with Andrew; he cares about this one)

- **Which places count as a "city"**: OSM `place=city|town` with boundaries, urban areas, or
  GeoNames' populated places with a radius? One rule for every region.
- **Which criteria**, honestly measured, in every region: population; walkability (share of
  homes in very walkable streets); the neighbourhood measure (share of areas in the better half);
  public transport (stops, or a reach number from the engine); services and amenities counted from
  OSM (shops, schools, GPs, parks, cafés). Specialty coffee isn't a clean OSM tag: research
  (`cuisine=coffee_shop` minus chains by `brand:wikidata`, or other open lists) and be plain in the
  UI about how it's detected. Broadband: Ofcom for GB only; Ookla's open tiles are CC BY-NC-SA
  (check the licence fits before using). Commute to a chosen place could reuse the engine.
- **Where it lives in the app**: a separate entry ("Not sure which city?") on the region step or
  the first question, a city list + map with filters, then "Find areas in <city>" which sets the
  extent of the normal search. Keep the first screen's one-question rule (`DESIGN.md`). Show the
  lead a sketch first: lane E is adding "Email me new homes" to the homes sheet.
- **Scope of the first release**: build it for every region from the pipeline (preferred, since
  every region shares the code), or ship GB and a few others first. Andrew's call.

## Constraints

- Data on R2 via the pipeline; nothing computed from live third-party calls in the browser.
- Region text describes, never ranks places "best/worst" (PRODUCT.md voice); every criterion is
  optional; mobile first; one action colour; 44 px controls; criteria data-driven like
  `app/src/criteria.ts`.
- Big builds run in the cloud (`hah cloud`, `docs/OPERATIONS.md`); tell the lead before any build
  or publish. The scheduled refresh publishes from 03:15 UTC: coordinate so a cities file isn't
  lost when a region is refreshed (it must be produced by the region's build from then on).
- Tests: pipeline pytest on fixtures, app unit and e2e on the committed test region.

## Done when

A person can find cities that fit their criteria in a region, see why each fits, and go to the
area search for one; the data comes from the pipeline for every released region and stays fresh
through the refresh; `PRODUCT.md`, `DESIGN.md`, `docs/DATA.md`, `docs/DATA-SOURCES.md` (new
sources and licences), the roadmap phase and a session record.

## First steps

1. `/start city finder` (worktree `../home-area-helper-cities`).
2. Read `docs/roadmap/06-city-finder.md`, spec §12, `pipeline/hah/walkability/`, `app/src/criteria.ts`,
   `docs/REFRESH.md`.
3. Message the lead, then brainstorm the design with Andrew (`superpowers:brainstorming`).
