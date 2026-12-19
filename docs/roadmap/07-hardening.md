# Phase: hardening and housekeeping

Small follow-ups found in code review and operations on 2026-11-28. None block anything.

**Status, checked 2026-12-13:** each item is marked **Open**, **Partly done** or **Done**. "Open"
means nothing in the code or history says it was done; check before starting.

## Engine and app
- **Open. Keyhole slits can cross other holes** (`engine/src/portals.ts` `keyhole`). The fill is still
  right, but a portal that validates polygons might reject the link. Reject slits that cross
  existing edges; try the next-nearest vertex pair.
- **Open. Holes can poke outside the outer ring** after separate simplification at large tolerances
  (`fitPolygon`). Simplify the keyholed ring as one, or clip.
- **Open. Pruned data in old tabs** shows a quietly smaller area instead of an error: a missing tile
  counts as sea. A per-mode tile index (list of existing tiles) in the manifest would let 404s be
  treated as errors.
- **Open. Geocoder shards are keyed by name words only,** so a query starting with a context word
  ("Cambridge Addenbrooke's") misses. Also index the context's words, or search two shards.
- **Partly done. Superseded searches keep running in the worker** (there's no cancellation). The
  store now ignores a superseded result (`runSeq` in `state/store.ts`), but the worker still
  finishes it. Add an abort flag checked between targets and modes.
- **Open. A long train search is slow on a phone.** King's Cross within 60 minutes by train took 13.0 s on
  a simulated Pixel 7 (4x CPU slowdown, 9 Mbit/s), first search, on 2026-12-17. It was the same before and
  after the journey-time change (2.65.0); São Paulo went from 13.8 to 14.1 s. Getting to the station by
  bike took 28 s and by car 26 s, mostly for the extra 13 to 16 MB of roads around every station. Those
  two were measured before 2.66.0's exact route search, and from 2.68.0 the ride comes on top of the
  limit, so the areas and the roads fetched are two to three times bigger (`docs/ACCURACY.md`): a
  drive to the station with Grand Central took 10.6 s on a Mac. Measure again first. Not tried on a real phone.
- **Open. "Merge nearby parts" setting** from spec §6.4 isn't implemented (the UI suggests widening the
  search instead).
- **Done 2026-12-13 (app 2.63.0). Bundle size:** the map (MapLibre, the basemap style, pmtiles) is its own
  chunk, loaded as the app starts (`React.lazy` in `App.tsx`); the main chunk went from about 1.8 MB
  (400 KB gzipped) to 614 KB (200 KB gzipped). Numbers in `docs/ANALYTICS.md`, "Sitemap and region pages".

## Pipeline and operations
- **In progress (lane A, 2026-12-13). Automate the monthly data refresh.** Builds already run in the
  cloud (`hah cloud`); the refresh itself is still started by hand.
  `docs/handoff/2026-12-13-data-refresh-automation-handoff.md`.
- **Done. `publish` read-modify-write of `regions.json`** reads the index from R2 with its ETag
  (`read_index_etag` in `pipeline/hah/publish.py`).
- **Open. `validate()` reads through the CDN,** so after a `--force` republish it may see stale content.
  Read from R2 instead.
- **Waiting on Scotland. SIMD 2026** (Scotland, new 2022 data zones) is due "late 2026". When it lands, update
  `regions/gb.py` and the canonical mapping.
- **Done 2026-11-29 (backup in Dropbox). Old legacy data on hf1** (`/home/andrew/home.beveradb.com/home-area-helper`, `hah-data/`,
  ~5 GB): delete it when Andrew is happy (a copy is on the Mac).
- **In progress (lane B, 2026-12-13). Analytics:** Andrew agreed to cookieless aggregate events.
  `docs/handoff/2026-12-13-analytics-feedback-handoff.md`.
