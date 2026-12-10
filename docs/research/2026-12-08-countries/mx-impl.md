# Mexico (`mx`): implementation report, 2026-12-09/10

Branch `feat/sess-20261209-add-mx` (worktree `home-area-helper-mx`). Built only in the cloud
(`hah cloud run`, large on-demand builders: spot had no capacity at the start). The research report
is `mx.md`; what shipped is in `DATA-SOURCES.md` and `DATA.md`, "Mexico (`mx`)".

## Decisions (session's, for Andrew to check)

1. **CONAPO's urban marginalisation index 2020, as published**, ranked into tenths per urban AGEB
   (50,790 tracts, 98.9 million people). No caution: its eleven ingredients are schooling, health
   cover, housing and goods, none protected. Rural Mexico is unshaded (CONAPO's locality index is on
   another scale). Beside it, two of our own sums of its published shares: education and housing.
2. **Addresses: INEGI's, found on OpenAddresses** (`mx/countrywide`, served without a login: the
   research said there was no register). 12.9 million doors with a number of 31.2 million rows.
   Mexico City's are filed under the city, not the alcaldía, as people and OSM write them.
   INEGI's spelled-out days ("Veintisiete de Octubre") are written in figures.
3. **Held out for the answer key: Irapuato and Lagos de Moreno**, where OSM numbers 99% and 96% of
   INEGI's doors (Guanajuato's addresses were imported into OSM; 7.7% nationally).
4. **Timetables: every schedule feed on Codeando México's hub**, with Mexico City's SEMOVI feed read
   on the same weekday inside its 2025 services (`Feed.within`, new): twelve of its thirteen
   services, the Metro's among them, end on 2025-12-31, so it would otherwise have had Metro at 0.
   **Five feeds left out for made-up times**: Toluca (every route every 5 minutes, a stop every few
   metres: 7.7 million connections) and four timed at a constant 48.7 km/h as the crow flies
   (Oaxaca's concession routes, Puerto Escondido, Uruapan, Zitácuaro), which made central Oaxaca's
   30 minutes by bus reach 176 km². Built for Tuesday 2026-12-15 (`HAH_TRANSIT_DATE`; Jalisco's and
   Yucatán's files end 2026-12-31). **Rebuild transit in January.**
5. **Plausibility rule changed** (`engine/plausible/checks.ts`): a city with no timetabled stop
   within 5 km now warns `no-timetable` instead of failing `transit-beats-walk`/`transit-region`
   (a city with stops and no service still fails, as Canada's did). Tijuana, Puebla and Ecatepec
   have no open timetable; accepted in `plausible_accepted.json`.
6. **Homes: Inmuebles24 on the map** (its own website search with the cell as a polygon, only
   through a Mexican residential IP: Cloudflare refuses others; 100 lookups a day, 4 s apart), then
   **Casas y Terrenos** (box search, direct). Both portals' terms forbid automated searching; the
   standing yes on blocks applies. **Mercado Libre box links** (no Mexican portal takes a drawn area
   in a link). Inmuebles24 shows only its newest 60 homes a lookup; swapping the order in
   `listings/hah_listings/config.py` gives up to 480 from Casas y Terrenos where it is strong
   (Mexico City, Guadalajara) but few in Monterrey.
7. Search reads Mexican addresses: "#", "No.", "Int.", "C.P.", the colonia and "Centro" left out
   before the town, "CDMX", states' short forms ("N.L."), Mérida's "Calle 60 #500 x 55 y 57". All in
   `tidySpanish`, so Spain's searches get the harmless parts too.

## Numbers

- Zones: 50,790 urban AGEBs, all joined to INEGI's 2020 frame.
- Addresses: 12,752,808 INEGI doors in the index (111,462 held out); 1,107,019 OSM numbers; 32,908
  postcodes.
- Transit (2026-12-15, 07:00–09:00): 1,170,478 connections, 40,176 stops, 13 feeds, none at 0:
  bus 1,152,568, metro 15,887 (Mexico City 13,889, Guadalajara's Mi Tren 1,998), light rail 1,002,
  Cablebús 872, rail 149. 30 minutes from Bellas Artes: walking 13.7 km², any public transport 93.7.
- `hah validate`: 23 checks, 0 failed. `hah plausible`: 0 blocking, 6 accepted warnings.
- Search corpus: 660 cases, **86% first right** (addresses 88–93%, towns 96%, postcodes 100%,
  villages 59%: bare village names are shared by dozens of places in Mexico).

## Runs

- `20261209-214547-42b5`: zones, roads, walkability, basemap, transit, OSM coverage.
- `20261210-012319-e9d7`: addresses, geocode, transit, validate, corpus (the validated build).
- `20261210-020101-ff29`: basemap again and the publish (`mx/2026-12-09`).
- Earlier runs failed on GDAL and the zip (`20261209-210741-f7b3`, `-213047-b698`), a basemap
  folder synced by name (`-213321-24f6`), and basemap links from a `--from` chain (`-215834-948e`).
  Lesson: `--cache` takes folders, never a file (it makes a folder of the file's name).

## Left undone

- TravelTime measurement (ask Andrew first).
- Monterrey, Puebla, León, Tijuana, Juárez, Torreón: no open timetable found; intercity coaches none.
- Lamudi, Vivanuncios, Propiedades.com and Mercado Libre's listings answered through the proxy:
  not built.
- The colonia-level index (CONAPO `IMC_2020`) and the rural locality index: not used.
- The listings service needs a deploy (Inmuebles24 and Casas y Terrenos adapters, region `mx`).
