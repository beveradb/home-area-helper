# Handoff: live checks that only page for something real — 2026-12-16

## The goal

Andrew (2026-12-16): investigate the live checks' flakiness "and hopefully make them less
flaky/noisy". A push to his phone should mean something is wrong for users, and one problem should
push once. The checks must still catch real breakage: several of the failures below were real.

## What they are

`.github/workflows/live-checks.yml`: nightly (cron 06:30 UTC), after deploys, after publishes, by
hand. Three jobs, then `alert`, which sends one ntfy note per failed **run** (topic `homelab-andrew`):
- **search**: named searches (`app/src/search.data.test.ts`, 762 tests, 30 s each), region page
  facts (`app/src/seo/regions.live.test.ts`), the scored corpus (`app/src/search.corpus.test.ts`,
  floors in its `thresholds.json`, 30 min a region);
- **journeys**: personas in a browser (`app/e2e/live`, `playwright.live.config.ts`, one retry);
- **listings**: `app/scripts/listings-contract.ts` against `listings.homearea.info`.

Docs: `docs/TESTING.md`, `docs/OPERATIONS.md` ("Checking health").

## The evidence: every failed run, 2026-12-03 to 12-16

144 runs; 36 failed on their first attempt, 12 were cancelled (superseded in the queue).
Grouped from the logs on 2026-12-16 (`gh run view <id> --attempt 1 --log-failed`):

| Runs | Cause | Kind |
|---|---|---|
| 16 (12-09 06:17 to 12-10 02:50) | One corpus floor, `address 91% < 91%` (Belgium, from #97; fixed in #121). One of these runs also had Utah 502s from the listings service | A real, small regression, **alerted 16 times** |
| 6 (12-11) | Listings contract: `404 unknown_region` for cl, sg, br. The region's data was published before its listings code was deployed | Expected deploy window, not visible to users |
| 1 (12-16 nightly, 49736525634) | Two named searches (New York "new york", Chile "Avda. Libertador B. O'Higgins 1058") hit the 30 s timeout | Looks transient: both regions passed from the Mac that evening |
| 4 (12-05, 12-06, 12-08 11:54, 12-10 21:47) | Include failed journeys; 12-08 also had 429s from the listings rate limit | Not analysed test by test |
| 9 (12-03 to 12-10) | Not classified by my script | **Look at these first** |

So the history is mostly **repeat alerts and deploy windows**; true flakiness is the smaller part.
After #121 and the last country, 12-12 to 12-15 had no failures in 16 completed runs.

Last night's run was slow throughout, not only in two tests: named searches 9 min (usually 0–5),
corpus 60 min (usually 16–35). Cause unknown. The failed job was re-run on 2026-12-16 at about
18:00 local time: check its result (`gh run view 49736525634`).

## Leads (hypotheses, not findings)

1. **No timeout or retry on data fetches.** `Geocoder.getJSON` (`app/src/geocode.ts`) forgets a
   failed fetch so it can be tried again, but has no time limit: one hung request uses up the whole
   test. That code also runs in the app, so a stalled request may leave a real visitor waiting too.
   Decide whether the fix belongs in the app, the test's `fetch`, or both.
2. **Why was last night slow?** Runner network, Cloudflare/R2 cold cache, or our own load? Log slow
   requests (URL, time, `cf-cache-status`) so the next occurrence explains itself.
3. **Retry, then judge.** Re-run only the failed tests once after a pause. Passing the second time
   is a warning in the run summary, not a push. A floor miss is deterministic: retrying won't help
   and shouldn't hide it.
4. **One push per problem.** Remember what is already failing (the refresh does this with one
   `refresh`-labelled GitHub issue per region, #154: comment on repeat, close on success; the
   listings health check alerts once per breakage). Push when it starts, perhaps when it clears.
5. **Say what broke.** The note says "Search: failure"; it could name the region and the test.
6. **The `unknown_region` window.** A region in the data's `regions.json` but not yet in the app's
   `REGIONS` isn't visible to users. Warn, don't fail, unless main's app offers that region.
7. **Cost of a run.** It grows with every region, and a deploy re-tests data that didn't change.
   Consider the full corpus nightly and after publishes (only the published region), with a
   smaller smoke test after a deploy.

## Constraints

- Don't lower floors, delete cases or raise timeouts just to go green. If a floor sits exactly on
  its score (as Belgium's did), say so and treat the margin as a decision with a reason.
- Keep the workflow's `workflow_dispatch` `reason` input: `refresh.yml`, `deploy.yml` and
  `hah publish` start it. The queue keeps one pending run (documented in OPERATIONS.md).
- Live checks must stay gentle: no extra lookups against homes sources, and stay under the listings
  service's rate limit. The service's own health check avoids 06:00–07:30 UTC for this reason.
- ntfy rules: `~/.claude/rules/notifications.md`. Prove a new alert path with a forced failure, but
  send Andrew at most one clearly labelled test push.

## Working alongside City Finder

One other session is active: "City finder handoff lane F" (`../home-area-helper-cities`). It is
working in `pipeline/`, `engine/src` and app components, and knows the live-check files are yours.
If you change `app/src/geocode.ts` or `app/package.json`, merge `origin/main` first and re-read the
version right before merging. The lead session is "Homearea tool vision and roadmap": message it
(`SendMessage`) with your plan, when PRs merge, and if you're blocked. Bring Andrew only real
decisions (memory `only-surface-real-decisions`).

## Done when

- All 36 failures are explained, including the 9 unclassified.
- A transient slowdown, a deploy window and a repeat of a known failure each no longer push; a real
  new failure still does, once, naming what broke. Each of those is shown by a test or a forced run.
- Last night's slowness is explained, or the next one will be, from what the run now records.
- Several nightly runs are green or fail for a true reason (say so plainly if that's still pending).
- `docs/TESTING.md` and `docs/OPERATIONS.md` are updated, and there's a session record.

## First steps

1. `/start live checks noise` (worktree `../home-area-helper-live-checks`).
2. Read the workflow, the two search tests and `listings-contract.ts`; classify the 9 runs.
3. Use `superpowers:systematic-debugging` before choosing fixes, then message the lead your plan.
