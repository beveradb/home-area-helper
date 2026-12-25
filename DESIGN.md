---
name: Home Area Helper
description: Answer three plain questions, then the map shows where you could live in one colour.
colors:
  action: "#4338f0"
  action-press: "#3329c9"
  action-soft: "#e9e7ff"
  ground: "#fff1e6"
  tint: "#fbe6d4"
  card: "#ffffff"
  rule: "#efd9c6"
  ink: "#2a2233"
  ink-2: "#6c6475"
  field: "#8a7f8e"
  warn: "#8a4b00"
  error: "#a3182a"
typography:
  t5:
    fontFamily: "Nunito Variable, Nunito, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 800
    lineHeight: 1.15
    letterSpacing: "-0.01em"
  t4:
    fontFamily: "Nunito Variable, Nunito, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 800
    lineHeight: 1.2
  t3:
    fontFamily: "Nunito Variable, Nunito, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    lineHeight: 1.45
  t2:
    fontFamily: "Nunito Variable, Nunito, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
  t1:
    fontFamily: "Nunito Variable, Nunito, system-ui, sans-serif"
    fontSize: "0.9rem"
    fontWeight: 400
    lineHeight: 1.45
rounded:
  r-card: "22px"
  r-ctl: "16px"
components:
  button:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r-ctl}"
    padding: "0 1.1rem"
    height: "48px"
  button-primary:
    backgroundColor: "{colors.action}"
    textColor: "{colors.card}"
    rounded: "{rounded.r-ctl}"
    padding: "0 1.1rem"
    height: "48px"
  button-primary-hover:
    backgroundColor: "{colors.action-press}"
    textColor: "{colors.card}"
  button-primary-wide:
    backgroundColor: "{colors.action}"
    textColor: "{colors.card}"
    typography: "{typography.t3}"
    rounded: "{rounded.r-ctl}"
    height: "54px"
    width: "100%"
  button-quiet:
    textColor: "{colors.ink-2}"
    rounded: "{rounded.r-ctl}"
    height: "48px"
  icon-button:
    textColor: "{colors.ink-2}"
    rounded: "50%"
    size: "44px"
  icon-button-hover:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.ink}"
  option-row:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink}"
    typography: "{typography.t3}"
    rounded: "{rounded.r-ctl}"
    padding: "0.7rem 1rem"
    height: "66px"
  option-row-hover:
    backgroundColor: "{colors.action-soft}"
  pill:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink}"
    rounded: "999px"
    padding: "0 1rem"
    height: "46px"
  pill-checked:
    backgroundColor: "{colors.action}"
    textColor: "{colors.card}"
  chip:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    typography: "{typography.t1}"
    rounded: "999px"
    padding: "0 0.95rem"
    height: "44px"
  chip-hover:
    backgroundColor: "{colors.action-soft}"
  card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r-card}"
    padding: "1.25rem 1.15rem"
  area-card:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "20px"
    padding: "0.5rem 0.75rem 0.5rem 0.5rem"
  text-field:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "14px"
    padding: "0 0.85rem"
    height: "48px"
  tab-bar:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink-2}"
    typography: "{typography.t1}"
    height: "72px"
---

# Design System: Home Area Helper

## Overview

**Creative North Star: "Guided cards"**

Home Area Helper asks one question at a time on a white card that sits on a warm peach ground, then answers on a map in a single colour. The surface is a friendly consumer app: rounded Nunito, heavy for questions, large soft-cornered cards, big finger-sized controls, and very little else. It is built for a house-hunter on a phone who arrives knowing nothing about the tool, so every screen has one obvious next thing to press.

The whole system hangs on one idea: indigo means "you can press this". Buttons, links, chosen options and the areas the map found all share that one colour, and nothing else on screen competes with it. The map is kept pale so the answer is the only strong colour on it. Layers that explain the answer (what was ruled out, how far each way of travelling reaches, shading by a measure) appear only while someone has "Why these areas?" open, and each arrives with its own key.

On a desktop the same cards sit in a 440 px column on the left and the map fills the rest. Nothing is redesigned for the wider screen; it is the phone layout with the map always in view.

**Key Characteristics:**
- One question per card; the first step has no Next button, the options themselves move you on.
- One action colour, shared by controls and by the answer areas on the map.
- A pale, warm map; explanatory layers show only while "Why these areas?" is open, and carry their own key.
- A five-step type scale in one family, Nunito, self-hosted.
- Every control outside the map is at least 44 px in both directions.
- Plain English in the region’s own spelling (British for Great Britain, American for the USA). No jargon without an explanation next to it.
- Light theme only. There is no dark mode in the build.
- No third-party requests: fonts, icons, map tiles and map glyphs are all self-hosted. Two exceptions: homes on the map, and only once someone asks for them; and cookieless visit counters on homearea.info only (Cloudflare Web Analytics, GoatCounter), which count visits and never what anyone searches for (`docs/ANALYTICS.md`).

## Colors

A warm peach ground, white cards, plum-black ink and a single saturated indigo. Every shadow and scrim is the ink colour at low opacity, so nothing on the page is neutral grey.

### Primary
- **Action Indigo** (`action`): the fill of primary buttons, checked pills and scale cells, the tab you are on, link text, the chevrons and pencils on rows that open something, the 3 px focus ring, the 3 px ring round a selected area card, checkbox and caret colour, and the answer areas on the map. The map reads the same value from `ACTION` in `app/src/map/style.ts`; the two must change together.
- **Indigo Pressed** (`action-press`): hover on a primary button, and on a region in the overview map (below). Nothing else.
- **Indigo Wash** (`action-soft`): hover behind anything pressable that is not already indigo: option rows, summary rows, chips, unchecked pills and scale cells, the highlighted place suggestion.

### Neutral
- **Warm Ground** (`ground`): the page. Also the resting fill of controls that sit on a white card: option rows, unchecked pills, the track of a scale. It is the browser `theme-color` too.
- **Peach Tint** (`tint`): the resting fill of an ordinary (secondary) button, and the hover disc behind an icon button.
- **Card White** (`card`): cards, sheets, the tab bar, chips, text fields, and the pills that float on the map. Most rules in the stylesheet write this as a literal `#fff` rather than the token.
- **Peach Rule** (`rule`): the 1 px hairline round every card, dividers between summary rows, and the unfilled segments of the step progress bar.
- **Plum Ink** (`ink`): all primary text. Also the fill of the three things that report rather than ask: the filled progress segments, the undo notice bar and the "Updating…" pill on the map, plus map pins and the selected area label.
- **Soft Ink** (`ink-2`): secondary text (ledes, hints, the small line under a label), idle tabs, icon buttons and quiet buttons. 5.1:1 on the ground, 5.65:1 on white.
- **Field Grey** (`field`): the 2 px border of text fields and selects, and the inset outline of an "add" chip. 3.8:1 on white, so it works as a control boundary but not as text.

### Tertiary
- **Warning Amber** (`warn`): a hint that needs attention ("Driving times are estimates", a measure a nation does not publish). Text only, weight 600.
- **Error Red** (`error`): a failed load. Text only, weight 700.

