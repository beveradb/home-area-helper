# "Why these areas?" shows how the answer was made — 2026-12-09

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PR #111 → 2.39.0, PR #112 → 2.39.1)   **Status:** done, live and checked on homearea.info

## Summary
Andrew asked whether the "Why these areas?" sheet could show how far you can travel by each
mode. He also asked whether opening it could turn on coloured layers that explain how the
combined answer was formed, with closing it putting them away again. I made a clickable mockup
(artifact https://claude.ai/artifact/Hviw23d3YdK6g5jQrWLyip). He approved it with one addition:
small labels with icons on each layer's edge. He then said "implement and /shipit then verify
/autonomous". Both PRs are merged and deployed, and were checked on production with a real Toronto search.

## What changed
- **Store** (`app/src/state/store.ts`):
  - `WhyLayers` is now `{ excluded, extent, hiddenReach: string[] }`. The old single `reach`
    flag is gone; `reachKey(target, mode)` is `"0:drive"`.
  - `openSheet({kind:"why"})` resets every layer to on (`allWhyLayers()`).
  - New `resultQuery(s)`: the query the shown result was computed for, parsed from `resultFor`.
- **`app/src/map/whyLayers.ts`** (new):
  - `reachLayers(result, query, manifest)` gives one layer per place × mode, with label
    "Drive · 20 min" (or "Drive to Work · 20 min" when there are several places) and a colour.
  - `howItsMade(...)` writes the sheet's opening sentence. It follows combine all/any, the
    extent, the ruled-out areas and the locale's "neighbourhood".
- **`app/src/map/edgeLabels.ts`** (new, pure, tested): `placeEdgeLabels(shapes, {width, height, box, avoid})`.
  - Works in screen pixels.
  - The k-th label is pulled in the k-th direction from the map centre: up first, then round the clock.
  - Each segment is clipped to the view (Liang–Barsky) and then sampled every 16 px.
  - It skips the sheet's rectangle and the boxes of labels already placed.
  - It ignores rings under 30% of the shape's biggest ring, so labels don't land on transit's
    station islands.
- **`MapView.tsx`**:
  - The layers draw only while `sheet.kind === "why"`; the extent outline also shows when the sheet is closed.
  - Reach: `modes-fill` at 16% opacity below the answer, and `modes-line` 2.5 px above it, coloured by `["get","c"]`.
  - Ruled out is a generated hatch image (`addImage("ruled-out")`) with an edge line above the answer.
  - While the sheet is open the answer drops to 45% and `result-edge` is hidden.
  - Labels are HTML markers (`.why-label`; text via a text node), placed again on moveend,
    on resize and on the next animation frame.
- **`MODE_COLOURS`** in `map/style.ts`: drive #B5470B, transit #155E54, train #0F6E8C, bus #946200,
  coach #6B4226, cycle #B03A7A, walk #3F7D20.
- **`WhySheet.tsx`**:
  - The opening sentence comes from `howItsMade`.
  - One checkbox row per reach layer, with a swatch in its colour (`.key-reach` uses `--c`).
  - The ruled-out swatch is hatched.
  - The extent row is named with `areaChip` ("Within 3 miles of X" / "In the map area").
  - The region-outline note moved to the end.
- **`App.tsx`**: the "Why these areas?" map pill hides while its sheet is open.
- **`Icon.tsx`**: `PATHS` is now exported, for the label icons.
- **Docs**: the DESIGN.md "Why these areas?" section, the Quiet Map rule and the do/don't list,
  plus the ARCHITECTURE.md map-drawing paragraph.
- **Tests**: `edgeLabels.test.ts`, `whyLayers.test.ts`, WhySheet tests in `components.test.tsx`
  and the e2e flow in `search.spec.ts`. Labels appear, toggle off, reset on reopen and are gone
  when the sheet closes; the extent row is named.

## Decisions & rationale
- **Colour per mode, not per layer index**, so orange always means driving. Muted colours,
  told apart by lightness as well as hue, and none near the action indigo or the ruled-out grey.
- **Edges are drawn above the see-through answer and fills below it.** This departs slightly
  from "answer on top of everything". On production the reach edges took on the blue beneath
  45% indigo, so they couldn't be told apart.
- **Opening always resets to all-on.** A fresh, complete explanation every time; per-layer
  choices don't persist.
- **The extent outline stays after closing.** It is the edge of the answer, which matches the old
  default. Its label is the chip text, because "Where you chose to look" confused Andrew: he read
  it as the reach outline.
- **Labels are not pressable** (`pointer-events: none`), so they never block map clicks
  ("why not here?").
- **Label times come from `resultQuery`**, not the live search, so they can't drift while a
  changed search re-runs. This came from the code review.

## Learnings / gotchas
- A public-transport reach is one central area plus many small islands round stations. Naive
  "furthest vertex" placement puts the label on an island far from anything meaningful.
- Sampling a segment's own length misses long sides when zoomed in, because both ends are off
  screen. Clip to the view first.
- The `edit` sheet is a `<dialog class="sheet">`: query `dialog.sheet[open]`, not `[role=dialog]`.
- The e2e test region has no basemap, so screenshots there show a blank blue ground. Check the
  look on production instead: there, a headless Playwright script run from `app/` (it needs
  `@playwright/test` from `node_modules`) drove `https://homearea.info/ca` with no window.
- The Canadian modes are named "Any public transport" and "Train, subway & streetcar". The e2e
  "Walk · 20 min" label depends on the test region's mode words.

## Open threads & next steps
- A label can sit over the target pin. In Toronto the transit label partly covered Union
  Station. Add the pins' screen boxes to `avoid` in `placeEdgeLabels`.
- The phone layout was checked only on the test region (labels stay above the sheet). Check it
  on a real region on a phone.
- With many layers (several places × modes) labels may not all fit; any that don't fit are
  dropped, never stacked. Worth a look with a 3-place search.

## Related docs
- DESIGN.md → "Why these areas?"; docs/ARCHITECTURE.md → Map drawing
- PR #111, PR #112; mockup artifact above
