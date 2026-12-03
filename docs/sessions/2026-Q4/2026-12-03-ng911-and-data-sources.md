# SC 911 address points in the index; data sources catalogue — 2026-12-03

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ ec04c79 (PR #44 d7a1947, PR #45 ec04c79)   **Status:** shipped as app 2.8.1, data `us-sc/2026-12-03b`

## Summary
Worked through `docs/handoff/2026-12-03-ng911-and-data-sources-handoff.md`.

**Job 1, 911 address points:** shipped. South Carolina's NG911 address points (3,012,427 after
cleaning) now sit in the street index beside OSM's addresses and the Census ranges. Sumter
(urban) and Williamsburg (rural) are held out of the index, and the SC corpus's 600 addresses are
re-drawn from them alone. The old statewide cases are kept in
`app/corpus/search/reference/us-sc.jsonl`.

| | Before | After |
|---|---|---|
| Held-out key, right first | 90% | 90% (no harm) |
| Old statewide cases, right first (upper bound: the answers are in the index) | 85% | 98% |
| First answer on the house / approximate / empty (of 600) | 63 / 433 / 10 | 558 / 31 / 4 |
| Within 50 m | 196 | 538 |
| SC adversarial backlog | 63% | 65% |
| Cold search download, gzip median / p90 / max | 79 / 240 / 1,046 kB | 85 / 268 / 776 kB |
| Largest addr file | 2.4 MB | 1.74 MB |

**Job 2, `docs/DATA-SOURCES.md`:** a catalogue of every source (used, answer key, rejected,
researched, retired), with a summary table and a playbook for new regions. It is linked from
CLAUDE.md (with an upkeep rule), README, DATA.md and ADDING-A-REGION.md. A reviewer agent given
only it and ADDING-A-REGION.md drafted North Carolina and Netherlands source plans, and the gaps
it found were filled.

## What changed
- `pipeline/hah/address_points.py`: `AddressPoints` (a source, schema `nena` or `openaddresses`,
  `hold_out`, `city_fields`). The NENA geodatabase is converted once with ogr2ogr into a CSV in
  the cache, named by a hash of its columns.
- `find.group_streets(points=...)`: points are processed first, so their numbers win, while OSM's
  spelling wins the name and either beats the Census abbreviations. `write_sharded(cap=WORD_CAP)`:
  a street word whose rows weigh over 2 MB keeps only the streets filed under no lighter word
  (stop words don't count as lighter).
- `regions/us_sc.py`: `ADDRESS_POINTS`; `HAH_NO_ADDRESS_POINTS=1` builds without them; a new
  attribution line.
- `make_search_corpus.py us-sc` draws from the held-out counties; floors raised in
  `thresholds.json`.
- App 2.8.1 (`geocode.ts`, `numberRank`): a mapped number ranks before an estimated one, before
  none. The post-publish live checks caught "1620 College St" (no town) going to Newberry's
  estimated 1620: the old tie-break was the number of points on a street.
- GB attribution gains Code-Point's Royal Mail line. It takes effect at the next GB build, and
  GB data was not rebuilt.

## Decisions & rationale
- **The handoff's held-out design can't show the gain.** Held-out counties get no points, so they
  show only that nothing got worse, and they stay the honest nightly key. The gain is measured on
  the old statewide cases and reported as an upper bound. The change it rests on (on the house,
  not estimated along the block) is real.
- **Sumter and Williamsburg, not Richland:** holding out Columbia would cost the most-searched
  county the points for good.
- **Units dropped:** one point per number per street. **SC's `City` before NENA's `Post_Comm`**
  (98% vs 33% filled).
- **Shipped without asking**, per Andrew's decision in the handoff: accuracy rose clearly, and the
  cost is ~6 kB per search at the median.
- The review was a local agent. CodeRabbit doesn't review this repo (#43 and #44 got no bot
  review), so the PRs were opened without the ignore line.

## Learnings / gotchas
- A control build (`HAH_NO_ADDRESS_POINTS=1`) gave a byte-identical `addr/` to the live build, so
  the code alone moved nothing. The live 2026-12-03 `find/` predated main's junction-label fix
  ("NC 87 J100" → "NC 87 Exit 100"); the new data carries it.
- Hard-linked copies of a build (`cp -al`) are cheap for trials, but `write_text` onto a hard link
  edits both copies. Break the links on files a step rewrites (`manifest.json`).
- The `build_geocode` test called the real reader: it passed locally (cache present) and failed
  in CI. Stub every source in region tests.
- Peak memory for the SC geocode step is now 4.2 GB (was 2.9 GB), and it takes 4 min.

## Open threads & next steps
- **Decided:** HM Land Registry Price Paid terms allow the address fields for personal or
  non-commercial use, or for property-price services. The GB corpus commits 300 of them to the
  public repo, and Andrew decided to keep them there (2026-12-03, recorded in DATA-SOURCES.md).
- Doc contradictions the catalogue found, still open: roadmap 05's GB basemap size, the
  two-versus-three versions kept, `COUNTRY_PART` in ADDING-A-REGION §4, the listings design spec's
  HomeHarvest route.
- Next US state: AddressNC (no bulk download found) would also cover SC's strip around Charlotte;
  Georgia has no statewide points. See DATA-SOURCES.md's to-verify table.
- The OpenAddresses schema reader is unit-tested only; no region uses it yet.

## Related docs
- `docs/DATA-SOURCES.md`, `docs/ACCURACY.md` (2026-12-03 section), `app/corpus/search/README.md`
- Previous: `docs/sessions/2026-Q4/2026-12-03-search-quality.md`