### Map colours
These live in `app/src/map/style.ts`, not in the stylesheet.
- **The answer:** `ACTION` at 85% opacity (95% for the selected area, 30% while a new answer is being worked out), with a white edge 2.5 px wide (4 px when selected).
- **The base map:** the Protomaps "light" flavour with land `#FBF4EC`, water `#C9DDEA` and parks `#E4ECD9` / `#DCE7D0`. Deliberately pale and warm.
- **Ruled out** (`RULED_OUT`, the same value as Field Grey): a 30% fill. Never louder than the answer.
- **Travel reach and search extent:** `INK` dashed and dotted lines (2 px at 75%, 1.5 px at 70%). No fill.
- **Shading by a measure:** `DECILE_COLOURS`, ten steps from rust `#8C2D04` (worst) through pale to deep teal `#155E54` (best), at 55%; `WALK_COLOURS`, nine steps from `#EEF2F7` to deep blue `#14437C`, at 60%.

### Named Rules
**The One Action Colour Rule.** Indigo marks only things you can press. That includes the answer areas on the map, which are tappable and share the colour through `ACTION` in `map/style.ts`. Never use indigo for decoration, headings, progress, status or illustration. If it is indigo and nothing happens when you tap it, it is a bug. A home's pin is pressable too, but it sits on the answer, where solid indigo would disappear: so it is a white pill with a 2 px indigo edge, and turns solid indigo only when it is the chosen one.

