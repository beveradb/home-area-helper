# Phase: hardening and housekeeping

Small follow-ups found in code review and operations on 2026-11-28. None block anything.

## Engine and app
- **Keyhole slits can cross other holes** (`engine/src/portals.ts` `keyhole`). The fill is still
  right, but a portal that validates polygons might reject the link. Reject slits that cross
  existing edges; try the next-nearest vertex pair.
- **Holes can poke outside the outer ring** after separate simplification at large tolerances
  (`fitPolygon`). Simplify the keyholed ring as one, or clip.
- **Pruned data in old tabs** shows a quietly smaller area instead of an error: a missing tile
  counts as sea. A per-mode tile index (list of existing tiles) in the manifest would let 404s be
  treated as errors.
- **Geocoder shards are keyed by name words only,** so a query starting with a context word
  ("Cambridge Addenbrooke's") misses. Also index the context's words, or search two shards.
- **Superseded searches keep running in the worker** (there's no cancellation). Add an abort flag
  checked between targets and modes.
- **"Merge nearby parts" setting** from spec §6.4 isn't implemented (the UI suggests widening the
  search instead).
- **Bundle size:** the main chunk is 400 KB gzipped (mostly MapLibre). Consider lazy-loading
  the map style or code splitting.

## Pipeline and operations
- **Automate the monthly data refresh.** It's manual today (`docs/OPERATIONS.md`). Options: a
  launchd job on the Mac, or a cheap ephemeral cloud VM. Notify via ntfy `homelab-andrew` (see
  `~/.claude/rules/notifications.md`).
- **`publish` read-modify-write of `regions.json`** isn't conditional; fine for one maintainer,
  but add an ETag check if regions are ever published concurrently.
- **`validate()` reads through the CDN,** so after a `--force` republish it may see stale content.
  Read from R2 instead.
- **SIMD 2026** (Scotland, new 2022 data zones) is due "late 2026". When it lands, update
  `regions/gb.py` and the canonical mapping.
- **Old legacy data on hf1** (`/home/andrew/home.beveradb.com/home-area-helper`, `hah-data/`,
  ~5 GB): delete it when Andrew is happy (a copy is on the Mac).
- **Analytics:** none at the moment. Cloudflare Web Analytics (cookieless, first-party) would fit
  the CSP if wanted.
