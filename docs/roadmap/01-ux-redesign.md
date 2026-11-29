# Phase: UX redesign

**Status:** not started. Andrew (2026-11-29): "I'm not sure I like the new UX design very much."
Nothing specific has been said yet. **Start the session by asking what he dislikes and what he'd
like instead**, ideally showing two or three quick visual alternatives (the brainstorming skill's
visual companion is a good fit).

## What exists now (so you can describe it back)

- Layout: a 420 px left panel with a full-height map on desktop; on mobile the map is on top
  (46vh, sticky) and the form scrolls underneath.
- Visual identity: map-paper background `#F4F7F4`, survey-ink `#1B2A33` text, magenta `#B0306A`
  for targets and the primary button, Atkinson Hyperlegible Next (self-hosted), hatched result
  area with an ink outline, rust tint for areas the filters ruled out, a dashed line per mode.
- Flow: one target card ("Where do you need to get to?") → minutes per mode (dropdowns) →
  "Neighbourhood filters" (10 decile sliders, open by default) → "Distance limits" (collapsed) →
  "Show where I could live" → results (area, legend toggles, rent/buy form, portal buttons per
  area, copy link, save) → saved searches → map shading picker and "How this works".
- After the first search, any change re-runs automatically.
- Code: `app/src/App.tsx`, `app/src/components/*`, `app/src/styles.css`, `app/src/map/*`.

## Likely pain points worth raising with Andrew (guesses, not confirmed)

- The panel is long: 7 mode rows and 10 sliders before you reach the button.
- Ten deprivation sliders is a lot; most people want "overall" plus one or two domains.
- The results live below the form, so on a laptop you scroll away from the inputs to see them.
- Property portal buttons repeat per area (up to 3 shown, more behind a disclosure).
- No onboarding or example search (the 2019 site had a "demo query" link).
- The three criteria (commute, deprivation, walkability) aren't independent yet; see phase 03,
  which should shape the new information architecture.

## Constraints to keep

- No third-party runtime requests (fonts, map tiles and icons stay self-hosted). See CLAUDE.md.
- Accessibility: keyboard-reachable controls, labelled inputs, visible focus, reduced motion.
- Share-link format v2 (`#s=…`) and the 2019 link import must keep working; e2e tests cover both.
- Keep the e2e tests' accessible names in step, or update `app/e2e/*.spec.ts` deliberately.

## Done when

Andrew is happy with the look and flow on desktop and mobile, the e2e and component tests are
updated, and screenshots of the new design are added to the README.
