# Countries in a night: twelve regions outside the USA — 2026-12-08

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #76, #77, #79, #80, #82)   **Status:** twelve regions live and checked in production (app 2.29.0, listings 0.11.0); France and Spain built but not shipped; fourteen more countries researched

## Summary
Andrew, before going to bed: add as many countries as possible overnight, easiest and
best-documented first, nothing in the USA (another session was adding US states at the same
time), with full permission to build, ship and verify in production. The night went into three
things: making a country cheap to add (one `Country` module, postcodes and address style described
by the data), running research and build agents in parallel (one a country), and shipping each
country as soon as it validated. The two sessions shared one disk and one `regions.json`; they
agreed a publish lock, ports, and who merges what.

## Andrew's instructions (2026-12-08)
- As many countries as possible, the ones with easy, good data first; follow the patterns already
  set for regions; no US work; coordinate with the US session if needed; build, ship and verify
  in production without asking.

## Decisions I made (check these)
- **The neighbourhood measure** is Andrew's call by the playbook, and he was asleep. The rule I
  applied everywhere: a published index whose single score has a protected characteristic among
  its ingredients is not used (New Zealand's NZDep: sole-parent families; Australia's SEIFA IRSD,
  IRSAD and IER: disability, one-parent families, poor English; Ireland's Pobal HP: lone parents,
  age dependency; Canada's CIMD: all four dimensions); an index with clean domains is used as
  published (New Zealand's IMD23, Northern Ireland's NIMDM 2017, as England's is); otherwise our
  own index from clean census measures, validated against the published one (Australia 0.90,
  Ireland 0.92, Sweden 0.997, Spain 0.83, France 0.98 on income). Where only income is open at
  small-area level (Norway, Belgium) the one filter is income, said as such.
- **Ireland and Northern Ireland shipped with the "no homes yet" apology.** Every Irish portal
  refused plain requests; going round a block needs his explicit yes (as Funda did). Daft's own
  gateway takes a map box (seen in public clients, never called).
- **Whole countries stayed one region** (his 2026-12-04 rule), Australia included: timetables are
  read on each feed's own clock, so "arrive by 09:00" is local in every state. Canada is the
  exception (a 6.5 GB extract): by province, as the USA is by state.
- **Northern Ireland has no public transport**: the Republic's feed reached it almost only with
  border-county buses, which would have switched "Bus" on with nothing behind it in Belfast.
- **Postcode points from GeoNames** (CC BY 4.0) where a country publishes none (New Zealand,
  Ireland's routing keys, Northern Ireland's BT codes, Sweden).
- Budgets and wording in the new listings adapters (daily lookups, "rooms less one" as bedrooms
  in Finland and Sweden, Bien'ici homes kept when placed within 250 m).

## What changed
- **`pipeline/hah/regions/country.py`**: `Country` (the countries' `UsState`), `PostcodeFormat`,
  `mobility_feeds`, `geonames_postcodes`, `register_postcodes`, `flix`. **`zones/index.py`**:
  `Indicator`, `deciles`, `number`, `combine`, `geojson_features`, `index_meta`, `write_zones`,
  level words for hardship and income. **`address_points.py`**: a `csv` schema (a register as one
  delimited file, streamed from its zip or gzip). **`area.py`** `country_outline`; **`basemap.py`**
  cut to an outline and split into files by zoom (`basemap.more`). **`transit.py`**: no region
  time zone means each feed on its own clock. **`publish.py`** re-reads `regions.json` before the
  flip. **`geocode.py`**: `build_pattern_postcodes`; letters with no accent folded (ø, æ, ß, ł, þ,
  ð) as the app folds them; a city's outline no longer displaces its point. Scripts:
  `make_country_area.py`, converters for G-NAF, BeST, CartoCiudad, RÚIAN, Iceland's register, and
  `make_search_corpus.py`'s `country_cases` (held-out register addresses, GeoNames places, postcodes).
- **App**: `geocode.postcode: "pattern"` with `postcodeFormat` (no app code per country),
  `countryNames`, `LANGUAGES` (nl, de, nb, sv, da, fi, is, fr, es, it, pt, cs, be); a full code
  falls back to its area (Eircode); a basemap in zoom bands (`pmbands` protocol); flags in
  `components/flags/countries.tsx`; the overview map covers the inhabited world; a clock in a
  country with a map puts it first; link builders for FINN.no, Immoweb, Fotocasa, athome.lu;
  `scripts/capture-example.mjs` (headless example pictures); weekly rents and source currencies.
- **Listings 0.8.0 to 0.11.0**: adapters `homesnz` (homes.co.nz), `viewau` (view.com.au), `oikotie`,
  `homeq`, `bienici`, `sreality`, and Redfin.ca through the Redfin adapter (`redfin_origin`); regions
  nz, au, fi, se, fr, cz, ca-on. Deployed to hf2 three times, each
  from a clean checkout of the branch with `origin/main` merged; contract check passed each time.
- **Docs**: `ADDING-A-REGION.md` "Adding a country the short way"; `DATA-SOURCES.md` "Countries
  added on 2026-12-08" (every source, per country) and the ladder table; `DATA.md` and `ACCURACY.md`
  per country; `PRODUCT.md`, `README.md`, roadmap 05.

## What is live
| Region | Address | Neighbourhood measure | Homes | Search, first right |
|---|---|---|---|---|
| New Zealand | `/nz` | IMD23 (University of Auckland), 8 filters | on our map: homes.co.nz | 97% of 260 |
| Ireland | `/ie` | own index, CSO Small Areas | apology (needs approval) | 99% of 260 |
| Northern Ireland | `/nir` | NIMDM 2017, 8 filters | apology | 100% of 160 |
| Norway | `/no` | household income per delområde | FINN links carry the area | 99% of 560 |
| Belgium | `/be` | income per statistical sector | Immoweb links carry the area | 97% of 560 |
| Australia | `/au` | own index per SA1, plus SEIFA IEO | on our map: view.com.au; box links | 91% of 552 |
| Sweden | `/se` | SCB's ingredients per DeSO | rentals on our map: HomeQ | 97% of 260 |
| Finland | `/fi` | own index, postcode areas | on our map: Oikotie | 97% of 260 |
| Iceland | `/is` | own index, 205 small areas | Igloo box link (rent) | 81% of 359 |
| Luxembourg | `/lu` | salaries and unemployment per commune | athome.lu links carry the area | 94% of 420 |
| Czechia | `/cz` | own index per municipality and city borough | on our map: Sreality; box links | 96% of 559 |
| Ontario | `/ca/on` | own index per dissemination area | for sale on our map: Redfin.ca; Kijiji link to rent | 91% of 530 |

Each was checked in production after its deploy: its journey (open the region's address, name a
real place, cycle 20 minutes, see areas) against homearea.info, and its named searches and corpus
against the live data. Listings were probed from hf2 for every new source (homes.co.nz,
view.com.au, HomeQ, Bien'ici, Sreality, Redfin.ca: all answered; Oikotie needs Finland's
published postcodes and was not probed).

**Built, not shipped:** France (zones, timetables, postcodes and the Bien'ici adapter are done; the
5 GB extract and a 26M-address build needed about 19 GB of disk the night didn't have) and Spain
(everything built; validation failed on three place-name shards over the size limit and address
search scored 56 to 67%: `DATA-SOURCES.md`, "Researched on 2026-12-08, not yet shipped", says what
each needs).

## Learnings / gotchas
- **Geofabrik throttles**: after about ten extracts in an hour it fell to 50 kB/s; openstreetmap.fr
  served France at 12 MB/s. Two sessions downloading at once made it worse.
- **Disk**: 106 GB free became 30 GB in two hours (two sessions, extracts, address registers,
  feeds). Delete a region's extract, clipped `.pbf` and `find` cache as soon as it is published.
- **`home` must be an area at a level `AdminAreas` reads**, or every place counts as abroad: put the
  country's level in `admin_levels` (most are 2; France's is 3, Northern Ireland's 4).
- **A region's box can be three times its country** (Norway's holds half of Sweden): a ring
  (`make_country_area.py`) for the data, the country's own outline for the basemap, bands by zoom
  when one file would pass 500 MB.
- **A squash merge and a long-lived branch**: with the other session merging too, union the shared
  JSON (thresholds, known places) key by key and take the next app version after main's.
  Otherwise: after each merge, `git merge origin/main` conflicts in
  every file changed since; the branch's side is the superset (`git checkout --ours`), after
  checking main gained nothing else.
- **Agents in one worktree** work if each creates only its own files and reports snippets for
  shared ones; `git add -A` of a folder picks up their half-written files (it did once).
- The city in `/lu` has the country's name: "Luxembourg" can't be a country name to drop.
- A dev server reloading under a journey test fails it once; rerun before believing it.

## Open threads & next steps
- **Andrew to decide**: go round the blocks for Daft (Ireland) and PropertyPal (Northern Ireland);
  a free Datafordeler key for Denmark (parish boundaries are the only blocker: the research is
  done); Germany's measure (GISD is flat inside cities; the census grid has rent but no income);
  whether the own indices and the income-only filters are the measures he wants.
- **Researched, not built** (`DATA-SOURCES.md`, "Researched on 2026-12-08, not yet shipped"; the
  full reports are in `docs/research/2026-12-08-countries/`): the rest of Canada (Quebec next: the
  province module is shared, the census file for every province is cached), Denmark, Germany,
  Hong Kong, Italy, Portugal, Switzerland, Austria, Estonia, Poland, Singapore, Mexico, Brazil, Chile.
- **France and Spain**: finish as that section says. France first: it is one heavy build away.
- The overview map has no shapes for Canadian provinces; `COUNTRIES` has no `ca` entry (Ontario is
  listed as its own row, "Canada" under its name, with Canada's flag).
- Northern Ireland's timetables: a TransXChange converter for Translink.
- Madrid's metro and Andalusia's interurban buses are missing from Spain's timetables; Hobart's
  and Canberra's buses from Australia's.
- Swedish names of Finnish towns ("Helsingfors", "Åbo") aren't indexed (`name:sv`).
- Listings adapters not built where a link already carries the area: FINN, Immoweb, Fotocasa,
  athome.lu ("aim for both").
- Timetables are for Tuesday 2026-12-15; Czech and several other feeds change in mid-December.
- TravelTime references for every new region (January, through the guard).

## Afterwards: Andrew's answers (2026-12-08, afternoon)
PR #82 (Ontario, the research write-up) merged as app 2.29.0 after main's US work (2.28.1): the shared
JSON files were unioned key by key. Finland, Czechia and Ontario were then checked in production
(journeys, named searches, corpora; Ontario's journey failed once and passed on a rerun). Andrew's
answers to "Decisions I made":

- **Neighbourhood measure: use the published index.** "If there's a public deprivation index dataset
  which can be used, we should use it. It's not our decision to make re. what characteristics are
  acceptable to include or not, that's the responsibility of the governments or other organizations
  who produce those scores." Where an index includes something sensitive, at most a subtle caution
  near the filter with the ethical reason in very few words. So Australia (SEIFA), Ireland (Pobal
  HP) and Ontario (CIMD) move from our own indices to the published ones.
- **Getting round a block is a standing yes**, "as long as we're not doing anything which could harm
  the underlying service, and as long as we ensure we strictly self-impose reasonable, low volume
  rate limits", so that even if the site is attacked we never pass high-volume traffic on to a
  source. Daft (Ireland) and PropertyPal (Northern Ireland) are next.
- **Canada per province was a workaround for the Mac's disk**, not a product choice (the 6.5 GB
  extract; two sessions on ~40 GB free). Andrew: use a country-wide dataset where there is one, and
  he is open to moving the build and publish pipeline off the MacBook (GitHub Actions, another
  cloud). Handoff: `docs/handoff/2026-12-08-cloud-build-pipeline-handoff.md`; Canada as one
  region, France and Spain wait on it.
- **Free accounts for API keys: allowed.** Claude may create them with his email (verifying through
  Gmail), his UK or US phone number, username `beveradb`, app name "Home Area Helper", and store
  the credentials in `~/Projects/beveradb/.envrc`. Done for **Datafordeler** (Denmark): an e-mail
  account, IT system "Home Area Helper", API key `homearea-pipeline` (`DATAFORDELER_API_KEY`;
  Datafordeler says a key takes up to 15 minutes to go live, and the first probe answered 401).
  Anything that costs money or needs an ID check (MitID) still goes to him.

Next, in a new session (`feat/…-indices-homes-denmark`): the published indices with the caution
note, homes for Ireland and Northern Ireland, then Denmark. In parallel, another session: the cloud
build.

## Afternoon: the answers carried out (PRs #89, #91; app 2.31.0, listings 0.12.0)
- **Published indices**, with a short caution beside the filter where an index counts protected
  characteristics (`caution` per indicator: zones meta, manifest, app): Australia SEIFA 2021 IRSD per
  SA1 (plus IEO, income, unemployment); Ireland Pobal HP 2022 per Small Area (Pobal's layer states
  no licence: recorded in `DATA-SOURCES.md`, ask pobalmaps@pobal.ie if it matters); every Canadian
  province StatCan's CIMD (four dimensions). GB and Northern Ireland got cautions too (disability
  benefits; English proficiency in England's education domain), shown at their next build (NIR's
  shows now). Audit table in `DATA-SOURCES.md`.
- **Homes**: Daft for Ireland (PropertyPal as fallback), PropertyPal for Northern Ireland, Boligsiden
  (buy) and BoligPortal (rent) for Denmark, through the JSON APIs behind their own sites. Strict
  limits: 100–150 lookups a source a day, at most 300 upstream requests, 4 s between requests
  (counted from a lookup's last request), 12 h cache, pauses after a refusal (PropertyPal's 401, a
  changed signing key, counts as one). Terms noted: Boligsiden's API robots.txt disallows all,
  BoligPortal's terms forbid automated use, PropertyPal's llms.txt asks agents to keep off its map.
- **Denmark** (`/dk`): own index of work and education per parish (Statistics Denmark; no
  published small-area index), DAGI parishes and 2.6 M DAR addresses from Datafordeler (the
  parameter is lower-case `apikey`), Rejseplanen timetables; 97% first right of 560.
- Republished and checked in production: `ie`, `nir`, `ca-on`, `au` (`2026-12-08b`), `dk`.
- **Gotchas**: a shallow fetch in any worktree makes the shared `.git` shallow ("refusing to merge
  unrelated histories"): `git fetch --unshallow origin`. Away from home, deploy listings with
  `HAH_HF2_HOST=homefanless2`. Network switches broke an extract download, the NTA feed (Ireland
  built without it once: watch for "transit feed …: no dates") and a basemap extract mid-build (a
  build that stops after `basemap` has no walkability or transit: run `--only walkability transit
  manifest`). `hah publish`'s cache purge now answers "Authentication error" (regions.json then
  takes up to 5 minutes at the edge).

## Related docs
- `docs/ADDING-A-REGION.md`, `docs/DATA-SOURCES.md` ("Countries added on 2026-12-08"),
  `docs/DATA.md`, `docs/ACCURACY.md`, `docs/roadmap/05-new-regions.md`
- Previous: `docs/sessions/2026-Q4/2026-12-07-public-transport.md`