**The Quiet Map Rule.** The answer is the only strong colour on the map by default. Ruled-out patches and travel reach are drawn only while "Why these areas?" is open, whole-map shading only once chosen there, and that sheet shows a swatch or a ramp for each one, so no layer ever appears without its key. (Two things are on from the start. The region itself: its outline as a quiet ink line at 60%, fading out by zoom 10, so a map with no answer yet still says where the region is. Nothing outside it is dimmed: a state's map reaches 30 miles past its line and an answer can be there (Andrew, 2026-12-05). Its key is a row in "Why these areas?" (`map/regionOutline.ts`, one small bundled file per region in `app/src/data/outlines/`, made by `pipeline/scripts/make_overview_map.py`). And the dotted outline of a "where to look" limit, when the search has one.) Homes are a layer of the same kind: nothing is drawn until someone presses "Show homes" for an area, the pins are white so the answer stays the only strong colour, and their key is the source's credit ("Listings via Redfin"), which is on the map for as long as a home is.

**The Ink Reports Rule.** Solid ink blocks are for things that tell you something and ask nothing: progress, the undo notice, "Updating…" and "Finding homes…", the pins of the places you travel to. Controls are never solid ink, which is why a home's pin is not.

## Typography

**Display Font:** Nunito Variable (with Nunito, system-ui, sans-serif)
**Body Font:** the same family
**Label/Mono Font:** none

**Character:** One rounded, friendly family doing every job, with weight carrying the hierarchy. Heavy and slightly tightened for questions, regular for reading. The font is the `@fontsource-variable/nunito` package, imported in `app/src/main.tsx` and served from the app's own origin.

### Hierarchy
The scale has five steps, declared as `--t1` to `--t5`. The base line height is 1.45.

- **t5, the question** (800, line height 1.15, tracking -0.01em, balanced wrapping): the heading of a question card. One per card. The step itself grows to 2rem at 900 px and wider (`--t5` is redefined in the desktop media query), so it is still one step, not a sixth size.
- **t4, the title** (800, line height 1.2): the title of a view ("14 areas match", "Your search") and of a sheet.
- **t3, the label** (700 or 800): field labels and legends at 700; sub-headings, option rows, area names and the label of a full-width button at 800; summary rows at 700.
- **t2, the body** (400): reading text, ledes, text in fields, the product name in the top bar (800) and ordinary button labels (800). Ledes are capped at 60ch, hints and sheet paragraphs at 65ch.
- **t1, the small line** (400, 600 or 700): hints at 400; the second line under a label and warnings at 600; chips, tabs, scale cells and the step count at 700.

Numbers that change or line up (the area count on the tab, scale cells, the figures in a map popup) use tabular numerals.

Text drawn on the map itself sits outside the scale because it has to stay small against the tiles: area labels are 13 px and pins (the places you travel to, and homes) 12 px, both at 800, and the attribution, the listings credit and the scale bar are 11 px at 600.

### Named Rules
**The Five Steps Rule.** Type in the interface uses `--t1` to `--t5` and nothing between. A new size is a decision about the scale, not about one screen.

**The 800 Rule.** Weight 800 is for a question, a title, a name, or the words on something you press. Labels, legends, chips and tabs are 700. Supporting small lines are 600. Reading text is 400. Never set a paragraph or a hint in 800.

## Layout

The phone is the primary layout. The shell is a single column: a top bar with the product name, the step count during the questions and an info button (plus a back chevron at its left edge on every question that has one before it); then the panel of cards; and a fixed tab bar at the bottom (72 px plus the safe-area inset) with Search, Areas and Saved. The panel has a 0.875rem side gutter and cards stack with a 0.75rem gap. Inside a card the padding is 1.25rem by 1.15rem and items are 1rem apart.

Spacing is written directly in rem; there are no spacing tokens. The values that recur are 0.35rem (text inset to line up with card edges), 0.5rem and 0.6rem (between small controls), 0.75rem (between cards), 0.875rem (the page gutter), 1rem (inside cards) and 1.15 to 1.25rem (card and sheet padding).

Where the map appears on a phone:
- Step 1: no map. The question has the screen to itself, apart from the first-visit words round it (below).
- Steps 2 and 3: once there is an answer or one is being worked out, the map joins above the question at 28dvh (at least 170 px).
- Areas: the map is a rounded card stuck to the top of the screen at 42dvh (at least 240 px), with the search as a row of chips above it and a card per area scrolling beneath.
- Search after the questions: the same 28dvh strip above the summary whenever there is an answer, so an edit sheet opened from a row still has the map behind it.
- Saved: no map.

On the phone Search view the strip is a preview only: the "Why these areas?" pill, the zoom buttons and the scale bar are hidden there and appear on the Areas view.

The primary button on steps 2 and 3 sticks just above the tab bar, with a short fade of the ground colour behind it. It is the only thing in that bar; going back is the chevron in the header.

At 900 px and wider the shell becomes a two-column grid: a 440 px column holding the top bar, notice, chips, panel and tab bar, and the map filling everything to its right as one rounded card with a 0.875rem margin. The panel scrolls inside its column; the page does not. 900 px is the only breakpoint, and the map code uses the same number for its fitting padding.

### Named Rules
**The 44 Rule.** Every button, link, select and input outside the map is at least 44 px wide and 44 px tall. `app/e2e/mobile.spec.ts` measures every visible control on the Areas screen and fails on anything smaller. In practice controls are larger: 48 px buttons and fields, 54 px full-width buttons, 46 px pills, 66 px option rows, 64 px summary rows.

**The Map Is The Answer Rule.** Once there is an answer, an editing surface must not cover all of it. On a phone, inputs sit below or over the lower part of the map; on a desktop they stay in the left column. With homes showing the rule is stricter: the Homes sheet on a phone is only as tall as its count and three buttons, so it clears the whole map and no pin is ever under it (`app/e2e/mobile.spec.ts` measures this).

## Elevation & Depth

Mostly flat. Cards are separated from the ground by a 1 px hairline and the faintest lift; real shadows are kept for things that float over other content: the map card, the tab bar, pills on the map, and sheets. Every shadow is Plum Ink (`rgba(42, 34, 51, …)`) at low opacity, never black.

### Shadow Vocabulary
- **Card edge** (`box-shadow: 0 0 0 1px var(--rule), 0 2px 6px -3px rgba(42, 34, 51, 0.18)`): question cards, the summary list, the example card, area cards. Secondary buttons that sit directly on the ground take only the 1 px ring.
- **Map card** (`box-shadow: 0 6px 18px -10px rgba(42, 34, 51, 0.35)`): the sticky map on the phone Areas view. No shadow on desktop.
- **Tab bar** (`box-shadow: 0 -6px 18px -12px rgba(42, 34, 51, 0.35)`): phone only.
- **On the map** (`box-shadow: 0 2px 8px -2px rgba(42, 34, 51, 0.35)`): the "Why these areas?" pill and the zoom-in prompt. Area labels use `0 1px 4px rgba(42, 34, 51, 0.35)` and pins, homes included, `0 2px 6px rgba(42, 34, 51, 0.4)`.
- **Edit sheet** (`box-shadow: 0 -8px 30px -8px rgba(42, 34, 51, 0.45)` on a phone, `0 10px 40px -10px rgba(42, 34, 51, 0.5)` on desktop): the shadow stands in for the scrim the sheet does not have.
- **Selected** (`box-shadow: 0 0 0 3px var(--action)`): the ring round the chosen area card, replacing its card edge.
- **Scrim** (`rgba(42, 34, 51, 0.5)`): behind modal sheets only.

### Named Rules
**The Hairline First Rule.** A surface that sits in the flow gets the card edge and nothing more. A heavier shadow means "this is floating over something".

## Shapes

Everything is rounded and nothing is sharp. Cards, sheets, the map and the top corners of the tab bar use the large card radius (22 px, `--r-card`); area cards are a touch tighter at 20 px. Buttons, option rows and the notice bar use the control radius (16 px, `--r-ctl`). Text fields, selects and the suggestion list use 14 px, written as a literal. Anything small and self-contained is a full pill (999 px): chips, mode and choice pills, labels and status pills on the map. Icon buttons are circles.

Borders are rare. Cards have a hairline ring, not a border. The only true borders are the 2 px Field Grey outline of a text field (which turns indigo on focus) and the 2 px ink outline of the open suggestion list.

Focus is a 3 px indigo outline, 2 px clear of the control.

Icons are one authored set in `app/src/components/Icon.tsx`: a 24 px grid, 2 px strokes with round caps and joins, no fills, drawn in the current text colour, shown at 18 to 24 px. They are inline SVG, always hidden from assistive technology, and always beside words or inside a labelled button.

Flags are the one full-colour picture in the interface, and they only ever mean a region: its row in "Where are you looking?" (36 px wide), the region button in the header, the "Found in…" label in the place search and "Showing" in How this works (21 px). A flag is drawn in `app/src/components/Flag.tsx` (no flag set or CDN), always 3:2 with a 3 to 4 px radius and an ink hairline, always beside the region's name (it helps the eye find the region; the name says which one) and hidden from assistive technology. A country region uses its national flag, a state its state flag. A region without a flag simply shows its name.

## Components

Controls are big, soft and obvious. A control's resting state is a quiet warm fill; indigo arrives when it is the main action or when it is chosen.

### Buttons
- **Shape:** softly rounded (16 px), at least 48 px tall, 1.1rem side padding, weight 800, no border.
- **Primary:** Action Indigo with white text. One per card or sheet at most. On steps 2 and 3 it is full width (54 px, t3). Step 2 says "Next"; the last step says what pressing it will show: "Show 14 areas", or "Working it out…" while the answer is in progress. The portal links in the Homes sheet are full-width primaries stacked in one column at every width.
- **Secondary:** Peach Tint with ink text on a card; white with the hairline ring when it sits straight on the ground.
- **Quiet:** no fill, Soft Ink text. For Start again under Your search and the Done of a modal sheet. On the Areas view, Start again is a secondary beside Copy link and Save.
- **Text action:** a bold indigo word or two inside a sentence, 44 px tall (`.link`), such as "Look somewhere else" on step 1.
- **Icon button:** a 44 px circle, Soft Ink icon, Peach Tint disc on hover. Always has an accessible name.
- **Hover / Press / Disabled:** primary darkens to Indigo Pressed; every button shrinks to 98% while pressed (0.12 s ease-out); disabled is a flat `#efe6de` with `#7b7382` text, and a line of help says what is missing.

### Option rows
The answers to “Where are you looking?” and to step 1: full-width rows (at least 66 px) in the ground colour on the white card, a t3/800 label with a small line beneath, and an indigo chevron on the right. Tapping one moves to the next step, so there is no Next button on these cards and no chosen state to show. Hover washes the row in Indigo Wash.

### Pills and scales
- **Pill:** a 46 px full pill in the ground colour, weight 700, wrapping a real radio or checkbox that fills it invisibly. Checked is solid indigo with white text. Used for travel modes (with an icon), near all / near any, rent / buy.
- **Scale:** how an ordered choice is shown. A single track in the ground colour (16 px radius, 3 px inset) with equal cells at least 44 px tall holding the shortest form of each level in t1/700 ("Any", "50+", "70+" for walkability; "Top 70%", "Top half", "Top 30%", "Top 10%" for Great Britain’s deprivation measures; "Not top 30%", "Lower half", "Lowest 30%", "Lowest 10%" for South Carolina’s economic hardship). The chosen cell is solid indigo. The level is spelled out in words beside the name ("Very walkable", "Better half", "Lower half"), and captions under the track name its two ends.

### Getting to the station
Under the ways of travelling, only while a train, coach or any public transport is ticked: one labelled select, "Getting to the station", with "On foot", "By bike, up to 20 min" and "By car, up to 30 min" (the limits come from the engine). Choosing a ride adds a t1 hint on what the time limit covers and what we can't know. The chip ends ", plus a drive to the station", and "Why not here?" says the time is "not counting a drive to the station".

### Chips
The search, restated above the map on the Areas view as a single scrolling row: white 44 px pills, t1/700, one per choice ("30 min cycle to Leeds", "Very walkable, Deprivation: better half"; in South Carolina "20 min bike ride to College of Charleston", "Very walkable, Hardship: lower half"). Each opens its editor in a sheet. "Add" chips have no fill, a 2 px Field Grey inset outline, indigo text and a plus icon.

### Cards / Containers
- **Question card:** white, 22 px radius, card edge, 1.25rem by 1.15rem padding. Holds one question (t5) and its controls.
- **Summary list:** the Search tab after the questions. One white card of rows divided by hairlines; each row is a small Soft Ink label over the value in t3/700 with an indigo pencil, and opens that choice in an edit sheet.
- **Area card:** white, 20 px radius. On the left a large pressable block with the area name (t3/800; from the places in it, "Headingley & Hyde Park"; an area of 250 km² or more that takes in two or more towns is named after what it surrounds, "Around Belfast", or else its biggest town, because naming 577 square miles after Holywood misleads, `areaNames.ts`) and two fixed small lines of facts, the journey first ("from 11 min by bike"; with several places each keeps its "from": "from 11 min by bike to Leeds station, from 20 min by car to WF3 1EB") and then "walkability 85 · 5.4 sq miles", so no line can end on a separator (a huge area named "Around …" adds a third, its biggest towns: "Includes Saintfield, Holywood and Carryduff"); pressing it selects the area on the map; on the right a primary "Homes" button. A region with no property site to hand an area to has no Homes button: the pressable block fills the card, with the same 0.5rem inset on both sides. The selected card swaps its edge for the 3 px indigo ring.
- **Example card:** a capture of the app's own phone map, cropped to 16:7 with `object-fit: cover`, over an indigo "See an example first" line; the whole card is one button.
- **Why not here?:** an `edit` sheet (no scrim, the map stays usable) with a place search at the top, the spot's name in t3/800, a one-line verdict, then one row per part of the search: missed first (a warn-coloured ✕ in a peach disc, the text in 700), then met (an ink ✓ in a tint disc), then plain facts the search didn't ask about in Soft Ink. The spot on the map is an ink ring with a white halo: it reports, so it is ink, not indigo. A looked-up spot brings the map to it (zoom 14 at least); closing the sheet takes the map back to the answer as it was, unless the person moved the map meanwhile (a spot zoomed into can leave the whole view one colour, with nothing round it).
- **Notice:** a solid ink bar with white text, a white Undo button and a white close icon. Appears for anything that can be undone.

### Changing your mind
Every choice can be taken back from where the person is, and anything that throws work away offers Undo in the notice:
- **Start again** clears the search and returns to step 1: under Your search (Search tab) and under the answer (Areas view, beside Copy link and Save, whether or not anything matched).
- **Another region:** the region pill in the header on every screen; step 1 also says "Looking in Canada." with "Look somewhere else" when the region was decided without asking (on phones the pill shows only the flag).
- **The questions:** the back arrow returns to the question before; Escape or Close leaves any sheet.
- **Neighbourhood:** "Set all back to Any" appears once any criterion is set, with Undo.
- **Places:** removing a chosen place says "Removed Station." with Undo; "+ Area" closed without a place leaves no limit behind.
- **Saved searches and the example** replace an answered search with "Your search was replaced." and Undo.

### Inputs / Fields
- **Style:** white, 2 px Field Grey border, 14 px radius, 48 px tall. The label sits above in t3/700; a hint in t1 below.
- **Focus:** the border turns indigo with the indigo outline tight against it.
- **Place search:** a text field with a suggestion list in a white box with a 2 px ink border; rows are at least 48 px, the highlighted one washed in Indigo Wash.
- **Checkbox:** a 22 px native box tinted indigo, inside a label row at least 44 px tall.
- **Error / Disabled:** errors are a line of red or amber text next to the control, never a red border.

### Navigation
A white tab bar with three tabs, each an icon (24 px) over a t1/700 label: Search, Areas, Saved. The current tab is indigo, the others Soft Ink. The Areas tab carries the count of matching areas. Fixed to the bottom on a phone with rounded top corners; at the foot of the left column on desktop.

During the first-visit questions the top bar shows "Step 2 of 3" and a three-segment progress bar (6 px tall, filled segments in ink) sits above the card. On steps 2 and 3 a back chevron (an icon button) sits before the product name; there is no Back button in the page.

**The answer first** (2026-12-25). On the Areas view the area cards come straight after the count; "Check a place" and "Compare the towns within this journey" follow them. Above the cards, on a phone, they pushed every Homes button out of sight. For the same reason the phone's Homes sheet in a region with property-site links only asks rent or buy, folds the filters and shows the links, as it does with Show homes elsewhere. A search that couldn't load says so in our words and offers "Try again" first.

**Every place we cover**, folded at the foot of the first screen: a plain link to each region's page. For people it is an index; for search engines it is the only way to them, since the region question's rows are buttons.

**What the site is, on the first screen** (Andrew, 2026-12-06: "it's not obvious what purpose the site serves, who it serves, why people might want to try using it"; 2026-12-09: every time, for everyone, so the site has one home screen; and the pitch only on the very first question, since once a country has been picked How it works says the same). The first screen, whichever question that is ("Where are you looking?", or step 1 when the address names a region), carries two blocks of plain text on the ground, round the question card and never in cards of their own, so the question's rows stay the one thing to press and no extra tap comes before the first question (`components/Intro.tsx`, the words in `app/src/intro.ts`):
- **The pitch**, above the progress bar: one t5 heading in two lines, who it is for as the question they'd say yes to and then the idea ("Looking for a place to rent or buy?" / "Find the right area first."), a Soft Ink paragraph of how, capped at 60ch, and a t1/700 ink line of terms ("Free. No sign-up. No tracking."). The "rough parts of town" are named in it: leaving them out is a main reason to use the site (Andrew, 2026-12-06). With the pitch above it, the card's own lede drops what the pitch has said.
- **How it works**, below the card: a t3/800 heading and three numbered steps (say what matters, see every area that fits, find homes there), each a t2/800 title over a t1 Soft Ink line. The numbers are 1.85rem ink discs: they report an order and ask nothing (the Ink Reports Rule). Then the example card; before a region is chosen it is the likeliest region's, and pressing it enters that region and opens its example.

No roadmap on the first screen or anywhere in the app (2026-12-13, as Andrew starts on those items; replacing the "Coming soon" list of 2026-12-06): a promise on the home screen ages badly. Say what works today. A true statement about a region's data ("Bus and train journeys aren't available here yet.", under the travel choices where a region has no timetables) is not a promise and stays.

The words are read before a region is chosen, so they use nothing Britain and America spell differently ("area" and "part of town", not "neighbourhood"); a unit test holds that. Nothing remembers that the blocks were seen: they are there on every visit and after Start again. "Clear and start again" sits at the foot of How this works (under "On this device": what the browser keeps, saved searches and the place chosen); it forgets the saved searches and the region chosen. It asks first, saying what will go ("Your 2 saved searches and everything else this site keeps in this browser will go."), with the keyboard on Cancel; then it removes every `homearea.` and `hah_` key and opens `/`, as a first visit sees it (`app/src/state/reset.ts`). "How this works" opens with the same sentence and has a plain "Email feedback@homearea.info" link (44 px) after how the answer is worked out; before a region is chosen (when there is no data to describe) the info button opens a short version with only those.

**The region question.** When more than one region is published and nothing says which one the visitor wants (a share link, then the address such as `/us/sc`, then the choice remembered from last time, in that order), the questions start one earlier with “Where are you looking?”: a question card of option rows, one per region, with the region’s name and a small line placing it (“England, Scotland and Wales”, “United States”). The likeliest region is listed first, guessed from the browser’s time zone with no network call (a US time zone means the most populous published state that keeps it: New York for Eastern, Texas for Central, California for Pacific; the guess only chooses the example shown on the first screen and which country leads); it is not marked as chosen, because option rows have no chosen state. Tapping a row moves on. The list has the same two levels as the map beside it (Andrew, 2026-12-05: "otherwise after clicking the USA on the map you still see GB in the list, it feels weird"), on a phone too. First the countries: a country that is one region (Great Britain) is its row, and a country split into regions (the USA; `COUNTRIES` in `config.ts`) is one row with its flag and "Maps of 3 states" (once every state has one, "Maps of every state and DC"), which opens its regions: the heading becomes "Where in the United States?", the lede "We have maps of these states so far.", and a quiet indigo "All countries" (a back chevron, no fill until hovered, 44 px) sits above the state rows. The states are always listed by name. Once a country has nine or more regions (the USA since 2026-12-08), a labelled text field, "Find a state", sits above the rows and narrows them as you type: the start of any word of the name ("car" finds North Carolina) or a state's two letters ("wv"); Enter takes the first row left, Escape clears the field before it means "back", and when nothing matches a line says so ("No map of a state called “zz” yet."). The countries get the same box, "Find a country", once there are nine or more rows (29 by 2026-12-13, a long scroll on a phone): it matches a name, the line under it ("England" finds Great Britain), or a region of a split country ("Texas" finds the United States; Enter then goes straight to Texas when it is the only such region, or opens the country with what was typed already in "Find a state"); "No map of “zz” yet." when nothing does. Pressing either level's way in or out on the map or in the list moves both (`regionLevel` in the store). The keyboard follows: Enter on a country puts the focus on its first region, and "All countries" (or Escape, unless changing region) returns it to the country's row; a pointer's press leaves the focus alone, since a focused row lights its shape on the map. On a desktop the map pane beside the question is not left empty: it shows the **overview map** (`OverviewMap.tsx`) in two levels, in the base map's water and land colours with a hairline between countries. **First, countries:** the world's land, with every country that has a map filled with the action colour and a white edge, because pressing it does something. Great Britain is chosen by pressing it, like its row; the USA is drawn whole (the 48 contiguous states as one shape; Alaska and Hawaii, away from it, as their own shapes) and pressing it opens **the second level**, the view eased (0.45 s, exponential ease-out; at once with reduced motion) to the 48 states with a hairline between them, each published state in the action colour and pressed to choose it, and a white "All countries" pill (indigo text, 44 px) at the top left to go back. Alaska and Hawaii are drawn there too, small, in the sea west of the 48 (Alaska above Hawaii), each in a hairline frame because it is moved; the view frames them with the 48. (Alaska's westernmost Aleutians lie past the antimeridian, beside Russia: they are left out of any frame, which once made the USA level the whole world.) Either level zooms, because a small country (Luxembourg) is a few pixels at the first: the mouse wheel or a pinch about the point under it, a drag to pan once zoomed (a drag never chooses what it ends on), and a white pair of 44 px + and − buttons at the bottom right (− greyed at the level's own view, + at 16 times closer). Zoom never shows more than the level's view, and a new level starts from its own view. Like "All countries" on the map, these are for a pointer: the list is the keyboard's way. Pointing at a row or a shape lights up both (the row in Indigo Wash, the shape in Indigo Pressed); pointing at the USA lights all its rows, and pointing at a state's row lights the USA at the first level. An ink pill at the top left (after "All countries" on the second level) reports: "Press a highlighted place to start there" ("state" on the second level; no "colour": the question comes before a region's spelling), the region pointed at by name, "United States: maps of every state and DC" for the country, or, after pressing anywhere else, "No map of France yet" / "No map of Ohio yet". The first level's view fits the countries with maps, the second the 48 states, with room round them (a tenth of their span, at least 4°). When the question was opened to change region, the map and the list open at the level of the region you're in (a state: its country), which has a 2.5 px ink edge (ink reports where you are; at the first level the USA carries it), and Escape keeps it, like "Keep …". The map's "All countries" can't be reached by Tab: the map is a picture for a pointer, and the list beside it has its own. The shapes are bundled with the app (`app/src/data/overview-map.json`, made by `pipeline/scripts/make_overview_map.py` from Natural Earth and Census outlines) and loaded only when shown; nothing is fetched. The picture is hidden from assistive technology, and the phone never shows it (the map pane is hidden during the question there, and a map small enough to sit beside the list would make a state a few pixels wide): the list is the way for a keyboard, a screen reader and a phone. Only then does the count read "Step 1 of 4" with four segments, and the back chevron on the next card returns to it. A returning visitor never sees it. The region showing is named at the top of How this works ("Showing: South Carolina") beside a secondary Change button that brings the question back as a card on the Search tab, without the progress bar; choosing a different region clears the search behind the usual undo notice, and choosing the same one changes nothing.

