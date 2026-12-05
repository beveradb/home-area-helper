# Home filters Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Offer every home filter our sources support (US: Redfin, rent and buy; GB: Rightmove links), from one shared catalogue, with honest, fast feedback.

**Architecture:** A JSON catalogue (`listings/hah_listings/filters.json`) lists each filter: kind, section, channels, default, the listing *tag* or *field* it checks locally (and whether that check is complete), and per source the upstream parameter (Redfin) or URL parameter (Rightmove). The service tags every listing, sends upstream what it can, answers narrower questions from uncapped cached cells, stamps `ok:<id>` on homes from a fetch that applied an upstream-only filter, and reports `without` counts and `unchecked` filters. The app builds the filter panel from the catalogue, filters loaded homes instantly with the same rules, and explains what's happening.

**Tech Stack:** Python 3.12 / FastAPI / pydantic (listings), TypeScript / React / zustand / Vitest / Playwright (app, engine).

**Spec:** `docs/superpowers/specs/2026-12-05-home-filters-design.md`; research in `docs/research/home-filters/`.

## Global Constraints

- The app fetches nothing before "Show homes"; CSP unchanged; e2e uses `app/e2e/stub-listings.mjs`, never live calls.
- Controls ≥ 44 px; indigo only on pressable things; nothing written on a card the listing didn't say.
- Unknown price/beds/size/year values are kept; a *must have* or *only* filter keeps only homes known to have it; a *hide* filter hides only homes known to be in it.
- US rent defaults: `student`, `incomeRestricted`, `senior` = `hide`, visibly and one press from shown. Room shares default `either`.
- `budget_redfin` stays 400; never retry a refusal; Redfin probes from hf2 are a handful, spaced ≥ 15 s, stop at the first refusal.
- Old share links keep their meaning: `propertyType` and `includeShared`/`includeRetirement` map onto the new filters.
- New response fields are optional: the old app works on the new service. The new app does NOT work on the old service (its `Filters` forbids `more`, and default hides send `more` on every lookup): deploy the service first, and never roll it back past this change while the app is live.

## Review Focus

- A share link with unknown filter ids, wrong value types or 1,000 keys: dropped one by one, never the whole link (fuzz test in Task 6).
- Redfin paused, cells served by Realtor.com: default hides keep their homes; upstream-only filters leave them out and `unchecked` names the filter (Task 3 test `test_fallback_unchecked`).
- A filter change while a lookup is running: the old lookup is aborted and the shown homes never mix answers (controller test in Task 5).
- A capped cached cell must not answer a narrower question locally (Task 3 test `test_capped_base_not_reused`).
- A listing whose text says "rooms for rent" in a whole-house remarks ("3 bedrooms for rent"): the room-share check must not fire (Task 2 test `test_room_share_phrases`).

---

### Task 1: The catalogue and its validation (service)

**Files:**
- Create: `listings/hah_listings/filters.json`, `listings/hah_listings/catalogue.py`
- Modify: `listings/hah_listings/models.py` (Filters gains `more`), `listings/hah_listings/geo.py` (`filters_key`)
- Test: `listings/tests/test_catalogue.py`

**Interfaces:**
- Produces: `Catalogue` loaded once: `CATALOGUE.get(id) -> Entry | None`; `Entry` fields `id, kind ("flag"|"category"|"types"|"min"|"max"|"date"|"text"), channels, section, label, default, tag, field, complete: bool, redfin: dict[channel, template] , rightmove: dict[channel, template]`.
- `Filters.more: dict[str, bool | str | float] | None` (ids → value; `category` values `"only"|"hide"|"either"`, `types` a comma list, `min`/`max` numbers, `date` `YYYY-MM-DD`, `text` ≤ 100 chars).
- `validate_more(channel, more) -> dict` raises `ValueError` → 400 `bad_request` for unknown ids, wrong kind values, channel mismatch, > 40 keys.
- `upstream_ids(source, channel, more) -> list[str]`, `base_ids(...)` (upstream ids whose entry has no complete local check). `filters_key(channel, f, ids)` includes only the given `more` ids.

