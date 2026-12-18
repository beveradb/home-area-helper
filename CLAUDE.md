# homearea.info (Home Area Helper) — repo instructions

Static site + browser routing engine + offline data pipeline. Start with the newest file in
`docs/handoff/`, then `docs/roadmap/README.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DATA.md` and
`docs/DATA-SOURCES.md` (every data source, and the playbook for new regions).

- **Default branch is `main`.** Merging to it deploys the app to Cloudflare Pages.
- **Data is not deployed by CI.** Regions are built and published **in the cloud** (Andrew,
  2026-12-08): `cd pipeline && direnv exec ~/Projects/beveradb uv run hah cloud build <id> --corpus
  [--publish]` runs on a one-off AWS builder (Nomad Karaoke credits, ≤ $100 a month), so a build
  needs neither the Mac's disk nor its connection. Push the branch first: the builder checks it
  out. The source cache lives in S3 and is kept: never delete sources after a publish. Build on
  the Mac only for quick development (`docs/ADDING-A-REGION.md`, "Where to build"; `docs/OPERATIONS.md`).
- **Data sources are catalogued in `docs/DATA-SOURCES.md`.** Any session that tests, adopts or
  rejects a data source updates `docs/DATA-SOURCES.md` with what it found and why (status,
  licence checked against the publisher's page, numbers).
- **Formats are shared across languages.** The HAHR road-tile format is written in
  `pipeline/hah/roads/tiles.py` and read in `engine/src/roads.ts`; the manifest schema is
  `pipeline/hah/manifest.schema.json` and `engine/src/manifest.ts`. Change both sides together,
  then regenerate fixtures (`pipeline/scripts/make_engine_fixture.py`, `make_e2e_region.py`).
- **Prefer independence, but a good experience comes first** (Andrew, 2026-12-06). Build on open
  data we publish ourselves where it gives as good a result; where it can't, a live service is
  fine (rank the options, don't rule them out). Today the app fetches from its own origin and
  `data.homearea.info`, plus, after someone presses "Show homes", the listings service
  (`listings.homearea.info`, listing photos from the sources' image hosts) and Cloudflare
  Turnstile (`challenges.cloudflare.com`), lazily (`app/src/homes/`). On homearea.info only, two
  cookieless counters also load (Andrew, 2026-12-13): Cloudflare Web Analytics
  (`static.cloudflareinsights.com`, `cloudflareinsights.com`) and GoatCounter
  (`homearea.goatcounter.com`); what they may receive is in `docs/ANALYTICS.md`. Every host is listed in the
  CSP (`app/public/_headers`, guarded by `app/src/csp.test.ts`): add one there deliberately. Keys
  stay server-side (proxy on hf2, like the listings service). **TravelTime's API is allowed for
  anything on the site** (Andrew has an agreement with them, within the free tier; it powered the
  original site): use it where our own data is missing or worse. **The key allows 100 hits a
  month**: ask Andrew before any call (tests, captures), and never retry a 429. **Every call to a
  third-party API goes through the backend** (Andrew, 2026-12-07): it enforces our own caps below
  the provider's (TravelTime: about 10 a day), records every raw response, and answers a repeated
  request from that record.
- **No region ships without a way to find homes** (Andrew, 2026-12-06). Finding a property to
  rent or buy is the last step of every journey: a new region is not done until it has one. Work
  down the ladder in `docs/DATA-SOURCES.md`, "Homes for a new region": an API, else scraping on
  demand through the listings service; and, as well, portal links that carry the drawn area
  (an encoded polygon). Aim for both. Only when all fail, ship the apology (no sources found,
  email feedback@homearea.info) with radius links. Record what was tried in `DATA-SOURCES.md`.
- **Homes on the map** never make live calls in tests: e2e uses `app/e2e/stub-listings.mjs`
  and a fake Turnstile script; unit tests hand `fetch` in. A lookup sends only region, channel,
  polygon and filters.
- **Travel time means arriving at the target** (by `manifest.arriveBy`). Road graphs store
  incoming edges for that reason. Public transport counts the journey itself: the quickest one
  arriving in the half hour before `arriveBy` (`arriveSpanS` in `DEFAULT_TRANSIT_TUNING`), not
  any wait after it (Andrew, 2026-12-18).
- Engine numbers: distances are stored as Float32; round with `Math.fround` before comparing
  (see the regression test in `dijkstra.test.ts`).
- Before changing speeds or tuning, run the accuracy benchmark (`docs/ACCURACY.md`) and record
  before/after.
- **UI:** read `PRODUCT.md` and `DESIGN.md` before UI work. Neighbourhood criteria are
  data-driven (`app/src/criteria.ts`): add indicators in the pipeline, not in components. The
  one action colour (indigo) marks only things you can press, including the answer on the map.
  Every control is at least 44 px (`app/e2e/mobile.spec.ts` checks it).
- Tests: `npm test` (engine + app), `cd pipeline && uv run pytest`, `cd app && npx playwright test`.
  **The data is part of the system under test** (`docs/TESTING.md`): a search change must keep the
  scored corpus (`app/src/search.corpus.test.ts`) above its floors for both regions, against a
  real build or live data; try queries with `npx tsx scripts/find.ts <region> "…"`. Real-data
  checks run nightly and after deploys/publishes (`.github/workflows/live-checks.yml`, ntfy alerts).
- Big local data lives in `~/Projects/beveradb/hah-data-cache` (sources) and `pipeline/out*`
  (builds, git-ignored). The legacy app and its recovered data: `~/Projects/beveradb/home-area-helper-hf1`.
