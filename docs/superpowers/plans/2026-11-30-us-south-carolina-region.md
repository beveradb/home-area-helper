# South Carolina Region Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** South Carolina live as a second region: roads, our own Census index, ZIP and place search, walkability, a basemap, and a "Where are you looking?" question.

**Architecture:** One new pipeline adapter (`us_sc`) reusing the GB steps; the manifest gains the region-specific words and settings the app hard-codes today; the app chooses a region from the path, a remembered choice or a question, and reads wording from the manifest.

**Tech Stack:** as the repo (Python/uv pipeline, TypeScript engine, React app).

**Spec:** `docs/roadmap/05-new-regions.md` (research, decisions, the index section). The index prototype and its validated output are in `~/Projects/beveradb/hah-data-cache/us/acs-prototype/` (`deprivation_prototype.py`, `sc_bg_deprivation.csv`).

This is plan 2 of 3. Plan 1 is the listings service (done). Plan 3 puts homes on the map and uses the manifest's `listings` block defined here.

## Global Constraints

- GB must be unchanged for users: same manifest content apart from added optional fields, same links, same wording. Old manifests (without the new fields) must still load.
- Manifest changes are made in `pipeline/hah/manifest.schema.json`, `pipeline/hah/manifest.py` and `engine/src/manifest.ts` together; regenerate fixtures (`pipeline/scripts/make_engine_fixture.py`, `make_e2e_region.py`).
- No runtime third parties in this plan (plan 3 adds the two named exceptions).
- Criteria stay data-driven: no indicator label, level or caption for a region in a component.
- Every control at least 44 px; read `PRODUCT.md` and `DESIGN.md` before UI work; `app/e2e/mobile.spec.ts` must pass.
- The index has no protected-class ingredients and is never called "ADI".
- Share links v3, v2 and 2019 links keep working and mean `gb`.
- Before changing GB speeds: don't. US speeds go behind a profile parameter.

## Manifest additions (all optional; exact names)

```ts
locale?: "en-GB" | "en-US";                       // default "en-GB"
zones.indicators[i].featured?: boolean;           // default: id in ["overall","crime","education"]
zones.indicators[i].words?: {
  chip: string;                                   // name used in chips: "Deprivation" | "Hardship"
  help?: string;
  levels: { value: number; label: string; short: string }[];   // includes value 0
  ends: [string, string];
};
geocode.postcode?: "uk" | "us-zip";               // default "uk"
portals: string[];                                // was a union of three; may be empty
listings?: { url: string; channels: ("buy" | "rent")[] };
```

`us-sc` values:
- `id: "us-sc"`, `name: "South Carolina"`, `units: "imperial"`, `locale: "en-US"`, `portals: []`,
  `listings: { url: "https://listings.homearea.info", channels: ["buy", "rent"] }`,
  `bbox: [-83.9, 31.6, -78.0, 35.7]` (state plus about 30 miles), `defaultView: { center: [-80.9, 33.9], zoom: 6.6 }`.
- One indicator: `id: "overall"`, `label: "Economic hardship"`, `featured: true`, `nations: { sc: "homearea.info index from ACS 2020–2024" }`, words:
  `chip: "Hardship"`; `help: "Ten Census survey measures of an area's economic circumstances (income, poverty, unemployment, education, food assistance, crowded housing, and access to a car, internet and health insurance), weighted equally. Areas are compared with the rest of South Carolina. Survey estimates for small areas are approximate."`;
  levels `0 "Any"/"Any"`, `4 "Avoid the highest 30%"/"Not top 30%"`, `6 "Lower half"/"Lower half"`, `8 "Lowest 30%"/"Lowest 30%"`, `10 "Lowest 10%"/"Lowest 10%"`; `ends: ["Anywhere", "Only the lowest-hardship areas"]`.
- `zones.nations: { sc: { name: "South Carolina", zones: 3371 } }`; `decileNote: "Ranked among South Carolina census block groups: 1 is the tenth with the most economic hardship, 10 the least."`

## Review Focus

1. A GB share link opened by someone whose remembered region is South Carolina loads GB (Task 5).
2. A block group with no score (37 of them) is neither shaded nor filtered out as "worst": it is absent from the zones layer and the engine treats absence as it does for GB zones without an indicator (Task 2; check what the engine does and document it).
3. Typing `29401` finds the ZIP; typing `294` or `2940` does not throw and shows place matches only (Task 4).
4. A commute target just over the state line (Charlotte, NC) works for travel time; the index filter there has no data and says so (Tasks 3 and 5).
5. An old cached manifest without `locale`, `words` or `featured` renders GB exactly as before (Task 4).

