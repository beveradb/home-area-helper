# Phase: new regions (USA state by state, South Carolina first; Europe)

**Now (2026-12-13):** 80 regions are live, every US state and DC and 29 other regions
(`PRODUCT.md`, "Coverage"), and the queue is empty. What comes next needs research:
which countries have open small-area data and a source of homes (`docs/DATA-SOURCES.md`, the
playbook and "Homes for a new region"), then Andrew's choice. Everything below is the history of
how the first regions were chosen and built; "Europe (not researched yet)" is out of date: the
countries are in `docs/DATA-SOURCES.md`.

**Status:** South Carolina is **live** (2026-11-30, app 2.3.0, data `us-sc/2026-11-30`): roads
with a 30-mile border buffer, our own Census-based "Economic hardship" index, ZIP and place
search, walkability, a z13 basemap, US wording, and a "Where are you looking?" question. The
hand-off is the listings service (`listings/`, live on hf2); homes on the map are the next
step (`docs/superpowers/specs/2026-11-30-listings-service-design.md`). Not done: crime and
schools (no open small-area source), US driving accuracy (unmeasured), Europe (below). The
research and decisions that led here follow.

**North Carolina** (`us-nc`, `/us/nc`) was built on 2026-12-04 as the second state and the
first run of the playbook in `docs/DATA-SOURCES.md`: the same Census index (ranked within North
Carolina), roads clipped to a ring around the state rather than its rectangle, the state's own
address points (AddressNC, 6.3M rows, "free and unrestricted use") with two counties held out
as the answer key, and a scored corpus of 880 queries (84% first result right, 87% in the first five). Sources, sizes and spot checks:
`docs/DATA.md` "North Carolina"; what the run corrected in the instructions:
`docs/ADDING-A-REGION.md`.

**Texas** (`us-tx`, `/us/tx`) followed on the same day, as the first of Andrew's ten (Texas,
California, New York, then the Netherlands and the rest of Europe): every US state is now one
`UsState` (`regions/us_state.py`), the ring is drawn by `scripts/make_area.py`, the address
points are TxGIO's StratMap file (12.1M, CC0), and the corpus scores 72% first right (85% in
Waco's county, 46% in rural Milam with no points; 98% where the points are). About 0.9 GB a
version as stored. Details: `docs/DATA.md` "Texas", `docs/ACCURACY.md`.

