# Roadmap

Where homearea.info stands, and what comes next. Each phase has its own file in this folder. For
the code and infrastructure in detail, start with the newest handoff in `docs/handoff/` and the
newest session record in `docs/sessions/`.

## Where it stands (2026-12-13)

- **80 regions live** (since 2026-12-11): Great Britain, Northern Ireland, Ireland, every US state
  and DC, Canada, and 26 other countries and territories. Each region's measure, homes and portal
  links are in `PRODUCT.md`, "Coverage"; sources in `docs/DATA.md` and `docs/DATA-SOURCES.md`. The
  queue of regions to add is empty.
- **Every travel mode** is built: walk, cycle, drive, and bus, coach, train and any public
  transport from each region's timetables (every region but Northern Ireland, which has none
  yet).
- **Homes**: the site's own listings service (`listings/`, on hf2) puts homes on the map in most
  regions; portal links carry the drawn area where a portal takes one. Great Britain has links
  only (listings there are undecided).
- **App** 2.51.x: guided questions, named areas, "Why not here?", "Why these areas?" layers,
  homes filters, "How the scores are made" for every region, change-your-mind and undo
  everywhere, the overview map.
- **Operations**: regions are built and published in the cloud (`hah cloud`, AWS credits);
  plausibility checks block a bad publish; live checks run nightly and after each deploy and
  publish, with ntfy alerts.

The gaps now are upkeep, evidence and depth, not breadth.

## Now: three parallel lanes (from 2026-12-13)

| Lane | What | Handoff |
|---|---|---|
| A | Automate the data refresh, as cheaply as can last past the AWS credits. **Built** (pipeline 2.4.0): daily `refresh.yml`, timetables monthly on free runners, whole rebuilds quarterly on AWS; [REFRESH.md](../REFRESH.md). Next: addresses and index editions, whole refreshes of small regions on runners | [2026-12-13-data-refresh-automation-handoff.md](../handoff/2026-12-13-data-refresh-automation-handoff.md) |
| B | Analytics (cookieless, aggregate), scraper monitoring, in-app feedback | [2026-12-13-analytics-feedback-handoff.md](../handoff/2026-12-13-analytics-feedback-handoff.md) |
| C | Stale docs, remove "Coming soon", then a full UX audit on phone, tablet and desktop | [2026-12-13-quick-wins-and-ux-audit-handoff.md](../handoff/2026-12-13-quick-wins-and-ux-audit-handoff.md) |

How the lanes share the repo: [2026-12-13-coordination.md](../handoff/2026-12-13-coordination.md).

## Next phases

1. **[Driving accuracy](04-driving-accuracy.md).** Median IoU 0.54 against TravelTime, gate
   0.75; untouched since November. Measured in Great Britain only; US driving is unmeasured.
2. **[City Finder](06-city-finder.md).** Built 2026-12-17 ("Compare towns", every region). Next for
   it: full fibre, house prices beyond England and Wales, pages for search engines.
3. **[Public transport, the rest](02-public-transport.md).** Built everywhere but Northern
   Ireland. Open: Great Britain's rail from Network Rail's own timetable, walking legs on the
   walk graph, a range of arrival times, the CodeRabbit follow-ups listed there.
4. **[New regions](05-new-regions.md).** The queue is empty: what's next needs research (which
   countries have open small-area data and a homes source), and Andrew's choice.
5. **[Hardening and housekeeping](07-hardening.md).** Partly done; each item there is marked.
6. **Alerts and a profile.** Asked for on 2026-12-06. **Email alerts shipped 2026-12-14** (lane E:
   no account, a few slots per region, `docs/superpowers/specs/2026-12-13-home-alerts-design.md`).
   Next for alerts: GB (an alerts-only fetch for its 3 slots), then perhaps paid alerts (Andrew).
   A profile that keeps searches is not designed yet.

Data refresh, analytics and feedback are lanes A and B above, not separate phases.

## Done

| Asked for | Status | Where |
|---|---|---|
| Copy the UK datasets from hf1; run, analyse and document the old app | Done 2026-11-28 | `docs/legacy/LEGACY-APP.md` |
| A static, free architecture on Cloudflare, future-proof for new regions | Done 2026-11-28 | `docs/ARCHITECTURE.md`, `docs/ADDING-A-REGION.md` |
| homearea.info live: walk, cycle, drive, deprivation, portal links | Shipped 2026-11-28 | `docs/OPERATIONS.md` |
| Walkability and independent criteria | Done 2026-11-29 (own OSM score, Pearson 0.91 vs Walk Score) | [03-independent-criteria-and-walkability.md](03-independent-criteria-and-walkability.md) |
| Better UX ("Guided cards") | Built 2026-11-29, critiqued then; the full re-audit is lane C | [01-ux-redesign.md](01-ux-redesign.md), [01-ux-critique-2026-11-29.md](01-ux-critique-2026-11-29.md) |
| Delete the legacy app from hf1, with a backup | Done 2026-11-29 | `TechUnsynced/home-area-helper-legacy-hf1-backup-2026-11-29.tar.zst` in Dropbox |
| All the old modes (bus, coach, train) | Built 2026-12-06, every region but Northern Ireland | [02-public-transport.md](02-public-transport.md) |
| USA state by state, then Europe and the rest | All 50 states and DC by 2026-12-08; the last countries 2026-12-11 | [05-new-regions.md](05-new-regions.md) |
| Homes on the site's own map | South Carolina 2026-11-30, then most regions | `listings/`, `docs/ARCHITECTURE.md` "Homes on the map" |

## Decisions already made (don't re-litigate without reason)

- Static first: the browser computes every search from pre-built data on R2. A live service is
  allowed where our own data can't answer as well (Andrew, 2026-12-06); every third-party API
  call goes through our backend, capped below the provider's limits and cached (2026-12-07).
  Every host the page talks to is in the CSP.
- Travel time means **arriving** at the target by 09:00 (the region's `arriveBy`) on a weekday. By
  public transport it is the quickest journey arriving in the last half hour before it; the wait
  after arriving isn't counted (2026-12-16).
- Area measures are ranked within the region (or its nations, provinces or states); a published
  index is used as published (2026-12-08).
- Results are rasters combined with AND/OR, vectorised at the end; portal links use keyholes.
- Driving shipped below its accuracy gate (`docs/ACCURACY.md`); phase 04.
- No region ships without a way to find homes (2026-12-06): the ladder in `docs/DATA-SOURCES.md`.
- Crime for the USA and the ADI: options and the permission request are recorded in
  [05-new-regions.md](05-new-regions.md); nothing ADI-derived is published without permission.
