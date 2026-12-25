# Testing

For a product whose answer depends on open data, **the data is part of the system under test**.
On 2026-12-02 every test passed while ordinary home addresses found nothing: the tests checked
the code against fixtures written to fit it. So there are two kinds of test here, and both matter.

| Layer | What it catches | Where | When |
|---|---|---|---|
| Unit (engine, app, pipeline, listings) | logic, against small fixtures | `npm test`, `cd pipeline && uv run pytest`, `cd listings && uv run pytest` | every PR that touches that part (docs-only PRs run none) |
| Fuzz and property tests | parsers and share links that throw, hang or misread | `app/src/*.fuzz.test.ts` (fast-check) | every PR |
| End-to-end, fixture region | the UI's journeys on a fake Peterborough region | `cd app && npx playwright test` | every PR that touches the app, engine or packages |
| `hah validate` | a build missing data, broken paths, oversized shards, big transit feeds with no service, steps that did less | `uv run hah validate <region>`; runs after `hah build` and before `hah publish` | every build |
| Plausibility, real searches | answers that aren't believable: transit no better than walking in a city, more time reaching less, a flat measure, a city far from its peers | `uv run hah plausible <region>` (`engine/scripts/plausible.ts`); every live region on engine PRs | every publish (blocks it); every PR touching `engine/` (blocks the merge); never on a schedule |
| Real searches, named | real queries people typed, hand-checked | `app/src/search.data.test.ts` | nightly, after publish |
| Search corpus, scored | how often search is right, by kind of query | `app/src/search.corpus.test.ts`, `app/corpus/search/` | nightly, after publish |
| Persona journeys, real data | each person in PRODUCT.md, start to answer, with real inputs; time to answer | `app/e2e/live/personas.spec.ts` | nightly, after deploy |
| Launch rehearsal | 66 people in every country on five devices, everyday flows, 174 famous places | `app/e2e/launch/`, `docs/LAUNCH.md` | by hand, before a launch or a big change |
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

## Plausibility: is the answer believable?

On 2026-12-09, 30 minutes of public transport from Vancouver reached 5.1 km², less than a 20 minute
bike ride, and every test passed: they asked whether the pieces were there, not whether the answer
made sense. The day picked for the timetables was past the end of 55 of 133 feeds (TTC, STM and
TransLink among them). The clues were in a build log nobody read. The plausibility suite makes the
comparisons a person makes at a glance, for every region, from data:

- **Targets** are the region's biggest towns from GeoNames (`engine/plausible/towns.json`), a list
  kept apart from the build. For transit each search starts at the busiest 500 m of stops within
  3 km of the town's point (GeoNames puts Montréal on Mount Royal).
- **Rules** (`engine/plausible/checks.ts`) compare answers with each other, not with numbers fitted
  to one region:

| Rule | Level |
|---|---|
| walking 10 < 20 < 30 minutes, each > 0; no search throws (dropped connections are retried) | FAIL |
| cycle 20 ≥ 1.5 × walk 20; drive 20 ≥ 2 × walk 20 | FAIL, except where the land runs out: walk 30 < 1.5 × walk 20 in a town under 200,000 (a small island like car-free Cheung Chau; since 2026-12-09) |
| drive 20 ≥ cycle 20 | WARN (at 9 am a city centre's car can be slower: central London) |
| "any public transport" 30 ≥ each single mode's 30 | FAIL |
| transit 30 ≥ 1.5 × walk 30 in a city of 200,000+ | WARN; FAIL at 1,000,000+, or when a third of the region's cities fall short |
| a city of 200,000+ with no timetabled stop within 5 km (no feed covers it: Tijuana and Puebla publish none) | WARN `no-timetable`, in place of the rule above, and left out of the region's third (since 2026-12-09, Mexico); a city with stops and no service still fails |
| in a region of smaller towns only, transit 30 ≥ walk 30 in most of them | WARN (many small agencies publish no timetable) |
| the top half of the measure keeps 2–98% of 5 km round the biggest town | WARN (a flat measure) |
| "very walkable" keeps at least 2% of 5 km round the biggest town | WARN |
| a city of 500,000+ under a third of the median of its peers in other regions (transit ÷ walk, cycle ÷ walk, drive ÷ walk) | WARN |

- **Blocks:** any FAIL, and any WARN nobody accepted with a reason (`OPERATIONS.md`, "Is the answer
  believable?"). It is fully automated: no one is sent anything. The session publishing a region
  fixes or accepts each warning, and reads `plausible.md`.
- **Runs:** at every publish (`hah publish`), on the build before upload. On every PR that touches
  `engine/src`, CI runs it over every live region, 2 towns each, against data.homearea.info (about
  5 minutes). There, findings already in `engine/plausible/baseline.json` are known data problems
  and don't block; anything new does. Never on a schedule (Andrew, 2026-12-09).
- **First run, 2026-12-09:** it found 28 cities of 200,000+ whose transit is missing or nearly so
  (Atlanta without MARTA, Milwaukee, Indianapolis: their catalogue entries are `inactive`).
  They're in the baseline and in `docs/handoff/2026-12-09-transit-gaps-handoff.md`.
- **Proof:** `ca/2026-12-09b` (timetables for 2027-01-12, still in R2) fails it: transit beats
  walking in 3 of 5 cities, Toronto 0.6×, Montréal 0.3×. `ca/2026-12-09c` passes.

```sh
cd engine
npx tsx scripts/plausible.ts --region ca --data https://data.homearea.info/ca/2026-12-09b   # a published version
npx tsx scripts/plausible.ts --region ca --data ../pipeline/out/ca                          # a build
npx tsx scripts/plausible.ts --all --towns 2 --out /tmp/p                                  # every live region
```

Not covered here, and why:
- **Rendered pictures, and a vision model's verdict:** not built. The two picture failures seen so
  far are prevented by construction (#102): the basemap's context zooms, and a first view fitted
  to the region's area.
- **Homes found:** the listings contract checks the service nightly. A real lookup goes through
  Turnstile and the sources' rate limits.
- **Towns over a border:** `validate.check_neighbours` covers the US states.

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
