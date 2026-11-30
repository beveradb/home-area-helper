# Guided cards UX redesign, shipped — 2026-11-30

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 6664478 (PR #31; app 2.2.0; data `gb/2026-11-29b`)   **Status:** shipped

## Summary
Roadmap phase 01. The long form beside a map was replaced by "Guided cards": three questions
on a first visit, then a map whose answer is one colour, with a card per named area. Andrew
chose it from three directions **because it extends best to more countries and more
data-backed filters**. It is live at homearea.info and verified in production. He called it
"good enough for now" and wants to move on to the next phases, naming adding the USA.

The session ran on Fable with `/ux` (Impeccable): init → critique → direction round → build →
finish review (three rounds) → DESIGN.md → local code review → `/shipit`.

## Andrew's answers (2026-11-29)
- **Audience:** public-first; his own power-user needs stay reachable.
- **Personas:** all four are real. His own is the neighbourhood-first explorer (deprivation and
  walkability, no commute; he works remotely). Also: single-commute relocator, two-commute
  couple, family with schools plus commute.
- **Success:** for now, the hand-off to property portals. Later he wants live listings on the
  site's own map (maybe on-demand scraping of public listings): a future phase.
- **Map:** he couldn't tell which shaded area was the answer without finding a key; the rust
  "ruled out" wash was louder than the answer. He confirmed indigo for the answer.
- **Scope:** no run button, named areas, persona starting points, tappable areas: all in.
- **Neighbourhood, up front:** Walkability, Overall deprivation, Crime, Education.

## What changed

### App (`app/src`)
- **Three views** behind a tab bar: Search, Areas, Saved. On a phone the map shows on Areas,
  and joins the Search view as a 28dvh strip once there is an answer. Desktop: a 440 px column
  plus the map.
- **Search:** `StepFlow` (three questions; step 1 options advance on tap; an example card with
  a picture of the app's own map), then `SearchSummary` (one row per choice, each opening its
  editor in a sheet).
- **No run button:** `App.tsx` runs the search (350 ms debounce) whenever `readyToRun`: a place
  or area is set and every placed target has a way to travel (targets from links are exempt).
  `isPending` drives an "Updating…" pill and fades the old answer.
- **Areas:** `Chips`, the map, `AreaCard` (name, "from N min by bike", walkability, size, Homes).
  Small pockets (under 3% of the biggest area or 0.08 km²) fold behind "Plus N small pockets".
  Empty results offer one-tap "Loosen to…" buttons.
- **Sheets** (`Sheet.tsx`, native `<dialog>`): `edit` sheets are non-modal, docked left on
  desktop, and leave the map usable; `modal` sheets (Homes, Info) take the screen.
- **Criteria are data-driven:** `criteria.ts` builds walkability and each manifest indicator
  into a criterion with levels in words; `FEATURED_INDICATORS` picks what shows before
  "More detail". Phrases live in `words.ts`.
- **Area names:** `areaNames.ts` names each area from `geocode/near/` (best-ranked place
  inside, else nearest within 3 km, else "3 miles north of Leeds station").
- **Map** (`map/MapView.tsx`, `style.ts`): answer in action indigo at 85% with a white edge and
  name pills; reach, ruled-out and shading are opt-in in "Why these areas?" (with its key);
  pale warm basemap; a ResizeObserver keeps the canvas sized; motion is off under
  `prefers-reduced-motion`.
- Nunito Variable, self-hosted. Every control is at least 44 px (`e2e/mobile.spec.ts`).
- Removed: `TargetCard`, `SearchArea`, `Neighbourhood`, `Results`, `Saved`, `About`.

### Engine
- `areas.ts`: `QueryResult.areas` (size, a point inside, shortest journey per target), by
  labelling cells per polygon. `areaWalkability()` is a separate call so commute-only searches
  don't wait for walkability tiles. `portals.ts`: `areaLinks()` for one polygon.

### Pipeline and data
- `geocode.py` `write_near`: `geocode/near/<ix>_<iy>.json`, places by 0.5° x 0.25° cell
  (GB: 367 cells, 2.9 MB); optional `manifest.geocode.near`. Additive in both directions.
- Published `gb/2026-11-29b` (previous `gb/2026-11-29`). The main clone's `pipeline/out` has
  the rebuilt geocode files and manifest.

### Docs and records
- `PRODUCT.md`, `DESIGN.md` (repo root), `app/.impeccable/design.json`,
  `app/.impeccable/surfaces/src-app-tsx.md` (brief and direction contract),
  `docs/roadmap/01-ux-critique-2026-11-29.md` (critique of the old UI, 21/40),
  README screenshots, ARCHITECTURE and DATA notes, CLAUDE.md UI rules.

### Tests at ship
| Suite | Result |
|---|---|
| Engine | 49 passed |
| App | 51 passed (79% coverage) |
| Pipeline | 63 passed |
| e2e | 15 passed |
| Production smoke | passed; example search shows named areas; no third-party requests |

## Decisions & rationale
- **Guided cards over "Signpost" and "Highlighter":** Andrew's call, for extensibility.
- **Step 1 advances on tap** (no Next): one tap fewer; recorded in the brief.
- **Area size stays on the card** against the reviewer's advice: it helps compare areas.
- **Edit sheets are non-modal:** a modal dialog made the map inert, so a map click to place a
  pin closed the sheet instead (found by code review).
- **No count in the example caption:** it would go stale with each data build.
- **PR opened without `@coderabbitai ignore`:** the CodeRabbit CLI here is on the work
  account, so review was a local subagent; no bot review arrived before merge.

## Learnings / gotchas
- **Vite 8 allows one dev server per project** (`vite:command-lock`): stop the first before
  starting another with a different `VITE_DATA_URL`.
- **A MapLibre map created while hidden keeps a 400x300 canvas.** Follow the container with a
  ResizeObserver.
- **A phone-only CSS rule leaked to desktop** by specificity (`[data-view][data-live]` beat the
  desktop media rule), shrinking the map mid-flow and leaving it zoomed out. Scope such rules
  with `max-width`.
- **The e2e region has no glyph fonts**, so map labels are HTML markers, not a symbol layer.
- **Same-day publish** needs `--version 2026-11-29b`. Credentials:
  `PERSONAL_CLOUDFLARE_API_TOKEN`/`_ACCOUNT_ID` were already in the shell.
- **`cp -cR` (APFS clone)** copies `pipeline/out` (1.1 GB) into a worktree instantly, then
  `uv run hah build gb --only geocode manifest` takes about a minute.
- **Impeccable's finish reviewer rejects invalid screenshots before judging anything**: wait
  for the map to settle, and capture viewport-only at the named size.
- **`.impeccable/` runtime folders ignore themselves** (critique, mocks, review, questions), so
  anything worth keeping from them must be copied into `docs/`.
- `gh pr merge --delete-branch` isn't usable from a worktree; merge, then clean up.

## Open threads & next steps
- **Next phases** (Andrew named adding the USA): `docs/roadmap/05-new-regions.md` needs its
  research session first (South Carolina sources, an index like SVI or ADI, ZIP geocoding,
  Zillow/Redfin polygon links, multi-region UX, R2 budget). The UI is ready for it:
  criteria come from the manifest, and a region question can precede step 1.
- Other phases: public transport (02; ask Andrew to register a Rail Data Marketplace account),
  driving accuracy (04), City Finder (06), hardening (07), and in-site listings (new, unplanned).
- **Rough edges left:** some OSM area names are obscure (Leeds centre reads "Camp Field &
  Crown Point"); the "map data didn't load" card and the desktop pending fade were checked in
  code only; the deep-blue walkability shading sits close to the answer indigo.
- Start the next session from `docs/handoff/2026-11-30-handoff.md`.

## Related docs
- `docs/handoff/2026-11-30-handoff.md`
- `PRODUCT.md`, `DESIGN.md`, `docs/roadmap/01-ux-redesign.md`, `docs/roadmap/01-ux-critique-2026-11-29.md`
- `docs/roadmap/README.md`, `docs/roadmap/05-new-regions.md`, `docs/ADDING-A-REGION.md`
- `docs/sessions/2026-Q4/2026-11-29-walkability-independent-criteria.md`
