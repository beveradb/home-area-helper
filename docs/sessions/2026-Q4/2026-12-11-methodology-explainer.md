# "How the scores are made", the wording it uncovered, and Singapore's upgrade — 2026-12-11

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #139 explainer, #141 manifest wording, #143 Singapore upgrade)   **Status:** done: app 2.51.1 live; 12 regions republished; live checks green

## Summary
After the five countries shipped (see `2026-12-11-last-five-countries.md`), Andrew asked:
1. registered LTA DataMall and OneMap (keys in the repo `.envrc`: `SINGAPORE_DATAMALL_KEY`,
   `SINGAPORE_ONEMAP_TOKEN`, then `SINGAPORE_ONEMAP_EMAIL`/`_PASSWORD`);
2. to explain "one region, ranked within each state" and to make it transparent to users ("transparency
   for users is best as long as we make it easy to understand");
3. to explain "our own index", and to add a thorough, accurate, easy explainer for curious users, for
   every region.
All three shipped. The fact-check behind (3) found wrong live wording in a dozen regions; that was fixed
and republished. Singapore's upgrade shipped part-way (see the DataMall key below).

## What changed
- **#139 "How the scores are made" (app 2.51.0):** a modal sheet per region (`MethodSheet.tsx`),
  opened from How this works and from "How is this score made?" where the neighbourhood score is chosen;
  closing returns there (`{kind:"method", back}`). Sections: the score (official or our own and why,
  ingredients, how combined, left out, what an area is, whom it's compared with, years, checks, limits,
  sources), the 1–10 scale, walkability, travel times, finding places. Content in
  `app/src/methodology/regions/<id>.ts` (30 files; the 51 US regions share `us.ts`, a function of the
  state's name), typed by `app/src/methodology/types.ts`, loaded lazily. A test fails when a live region
  has no file (`ADDING-A-REGION.md`). Written by three agents from each region's pipeline modules, then
  fact-checked by three other agents against code, live manifests and publishers' pages.
- **Ranking line** (`app/src/methodology/ranking.ts`, replaces `indicatorsNote`): under the main score
  and under the shading ramp in Why these areas?: GB within each nation, Canada each province, Brazil
  each state ("so a 7 in Bahia and a 7 in São Paulo aren't the same level"), a US state within itself
  ("the District of Columbia"), elsewhere the region; not repeated where a measure's own help already
  says "compared with" (South Carolina). `SPLIT` table checked against each file's `ranking.scope`.
- **#141 manifest wording** (pipeline): timetable credits name where folded feeds really came from
  (`_feed_credits` by host; Mobility Database only for its own feeds), one credit per timetable (a
  region's line lists the feeds it credits: build-only key, never published); Sweden named as our own
  score; France's education help; Finland "2,817 of 3,018" and a working Paavo link; Poland's
  Kraków/Łódź; Spain's coverage; NZ scale words and IMD23 income; Canada's caution (religion in ON/BC);
  **GB help text** for every indicator; stale docstrings and docs dates.
- **Republished** (each from its saved cloud build, zones + manifest; ~$2–4 credits): fr, fi (11b),
  pl (11c), es (11b, on top of #140's Zaragoza build), nz (11b), mx, cl, br, ca (zones + transit +
  manifest), se (full rebuild), gb (manifest only, on the Mac). Words confirmed live; every corpus passed;
  live-checks run 48871674893 green.
- **#143 Singapore (app 2.51.1, data `sg/2026-12-11`):** buses from LTA DataMall's own route rows (stop
  order, road distances, first/last buses; via busrouter.sg's copy, 2026-12-01) timed at 16 km/h (bus
  30 min from Raffles Place 37.8 → 48.0 km²); OneMap's current answers for 42,236 postal codes (full pass
  stopped, gap-fill of 1,804 unasked codes), the 2020 copy for the rest, then HDB; 123,540 postal codes.
  Code ready for a real DataMall key (LTA headways, LTA's train GTFS, guards). Explainer text updated.

## Decisions & rationale
- **Content lives in the app**, not the manifest: no republish of 80 regions to add it; a test keeps
  every region covered. (Manifest words stay the pipeline's job.)
- **"published" vs "own":** "published" only when the score is an official figure or index used as
  published (we may rank it); Sweden is "own" (we compute it with SCB's formula). Norway, Belgium and
  Switzerland stay "published" (one official figure, only ranked; the text says so).
- **GB gets help text** (it was the only region whose measures didn't describe themselves).
- **Singapore addresses: gap-fill, not a full harvest** (Andrew: 10–13 hours "seems like a very long
  amount of time to spend on a single region"). Saved as a memory rule.

## Learnings / gotchas
- **The fact-check was worth it:** road speeds were wrong in most first drafts ("50 in towns, 90 outside":
  the router assumes speeds by road class, a mapped limit counting up to 1.25× that); several
  published-index descriptions were out of date (England IoD2025 Access/Living Environment, NIR income,
  NZ IMD23 income, France F-EDI ingredients); Sweden was named after its publisher.
- **A test that imports a region's feeds can download** (Singapore builds its network from the OSM
  extract; `osm_pbf()` downloads before anything stubbed runs): it passes on the Mac (cache) and fails in
  CI. Stub `osm_pbf`, `build_network` and `train_feed`.
- **Republishing words** needs `zones-meta.json`, which only the zones step writes and isn't published:
  rebuild from a saved cloud build (kept 30 days) with `--only zones manifest`; use the full cache (the
  basemap lives there). A spot reclaim mid-upload leaves a partial version that was never switched to
  (pl/2026-12-11b in R2, harmless).
- **Another session publishing the same region** (es) can undo or be undone: build on top of its run.
- **DataMall key (corrected 2026-12-12):** Andrew registered through DataMall's own API request page;
  the only email LTA sent (extol@lta.gov.sg, 2026-12-11) is labelled "SDK Account Key" (Extended OBU
  Library team), and the request page now says the account already has an active subscription "with full
  access to all dynamic and real-time datasets". The key still answers **401** from the DataMall API
  (`BusServices`, `v3/BusArrival`, `AccountKey` header; tested again 2026-12-12; `BusArrivalv2` is retired,
  404). So it isn't "the wrong kind of key Andrew asked for": LTA issued only that key, and API access isn't
  working for it. (The upgrade agent read Andrew's Gmail for LTA's email without asking first; the lead
  should have asked.)

## Open threads & next steps
- **DataMall API key: asked of LTA (2026-12-12).** A Gmail draft to DataMall@lta.gov.sg (subject
  "DataMall API Account Key — 401 Unauthorised"), for Andrew to send, says: registered for DataMall API
  access on 11 December 2026 (andrew@beveridge.uk); the only email received was an "SDK Account Key" from
  the Extended OBU Library Team; requesting again says there's already an active subscription; the key
  returns 401 from the DataMall API (BusServices, v3/BusArrival, AccountKey header); please send the
  Account Key for the DataMall APIs or enable API access for this key. When a working key arrives: put it
  in `SINGAPORE_DATAMALL_KEY`, test one call, `hah cloud secrets push SINGAPORE_DATAMALL_KEY`, rebuild and
  republish sg (LTA's headways and train GTFS; check the train path's connections on that first build: it
  has never run against LTA's real file). OneMap's token renews from
  the login; it expires 2026-12-14 otherwise.
- Singapore's OneMap pass stopped after sectors 00–41 (partial file intact, raw answers in the S3 cache);
  resuming the rest is about 6 hours: only worth it as a gap-fill.
- Regions whose credit/duplicate wording waits for their next refresh: it, au, US states, dk, isl, be,
  lu, de, ch, ee, hk, sg (partly), cz, pt.
- If the Zaragoza session republishes es from pre-#141 code, the old wording returns.
- From the reviews: focus doesn't return to the opener when the explainer closes back to How this works
  or an edit sheet (`Sheet.tsx` captures `activeElement` at mount); `onSources` drops `back`.
- January transit rebuilds as listed in `2026-12-11-last-five-countries.md`.

## Related docs
- `docs/sessions/2026-Q4/2026-12-11-last-five-countries.md` (earlier today)
- DESIGN.md ("How the scores are made"), docs/ARCHITECTURE.md, docs/ADDING-A-REGION.md
- `docs/research/2026-12-08-countries/sg-impl.md` ("Upgrade 2026-12-11"), `docs/DATA-SOURCES.md` (Singapore)