---

### Task 1: Manifest schema, engine types, GB values

**Files:** `pipeline/hah/manifest.schema.json`, `pipeline/hah/manifest.py`, `pipeline/hah/zones/build.py` (`zones_meta` gains `featured` and `words` for GB, matching today's `DECILE_LEVELS`, the `"Deprivation"` chip name and `FEATURED_INDICATORS`), `engine/src/manifest.ts`, `pipeline/tests/`, fixtures.

- [ ] `build_manifest(..., locale="en-GB", postcode="uk", listings=None)` writes the new fields; schema allows them and any string in `portals`.
- [ ] Tests: schema accepts a manifest with and without each new field; GB `zones_meta` output carries `featured: true` on exactly overall, crime, education, and GB words equal to today's constants.
- [ ] Regenerate the engine fixture and e2e region; `npm test`, `cd pipeline && uv run pytest` pass. Commit.

### Task 2: The index (`pipeline/hah/zones/acs.py`)

**Files:** Create `pipeline/hah/zones/acs.py`, `pipeline/tests/test_acs_index.py`, a small fixture of ACS rows; modify `pipeline/hah/zones/canonical.py` (allow nation codes beyond the three GB ones: make `Nation = str` and keep the GB tables).

Port the prototype exactly (variables, tables, missing-data rules, tract then state-median imputation, z-scores clipped to ±3, equal-weight mean, deciles `10 − floor(10·i/n)` with GEOID tie-break, 10 = least hardship). Sources: the ACS 5-year table-based summary files for 2024 (`https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-<table>.dat`), cached through `sources.fetch`, filtered to the state by `GEO_ID` prefix (`1500000US45`, `1400000US45`). Boundaries: `https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_45_bg_500k.zip`, field `GEOID`.

**Interfaces — Produces:** `acs_index(state_fips: str) -> dict[str, ZoneData]` (code = 12-digit GEOID, `nation="sc"`-style code passed in, `deciles={"overall": d}`); `iter_block_groups(state_fips) -> Iterator[dict]` (GeoJSON features with `GEOID`).

- [ ] Tests on the fixture: decile rule and tie-break; a block group with population under 100 gets no score; missing median income is imputed from its tract; a zero denominator is missing, not zero; more than 2 missing inputs gives no score.
- [ ] A `network`-marked test: South Carolina yields 3,371 scored block groups and the deciles equal `sc_bg_deprivation.csv` for at least 99% of them (the prototype's output; copy that CSV into `pipeline/tests/fixtures/` gzipped if under 100 KB, else compare counts and ten named GEOIDs from the research doc).
- [ ] Commit.

### Task 3: The `us_sc` adapter and a full build

**Files:** Create `pipeline/hah/regions/us_sc.py`; modify `pipeline/hah/roads/profiles.py` and `roads/build.py` (a `profile: str = "gb"` parameter; `"us"` swaps the default drive speeds and skips UK national-limit parsing), `pipeline/hah/geocode.py` (`build_zip_codes`), tests for each.

- [ ] **OSM extent:** download the South Carolina, North Carolina and Georgia Geofabrik extracts, `osmium merge` and `osmium extract --bbox` to the region bbox, cached as `us/us-sc-buffered.osm.pbf`. Roads, places and walkability all read this file.
- [ ] **US drive defaults (km/h):** motorway 105, trunk 90, primary 72, secondary 64, tertiary 56, unclassified 48, road 40, residential 40, living_street 16, service 16; links: motorway 64, trunk 56, primary 48, secondary 40, tertiary 32. A `maxspeed` that parses to 0 or less is ignored (this is the divide-by-zero seen in the research build; add the test `test_zero_maxspeed_ignored`). No tuning file for `us-sc`: engine defaults, and `docs/ACCURACY.md` says US driving is unmeasured.
- [ ] **Zones:** `acs_index("45")` joined to block groups, written with the existing `write_pmtiles`; `zones-meta.json` as in "Manifest additions".
- [ ] **Geocode:** `build_zip_codes(gazetteer_zip, out_dir, bbox)` writes `geocode/pc/<first 3 digits>.json` as `{ "29401": [lon, lat], ... }` for ZCTAs whose point is inside the region bbox, from `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip` (pipe-delimited: `GEOID`, `INTPTLAT`, `INTPTLONG`). Places, context and `near/` as GB.
- [ ] **Basemap** at maxzoom 13. **Walkability** with the region bbox.
- [ ] **Attribution:** OpenStreetMap; Protomaps; "U.S. Census Bureau, 2020–2024 American Community Survey 5-Year Estimates and 2024 Cartographic Boundary Files. Index calculated by homearea.info; not endorsed by the Census Bureau."; the walkability line as GB.
- [ ] Run `uv run hah build us-sc`; record sizes and timings in `docs/DATA.md`. Spot-check: walkability in downtown Charleston, Columbia and Greenville is over 70 somewhere and near 0 in rural Allendale County; Kiawah Island is decile 10 and Allendale decile 1.
- [ ] Commit (code only; `pipeline/out` is git-ignored).

### Task 4: App reads wording and geocoding from the manifest

**Files:** `app/src/criteria.ts` (+ test), `app/src/words.ts`, `app/src/geocode.ts` (+ test), `app/src/examples.ts`, components that print "neighbourhood", "cycle" or "postcode".

- [ ] `buildCriteria` takes `featured`, `label`, `words.levels`, `words.ends`, `words.help` from the indicator, falling back to today's constants; `chipText` uses `words.chip`. Remove `FEATURED_INDICATORS` as a decision point (keep it only as the fallback).
- [ ] A tiny locale layer in `words.ts`: `t(locale)` returning the phrases that differ. en-US: "neighborhood", "by bike", "bike" where GB says "cycle" as a noun, "ZIP code". Everything else is shared. Walkability's top level stays "Walker’s paradise".
- [ ] `Geocoder` takes the manifest's `geocode.postcode`. `us-zip`: `^\d{5}$` looks up `geocode/pc/<first3>.json`; label is the ZIP, detail "ZIP code".
- [ ] `areaChip` fix: a metric region says km (the research doc's noted bug); stored radius stays miles.
- [ ] Tests: criteria from a US-style manifest; criteria from a manifest without the new fields equal today's; ZIP lookup; short digit strings don't throw.
- [ ] Commit.

### Task 5: Region choice

**Files:** `app/src/data/region.ts`, `app/src/state/store.ts`, `app/src/state/url.ts` (+ tests), `app/src/components/StepFlow.tsx` and a new `RegionStep.tsx`, `app/src/config.ts`, `app/public/_redirects`, e2e.

Rules, in order:
1. A share link with a region id (`g` in the link object) wins. A link without one means `gb`.
2. A path wins next: `/us/sc` → `us-sc`, `/gb` → `gb` (table in `config.ts`: id → path). `app/public/_redirects` serves the app for those paths.
3. Then the remembered choice (`localStorage`).
4. Otherwise, on a first visit with more than one region published, the step flow starts with **"Where are you looking?"**: one option row per region from `regions.json` (name, and a small line such as "England, Scotland and Wales" / "United States"), pre-highlighted by a guess (time zone starting `America/` → a US region; else `gb`). Choosing a row advances, like step 1. The step count becomes "Step 1 of 4" only when this step is shown.
5. The current region is shown in the top bar's info sheet with a "Change" action that returns to the question; changing region clears the current search (with the existing undo notice).
- Choosing or loading a region updates the path with `history.replaceState` (no reload). Saved searches are tagged with their region and listed for the current region only.
- `encodeSearch` writes `g` only when the region is not `gb`, so GB links are byte-identical to today's.
- [ ] Tests: the five rules; GB link bytes unchanged; saved-search tagging and migration of untagged ones to `gb`.
- [ ] e2e: with two regions in the e2e data root, a first visit shows the question, choosing South Carolina lands on step 1 with the path `/us/sc`; a GB share link still opens GB.
- [ ] Update `DESIGN.md` (the region step; wording rule now "plain English in the region's own spelling") and `PRODUCT.md` (coverage). Commit.

### Task 6: Example, publish, verify

- [ ] `examples.ts`: a `us-sc` example ("Within a 20 minute bike ride of the College of Charleston, very walkable"), with its image captured from the app as `assets/README.md` describes.
- [ ] `uv run hah publish us-sc`; confirm `regions.json` lists both regions and `gb` is still first.
- [ ] Bump the app's minor version; `/shipit`. In production: first visit shows the question; `/us/sc` loads South Carolina; a walkability-plus-hardship search around Charleston returns named areas; ZIP `29401` is found; a GB link from before still works; no third-party requests.
- [ ] Update `docs/roadmap/05-new-regions.md` and `docs/roadmap/README.md` status, `docs/ADDING-A-REGION.md` (what a second US state needs: mostly config), `docs/DATA.md`.