### Sheets
Built on the native `<dialog>`. A sheet rises from the bottom on a phone (0.22 s, 24 px) with rounded top corners, a sticky title row (t4) with a close icon, and a Done button at the foot. There are two variants and the choice is not cosmetic:

- **`edit`** is for anything that changes what the map shows: a place, where to look, the neighbourhood choices, "Why these areas?", and Homes in a region that draws homes on the map. It has no scrim, so the map stays visible and updates as you change things. On a phone it is at most 62dvh tall (55dvh with `short`); on desktop it docks over the left column (412 px wide) and leaves the whole map clear. Its Done button is primary.
- **`modal`** (the default) is for things that are not about the map: Homes in an area where that means links to property sites (Great Britain), How this works (which also names the region showing and offers to change it), and How the scores are made. It takes the screen behind a 50% ink scrim; on desktop it is a centred 30rem dialog. Its Done button is quiet.

A sheet opened from another sheet says where it came from, and closing it (Done, ✕ or Escape) returns there: How the scores are made goes back to How this works, or to the neighbourhood sheet, whichever opened it (`back` on the store's `Sheet`).

A sheet may replace the Done button with its own way out (Homes on the map ends with "Hide homes"), and an `edit` sheet may spend Escape on something inside it first (an open home card closes before the sheet does).

### Homes on the map
In a region whose manifest names a listings service, an area card's Homes button opens an `edit` sheet and the homes are drawn on the map inside that area. Where a region has only property sites, Homes stays the `modal` sheet of links; where it has both, the links sit at the foot of this one.

**Before first use.** The sheet asks the filter form (below): "Renting or buying?" as pills (only the channels the region lists), bedrooms and price as min and max fields, the currency from the locale table (or the source's own where it differs: € for Funda; $ and "per week" for homes.co.nz, since New Zealand quotes rent by the week), the kind of home as pills, and "More filters" closed. Once anything is set beyond rent or buy and the region's defaults, a text action, "Clear filters", ends the form: everything back to the defaults, rent or buy kept, and an ink notice "Filters cleared." with Undo (every loss can be undone). On the phone after Show homes, two chips or more get a "Clear all" after them, which clears just those (not bedrooms or price), with the same Undo. Under them, in a t1 hint, the privacy line in full, then the sheet's one primary, "Show homes". On a phone the one thing to press comes first (Andrew, 2026-12-13: below the form it was below the fold): "Renting or buying?", then "Show homes", then the rest of the form folded under a "Filters" disclosure with the t1 line "Bedrooms, price, type and more" (it opens itself, and reads "Filters · 2 on", when any is set), then the privacy line, which says "the choices above" truthfully in both orders. Nothing is fetched, not even the human check, until it is pressed. One press covers the visit: homes then load for each area opened, and the sheet keeps a t1 Soft Ink line saying so with the way out ("Homes load for each area you open. Hide homes to stop."); the close icon and "Hide homes" both remove the pins and stop every request, and only "Hide homes" withdraws the go-ahead, so the next area asks again (as does a reload).

**Pins.**
- **A home:** a white pill 28 px tall with a 2 px indigo edge and the price in ink, 12 px/800 with tabular numerals: "$835k", "$1.2M", a rent in full ("$1,450"), a rental building as "from $1,450". The pin shadow.
- **Chosen:** solid indigo, white text, a 2 px white edge and a 2 px indigo ring outside it, so it reads on the answer and off it.
- **Hover, or its row in the list is pointed at:** Indigo Wash.
- **A count:** where pills would overlap they become one 32 px white circle with the indigo edge and the number of homes. Pressing it zooms until they part; homes at a single address open in the card instead, cheapest first, with "Home 2 of 3 at this spot" and arrows.
- **No price given:** a 22 px indigo dot with a white edge. Nothing is written on a pin that the listing did not say.
- **Focus:** the pins are real buttons in the tab order, named in full ("$835,000, 2 beds, 158 Wentworth St"); their focus ring is ink, 3 px, because an indigo ring would vanish on the answer.

**Density.** Pins are packed greedily in a fixed order (the chosen home first, then a stable shuffle, so pills don't swap places as the map moves): a pill that would come within 3 px of one already placed joins it as a count. The map carries at most one pin per 2,800 px² (about 45 on a phone, 300 on a large desktop map); if packing leaves more, pills are treated as 1.6 times larger and packed again. So 300 homes in view are a few dozen counts and pills, never a wall. While homes show, the area name labels are hidden (the sheet's title names the area).

**The view decides what loads.** Homes load for the part of the area that is on the map, 600 ms after the map stops, never during a drag. If that part is more than one lookup may cover (16 cells of 0.05°, roughly 9 by 11 miles in South Carolina), no pins are drawn and a white prompt sits at the foot of the map: "Zoom in to see homes" with one primary, "Zoom to this area" when the whole area would fit, otherwise "Zoom in", which goes just far enough. With none of the area on the map the prompt is "This area isn’t on the map" and "Go to this area". Tapping another area on the map moves the homes to it.

**The filter form** (`homes/FilterPanel.tsx`, built from `listings/hah_listings/filters.json`; the GB portal sheet uses it too, with Rightmove's filters). Always in view: rent or buy, bedrooms, price, and the kind of home as multi-select pills (House, Townhouse, Condo, Apartment; in GB Detached … Student halls). Everything else is behind one disclosure, "More filters" (an indigo summary like the search editor's, "More filters · 2 on" once any is set, open by itself when one is), as rows that open one at a time: Size, Must haves, Kinds of housing, The listing, Nearby. A closed row says what it has set in t1 Soft Ink ("Hiding student housing, income-restricted, senior (55+)"), so a default is never silent. Flags are checkbox rows; min and max are selects with "Any"; kinds of housing are a three-way segmented control, Only · Either · Hide, one 46 px pill each. A filter is in a region's form only if its source can apply it. A check that is our own inference says so in its hint ("Our check: the listing doesn’t call itself an apartment or condo…"). US rentals hide student, income-restricted, 55+ and possible bait homes by default (Andrew, 2026-12-05).

**What the filters did.** Under the count: on a phone, a wrapping row of chips for every filter set beyond the defaults ("Dogs allowed ×"), each one press from gone; then, in t1 Soft Ink with a secondary button where there's something to do: "12 student housing or income-restricted homes are hidden here. Show them"; with nothing left, "Without **Whole house only** there would be 41 homes here. Remove that filter"; "Some homes here couldn’t be checked for dogs allowed, so they’re left out" (a fallback source that can't apply it); and from five lookups left, "A few more new lookups left this visit (3). Narrowing what’s already loaded doesn’t use them." A filter change narrows the homes on the map at once and replaces them when the new answer comes. The home card adds a Soft Ink line of what the listing says that filters go by ("Student housing · Dogs allowed"). A possible bait listing (shown only when someone chose to see them) says why in Warning Amber under its facts, then what to do: "This may be a bait listing. The same words advertise 396 addresses, and 9 in 10 of them aren’t real addresses. See it in person before paying anything." In the list its row starts "Possible bait". It says "may" and "possible": the evidence is strong, not proof.

**The sheet once homes show.** On a phone it collapses to the title, the count in t3/800 ("23 homes in view"), the credit, and one row of three secondary buttons: Filters and List (each opens its panel in the sheet and is washed while open) and Hide homes. On desktop the docked column shows the form, the count, the list and Hide homes together. The count on show follows the map; a separate polite `aria-live` region, read out but not shown, speaks only when the state changes, and gives the count once per lookup that settles, not on every move of the map.

**The home card** is in the sheet, not a popup on the map, so it never covers a pin: a block in the ground colour (16 px radius) with the photo if the listing has one (120 px wide, 4:3, cropped to fill, loaded lazily from the source's own host with no referrer, and simply absent if it fails), the price as a t3/800 heading, then beds, baths and size at 700, the address, and kind, year built and any status other than active in Soft Ink. Missing facts leave no gap and no placeholder. Two buttons: "All homes" (secondary, white on the ground) and the card's one primary, "View on Redfin" with the out icon, which opens the listing in a new tab. On a phone the card replaces the count and the three buttons while it is open.

**The list** is the same homes for anyone not using the map: cheapest first, each row a link to its listing (price in 800, the facts and address in t1 Soft Ink, an indigo out icon), 20 at a time behind "Show 20 more". Pointing at a row washes its pin.

**States, in the sheet and in the region's words.** "Checking you’re a person…" (the Cloudflare widget appears under the title only if it needs an answer); "Finding homes…" and "12 homes so far…" (with an ink "Finding homes…" pill on the map); "23 homes in view"; "No homes listed here right now" with what to try; "Showing some of the homes here. Zoom in to see them all."; "Some homes couldn’t be loaded."; "You’ve looked up a lot of homes. Try again in 25 minutes." (when that time comes it becomes "You can try again now." with Try again); "Homes aren’t available right now" with Try again (and the property-site links where the region has them); "You’re offline"; "Couldn’t check that you’re a person" with Try again. A wait of 90 seconds or less is sat out for the person, once.

**The credit.** Wherever a home is drawn, the map's lower-left corner says where it came from, in the attribution's 11 px/600: "Listings via Redfin", linked to the source. The sheet repeats it as a hint under the count, and every button that leaves the site names the site.

**Email alerts** (`alerts/AlertForm.tsx`). Once homes show, in a region that offers alerts, one secondary wide button sits under the list (on a phone, under the "Homes load…" line, hidden while a panel is open): "Email me new homes here". Pressed, it becomes a small form in the sheet: "Email me new homes" in 700, one line on what happens ("Once a day, only when there’s something new. For 30 days; one click in any email keeps it going."), the search in 600 ("To rent · up to $2,000 · 2+ beds", plus "· the part of this area on the map" when the area is too big for one alert), an email field, the sheet's one primary "Send confirm link", the privacy line as a t1 hint, and a "Not now" text action. Sent, it says "Check your email to confirm. Nothing is sent until you do." Where every slot is taken the button is replaced by a t1 hint: "All email alerts here are taken; one frees on 9 January." Where a region offers no alerts nothing is shown.

**The alert page** (`/alerts#<token>`, `alerts/AlertPage.tsx`): no map, no top bar; one narrow column on the ground colour. "Your home alert" as the heading, its state in a line ("Not confirmed yet: nothing is sent until you confirm." / "Active until 12 February. One email a day, only when there’s something new."), the search and the region's name in 600, the area's outline as a small flat drawing (indigo edge, Indigo Wash fill) to recognise it by, "See this search on the map", the masked address in a hint, then the actions: one primary (Confirm the alert, or Keep it for 30 more days) and "Stop and delete" as a secondary. Opening the page changes nothing (mail scanners open links): the email's button only decides which action has focus. After Stop: "Alert stopped" and what was deleted.

**Alert emails** (`listings/hah_listings/alert_mail.py`): plain HTML, one column under 560 px, system fonts, ink on white, the indigo `#4338f0` for the one button; each home a line (price · beds · address) linked to its listing, with its photo when the source gives one; the source's credit; a footer with Keep and Stop. No logo, no tracking pixel.

### Why these areas?
The map's key and its layer switches in one `edit` sheet, opened from a white pill on the map (the pill hides while the sheet is open). Opening it turns every explanatory layer on, so the map shows at a glance how the answer was made; closing it (Done or ✕) leaves the answer alone again, plus the outline of a "where to look" limit. While it is open the answer drops to 45% with no white edge, so the layers' fills show through it; their edges are drawn over it, so each keeps its own colour.

The lede says in one sentence how the answer was made, from what the search had ("…anywhere one of your ways of getting to Work fits your time, and not ruled out by your neighbourhood choices", `map/whyLayers.ts`). The first row is a swatch of the answer colour ("Where you could live (always shown)"). Each explanatory layer below it is a checkbox with its own swatch drawn the way the layer is drawn:
- **Each way of travelling to each place**, one row each ("Drive · 20 min", "Cycle to Work · 15 min" when there are several places): a pale fill and a solid 2.5 px edge in that mode's colour (`MODE_COLOURS` in `map/style.ts`: drive rust, public transport deep teal, train petrol, bus ochre, coach brown, cycle magenta, walk green). These are muted, differ in lightness as well as hue, and none is near the action indigo or the ruled-out grey.
- **Ruled out**: grey diagonal hatching with a grey edge.
- **The "where to look" limit**, named as its chip is ("Within 3 miles of Leeds", "In the map area"): a dotted ring.

On the map each layer is named on its own edge by a small white label: an icon in the layer's colour (from the app's icon set), the same words as its row, 13 px/800, and a 2 px border in that colour (dashed for the limit). Labels are not pressable. Each is pulled a different way from the middle of the visible map (first up, then round the clock), kept inside it and off one another, and placed again whenever the map moves and once the sheet has risen; never under the sheet, over a place's pin or over an area's name; spaced by each label's own measured size (a place's name can make one twice as wide as another), so with many layers (three places, several ways of travelling) some go unlabelled on the map rather than overlap, and each still has its row in the sheet; and only on a shape's big parts, not the small islands a public transport reach has round far-off stations (`map/edgeLabels.ts`). A layer with no edge in view has no label. Choosing a measure to colour the whole map by adds a ramp with its two ends in words.