- [ ] Write tests: catalogue loads; every entry has a known kind/section; `validate_more("rent", {"nope": True})` raises; `{"dogs": "yes"}` raises; `{"student": "hide"}` passes; a `buy`-only id on rent raises; `filters_key` with `more={"student":"hide"}` and no upstream ids equals the key without it.
- [ ] Run `cd listings && uv run pytest tests/test_catalogue.py -q` → fails.
- [ ] Write `filters.json` with the rent, buy and GB entries of the spec §2 (Redfin rent parameters from `docs/research/home-filters/redfin.md`; buy from the bundle names: `min_year_built`, `max_year_built`, `min_parcel_size`, `min_stories`, `max_stories`, `gar=true`, `min_parking`, `hoa`, `time_on_market_range`, `pool=true`, `basement`, `ac`, `fireplace`, `wf`, `view`, `open_house`, `rd`, `excl_ar`, `excl_ss`, `ft`; values confirmed in Task 4), and `catalogue.py`.
- [ ] Tests pass; commit.

### Task 2: Tags and new fields from the adapters

**Files:**
- Modify: `listings/hah_listings/models.py` (`Listing.tags: list[str] | None`, `hoa`, `stories`, `garage`, `parking`, `availableFrom`), `adapters/redfin.py`, `adapters/realtor.py`, `adapters/rentcast.py`
- Create: `listings/hah_listings/tags.py` (`room_share(text) -> bool`, `whole_house(listing, url) -> bool`, `has_unit(address) -> bool`)
- Test: `listings/tests/test_tags.py`, extend `test_redfin.py`, `test_realtor.py`, `test_rentcast.py`

**Interfaces:**
- Tag vocabulary (also in `filters.json` `tag`): types `house, townhouse, condo, apartment, multiFamily, land, manufactured`; rent `student, incomeRestricted, senior, military, roomShare, wholeHouse, deal, tour, dogs, cats, parking, laundryInUnit, laundryOnSite, ac, dishwasher, pool`; buy `garage, pool, newConstruction, openHouse, priceReduced, basement, fireplace, waterfront, view`; Realtor tags mapped where its snake_case tag names match (`pets_allowed`→`dogs`+`cats`, `central_air`→`ac`, `garage_1_or_more`→`garage`, `swimming_pool`→`pool`, `basement`, `fireplace`, `waterfront`, `view`).
- Redfin rent URL gains `includeKeyFacts=true` and `isRentals=true`.

- [ ] Tests: the rent fixture's Radcliffe Manor gets `incomeRestricted` and `apartment`; a `/home/` house at "5501 Rose Hill Cir Apt C" is not `wholeHouse`; "1133 Denfield St" house is; `room_share` true for "This is a room for rent in a shared home", "THESE APARTMENTS RENT BY THE BED", "Private rooms available", false for "3 bedrooms for rent", "spacious living room"; sale fixture homes get `garage` when `skGarageSpaces > 0`.
- [ ] Fail, implement, pass, commit.

### Task 3: Service: upstream vs local, stamps, `without`, `unchecked`, `lookupsLeft`

**Files:**
- Modify: `listings/hah_listings/service.py` (`matches`, `lookup`, `_ask`, `_assemble`), `adapters/redfin.py` (`_filter_params` adds `more` templates for upstream ids), `models.py` (`SearchResponse.without: dict[str,int] | None`, `unchecked: list[str] | None`, `lookupsLeft: int | None`), `limits.py` (`remaining(session_id, ip) -> int`)
- Test: `listings/tests/test_service.py`

**Interfaces:**
- `matches(home, f) -> bool` and `fails(home, f) -> list[str]` (ids a home fails). Rules: complete local check → apply it; otherwise require tag `ok:<id>`.
- After a fetch from source S, every home gets `ok:<id>` for each id in `upstream_ids(S, …)`.
- Per cell: fresh cache under the full key → use; else fresh, uncapped cache under the base key → use; else fetch under the full key.
- `without[id]` = homes failing only that id (for active ids); `unchecked` = active ids with no complete local check where some used cell came from a source without that id's upstream mapping.

- [ ] Tests: `test_hide_student_local` (no upstream call when the base cell is cached uncapped); `test_capped_base_not_reused`; `test_dogs_goes_upstream` (URL has `dogs_allowed=true`; homes stamped); `test_fallback_unchecked`; `test_without_counts`; `test_lookups_left`.
- [ ] Fail, implement, pass, commit.

### Task 4: Confirm Redfin buy values (a few hf2 probes)

**Files:** Modify `listings/hah_listings/cli.py` (probe takes `--param k=v`, repeatable), `listings/README.md`, `docs/DATA-SOURCES.md`, `docs/research/home-filters/redfin.md`, `filters.json`.

