# Real-world testing: a scored search corpus, personas on real data, live checks — 2026-12-02

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 7e3a26b (PR #42, squash of `feat/sess-20261202-1022-real-world-testing`)   **Status:** shipped as app 2.6.0 (data `gb/2026-12-02d`, `us-sc/2026-12-02b`)

## Summary
Started from `docs/handoff/2026-12-02-testing-handoff.md` and `PRODUCT.md`: make the site robust
by testing it the way people use it, against real data, with inputs from outside our heads. Built
a scored corpus of 1,627 real queries with independent answers, persona journeys on live data, a
nightly and post-deploy live check with phone alerts, `hah validate` for builds, fuzz tests, a
Photon comparison, and adversarial agent runs. Fixed what they found: first-result place search
went from 71% to 82% in GB (same data) and from 49% to 83% in South Carolina.

## What was built
- **Corpus** (`app/corpus/search/`, `pipeline/scripts/make_search_corpus.py`,
  `app/src/search.corpus.test.ts`): GB from Land Registry Price Paid (located by Code-Point
  postcode), OS Open Names and Code-Point; SC from the statewide NG911 address points (3.1M, via
  OpenAddresses' `us/sc/statewide` source) and the ZCTA gazetteer. Scorecard per kind, floors in
  `thresholds.json`, every miss written out, and any search that throws fails it.
- **`app/scripts/find.ts`**: search any region's data from the command line, as the app does.
- **Persona journeys on real data** (`app/e2e/live/personas.spec.ts`, `playwright.live.config.ts`):
  Andrew (the Welsh Humanities Building's Google address, his own street), a nurse at Prisma
  Health Richland, a Leeds couple, a family in Menston, Charleston on foot, a Plus Code, a
  partner's link across regions, a phone using its location; a known-gap typo journey marked
  `test.fail()`. Each logs time to first answer, and none may fetch off-site.
- **Live checks** (`.github/workflows/live-checks.yml`): named searches, corpus and journeys
  against the live site and data, nightly at 06:30 UTC, after every deploy (the production smoke
  test, handoff item 7) and when `hah publish` finishes; failures push to ntfy `homelab-andrew`
  (repo secret `NTFY_PUBLISH_TOKEN`, set from hf2).
- **`hah validate`** (`pipeline/hah/validate.py`, `known_places.json`): manifest paths and map
  files, counts against the live version (`counts.json` now published), shard sizes, known places,
  file sizes; runs after `hah build` and before `hah publish`.
- **Fuzz and property tests** (fast-check): coordinates, map links, Plus Codes, the address
  splitter, share links in all three formats, untrusted names rendered as text everywhere.
- **Phone layout sweep** (`app/e2e/mobile.spec.ts`): every screen and sheet at phone width with a
  130-character pasted place; nothing may run off the side.
- **Photon comparison** (public demo, 501 sampled cases at 1 request a second): ours 78% vs 75%
  in GB, 79% vs 43% in SC. Recorded in `docs/ACCURACY.md`. Decision basis for keeping our index.
- **Adversarial runs**: two agents, about 1,200 real queries from outside sources; 309 failures
  kept as a backlog in `docs/handoff/2026-12-02-search-failures/`.
- Docs: `docs/TESTING.md` (new), `ACCURACY.md` (place search), `DATA.md` (`counts.json`),
  `OPERATIONS.md` and `PIPELINE.md` (validate), CLAUDE.md (the data is part of the system under test).

## What the tests found and what was fixed
- **The town people type filtered streets out** when OSM files the street under another town
  (Iden Crescent: Cranbrook vs Staplehurst; Vesper Way: Horsforth vs Leeds). Now the town ranks:
  the street's own town, or a gazetteer place close to it. The biggest single gain.
- **SC addresses typed without commas found nothing** ("169 morris rd aiken sc 29805": 0 of 150).
  State, country and ZIP endings are stripped; a ZIP ranks same-named streets.
- Building names and flats before the number were read as the town; directions (N, W) ignored;
  "St" at the start read as Street; "gipsy" matched Gipsyville as a town; "station" as a town;
  "Fleet, Hampshire" matched a Hampshire business near Fleet; a hotel on King Street put before
  King Street; partial street matches before whole names (Hunting Island State Park); a typed
  "12" matching "121–147"; "Sixteenth" vs "16th".
- **A crash**: words like "constructor" found Object's own properties in lookup tables (found by
  the Photon comparison; the corpus had hidden it by treating errors as empty answers).
- **Typos** in place names (Charelston, Edinburh, Middlesborough, StokeonTrent) now forgiven.
- **"Use where I am now"** filled the box with coordinates that then had to be chosen again; on a
  phone the search was left without a place (found by the phone persona). Now used at once.
- **A coordinate-parser regex could hang the tab** on long runs of spaces (fuzzing), and share
  links could set unknown filters, coerce wrong types or drop the whole link for one bad target.
- A pasted Google address made a search chip 1,040 px wide (layout sweep): chips are capped.

## Shipped and verified (2026-12-02, evening)
- PR #42 merged at 22:31 UTC as 7e3a26b; deploy succeeded; production serves
  `index-2.6.0-*.js` as `application/javascript` and the CSS as `text/css`.
- GitHub Actions had a major outage from 17:02 UTC: the PR's CI never started (its events were
  dropped, not queued). After recovery an empty commit triggered it; all checks passed first time.
- The first `live-checks` run (started by the deploy, run 46986514148) passed against
  homearea.info: named searches 21/21, corpus GB 82% / SC 83% (all floors met), personas 10/10.
  Time to first answer: 0.7–2.0 s for every persona (the earlier 66 s did not recur).

## Andrew's decisions
- Committing the SC address sample in the public repo is fine; ship with /shipit (after the
  other session published `gb/2026-12-02d`).

## Decisions I made (check these)
- **South Carolina NG911 addresses are committed** (600 sampled, `app/corpus/search/us-sc.jsonl`)
  in this public repo, as test cases: public records, no names attached, already redistributed by
  OpenAddresses; their terms forbid only commercial solicitation. Say if you'd rather keep them
  out of the repo (the runner can read them from `hah-data-cache` instead, at the cost of CI).
- **Set the repo secret `NTFY_PUBLISH_TOKEN`** (piped from hf2, never printed).
- **Kept our own index rather than Photon**, on the comparison's evidence; data improvements
  Photon pointed to are in the next handoff.
- Street-only SC corpus cases are judged on the first five (several towns share a street name;
  the map view settles it in the app).

## Learnings / gotchas
- During a GitHub Actions outage, `pull_request` and `push` events are lost, not delayed: once
  githubstatus.com is green, push again (an empty commit) to get CI.
- A test that swallows errors hides crashes: the corpus caught `TypeError`s as "empty" until it
  was made to fail on them.
- Ranking fixes trade one kind of query for another: the per-kind floors caught "Town, County"
  falling from 83% to 52% after a change that helped schools in towns.
- One persona run took 66 s to its first answer; the same search took 2 s via link and 5 s by
  steps afterwards. Probably a cold Cloudflare edge cache or a busy Mac; the nightly logs will tell.
- `hah serve` rewrites `out/regions.json`; another session saw the local GB data change under it.
- Playwright project-level `testIgnore` replaces the top-level one.
- `stripTail`'s end-anchored patterns were quadratic on long runs of spaces: collapse them first.

## Open threads & next steps
- `docs/handoff/2026-12-03-search-quality-handoff.md`: county/state context, small places,
  apartments, other-language names, prominence; typos in streets; listing links; grid references.
- Keyboard and screen-reader passes; listings service abuse tests on a test instance.

## Related docs
- `docs/TESTING.md`, `docs/ACCURACY.md`, `app/corpus/search/README.md`
- `docs/handoff/2026-12-02-testing-handoff.md` (the brief), `docs/handoff/2026-12-03-search-quality-handoff.md` (next)
- Previous: `docs/sessions/2026-Q4/2026-12-02-place-search-why-not-here.md`
