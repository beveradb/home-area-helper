# Chile (`cl`): implementation report, 2026-12-10

Branch `feat/sess-20261210-add-cl` (worktree `home-area-helper-cl`). Built only in the cloud
(`hah cloud build cl --corpus --size small`). The research report is `cl.md`; what shipped is in
`DATA-SOURCES.md` and `DATA.md`, "Chile (`cl`)".

## Decisions (session's, for Andrew to check)

1. **Our own index, not the ISMT.** The one published small-area index (Observatorio de Ciudades
   UC's ISMT) is the 2017 census on 2017's zones; no 2024 edition exists yet. Ours, per urban census
   zone of the 2024 census (4,835 zones of 100 people or more): adults' years of schooling, the
   share of workers who are managers, professionals or technicians (the census asks no income),
   and unemployment, equal weights. Housing (overcrowding, homes beyond repair, allegados) stands
   beside it. Per commune it agrees with the ISMT at Spearman 0.72. Rural localities (median 106
   people) are unshaded. INE's licence is **CC BY-SA 4.0**: our zone tiles are share-alike.
2. **Addresses: INE's census addresses, found on OpenAddresses** (`cl/countrywide`, served without a
   login; the research said there was no register): 3.65 million numbered doors. INE writes most
   streets without their kind or accents, so each takes the spelling of the OSM street nearby with
   the same core name ("IRARRAZAVAL" is filed as "Avenida Irarrázaval").
3. **Held out for the answer key: Ñuñoa and Vitacura**, where OSM numbers about half of INE's doors
   (Vitacura 55%, Ñuñoa 51%; elsewhere much less: Concepción 8%).
4. **No postcodes.** Correos' codes are almost never written; GeoNames has one per commune.
5. **Timetables:** Santiago's DTPM feed (its current file read from DTPM's page at build time),
   **the regions' city buses from DTPR** (19 systems: Valparaíso, Concepción, Temuco, Antofagasta,
   Iquique, Puerto Montt, Valdivia, Osorno, Punta Arenas …) whose files ended on 2025-12-31 and are
   read on the same weekday a year back, and FlixBus's Chilean coaches (`gtfs_generic_chile`, not
   `_cl`). Day pinned to Tuesday 2026-12-15 (DTPM's file ends 2026-12-31). **Rebuild transit in
   January.** Not used, for Andrew: the Red Regional app's keyless backend (current, 23 cities incl.
   Rancagua, Talca, La Serena–Coquimbo, Arica and Metro Valparaíso's trains) is unofficial and has
   no trip times. No EFE regional train has a timetable anywhere.
6. **Homes: Goplaceit on the map** (its website's map list by box, plain requests, 150 lookups a
   day, 4 s apart; prices come in dollars at Goplaceit's fixed rate and are turned back into
   pesos), then **Portal Inmobiliario** through a Chilean IP (Mercado Libre's captcha wall stops most
   tries; 40 a day). Links: **Portal Inmobiliario's map view by box** (no Chilean portal takes a drawn
   area). Mercado Libre's terms forbid automated access (standing yes on blocks). Goplaceit gives no
   address or title.
7. The default view opens on Santiago (zoom 9.6); the region is the mainland with Chiloé and the
   southern islands, without Easter Island or Juan Fernández.
8. Search reads Chilean addresses: "Pje.", "Gral.", "Pdte.", "Libertador B. O'Higgins", "Depto.",
   "Of.", "Block 3 Depto 21", and a region at the end ("Región Metropolitana", "RM", "V Región"),
   in the shared `tidySpanish`.

## Build and numbers

- Runs: `20261210-222744-93bf` (spot, taken back during roads, nothing saved: `--detach` doesn't
  retry); `20261210-225419-e024` (on demand, small: zones, roads, geocode, basemap; **walkability
  ran out of memory on 32 GB**, exit 137); `20261210-232359-8f87` (large, `--from` it: walkability,
  transit, manifest; validate failed only because `--cache` left out `basemap`, so the basemap's
  links pointed nowhere); `20261210-233106-fa07` (`--from` both, with the basemap cache:
  `hah validate` 22 checks, 0 failed; the corpus). Use `--size large` for Chile next time.
- **Published `cl/2026-12-10`** (run `20261210-234844-455f`, `--step-by-step --steps manifest --from`
  the two build runs): validated against live, `hah plausible` 0 blocking, live. Cloudflare's cache
  purge answered "Authentication error" (a warning; new version, nothing cached). Live corpus 90%
  first right; the 12 named searches pass on data.homearea.info.
- Zones 4,835; addresses 3,610,324 INE doors (39,915 held out) and 571,435 OSM; transit 1,026,322
  connections from 21 feeds, none at 0 (DTPM 459,055; DTPR 567,136 across 19 cities; FlixBus 131).
- `hah plausible cl`: 0 blocking, 0 warnings. 30 minutes from central Santiago: walk 14.0 km², any
  public transport 146.7 (10.5×).
- Search corpus: 450 cases, 90% first right (addresses 84–88%, towns 99%, villages 93%); the 12
  named searches pass.

## Left undone

- **January:** rebuild transit (DTPM's file ends 2026-12-31; the DTPR files may be refreshed) and
  drop the pinned date; re-read the DTPR files' URLs from its WordPress API.
- Rancagua, Talca, La Serena–Coquimbo, Arica: no timetable (the Red Regional app's backend has
  stops and hours, no times: Andrew's call). No regional train anywhere.
- Within Santiago, an OSM street with no INE door is filed under the nearest city ("Santiago"), not
  its commune: a held-out "Campoamor 3140, Ñuñoa" can land on a Campoamor elsewhere.
- TravelTime references (ask first).