### Compare towns (City Finder)
Two ways in on a region's first screen, so people choose the tool before they start (Andrew, 2026-12-19): the questions, for people who know roughly where they want to live, and one white option row above the progress bar, "Not sure which town yet?" over "Compare towns: the journey, the size and what’s in them", for people who don't. The row is drawn from the start (taken away if the region turns out to have no towns file), so the first question never moves down. It adds no step to the questions. Two nudges catch people on the wrong path: under "Where would you like to look?", "Not sure which town? Compare towns"; and on the Areas view of a commute search over the whole region, "Not sure which town? Compare the towns within this journey", which opens Compare towns with that journey filled in. Back in the header returns to the first question; the address is `/<region>/cities`.

One question card holds the filters, then the count ("38 towns fit"), an Order select and the list. Each filter is a labelled select, two to a row: ten criteria as scales would be three phone screens before the first town. Four are up front (cafés, price, broadband, walkability, as the region has them); the rest are under "More to compare". Where the region has prices by type of home, a "Type of home" select sits just before the price, and the price's own label follows it ("Typical terraced house price"). A choice is worded as it will read in a row: "3 or more", "Half or more", "Up to £250,000". Rows are area cards: the town's name, its people, then one line for each thing asked about and nothing else, and a secondary "Find areas here". The chosen row has a 3 px indigo ring and its streets are outlined on the map.

