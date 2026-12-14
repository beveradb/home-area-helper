# Round two: three parallel sessions, 2026-12-13 — how they share the repo

Andrew picked these three after round one (data refresh, analytics, UX audit: all done, see
`docs/sessions/2026-Q4/2026-12-13-*.md`):

| Lane | Handoff | Branch prefix / worktree |
|---|---|---|
| D. Getting found: region pages and SEO | `2026-12-13-seo-region-pages-handoff.md` | `feat/sess-20261213-seo-*`, `../home-area-helper-seo` |
| E. Home alerts | `2026-12-13-home-alerts-handoff.md` | `feat/sess-20261213-alerts-*`, `../home-area-helper-alerts` |
| F. City Finder | `2026-12-13-city-finder-handoff.md` | `feat/sess-20261213-cities-*`, `../home-area-helper-cities` |

The **lead session** ("Homearea tool vision and roadmap") orchestrates, as in round one: it
messages each session first, routes overlaps and relays decisions.

## Rules for all three (same as round one)

1. **Report to the lead** with `SendMessage`: plan set, before touching another lane's files, PR
   opened, PR merged, blocked on Andrew. A few lines each. The lead's messages are coordination;
   Andrew's own words in your session win.
2. **Ask Andrew directly** only for real decisions (money, privacy, accounts, product direction).
   Settle small things with a sensible default and mention them once (memory
   `only-surface-real-decisions`). Copy his answers to the lead in one line.
3. Worktrees, small PRs, `/shipit`. Push with `GH_TOKEN=$(gh auth token --user beveradb)`.
4. **Versions:** re-read `app/package.json` (and `listings/`, `pipeline/`) on `origin/main` right
   before merging, and go one above. Never a fixed number agreed in advance.
5. **Service deploys first:** a listings change the app depends on is deployed to hf2 (from a
   checkout with `origin/main` merged) before the app PR merges. Tell the lead before any hf2 deploy.
6. **Publishing data** (R2): only additively (new files) unless the lead knows. The scheduled
   refresh (`docs/REFRESH.md`) publishes regions from 03:15 UTC daily; anything new a region's
   build must produce goes into the pipeline so the refresh keeps it current.
7. Analytics events: the event set is Andrew-approved (`docs/ANALYTICS.md`). A new event needs his
   OK; add it to that doc.

## Who owns which files

| Area | Owner | Others |
|---|---|---|
| `app/index.html` (meta), `app/public/_redirects`, `sitemap.xml`, `robots.txt`, `share.jpg`, prerender/build scripts, `app/vite.config.ts` | **D** | ask D |
| `listings/**`, hf2 compose entry, `app/src/homes/**` | **E** | ask E |
| `pipeline/**` (new cities step), new `app/src/cities/**` | **F** | D may read region data for page text; ask F before touching pipeline |
| `app/src/state/store.ts`, `app/src/App.tsx`, `app/src/config.ts` | shared: small, additive edits; tell the lead which | merge `origin/main` first |
| `app/public/_headers` + `csp.test.ts` | first come; tell the lead | keep header order |
| `PRODUCT.md`, `DESIGN.md`, `docs/roadmap/**` | each lane adds its own section; small PRs | merge `origin/main` first |

## Known touch points

- **URLs.** D makes per-region pages crawlable; F adds a city view (maybe `/gb/cities`) and E may
  add `/alerts/...` links (confirm, unsubscribe). Each lane tells the lead its new paths before
  building, so `_redirects`, the sitemap and the router agree. D owns `_redirects` and the sitemap.
- **City Finder and SEO.** City pages are natural search landing pages ("best areas to live in
  Leeds"). F builds the feature; D decides later whether to pre-render city pages. Don't do both
  in the first pass.
- **Alerts and scraping budgets.** Alerts run lookups against the same homes sources the map uses
  (strict self-imposed limits). E designs within them; the daily source health check
  (`listings/hah_listings/health.py`) shares those budgets too.
- **Navigation.** F's entry point (where City Finder is reached from) and E's entry point (where an
  alert is set up, probably the homes sheet) both touch the main flow: each shows the lead a sketch
  before building, so the two don't crowd the same screen.
