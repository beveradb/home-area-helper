# Roadmap

Status of everything Andrew asked for when the rebuild started (2026-11-28), and the plan for
what's left. Each outstanding phase has its own file in this folder. For where the code and
infrastructure stand right now, start with the latest handoff in `docs/handoff/`.

## The original request, item by item

| # | Asked for | Status | Where |
|---|---|---|---|
| 1 | Copy the UK datasets from hf1 | Done | `~/Projects/beveradb/home-area-helper-hf1` (code, data, caches, keys, 253 TravelTime reference isochrones) |
| 1 | Run the old app locally, drive it in a browser, analyse performance and functionality, document it | Done | `docs/legacy/LEGACY-APP.md` |
| 2 | Brainstorm better architectures; ideally static and free on Cloudflare with a local pipeline to R2; home server only if unavoidable; degrade gracefully | Done: fully static, no home server, no third parties at runtime | `docs/superpowers/specs/2026-11-28-static-rebuild-design.md`, `docs/ARCHITECTURE.md` |
| 2 | Future-proof for new countries and regions | Done in the design (region adapters + manifest) | `docs/ADDING-A-REGION.md` |
| 3 | Build and ship: homearea.info live, efficient code, free hosting, thorough tests, thorough docs | Shipped 2026-11-28: walk, cycle and drive, deprivation filters, portal links | PRs #26, #27; `docs/OPERATIONS.md` |
| 3 | All the old modes (bus, coach, train) | **Not yet**: shown as "coming soon" | [02-public-transport.md](02-public-transport.md) |
| 4 | Research and plan more countries: USA state by state (South Carolina first), Europe | **South Carolina live 2026-11-30; North Carolina 2026-12-04; Texas 2026-12-04; New York and California 2026-12-05; the Netherlands 2026-12-05** (the first European country) (US states are one module since Texas; Andrew's next ten: Texas, California, New York, then the Netherlands and the rest of Europe) (the second state and the first made by following `docs/DATA-SOURCES.md`'s playbook: its own address points, an answer key, a scored corpus); a further state was about a day, mostly downloads and measuring; **since 2026-12-08 a state is one command** (`pipeline/scripts/make_us_state.py`, address points from OpenAddresses) and the other states of the lower 48 are being built and published (`docs/DATA.md`, "The other US states"); Europe not researched | [05-new-regions.md](05-new-regions.md) |
| — | (later) Revisit Target Cities as "City Finder" | Designed, not built | [06-city-finder.md](06-city-finder.md) |
| — | (2026-11-29) Better UX design | Built 2026-11-29: "Guided cards" (three questions, named areas, one-colour answer) | [01-ux-redesign.md](01-ux-redesign.md) |
| — | (2026-11-29) Walkability as an independent filter, from the walkable-streets-polyline project | Done 2026-11-29 (own OSM score, Pearson 0.91 vs Walk Score) | [03-independent-criteria-and-walkability.md](03-independent-criteria-and-walkability.md) |
| — | (2026-11-29) Delete the legacy app and data from hf1, with a backup | Done 2026-11-29 | `TechUnsynced/home-area-helper-legacy-hf1-backup-2026-11-29.tar.zst` in Dropbox |

## Outstanding phases, suggested order

1. ~~Independent criteria + walkability~~ (done 2026-11-29, ahead of the UX work: Andrew asked
   to do the functional changes first so the redesign covers the final feature set).
2. **[UX redesign](01-ux-redesign.md).** Next, in its own session on Fable, starting from
   personas and use cases, using the `/ux` toolkit. Phases 3–6 all add UI, so it comes before them.
3. **[Public transport](02-public-transport.md)** (stage 2 of the original plan): bus and coach from
   BODS, then rail (Andrew registers a Rail Data Marketplace account) and metro/tram.
4. **[Driving accuracy](04-driving-accuracy.md).** Close the gap to the 0.75 IoU target.
5. **[New regions](05-new-regions.md).** South Carolina, North Carolina and Texas (2026-12-04);
   next Germany, France, Italy, Spain, Sweden and Norway, by how good their open data is (Andrew's order, 2026-12-04; California, New York and the Netherlands done 2026-12-05).
6. **[City Finder](06-city-finder.md).**
7. **[Hardening and housekeeping](07-hardening.md).** Small follow-ups from code review and operations.

Phases 2 and 5 can overlap with others. 3 and 4 are mostly pipeline and engine work, separate
from the UI.

## Decisions already made (don't re-litigate without reason)

- Fully static: the browser computes everything from pre-built data on R2. No runtime third
  parties; enforced by the CSP.
- Travel time means **arriving** at the target by 09:00 on a weekday.
- Deprivation deciles are relative within each nation; 10 = least deprived.
- Results are rasters combined with AND/OR, vectorised at the end; portal links use keyholes.
- Driving shipped below its accuracy gate (see `docs/ACCURACY.md`); revisit in phase 4.

## Added 2026-11-30

- **In-site listings** (homes on our own map): a listings service is live on hf2
  (`listings/`, `docs/OPERATIONS.md`); the app side is next. Needed because no US portal
  takes a drawn area in a link.
- **Crime for the USA** (later phase, Andrew's request): no open small-area source exists for
  South Carolina. Options recorded in `05-new-regions.md`: agency-level figures everywhere,
  point feeds for cities that publish them (Charleston), records requests.
- **ADI:** Andrew asked UW–Madison for permission to show it (sent via their contact form,
  2026-11-30). If granted it can be added as a second indicator; nothing ADI-derived is
  published until then.
