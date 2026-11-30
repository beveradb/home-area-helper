---
version: 1
slug: "src-app-tsx"
primary_target: "src/App.tsx"
related_targets: []
---

# Surface brief: the app (search flow, areas, saved)

**Scope and mode:** the whole app shell at `app/src/App.tsx`; Operate. Mobile primary (390x844), desktop as a left column plus map.

**Audience and job:** a UK house-hunter arriving cold gets from "what is this?" to named areas and a portal link by answering three plain questions. Returning users and shared links land on Areas.

**Chosen direction:** Guided cards (Andrew, 2026-11-29). He chose it because it extends best: more countries, more data-backed filters and preferences. So questions, chips and filters come from one criteria registry driven by the region manifest; a region question can precede step 1 when there is more than one region.

**Flow:** Step 1 "Is there somewhere you need to get to regularly?" (one place / two or more / no, just a good area; "See an example first"). Step 2: place + mode chips + minutes (default 30) per place, all/any for several; or town + visible radius. Step 3: neighbourhood (Walkability, Overall deprivation, Crime, Education up front in words; seven more behind "More detail"; skippable). Areas: map + a card per named area (walkability, journey time, Homes). First Homes tap asks rent/buy, beds, price once. Editing afterwards: chips open one question as a sheet; live recompute; no run button; Start again has undo. Bottom bar: Search, Areas, Saved. Info button for how it works and data sources.

**Map drawing:** answer = solid action indigo with white edge and area name (Andrew confirmed indigo). Everything else pale. Ruled-out and reach hidden behind "Show why", which carries its own key.

**Constraints:** share links v3/v2/2019, saved searches, portal links, CSP (self-hosted fonts), WCAG 2.2 AA, 44px targets, reduced motion.

**Unresolved:** in-site listings (future phase); public-transport modes (one line, "coming").

## Direction contract

THESIS: One question at a time, then the map answers in one colour. Refuses the settings-form-beside-a-map and the legend-dependent overlay stack.

OWN-WORLD: Warm tinted ground #fff1e6, white cards with 20-22px radii, ink #2a2233, secondary #6c6475, one action indigo #4338f0 used only for things you can press and for the answer areas. Nunito, rounded and heavy for questions (28px/800, 32px on desktop), 16-18px body. Step-1 options are full-width tinted rows with an indigo chevron (they advance, so there is no chosen state to show); chosen levels and modes are solid indigo. After the questions the Search tab is a list of summary rows, each opening its editor in a sheet that leaves the map in view.

STORY: The visitor understands it finds where they could live, believes it because the map colours named places within a second, and taps Homes on an area.

FIRST VIEWPORT: Phone: header with product name and "Step 1 of 3" plus a three-segment progress bar; one white card holding the question at 28px and three option rows that advance on tap (no Next on step 1: one tap fewer; step 2 has a full-width indigo Next, and step 3's primary says what it will show, "Show 14 areas"); an example card below with a picture of the app's own map; bottom bar Search / Areas / Saved. Result: chips row, map card with indigo areas, area cards with Homes buttons.

FORM: Guided cards, a dealt challenger (competitive) chosen over the assigned direction. seed:e2a0ac7fef1668d6. Signature move: the answer areas and the buttons share the one action colour, so "indigo means tap here" holds on the map too.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
