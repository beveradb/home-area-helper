# Change your mind anywhere, and one home screen: 2026-12-09

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #110 → 2.38.0, #115 → 2.39.2)   **Status:** done, both live and checked in production

## Summary
Andrew, on the Areas view in Canada, couldn't see how to start a new search in another city
or country. Two PRs came out of it:
1. **#110 (2.38.0):** a /ux pass over every surface for ways to go back, reset or change your
   mind, fixing each gap.
2. **#115 (2.39.2):** the intro (pitch, How it works, Coming soon) used to vanish for good once
   a visitor had seen an answer. Now it shows on the first screen every time, to everyone.

## What changed
**#110, ways back (2.38.0):**
- **Areas:** a "Start again" button beside Copy link and Save, shown whether or not anything
  matched. It calls the existing `clear()`, so a "Search cleared." notice with Undo appears.
  Before this, Start again lived only at the foot of the Search tab summary.
- **Step 1:** when the region was decided without asking (remembered, or from the address), a
  line "Looking in Canada." with a "Look somewhere else" link (`askRegion`). On phones the
  header region pill shows only a flag. There is a new `.link` style for text actions, 44 px tall.
- **Neighbourhood editor:** "Set all back to Any", shown once any criterion is set, with Undo.
- **Undo for anything that throws work away:**
  - `removeTarget` of a placed target shows "Removed X." Its Undo re-inserts only that target, so
    edits made since are kept.
  - `load(…, { undoable: true })` from SavedView and `loadExample` shows "Your search was
    replaced." The Undo is kept on the "Couldn't find…" notice too.
- **Area sheet:** closing it with an unplaced circle area while a target exists drops the area.
  This stops the dead "Within 3 miles of a place" chip.
- **DESIGN.md:** a new "Changing your mind" section lists every way back.

**#115, one home screen (2.39.2):**
- Removed the store's `intro` flag and `introSeen`/`markIntroSeen`/`INTRO_SEEN_KEY`
  (`app/src/intro.ts`). `homearea.introSeen` is no longer read or written. "Clear and start
  again" still removes it with every other `homearea.` key.
- `StepFlow`:
  - **The pitch** shows on the very first question of the flow. That is "Where are you looking?"
    when it's asked (`asking`), otherwise step 1 when `!wizard.region` (a direct `/ca`, or Start
    again with a remembered region).
  - **How it works and Coming soon** show on `asking || step === 1`.
  - **The likeliest region's example** shows whenever the region is asked within the questions.
- `RegionStep`'s short lede now depends only on being inside the questions (`wizard.active`).
- PRODUCT.md and DESIGN.md were updated. The old "never again" e2e and unit tests were rewritten.

## Decisions & rationale
- **Every view has a way back, and any loss offers Undo** (Andrew). The memory is
  `homearea-change-your-mind`; the list is in DESIGN.md "Changing your mind".
- **Start again still does not re-ask the region** ("1 of 3"). `regions.test.ts` records this as
  an earlier decision, so it was kept. Region changes go through the header pill or step 1's
  "Look somewhere else". Andrew was told and didn't object.
- **The intro shows every time, to everyone.** Andrew's reasons:
  - there should be one consistent home screen;
  - demoing from his own browser shouldn't need "Clear and start again";
  - a returning visitor may need the reminder.

  He rejected a "short version" for returning users. Mid-turn he added that the pitch shouldn't
  repeat after a country is picked: How it works covers the same ground.

## Learnings / gotchas
- **Notices never expire.** An Undo can fire long after other edits, so restore only what was
  removed, never a whole-search snapshot. The local review caught this.
- **`load(…, { run: true })` in component tests** hits the mocked worker, whose `run` returns
  undefined, and throws an unhandled error after the test. It passed locally but failed CI.
  Stub `useApp.setState({ run: async () => {} })` and restore it with `onTestFinished`.
- **Showing the example button** on the region question in more cases breaks tests that list
  every button. Filter by `.option` or `.example`.
- **Main moves fast** (other sessions ship countries in parallel). Check `app/package.json`
  before bumping: this PR went 2.39.1 → 2.39.2, not 2.38.1.
- **Playwright's mobile project only matches `mobile.spec.ts`.** For a one-off phone screenshot,
  temporarily widen `testMatch` or use a standalone node script with `devices["Pixel 7"]`.

## Open threads & next steps
- The Saved tab has no Start again. Start again is on Search and Areas, and the header region
  pill is on every view. That seemed enough, but it's unconfirmed with Andrew.
- Homes filters have per-filter remove chips but no "clear all". This was left alone because the
  defaults (students and bait hidden) are meaningful.
- This was a focused /ux pass (ways back) only. No full Impeccable critique or audit was run.

## Related docs
- DESIGN.md: "Changing your mind" and "What the site is, on the first screen".
- PRODUCT.md: Operating Context (the first-screen rule).
- docs/sessions/2026-Q4/2026-12-09-france-spain-germany.md (the parallel work on main).
