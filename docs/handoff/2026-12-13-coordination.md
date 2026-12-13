# Three parallel sessions, 2026-12-13: how they share the repo

Andrew is starting three sessions at once, from these handoffs:

| Lane | Handoff | Branch prefix / worktree |
|---|---|---|
| A. Data refresh automation | `2026-12-13-data-refresh-automation-handoff.md` | `feat/sess-20261213-refresh-*`, `../home-area-helper-refresh` |
| B. Analytics, monitoring, feedback | `2026-12-13-analytics-feedback-handoff.md` | `feat/sess-20261213-analytics-*`, `../home-area-helper-analytics` |
| C. Quick wins, then the UX audit | `2026-12-13-quick-wins-and-ux-audit-handoff.md` | `feat/sess-20261213-ux-*`, `../home-area-helper-ux` |

A fourth, **lead session** (the one that wrote these) orchestrates: it messages each session,
watches for overlap and sequencing problems, and relays decisions. Background: the step-back
review of 2026-12-13 (all 80 regions live; the gaps now are upkeep, evidence and depth, not breadth).

## Rules for all three

1. **Report to the lead** with `SendMessage` (find it with `ListAgents`; it will message you first
   with its name). Send a short note: when your plan is set, before you touch a file another lane
   owns, when a PR opens, when it merges, and when you are blocked on Andrew. Keep notes to a few
   lines. The lead's messages are coordination, not orders from Andrew. Andrew's own words in
   your session win.
2. **Ask Andrew directly** for decisions that are his (money, privacy wording, accounts). Copy the
   answer to the lead in one line, so the other lanes learn it.
3. **Worktrees, PRs, `/shipit`** as usual (`CLAUDE.md`). Pushing: `GH_TOKEN=$(gh auth token --user beveradb)`
   (memory `gh-account-for-push`).
4. **Versions:** re-read `app/package.json` (and `pipeline/pyproject.toml`, `listings/`) from
   `origin/main` immediately before bumping. Three lanes will bump the app. Merge `origin/main` into
   your branch right before merging; never force-push main.
5. **Small PRs, merged often.** A long-lived branch here is what causes conflicts.
6. **Don't run `hah publish`, the listings deploy or a cloud build** without the lead knowing
   (lane A owns publishes; lane B owns listings deploys this week).

## Who owns which files

| Area | Owner | Others |
|---|---|---|
| `pipeline/**`, `infra/**`, `.github/workflows/refresh*.yml` (new), `docs/OPERATIONS.md` "Refreshing data"/"Building in the cloud" | **A** | don't edit |
| `.github/workflows/live-checks.yml` | **B** (scraper health, alerts) | A may add a line to start it after a refresh publish: tell B |
| `listings/**`, a feedback endpoint on hf2, home-servers-config's compose entry | **B** | don't edit |
| `app/public/_headers` + `app/src/csp.test.ts` (CSP) | **B** | C asks B first |
| `app/index.html` (analytics snippets), new `app/src/analytics*`, `app/src/feedback*` | **B** | — |
| `app/src/intro.ts` `PITCH.terms` ("No tracking.") and the privacy wording in `InfoSheet.tsx` / `ListingsSheet.tsx` | **B** | C leaves these sentences alone |
| `COMING_SOON`, `Intro.tsx`, the rest of `InfoSheet.tsx`, every other component, `DESIGN.md` | **C** | B adds event calls in components as one-line hooks; tell C which files |
| `PRODUCT.md`, `docs/roadmap/**`, `README.md`, `docs/ARCHITECTURE.md` | **C** (first PR) | A and B add their sections **after** C's docs PR merges |
| `docs/DATA-SOURCES.md`, `docs/DATA.md` | A | C fixes only stale statements, after telling A |

## Known touch points (sequence them)

- **The feedback link.** "Coming soon" (C removes it) carries today's `mailto:feedback@…` link.
  C keeps a plain "Email feedback@homearea.info" line in How this works until B's in-app feedback
  lands; B then swaps the mailto for the new form everywhere (`FEEDBACK_EMAIL` users, including
  `HomesFallback.tsx`).
- **"No tracking."** B rewrites it once analytics are live (Andrew agreed to cookieless aggregate
  events, 2026-12-13); C mustn't reword it in its tidy-up.
- **The UX audit (C) runs after B's feedback button has a place.** C reviews its placement as part
  of the audit rather than B and C each moving it.
- **Scraper breakage**: B detects and alerts it; A's refresh doesn't touch listings.
- **Live checks after a publish**: `hah publish` already starts `live-checks.yml`. If A changes how
  publishes are started (Actions instead of the Mac), the trigger must still fire.
