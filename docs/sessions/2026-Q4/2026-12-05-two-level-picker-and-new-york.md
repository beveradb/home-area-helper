# The two-level region picker, New York and California — 2026-12-05

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 6ee84e5 (PRs #55, #56, #59, #60, #64)   **Status:** shipped as app 2.13.0 → 2.16.0, data `us-ny/2026-12-05` and `us-ca/2026-12-05`, listings 0.3.2

## Summary
Andrew asked for a recap and then the handoff `docs/handoff/2026-12-05-california-new-york-handoff.md`.
The two-level picker shipped first (2.13.0); he then asked for the list to follow the map's levels
too (2.14.0). New York shipped as the fourth US state (2.15.0), and its named searches found three
search faults that applied to every region. California is researched but not built: it has no
statewide address-point file, and one county's terms need his decision.

## Andrew's decisions (2026-12-05)
- **The list follows the map:** "let's make it match the map, just countries initially, then just
  states/regions after clicking the country. otherwise after clicking the USA on the map you still
  see GB in the list, it feels weird". I had kept the list one level (one tap to any region).
- **Still open:** whether San Diego's address points (SanGIS: "discourages, but does not prohibit,
  the re-distribution") go into California's index.

## What changed
- **PR #55 (2.13.0), the two-level map:** countries first (the USA as the 48 states in one shape,
  Alaska as land; Great Britain chosen directly), then the USA's states, eased in (0.45 s, at once
  with reduced motion), "All countries" to go back; changing from a state opens at its country.
  `make_overview_map.py` writes `countries` (the shape and the states' view); `COUNTRIES` in
  `config.ts`. Review: a published Alaska couldn't have been pressed (fixed).
- **PR #56 (2.14.0), the list follows:** `regionLevel` in the store, shared by the map and the list;
  a United States row with a US flag and "Maps of 3 states"; "Where in the United States?" with a
  quiet "All countries"; focus follows the keyboard (a pointer's press puts it on the heading);
  Escape goes back, or keeps the region when changing. Phones get the same two levels.
- **PR #59 (2.15.0), New York:** `regions/us_ny.py` (ring from `make_area.py 36` less a spike over
  Montreal; seven extracts; z13 basemap 405 MB); NYS SAM address points (CC0, 6.58M, NYC included)
  read as NENA through `aliases` and a `where` filter; Queens's "53-07"; a text fallback for GDAL's
  segfaulting JSON summary; corpus 880 cases at 92%, floors; 28 named searches; a Mount Sinai
  nurse's journey; flag, example (NYU), outline, listings (Redfin `new-york`, one probe).
  - **Search, every region:** a state-named town after an address is kept where a place has that
    name ("350 5th Ave, New York, NY" was Brooklyn); a named thing must hold every word typed with
    it to be exact (the Empire Building came before the Empire State Building, through "New York
    State"); the home state's name isn't an area word; context prefers a town on the same side of
    the state line (Manhattan was "near Guttenberg": pipeline, so at each region's next build).
  - `make_home_outline.py` joins island pieces (Fishers Island); `hah validate`'s shard limit
    3 → 4.5 MB (New York's "main", 1.12 MB gzipped).
  - Review: "123 Main St, South Carolina" lost its in-town ranking (fixed, with a test).
- **PR #60:** the Durham live journey assumed North Carolina was the first state; New York sorts
  before it. The 2.15.0 post-deploy live checks failed on that alone (an ntfy alert); fixed, then passed.

## California (later the same day)
- **Andrew's decision:** "everything we can reasonably access data for [should] be included
  regardless of license … this is a public good, non commercial project". He signed up to
  OpenAddresses (and donated); the API key is `OPENADDRESSES_API_KEY` in the git-ignored `.env`.
  Recorded in `DATA-SOURCES.md` (the playbook) and `ADDING-A-REGION.md`.
- **PR #64 (2.16.0):** `scripts/make_openaddresses_csv.py` merges OpenAddresses' 112 California
  sources into one CSV (15.0M points, county-tagged) read as `nena-csv`; Solano and Shasta held
  out; corpus 90% (reference 99%); the ring redrawn along the Mexican border (make_area's reached
  Tijuana and Mexicali); "Orange County" is the county (the named-things rule now applies to places,
  with words after a comma passed through); listings 0.3.2 deployed with `listings/deploy.sh`,
  contract check 20/20; post-deploy live checks passed.
- The largest California address shard is 2.3 MB: the shard-format change wasn't needed.

## The listings outage (my mistake)
At 07:17 UTC I deployed the listings service for New York from a worktree cut before the home
filters merged (PR #57). The 2.15.0 app's `filters.more` got 400s, and "Show homes" failed for
everyone until the home-filters session redeployed at 16:58 UTC and added `listings/deploy.sh`
(refuses code behind origin/main) and a contract check. My post-deploy check had been `/healthz`
only. Deploy listings only with `deploy.sh`, from code merged with main.

## Numbers
| | |
|---|---|
| New York build | 17 min, 9.0 GB peak; 29,109 files, 1,277 MB raw; upload 8 min |
| New York search | 92% first right (Broome 95%, rural Schoharie 87%); statewide reference 97% |
| Other regions with the new search code | GB 87%, SC 90%, NC 84%, TX 72% (unchanged) |
| Tests at ship | engine 51, app 419, e2e 44, pipeline and listings pass; 14 live journeys pass |
| California build | roads 6 min, walkability 7, geocode 13; 9.0 GB peak; 43,881 files, 1,646 MB raw; upload 12 min |
| California search | 90% first right (held-out Solano and Shasta); statewide reference 99% |

## Decisions I made (check these)
- The two-level map's USA is the 48 contiguous states; Alaska and Hawaii are land unless published.
- New York's held-out counties: Broome and Schoharie (the research agent's suggestion).
- Raised the shard limit rather than change the shard format now; the format change is in the handoff.
- California's plan: NAD plus LA County and San Francisco; Orange, Santa Clara and Alameda left out
  (no licence stated); Solano and Shasta held out.

## Learnings / gotchas
- **New York's OSM addresses are already rich** (59k addressed objects near Binghamton against
  SAM's 29k points): the held-out key measures OSM more than SAM there.
- A state named like its biggest city breaks rules that read the state's name as a state.
- Live journeys must not assume which state is first: the list is by name, and grows.
- Starting a geocode conversion while a build might reach the same step races on one temp file;
  and `cmd; echo exit $?` after a pipeline reports the echo's status, not the build's.
- Both session worktrees disappeared after their PRs merged (and the New York build in
  `pipeline/out` with them; the data is in R2 and the sources are cached). Not removed by this
  session; possibly another session's worktree tidy. Move a build out of a worktree before merging.

## Open threads & next steps
- **The Netherlands** next (handoff): the first metric, non-English country; ask which
  neighbourhood measure.
- New York's local build was lost with its worktree: rebuild it (17 min) before the next NY change.
- Rebuild GB, SC, NC and TX for the same-side context and the largest-ring point.
- Then the Netherlands (first metric, non-English country).

## Related docs
- `docs/DATA.md` "New York", `docs/ACCURACY.md` (2026-12-05), `docs/DATA-SOURCES.md` (NYS SAM;
  California address points), `DESIGN.md` (the region question), the handoff
- Previous: `docs/sessions/2026-Q4/2026-12-04-texas-and-first-visit-map.md`
