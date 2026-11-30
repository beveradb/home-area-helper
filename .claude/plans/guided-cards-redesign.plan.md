# Plan: Guided cards UX redesign

**Created:** 2026-11-29
**Branch:** feat/sess-20261129-1845-ux-redesign
**Status:** Approved (Andrew: "Yes, build it")

## Overview
Replace the long form beside a map with the "Guided cards" direction Andrew chose: three plain
questions on a first visit, then a map whose answer is one colour, with a card per named area.
Brief and direction contract: `app/.impeccable/surfaces/src-app-tsx.md`. Product truth:
`PRODUCT.md`. Evidence: `app/.impeccable/critique/`.

Andrew chose this direction because it extends best (more countries, more data-backed
filters), so criteria are data-driven from the region manifest.

## Requirements
- [ ] First visit: Step 1 (somewhere to get to? one / two or more / no), Step 2 (place + mode
      + minutes, or a town + radius), Step 3 (neighbourhood), then Areas.
- [ ] No run button: compute when the search is valid, recompute live on edits.
- [ ] Areas: map + one card per named area (name, journey time, walkability, Homes).
- [ ] Tapping an area on the map selects its card, and the reverse.
- [ ] Homes sheet: rent/buy, type, beds, price (remembered), then portal links for that area.
- [ ] Chips above the map open one editor each; Search tab shows the whole search to edit.
- [ ] Neighbourhood: Walkability, Overall deprivation, Crime, Education up front in words;
      other domains behind "More detail".
- [ ] Map: answer solid indigo with white edge and names; reach, ruled-out, extent and
      shading behind "Show why", which carries its own key.
- [ ] Saved tab: saved searches, save with an inline name, copy link. Start again has undo.
- [ ] Share links v3/v2/2019 and saved searches keep working.
- [ ] WCAG 2.2 AA, 44 px targets, keyboard paths, reduced motion. No third-party requests
      (Nunito self-hosted).
- [ ] Empty results explain themselves and offer one-tap relaxing of filters.

## Technical approach
- **Engine** (`engine/src/query.ts`, new `areas.ts`): `QueryResult.areas`, one per result
  polygon, largest first: `{ index, areaKm2, centre, minutes: [{target, mode, minutes}] }`.
  Cells are labelled per polygon with `fillEvenOdd`; journey minutes are the minimum of each
  target's per-mode time raster over the area. A second engine call `areaWalkability()`
  returns the mean walkability band per area for the last result, so the map isn't delayed
  by walkability tiles when no walkability filter is set.
- **Portals** (`engine/src/portals.ts`): export `areaLinks(rings, prefs, portals)` for one
  polygon; `portalLinks` keeps its behaviour.
- **Names**: pipeline writes a reverse gazetteer `geocode/near/<cell>.json` (places only, by
  0.5 x 0.25 degree cell) and `manifest.geocode.near`. The app names each area from the
  best-ranked place inside it, else the nearest; without the file it falls back to
  "2 miles north of Leeds station". Additive: old app + new data and new app + old data work.
- **Criteria registry** (`app/src/criteria.ts`): built from the manifest: walkability and each
  deprivation indicator as `{id, label, featured, levels, get, set, chipText}`. Featured ids
  default to overall, crime, education; a region can add indicators without UI changes.
- **State** (`app/src/state/store.ts`): keep `SearchState` and URL formats. Add UI state:
  `view`, wizard step and kind, `selectedArea`, `areaNames`, `areaWalk`, undo snapshot.
  Auto-run whenever the search is runnable and every placed target has a mode (or came from
  a link).
- **UI** (`app/src/components/*`): Shell with TabBar; StepFlow; CommuteEditor; AreaEditor;
  NeighbourhoodEditor; Chips; AreasView + AreaCard; HomesSheet; SavedView; InfoSheet;
  WhySheet; Sheet (native `<dialog>`). Old TargetCard/SearchArea/Neighbourhood/Results/
  Saved/About are replaced.
- **Map** (`app/src/map/*`): warm pale basemap, indigo result per-area features, name labels,
  selected state, click to select; why-layers off by default.
- **CSS**: tokens from the direction contract; mobile first, desktop a 420 px column + map.

## Implementation steps
1. [ ] Engine: `areas` + `areaWalkability` + `areaLinks`, with tests.
2. [ ] Pipeline: reverse gazetteer, manifest + schema, e2e/engine fixtures, tests.
3. [ ] App state: criteria registry, store UI state, naming, auto-run, undo; unit tests.
4. [ ] App UI: components, map, styles.
5. [ ] Tests: rewrite component tests and e2e for the new flow (links, saved, map click,
      phone layout); keep url tests.
6. [ ] Verify at 390x844 and 1400x900; detector; finish review; DESIGN.md.
7. [ ] Docs: README screenshots, ARCHITECTURE, DATA, roadmap 01, CLAUDE.md UI section.

## Files
| File | Action |
|---|---|
| `engine/src/areas.ts`, `areas.test.ts` | Create |
| `engine/src/query.ts`, `portals.ts`, `index.ts`, `manifest.ts` | Modify |
| `pipeline/hah/geocode.py`, `manifest.py`, `manifest.schema.json`, tests, fixture scripts | Modify |
| `app/src/criteria.ts`, `areaNames.ts` | Create |
| `app/src/state/store.ts`, `types.ts` | Modify |
| `app/src/components/*` | Replace |
| `app/src/map/MapView.tsx`, `style.ts`, `app/src/styles.css`, `main.tsx` | Modify |
| `app/e2e/*.spec.ts`, `app/src/components/components.test.tsx` | Rewrite |

## Testing strategy
- Engine unit tests for area labelling, minutes, walk means, single-area links.
- Pipeline tests for the reverse gazetteer.
- App unit tests: registry, naming, wizard flow, chips, Homes sheet, undo, link round trip.
- e2e (Peterborough fixture): each persona path, share link, 2019 link, saved, map click,
  phone layout.
- Manual: real GB data at phone and desktop sizes.

## Open questions
- Data must be rebuilt and published (`hah build gb --only geocode manifest`, then
  `hah publish gb`) for area names in production; until then the fallback names show.
  Publishing is confirmed with Andrew at ship time.

## Rollback
Revert the PR; Cloudflare Pages redeploys the previous app. The data change is additive, and
`hah rollback gb` restores the previous data version.
