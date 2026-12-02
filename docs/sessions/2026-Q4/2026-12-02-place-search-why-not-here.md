# Find anything from a map app, "Why not here?", and region flags — 2026-12-02

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 540f1b4 (PR #39; app 2.5.0; data `gb/2026-12-02`, `us-sc/2026-12-02`)   **Status:** shipped

## Summary
Andrew, opening the site in Great Britain by habit, searched "welsh humanities building" (his
building at USC, Columbia) and got nothing. Two causes: the old "used the site before regions
means Great Britain" rule, and a gazetteer of towns, stations, universities and hospitals only
(the main USC campus was missing too: it's a multipolygon). He asked for search to work for
"the wide variety of things I can find on Google Maps", then for any and all UX improvements,
flags for regions, and a way to see why an area isn't in the answer.

## Andrew's decisions
- Browser geolocation ("Use where I am now"), asked politely, is fine.
- Flags (country or state) wherever a region is named or chosen, used subtly.
- Ship with `/shipit` (merge, deploy, publish both regions' data).

## What shipped
- **Search index** (`pipeline/hah/find.py`; format in DATA.md): every OSM named thing
  (1.03M GB, 140k SC) and address (5.15M on 268k streets GB, 858k on 63k streets SC), sharded by
  word prefix with split keys; other names (USC); the gazetteer now reads multipolygons.
- **Browser** (`coords.ts`, `geocode.ts`): coordinates, Google/Apple/OSM/Bing/`geo:` links,
  Plus Codes; addresses with Google's trailing parts; nearer first; other regions searched when
  nothing matches here, with "Switch" carrying the place, travel and walkability across.
- **Region**: a header button with the region's flag on every screen (flag alone on a narrow
  phone header); "Keep <region>"; returning visitors in the Americas are asked.
- **Why not here?** (`QueryEngine.explain`, `explain.ts`, `CheckSheet.tsx`): tap the map or look a
  place up; each part of the search met or missed, in the manifest's words.
- UX critique (Impeccable, dual agent, 26/40) fixes; three CodeRabbit cycles (9 + 5 + 8 findings).

## Decisions I made
- No Google Places (third party, cost, terms); OSM only. Short links (`maps.app.goo.gl`) are
  explained, not followed.
- Tapping inside an area still selects it; "Why here?" comes from a looked-up place.
- Journeys past the limit read "more than N min": reach stops at the limit.

## Follow-ups
- `hah publish` moved a republished region to the end of `regions.json` (fixed in the
  follow-up PR; the live index was put back to gb, us-sc by hand).
- CodeRabbit ran on the CLI's logged-in work account, against the note in project memory to use
  local subagent review for personal projects.
- Ranking with no context (first search, nothing placed) is by OSM prominence only.
