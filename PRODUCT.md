# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Public-first: design for a house-hunter who arrives cold (from search or a shared link),
knows nothing about the tool, and decides within seconds whether it is useful. They are looking
in a region the site has data for: Great Britain, or South Carolina, the first US state. The owner's own
power-user needs (several targets, fine-grained filters) must stay reachable, but not in the
stranger's way. House-hunting happens on phones, so mobile is the primary device; there is no
traffic data to say otherwise.

Confirmed personas (Andrew, 2026-11-29). All four are real; none may be a second-class path.

- **Neighbourhood-first explorer (the owner's own persona).** Works remotely or is car-free.
  Deprivation and walkability are the primary criteria; there is no commute target. "The most
  walkable parts of Leeds", "this town, minus the rough bits".
- **Single-commute relocator.** New job, one workplace, a commute limit. Wants a shortlist of
  areas and portal alerts quickly. Little interest in deprivation domains.
- **Two-commute couple.** Two workplaces, possibly different travel modes. "Near both", and the
  trade-offs between them.
- **Family: schools plus commute.** A commute plus a good neighbourhood (least deprived, the
  education domain), maybe walkability for the kids.

Cross-cutting situations: a returning user with a saved search, and someone opening a link
their partner shared.

## Product Purpose

Answer "where could I live?" on a map, from any mix of three independent criteria (commute,
walkability, deprivation), then hand each matching area to a property portal so the user can
browse homes and set up alerts there.

Success today: the user sees an area that matches what they care about and clicks through to
Zoopla, Rightmove or OnTheMarket for it. A future phase (not this one) may plot live listings
on the site's own map so users need not leave; the design should not rule that out.

## Positioning

- Starts from the person's criteria and draws the area, where portals start from a place name
  the user must already know.
- Commute, walkability and deprivation are independent and optional: a search can have no
  commute at all.
- Fully static and private: everything is computed in the browser from open data. No server,
  no API keys, no tracking, no third-party requests.
- Free, with open and inspectable methods (OSM-based walkability, official deprivation indices).

## Operating Context

- Used alongside property portals: the portal links carry the result area's outline.
  Zoopla and OnTheMarket honour holes in the area; Rightmove ignores them.
- Searches are shared as links (format v3; v2 and 2019 links still import) and saved in the
  browser.
- A search computes in the browser in seconds, and re-runs automatically when inputs change.
- Coverage: Great Britain, with deprivation from England (IoD2025), Wales (WIMD 2025) and
  Scotland (SIMD 2020v2); and South Carolina, with the site's own economic-hardship index from
  Census survey data. Each region is a separate data build with its own address (`/gb`,
  `/us/sc`). On a first visit to the bare address the app asks "Where are you looking?"; after
  that the choice is remembered, and a share link always opens in its own region (a link with
  no region is Great Britain's). Saved searches are kept per region.
- South Carolina has no property-portal links yet, so its area cards have no Homes button;
  homes on the site's own map are the next phase.

## Capabilities and Constraints

- Commute: one or more targets (workplace, station, school), minutes per mode (walk, cycle,
  drive), combined as "near all" or "near any". Travel time means arriving at the target by
  09:00 on a weekday. Public transport is planned, not built.
- Driving times are less accurate than walking and cycling (see `docs/ACCURACY.md`).
- "Where to look": around a place with a radius, or the current map view. Required when there
  is no commute target.
- Walkability: a 0 to 100 score like Walk Score, from OpenStreetMap; minimum-score filter and
  map shading.
- Deprivation: deciles relative within each nation (10 = least deprived), overall and by
  domain (income, crime, health, education, access to services, housing, living environment).
  In South Carolina the one measure is economic hardship: deciles among the state's census
  block groups (10 = least hardship), which stops at the state line. A region's measures, and
  the words for them, come from its data manifest.
- Results: the matching area as polygons, areas ruled out by filters, per-area portal links
  for rent or buy.
- No runtime third parties: the app may fetch only from its own origin and
  `data.homearea.info` (CSP in `app/public/_headers`). Fonts, tiles and icons are self-hosted.
- Share links v3, and the v2 and 2019 imports, must keep working.
- Undecided: in-site live property listings (future phase); the public-transport UI.

## Brand Commitments

- Names: "Home Area Helper", homearea.info.
- No visual identity is binding. The owner dislikes the current look, form length, layout
  (results below the form) and flow, and wants the redesign to start from people and jobs.
- Voice: plain English in the region's own spelling (British for Great Britain, American for
  the USA), no jargon without explanation (for example "deciles"). A measure describes itself
  and does not rank places or people as "best" and "worst" in a new region.

## Evidence on Hand

- Walkability checked against 13,414 real Walk Scores in Austin: Pearson 0.91, mean difference
  7.6 points (`docs/ACCURACY.md`). Agreement in GB is unmeasured.
- Travel-time accuracy against TravelTime reference isochrones: walk 0.80 and cycle 0.81 median
  IoU; drive 0.54.
- There are no usage analytics, testimonials or user research. Do not invent any.

## Product Principles

1. Start from what the person cares about, not from the tool's data model.
2. Every criterion is optional; no persona's path is a detour through another's.
3. The map is the answer. Inputs exist to change it, and should never hide it.
4. Low cognitive load: sensible defaults, few decisions before the first result, detail on demand.
5. Honest about limits: say what the numbers mean and where they are approximate.

## Accessibility & Inclusion

WCAG 2.2 AA. Keyboard paths for every control, labelled inputs, visible focus, touch targets
of at least 44 px, and reduced-motion support.