On the map each town that fits is an indigo dot with a white edge (it can be pressed), sized by its people; the search's own answer and pins are hidden while towns are compared. On a phone the map stays in sight above the list (28dvh), so a town tapped in the list is seen on it. "Looking for one town?" above the list takes any name the app's search knows (Vienna finds Wien) and shows that town with what it doesn't fit. When nothing fits, one button names the single filter whose removal brings back the most towns. "How these are counted" at the foot holds a line for each criterion and the sources.

### How the scores are made
A `modal` sheet for the curious (Andrew, 2026-12-11: "explain some of this methodology to users if they get curious and choose to click something to learn more … thorough, accurate and easy to understand"), `components/MethodSheet.tsx`. It opens from two text actions, never on its own: "How the scores are made" in How this works, after the measures' paragraphs, and "How is this score made?" under the main neighbourhood score wherever it is chosen (the question card and the neighbourhood sheet). A Soft Ink lede says what it covers, then sections, each a t3 heading over plain paragraphs (65ch), never in cards:
- **The measure**, under its own name ("Overall deprivation", "Economic hardship"): what it is; "Why this measure" or, for an index of our own, "Our own index" with the shared paragraph on what that means (`methodology/shared.ts`) before the region's reason; then t2/700 sub-headings: What goes in (a list, each ingredient's name at 700), How it’s combined, What’s left out, What an area is, **Who areas are compared with**, Years, How it was checked (when something was), Its limits (a list) and Sources (links to whole https addresses only, in a new tab, each with its publisher in t1 Soft Ink).
- **What a score from 1 to 10 means**, shared: ten equal groups called tenths, the two ends in the measure's own words (`words.scale`), the ranking line (below), that the score is relative, and one of the region's own levels as an example ("“Lowest 30%” keeps the neighborhoods scoring 8, 9 or 10"). "Decile" never appears.
- **Walkability** (where the region has it), **Travel times** (the shared paragraphs, then the region's Roads and paths and Public transport) and **Finding places** (where the region says something about its addresses).

The region's own words are a module per region loaded when the sheet opens; until then the measure's section says "Loading…" (t1, a polite status) and the shared sections are already there. A region without a module shows its manifest's help and ranking note and points to How this works' sources with a text action. Spelling and units follow the region (American words and miles in a US state).

**The ranking line.** Wherever the score is chosen, a t1 Soft Ink hint under the main score says whom areas are compared with, in the region's words (`rankingLine`, `methodology/ranking.ts`), followed by the "How is this score made?" text action: "Compared with other neighborhoods in South Carolina."; for a region ranked within its parts, the part and what that means across a line: "Neighbourhoods are compared only with others in the same nation (England, Scotland or Wales), so a 7 in England and a 7 in Scotland aren’t the same level." (Great Britain by nation, Canada by province, Brazil by state). The same line sits under the ramp in "Why these areas?" while the map is shaded by a neighbourhood measure, so that key says it too.

### Neighbourhood criteria
Every screen that shows or edits a neighbourhood criterion reads one list, built by `buildCriteria()` in `app/src/criteria.ts` from the region's data manifest: the question card, the chips, the summary row, and the "Loosen to…" buttons when nothing matches. Each entry carries its own label, help text, levels (with words and a short form), the captions for the ends of its scale and the name it goes by in chips. For a region’s own measures all of these are written in the pipeline and published in the manifest (`zones.indicators[].words`), so South Carolina’s index reads "Economic hardship" with "Lowest 30%" where Great Britain reads "Overall deprivation" with "Best 30%"; the constants in `criteria.ts` are only the fallback for a manifest published before that. A level an older link carries that the scale doesn’t offer is worded by copying the nearest offered level ("Lowest 40%" from "Lowest 30%"). A region that publishes another measure gets it everywhere with no interface change; a new kind of criterion is added to that list, not to a component. Where a region’s data stops at a border, the manifest’s `zones.coverageNote` appears as a t1 hint under a criterion while it is in use. Where a published index’s single score counts a protected characteristic (disability, family status, age, ethnicity, language), its indicator carries `words.caution`, written in the pipeline (`Indicator.caution`): one or two plain sentences naming those ingredients and the reason ("… Use it to understand an area, not to rule people out."). It appears the same way, a t1 Soft Ink hint under that criterion only while it is in use, and after the measure’s description in "How this works". It is a reminder, not a warning: no Warning Amber, no badge, no icon. Featured criteria show up front; the rest sit behind a "More detail" disclosure that opens itself if any of them is set.

### Wording
The phrases shared between chips, rows, cards and sheets come from `app/src/words.ts`, so a choice reads the same wherever it appears. The voice is plain English in the region’s own spelling: "on foot", "by bike", "Better half", "Avoid the worst 30%", "Nowhere matches yet", "Worked out in your browser in 1.2 s". When neighbourhood choices empty the answer, the reason uses the same words as the choices and the "Loosen to …" buttons under it ("Nothing near PE1 1QL fits “Deprivation: best 10%” or “Income: best 10%”."), never thresholds ("Income ≥ 10"): the engine says which filters did it (`emptyFilters`), the app words them. Questions are written as questions. Buttons say what will happen. Terms such as "decile" do not appear in the interface; where a number needs explaining ("scored 0 to 100", "compare neighbourhoods on official deprivation measures") the explanation sits beside it.

The few phrases that differ between regions live in one small table in `words.ts`, chosen by the manifest’s `locale` (`en-GB` when it names none). In a US region: "neighborhood" for "neighbourhood", "Bike" and "20 min bike ride" for "Cycle" and "30 min cycle", "ZIP code" for "postcode", "$" for "£", "color" for "colour", "9 am" for "09:00". The names of the ways of travelling come from that table, not from the manifest. Words about a region’s own measure are not locale: they are the measure’s, and come from the manifest. A measure describes itself and never ranks places or people: South Carolina’s says "Lowest 30%" and "Most hardship", not "best" and "worst".

### Motion
Short and functional: 0.12 s ease-out on fills and the press shrink, 0.25 s on progress segments, 0.22 s `cubic-bezier(0.16, 1, 0.3, 1)` for a sheet rising. On the map, the answer fades in over 350 ms and the camera moves take 500 to 600 ms. `prefers-reduced-motion` removes the interface transitions and sets the map's fade and camera moves to 0 ms.

## Do's and Don'ts

### Do:
- **Do** keep indigo for things you can press, and make sure anything indigo responds to a tap. Change `--action` in `styles.css` and `ACTION` in `map/style.ts` together.
- **Do** keep the base map pale and draw explanatory layers only while "Why these areas?" is open. A new layer needs a switch, a swatch and an edge label there before it ships.
- **Do** use the five type steps (`--t1` to `--t5`) and keep 800 for questions, titles, names and the words on buttons.
- **Do** make every control outside the map at least 44 px in both directions, and keep `app/e2e/mobile.spec.ts` passing.
- **Do** use an `edit` sheet for anything that changes the answer, so the map stays in view, and a `modal` sheet for everything else.
- **Do** word a region’s measures in the pipeline (they reach the interface through the manifest and `criteria.ts`) and keep shared phrases in `words.ts`, so chips, rows and sheets stay in step.
- **Do** write in plain English in the region’s own spelling, put any phrase that differs between regions in the locale table in `words.ts`, and explain any number or term beside it.
- **Do** tint shadows and scrims with the ink colour, and reach for the hairline card edge before a heavier shadow.
- **Do** draw new icons in the authored set: 24 px grid, 2 px round strokes, no fill.
- **Do** give a new region its flag in `Flag.tsx`, and keep flags to regions: not decoration, not languages, not currencies.
- **Do** honour `prefers-reduced-motion` for any new transition.
- **Do** keep homes behind "Show homes", credit their source on the map, and keep the phone sheet clear of the pins.

### Don't:
- **Don't** introduce a second accent colour, or use indigo for a heading, a badge, a progress bar or a decoration.
- **Don't** put a strong colour on the map that competes with the answer, or show a layer without its key.
- **Don't** add a type size outside the scale, or set hints, paragraphs or labels in 800.
- **Don't** cover the map with a scrim while someone is editing what it shows.
- **Don't** hard-code a criterion's label, levels or wording inside a component, or a British or American spelling of a phrase the other region also shows.
- **Don't** use jargon ("decile", "isochrone", "LSOA") in the interface without an explanation next to it.
- **Don't** load design assets from a third party: no web-font service, icon CDN or hosted map tiles, and no analytics beyond the cookieless counters in `docs/ANALYTICS.md`. Data services are a product decision, not a design one (PRODUCT.md: independence is preferred, a good experience comes first); every host is listed in the Content-Security-Policy in `app/public/_headers`. Homes on the map (the listings service, the sources' photo hosts and Cloudflare's human check) load only after "Show homes" is pressed.
- **Don't** draw a home as a solid indigo or solid ink pin, write on a pin or a card anything the listing didn't give, or open a home in a popup that covers other pins.
- **Don't** use neutral grey or black for shadows, or a red border for errors.
