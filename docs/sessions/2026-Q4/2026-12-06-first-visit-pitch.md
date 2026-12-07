# First visit says what the site is — 2026-12-06 (shipped 2026-12-07)

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 213f028 (PR #73)   **Status:** done, live (app 2.20.0)

## Summary
Andrew: the site didn't say what it is for, who it serves or why to try it; a new visitor saw
only "Where are you looking?" and a list of countries. Using `/ux` (Impeccable `shape`, then
build), the first screen now carries a pitch, how it works and what's coming, on the same
screen as the first question. Shipped with `/shipit`: CI, deploy and post-deploy live checks
passed; the live first screen was checked at phone size.

## Andrew's decisions (2026-12-06)
- **Placement:** on the same screen as the first question (pitch above, how-it-works below).
  Not a separate welcome screen, not only in the desktop map pane.
- **The audience must be named:** "anyone who is looking for a place to rent or buy". He
  rejected a first round of headlines for not making that obvious.
- **Headline chosen:** "Looking for a place to rent or buy? Find the right area first."
- **A key selling point, his words:** "being able to filter out the rough areas / only choose
  places in the good parts of town". The pitch says "leave out the rough parts of town".
- **Roadmap on show:** "include everything on the roadmap as we'll be shipping fast"; public
  transport was being built in a parallel session. Shown under "Coming soon", never as working.
- Future direction he mentioned: user profiles with server-side polling and automated email
  alerts when a home meeting all of a user's criteria is listed.

## What changed (PR #73)
- `app/src/intro.ts`: all the words (`PITCH`, `HOW_IT_WORKS`, `COMING_SOON`) and the
  `homearea.introSeen` localStorage flag. `app/src/components/Intro.tsx`: `Pitch`,
  `HowItWorks`, `ComingSoon`.
- `StepFlow.tsx`: on the first screen (the region question, or step 1 at a region's address)
  while `intro` is true: pitch above the progress bar; how it works, the example card and
  coming soon below the question card. Before a region is chosen the example is the likeliest
  region's (time-zone guess) and pressing it calls the new store action `showExample(id)`
  (enter the region, open its example).
- Store: `intro` flag, true until an answer has been seen (`finishWizard` or `load` set the
  flag); it never returns after Start again or on later visits.
- `InfoSheet.tsx`: opens with the same sentence and lists Coming soon; new `AboutSheet` so the
  info button works before a region is chosen (it used to do nothing there).
- `index.html`: title, description (it still said "Great Britain and South Carolina"), Open
  Graph tags; `app/public/share.jpg` (1200x630, cropped from `docs/images/areas-desktop.jpg`).
- Docs: DESIGN.md ("What the site is, on a first visit"), PRODUCT.md (also corrected: the
  Netherlands has Funda links and homes), README first line, `assets/README.md`.
- Tests: `Intro.test.tsx` (8 unit tests, including one that the words use nothing Britain and
  America spell differently); a first-visit journey in `e2e/region.spec.ts`. 490 unit and 48
  e2e passed.

## Learnings / gotchas
- **Words shown before a region is chosen must be spelling-neutral** ("area", "part of town",
  not "neighbourhood"). A unit test enforces it for `intro.ts`.
- **Privacy line:** "Your search stays in your browser" is not always true (Show homes sends
  the area to the listings service). CodeRabbit caught it; the line is "Free. No sign-up. No
  tracking."
- **`gh` account:** in a plain shell `gh` is the Life360 account and `gh pr merge` is refused
  ("Enterprise Managed User"). The repo's own `.envrc` has no `source_up`, so the parent's
  `GH_TOKEN` is not loaded inside the repo. What worked:
  `direnv exec /Users/andrew/Projects/beveradb gh pr merge …`. Adding `source_up` to the
  repo's `.envrc` would fix it (not done; Andrew's file).
- Local screenshots without Playwright windows: `PORT=8811 node e2e/serve-data.mjs`,
  `VITE_DATA_URL=http://localhost:8811 npx vite --port 4399`, then Impeccable's `shot`
  (ports chosen to stay clear of the e2e ports another session may hold).

## Open threads & next steps
- **When public transport ships:** in `app/src/intro.ts`, delete its line from `COMING_SOON`
  and add it to step 1 of `HOW_IT_WORKS` (now "on foot, by bike or by car"). Same for each
  other roadmap item as it ships.
- **Not checked on production:** pressing "See an example first" on the region screen (unit
  tested; the e2e data has no example to open).
- Skipped: Impeccable `audit` and `web-design-guidelines` passes on the new blocks; separate
  `/test-review` and `/docs-review` passes.
- `.impeccable/design.json` is stale against DESIGN.md (Impeccable reported it; `document`
  would refresh it).
- `share.jpg` comes from the GB-only README screenshot; retake both when the look changes.

## Related docs
- `DESIGN.md` ("What the site is, on a first visit"), `PRODUCT.md` (Operating Context)
- Memory: `homearea-first-visit-pitch`
- Parallel sessions the same day: `2026-12-06-listings-transports.md`, and public transport
  (worktree `home-area-helper-public-transport`)