**New York** (`us-ny`, `/us/ny`) was built on 2026-12-05, the second of the ten. Its address
points are the state's SAM file (6.6M, CC0, New York City included), read as NENA through field
aliases; the corpus scores 92% first right (OSM's own addresses are rich there). Its named
searches found three ranking faults that applied everywhere ("…, New York" dropped as the state,
a name matched through its state's words, towns over the state line given as context). 
**California** (`us-ca`, `/us/ca`) followed on the same day, the third of the ten. It has no
statewide address register: Andrew's OpenAddresses account gave all 112 county and city sources
(15.0M points after repeats; `scripts/make_openaddresses_csv.py`), and his rule is to use every
reachable source whatever its terms. The corpus scores 90% first right.

**The Netherlands** (`nl`, `/nl`) was built on 2026-12-05, the fourth of the ten and the first
metric, non-English region: the whole country, in English. Its neighbourhood measure is the
government's Leefbaarometer 2024 (CC0; Andrew's choice), as six filters (liveability and its five
dimensions) over 13,987 buurten; addresses and postcodes from the BAG (CC0); Dutch search (the
number after the street, compound street names, "1012 LG"). The corpus scores 96% first right.
No homes yet: Funda and Pararius stopped automated browsers before it could be learnt whether a
drawn area goes in a link. About 1.1 GB a version raw. Details: `docs/DATA.md` "Netherlands",
`docs/ACCURACY.md`. Next in Andrew's order then: Germany, France, Italy, Spain, Sweden and Norway, by how good
their open data is (all but Italy shipped by 2026-12-09). **The current queue of countries to
add is `DATA-SOURCES.md`, "Researched on 2026-12-08, not yet shipped", its "At a glance" table.**

**Countries in a night (2026-12-08).** Andrew asked for as many countries as could be added
overnight, easiest and best-documented first, while another session added US states. A country
became one `Country` (`regions/country.py`) with postcodes, language and country names described
in its manifest, so most need no app code; research and building ran in parallel, one agent a
country. New Zealand was first (`nz`, `/nz`): the University of Auckland's IMD23 over 2,285 SA2
areas (NZDep was set aside: sole-parent families are among its ingredients), twelve timetable
feeds, homes on our map from homes.co.nz. The rest, and what was set aside and why, are in
`docs/DATA-SOURCES.md`, "Countries added on 2026-12-08", and that night's session record.

The architecture supports it (region adapters plus a manifest the app reads); the adapter
contract is in `docs/ADDING-A-REGION.md`.

## Headlines

1. **The data is easy, the hand-off is not.** Roads, ZIPs, boundaries, a basemap and
   walkability all have clean, redistributable sources, and South Carolina is small (about
   170 MB per version against GB's 965 MB). But **no US portal tested takes a drawn polygon in
   a link** the way Zoopla, Rightmove and OnTheMarket do. The best a static page can do today
   is a bounding box.
2. **ADI is out on licence.** The Neighborhood Atlas terms forbid republishing. CDC SVI is
   usable, but two of its four themes are built from protected characteristics and should not
   be offered as a "better neighbourhood" filter.
3. **No crime or schools data** for South Carolina is both small-area and redistributable.
   The US launch would have walkability plus one socioeconomic measure.
4. **Storage is not a constraint.** Roughly 14 SC-sized states fit in R2's free 10 GB beside
   GB; the whole USA would cost well under $1 a month.
   (**Revised 2026-12-04:** it is becoming one. With the search index and address points a state
   is 400 to 600 MB a version; see "R2 storage budget".)

## South Carolina sources (checked 2026-11-29)

| Need | Source | Licence | Geography | Cadence | Size |
|---|---|---|---|---|---|
| Roads, places, POIs | Geofabrik `north-america/us/south-carolina-latest.osm.pbf` (redirects to a dated file) | ODbL 1.0; credit "© OpenStreetMap contributors" and say it is ODbL | — | Daily | 167 MB |
| Index (recommended) | CDC/ATSDR SVI 2022: `https://svi.cdc.gov/Documents/Data/2022/csv/states/SouthCarolina.csv` (ranked within SC); US file `SVI_2022_US.csv` (ranked nationally) | No SVI-specific licence; CDC's general policy is public domain with attribution | Census tract (1,317 in SC) | Every 2 years so far (2022 is latest, released May 2024); no schedule stated | 1 MB (US 61 MB) |
| Index (rejected) | Neighborhood Atlas ADI 2024 v4.0.1 | Login; "internal non-profit educational, research, and public health purposes"; no right to "republish, or redistribute" without written permission | Block group | Roughly yearly | — |
| Tract boundaries | Census cartographic `cb_2025_45_tract_500k.zip` (or TIGER 2026 `tl_2026_45_tract.zip`) | US government work, no copyright; cite the Census Bureau; don't use "TIGER/Line" in a product name | Tract; block groups also available (3,402) | Yearly | 1.3 MB (TIGER 10 MB) |
| ZIP geocoding | Census ZCTA gazetteer `2026_Gaz_zcta_national.zip` | US government work | ZCTA centroid; 33,791 nationally, about 424 with SC's `29` prefix | Yearly | 1 MB zipped, 2.4 MB text, whole USA |
| Basemap | Protomaps daily build, `pmtiles extract https://build.protomaps.com/<date>.pmtiles --bbox=-83.36,32.03,-78.54,35.22 --maxzoom=N` | ODbL produced work; visibly credit © OpenStreetMap | — | Daily | z12 39 MB, z13 88 MB, z14 186 MB, z15 386 MB (dry-run, bbox) |
| Walkability | Our own score from the same OSM extract | ODbL | 100 m grid | With the OSM build | est. under 10 MB |
| Crime | None usable | — | — | — | — |
| Schools | None usable yet | — | — | — | — |
| Transit (later) | CARTA `data.trilliumtransit.com/gtfs/carta-sc-us/carta-sc-us.zip`; COMET `comet.mapstrat.com/current/google_transit.zip`; Greenlink feed URL unconfirmed | None stated | — | — | 1–2 MB each |

Notes on each:

- **Roads.** A trial build of the SC extract with the unchanged GB profiles took 42 s and
  wrote 108 MB (walk 48, cycle 41, drive 21; 1.6M walk nodes). Two things to fix in the
  build: the drive graph logged a divide-by-zero (some edge has speed 0, probably a
  `maxspeed=0` or unparsed value), and `_DRIVE_DEFAULT_KMH` is British (motorway 112 km/h,
  residential 30 km/h). US defaults need their own profile parameter, and US driving has no
  reference isochrones yet, so its accuracy would be unmeasured at launch.
- **Cross-border commutes.** A state-shaped region cuts metros in half (Charlotte, Augusta
  and Savannah all sit on SC's border). Build roads for the state plus a buffer (suggest 30
  miles) even though zones stop at the state line.
- **SVI.** Columns: `FIPS` (11-digit tract), `RPL_THEMES` (overall) and `RPL_THEME1`–`4`,
  all percentiles 0–1 where **higher is more vulnerable**, so invert to our deciles. `-999`
  means missing. The site was taken down in early 2025 and restored; mirrors reportedly exist
  (Public Environmental Data Partners), so keep the downloaded file in `hah-data-cache`.
  The four themes:
  1. Socioeconomic status: poverty, unemployment, housing cost burden, no high-school
     diploma, no health insurance.
  2. Household characteristics: age 65+, age 17 and under, disability, single-parent
     households, English proficiency.
  3. Racial and ethnic minority status.
  4. Housing type and transportation: multi-unit buildings, mobile homes, crowding, no
     vehicle, group quarters.
- **Themes 2 and 3 must not be filters, and that taints the overall figure.** They measure
  age, disability, family status, language and race. A home-search tool that ranks
  neighbourhoods "better" by those is steering, whatever the Fair Housing Act strictly
  requires of a non-broker. `RPL_THEMES` includes them. The clean options are Theme 1 alone,
  or our own index from ACS (next point).
- **Own index from ACS 5-year (alternative).** Public domain, works at block-group level
  (three times finer than tracts), and we choose the ingredients (poverty, income,
  unemployment, education, housing cost). Costs: we design and defend the method ourselves,
  block-group ACS estimates are noisy, and the API needs the notice "This product uses the
  Census Bureau Data API but is not endorsed or certified by the Census Bureau". Table list
  and block-group availability still to confirm.
- **Other indices looked at.** Census Community Resilience Estimates (tract, open, but about
  disaster resilience). Opportunity Atlas (tract, 2018, no licence text). Child Opportunity
  Index (licence unverified). EPA EJScreen (removed by EPA in 2025; mirrors only).
  Distressed Communities Index (ZIP only, proprietary).
- **Crime.** FBI data is per agency, SLED publishes county and agency PDFs, Charleston's open
  data has no incident layer, Columbia and Greenville have dashboards only. Skip.
- **Schools.** SC School Report Cards has per-school files but no terms of use; NCES school
  locations are open, but attendance boundaries date from 2015–16; Stanford SEDA forbids
  republishing. Skip for now; "distance to a well-rated school" could be a later criterion if
  the report-card terms are clarified.
- **ZIPs.** The gazetteer is pipe-delimited with no place names, and ZCTAs are not exactly
  USPS ZIPs (PO-box-only ZIPs are missing). One file covers every state, so build the ZIP
  geocoder once for the USA, sharded by 3-digit prefix, and teach `app/src/geocode.ts` a
  5-digit pattern chosen by the manifest.
- **Walkability.** The score was calibrated on Austin, so the USA is its validated case
  (Pearson 0.91 against Walk Score). The risk is thinner OSM shop and café coverage in
  smaller Southern towns; no study measures it. Overture Places (CDLA Permissive 2.0, which
  places no conditions on derived results) is the fallback if SC scores look empty. EPA's
  National Walkability Index (block group, 2021) can serve as a sanity check.
- **Basemap.** SC at z13 or z14 is still far below the 500 MB object limit, so it can be
  sharper than GB's z12.

## Property portals (tested in Chrome, 2026-11-29)

| Portal | Bounding box in a link | Drawn polygon in a link | Tested |
|---|---|---|---|
| Zillow | Yes: `searchQueryState.mapBounds` (281 results for the Charleston peninsula) | No. Needs a `customRegionId` minted by Zillow's server | Yes, until its bot wall blocked the session |
| Redfin | Yes: `/city/<id>/SC/Charleston/filter/viewport=N:S:E:W` (244 homes) | No. The drawn shape is kept in browser history state, not the URL | Yes |
| Realtor.com | Reported: `?view=map&pos=N,W,S,E,zoom` | Maybe: a 2022 scraper used `&qdm=true&points=<encoded polyline, lng/lat order>` | **No**: HTTP 429 to the automated browser both times |
| Compass | Yes: `/homes-for-sale/_map/mapview=N,E,S,W/` (289 homes) | No (server-side shape ids) | Bounds only |
| Apartments.com, Homes.com, HotPads, Trulia, Zumper, Movoto | Opaque tokens or undocumented | No evidence | No |

Detail:

- **Zillow.** `GET` or `POST /search/GetSearchPageCustomRegion.htm` with
  `clipPolygon=lat,lon|lat,lon|…` still returns an id with no login. A keyholed ring (outer
  square plus a hole joined by a slit) and a 500-vertex ring both got ids; 3,000 vertices
  returned `null`. The response has no `Access-Control-Allow-Origin` header, so a page on
  homearea.info cannot read it, and our CSP forbids the request anyway. Inline
  `clipPolygon` and `customRegionPolygonWkt` in `searchQueryState` were not checked: the
  "press and hold" wall appeared after about ten automated page loads. **Whether an id-based
  link honours the hole is untested.** How long an id lives is unknown.
- **Redfin.** Its internal API accepts `user_poly=lon lat,lon lat,…`, but six page-URL
  variants carrying it were all redirected to the plain city page. Drawing a shape with the
  site's own tool left the address bar on `/filter/viewport=…` with the polygon only in
  `history.state`. The `/city/<id>/` path needs Redfin's numeric city id (Charleston is
  3478), which we would have to look up per place; whether a state-level path accepts
  `viewport` is untested. A text search of the live terms (updated 2025-09-29) found no
  deep-linking clause, though a third-party summary claims one: read the terms before shipping.
- **Realtor.com.** Kasada answered 429 on the first request. A person in an ordinary browser
  should paste these two and see whether the second draws a square over the peninsula:
  - `https://www.realtor.com/realestateandhomes-search/Charleston_SC?view=map&pos=32.82,-79.99,32.76,-79.9,13`
  - `https://www.realtor.com/realestateandhomes-search/Charleston_SC?view=map&pos=32.82,-79.99,32.76,-79.9,13&qdm=true&points=~d%60gNok_gE_yF%3F%3F_yF~xF%3F%3F~xF`

  If the second works, Realtor.com is the one US portal that fits the existing
  encoded-polyline builders (with lng/lat swapped), and holes and URL length need the same
  measurements GB got.
- **Bot walls.** Zillow and Realtor.com both run them. Ordinary visitors arriving from a
  link are sometimes challenged; there is no data on how often.

What that leaves:

- **A. Bounding-box links** to Zillow, Redfin and Compass, labelled honestly ("opens the map
  around this area; homes outside the outline will show too"). Works today, static, weak.
- **B. Realtor.com polygon links**, if the manual test passes.
- **C. A small Cloudflare Worker** that asks Zillow for a `customRegionId`. It would give
  true polygon links, but it adds a server, calls an undocumented endpoint from a data-centre
  address behind a bot wall, and breaks "no runtime third parties". Not recommended.
- **D. In-site listings**, already on the roadmap as a later phase, matter more for the USA
  than for GB for this reason.

## Multi-region UX

Today the app loads the first region in `regions.json`, share links carry no region, and the
geocoder is per region.

| Approach | For | Against |
|---|---|---|
| **A question before step 1** ("Where are you looking?": country, then state) | Explicit; no extra data; fits the step flow; needed anyway because data is per state | One more tap on a first visit |
| **Detect from the place searched** | No question | Needs a gazetteer spanning every region before any region is loaded; neighbourhood-first searches start with no place; breaks down at 50 states |
| **Address per region** (`homearea.info/us/sc`) | Linkable, good for search engines | Still needs a way to choose on the bare domain |

Recommendation: the question, pre-selected from the browser's language and time zone (no
network call), remembered, and skipped when only one region is likely. Give each region a
path as well so links and search results land in the right place. A share link gains a region
id; links without one mean `gb`. Saved searches are tagged the same way.

## Wording for the USA

The words are British and assume a deprivation index. Changes needed, all data-driven:

- **Spelling and terms** from a manifest `locale` (`en-GB`, `en-US`): neighborhood, ZIP code,
  "by bike" and "bike" where GB says "cycle", "30 min drive", sidewalks.
- **The index name and its levels move into the manifest** with each indicator (label, help,
  level words, end captions), so `criteria.ts` stops hard-coding `DECILE_LEVELS` and the
  `"Deprivation"` chip name. `FEATURED_INDICATORS` moves there too.
- **Suggested US wording for SVI Theme 1:** label "Economic hardship"; help "Poverty,
  unemployment, housing costs, schooling and health insurance, from CDC's Social
  Vulnerability Index. Compared with the rest of South Carolina."; levels "Any", "Avoid the
  highest 30%", "Lower half", "Lowest 30%", "Lowest 10%". This describes the measure and
  avoids calling places or people "best" and "worst".
- **`decileNote`:** "Ranked among South Carolina census tracts" (state ranking matches GB's
  "within each nation"; the US-wide file is the alternative once several states are live).
- **"Nations" in the manifest** (`zones.nations`, `missingIn`) are really sub-areas with
  their own index. For a state there is one; no change needed, but the name is misleading.
- **The example card** needs a South Carolina search and capture (`app/src/examples.ts`).

## Units

`manifest.units` is already `imperial` for GB and suits the USA unchanged (miles, sq miles,
minutes). One bug to fix before a metric region: `areaChip` in `words.ts` says "miles" for
metric regions too, and the search radius is stored in miles.

## R2 storage budget

Free tier: 10 GB-month, 1M Class A and 10M Class B operations, free egress; then $0.015 per
GB-month. Objects over 512 MB are not edge-cached. Two versions of each region are kept since
2026-12-04 (three before).

**Andrew's decisions, 2026-12-04:** R2 may pass the free tier, up to about $5 a month; keep two
versions of each region; the next ten regions are Texas, California, New York, then the
Netherlands, then Germany, France, Italy, Spain, Sweden and Norway by how good their open data
is; whole countries, one region each; the interface stays in English. Estimated storage for all
ten: about 14 GB a version (from their OSM extract sizes at the Carolinas' and GB's ratios),
about $0.35 a month above the free tier with two versions kept.

| Region | Per version | Three versions |
|---|---|---|
| Great Britain (measured) | 965 MB (roads 796, geocode 63, zones 53, walkability 43, basemap 15) | 2.9 GB |
| South Carolina (roads measured, rest estimated; 2026-11-29) | about 170 MB at basemap z12 (roads 108, basemap 39, geocode under 10, walkability under 10, zones about 3); about 320 MB at z14 | 0.5–1.0 GB |
| South Carolina (measured 2026-12-04, build `2026-12-03b`: z13 basemap, the search index, 911 address points) | 392 MB (roads 152, basemap 140, addresses 71, named things 18, walkability 9, zones 3) | 1.2 GB |
| North Carolina (measured 2026-12-04) | 582 MB (basemap 235, roads 194, addresses 110, named things 24, walkability 12, zones 6) | 1.75 GB |
| Texas (measured 2026-12-04) | about 900 MB (basemap 344, roads 317, addresses 169, named things 34, walkability 17, zones 11) | 2.7 GB (1.8 GB at the two versions now kept) |
| Whole USA (extrapolated from 12.3 GB of OSM at SC's ratio) | 8–10 GB | 25–30 GB, about $0.30–0.45 a month |

**As of 2026-12-04 the estimate above is out of date.** The search index and the address points
were not in it: a state with its address register is 400 to 600 MB a version, not 170. R2 held
3.3 GB before North Carolina (Great Britain and South Carolina, up to three versions each);
North Carolina adds 0.58 GB a version, 1.75 GB once it has three: **about 5 GB of the 10 GB.
Three or four more states of this size fit, not fourteen.** The levers, in order of what they
save: keep two versions of a region instead of three (a third), a z12 basemap for a state (North
Carolina's would be 96 MB instead of 228), clip the basemap to the region's ring, or pay ($0.015
per GB-month; Andrew hasn't been asked).

**Decided the same day (Andrew):** two versions kept, and up to about $5 a month beyond the
free tier. With Texas (about 0.9 GB a version) and every region at two versions, R2 holds about
2 × (1.07 + 0.39 + 0.58 + 0.9) ≈ 5.9 GB once each region has been republished once (old third
versions go at a region's next publish).

(The original estimate:) GB plus roughly 14 SC-sized states fits in the free tier with three versions each. Larger
states scale with their extract (Texas 729 MB and California 1.34 GB of OSM against SC's 167).
Ways to stretch it if ever needed: keep two versions for regions that rarely change, or
publish unchanged files once and point several versions at them.

## Proposed plan (after the decisions)

1. **Manifest and app groundwork, GB unchanged:** indicator wording, featured flags and
   `locale` in the manifest (schema, `manifest.py`, `engine/src/manifest.ts` together);
   `criteria.ts` and `words.ts` read them; region id in share links and saved searches;
   portal ids widened beyond the three GB ones. Regenerate fixtures.
2. **Pipeline adapter `us_sc.py`:** OSM with a border buffer, a US drive-speed profile, SVI
   zones on tract boundaries, the national ZCTA geocoder, basemap, walkability, manifest.
   Fix the zero-speed edge. Spot-check walkability in Charleston, Columbia and Greenville.
3. **Region choice in the app,** as decided.
4. **Portal builders** in `engine/src/portals.ts` for the chosen portals, with honest labels
   for bounding-box links.
5. **Driving check:** find or generate US reference isochrones and record accuracy in
   `docs/ACCURACY.md` before tuning anything.
6. Publish `us-sc`, verify in production, update PRODUCT.md (coverage, voice per locale),
   DESIGN.md (wording rule), ADDING-A-REGION.md and DATA.md.

Done when South Carolina is live with roads, an index, ZIP geocoding and at least one portal.

## Andrew's answers (2026-11-30)

- **Region choice:** a question before step 1 (guessed default, remembered, a path per
  region, region id in share links). Decided.
- **Portals:** bring in-site listings forward instead of launching on bounding-box links.
  That phase has no roadmap file yet and conflicts with "no runtime third parties" as
  written, so it needs its own design discussion before the US build's hand-off is settled.
- **Crime and schools:** fine to launch without them, but dig deeper for a crime source
  first (second research pass under way).
- **Roads 30 miles past the state line:** yes.
- **Index:** build our own standardised index from Census ACS data at block-group level
  (decided after the second pass below). Andrew is also asking UW–Madison for permission to
  show ADI; if they grant it, ADI can be added as a second indicator. ADI data is not
  published until they do.
- **Order:** the in-site listings design discussion comes before the US build. Andrew
  suspects the US region is not useful without it.
- **Crime:** disappointing; wants a later phase to add it for as many states, or cities
  where a state has nothing, as possible (agency-level figures, city point feeds, records
  requests).

## Second pass (2026-11-30): crime, and ADI against the alternatives

### Crime

There is no open crime data below agency level for South Carolina as a whole. What exists:

| Option | Coverage | Resolution | Licence | Verdict |
|---|---|---|---|---|
| FBI/SLED agency figures joined to Census places, sheriffs taking the county remainder | Statewide; about 71% of SC's 288 agencies reported a full 2024 | City or county | Federal data (no explicit statement found) | The only option that covers the state and extends to other states. Not neighbourhood level |
| Charleston PD incidents: `services2.arcgis.com/tQaXW7Zb1Vphzvgd/arcgis/rest/services/PDI_Reported_Incidents/FeatureServer/0` | City of Charleston, 2021 to Nov 2026, 25,520 rows, updated weekly | Point | Public domain under the city's open data policy | Usable, violent and property rows only |
| North Charleston, Mount Pleasant, West Columbia, Greenville (city) feeds | One city each | Point | None stated | Stale (last data 2020 to Feb 2025); ask the agency first |
| Columbia PD | City | Point | Disclaimer only | Arrests only, to 2024; arrests are not crimes |
| Horry County PD | Unincorporated Horry | Point | None stated | A rolling 24–48 hour window; would need a year of daily harvesting |
| LexisNexis Community Crime Map, CrimeMapping.com | Richland, Lexington, Columbia and others | Point | Copying prohibited | Do not use |
| CrimeRisk, NeighborhoodScout, Crimeometer | National | Block group or point | Commercial | Outside an open-data project |

- **Charleston's feed is a subset.** 60% of its rows are drug and weapon offences; it has no
  general theft, shoplifting, simple assault or vandalism. A "crime" layer from it would
  mostly map drug enforcement unless limited to the violent and property rows, and even then
  it under-counts.
- Nothing was found for Richland, Lexington, Charleston, Greenville, York or Beaufort county
  sheriffs, Spartanburg or Myrtle Beach. Greenville County dropped its public crime map in
  2025.
- NIBRS has no address or coordinates, only the agency and a location type.
- **Honest ceiling today:** a coarse agency-level figure everywhere (one value per town or
  county, which is not what the GB "Crime" criterion means), plus a point-based layer for the
  City of Charleston. A neighbourhood crime criterion for SC is not achievable from open data.
  Records requests to individual agencies are the only route to more.

### ADI: what it is, and whether it is the best data

- **Ingredients (17):** poverty (two measures), income disparity, median family income,
  schooling (two), white-collar share, unemployment, median home value, rent and mortgage,
  single-parent households, owner-occupation, crowding, no vehicle, no complete plumbing, no
  internet. The 2024 release reportedly uses ACS 2020–2024. UW publishes ranks only: a
  national percentile and a state decile per block group.
- **Its construction is disputed.** The inputs are not standardised before weighting, so
  the dollar-valued ones swamp the rest. Petterson (2023): "Just 2 measures—median income
  and median home value—account for 98.8% … of the unstandardized ADI score." Hannan et al.
  (Health Affairs 2023) concluded ADI scores for New York block groups "are mainly
  representative of median home value". UW defends the index and its changelog shows no move
  to standardisation in v4.
- **In practice** the published ADI is close to a home-value and income ranking. For a
  house-hunting tool that is not useless, but it is not the broad deprivation measure its
  name suggests, and it under-rates deprivation in expensive cities.
- **Permission:** no email or process is published; the only route is the contact form at
  `neighborhoodatlas.medicine.wisc.edu/contact`. "Neighborhood Atlas" is a registered
  trademark.
- **An ADI-style index can be computed from public ACS data with no UW file and no
  permission.** Open implementations: `sociome` (R, MIT; Singh's method with loadings
  re-estimated over a chosen reference area) and `ndi` (R, Apache-2.0; Messer's Neighborhood
  Deprivation Index and others). Standardising the inputs first avoids the flaw above. It
  will not match UW's ranks, and should not be called "the ADI".
- **Other published methods computable from ACS:** the Robert Graham Center's Social
  Deprivation Index (seven measures, tract and ZCTA, loadings published), the NCI/Yost
  index (seven variables), the Index of Concentration at the Extremes.

**Revised recommendation:** our own standardised index from ACS at block-group level, using
a published method (Messer's NDI or a standardised Singh/ADI) so the method is citable and
the data is public domain. It is finer than SVI, free of protected characteristics, free of
the permission question, and avoids ADI's home-value problem. SVI Theme 1 remains the quick
fallback. Asking UW for ADI permission is still possible but no longer looks worth waiting on.

## Decisions for Andrew (as asked)

1. **Which index?** SVI Theme 1 only (recommended), our own ACS index at block-group level,
   or SVI overall (not recommended: it includes race, age, disability and family status).
2. **Which portals, given none takes a polygon?** Bounding-box links to Zillow, Redfin and
   Compass now, plus Realtor.com polygons if your manual test of the two links above passes
   (recommended); or wait for in-site listings; or the Zillow worker.
3. **How should region choice work?** A question before step 1 with a guessed default and a
   path per region (recommended), or detection from the place searched.

Also worth a yes or no: launch without crime and schools, and build roads 30 miles past the
state line.

## Still unverified

- Whether a Zillow `customRegionId` link honours holes, and how long ids last.
- Realtor.com's `points=` format in 2026, its holes and its length limit.
- Whether Redfin accepts `viewport` on a state-level path.
- The ACS table list and block-group availability for an own index.
- OSM POI coverage in South Carolina's smaller towns.
- Greenlink's GTFS URL, and licences for all three SC feeds.

## Europe (not researched yet)

Pick 2–3 countries with clean small-area indices. Candidates:
- Ireland: Pobal HP Deprivation Index (small areas).
- Netherlands: CBS wijken & buurten statistics; the "Leefbaarometer" liveability score.
- France: INSEE Filosofi income per IRIS/200 m grid.
- Belgium and Denmark: national statistics offices' small-area data.

Plus portals per country (Daft.ie, Funda, SeLoger/Leboncoin…) and whether they accept polygons
in URLs.
