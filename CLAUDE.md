# homearea.info (Home Area Helper) — repo instructions

Static site + browser routing engine + offline data pipeline. Start with the newest file in
`docs/handoff/`, then `docs/roadmap/README.md`, `README.md`, `docs/ARCHITECTURE.md`, `docs/DATA.md` and
`docs/DATA-SOURCES.md` (every data source, and the playbook for new regions).

- **Default branch is `main`.** Merging to it deploys the app to Cloudflare Pages.
- **Data is not deployed by CI.** It's built and published from the Mac:
  `cd pipeline && uv run hah build gb && uv run hah publish gb` (see `docs/OPERATIONS.md`).
- **Data sources are catalogued in `docs/DATA-SOURCES.md`.** Any session that tests, adopts or
  rejects a data source updates `docs/DATA-SOURCES.md` with what it found and why (status,
  licence checked against the publisher's page, numbers).
- **Formats are shared across languages.** The HAHR road-tile format is written in
  `pipeline/hah/roads/tiles.py` and read in `engine/src/roads.ts`; the manifest schema is
  `pipeline/hah/manifest.schema.json` and `engine/src/manifest.ts`. Change both sides together,
  then regenerate fixtures (`pipeline/scripts/make_engine_fixture.py`, `make_e2e_region.py`).
- **No runtime third parties, with two named exceptions.** The app may only fetch from its own
  origin and `data.homearea.info` (enforced by the CSP in `app/public/_headers`, guarded by
  `app/src/csp.test.ts`). The exceptions exist for homes on the map and are used only after
  someone presses "Show homes": the listings service (`listings.homearea.info`, plus listing
  photos from the sources' own image hosts) and Cloudflare Turnstile
  (`challenges.cloudflare.com`). Neither may be touched on page load: the code is a lazy chunk
  (`app/src/homes/`). Don't add tile servers, geocoding APIs, analytics scripts or CDNs.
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
  incoming edges for that reason.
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