- [ ] Add `--param`; test in `test_cli.py` that it reaches the URL.
- [ ] From hf2, in a throwaway container of the running image with the new code mounted, one sale cell in Austin, 15 s apart, stop at the first refusal: baseline; `gar=true`; `hoa=0`; `min_year_built=2010`; `time_on_market_range=7-`; `ft=pool`; `excl_ar=true`. Count changes and matching fields confirm each.
- [ ] Record results; drop any parameter that didn't narrow; commit.

### Task 5: App data layer

**Files:**
- Create: `app/src/homes/filters.ts` (catalogue import from `../../../listings/hah_listings/filters.json`, `entriesFor(source, channel)`, `effective(more, entries)` applying defaults, `passes(listing, more, entries)`, `activeCount`)
- Modify: `engine/src/portals.ts` (`PropertyPrefs.more?: Record<string, boolean|string|number>`), `app/src/homes/types.ts` (Listing `tags`, new fields; `ListingFilters.more`; response `without`, `unchecked`, `lookupsLeft`), `client.ts` (clean them), `controller.ts` (send `more`; on a filter change keep held homes, show those passing at once, replace on the first answer; carry `without`/`unchecked`/`lookupsLeft` in state), `app/src/config.ts` (`LISTINGS_SOURCE: Record<string,string>`: US regions `redfin`; GB `rightmove`)
- Test: `filters.test.ts`, `controller.test.ts`, `client.test.ts`

- [ ] Tests: defaults hide student for rent only; `passes` mirrors Task 3's rules on the same cases; controller shows the narrowed set before the lookup resolves and never mixes answers after an abort; client drops a non-array `tags`.
- [ ] Fail, implement, pass, commit.

### Task 6: Share links and old prefs

**Files:** `app/src/state/url.ts` (`sanitisePrefs` keeps `more` by catalogue id and kind; maps `propertyType` flats → `types: "condo,apartment"` (US) / `flat` (GB), houses → `house,townhouse`; `includeShared`/`includeRetirement` → GB categories), `app/src/state/url.test.ts` and the fuzz test.

- [ ] Tests: unknown ids dropped; a bad value drops only that key; 1,000 keys → at most 40 kept; old `houses` link → `types: "house,townhouse"`.
- [ ] Fail, implement, pass, commit.

### Task 7: The filter panel and status

**Files:**
- Create: `app/src/homes/FilterPanel.tsx` (basics + Type pills + "More filters · N on" with sections as disclosure rows; flags as checkboxes; categories as a three-way segmented control Only · Either · Hide; min/max as selects; date; text), CSS in the app stylesheet
- Modify: `ListingsSheet.tsx` (panel replaces `PropertyForm simple`; active-filter chips under the count on a phone), `components/HomesSheet.tsx` (GB modal uses the panel with source `rightmove`), `Status.tsx` (hidden line "12 student, income-restricted or 55+ homes hidden · Show"; zero results "Without *X* there would be N"; "Checking for more homes that allow dogs…"; `unchecked` line; lookups-left hint at ≤ 5), `format.ts` (card detail line gains the listing's own tags as words)
- Test: `components.test.tsx` / new `FilterPanel.test.tsx`, `Status.test.tsx`, `app/e2e/homes.spec.ts` with a stub fixture holding a student block, a duplex unit and a whole house; `mobile.spec.ts` 44 px

- [ ] Tests, fail, implement, pass, commit.

### Task 8: GB Rightmove links from the catalogue

**Files:** `engine/src/portals.ts` (`rightmoveUrl` reads `more` through the catalogue's `rightmove` templates; Zoopla/OnTheMarket keep today's mapping from the migrated categories), `engine/src/portals.test.ts`.

- [ ] Tests: `more={types:"detached,bungalow", furnished:true, shortLet:true, garden:true, student:"hide"}` → URL contains `propertyTypes=detached%2Cbungalow`, `furnishTypes=furnished`, `letType=shortTerm`, `mustHave=garden`, `dontShow=…student`; old defaults still give `dontShow=houseShare,sharedOwnership,retirement`.
- [ ] Fail, implement, pass, commit.

### Task 9: Docs, `/ux` review, ship

- [ ] DESIGN.md "Homes on the map" (panel, chips, three-way control, hidden line), DATA.md/ARCHITECTURE.md (catalogue), listings/README.md (API fields), DATA-SOURCES.md (what was learnt).
- [ ] `/ux` review of the panel on phone and desktop; fix findings.
- [ ] Deploy the listings service first (backward compatible), then `/shipit` the app; live check: Austin rent, whole house, students hidden.
