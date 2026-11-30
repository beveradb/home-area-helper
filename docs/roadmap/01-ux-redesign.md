# Phase: UX redesign

**Status:** built 2026-11-29 on branch `feat/sess-20261129-1845-ux-redesign` as "Guided
cards" (three questions, then a map and a card per named area). Andrew chose it from three
directions because it extends best to more countries and filters. Product record:
`PRODUCT.md`; brief and direction contract: `app/.impeccable/surfaces/src-app-tsx.md`; the
critique of the old UI: `docs/roadmap/01-ux-critique-2026-11-29.md`. The plan below is kept for history.

**Original status:** not started; next. Planned as its own session **on a more capable model (Fable)**,
using the `/ux` toolkit (Impeccable `init`/`document` → `critique` with personas → `shape` →
fixes → `polish`, plus `web-design-guidelines` and rendered checks at phone and desktop widths).

**What Andrew said (2026-11-29).** Asked what he dislikes, he picked all four guesses: the form
is too long, results sit below the form, the look and feel, and the flow / mental model. And:

> "generally i feel like we ought to take a step back and consider the hypothetical users who
> might try to use this, think about the varied real-world use cases and design the UX to be
> intuitive, low cognitive load / easy to use for all of them."

So: don't polish the current layout. Start from people and jobs, then design the flow.

**Users and use cases to start from** (a starting list for `impeccable init` / `critique`;
validate and extend it with Andrew):
- A renter relocating for a new job: one workplace, a commute limit, a rough budget; wants a
  shortlist of areas and portal alerts quickly. Probably no interest in deprivation domains.
- A couple with two workplaces (different modes): "near all of them", trade-offs between them.
- A family choosing a school catchment plus a commute: least-deprived or "education" domain,
  maybe walkability for the kids.
- Someone car-free who cares most about walkability: no commute target at all, "the most
  walkable parts of Leeds" (now possible: Where to look → Around a place + Walkability).
- Someone who already knows the town and wants to avoid the rough bits: deprivation only,
  across the map view.
- A returning user with a saved search or a shared link from a partner.
- Phone users throughout: house-hunting happens on phones, so treat mobile as primary (there's
  no traffic data for the site to say otherwise).

**Functional state the redesign must cover** (shipped 2026-11-29, minimal UI on purpose): any
mix of commute / walkability / deprivation; "Where to look" (around a place with a radius, or
the map view); search-wide filters; walkability map shading; extent outline and "ruled out by
your filters" layers. Components: `TargetCard`, `SearchArea`, `Neighbourhood`, `Results`,
`About` (shading picker), `MapView`.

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
