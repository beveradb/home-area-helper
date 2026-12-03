# Search quality: counties and states, more kinds of place, typos, more shapes — 2026-12-03

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ ffe30ff (PR #43, squash of `feat/sess-20261202-1838-search-quality`)   **Status:** shipped as app 2.7.0 (data `gb/2026-12-03`, `us-sc/2026-12-03`)

## Summary
Worked through `docs/handoff/2026-12-03-search-quality-handoff.md`, judged throughout by the scored
corpus and the 2026-12-02 adversarial backlog for both regions. First result right:

| | Before | After (live, verified) |
|---|---|---|
| GB corpus | 82% | 86% |
| SC corpus | 83% | 85% |
| GB adversarial backlog (209) | 16% | 63% |
| SC adversarial backlog (100) | 16% | 63% |

No corpus kind fell. GB "Place, County": towns 87→93%, villages 70→90%, hamlets 45→68%, suburbs
53→75%. Floors raised in `app/corpus/search/thresholds.json`. Details in `docs/ACCURACY.md`.

## What changed
- **Admin areas** (`pipeline/hah/admin.py`, `geocode/admin.json`, manifest `geocode.admin`): every
  gazetteer, find and street row carries its county/district/state (GB OSM admin_level 8, 6, 5;
  US 6, 4) as an index into a small table (`names`, `show`, `also`, `away`). Found during the
  normal OSM pass (pyosmium areas, shapely STRtree, boundaries simplified 0.0003°). Counties are
  also gazetteer rows (kind `county`) unless a city/town of that name is within ~30 km.
  Places outside a US region's home state are `away`: their rank counts a tenth.
- **Row shapes**: names/find rows `[name, kind, lon, lat, rank, ctx, alt|"", admin]`; street rows
  `[street, ctx, nums, ranges|[], admin]`. Old app on new data and new app on old data both work
  (checked: main's app scored the same on the new builds).
- **New things indexed**: `place=locality/isolated_dwelling/island`; tram/metro/subway stops and
  halts as stations; `landuse=residential` (estates, US subdivisions), `building=apartments`,
  military, industrial/factories, retail/business parks, motorway services; motorway junctions
  ("M62 J26", one per junction, carriageways merged; prefilter now also keeps
  `n/highway=motorway_junction w/highway=motorway`, cache `*.find2.osm.pbf`); other names
  `name:cy`, `name:gd`, `old_name`, `loc_name`, `iata`; +3,000 rank for wikidata/wikipedia;
  parent postcode districts (`pc/W1.json` = one entry at the middle); manifest `geocode.state`.
- **App search** (`app/src/geocode.ts`): town parts match counties/districts; each comma part is
  scored as a town (own town 3, nearby place 2, county alone 1 (+2 if the place is also near),
  any part unmatched → 0); a typed ZIP that is the street's own adds 2; leftover street words
  must be in the street's own town and add nothing. Kind words (`KIND_WORDS`, more
  `KIND_HINTS`: stn, tube, metro, uni…), AFB/MCAS/Ft/Mt/Pt; typo correction for streets and named
  things (`corrected()`, `nearbyKeys()`: sibling shards, rare real words yield to 20× commoner
  ones, at most 3 words, commas kept); postcode sectors, "M14 Manchester", "SW1A OAA",
  "sw1a-1aa"; "SC 29201", "zip 29201"; "nr"/"near" as a comma; state names from the manifest
  (`tailsFor`), with an SC fallback for old data; at most 8 shards per lookup.
- **`coords.ts`**: OS grid refs and eastings/northings (OSGB36→WGS84 Helmert, ~5 m; not in US
  regions); Zillow/Redfin/Realtor.com links read as their address (units dropped); Waze, HERE,
  Google directions, OSM directions links; decimal commas, brackets, labelled lat/lng; a forgotten
  minus on US longitudes (`bare`, chosen when the flip lands in the region's box).
- Tests: `app/src/geocode.admin.test.ts`, more in `coords.test.ts`, `pipeline/tests/test_admin.py`,
  new named cases in `search.data.test.ts`. `HAH_CORPUS_DIR` scores the backlog with the corpus
  runner (misses to `app/corpus/search/results/backlog/`).
- Docs: DATA.md (formats), ARCHITECTURE.md, ACCURACY.md, TESTING.md, PIPELINE.md.
- Published `us-sc/2026-12-03` then `gb/2026-12-03` from the worktree's builds, then merged #43;
  deploy succeeded; prod serves `index-2.7.0-*.js`; live corpus GB 86% / SC 85%, named 36/36;
  post-deploy live checks (personas + corpus) passed. The builds were copied into the main
  clone's `pipeline/out` (replacing the superseded 2026-12-02 builds) before the worktree went.

## Decisions & rationale
- Admin areas from OSM in the same pass rather than Census/OS boundary files: no new sources,
  works for both regions. Neighbour states' boundaries are cut by the extract, so out-of-state
  rows often have only a county (or nothing), and are marked `away` either way.
- County matches score below the street's own town: Keighley is in Bradford district, but
  "Bradford" means the town.
- Data published before the merge: the old app reads the new data unchanged, and the raised
  floors need both live.
- Review was a local subagent (the CodeRabbit CLI here is on the work account); its 7 findings
  were fixed. PR opened without `@coderabbitai ignore`.
- **Not done, needs Andrew:** using the SC NG911 address points in the index (handoff data item 6).

## Learnings / gotchas
- The fixture e2e reuses whatever listens on ports 8799 (data) and 8797: a `hah serve --port 8799`
  made 20 e2e tests fail strangely. Serve elsewhere (noted in TESTING.md).
- The corpus/backlog gain came mostly from data context, but every ranking change traded kinds:
  summing per-part town scores let a leftover street word ("Laurel", "Green") that happens to
  name a nearby place outrank the right street. Run both regions' corpus after each change.
- Gazetteer shards are keyed by a word's first two letters ("wh" for Whitchurch): easy to get
  wrong in fixtures. Real addr keys split deeper (`col` → `coll` → `colle`): fixtures must too.
- "OSGB36" reference coordinates (the OS worked example) differ from WGS84 by ~100 m: test the
  conversion against a known WGS84 point.
- GB geocode build: 9.5 min, ~3.6 GB RSS; SC 3 min. SC publish ~25 min here, GB ~35 min (incl. pruning).

## Open threads & next steps
- Still failing (backlog misses in `app/corpus/search/results/backlog/` after a run): landmarks
  OSM names differently (Big Ben = Elizabeth Tower), nicknames (Jimmys, QEUH, Old Joe), business
  parks and malls, ~half of SC apartment complexes (not in OSM), "SC State University" (state
  abbreviation inside a name), interstates by number ("I-26"), hamlets OSM lacks.
- SC NG911 address points in the index: ask Andrew; would need a held-out answer key.
- From the handoff, not done: cancelling superseded searches' fetches; keyboard and screen-reader
  passes; listings-service abuse tests on a test instance.
- Before a second US state: `KIND`/junction labels are generic now, but check `GENERIC_STREET`'s
  "us sc" words and the admin `home` for the new state.

## Related docs
- `docs/handoff/2026-12-03-search-quality-handoff.md` (the brief), `docs/ACCURACY.md`, `docs/TESTING.md`, `docs/DATA.md`
- Previous: `docs/sessions/2026-Q4/2026-12-02-real-world-testing.md`
