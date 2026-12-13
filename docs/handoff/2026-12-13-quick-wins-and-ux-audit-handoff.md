# Handoff: quick wins and stale statements, then a thorough UX audit — 2026-12-13

Lane **C** of three parallel sessions. Read `2026-12-13-coordination.md` first: you own most of
the app's components, `DESIGN.md`, `PRODUCT.md` and the roadmap this week; lane B owns the
privacy sentences, the CSP and the feedback link.

## The goal

1. **Tidy what's stale** in the docs and the app, fast, in a small first PR, so the other lanes
   build on true docs.
2. **Remove "Coming soon"** from the user-facing app: Andrew is about to start on those roadmap
   items, and a promise on the home screen ages badly.
3. **A thorough `/ux` audit and fix pass**, across phone, tablet and desktop, on real regions.
   The last full critique was 2026-11-29; since then: 80 regions, homes filters, "Why these
   areas?" layers, the "How the scores are made" explainer, change-your-mind, the overview map.

## Part 1: stale things found in the 2026-12-13 review (verify each; find more)

- `docs/roadmap/README.md`: says public transport is "Not yet", Europe "not researched", "no
  runtime third parties", and an order that has long been overtaken. Rewrite it as a current
  status + next phases, linking the three lanes' handoffs. The phases themselves: 04 driving
  accuracy (0.54 IoU vs 0.75 gate, untouched since Nov), 06 City Finder (designed, not built),
  07 hardening (partly done: check each item), 05 new regions (the queue is empty; research next).
- `PRODUCT.md`:
  - "Users" still lists only GB, NL and the first US states.
  - Operating Context's region paragraph has a garbled duplicate around Hong Kong (lines ~143–148:
    "Hong Kong (`/hk`: … (GHESI) nearest the drawn area first). **Italy** …" then Hong Kong again).
  - The whole Coverage section is one 90-line paragraph: make it a table or a pointer to
    `docs/DATA.md`.
  - Leave the Positioning privacy bullet to lane B.
- `README.md`, `docs/ARCHITECTURE.md`, `DESIGN.md`: check region counts, "coming soon", modes and
  anything else the last two weeks overtook.
- `COMING_SOON` in `app/src/intro.ts` lists "more countries, with Germany, France, Italy, Spain,
  Sweden and Norway next": all shipped.
- The stale agent worktree `.claude/worktrees/agent-a87b94f0165fd37ba` (check it has nothing
  unmerged, then remove it). (The 2026-12-13 handoffs are already on main.)

## Part 2: remove "Coming soon"

- `app/src/intro.ts` (`COMING_SOON`, its comment), `app/src/components/Intro.tsx` (the section),
  `InfoSheet.tsx` ("Coming soon" in How this works), their tests (`Intro.test.tsx`,
  `components.test.tsx`), e2e that look for it, and `PRODUCT.md`/`DESIGN.md` ("What the site is,
  on the first screen"; the "Coming soon" rule from Andrew's 2026-12-06 pitch).
- **Keep a way to give feedback**: today the mailto sits inside Coming soon. Leave one plain
  "Email feedback@homearea.info" line in How this works; lane B replaces it with an in-app form.
- **Not the same thing:** `comingSoon(manifest)` in `CommuteEditor.tsx` says which travel modes a
  region lacks (e.g. Northern Ireland has no timetables). That is a true statement about data,
  not a roadmap promise. Decide whether it reads as a promise; if so, reword to "not available
  here yet" rather than delete. Check with Andrew if unsure.
- Don't touch `PITCH.terms` ("No tracking."): lane B rewrites it.

Ship parts 1 and 2 as one or two small PRs first (`/shipit`). Tell the lead when the docs PR merges:
the other lanes wait for it before adding their own sections to `PRODUCT.md`.

## Part 3: the UX audit

- Use the `/ux` skill (it orchestrates Impeccable, the web-design guidelines and device tools).
  Read `PRODUCT.md`, `DESIGN.md` and `~/.claude/docs/LLM_UI_SMELLS.md` first.
- **The four personas** (`PRODUCT.md`): neighbourhood-first explorer, single-commute relocator,
  two-commute couple, family. Walk each one end to end, to an opened listing, in at least: GB
  (portal links), a US state (homes on our map), a non-English country (de or br), and one with
  thin data (nir: no timetables, no homes source). Plus the cross-cutting situations: a shared
  link opened cold, a returning visitor with a saved search.
- **Devices:** phone first (mobile is the primary device). Headless Playwright device profiles
  (iPhone, Pixel, iPad, desktop) against production or `npx vite` serving live data
  (`docs/sessions/2026-Q4/2026-12-08-reset-and-world-map.md`, "Headless checks"). **No visible
  browser windows without asking** (memory `no-popup-browsers`). Andrew's real Pixel 9 Pro is
  reachable with the `phone-adb` skill: ask him before using it.
- **Known small items to fold in:**
  - a "Why these areas?" mode label can sit over the target pin (add pin boxes to `avoid` in
    `placeEdgeLabels`); labels with many layers (3 places × modes) unchecked; phone layout of the
    labels checked only on the test region;
  - focus doesn't return to the opener when the explainer closes back to How this works or an
    edit sheet (`Sheet.tsx` captures `activeElement` at mount); `onSources` drops `back`;
  - the Saved tab has no Start again (unconfirmed with Andrew); homes filters have no "clear all";
  - Alaska's boroughs show without the state's name; two-finger trackpad scroll zooms the overview map.
- Constraints: one action colour (indigo) only for pressable things and the answer; every control
  ≥ 44 px (`app/e2e/mobile.spec.ts`); WCAG 2.2 AA; criteria are data-driven (`app/src/criteria.ts`).
- **Lane B's feedback entry point** lands during your audit: review its placement as part of the
  audit, and tell the lead rather than moving it unannounced.
- Output: the findings ranked (what a stranger would trip on first), screenshots per device kept
  in the session folder, fixes in small PRs, anything structural brought to Andrew as a choice
  (a mockup artifact worked well for "Why these areas?" on 2026-12-09).

## Done when

The docs describe the site as it is; no roadmap promise on the home screen; each persona can
reach an opened listing on a phone without a dead end in the four regions above; the audit's
findings are fixed or written up as decisions for Andrew; `DESIGN.md` updated; session record.

## First steps

1. `/start quick wins and ux audit` (worktree `../home-area-helper-ux`).
2. Message the lead your plan in a few lines.
3. Parts 1 and 2 first, merged; then the audit.
