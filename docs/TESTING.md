# Testing

For a product whose answer depends on open data, **the data is part of the system under test**.
On 2026-12-02 every test passed while ordinary home addresses found nothing: the tests checked
the code against fixtures written to fit it. So there are two kinds of test here, and both matter.

| Layer | What it catches | Where | When |
|---|---|---|---|
| Unit (engine, app, pipeline, listings) | logic, against small fixtures | `npm test`, `cd pipeline && uv run pytest`, `cd listings && uv run pytest` | every PR that touches that part (docs-only PRs run none) |
| Fuzz and property tests | parsers and share links that throw, hang or misread | `app/src/*.fuzz.test.ts` (fast-check) | every PR |
| End-to-end, fixture region | the UI's journeys on a fake Peterborough region | `cd app && npx playwright test` | every PR that touches the app, engine or packages |
| `hah validate` | a build missing data, broken paths, oversized shards | `uv run hah validate <region>`; runs after `hah build` and before `hah publish` | every build |
| Real searches, named | real queries people typed, hand-checked | `app/src/search.data.test.ts` | nightly, after publish |
| Search corpus, scored | how often search is right, by kind of query | `app/src/search.corpus.test.ts`, `app/corpus/search/` | nightly, after publish |
| Persona journeys, real data | each person in PRODUCT.md, start to answer, with real inputs; time to answer | `app/e2e/live/personas.spec.ts` | nightly, after deploy |
| Listings contract | the live listings service takes every request the live app builds (defaults and every filter, each region and channel); its filter catalogue is main's | `app/scripts/listings-contract.ts` → `POST /v1/check` | nightly, after deploy, after each `listings/deploy.sh` |
| Adversarial runs | what nobody thought to test | agents with outside sources (below) | after big search changes |

The nightly and post-deploy runs are `.github/workflows/live-checks.yml` (a deploy starts it only when
the site changed: a docs-only merge deploys nothing). A failure pushes a note to
Andrew's phone (ntfy `homelab-andrew`). `hah publish` starts a run when it finishes; to start one
by hand: `gh workflow run live-checks.yml`.

## Place search

**Try a query** the way the app runs it, against any data:

```sh
cd app
npx tsx scripts/find.ts us-sc "612 joan st columbia sc"
npx tsx scripts/find.ts gb --data http://localhost:8788 "40 Iden Crescent, Staplehurst"   # a local build (hah serve)
# (don't serve on 8799 or 8797: the fixture e2e reuses whatever is on those ports, and fails strangely)
printf 'q1\nq2\n' | npx tsx scripts/find.ts gb --json -
```

**The corpus** (`app/corpus/search/README.md`): about a thousand GB, 640 South Carolina and 880
North Carolina queries, with answers from sources that aren't in the index (Land Registry
addresses, OS Open Names, each Carolina's address points in two counties kept out of the index,
the Census place gazetteer). It prints a scorecard per kind of query and fails
when a kind drops below its floor in `thresholds.json`, or when any search throws.

```sh
HAH_DATA_URL=https://data.homearea.info npx vitest run src/search.corpus.test.ts --silent=false
# the adversarial backlog, scored the same way (no floors): misses go to corpus/search/results/backlog/
HAH_CORPUS_DIR=../docs/handoff/2026-12-02-search-failures HAH_DATA_URL=… npx vitest run src/search.corpus.test.ts --silent=false
```

**When a real search fails**: add it to `search.data.test.ts`, write a unit test in
`geocode.test.ts` that reproduces it with a small fixture, fix it, then re-run the corpus for every
region to see nothing else dropped (ranking changes often trade one kind of query for another:
the floors exist to catch that).

## Persona journeys

```sh
cd app
npx playwright test -c playwright.live.config.ts                                    # this checkout, live data
HAH_APP_URL=https://homearea.info npx playwright test -c playwright.live.config.ts  # the live site
```

Each journey is a real person's inputs (a building's Google address, a hospital's name, a
postcode, a Plus Code, a partner's link, a phone's location) and a sanity bound on the answer, not
exact polygons. Nothing presses "Show homes". A journey marked `test.fail()` is a known gap: it
fails loudly once it starts passing, so the mark can come off.

## Adversarial runs

Give an agent the find script and one job: find realistic inputs that give a wrong or empty
answer, from sources the builders didn't use (Wikipedia lists, listing addresses, employers,
map-app share links, typos). Each failure becomes a corpus or named case. The 2026-12-02 runs are
summarised in `docs/sessions/2026-Q4/2026-12-02-real-world-testing.md`.

## Rules

- No live calls to third parties in CI except the data host and the site itself; listings and
  Turnstile stay stubbed in the fixture e2e.
- Don't use a source that's in the index as an answer key (OpenStreetMap, Census TIGER). When a
  source used as a key goes into the index, hold part of it out first (as with SC's 911 points:
  `app/corpus/search/README.md`).
- Keep PR checks fast; real-data runs are nightly.
