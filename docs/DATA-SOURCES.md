# Data sources: catalogue and playbook

Every data source homearea.info has used, tested, rejected or researched, for Great Britain
(`gb`), South Carolina (`us-sc`) and North Carolina (`us-nc`, built 2026-12-04, the playbook's
first run), and a playbook for finding sources for the next region.
Two jobs, in that order:

1. **A record.** What each source is, where it comes from, what licence it has, what the app
   uses it for and which code reads it, how well it worked (with numbers), and what went wrong
   on the way.
2. **A playbook.** What kinds of source have worked for each thing the app needs, where to look
   first in a new country or state, and how to decide a source is good enough. The aim, in
   Andrew's words (2026-12-03), is to reuse "common patterns and ideas which worked in one
   location … rather than reinventing the wheel", towards "as close to global coverage as is
   realistically possible".

What this document is not: file formats are in [`DATA.md`](DATA.md); the steps to add a region
are in [`ADDING-A-REGION.md`](ADDING-A-REGION.md); build commands are in
[`PIPELINE.md`](PIPELINE.md) and [`OPERATIONS.md`](OPERATIONS.md); accuracy numbers are kept
in [`ACCURACY.md`](ACCURACY.md) and quoted here.

**Keeping it current.** Any session that tests, adopts or rejects a data source updates this
file with what it found and why (`CLAUDE.md` says so). Add a row to the summary table and an
entry below; change a status rather than deleting an entry (a rejected source is as useful to
the next session as an adopted one). Date every licence check and every number. Where a
licence wasn't checked against the publisher's own page, say "unverified".

Status words used throughout:

| Status | Meaning |
|---|---|
| **in use** | Read by the pipeline or the listings service; its data reaches the live site |
| **answer key** | Used only to test (search corpus, accuracy benchmark, calibration); nothing from it is published |
| **tested, rejected** | Downloaded, probed or compared, and turned down, with a reason |
| **researched, not tried** | Looked into on paper (terms, coverage, format), never downloaded or run |
| **retired** | Used by the 2019 app (`docs/legacy/LEGACY-APP.md`) and replaced |

Most GB sources are under the **Open Government Licence v3.0**, which permits copying,
publishing, adapting and commercial use, on condition that we include each provider's own
attribution statement (or, if none, "Contains public sector information licensed under the Open
Government Licence v3.0") and link the licence where possible; it does not cover personal data or
third-party rights the provider can't license (that's the catch with Land Registry addresses and
Royal Mail postcode data). US federal data is not copyrighted; credit the agency.

Licences: "republish" means whether we may publish the data, or something derived from it, on
`data.homearea.info`. Licence checks were made against the publishers' pages on 2026-12-03
unless an entry says otherwise (North Carolina's: 2026-12-04).

---

## Summary

| Source | Region | Used for | Status | Licence; may we republish? |
|---|---|---|---|---|
| [OpenStreetMap via Geofabrik](#openstreetmap-via-geofabrik) | gb, us-sc, us-nc, us-tx (+ GA, TN, VA, OK, NM, LA, AR) | roads, places, named things, addresses, admin areas, walkability destinations | in use | ODbL 1.0; yes, with attribution, derived databases share-alike |
| [Protomaps daily build + basemaps-assets](#protomaps-basemap) | gb, us-sc, us-nc, us-tx | basemap tiles, fonts, sprites | in use | ODbL (produced work); fonts OFL, sprites BSD-3; yes |
| [English IoD 2025, File 7](#english-indices-of-deprivation-2025) | gb (England) | deprivation index and 7 domains | in use | OGL v3; yes |
| [Welsh IMD 2025](#welsh-index-of-multiple-deprivation-2025) | gb (Wales) | deprivation index and 8 domains | in use | OGL v3; yes |
| [Scottish IMD 2020v2](#scottish-index-of-multiple-deprivation-2020v2) | gb (Scotland) | deprivation index and 7 domains | in use | OGL v3; yes |
| [ONS LSOA 2021 boundaries](#ons-lsoa-2021-boundaries) | gb (England, Wales) | zone shapes | in use | OGL v3; yes |
| [Scottish data zones 2011](#scottish-data-zone-boundaries-2011) | gb (Scotland) | zone shapes | in use | OGL v3; yes |
| [OS Code-Point Open](#os-code-point-open) | gb | postcode search; answer key for postcodes and for locating Land Registry addresses | in use | OS OpenData (OGL v3); yes, with three attribution lines |
| [Census ACS 5-year summary files](#census-acs-5-year-summary-files) | us-sc, us-nc, us-tx, us-ny, us-ca | our "Economic hardship" index | in use | US government work, public domain; yes |
| [Census cartographic boundaries (block groups)](#census-cartographic-boundary-files) | us-sc, us-nc, us-tx, us-ny, us-ca | zone shapes | in use | public domain; yes |
| [Census ZCTA gazetteer](#census-zcta-gazetteer) | us-sc, us-nc, us-tx, us-ny, us-ca | ZIP search; answer key for ZIP cases | in use | public domain; yes |
| [Census county gazetteer](#census-county-gazetteer) | us-sc, us-nc, us-tx, us-ny, us-ca | which counties' TIGER files to fetch | in use (build only) | public domain |
| [Census TIGER/Line ADDRFEAT](#census-tigerline-address-ranges-addrfeat) | us-sc, us-nc, us-tx, us-ny, us-ca | house-number ranges per block side | in use | public domain; yes |
| [SC NG911 address points (OpenAddresses)](#sc-ng911-address-points-via-openaddresses-usscstatewide) | us-sc | addresses in the search index; answer key (two held-out counties) | in use (2026-12-03b) | public record; no commercial solicitation (SC Code 30-2-50); Andrew accepted republishing if the trial is worth it |
| [AddressNC address points (NC OneMap)](#addressnc-address-points-nc-onemap) | us-nc | addresses in the search index; answer key (two held-out counties) | in use (built 2026-12-04) | "free and unrestricted use" (NC OneMap terms); yes |
| [StratMap Address Points (TxGIO)](#stratmap-address-points-txgio) | us-tx | addresses in the search index; answer key (two held-out counties) | in use (built 2026-12-04) | CC0 1.0 (TxGIO DataHub); yes |
| [OpenAddresses California sources](#openaddresses-california-sources-us-ca) | us-ca | addresses in the search index; answer key (two held-out counties) | in use (built 2026-12-05) | per source; used whatever the terms (Andrew, 2026-12-05) |
| [NYS SAM address points](#nys-sam-address-points-nys-its) | us-ny | addresses in the search index; answer key (two held-out counties) | in use (built 2026-12-05) | CC0 (gis.ny.gov); yes |
| [Leefbaarometer 3.0, 2024](#leefbaarometer-30-meting-2024) | nl | neighbourhood measure (overall and five dimensions) and the buurt shapes | in use (built 2026-12-05) | CC0 1.0 (leefbaarometer.nl/page/Opendata); yes |
| [BAG via PDOK](#bag-basisregistratie-adressen-en-gebouwen-via-pdok) | nl | addresses in the search index, postcodes; answer key (two held-out municipalities, woonplaatsen) | in use (built 2026-12-05) | CC0 1.0 (PDOK's Atom feed); yes |
| [OpenStreetMap via openstreetmap.fr](#openstreetmap-via-geofabrik) | nl | as Geofabrik's, for the Netherlands | in use (2026-12-05) | ODbL 1.0 |
| [CBS Wijk- en Buurtkaart 2024](#leefbaarometer-30-meting-2024) | nl | buurt shapes | not used: the Leefbaarometer's own copy of the land buurten is CC0 | geometry with credit to CBS and Kadaster |
| [Dutch portals and listings APIs](#the-netherlands-portals-and-listings-apis-2026-12-05) | nl | homes for sale and to rent | no API open to us; **Funda links take the drawn area** (`custom_area`, 2026-12-06); Funda's web search read by the listings service; Pararius behind a Cloudflare challenge | portals' terms forbid systematic reuse; Andrew approved getting round the bot checks (2026-12-06) |
| [Natural Earth admin-0 countries](#natural-earth-admin-0-countries) | us-tx, us-ny, us-ca; the app | drawing a state's clip area (`scripts/make_area.py`); the land on the region question's overview map | in use (build only; bundled shapes) | public domain; yes |
| [Redfin](#redfin) | us-sc, us-nc, us-tx, us-ny, us-ca | homes for sale and to rent (listings service) | in use | against Redfin's terms; Andrew accepted low-volume use |
| [Realtor.com](#realtorcom) | us-sc, us-nc, us-tx, us-ny, us-ca | listings, second source | in use | against its terms; same decision |
| [RentCast API](#rentcast) | us-sc, us-nc, us-tx, us-ny, us-ca | listings, last fallback | in use (50 requests a month) | official API, our key; display allowed per its terms (see entry) |
| [Funda](#funda) | nl | homes for sale and to rent (listings service) | in use (listings 0.5.0); hf2's own IP refused since 2026-12-06, so fetched through ProxyEmpire or Firecrawl (listings 0.6.0) | portals' terms forbid systematic reuse; Andrew approved getting round its bot check (2026-12-06) |
| [ProxyEmpire](#proxyempire-and-firecrawl-transports-for-scraped-sources) | any | not data: residential proxies the listings service fetches through | in use for Funda (2026-12-06) | paid by the GB; Andrew's account, approved 2026-12-06 |
| [Firecrawl](#proxyempire-and-firecrawl-transports-for-scraped-sources) | any | not data: a hosted browser the listings service fetches through | in use for Funda, last resort (2026-12-06) | paid in credits; Andrew's account, approved 2026-12-06 |
| [Zoopla, Rightmove, OnTheMarket links](#zoopla-rightmove-onthemarket-links) | gb | hand-off: the area as a link | in use (links only, no data) | nothing fetched |
| [HM Land Registry Price Paid](#hm-land-registry-price-paid) | gb (England, Wales) | answer key: real addresses | answer key | OGL v3 plus address-data terms (see entry) |
| [OS Open Names](#os-open-names) | gb | answer key: roads, towns, villages, stations | answer key | OGL v3 |
| [Census place gazetteer](#census-place-gazetteer) | us-nc, us-tx | answer key: cities, towns, villages, census-designated places | answer key | public domain |
| [TravelTime isochrones (2019 cache)](#traveltime-isochrones) | gb | travel-time accuracy reference | answer key | commercial API; cached responses kept privately, not published |
| [Walk Score (Austin streets, 2022)](#walk-score) | Austin, TX | walkability calibration | answer key; API rejected for use | commercial terms; scores not published |
| [CDC/ATSDR SVI 2022](#cdcatsdr-social-vulnerability-index) | us-sc | validation of our index (Spearman 0.85); index candidate | tested, rejected as the index | unverified (no terms stated; federal work) |
| [OpenAddresses `us/nc/statewide`](#openaddresses-usncstatewide) | us-nc | address points | tested, rejected (its copy is from July 2024; the publisher's own file is current) | as the publisher's |
| [Photon (public demo)](#photon) | gb, us-sc | geocoder comparison (501 cases) | tested, rejected as the search | software Apache-2.0; demo has a fair-use policy |
| [Wikipedia and other outside pages](#outside-pages-for-adversarial-testing) | gb, us-sc | adversarial search backlog (309 failures) | answer key | facts only; nothing published |
| [Neighborhood Atlas ADI](#neighborhood-atlas-adi) | us-sc | index candidate | rejected on licence (permission asked 2026-11-30) | no redistribution without written permission |
| [Census Data API](#census-data-api) | us | ACS access | rejected (needs a key; bulk files don't) | public domain data |
| [Walk Score API](#walk-score) | any | walkability | rejected | keyed; no publishing pre-computed scores |
| [Google Geocoding / Places](#google-geocoding-and-places) | any | search | rejected (retired from the 2019 app) | keyed, paid, caching restricted |
| [Zillow](#zillow) | us-sc | links; listings | tested, rejected | bot wall; server-minted region ids |
| [Compass, Redfin and Realtor.com links](#us-portal-links) | us-sc | links | tested, rejected (bounding box only) | links only |
| [HomeHarvest](#homeharvest) | us | Realtor.com client library | tested, rejected | MIT library; Realtor.com terms apply |
| [MLS feeds, scraper services](#mls-feeds-and-scraper-services) | us | listings | researched, rejected | broker sponsorship or cost |
| [Nominatim, Pelias](#nominatim-and-pelias) | any | search | researched, not tried | servers; Nominatim forbids type-ahead on its public instance |
| [Overture Maps](#overture-maps) | any | POI fallback; addresses | researched, not tried | CDLA Permissive 2.0 / ODbL by theme |
| [Foursquare Open Source Places](#foursquare-open-source-places) | any | POI fallback | researched, not tried | Apache 2.0 inside Overture places; standalone unverified |
| [EPA National Walkability Index](#epa-national-walkability-index) | us | walkability sanity check | researched, not tried | public domain (EPA) |
| [US crime sources](#us-crime) | us-sc | crime criterion | researched; none usable statewide | varies |
| [GB crime (police.uk)](#gb-crime-policeuk) | gb | crime point data | not researched (IoD's crime domain is used) | see entry |
| [US schools sources](#us-schools) | us-sc | education criterion | researched; none usable | varies |
| [Other US indices](#other-us-indices) | us | index candidates | researched, not tried | varies |
| [OVapi national GTFS](#transit-feeds) | nl | public transport: every operator | in use (2026-12-06) | CC0 (shapes ODbL, fares CC BY-NC-ND: not read) |
| [BODS GTFS](#transit-feeds) | gb | buses, coaches, trams, Tube, DLR, ferries | in use (2026-12-06) | OGL v3 |
| [planarnetwork/gb-transit (National Rail GTFS)](#transit-feeds) | gb | National Rail, Overground, Elizabeth line | in use (2026-12-06) | built from RDG's DTD data, terms for reuse not stated; Andrew accepted (address rule); NWR Schedule (OGL) to replace it once his Rail Data Marketplace account is approved |
| [Mobility Database feeds](#transit-feeds) | us-sc, us-nc, us-tx, us-ny, us-ca | every US agency's GTFS, Amtrak | in use (2026-12-06) | per feed, mostly not stated; Andrew accepted (address rule) |
| [Flix GTFS (FlixBus, Greyhound)](#transit-feeds) | us-* | intercity coaches | in use (2026-12-06) | ODbL 1.0 as catalogued |
| [TravelTime API](#traveltime-api) | any | public transport reference (accuracy); fallback where our timetables are thin | in use as reference; **allowed for anything on the site** | Andrew's agreement with TravelTime, within the free tier: **100 hits a month**, 120 a minute |
| [Public transport travel times (datasets and APIs)](#public-transport-travel-times-datasets-and-apis) | gb, nl, us | ready-made travel times; live journey planners | researched 2026-12-06; none needed yet | see entry |
| [Broadband (Ofcom, Ookla)](#broadband-for-city-finder) | gb | City Finder (phase 06) | researched, not tried | Ookla CC BY-NC-SA |
| [OpenFreeMap](#openfreemap) | any | alternative basemap | researched, not tried | unverified |
| [Mapbox, IoD 2019, SIMD16, Eurostat cities](#retired-2019-app-sources) | gb, EU | the 2019 app | retired | — |
| [European candidates](#european-candidates) | NL, IE, FR, BE, DK | future regions | researched, not tried | see playbook |
| [IMD23, University of Auckland](#new-zealand-nz) | nz | neighbourhood measure (overall and seven domains, crime included) and the SA2 shapes | in use (2026-12-08) | CC BY 4.0 NZ; yes |
| [NZDep2023, University of Otago](#new-zealand-nz) | nz | index candidate | rejected: sole-parent families among its ingredients, only the combined figure published | CC BY 4.0 |
| [GeoNames postal codes](#new-zealand-nz) | nz (and other countries without an open postcode file) | postcode points | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [New Zealand's regional GTFS feeds](#new-zealand-nz) | nz | public transport: twelve regional feeds | in use (2026-12-08) | CC BY 4.0 where stated; five not stated |
| [homes.co.nz](#new-zealand-nz) | nz | homes for sale and to rent (listings service) | in use (listings 0.8.0) | terms not read; the rung 2 decision |
| [CSO Census 2022 SAPS](#ireland-ie) | ie | our "Economic hardship" index, education and employment, per Small Area | in use (2026-12-08) | CC BY 4.0 (as data.gov.ie lists it); yes |
| [Pobal HP Deprivation Index 2022](#ireland-ie) | ie | index candidate; fetched once to validate ours (Spearman 0.916) | not published: no licence statement at Small Area level; age dependency and lone parents among its ingredients | none stated (Electoral Division files CC BY 4.0) |
| [Tailte Éireann Small Areas 2022](#ireland-ie) | ie | zone shapes | in use (2026-12-08) | CC BY 4.0; yes |
| [GeoNames postal codes, `IE`](#ireland-ie) | ie | Eircode routing keys (139 points) | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [NTA `GTFS_All.zip`](#ireland-ie) | ie | public transport: every licensed operator, cross-border services | in use (2026-12-08); tested and rejected for nir | CC BY 4.0 |
| [Daft.ie, Rent.ie, Property.ie, MyHome.ie](#ireland-ie) | ie | homes | refused plain requests (403); Daft's gateway is the lead, not called | not read |
| [NIMDM 2017, NISRA](#northern-ireland-nir) | nir | neighbourhood measure (overall and seven domains, crime included), per Small Area | in use (2026-12-08) | OGL; yes |
| [NISRA Small Areas 2011](#northern-ireland-nir) | nir | zone shapes | in use (2026-12-08) | OGL; yes |
| [GeoNames postal codes, `GB_full`](#northern-ireland-nir) | nir | BT postcode points (48,990) | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [ONS Postcode Directory, BT rows](#northern-ireland-nir) | nir | postcode points | noted, not used | Northern Ireland End User Licence (internal business use only) |
| [Translink TransXChange (OpenDataNI)](#northern-ireland-nir) | nir | public transport | not yet usable: needs a converter (next job) | OGL |
| [PropertyPal, PropertyNews, Zoopla; Rightmove, OnTheMarket](#northern-ireland-nir) | nir | homes | the first three refused plain requests (403); the last two take the area link but list almost nothing | not read |
| [SSB table 06944, median household income](#norway-no) | no | neighbourhood measure: income after tax of the middle household, per delområde (one indicator) | in use (2026-12-08) | CC BY 4.0; yes |
| [Levekårssoner; SSB table 14737](#norway-no) | no | index candidates | not used: the zones cover 66 kommuner so far (look again in 2027 or 2028); 14737 is a modelled dwelling price | levekårssoner: none stated; SSB: CC BY 4.0 |
| [Kartverket grunnkretser](#norway-no) | no | zone shapes (joined into delområder) | in use (2026-12-08) | CC BY 4.0; yes |
| [Kartverket Matrikkelen - Adresse](#norway-no) | no | address points, postcode points, the held-out answer key | in use (2026-12-08) | CC BY 4.0; yes |
| [Entur national GTFS](#norway-no) | no | public transport: every operator in one feed | in use (2026-12-08) | NLOD |
| [FINN.no](#norway-no) | no | homes: links that carry the drawn area | link in use (2026-12-08); listings on our map not built | terms not read |
| [Statbel fiscal income per statistical sector](#belgium-be) | be | neighbourhood measure: median net taxable income per declaration (one indicator) | in use (2026-12-08) | CC BY 4.0; yes |
| [BIMD 2011](#belgium-be) | be | index candidate; used once as a check (Spearman 0.67) | rejected: 2011, pre-reform sector codes, disability in its employment domain, crime per municipality | no licence file (the paper is CC BY 4.0) |
| [Statbel statistical sectors 2026](#belgium-be) | be | zone shapes | in use (2026-12-08) | CC BY 4.0; yes |
| [BeST Address (BOSA)](#belgium-be) | be | address points, postcode points, the held-out answer key | in use (2026-12-08) | "Creative Commons 4.0 Attribution"; yes |
| [GTFS.be national feed](#belgium-be) | be | public transport: SNCB/NMBS, De Lijn, TEC, STIB in one feed | in use (2026-12-08) | its own licence: any use, journey planning included; not for a database competing with the publisher's |
| [Immoweb](#belgium-be) | be | homes: links that carry the drawn area | link in use (2026-12-08); listings on our map not built | terms not read |

---

## Detail: what the live site uses

### OpenStreetMap via Geofabrik

- **What:** the OpenStreetMap database, cut into country and state extracts by Geofabrik.
  Publisher: OpenStreetMap contributors (data), Geofabrik GmbH (extracts).
- **Files:** `https://download.geofabrik.de/europe/great-britain-latest.osm.pbf` (2.2 GB,
  cached as `hah-data-cache/osm/great-britain-latest.osm.pbf`);
  `https://download.geofabrik.de/north-america/us/{south-carolina,north-carolina,georgia}-latest.osm.pbf`
  (167, 432 and 359 MB, in `hah-data-cache/us/`), merged and clipped to the region box with
  `osmium` into `us/us-sc-buffered.osm.pbf` (469 MB). `-latest` redirects to a dated file.
  North Carolina (2026-12-04) merges five: `{north-carolina,south-carolina,georgia,tennessee,virginia}-latest.osm.pbf`
  (432, 167, 359, 192 and 430 MB), clipped to a ring around the state (`STATE["area"]`,
  `hah/area.py`) into `us/us-nc-buffered.osm.pbf` (684 MB).
  Texas (`us/texas-latest.osm.pbf`, 730 MB) is now a region's own extract (with Oklahoma, New
  Mexico, Louisiana and Arkansas), and still the walkability calibration's.
  Sources: `OSM_GB` in `pipeline/hah/regions/gb.py`, each state's `extracts` in `regions/us_*.py` (`osm_extract` in `regions/us_state.py`).
- **Update:** daily. We refresh monthly at most: delete the cached file to force a download
  (`OPERATIONS.md`). Derived caches next to it (`*.highways.osm.pbf`, `*.pois.osm.pbf`, and
  `hah-data-cache/find/*.find2.osm.pbf`) are keyed on the source path and must be deleted with it.
- **Used for:** every road graph (`pipeline/hah/roads/`), the gazetteer, named things and
  addresses (`geocode.py`, `find.py`), county/district/state context (`admin.py`, OSM
  `admin_level` 8/6/5 in GB, 6/4 in the US), walkability destinations
  (`walkability/pois.py`), and the basemap (through Protomaps, below).
- **Licence:** ODbL 1.0. Credit "© OpenStreetMap contributors" with a link to
  `openstreetmap.org/copyright`, and say the data is ODbL. Our road tiles, indices and
  walkability score are derived databases: published under the same terms, which is fine for us.
  On the site: the first line of every region's `ATTRIBUTION` list. Geofabrik offers the
  extracts free and states no rate limits or usage rules (checked 2026-12-03); be reasonable.
- **Coverage and gaps (measured):**
  - Roads: complete enough everywhere we've looked. Driving accuracy against TravelTime in GB:
    median IoU walk 0.80, cycle 0.81, drive 0.54 (`ACCURACY.md`). US driving is unmeasured.
  - Addresses: GB 5.15M addresses on 255k streets; the SC region 858k addresses on 60k
    streets (2026-12-02, `DATA.md`). The SC statewide 911 file has 3,094,572 points for the state
    alone, so **OSM holds perhaps a third of SC's addresses** and fewer in the suburbs. Every named
    street is indexed anyway (877k GB, 444k SC region), and the US adds Census ranges.
  - Named things: GB 1.05M, SC region 141k. About half of the SC apartment complexes tried by
    the adversarial run were missing; landmarks are sometimes named differently ("Big Ben" is
    Elizabeth Tower); nicknames aren't there.
  - POIs: good enough for walkability in GB and SC cities (spot checks in `DATA.md`); thinner
    in small Southern towns, not measured.
  - Admin boundaries: present in both regions, but **an extract cuts boundaries at its edge**:
    neighbour states' counties are often missing in the SC region, so out-of-state rows have
    only a county or nothing (`docs/sessions/2026-Q4/2026-12-03-search-quality.md`).
    **Fixed for regions clipped to a ring (North Carolina, 2026-12-04):** `osmium extract
    --strategy smart -S types=boundary` keeps every boundary relation that touches the ring
    whole, so all four neighbouring states and their counties are named ("Rock Hill, SC" works),
    for 0.9 MB more extract; `build_find(within=…)` then drops the few places that come along
    from beyond the ring. South Carolina's region still has the gap until its extract is
    re-clipped the same way (give it an `area`, or pass the strategy for a box too).
- **Gotchas:**
  - A region that crosses a border needs several extracts merged and clipped
    (`roads/extract.py` `merge_and_clip`); the roads go 30 miles past the state line, zones stop at it.
  - **The extracts merged must be the same day's.** North Carolina's first build merged three
    extracts cached on 2026-11-29 with two downloaded on 2026-12-04, and `osmium extract` stopped
    with "Node ID twice in input": things on a shared border were in two versions. All five were
    downloaded again; `merge_and_clip` now compares the extracts' snapshot times
    (`osmosis_replication_timestamp` in the header) and says which to delete. Refreshing one
    state's extract means refreshing its neighbours' too.
  - Geofabrik slows a client down after a few hundred MB: five state extracts (1.6 GB) took about 20 minutes
    on 2026-12-04, the last three at 0.3 to 1 MB/s each.
  - **A rectangle is a poor fit for a state that isn't one.** North Carolina's (the state plus 30
    miles) takes in Atlanta, Columbia, Athens and Knoxville's far side, none within 60 miles of
    the state line. `us-nc` is clipped to a 14-corner ring instead (`hah/area.py`: `osmium extract
    --polygon`, and the ZIPs and Census counties are kept by the same test); its `bbox` is the
    ring's bounds, and inside the bounds but outside the ring there are no roads, like the sea.
  - `maxspeed=0` exists in US data and gave a zero speed and a divide-by-zero; ignored now.
  - UK "national" speed limits are parsed only in the `gb` profile; mph and km/h are both read.
  - `osmium` prefilter caches are written next to the source extract: keep them git-ignored
    (they were nearly committed from `tests/fixtures/e2e/`).
  - Wikidata/Wikipedia tags are a cheap prominence signal (+3,000 rank in `find.py`).
- **Status:** in use, every region, from the first build (2026-11-28).

### Protomaps basemap

- **What:** Protomaps' daily planet build of OSM vector tiles (PMTiles), plus
  `protomaps/basemaps-assets` (Noto glyph PBFs and light/dark sprites). Publisher: Protomaps.
- **Files:** `pmtiles extract https://build.protomaps.com/<build>.pmtiles --bbox=… --maxzoom=N`,
  where `<build>` is the second-newest key in `https://build-metadata.protomaps.dev/builds.json`
  (the newest can still be uploading). Assets:
  `https://github.com/protomaps/basemaps-assets/archive/refs/heads/main.zip`. Code:
  `pipeline/hah/basemap.py`. Cached in `hah-data-cache/basemap/` (`gb-z12.pmtiles`,
  `us-sc-z13.pmtiles`, `basemaps-assets.zip`).
- **Size:** GB z0–12 350 MB; SC z0–13 134 MB; NC z0–13 228 MB (dry runs for its box: z12 96 MB, z13 228 MB). Dry-run sizes for SC: z12 39 MB, z13 88 MB,
  z14 186 MB, z15 386 MB (`roadmap/05-new-regions.md`, at the state's own box).
- **Licence:** the tiles are an "ODbL Produced Work (OpenStreetMap attribution required)"
  (docs.protomaps.com, checked 2026-12-03); we also credit "Protomaps". Fonts OFL; sprites
  BSD-3 (`ASSETS.licence` in `basemap.py`). Protomaps discourages hotlinking its builds and says
  download URLs may change: copy the extract to our own storage, as we do.
- **Used for:** the map under everything; styled in the app with `@protomaps/basemaps`.
- **Gotchas:** Cloudflare doesn't edge-cache objects over 512 MB and then answered browser
  range requests with full 200 responses, which broke the map. GB stops at z12 (z13 was 746 MB);
  `hah publish` refuses objects over 500 MB. Choose each region's max zoom by that limit
  (`basemapMaxZoom` in the US `STATE` block).
- **Status:** in use, every region. OpenFreeMap was named in the design spec as a switchable
  alternative and never tried.

### English Indices of Deprivation 2025

- **What:** MHCLG's official deprivation index for England's 33,755 LSOAs (2021 boundaries):
  overall IMD and seven domains, with ranks, deciles and scores.
- **File:** File 7 ("All ranks, scores, deciles and population denominators"), CSV:
  `https://assets.publishing.service.gov.uk/media/691ded56d140bbbaa59a2a7d/File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv`
  (10 MB; `IOD2025` in `regions/gb.py`, cached as `zones/iod2025_file7.csv`). Landing page:
  `https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025`.
- **Used for:** `overall`, `income`, `employment`, `education`, `health`, `crime`, `access`
  (Barriers to Housing and Services) and `environment` (Living Environment). England has no
  separate housing or community-safety domain. Read by `zones/readers.py`
  (`read_england_iod2025`, matching decile columns by header prefix).
- **Licence:** OGL v3 (gov.uk page, checked 2026-12-03; released 2025-10-30). No specific
  attribution is set, so the OGL default applies; we credit "English Indices of Deprivation 2025,
  Ministry of Housing, Communities and Local Government".
- **Update:** about every five years (IoD2019 before this). When the next one comes, change the
  URL in `regions/gb.py` and rebuild zones.
- **Note:** this is GB's **crime** and **education** criterion. Crime and education are domains
  of the national indices, not separate sources. That's why GB has them and SC doesn't.
- **Status:** in use since 2026-11-28 (the 2019 app used IoD2019).

### Welsh Index of Multiple Deprivation 2025

- **What:** Welsh Government's index for Wales's 1,917 LSOAs: overall and eight domains.
- **File:** StatsWales CSV, `https://api.stats.gov.wales/v1/9706edd9-73ad-4902-bb12-7ccd7038626e/download/csv`
  (4 MB; `WIMD2025`, cached as `zones/wimd2025_ranks.csv`). The pattern is
  `api.stats.gov.wales/v1/<dataset id>/download/csv`.
- **Used for:** `overall`, `income`, `employment`, `education`, `health`, `access`, `housing`,
  `safety` (Community safety, Wales's name for its crime-like domain), `environment` (Physical
  environment). Read by `read_wales_wimd2025`. Ranks become deciles within Wales.
- **Licence:** OGL, via gov.wales's site-wide copyright statement (the WIMD page names none;
  checked 2026-12-03; released 2025-11-27). StatsWales now redirects to stats.gov.wales. We credit
  "Welsh Index of Multiple Deprivation 2025, Welsh Government".
- **Status:** in use since 2026-11-28.

### Scottish Index of Multiple Deprivation 2020v2

- **What:** Scottish Government's index for 6,976 data zones (2011 boundaries): overall and
  seven domains, published as **ranks only**.
- **File:** "SIMD 2020v2 - ranks" xlsx, landing page
  `https://www.gov.scot/publications/scottish-index-of-multiple-deprivation-2020v2-ranks/`
  (0.5 MB; `SIMD2020V2`, cached as `zones/simd2020v2_ranks.xlsx`).
- **Used for:** `overall`, `income`, `employment`, `education`, `health`, `crime`, `access`,
  `housing`. No living-environment or community-safety domain. Domain deciles are
  `ceil(rank × 10 / 6976)` (`canonical.rank_to_decile`).
- **Licence:** OGL v3, © Crown copyright (gov.scot, checked 2026-12-03). We credit "Scottish
  Index of Multiple Deprivation 2020v2, Scottish Government".
- **Gotcha:** **gov.scot blocks scripted downloads** (a bot challenge). `fetch` raises
  `ManualDownloadRequired` with instructions: download it in a browser and save it under the
  cache key. This is the only source with a manual step.
- **Update:** SIMD 2026 is planned for "toward the end of 2026", on 2022 data zones (a gov.scot FOI
  release and a statistics blog seen in search results; the SIMD page itself still says to use
  2020v2 and gives no date; unverified, not out as of 2026-12-03). Data zones will change to 2022 boundaries with it, which means a new boundary
  source too.
- **Status:** in use since 2026-11-28 (the 2019 app used SIMD16).

### ONS LSOA 2021 boundaries

- **What:** "LSOA (Dec 2021) Boundaries EW BFE V10", full-resolution clipped boundaries for
  England and Wales, from the ONS Open Geography Portal's ArcGIS feature service.
- **Endpoint:** `https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/LSOA_2021_EW_BFE_V10_RUC/FeatureServer/3/query`,
  paged 2,000 at a time, `outSR=4326`, `maxAllowableOffset=0.00005` (about 5 m of
  simplification done by the server), `f=geojson`. Code: `zones/boundaries.py`
  `fetch_lsoa21`; cached as `zones/lsoa21_bfe.geojsonseq` (108 MB). Fails if fewer than 35,000
  features arrive.
- **Licence:** OGL v3 (ONS geography licences page, checked 2026-12-03). Boundaries need two
  lines: "Source: Office for National Statistics licensed under the Open Government Licence v.3.0"
  and "Contains OS data © Crown copyright and database right [year]". (A Royal Mail line is needed
  only for ONS postcode products.)
- **Gotcha:** ArcGIS layer URLs and version suffixes (`V10`, `_RUC`) change when ONS republishes.
  If the query 404s, find the current layer on the portal.
- **Status:** in use.

### Scottish data zone boundaries 2011

- **What:** Scottish Government data zone boundaries, shapefile in British National Grid.
- **File:** `https://maps.gov.scot/ATOM/shapefiles/SG_DataZoneBdry_2011.zip` (19 MB), reprojected
  and simplified 5 m with `ogr2ogr` (`scotland_dz2011`), cached as `zones/sco_dz2011.geojsonseq`.
- **Licence:** OGL (data.gov.uk copy of the record, checked 2026-12-03): "© Scottish Government,
  contains Ordnance Survey data © Crown copyright and database right".
- **Status:** in use. Will need replacing with 2022 data zones when SIMD moves to them.

### OS Code-Point Open

- **What:** Ordnance Survey's point for every GB postcode unit (about 1.75M), in BNG.
- **Endpoint:** `https://api.os.uk/downloads/v1/products/CodePointOpen/downloads?area=GB&format=CSV&redirect`
  (14 MB zip, no key needed; `CODEPOINT_OPEN` in `regions/gb.py`, cached as
  `geocode/codepo_gb.zip`). The October 2026 copy is dataset version 2021.4.0.
- **Used for:** `geocode/pc/<OUTWARD>.json` (`geocode.py` `build_postcodes`, BNG → WGS84 with
  pyproj), the "W1"/"EC1" parent districts, and in the search corpus to place Land Registry
  addresses (0.6 km tolerance) and as 40 postcode cases.
- **Licence:** OS OpenData, which is the OGL v3 (os.uk/opendata/licence redirects to it; "free to
  use for everyone"; checked 2026-12-03). The zip's own `Doc/licence.txt` requires
  **three** lines: "Contains OS data © Crown copyright and database right <year>", "Contains
  Royal Mail data © Royal Mail copyright and database right <year>", "Contains National
  Statistics data © Crown copyright and database right <year>". **Our GB attribution has the OS
  and ONS lines but not the Royal Mail one** (`ATTRIBUTION` in `regions/gb.py`, and
  `CODEPOINT_OPEN.attribution`). Fix at the next GB manifest build.
- **Gotchas:** quality-90 rows (postcodes with no position) have zero eastings and northings:
  skip them (`ok = (e > 0) & (nn > 0)`), or they land in the Atlantic. Updated quarterly.
- **Status:** in use since 2026-11-28; also an answer key.

### Census ACS 5-year summary files

- **What:** the US Census Bureau's American Community Survey 2020–2024 5-year estimates, as the
  "table-based summary file": one national pipe-delimited file per table, estimates and margins
  side by side, every geography in one file.
- **Files:** `https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-<table>.dat`
  for eleven tables (B01003, B25003, C17002, B19013, B23025, B15003, B22010, B25014, B25044,
  B28002, B27010; 679 MB in all), cached in `hah-data-cache/us/acs/`. Code: `pipeline/hah/zones/acs.py`
  (`acs_source`, `load`), which streams each file keeping only the state's block-group
  (`1500000US45…`) and tract (`1400000US45…`) rows. The prototype that validated the method is in
  `hah-data-cache/us/acs-prototype/deprivation_prototype.py` (16 tables, sensitivity tests, SVI comparison).
- **Used for:** "Economic hardship", homearea.info's own index: ten standardised measures
  (poverty under 1.5×, median income, unemployment, no diploma, no degree, SNAP, crowding, no
  vehicle, no internet, no health insurance), equal weights, block groups, deciles within the
  state, 10 = least hardship. Method in `DATA.md`. **No ingredient is a protected
  characteristic** (no race, age, disability, family status or language): Andrew's condition.
- **Licence:** US government work, so not copyrighted (17 U.S.C. § 105). Census's own pages
  don't say "public domain" in so many words; they ask users to "cite the Census Bureau as the
  source of the original data", and not to imply endorsement (checked 2026-12-03). We credit
  "U.S. Census Bureau, 2020–2024 American Community Survey 5-Year Estimates … Index calculated
  by homearea.info; not endorsed by the Census Bureau." Never call it "ADI".
- **Evidence:** 3,371 of SC's 3,408 block groups scored; Spearman 0.85 against CDC SVI 2022
  theme 1 (tract level); reproduces the prototype exactly (`pipeline/tests/test_acs_index.py`).
- **Gotchas:**
  - **The Census API now needs a key for every query; the bulk summary files don't.** Use the
    files.
  - "Jam values" (-666666666, -222222222, …) mean no estimate: treat anything ≤ -1e8 as missing.
  - B19013's top code (250001) and bottom code (2499) are real values, not missing.
  - A rate with a zero denominator is missing, not zero; block-group estimates are noisy (the
    app says so). Block groups under 100 people or 30 households get no score.
  - The files are national: one download serves every state. A new state changes only the FIPS code.
- **North Carolina (FIPS 37, 2026-12-04):** the same eleven cached files, no new download;
  7,036 of its 7,111 block groups scored (704 or 703 per decile); of the 75 unscored, 47 have a boundary and 28 are water only. Deciles are ranked within North Carolina.
- **Status:** in use since 2026-11-30.

### Census cartographic boundary files

- **What:** generalised (1:500k) Census boundaries; we use block groups.
- **File:** `https://www2.census.gov/geo/tiger/GENZ2024/shp/cb_2024_45_bg_500k.zip` (2 MB; the
  pattern is `cb_<vintage>_<state FIPS>_bg_500k.zip`), NAD83 reprojected to WGS84
  (`acs.boundary_source`, `iter_block_groups`), cached in `hah-data-cache/us/`.
- **Licence:** not copyrighted. The data.gov record for TIGER/Line (Census as publisher) says the
  files "are not copyrighted however TIGER/Line and Census TIGER are registered trademarks …
  acknowledgement must be given to the U.S. Census Bureau as the source" (checked 2026-12-03).
  So: credit Census, and don't put "TIGER" in a product name.
- **Gotcha:** the boundary vintage must match the ACS vintage's geography (2024 ACS uses 2020
  census geography). 6 of SC's unscored block groups are water only and have no boundary.
  North Carolina's file is `cb_2024_37_bg_500k.zip` (3.9 MB), fetched by the build.
- **Status:** in use.

### Census ZCTA gazetteer

- **What:** the internal point of every ZIP Code Tabulation Area, national, pipe-delimited.
- **File:** `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2026_Gazetteer/2026_Gaz_zcta_national.zip`
  (1 MB; `ZCTA_GAZETTEER` in `regions/us_state.py`). Read by `geocode.py` `build_zip_codes`, keeping
  ZCTAs whose point is inside the region box (1,085 for SC's box; 1,416 inside North Carolina's
  ring), sharded by 3-digit prefix.
- **Licence:** public domain.
- **Gaps:** ZCTAs approximate USPS ZIPs; **PO-box-only ZIPs are absent**; there are no place
  names in the file. There is no open USPS ZIP point file.
- **Used as an answer key too:** 40 ZIP cases in the SC corpus. That's a weak key (it's also the
  index), acceptable only because a ZIP lookup is a table lookup.
- **Status:** in use since 2026-11-30.

### Census county gazetteer

- **What:** every county's internal point. `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_counties_national.zip`
  (`COUNTY_GAZETTEER` in `pipeline/hah/tiger.py`).
- **Used for:** choosing which counties' TIGER ADDRFEAT files to download (those whose internal
  point is in the region box: 154 for SC's; 182 inside North Carolina's ring). Nothing from it
  is published.
- **Status:** in use (build only).

### Census TIGER/Line address ranges (ADDRFEAT)

- **What:** for each side of each road segment, the house numbers it carries (from, to), the
  ZIP and the full street name. One shapefile per county.
- **Files:** `https://www2.census.gov/geo/tiger/TIGER2025/ADDRFEAT/tl_2025_<county FIPS>_addrfeat.zip`,
  cached in `hah-data-cache/us/tiger2025/addrfeat/` (277 files, 273 MB, for both states). Code:
  `pipeline/hah/tiger.py` (`read_ranges`), passed to `find.build_find(ranges=…)`. 1.8M block
  sides for the SC region, 2.4M for North Carolina's. The county files download at about
  three a second; a new state's first geocode build spends a minute or two fetching them.
- **Used for:** placing a house number OSM doesn't map along its block ("612 Joan St"), shown in
  the app as an approximate position (`app/src/geocode.ts` interpolates). This was the fix for
  Andrew's own address finding nothing on 2026-12-02.
- **Licence:** not copyrighted; credit Census (see the boundary files above). Credit line in
  `us_sc.ATTRIBUTION`. The 2026 vintage came out on 2026-10-14; we use 2025.
- **Gotchas:** ranges like "12A" or "4-10" (Queens style) are skipped; numbers run from a
  segment's first point to its last, so keep the geometry's direction; parity (odd/even sides)
  isn't modelled beyond side. Interpolation can be a block or more out on long rural segments.
- **Evidence:** SC corpus first-result right went from 49% to 83% across the 2026-12-02 fixes,
  of which the ranges and the every-street index were the main data part (`ACCURACY.md`).
- **Not an answer key:** it's in the index (`TESTING.md`, "Rules").
- **Status:** in use since 2026-12-02 (app 2.5.1).

### SC NG911 address points (via OpenAddresses `us/sc/statewide`)

> **Placeholder: the trial of these points in the index is running in parallel (2026-12-03).
> The outcome, with numbers, goes below.**

- **What:** South Carolina's statewide Next Generation 911 address points: one point per
  address, on the building or the driveway, maintained for emergency dispatch.
  3,094,572 points (rows in the CSV export below). The download also contains
  `StatewideParcels.gdb`, which we haven't used.
- **Where from:** OpenAddresses lists it as source `us/sc/statewide`; our copy came from
  `https://data.openaddresses.io/cache/uploads/jeffdefacto/2025-11-11-05ekg/SC.zip` (dated
  2025-11-10 inside). Cached as `hah-data-cache/corpus/sc-statewide-ng911.zip` (702 MB, the
  original file geodatabase, `SC/StatewideAddresses.gdb`) and
  `hah-data-cache/corpus/sc-addresses-all.csv` (325 MB). The CSV was made with
  `ogr2ogr -f CSV -t_srs EPSG:4326 -lco GEOMETRY=AS_XY … StatewideAddresses -select AddNum_Pre,Add_Number,AddNum_Suf,Unit,St_PreMod,St_PreDir,St_PreTyp,St_PreSep,St_Name,St_PosTyp,St_PosDir,St_PosMod,Inc_Muni,Uninc_Comm,Post_Comm,Post_Code,County,City`
  (docstring of `pipeline/scripts/make_search_corpus.py`). The fields follow the NENA NG911
  address standard (`St_PreDir`, `St_PosTyp`, …), which other states' NG911 data shares.
- **Publisher:** the SC Revenue and Fiscal Affairs Office (RFA), State 9-1-1 program, which
  maintains statewide road centrelines and address points for the local 911 centres. RFA's GIS
  hub (`gis-rfa.hub.arcgis.com`) has no public address-points download (checked 2026-12-03): a
  fresh copy probably means asking RFA's mapping team, or a newer OpenAddresses upload.
- **Terms:** public record. The bundled `TERMS_OF_USE.txt` quotes SC Code Ann. § 30-2-50(B):
  obtaining or using public records "for commercial solicitation directed to any person in this
  State is prohibited". The statute (read at `scstatehouse.gov/code/t30c002.php`, 2026-12-03):
  (A) forbids knowingly using *personal information* from a public body for commercial
  solicitation; § 30-2-30 defines that as "contact by telephone, mail, or electronic mail for the
  purpose of selling or marketing a consumer product or service"; breaking it is a misdemeanour.
  It's about marketing contact, not displaying data. We don't solicit; the points carry no names;
  OpenAddresses already redistributes the whole file. OpenAddresses' source definition
  (`sources/us/sc/statewide.json`, added 2025-11-11) first carried that notice as its `license`
  text; a commit on 2025-11-13 removed it, and the definition now has no licence field.
  OpenAddresses itself doesn't relicense data: "Individual sources will have their own licenses." **Andrew accepted republishing it in our data on 2026-12-03, if
  the trial proves worthwhile.** He also accepted committing the 600 sampled corpus cases to
  this public repo (2026-12-02).
- **Use: in the search index since data `us-sc/2026-12-03b` (app 2.8.0), and the answer key.**
  `pipeline/hah/address_points.py` reads the geodatabase (converted once with `ogr2ogr` into
  `corpus/sc-statewide-ng911.csv` beside the zip) and `find.group_streets` merges the points with
  OSM's addresses and street lines and the Census ranges: 3,012,427 points in the index. The
  register's point wins where both have a number; OSM's spelling of the street wins where both
  name it; units are dropped (one point per number per street).
- **Held out:** Sumter County (urban: a city and Shaw AFB) and Williamsburg County (rural), 81,909
  points, are kept out of the index (`ADDRESS_POINTS.hold_out` in `regions/us_sc.py`). The
  corpus's 600 addresses (`app/corpus/search/us-sc.jsonl`) come from them alone, 300 each, so it
  never grades the index against itself. The statewide cases drawn before are kept in
  `app/corpus/search/reference/us-sc.jsonl` for before-and-after comparisons only. Columbia
  (Richland) was not held out on purpose: it's where people search most.
- **Trial (2026-12-03), evidence:**

  | | Before (OSM + Census ranges) | With the 911 points |
  |---|---|---|
  | Held-out key, right first (honest; no 911 points there) | 90% | 90% (no harm) |
  | Old statewide cases, right first (an upper bound: the answers are now in the index) | 85% | 98% |
  | …first answer on the house / "approximate position" / street only / empty | 63 / 433 / 94 / 10 | 558 / 31 / 7 / 4 |
  | …first answer within 50 m | 196 of 600 | 538 of 600 |
  | Adversarial backlog (100), right first; its 3 addresses | 63%; 1 of 3 | 65%; 3 of 3 |
  | Street rows / addr files / addr size | 443,269 / 8,462 / 189 MB | 459,974 / 10,339 / 273 MB |
  | Largest addr file | `creek_` 2.4 MB | `oak_` 1.74 MB (see below) |
  | Cold address search, download gzipped: median / p90 / max | 79 / 240 / 1,046 kB | 85 / 268 / 776 kB |
  | Geocode build time / peak memory | 171 s / 2.9 GB | 241 s / 4.2 GB |

  The held-out key can't show the gain (those counties get no points by design); it shows nothing
  got worse. The gain is measured on points that are in the index, so read 98% as an upper bound;
  the change it rests on (the first answer on the house rather than estimated along the block)
  is real, and the extra download is ~6 kB per search at the median (~30 ms on slow 4G).
- **Gotchas:** SC fills NENA's `Post_Comm` for only a third of points; its own `City` column for
  98% (so `city_fields` is per source). `Inc_Muni` says "UNINCORPORATED" and `Post_Code` "0" where
  unknown. 235 points have a street type and no name. With 3M points, `creek_` (every street with
  "creek" in its name) grew to 3.4 MB, over `hah validate`'s 3 MB: a street word heavier than
  2 MB (`WORD_CAP` in `find.py`) now keeps only the streets with no lighter word, as the app
  fetches the lightest of the words typed. ~10% of points carry a unit (`Unit`).

### AddressNC address points (NC OneMap)

- **What:** North Carolina's statewide address points: one point per address (and per unit, where
  a county maps units), from each county's authoritative provider. 6,313,827 rows in the
  2026-11-24 file; 5.33M distinct number-and-street pairs (16% of rows carry a unit).
- **Publisher:** NC OneMap, run by the NC Center for Geographic Information and Analysis (CGIA,
  NC Department of Information Technology). The AddressNC program "runs parallel to and is derived
  from the North Carolina 911 Board Next Generation 911 (NG911) Program": counties upload to
  NG911, CGIA extracts monthly, standardises the values and fills empty state, county,
  municipality and ZIP fields by overlay (`nconemap.gov/pages/addresses`, read 2026-12-04).
- **File: there is a bulk download** (the 2026-12-03 note below said none had been found).
  `https://s3.amazonaws.com/dit-cgia-gis-data/NCOM-data/addresses/AddressNC-addresses-11-24-2026.zip`
  (1,019 MB), one Esri file geodatabase `AddressNC.gdb`, layer `AddressNC`, in the NC state plane
  (reprojected by `ogr2ogr`). The file name carries its date, and old ones are deleted in time:
  list what's there with
  `https://s3.amazonaws.com/dit-cgia-gis-data/?prefix=NCOM-data/addresses/AddressNC` (the bucket
  lists publicly; statewide files roughly monthly, plus one zip per county and Esri locator
  packages). NC OneMap's home page links the same files under "Direct Data Downloads". Cached as
  `hah-data-cache/us/addressnc-addresses-11-24-2026.zip`, with the CSV the pipeline makes of it
  beside it (594 MB). To refresh: list the bucket, change the `url` and `key` of
  `address_points.source` in `regions/us_nc.py`, rebuild `geocode`.
- **Terms (read 2026-12-04, `nconemap.gov/pages/terms`, which every NC OneMap item names as its
  licence):** CGIA "is committed to offering access to current State geospatial information at no
  charge. By sharing their content, all partner organizations understand this free and
  unrestricted use policy." "Written release agreements to authorize use … are not required and
  will not be issued." "Any sale of this data must not violate applicable state laws or
  regulations" (we don't sell it). No warranty. Citation asked for: "NC OneMap (2019). North
  Carolina Department of Information Technology, Government Data Analytics Center, Center for
  Geographic Information and Analysis. Available at www.nconemap.gov." Clearer than South
  Carolina's: nothing here needed Andrew's decision. Credit line: `address_points_credit` in `us_nc.py`.
- **Schema:** NENA field names (`Add_Number`, `St_PreDir`, `St_Name`, `St_PosTyp`, `Post_Comm`,
  `Post_Code`, `County`, …), so `address_points.py`'s `nena` reader reads it, with two
  differences from South Carolina's file that the reader now handles for any state: there is no
  `AddNum_Pre` (only the fields a layer has are selected, in the layer's own spelling), and
  `Post_Comm` is filled for every row (so the standard `city_fields` order works; South Carolina
  needed its own `City` column). `County` is the bare name in capitals ("WAYNE").
  `Inc_Muni` is filled for 59%, `Uninc_Comm` for 1%, `St_PosTyp` for 96%. Also in the file and
  unused: `Placement` (how the point was placed), `LandmkName`, `PlusCode`, census block.
- **Held out:** Wayne County (Goldsboro, Seymour Johnson Air Force Base, farmland; 71,229 rows)
  and Ashe County (rural, Blue Ridge mountains; 20,480 rows). The corpus's 600 North Carolina
  addresses come from them alone (`ADDRESS_POINTS.hold_out`). Wake and Mecklenburg, the
  most-searched counties, keep their points.
- **Evidence (2026-12-04):** 6,222,075 rows read into the index (91,709 held out),
  beside 1,645,082 OSM addresses and 2.4M Census block sides, on 603,526 street rows. Against a
  build without them: the held-out key is unchanged at 84% (87% in the first five), as it must
  be; on 600 addresses from the other 98 counties, first result right goes from 84% to 98%,
  "on the house" from 98 to 583 of 600, within 50 m from 226 to 557. Cost: the address index
  grows from 76 to 110 MB as stored (10,409 to 13,953 files, largest 1.95 MB), a cold address
  search downloads 110 kB at the median (was 101), and the geocode step takes 6 min 26 s and
  6.7 GB (was 3 min 53 s and 3.4 GB). Full table in `ACCURACY.md`.
- **Gotchas:** numbered highways are spelled in full ("NORTH CAROLINA HIGHWAY" "16", 92,000
  rows; "UNITED STATES HIGHWAY", 48,000), which is neither OSM's "NC-16" nor the Census's "State
  Hwy 16": three rows for one road, and the register's spelling is not what anyone types
  (`ACCURACY.md`, "Numbered highways"). Ordinals are spelled out ("NINTH STREET") where OSM has
  "9th Street": the app now reads both shards. Five counties are partly from non-NG911 sources (the service's metadata, read
  2026-12-03); 3 rows are filed under "SEVIER" (Tennessee); 50 rows have no postal community.
  The points also cover nothing over the state line: the 30-mile margin in South Carolina,
  Virginia, Tennessee and Georgia has OSM's addresses and Census ranges only (South Carolina's
  911 points could fill its side; not done).
- **Status:** in use from North Carolina's first build (2026-12-04), and the answer key.

### StratMap Address Points (TxGIO)

- **What:** Texas's statewide address points, 2026 edition: 12,142,647 points in all 254
  counties (against 10.99M households in the 2024 ACS), gathered by the state from the 9-1-1
  districts. Acquired March to July 2026, published 2026-07-28.
- **Publisher:** the Texas Geographic Information Office (TxGIO, formerly TNRIS, part of the Texas
  Water Development Board), through its StratMap program (`geographic.texas.gov/stratmap/address-points.html`)
  and the TxGIO DataHub (`data.geographic.texas.gov`, collection `be6d5f05-2f5f-4bb6-9717-1165de96e6cb`).
  Each point's `Source` names its 9-1-1 district ("Bexar Metro 911").
- **File:** `https://data.geographic.texas.gov/be6d5f05-2f5f-4bb6-9717-1165de96e6cb/resources/stratmap-2026-address-points_48_ap.zip`
  (331 MB; one file geodatabase `stratmap-2026-address-points_48.gdb`, layer
  `stratmap_2026_address_points_48`, in Web Mercator, reprojected by `ogr2ogr`). There is also one
  zip per county (`…_48NNN_ap.zip`, 254 of them). **The server (CloudFront) answers 403 to
  scripted requests**, our pipeline's User-Agent included; a browser downloads it. So the
  `Source` carries `manual=` instructions, and it was fetched once in a (signed-out) browser into
  `hah-data-cache/us/stratmap-2026-address-points_48_ap.zip` (2026-12-04). OpenAddresses'
  `us/tx/statewide` is its own upload of the 2025 edition.
- **Terms (read 2026-12-04 from the DataHub's catalogue, the same for every edition since
  2019):** "Creative Commons Zero v1.0 Universal" (CC0-1.0); the program page says the data is
  "available to the public for FREE". "AS-IS", "not for detailed analysis"; TxGIO "takes no
  responsibility for the spatial accuracy, completeness, or currency of the data". Copyright
  text: "Texas Geographic Information Office, Various 911 Districts". Nothing needed Andrew's
  decision. Credit line: `address_points_credit` in `regions/us_tx.py`.
- **Schema:** NENA field names (`Add_Number` as text, `AddNum_Suf`, `St_PreMod` … `St_PosMod`,
  `Unit`, `Post_Comm`, `Post_Code`, `County`, `FIPS`, `Source`), with no `AddNum_Pre`,
  `Inc_Muni` or `Uninc_Comm`: the `nena` reader selects what's there. `County` is the name in
  title case ("Bexar"); the hold-out compares in upper case.
- **Coverage gaps (from TxGIO's own ArcGIS layer, 2026-12-04):** points per household are 0.75 to
  1.05 in the five biggest counties (one point per apartment building explains the low ones), but
  **Nueces holds 9,005 points for 131k households: only Port Aransas and Robstown, not Corpus
  Christi**; Gregg 0.49 (Longview half missing); San Patricio 0.60. OpenAddresses has no Nueces or
  Corpus Christi source either. Those places keep OSM's addresses and the Census ranges.
- **Held out:** McLennan County (Waco, Baylor; 109,235 points) and Milam County (rural; 10,992
  points). The corpus's 600 Texas addresses come from them alone.
- **Evidence (2026-12-04):** 12,020,243 points read into the index (120,227 held out), beside
  1.8M OSM addresses and 3.2M Census block sides, on 897,062 street rows; 78% of points carry a
  ZIP, 90% a town. On 600 addresses from the other 252 counties (in the index, so an upper
  bound) first result right is 98%; in the held-out counties, which have only OSM and the
  ranges, 85% in McLennan and 46% in rural Milam (`ACCURACY.md`). The address index is 169 MB as
  stored (18,362 files, largest 2.31 MB); the geocode step takes 11 minutes and the build 9.3 GB
  at its peak.
- **Status:** in use from Texas's first build (2026-12-04), and the answer key.

### NYS SAM address points (NYS ITS)

- **What:** New York State's Street and Address Maintenance (SAM) address points: 6,581,632
  points statewide, **New York City included** (Bronx 105,519, Kings 308,540, New York 63,240,
  Queens 360,189, Richmond 129,775: 967,263, against 967,871 in NYC Open Data's own AddressPoint
  layer, so NYC's file is in it). 5.46M are primary points (one per address; the rest are extra
  entrances, units and structures). Updated quarterly as a file; the service every other Friday.
- **Publisher:** the NYS Office of Information Technology Services (ITS) GIS Program Office,
  `gis.ny.gov/streets-addresses`; the live layer is
  `nysgeohub.ny.gov/arcgis/rest/services/Address/NYS_Address_Points/FeatureServer/0`.
- **File:** `https://gisdata.ny.gov/GISData/State/Address_Points/SAM_Master_Statewide_Database.gdb.zip`
  (335,946,849 bytes, Last-Modified 2026-10-16): one file geodatabase, nested twice
  (`SAM_Master_Statewide_Database.gdb/SAM_Master_Statewide_Database.gdb`), layer
  `AddressPoints_SAM`. A scripted download works (200, byte ranges). Per-county zips sit beside
  it but leave out the five boroughs: use the statewide file. OpenAddresses' `us/ny/statewide` is
  an older upload of the same data.
- **Terms (read 2026-12-05 on gis.ny.gov/streets-addresses):** "Access to NYS Address Points is
  governed by Creative Commons 0 (CC0)". The hub item adds an "as is" disclaimer only. Nothing
  needed Andrew's decision. Credit line: `address_points_credit` in `regions/us_ny.py`.
- **Schema:** not NENA's names but the same parts: `PrefixAddressNumber`, `AddressNumber` (an
  integer), `SuffixAddressNumber`, `PreModifier` … `PostModifier`, `StreetName`, `PostType`
  (already abbreviated, "St"), `ZipName`, `ZipCode`, `CountyName`, `IncorporatedMunicipality`,
  `UnincorporatedMunicipality`, `PrimaryPoint`, `Status`. Read as NENA through `aliases` on the
  region's `AddressPoints`, with `where = "PrimaryPoint = 'Y' AND (Status IS NULL OR Status = 'Active')"`.
  - **The town is `ZipName`** ("Brooklyn", "Far Rockaway"): `CityTownName` is "New York" for
    every Brooklyn point.
  - **Queens's hyphenated numbers** are a prefix "53-" and an integer 7, which people write
    "53-07": the reader pads a single digit after a hyphen.
  - **GDAL 3.13.3's `ogrinfo -so -json` segfaults on this geodatabase**; its text summary works,
    and `present_fields` falls back to it.
- **Held out:** Broome County (Binghamton; 114,579 points) and Schoharie County (rural; 24,602).
  The corpus's 600 New York addresses come from them alone.
- **Evidence (2026-12-05):** see `ACCURACY.md` (New York) and `DATA.md` "New York".
- **Status:** in use from New York's first build (2026-12-05), and the answer key.

### Leefbaarometer 3.0, meting 2024

- **What:** the Dutch government's liveability measure (Ministry of the Interior, BZK; built by
  Atlas Research), version 3.0, 2024 measurement, per CBS buurt on the 2024 boundaries: a score
  (`lbm`, higher is more liveable; 3.16 to 4.83 in 2024), its difference from the 2018 reference
  (`afw = lbm − 4.102265`), and five dimensions that add up to that difference: `won`
  Woningvoorraad (housing), `fys` Fysieke omgeving (physical environment), `vrz` Voorzieningen
  (amenities), `soc` Sociale samenhang (social cohesion), `onv` Overlast en onveiligheid
  (nuisance and crime). 13,987 of the 14,574 land buurten have a 2024 score; the rest have too
  few homes or measures. Also published per wijk, gemeente, PC4 and 100 m grid square (544,892
  squares with at least five residents), and every measurement since 2002 on today's boundaries.
- **Files:** `https://www.leefbaarometer.nl/resources/open-data-leefbaarometer-meting-2024.zip`
  (511 MB; CSVs, not the Excel the page mentions: `Leefbaarometer-scores buurten 2002-2024.csv`,
  16.7 MB, columns `bu_code, bu_naam, jaar, lbm, afw, fys, onv, soc, vrz, won`, "NA" where
  missing) and `https://www.leefbaarometer.nl/resources/geometrie-lbm3-2024.zip` (282 MB;
  `buurt 2024.gpkg`, layer `buurt 2024`, `bu_code, bu_naam, gm_naam`, EPSG:28992, the 14,574 land
  buurten). Both zips carry macOS `__MACOSX/._*` copies: the reader skips them.
- **Terms (read 2026-12-05 on leefbaarometer.nl/page/Opendata):** "Op deze data is de Creative
  Commons Publieke Domein verklaring (CC0) van toepassing … ook naamsvermelding is daarbij geen
  verplichting", with the request not to suggest the government endorses derived work. Credited
  anyway, with that disclaimer (`ATTRIBUTION` in `regions/nl.py`).
- **Protected characteristics (checked, Andrew's question):** version 3.0 dropped "alle
  indicatoren die refereren aan migratieachtergrond, leeftijd, uitkeringsafhankelijkheid,
  huishoudsamenstelling en opleiding" as potentially stigmatising ("Leefbaarometer 3.0
  Instrumentontwikkeling", Atlas Research, December 2021, summary;
  `zoek.officielebekendmakingen.nl/blg-1026260.pdf`). Version 2.0 had the share of non-Western
  origin groups. What remains (figures 5.3 and 5.4 there: 40 local characteristics, 60
  indicators) is about places: homes' size and type, green space, noise, fine dust, flood
  depth, earthquakes, distances to amenities, jobs reachable, residential turnover, life-stage
  mix, density, violent crime, vandalism, public disorder and residents' felt safety.
- **How it's used:** `zones/leefbaarometer.py`. The score and each dimension are ranked into
  deciles among the scored buurten (10 the most liveable), as six indicators: Liveability,
  Nuisance and crime, Amenities, Social cohesion (a new canonical id, `cohesion`), Housing,
  Physical environment. The CBS Wijk- en Buurtkaart 2024 (`geodata.cbs.nl/files/Wijkenbuurtkaart/
  WijkBuurtkaart_2024_v3.zip`, 106.7 MB; 14,668 buurten, 14,574 with `water = 'NEE'`; publishing
  the geometry is allowed with credit to CBS and Kadaster) has the same land buurten: not needed.
- **Status:** in use from the Netherlands' first build (2026-12-05). Andrew chose it over an own
  CBS income index (2026-12-05).

### BAG (Basisregistratie Adressen en Gebouwen) via PDOK

- **What:** the Netherlands' register of addresses and buildings (Kadaster), as PDOK's
  `bag-light.gpkg`: one uncompressed GeoPackage (7,834,460,160 bytes, rebuilt daily), EPSG:28992.
  Layers with addresses: `verblijfsobject` (points: homes, shops, offices; about 10.0M),
  `ligplaats` (houseboat berths, 12.8k polygons) and `standplaats` (mobile-home pitches, 54.9k),
  each with `openbare_ruimte_naam` (street), `huisnummer`, `huisletter`, `toevoeging`,
  `postcode`, `woonplaats_naam`, `status` and `bronhouder_identificatie` (the municipality's CBS
  code). Only each object's main address. Also `woonplaats` (2,503 multipolygons).
- **File:** `https://service.pdok.nl/kadaster/bag/atom/downloads/bag-light.gpkg` (feed:
  `service.pdok.nl/kadaster/bag/atom/bag.xml`). PDOK serves under 1 MB/s per connection
  (2026-12-05): it was fetched in five byte ranges at once. The full XML extract
  (`lvbag-extract-nl.zip`, 3.66 GB) needs parsing; NLExtract's CSVs are now paid.
- **Terms:** the Atom feed's rights are CC0 1.0 (`creativecommons.org/publicdomain/zero/1.0`);
  the NGR record says "Geen beperkingen" (public domain mark). Credited.
- **How it's used:** the `bag` schema in `address_points.py` (ogr2ogr, SQLite dialect: the
  polygons' centroids; withdrawn, never-built and mistaken objects left out). A house letter is
  kept ("92a"), an addition ("-2", "II": a flat) dropped. Postcodes ("1012LG", and each
  four-digit area) at the middle of their addresses (`geocode.build_nl_postcodes`): no open
  PC6-to-point file exists (CBS publishes PC6 and PC4 polygons, CC BY 4.0).
- **Held out:** Deventer (0150, a city of 100,000) and Westerwolde (1950, rural Groningen) are
  left out of the index; the corpus's 600 Dutch addresses come from them. Their postcodes stay in.
  The corpus's places are the BAG's woonplaatsen (not where OSM's place names come from).
- **Status:** in use from the Netherlands' first build (2026-12-05).

### Natural Earth admin-0 countries

- **What:** country outlines at 1:10m (`ne_10m_admin_0_countries.zip`, 4.9 MB,
  `https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip`).
- **Terms:** public domain ("No permission is needed to use Natural Earth"; naturalearthdata.com
  terms of use); "Made with Natural Earth" is the suggested credit.
- **Use:** `pipeline/scripts/make_area.py` cuts other countries' land out of a US state's
  30-mile margin when drawing its clip `area` (Texas: Mexico). Build-time only: the ring it
  prints is pasted into the region module, and nothing from Natural Earth is published. Its
  borders differ from the Census's by a few hundred metres, so the state itself is always kept.
  Also the land on the overview map beside "Where are you looking?" (`scripts/make_overview_map.py`
  writes `app/src/data/overview-map.json`, 44 kB, bundled with the app; with the Census state
  outlines for the US states). Credited in the app's "Data sources" panel only through OSM and the
  Census lines already there: public domain needs no credit, and the map shows no data from it.

### Redfin

- **What:** Redfin's own (undocumented) web search endpoints, called by the listings service
  (`listings/hah_listings/adapters/`), first in the order for `us-sc`.
- **Requests:** sale `GET /stingray/api/gis?al=1&include_nearby_homes=true&market=south-carolina&…&poly=<ring>&user_poly=<ring>`;
  rent `GET /stingray/api/v1/search/rentals?…&market=south-carolina&poly=<ring>`. Rings are
  `lon lat` pairs, comma-separated, closed, percent-encoded. Full detail in `listings/README.md`.
- **Gives:** price, beds, baths, type, address, area, lot, year built, days on market, status,
  remarks; a photo for about half the homes for sale (built from `mlsId`, `dataSourceId` and the
  photo version), none for rentals. 350 homes a request; budget 400 requests a day.
- **Terms:** using the endpoint is against Redfin's terms (section 2.3.5, read 2026-12-03: "You
  may not automatedly crawl or query the Services for any purpose or by any means … without"
  written permission). **Andrew accepted that for a
  low-volume, rate-limited, non-commercial service that can't easily be abused (2026-11-30).**
  Nothing is stored beyond a 12-hour cache; photos load from Redfin's CDN, never copied.
- **Gotchas (learned 2026-11-30/12-01):**
  - The polygon is honoured **only with `market=<state>` and both `poly` and `user_poly`**;
    without `market` it's silently ignored. A browser `User-Agent` is needed.
  - Sale responses start with `{}&&`; rental responses don't, and have a different shape.
  - Beds filters are `num_beds` and `max_num_beds` (`min_beds`/`max_beds` are ignored).
  - Rental `propertyType` 13 covers some apartment buildings as well as townhouses.
  - Holes in the polygon are ignored; the service trims to the polygon itself.
- **North Carolina (probed 2026-12-04 from hf2, three requests, 15 s apart, all HTTP 200):** the
  slug is `north-carolina`. One Raleigh cell (-78.65, 35.75 to -78.60, 35.80): 214 homes for sale,
  all inside the cell, 87 with a photo; 158 rentals, all inside. One cell over the state line
  (Fort Mill, SC, -80.95, 34.98 to -80.90, 35.03) asked with `market=north-carolina`: 63 homes for
  sale, all inside, with `/SC/Fort-Mill/…` links. So **`market` switches the polygon on but does
  not confine results to that state**: a region's 30-mile margin gets homes too.
- **Filters (2026-12-05, `docs/research/home-filters/`):** every rental filter in Redfin's panel was
  captured with its upstream parameter in a signed-out browser (dogs, cats, laundry, parking, pool,
  A/C, dishwasher, furnished, utilities included, short-term lease, deals, tours, move-in date, sqft,
  baths, property type `uipt` 1 house / 2 condo / 3 townhouse / 4 apartment, minimum walk, transit
  and bike score, school rating, and `is_student`, `is_income_restricted`, `is_senior_living`,
  `is_military`). Rental records carry `isStudent`, `isIncomeRestricted`, `isSeniorLiving` and
  `isMilitary` on every home, and `keyFacts` (about three each) with `includeKeyFacts=true`. The
  sale parameter names came from the search page's own JavaScript bundles (no searches) and were
  confirmed with 11 spaced probes from hf2 (`gar`, `hoa`, `min_year_built`, `ft`, `open_house`
  work; `rd=1` did nothing). The site **blocked a research browser on this Mac** (CloudFront 403)
  after about 70 requests in three minutes; the service on hf2 was unaffected. All of it is in
  `listings/hah_listings/filters.json`, the catalogue the app and service share.
- **What a rental's type is worth (2026-12-05, 3,193 cached rentals in TX, NC and SC):** the
  `propertyType` is the lister's choice. Of 766 rentals typed "house", the descriptions of about
  60 say apartment, condo or apartment complex; 322 have a unit in the address, and those include
  detached cottages and back houses ("Unit D… detached one bedroom cottage"; Andrew's own Austin
  back house's lease said "Unit B"). So `wholeHouse` reads the description first and the unit
  second (`listings/README.md`). The description is only the first ~300 characters in search
  results; ShowMojo ads often have none after their header.
- **Bait listings in Redfin's rentals (2026-12-05):** 17% of Austin's cached rentals (396) open
  with one text ("Looking for a one bedroom that feels easy to love…"), all one-beds at $800–$1,108;
  132 more are ShowMojo ads with one phone number ("REF: # A104 Refer this number when you reaching
  us about this AD"). Checked against our own address data (OSM and StratMap points in the
  published `geocode/addr`), 358 of the first group's addresses and 111 of the second's don't
  exist, against about 2% of other rentals (mostly new buildings). The listings service flags them
  (`bait.py`) and US rentals hide them by default.
- **Status:** in use since 2026-12-01 (app 2.4.0). A new US state needs its `redfin_market`
  slug in `listings/hah_listings/config.py`: the state's name in lower case with hyphens worked
  for both Carolinas.

### Realtor.com

- **What:** Realtor.com's GraphQL search endpoint `https://www.realtor.com/frontdoor/graphql`,
  called directly with `httpx` as a circle around each 0.05° cell. Second in the `us-sc` order.
- **Gives:** the same fields as Redfin, with a photo and remarks for nearly every home, sale and
  rent. **200 homes a request at most** (asking for 350 returns a GraphQL error); budget 200 a day.
- **Terms:** as Redfin: against its terms ("Except with the express written permission of Move,
  you shall not … access … collect, scrape … by any automated means", read 2026-12-03), accepted
  by Andrew on the same conditions.
- **Gotchas:** the website blocks automated browsers within a few page loads (Kasada, HTTP 429),
  but the GraphQL endpoint answered four probes from hf1 without a challenge; `description.baths`
  counts a half bath as one (use `baths_full` and `baths_half`); 135 of 200 rentals had no
  `list_date`; photos come from `ap.rdcpix.com` (so the CSP allows `https://*.rdcpix.com`).
  Upstream price and beds filters are sent in HomeHarvest's form and not yet confirmed by a probe.
  Its `tags` (snake_case amenity words) and `pet_policy` become filter tags (`adapters/realtor.py`
  `TAG_WORDS`). On 2026-12-05 the website answered a signed-in browser with HTTP 429 on the first
  page, so its filter variables were not captured; it is a fallback, so its homes are checked
  against filters on their own tags only, and the sheet says when homes couldn't be checked.
- **Status:** in use since 2026-12-01.

### RentCast

- **What:** RentCast's official listings API, with our key (`RENTCAST_KEY` on hf2). Last in the order.
- **Requests:** `GET https://api.rentcast.io/v1/listings/sale` or `/v1/listings/rental/long-term`
  with latitude, longitude, radius (miles), `status=Active`, `limit=500`, key in `X-Api-Key`.
  HTTP 404 means nothing matched.
- **Gives:** price, beds, baths, type, address, area, year built, days on market, MLS name and
  number. **No photo, no remarks, no listing link.** Agent contact fields are dropped.
- **Limits:** the free Developer plan is **50 requests a calendar month**, then $0.20 a request;
  paid plans start at $74 a month for 1,000 (rentcast.io/api, 2026-12-03). That's why it's the
  last fallback.
- **Terms:** a legitimate API. Its pages allow "any use case that is not specifically prohibited
  under our Terms of Use", list giving data to an app's end users as allowed, and say "We do not
  require you to add attribution or RentCast branding" (checked 2026-12-03; the full Terms of Use
  not read).
- **Status:** in use since 2026-12-01; one real probe returned 204 homes for a Charleston cell.

### Funda

- **What:** funda.nl's own website search, called by the listings service for `nl`
  (`listings/hah_listings/adapters/funda.py`), its only source there.
- **Requests:** `GET https://www.funda.nl/zoeken/huur/` (or `/zoeken/koop/`) with
  `custom_area=<ring>` (a Google encoded polyline, precision 5, **longitude first** in each pair),
  `availability=available,negotiations`, `object_type=house,apartment`, ranges `price=`,
  `bedrooms=`, `floor_area=` as `min-max` (either end open) and `page=N` from 1. 15 homes a page.
  Results are in the page's `<script id="__NUXT_DATA__">` (a Nuxt devalue array), `pinia.search`
  (`listings`, `totalListingsCount`, and `criteria`: what Funda read from the URL).
- **Bot check:** plain HTTP gets "Je bent bijna op de pagina die je zoekt"
  (`__akam_recaptcha_validate`). curl_cffi impersonating Safari, `Accept-Language: nl-NL`, from
  hf2 gets the page; impersonating Chrome got HTTP 403. **Andrew approved getting round the check
  (2026-12-06).** After three 200s, hf2's own IP got 403 from ~23:55 UTC on 2026-12-06 (still at
  ~00:10 the next probe). So pages go through transports (below): direct, then ProxyEmpire (a
  Dutch residential IP), then Firecrawl. A refused transport rests (1 h, 6 h, 24 h) and the next
  is tried; when all refuse, the source pauses (the breaker).
- **Gives:** price (rent a month; sale asking price), bedrooms, rooms, floor area and plot in m²,
  house or apartment, energy label, new build or not, status (`under_option` …), listing date,
  address with postcode, the listing office, photos on `cloud.funda.nl`. **No coordinates**: the
  service places each home at its postcode's middle from our own `geocode/pc` (BAG), and drops one
  whose postcode we don't have.
- **Probes (2026-12-06, from hf2 in a throwaway container):** a 4-point area around Woerden (rent,
  no filters): HTTP 200, 7 results, Funda's `criteria.custom_area` echoing our points longitude
  first; one was a parking space (`object_type=parking`), hence the type parameter. Then two
  pages, 25 s apart, of one Utrecht cell (5.10, 52.05 to 5.15, 52.10) for sale with
  `price=300000-600000&bedrooms=2-&floor_area=60-`: both HTTP 200, 15 + 15 different homes of 292,
  every one within the filters (prices 389,000 to 600,000, 2+ bedrooms, 67 m² up), and the
  criteria echo showing each parameter read; **all 30 placed by postcode, all inside the cell**.
  Not probed: `object_type` with one value alone, and a polygon of 300 points (an earlier session
  saw one accepted at about 1,460 encoded characters; the adapter simplifies above 1,400).
- **Limits:** budget 300 lookups a day (`budget_funda`); each fetches up to 3 pages
  (`funda_max_pages`, 45 homes) paced like separate calls, so a busy cell is `truncated` (Utrecht
  had 292 for sale in one cell).
- **Terms:** Funda's own terms page was not read (funda.nl bot-checks automated fetches). The
  2026-12-05 research below found Dutch portals' terms forbid systematic reuse, and Funda enforced
  its database right against Jaap.nl in 2007. Low volume, a 12-hour cache, photos loaded from
  Funda's host, never copied; credited "Listings via Funda".
- **Status:** in use for `nl` since listings 0.5.0 and data `nl/2026-12-06`; through transports
  since listings 0.6.0 (2026-12-06). After the 0.6.0 deploy (~00:30 UTC 2026-12-07) direct from
  hf2 answered 200 again: the block on hf2's IP lasted under a day.

### ProxyEmpire and Firecrawl: transports for scraped sources

Not data sources: two ways for the listings service to fetch a portal's page when the portal
refuses hf2 itself (`listings/hah_listings/transport.py`). **Andrew approved both (2026-12-06)**,
"since both will most likely end up being required for scraping some sites for some regions
anyway", and pays for both accounts. Each source has an order, `transports_<source>` (Funda:
`direct,proxyempire,firecrawl`); each source-and-transport pair has its own breaker; each paid
transport a daily budget with an ntfy alert at 80%, and an alert when a fallback starts.

- **ProxyEmpire** (proxyempire.io), rotating residential proxies. Gateway `v2.proxyempire.io:5000`;
  targeting goes in the username: `<account>-country-nl-sid-<8 chars>` (also `-region-`, `-city-`,
  `-zip-`, `-isp-`, `-asn-`, then `-ttl-30m` after the `sid`; order matters, a wrong order gives
  407). **A country per region** (Andrew, 2026-12-06: Dutch sites trust Dutch IPs more): the
  transport sets the country on every request (`nl` for Funda) whatever the stored string says.
  A `sid` keeps one IP until a refusal, then a new one is drawn. Pricing (2026-12-06, with the
  EMPIRE50 code): pay as you go $3.50/GB, Starter 7 GB for $20 a month, unused GB roll over.
  Terms (SWIFT SAAS LTD, Bulgaria): no clause on scraping sites; you answer for "website terms"
  and the law; financial and government sites blocked. Secret: `PROXYEMPIRE_PROXY`
  (`host:port:user:password`, as the dashboard gives it; the Mac's `.envrc` has it as
  `PROXYEMPIRE_PROXY_ONE`). Budget `budget_proxyempire` 150,000 kB a day (~$0.45 at most).
  **Funda through it (2026-12-06, from the Mac):** HTTP 200, a 187 kB page, 5 homes parsed and placed.
  From hf2 after the deploy: one refusal on the first IP drawn, then a new session exited in NL
  and got HTTP 200 (187 kB). Residential IPs vary: one bad IP rests the transport for an hour
  (a retry with a fresh IP before resting is a follow-up).
- **Firecrawl** (firecrawl.dev), a hosted browser: `POST https://api.firecrawl.dev/v2/scrape` with
  `formats: ["rawHtml"]` (Funda's data is in a script tag, so markdown won't do), `proxy:
  "enhanced"`, `waitFor: 2000`, `maxAge: 0`. 1 credit a page, escalation included. Its own status
  of the page is `data.metadata.statusCode`; `SCRAPE_ALL_ENGINES_FAILED` is a refusal; its own 401/402/403
  (key, credits) rest it with an ACTION alert. **Funda through it (2026-12-06):** with `proxy:
  "auto"` and `location: {country: "NL"}`, `SCRAPE_ALL_ENGINES_FAILED`; with `"enhanced"` and
  `waitFor`, HTTP 200 in 11.7 s, 217 kB, 5 homes. So **one results page a lookup**
  (`firecrawl_max_pages`). Andrew's plan had 98,972 of 100,000 credits (2026-12-06). Secret:
  `FIRECRAWL_API_KEY`. Budget `budget_firecrawl` 200 credits a day.

### Zoopla, Rightmove, OnTheMarket links

- **What:** not a data source: GB's hand-off is a link to the portal's own map search with the
  answer drawn as an encoded polyline (`engine/src/portals.ts`). Nothing is fetched by us.
- **Findings (2026-11-28, real browser):** Zoopla and OnTheMarket honour keyhole holes,
  Rightmove ignores them (the UI warns). Zoopla's page has a stale "0 results" string: read the
  "N of M" badge. URL length matters: the 2019 app's 4,053-character polyline made a 6.5 KB URL.
- **Filters (2026-12-05, Leeds, signed-out browser):** Rightmove's URL names were read from its
  filter panel and confirmed by a built link whose page title read them back: `propertyTypes`,
  `minBathrooms`, `furnishTypes`, `letType=shortTerm`, `maxDaysSinceAdded`, `includeLetAgreed`,
  `includeSSTC`, `mustHave=` and `dontShow=` (garden, parking, houseShare, retirement, student,
  buildToRent, newHome, sharedOwnership, auction). Links now carry them all from the catalogue.
  OnTheMarket's "More filters" were read (pet friendly, accessible, greener choice, recently
  reduced) but its URL names weren't confirmed; Zoopla showed a Cloudflare challenge. Both keep
  the earlier mapping.
- **Status:** in use for GB. No US portal takes a drawn polygon in a link, which is why the US
  has in-site listings instead (below).

---

## Detail: answer keys and references (nothing published)

The rule (`TESTING.md`): **an answer key must not be a source that's in the index.** OSM and
Census TIGER are in the index, so neither may grade search.

### HM Land Registry Price Paid

- **What:** every residential sale in England and Wales, with the full address and postcode.
- **File:** the monthly update,
  `http://prod.publicdata.landregistry.gov.uk.s3-website-eu-west-1.amazonaws.com/pp-monthly-update-new-version.csv`
  (17 MB, about 95k rows), cached as `hah-data-cache/corpus/pp-monthly.csv`. The full file is
  much larger and wasn't needed.
- **Used for:** 300 GB corpus cases (`src: land-registry-price-paid`): real addresses in the
  shapes people paste them (with postcode, with town, typed, flats), located by the postcode's
  Code-Point point with a 0.6 km tolerance. No coordinates of its own.
- **Licence:** OGL v3, with the credit "Contains HM Land Registry data © Crown copyright and
  database right <year>. This data is licensed under the Open Government Licence v3.0." **But the
  address fields aren't fully covered by the OGL** (gov.uk Price Paid page, checked 2026-12-03):
  "Price Paid Data contains address data processed against Ordnance Survey's AddressBase Premium
  product, which incorporates Royal Mail's PAF® database (Address Data). Royal Mail and Ordnance
  Survey permit your use of Address Data in the Price Paid Data: for personal and/or non-commercial
  use; to display for the purpose of providing residential property price information services. If
  you want to use the Address Data in any other way, you must contact Royal Mail." Address Data
  means postcode, house number or name, flat, street, locality, town, district and county.
- **What that means for us:** the 300 sampled addresses are committed to this public repo as test
  cases. A free, non-commercial hobby project reads as "non-commercial use", but publishing them in
  a public repo is a redistribution the passage doesn't name. **Andrew decided (2026-12-03) to keep
  them in the repo.** Never put Price Paid addresses in the index.
- **Gaps:** England and Wales only (no Scotland); only homes that sold; a postcode point isn't
  the door.

### Census place gazetteer

- **What:** the internal point, land area and name of every incorporated place (city, town,
  village) and census-designated place (a named community with no government of its own), national.
- **File:** `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip`
  (1.2 MB, pipe-delimited), cached as `hah-data-cache/us/2025_Gaz_place_national.zip`. Public domain.
- **Used for:** 240 North Carolina corpus cases (`src: census-place-gazetteer`): 80 incorporated
  places and 40 CDPs, bare and with ", NC" (`us_places` in `make_search_corpus.py`). The first
  place cases for a US region from outside OSM (the playbook suggested GNIS, but OSM's US place
  names were imported from GNIS, so it isn't independent; the Census list is a different one).
- **Limits:** the answer is the middle of the place's outline, not its centre, so the tolerance is
  the place's radius (at least 2 km); "(part)" and hyphenated twin places are skipped; CDPs are a
  statistical convenience and some carry names nobody uses.
- **Status:** answer key since 2026-12-04. Never put it in the index without replacing it here.

### OS Open Names

- **What:** Ordnance Survey's gazetteer of GB roads, settlements (city, town, village, hamlet,
  suburban area), postcodes and named places, with points in BNG.
- **File:** `https://api.os.uk/downloads/v1/products/OpenNames/downloads?area=GB&format=CSV&redirect`
  (103 MB zip, 824 files), cached as `hah-data-cache/corpus/opname_csv_gb.zip`.
- **Used for:** 647 GB corpus cases (`src: os-open-names`): roads, towns, villages, hamlets,
  suburbs and stations, bare and as "Place, County".
- **Licence:** OGL v3 (OS OpenData). Its `Doc/licence.txt` asks for the same three lines as
  Code-Point Open (OS, Royal Mail, National Statistics), if it is ever published.
- **Could it go in the index?** It would fill GB hamlets and small places OSM lacks (a known
  failure), but then GB would need another answer key. Not tried.

### TravelTime isochrones

- **What:** 253 responses from TravelTime's commercial `/time-map` API (58 origins, 2019–2026),
  recovered from the 2019 app's request cache: `~/Projects/beveradb/home-area-helper-hf1/reference-isochrones/traveltime-cache.geojson`
  (outside git).
- **Used for:** the travel-time accuracy benchmark (`engine/bench/accuracy.ts`; results and caveats
  in `ACCURACY.md`). TravelTime is a reference, not ground truth.
- **Terms:** a keyed API, used under Andrew's agreement with TravelTime ([TravelTime API](#traveltime-api));
  these cached responses are kept privately and never published.
- **Gap:** no US references, so US driving accuracy is unmeasured.

### Walk Score

- **What:** 13,414 Austin, TX streets with Walk, Bike and Transit Scores, collected from the Walk
  Score API in 2022 for Andrew's `walkable-streets-polyline` project
  (`~/Projects/beveradb/walkable-streets-polyline/data/batch-geocoder-output-filtered-formatted-with-walkscore.csv`).
- **Used for:** calibrating our walkability score (`pipeline/scripts/calibrate_walkability.py`):
  Pearson 0.91, Spearman 0.91, mean absolute difference 7.6 points, same named band 73%; the
  fitted curve came out the identity, so the published score is uncalibrated (`ACCURACY.md`).
- **The API itself: rejected** for the app. It needs keys at runtime, and its terms (read
  2026-12-03) say "not to cache (unless approved by WS in writing), store, reproduce, modify,
  distribute" scores; display is allowed only unmodified, on the licensee's own site. Ours is ODbL-derived and works
  anywhere with an OSM extract. Andrew agreed (2026-11-29).
- **Gap:** one city, in the US. GB agreement is unmeasured (no GB Walk Score data).

### CDC/ATSDR Social Vulnerability Index

- **What:** CDC/ATSDR's SVI 2022, census tracts, four themes as percentiles (higher = more
  vulnerable). State file: `https://svi.cdc.gov/Documents/Data/2022/csv/states/SouthCarolina.csv`
  (1 MB; US file `SVI_2022_US.csv` 61 MB). 1,317 SC tracts. `-999` means missing.
- **Tested as:** the recommended index in the first research pass (2026-11-29), then the
  validation for our own (Spearman 0.85 between our block-group index and SVI theme 1).
- **Rejected as the index because** themes 2 (age, disability, single parents, English
  proficiency) and 3 (racial and ethnic minority status) are protected characteristics, and the
  overall figure includes them. A home-search tool ranking neighbourhoods "better" by those is
  steering. Theme 1 alone was the fallback; our ACS index is finer (block groups vs tracts).
- **Licence: unverified.** The SVI download pages state no terms; as federal work it's presumably
  public domain. CDC suggests a citation ("Centers for Disease Control and Prevention/ Agency for
  Toxic Substances and Disease Registry/ Geospatial Research, Analysis, and Services Program.
  CDC/ATSDR Social Vulnerability Index [year] Database [US/State]", with access date and URL).
  2022 is still the latest release (checked 2026-12-03; the pages are now under
  `atsdr.cdc.gov/place-health/php/svi/`). The site went offline in early 2025 and came back;
  mirrors exist. Keep a cached copy.

### Photon

- **What:** Komoot's open-source OSM geocoder (Apache-2.0, needs OpenSearch). Public demo at
  `photon.komoot.io`, whose only terms are "please be fair - extensive usage will be throttled"
  and no availability guarantee (checked 2026-12-03). One request a second was fine.
- **Tested:** 501 sampled corpus cases at one request a second against the demo (2026-12-02).
  First result right: ours 78% vs Photon 75% in GB; ours 79% vs 43% in SC. Photon was better on
  "Place, County" and small places our index lacked (since fixed with admin areas); ours on
  pasted addresses, flats and US house numbers (Census ranges).
- **Rejected as the search** on that evidence, and because a geocoder needs a server: queries
  would leave the browser, against "nothing you enter leaves your browser". Self-hosting Photon
  on hf2 as a named exception is still an option if evidence changes; Andrew would need to agree.
- **Also useful:** a second opinion on hard cases; it found the "constructor" crash.

### Outside pages for adversarial testing

- Wikipedia articles (95 GB cases, most of SC's), Redfin's rental sitemap pages (SC apartment
  names), unitedstateszipcodes.org, company sites, and generated shapes (typos, grid refs, links).
  309 failures from 2026-12-02 are in `docs/handoff/2026-12-02-search-failures/`; 63% pass now.
  Only facts are taken; nothing is published. Some GB reference coordinates were entered from
  memory: check one before trusting a "fail".

---

## Detail: tested and rejected

### OpenAddresses `us/nc/statewide`

- OpenAddresses' source for North Carolina (`sources/us/nc/statewide.json`, last changed
  2024-07-09) points at `…/NCOM-data/addresses/AddressNC-addresses-07-03-2024.zip`, which NC
  OneMap has since deleted (HTTP 404 with a delete marker, 2026-12-04). Its last processed
  output is from 2024-07-12 (186 MB; `batch.openaddresses.io/api/data?source=us/nc/statewide`),
  29 months old. Its licence field is just NC OneMap's terms page.
- **Rejected (2026-12-04):** the publisher's own current file is one request away (above), so there
  is nothing to gain from a stale copy. What OpenAddresses was good for: its source file named
  the bucket, which is how the bulk download was found. **For any state: read the OpenAddresses
  source JSON for the publisher's URL, then go to the publisher.** The `openaddresses` schema
  reader in `address_points.py` is still unit-tested only.

### Neighborhood Atlas ADI

- **What:** UW–Madison's Area Deprivation Index, block groups, national percentiles and state
  deciles (v4.0.1, 2024).
- **Rejected on licence (2026-11-29):** a login, use limited to "internal non-profit educational,
  research, and public health purposes", and no right to "republish, or redistribute" without
  written permission. "Neighborhood Atlas" is a registered trademark.
- **Also weak as a measure:** its inputs aren't standardised before weighting, so median income
  and median home value account for nearly all of the score (Petterson 2023: 98.8%; Hannan et al.,
  Health Affairs 2023). For a house-hunting tool it's close to a home-value ranking.
- **If ever granted:** the terms also require a citation (Kind & Buckingham, NEJM 2018, with the
  ADI version and download date) and forbid using the university's or the Atlas's names in
  publicity without approval.
- **Decision:** Andrew asked UW–Madison for permission through their contact form on
  2026-11-30. Nothing ADI-derived is published until they agree. No reply recorded as of 2026-12-03.
- **Alternative that worked:** an index computed from ACS ourselves (above). Open implementations of
  published methods if a citable method is wanted: `sociome` (R, MIT), `ndi` (R, Apache-2.0);
  methods: Messer's NDI, Singh/ADI standardised, Robert Graham Center SDI, NCI/Yost, ICE.

### Census Data API

- Simpler than the bulk files, but every query now needs a (free) key ("An API key must be used
  with all data queries", API user guide, checked 2026-12-03), and output carries the notice
  "This product uses the Census Bureau Data API but is not endorsed or certified by the Census
  Bureau". Not used: the table-based summary files need no key and serve every state at once.

### Google Geocoding and Places

- The 2019 app geocoded with Google; **its key stopped working and the live site died with it**
  (`docs/legacy/LEGACY-APP.md`). That's why the rebuild has no keyed API on the critical path.
- Rejected again for place search on 2026-12-02: a third party, paid, and its terms forbid what
  we do. Google Maps Platform service terms §15 (read 2026-12-03): "Customer must not use Google
  Maps Content from the Places API in conjunction with a non-Google map"; coordinates may be
  cached for 30 days only (place IDs indefinitely). Geocoding has the same non-Google-map clause. Short links (`maps.app.goo.gl`) can't be
  followed without asking Google, so the app explains how to get the full link.

### Zillow

- Bounding box in a link works (`searchQueryState.mapBounds`). A drawn polygon needs a
  `customRegionId` minted by `POST /search/GetSearchPageCustomRegion.htm` with
  `clipPolygon=lat,lon|…`: ids came back without login (a 500-vertex ring yes, 3,000 vertices
  `null`), but the response has no CORS header, so a page can't read it, and our CSP forbids the
  request. A Worker could do it: rejected (a server, an undocumented endpoint behind a bot wall).
  The "press and hold" wall appeared after about ten automated page loads.
- As a listings source: rejected (blocks even paid proxies; design spec).
- Untested: whether an id-based link honours holes; how long ids last.

### US portal links


**Re-tested 2026-12-06 (Andrew's OK for a visible Chrome window):** Redfin's drawn area narrows
the results (3,834 rentals) but its URL keeps only `viewport=north:south:east:west`; adding
`user-poly=` or `poly=` (the API's parameter) to the URL is dropped. A box on a state page works:
`/state/Texas/rentals/filter/viewport=30.32:30.25:-97.7:-97.8` (3,586 rentals) and
`/state/Texas/filter/viewport=…` (884 homes for sale): the fallback's rough links
(`home_links` in `regions/us_state.py`). Zillow answered its rentals page with "Press & Hold to
confirm you are a human" (not attempted); Realtor.com with 429. Zillow is still untested: a person
would have to pass its check and draw an area.
- **Redfin:** `/city/<id>/SC/Charleston/filter/viewport=N:S:E:W` (bounding box; needs Redfin's
  numeric city id). Its internal API takes `user_poly`, but six page-URL variants carrying it all
  redirected to the plain city page.
- **Compass:** `/homes-for-sale/_map/mapview=N,E,S,W/` (bounding box only).
- **Realtor.com:** reported `?view=map&pos=…` and `&qdm=true&points=<encoded polyline, lng/lat>`;
  never tested (HTTP 429 to the automated browser both times).
- **Apartments.com, Homes.com, HotPads, Trulia, Zumper, Movoto:** opaque tokens or undocumented.
- **Decision (Andrew, 2026-11-30):** no bounding-box links; build in-site listings instead.
  "This system won't be useful at all in the US until we figure that out."

### HomeHarvest

- MIT Python client for Realtor.com (2.1.0, 2026-11-24). Read and measured on hf1 without
  requests: takes a place name, not coordinates; retries a 429 five times (our rule: stop at the
  first refusal); 177 MB of dependencies (pandas, numpy) in a 256 MB container. Rejected; the
  adapter posts the same kind of GraphQL query itself. The design spec also notes it broke
  repeatedly in December 2025.

### MLS feeds and scraper services

- MLS/IDX feeds need broker sponsorship; scraper-as-a-service products cost money or search by
  keyword only. Rejected in the listings design (`docs/superpowers/specs/2026-11-30-listings-service-design.md`).

---

## Detail: researched, not tried

### Nominatim and Pelias

- **Nominatim:** OSM's own geocoder. The public instance's policy (read 2026-12-03) allows at most
  one request a second, needs a real User-Agent, says of autocomplete "you must not implement
  such a service on the client side using the API", and discourages bulk geocoding. Self-hosting
  needs a large server.
- **Pelias:** MIT software over OSM (ODbL), OpenAddresses (licence per source), Who's On First
  and Geonames (CC BY), with libpostal address parsing. Heavier than Photon. Worth trying only as
  a self-hosted fallback.
- Both need a server, which the "static files only" rule forbids without Andrew's agreement.
  Ideas worth borrowing instead: libpostal-style parsing, a typo index.

### Overture Maps

- Overture Maps Foundation's open map data, in GeoParquet: places, buildings, transportation,
  divisions (admin areas), addresses.
- **Licences by theme** (docs.overturemaps.org/attribution, read 2026-12-03): base, buildings,
  divisions and transportation are **ODbL** (they're largely OSM; transportation also credits
  TomTom). Places has no single licence: Meta, Microsoft and PinMeTo data CDLA Permissive 2.0,
  Foursquare Apache 2.0, AllThePlaces CC0. Addresses: licence **per source** (175+ sources).
- **Addresses theme:** Alpha; 41 countries and 475M+ points; the US, Germany and Taiwan only
  partly. Mostly from OpenAddresses, AddressForAll and the US National Address Database, so it is
  **not independent** of those as an answer key. IDs aren't stable; the point may be a building,
  an entrance, a parcel or a road.
- Named as the POI fallback for walkability if OSM shops and cafés are thin (`roadmap/05`,
  `roadmap/03`), and for City Finder's categories. The addresses theme is the quickest way to see
  whether a country has open address points at all. **Never downloaded.**

### Foursquare Open Source Places

- Named with Overture as a POI fallback (`roadmap/03`, design spec §12). Foursquare's places
  reach Overture's places theme under Apache 2.0, so Overture is the easier way to get them.
  The standalone dataset's licence is unverified.

### EPA National Walkability Index

- Block groups, 2021; suggested as a sanity check for our US walkability. Not tried. Still
  published as a ZIP and web services at `epa.gov/smartgrowth/smart-location-mapping` (page
  updated 2026-09-08). EPA data is public domain unless stated otherwise (EPA Data License); no
  attribution required (checked 2026-12-03).

### US crime

From the second research pass (2026-11-30, `roadmap/05-new-regions.md`). **No open crime data
below agency level covers South Carolina.**

| Option | Coverage | Verdict |
|---|---|---|
| FBI/SLED agency figures joined to Census places, sheriffs taking the county remainder | statewide; about 71% of SC's 288 agencies reported a full 2024 | the only statewide option; city or county level, not neighbourhood |
| Charleston PD incidents (`services2.arcgis.com/tQaXW7Zb1Vphzvgd/arcgis/rest/services/PDI_Reported_Incidents/FeatureServer/0`) | City of Charleston, 2021 to Nov 2026, 25,520 rows, weekly | probably usable: the city's open-data policy (2021) says data "can be viewed, downloaded, and transformed into anything the public wishes", but names no licence; the item itself carries only a no-warranty disclaimer (checked 2026-12-03). 60% drug and weapon offences, no general theft or vandalism: use violent and property rows only |
| North Charleston, Mount Pleasant, West Columbia, Greenville feeds | one city each | stale (last data 2020 to Feb 2025); no licence stated |
| Columbia PD | city | arrests only, to 2024; arrests aren't crimes |
| Horry County PD | unincorporated Horry | a rolling 24–48 hour window |
| LexisNexis Community Crime Map, CrimeMapping.com | several | copying prohibited: do not use |
| CrimeRisk, NeighborhoodScout, Crimeometer | national | commercial |

NIBRS has no coordinates. Andrew wants crime added later "for as many states, or cities where a
state has nothing, as possible" (agency figures, city point feeds, records requests).

### GB crime (police.uk)

- GB's crime criterion comes from the deprivation indices' crime domains (England, Scotland) and
  Wales's community-safety domain, so police.uk street-level data has never been needed or tried.
  It's the obvious source if a separate GB crime layer is ever wanted. Checked 2026-12-03
  (`data.police.uk/about/`): OGL v3; each crime is snapped to the nearest "map point" whose
  catchment has at least eight postal addresses (or none); geocoding accuracy 60–97% by force;
  covers the 43 forces of England and Wales, British Transport Police and Northern Ireland, **not
  Scotland**.

### US schools

- SC School Report Cards: per-school files, no terms of use found. NCES school locations: open,
  but attendance boundaries date from 2015–16. Stanford SEDA: forbids republishing. None used.
  "Distance to a well-rated school" could come later if report-card terms are clarified.

### Other US indices

- Census Community Resilience Estimates (tract, open; about disaster resilience). Opportunity
  Atlas (tract, 2018, no licence text). Child Opportunity Index (licence unverified). EPA EJScreen
  (removed by EPA in 2025; mirrors only). Distressed Communities Index (ZIP only, proprietary).
  None tried.

### Transit feeds

In use since 2026-12-06 (`pipeline/hah/transit.py`; how: `ADDING-A-REGION.md` §6). Every feed is
read for one Tuesday morning (connections arriving by 09:00, leaving after 07:00); feeds are
cached under `transit/<region>/` in the data cache. Andrew's decision (2026-12-06): the address
rule applies to timetables (any publicly reachable feed, terms recorded, credited; no logins or
getting round blocks).

| Region | Feed | Licence and terms | Numbers (2026-12-15 timetables) |
|---|---|---|---|
| nl | **OVapi** `https://gtfs.ovapi.nl/nl/gtfs-nl.zip` (295 MB, daily; every Dutch operator: NS and international trains, buses, trams, metros, ferries) | `licenses.txt`: CC0 1.0 except shapes (ODbL) and the two fare tables (CC BY-NC-ND), which we don't read. README: "You are free to use this data, but there is no service level agreement… nor are you allowed to say you represent or impersonate any of the transit agencies." Send an identifying User-Agent | 272,728 connections: bus 240,553, rail 6,504, metro 4,583, tram 20,765, ferry 323. Calendar to 2027-12-11 |
| gb | **BODS** `https://data.bus-data.dft.gov.uk/timetable/download/gtfs-file/all/` (2.2 GB, rebuilt daily; downloads without signing in) | OGL v3 | 1,694,255 connections. **Covers all of GB, not just England** (checked 2026-12-06): Scotland (127 operators, CalMac's ferries, Glasgow Subway, Edinburgh Trams) and Wales come through Traveline; London Underground, DLR, Tramlink, Thames Clippers and the cable car are in it. Not in it: the Overground and the Elizabeth line (National Rail) |
| gb | **planarnetwork/gb-transit** `gtfs-national-rail-only.zip` (26 MB, nightly from GitHub releases) | built from the Rail Delivery Group's DTD timetable ("Rail Settlement Plan data licence"); the site says only "Timetable data is supplied under licence". Andrew accepted it (2026-12-06). The "national rail only" variant leaves out the Tube and buses BODS has | 31,349 connections (rail, with the Overground and Elizabeth line). Calendar 2026-12-06 to 2027-03-06 |
| gb (later) | Rail Data Marketplace **NWR Schedule** (Network Rail CIF) via UK2GTFS | OGL v3 ("may be made freely available or otherwise distributed"). Needs a free account: Andrew registered 2026-12-06 (approval up to 3 working days) | to replace planar's feed. RDG's "Timetable – Full Refresh" (research only) and Darwin Timetable Files (internal use) are not publishable |
| us-* | **Mobility Database** catalogue `https://files.mobilitydatabase.org/feeds_v2.csv`; each feed from its mirror `files.mobilitydatabase.org/mdb-N/latest.zip` (no key, even for feeds whose own URL needs one) | per feed; most agencies state none. BART: "non-exclusive, limited and revocable rights to use, reproduce, and redistribute BART Data". 511 SF Bay feeds: the 511 terms. Amtrak (`mdb-11`): no licence; released after a FOIA request | `us_feeds` takes every active feed whose box touches the state's: SC 21 feeds, 26k connections; NC 59, 78k; TX 43, 201k; NY 169, 684k (subway 54k, rail 5k incl. Metro-North, LIRR, NJ Transit); CA 159, 314k. A feed with no stops or a broken file is skipped and logged (3 of ~450) |
| us-* | **Flix** `https://gtfs.gis.flix.tech/gtfs_generic_us.zip` (FlixBus and Greyhound, 45 MB, daily) | ODbL 1.0 as Transitland and others catalogue it; Flix states none. Its agency time zone is UTC (the step converts); routes are filed as buses (marked coaches) | only 5–55 connections a state in the morning window, so "Intercity bus" isn't offered on its own; they count in "any public transit" |
| gb (alternative) | FlixBus GB `gtfs.gis.flix.tech/gtfs_generic_gb.zip` | ODbL as catalogued | not used: BODS has coaches (2,935 connections) |

Where else to look: Transitland and the Mobility Database for any country's feeds; Cal-ITP's
California aggregate is "for analysis purposes only" (not used); 511NY and 511 SF Bay need keys
(the Mobility Database mirror doesn't). South Carolina's feeds are thin (six small systems plus
Charlotte's over the border): compare with TravelTime before relying on them.

### TravelTime API

- **What:** TravelTime's travel-time API (`api.traveltimeapp.com/v4`): isochrones, matrices, every
  mode including public transport in GB, the Netherlands and the US. Key in the repo's `.envrc`
  (`TRAVELTIME_APP_ID`, `TRAVELTIME_API_KEY`), working on 2026-12-06.
- **Terms:** **Andrew has an agreement with TravelTime to use the API on homearea.info within the
  free tier's limits** (it was the 2019 site's only travel-time source). The generic Basic-plan
  terms ("not to be made available to Customer's End Users", §12.5) don't apply to us. **Limits:
  100 hits a month** (and 120 a minute). On 2026-12-06 a reference capture (120 Dutch areas, then
  about 40 GB ones, retrying on 429s that were the monthly cap) went past it and TravelTime emailed
  Andrew. Ask him before any call, say how many hits, and never retry a 429.
- **Every call goes through the listings service's guard** (Andrew, 2026-12-07; `listings/README.md`,
  "Metered APIs"): our caps of 10 searches a day and 90 a month, every raw answer recorded and reused
  for the same request, a ledger, no retries. The capture script calls the guard, not TravelTime.
  The 120 Dutch areas are in the guard's record: those exact requests are free.
- **Used for:** the public transport reference (`pipeline/scripts/capture_traveltime_transit.py`,
  kept privately in `<cache>/transit/refs/`; results in `ACCURACY.md`), and the fallback for any
  region or mode where our own timetables are thin or worse (through a proxy on hf2 that keeps the
  key and caches; not built yet).
- Known difference from ours: TravelTime caps all walking in a public transport journey at 15
  minutes (walking alone included); we allow 15 minutes at each end.

### Public transport travel times (datasets and APIs)

Researched 2026-12-06 (Andrew's order: a dataset, then a free API, then our own timetables, then a
commercial API). None is needed while our own timetables pass the accuracy gate.

| Option | Covers | What it is | Verdict |
|---|---|---|---|
| UBDC "TTM 2023" (University of Glasgow, Zenodo 14778674) | GB | public transport times between every LSOA/data zone (~42,000) within 150 min; 25th/50th/75th percentiles, departing 07:00–10:00 on 7 March 2023; r5r over BODS and rail, ≤ 3 rides; 1.16 GB; OGL 3.0 (find.data.gov.scot listing) | the only open any-to-any dataset found; zones too coarse in the country, timetables from 2023, departure not arrival. Not used |
| DfT Journey Time Statistics | England | LSOA to the nearest key services; last data 2019; discontinued ("not a sufficient business case", 2025) | not any-to-any |
| UMN Access Across America, EPA Smart Location Database, PBL bereikbaarheid | US, NL | jobs or services reachable (indicators), not times between places; UMN is CC BY-NC | possible neighbourhood criteria, not travel times |
| Transitous (MOTIS 2) `api.transitous.org` | GB, NL, NC, TX, NY, CA; **SC only Amtrak** | free volunteer-run journey planner with `one-to-all` and `arriveBy`; "Go ahead if … Your project is open-source / not commercial / light on our resources"; > 720 requests a day: coordinate with them; no scraping ("download our entire source dataset"); credit `transitous.org/sources/` | a good live fallback; needs the repo to carry an open-source licence (it has none) and a word with them |
| TfL Unified API | London | journey planner, free key, 500 calls a minute, OGL-based licence ("Powered by TfL Open Data") | A to B only |
| Google Routes `computeRouteMatrix` (TRANSIT) | all | 10,000 elements a month free, then $5 per 1,000; the key in `.envrc` (`GMAPS_API_KEY`) has expired | terms forbid storing results or using them with a non-Google map (§20.2, §3.2.3(a)): no |
| Mapbox Matrix API | all | `driving`, `walking`, `cycling`, `driving-traffic` only (`MAPBOX_ACCESS_TOKEN` works) | no public transport |
| HERE Public Transit | all | A to B, 5,000 a month free; no public transport isolines | weak fit |
| Navitia | France mostly | navitia.io now redirects to Hove; tokens through transport authorities | no |

### Broadband for City Finder

- Ofcom Connected Nations (GB) and Ookla open performance tiles (CC BY-NC-SA, so check it fits
  before using). Phase 06, not started.

### OpenFreeMap

- Named in the 2026-11-28 design spec as a config-switchable alternative to the Protomaps
  extract. Never tried; it would be a runtime third party unless self-hosted.

### Retired 2019 app sources

- Mapbox GL and Mapbox geocoding (a shim for the dead Google key), Google Geocoding, TravelTime
  API at query time, IoD2019 and SIMD16 shapefiles, Eurostat "City statistics" (Urban Audit,
  for the Target Cities page). All replaced; documented in `docs/legacy/LEGACY-APP.md` and
  `docs/legacy/dataset-info/`.

### OpenAddresses, state by state (the other US states, 2026-12-08)

- **What:** OpenAddresses' processed outputs for every source under `us/<st>/` (a state's own
  register where it has one, and its counties' and cities'), for the 44 states of the lower 48
  and DC that had no region yet. Downloaded with Andrew's account
  (`scripts/make_openaddresses_csv.py <st> <fips>`), merged into one CSV a state
  (`hah-data-cache/us/oa-<st>-addresses.csv`), each point tagged with its Census county, a number
  on a street at one spot kept once. About 131 million points in all; Florida's 79 sources give
  24.0 million, Vermont's two 360,000.
- **Licence:** per source, and mostly not stated in OpenAddresses' own records (1,479 of its
  1,943 US address layers record none). Every source, its publisher's page and the terms recorded
  are listed in [`OPENADDRESSES-US.md`](OPENADDRESSES-US.md), generated from OpenAddresses' source
  definitions. Andrew's rule (2026-12-05) applies: use every publicly reachable address source,
  record its terms, credit it. The app credits "<State>'s state, county and city registers, via
  OpenAddresses". The publishers' own pages were not read again for these 44 states: for a state
  that matters, go to the publisher for the current file, as North Carolina, Texas and New York did.
- **Why this route:** it is the same for every state, so a state is one command
  (`scripts/make_us_state.py`). OpenAddresses' copies were processed in October 2026 for nearly
  all of these states (New Jersey's and Virginia's statewide files are from 2024, Maryland's from
  January 2026).
- **Gotchas found:**
  - Delaware's statewide file has no house numbers at OpenAddresses (every row skipped); its three
    counties' own files fill the state.
  - Vermont's file has thousands of parcels numbered "0": a number of only zeros is no longer
    read as an address (`address_points.parse_rows`, and the corpus).
  - New Hampshire's and Montana's files carry no town and no ZIP code. The index places such a
    street by its nearest town and the Census's ZIP code; the corpus can only ask for a number
    and a street there (the "street-only" shape).
  - Coverage is uneven inside a state: Illinois has sources for 74 of its 102 counties, and in
    Pennsylvania only 38 of 67 counties' points carry a town and ZIP code (Philadelphia's don't).
    Where there are no points, OpenStreetMap's addresses and the Census ranges answer, as before.
  - Wisconsin's sources (and Pittsburgh's, Detroit's) write the town with its kind first, "CITY OF
    MADISON", "Village of Shorewood Hills": over half of Wisconsin's points. The town is now read as
    what follows (`address_points.nena_city`).
  - Some sources put a unit in the street ("W Dickson St 201"): left as it is; such a street is a
    row of its own beside the real one.
  - Several sources overlap with slightly different points for the same address (Florida: 24
    million points for about 10 million addresses): the index keeps one number per street.
- **Held out:** two counties a state (two ZIP codes in a state with fewer than six usable
  counties: Delaware, Rhode Island, DC, Nevada, Nebraska, Wyoming), chosen by rule in
  `make_us_state.py`: about 1.5% and 0.3% of the state's points, never one of the three biggest.
- **Status:** in use, for each state as it is published (`docs/DATA.md`, "The other US states").

### Geofabrik state extracts: a state's own boundary can be incomplete (2026-12-08)

Georgia's and Wyoming's extracts (2026-12-07) do not hold their own state boundary whole: some
ways along the state line are only in a neighbour's extract. A region built from Florida, Georgia
and Alabama then cannot say that Valdosta is in Georgia, and "Valdosta, GA" finds nothing.
`us_state.state_boundaries` now makes one small file (3 MB) of every state's boundary from all
the US extracts in the cache and merges it into each state's build. Keep all 49 extracts in the
cache, all of the same day, when building US states.

### Census downloads refuse several builds at once (2026-12-08)

`www2.census.gov` answered some TIGER address-range downloads with a "Request Rejected" page (HTTP
200) while four state builds ran at once; the page was cached as a `.zip` and the build failed on
it. `sources.fetch` now refuses a `.zip` that isn't one, waits and asks again (five tries). For one
county's file (Haralson, Georgia, `tl_2025_13143_addrfeat.zip`) the cache in front of the server
went on serving the rejection page for an hour; asked with a query it hadn't seen (`?again=1`) the
file came at once, so that is how `fetch` asks again.

### OpenAddresses California sources (us-ca)

- **What:** every California address source OpenAddresses gathers: 112 with output (58 counties,
  54 cities; `us/ca/city_of_long_beach` had none), 590 MB of `source.geojson.gz`, 18.9M points with
  overlaps (a city's file repeats its county's). Each is the county's or city's own address points,
  or for some rural counties parcel situs addresses.
- **Access:** the list is public (`batch.openaddresses.io/api/data?source=us/ca&layer=addresses`);
  **downloads need an account** (403 without). Andrew signed up (and donated) on 2026-12-05; the
  API key is `OPENADDRESSES_API_KEY` in the git-ignored `.env` at the repo root, sent as
  `Authorization: Bearer`. The download redirects to `v2.openaddresses.io/batch-prod/job/<id>/source.geojson.gz`.
- **Made into one file:** `pipeline/scripts/make_openaddresses_csv.py ca 06` downloads each source
  once into `cache/us/oa-ca/`, drops a number on a street at one spot seen before (counties first:
  3.9M repeats), tags each point with its Census county (`cb_2024_us_county_500k`), and writes
  `cache/us/oa-ca-addresses.csv` with NENA's column names: **15,043,227 points** (Los Angeles 3.71M,
  Orange 1.53M, San Diego 0.95M; 1,218 outside every county; 10% with no city, 8% no ZIP). Read
  with `schema="nena-csv"` (never downloaded: a missing file stops the build with the command).
- **Terms:** each source's own (the table below for the big ones; most counties' sites state
  none). **Andrew's rule (2026-12-05): use every source we can reasonably reach, whatever its
  licence** ("this is a public good, non commercial project"). Credit: the region's
  `address_points_credit` names the counties and cities, SanGIS and LA County, via OpenAddresses.
- **Held out:** Solano (168,527 points) and Shasta (81,557), by the county tag, so the City of
  Redding's own file is held out with its county's.
- **Status:** in use from California's first build (2026-12-05), and the answer key.

### California address points (researched 2026-12-05, for us-ca)

California has **no statewide address-point file**: Cal OES's statewide NG911 dataset isn't
public, and gis.data.ca.gov has no address layer. What exists (rows and terms checked 2026-12-05
by probes of each publisher's own service; no dataset downloaded):

| Source | Rows | Terms | Verdict |
|---|---|---|---|
| US DOT National Address Database (NAD), `services.arcgis.com/xOi1kZaI0eWDREZv/.../Address_Points_from_National_Address_Database_view` | 99.2M nationally; in California only Costa Mesa, Merced, Sacramento, San Bernardino, Santa Barbara County Fire, Santa Cruz, Shasta, Solano, Stockton, Ventura (0 points in LA, SF, San Diego, San Jose, Oakland, Irvine) | "a work of the federal government … available for re-use without limitation or restriction"; not to be used as a mailing list | usable; covers none of the big seven counties. Fields near NENA (`Add_Number`, `St_Name`), city `Post_City`, ZIP `Zip_Code`. The bulk download answers 403 to scripts; the service pages |
| Los Angeles County CAMS, `arcgis.gis.lacounty.gov/.../LACounty_Dynamic/CAMS/MapServer/1` | 2,693,378 | LA County Open Data Terms of Use §3: may "copy, publish, distribute … adapt … and exploit the Data for commercial and/or personal use", no suggestion of endorsement | usable (a paged service). The City of LA's own file (data.lacity.org `4ca8-mxuh`) is CC0 |
| San Francisco EAS "Addresses with Units", data.sf.gov `ramy-di5m` | 388,548 (with units) | Open Data Commons PDDL | usable (Socrata CSV export) |
| Sacramento County, `services1.arcgis.com/5NARefyPVtAeuJPU/.../Address/FeatureServer/0` | 711,421 | CC public domain dedication on the item (OpenAddresses says CC BY 4.0: conflicting) | usable; also in NAD |
| San Diego (SANDAG/SanGIS) `Address_Points_NG911`; shapefile `geo.sandag.org/.../Address_Points_shapefile.zip` (76.8 MB) | 1,198,922 | SanGIS EULA: "discourages, but does not prohibit, the re-distribution"; no redistributing modified data as a SanGIS product; credit SanGIS | **needs Andrew's decision** (asked 2026-12-05) |
| Orange County, `ocgis.com/arcpub/.../Address_Point_Final_Planning_Addressing/FeatureServer/0` | 1,165,670 | none stated; the county licenses its OC Landbase (situs addresses) under a confidentiality agreement; OpenAddresses' "CC0" label unsupported | not used unless OC Public Works says otherwise |
| Santa Clara County, `maps.santaclaracounty.gov/.../SCCGISHUB/MapServer/8` | 504,386 | none stated ("AS IS" only); data.sccgov.org gone | not used until a licence is found |
| Alameda County, `services5.arcgis.com/ROBnTHSNjoZ2Wm1P/.../Address_Points/FeatureServer/0` | 637,196 | none on the item; the terms page OpenAddresses cites is a 404 | not used until a licence is found |

OpenAddresses lists all 58 counties and 55 cities, but many rural counties' files are parcel
situs addresses, and each has its own terms. Its processed outputs answer 403 to scripts.
Proposed route then: NAD plus LA County and SF (and San Diego if Andrew agreed). **Superseded the
same day:** Andrew decided to include every reachable source whatever its terms, and his
OpenAddresses account gave every county at once (the entry above). NAD wasn't needed.

### European candidates

Listed in `roadmap/05-new-regions.md` without research: Ireland (Pobal HP Deprivation Index),
Netherlands (CBS wijken en buurten, Leefbaarometer), France (INSEE Filosofi income per IRIS and
200 m grid), Belgium and Denmark (statistics offices' small-area data). Portals per country
(Daft.ie, Funda, SeLoger/Leboncoin) and whether they take polygons in URLs. Northern Ireland:
NIMDM 2017, 890 super output areas (design spec non-goal); NISRA content is OGL (checked
2026-12-03) except Land & Property Services / OSNI mapping, which needs an LPS licence; 2017 is
still the current measure. The playbook below has a longer list
to verify.

## Countries added on 2026-12-08

One session researched, built and published several countries in a night, each as one `Country`
(`pipeline/hah/regions/country.py`; `ADDING-A-REGION.md`, "Adding a country the short way"). Each
country's sources are here, in the order they were added; the full research notes (every URL
tried, what refused) are summarised, not repeated. What decided the neighbourhood measure in
each case is in the entry.

### New Zealand (`nz`)


**Index of Multiple Deprivation 2023 (IMD23): adopted.** University of Auckland, Health
Geography and Deprivation group (`https://hgd.auckland.ac.nz/data/`). One file,
`https://hgd.auckland.ac.nz/files/2025/12/IMD2023.gdb_.zip` (10.9 MB, file geodatabase, layer
`IMD2023`, EPSG:2193): 2,311 SA2 2023 polygons with ranks and deciles overall and for
Employment, Income, Crime, Housing, Health, Education and Access; 2,286 have an index. Decile 10
is the most deprived (flipped). Licence as read in the workbook's conditions of supply:
"licensed by The University of Auckland for re-use under the Creative Commons Attribution 4.0
New Zealand licence"; made in Stats NZ's IDI ("not official statistics"). 2,285 zones written
(the Chatham Islands are outside the box). No domain measures a protected characteristic; the
Income domain counts income-tested benefits and family tax credits (income: kept).

**NZDep2023: rejected.** University of Otago, SA1 (32,523 areas of about 150 people), CC BY 4.0.
One of its nine ingredients is people in sole-parent families (family status) and only the
combined decile and score are published, so it can't be removed. Also: otago.ac.nz answers
scripts with a Cloudflare challenge (a keyless copy is on EHINZ's ArcGIS service).

**SA2 boundaries: Stats NZ**, CC BY 4.0, used as they come inside the IMD23 file. Stats NZ's
own keyless ArcGIS service (`services2.arcgis.com/vKb0s8tBIA3bdocZ/…/Statistical_Area_2_2023`)
was not needed; `datafinder.stats.govt.nz` needs a login (401).

**Addresses: OpenStreetMap only, for now.** LINZ NZ Addresses (2,440,245 points, CC BY 4.0)
were imported into OSM, which has about 96% of them (2,333,274 with a house number).
`data.linz.govt.nz` needs a key (401); LINZ's own ArcGIS copy is keyless
(`https://services.arcgis.com/xdsHIIxuCWByZiCB/arcgis/rest/services/LINZ_NZ_Addresses/FeatureServer/0`,
2,000 a page). Not read yet: it needs a paged reader (see below). No postcode field.

**Postcodes: GeoNames** `NZ.zip`, CC BY 4.0: 1,737 four-digit codes, one point each. NZ Post's
file isn't open. Could be refined from OSM's `addr:postcode` (444,729 objects).

**Timetables: twelve feeds, no national one.** Read from publishers: Auckland Transport
(`gtfs.at.govt.nz/gtfs.zip`, CC BY 4.0), Metlink (`static.opendata.metlink.org.nz/v1/gtfs/full.zip`,
own terms), Otago (`orc.govt.nz/transit/google_transit.zip`, CC BY 4.0), Waikato BUSIT
(`wrcscheduledata.blob.core.windows.net/wrcgtfs/busit-nz-public.zip`), Bay of Plenty
(`au-gtfs.remix.com/boprc-nz-public.zip`, CC BY 4.0), Hawke's Bay, Nelson and Taranaki
(`data.trilliumtransit.com/gtfs/{hbrc,nsn,trc}-nz/…`), Northland (`au-gtfs.remix.com/nrc-nz-public.zip`).
From the Mobility Database's mirror: Christchurch (`mdb-1313`; the publisher's URL needs a
key), Horizons (`tld-7912`; publisher's URL 404, mirror last refreshed 2026-07-08, service
dates to 2026-12-31: going stale) and Mahu City Express (`mdb-3425`). Built 2026-12-08 for
2026-12-15: 129,987 connections (bus 128,033, rail 1,791, tram 72, ferry 91). Missing, no feed
found: InterCity coaches, KiwiRail long-distance trains, the Cook Strait ferries, Invercargill,
Gisborne, Timaru, Marlborough, West Coast. No FlixBus.

**homes.co.nz (homes on our own map): adopted.**
- **What:** homes.co.nz's JSON gateway (Trade Me's site), the listings service's only source for `nz` (`adapters/homesnz.py`). Built in listings 0.8.0, not deployed.
- **Requests:** `POST https://gateway.homes.co.nz/map/cards`: `polylines` (encoded, latitude first), `limit`, `page`, channel flags, price and bedroom filters. No key or cookie.
- **Gives:** own coordinates, price as words (rents per week), beds, baths, floor area, address, agency, photo on S3 (`homes-listing-images`), page link. No property type.
- **Probed 2026-12-08 (Mac, 8 requests, all 200):** Ponsonby 35 to rent, 82 for sale; central Wellington 172 and 116; filters honoured.
- **Limits:** 300 lookups a day, up to 2 pages of 350, cached 12 h. A 403, 429 or non-JSON answer pauses it; getting round a refusal is not approved.
- **Terms:** not read; used under the rung 2 standing decision. Photos load from its host; credited "Listings via homes.co.nz".

### Ireland (`ie`)

The Republic, in a box that is the whole island (`[-10.7, 51.3, -5.3, 55.5]`), because people
commute across the border: roads, places, walkability and the map cover Northern Ireland too,
the neighbourhood measure covers the Republic only (`pipeline/hah/regions/ie.py`).

**CSO Census 2022 Small Area Population Statistics (SAPS): adopted, for an index of our own.**
Central Statistics Office
(`https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/`). One file,
`https://www.cso.ie/en/media/csoie/census/census2022/SAPS_2022_Small_Area_UR_171024.csv`
(39.6 MB, 795 columns of counts, 18,919 Small Areas and a national row). Licence: CC BY 4.0 as
data.gov.ie lists the CSO's datasets; the CSO's own copyright page returned 404 on the day, so
its wording is unread. homearea.info's "Economic hardship" index (`zones/ie.py`) is five rates,
standardised and weighted equally: unemployment (theme 8), adults whose education stopped at
lower secondary or before and adults without a degree (theme 10), semi-skilled and unskilled
social class (theme 9), households renting from a local authority (theme 6). A rate needs 20 in
its denominator and an area three of the five; areas are ranked into tenths among Ireland's
Small Areas. 18,899 of the 18,919 get a figure (the rest are halls of residence and
institutions: seven are UCD's Belfield campus). `education` (the two education rates) and
`employment` (unemployment alone) are indicators of their own. Not read: the themes on age,
marital status, families, migration, ethnicity, religion, the Irish language, disability, carers
and health. Tried and dropped: households without a car (rank correlation with Pobal's score
0.35: in Ireland it says "city centre" as much as hardship), without internet (follows the
residents' age) and persons per room (follows household size; 0.07). SAPS has no income, and
recorded crime is by Garda station, so there is no income or crime indicator.

**Pobal HP Deprivation Index 2022: not published; fetched once to validate ours.** The index
people know (Pobal; Trutz Haase and Jonathan Pratschke). Small Area scores are on Pobal's public
ArcGIS layer
(`https://services8.arcgis.com/AF8wcIoCeDo33LsM/arcgis/rest/services/PobalHPDeprivationIndexSmallArea2022/FeatureServer/84`,
18,919 rows, no token) with no licence statement on the layer or its item; the files Pobal marks
CC BY 4.0 (`https://datadownload-pobal.hub.arcgis.com`, and the data.gov.ie record) stop at
Electoral Division, which is too coarse. One combined score only, and the age dependency ratio
(age) and the lone-parent ratio (family status) are among its ingredients, which can't be taken
out of a combined figure. So we publish our own index, never called the "Pobal HP index".
**Spearman rank correlation of ours with Pobal's score over the 18,899 scored Small Areas:
0.916** (education alone 0.893, unemployment alone 0.736; with "no car" as a sixth measure it
fell to 0.873). Pobal's scores are not in the cache, the build or the module.

**Small Area boundaries 2022: Tailte Éireann, adopted.** "CSO Small Areas - National Statistical
Boundaries - 2022 - Generalised 20m", ArcGIS item `9472cff586d74f2ba3c240d4344c5720`:
`https://data-osi.opendata.arcgis.com/api/download/v1/items/9472cff586d74f2ba3c240d4344c5720/geojson?layers=0`
(GeoJSON, 38.6 MB, EPSG:2157; the `shapefile` form of the URL answers 400). Licence, from the
item's own text: "Tailte Éireann content published as open data is licenced under a Creative
Commons Attribution 4.0 International (CC BY 4.0) licence". `SA_PUB2022` equals SAPS's `GEOGID`
for all 18,919; ids are text (2,082 have a suffix or are a joined pair, "017002003/01"). Small
Areas have no names, so each takes its Electoral Division's (`ED_ENGLISH`, "Arran Quay B").

**Addresses: OpenStreetMap only; no open register exists.** Eircode's address database (ECAD)
and GeoDirectory are sold, and OpenAddresses has no Irish source. Geofabrik's taginfo for the
island (data to 2026-11-30): 494,423 objects with `addr:housenumber`, against roughly 2.9
million dwellings on the island (the researcher's own figure, not fetched), so about 17% of
dwellings have a house number. Many rural addresses have neither number nor street (townland
addresses) and can only be found by the townland's name. The build's index holds 474,407
addresses.

**Postcodes: Eircode routing keys only, from GeoNames.** `https://download.geonames.org/export/zip/IE.zip`
(3.7 kB), CC BY 4.0: 139 routing keys (the first three characters of an Eircode: "D02", "F12",
and "D6W"), one point each. No open file has whole Eircodes (one per address); the app falls
back to a code's routing key, so "D02 X285" finds D02's point. OSM's `addr:postcode` (29,837
objects on the whole island, BT postcodes among them) is too thin to refine them.

**Timetables: the National Transport Authority's national feed, adopted.**
`https://www.transportforireland.ie/transitData/Data/GTFS_All.zip` (187 MB, rebuilt daily, no
key). Licence, from `https://www.transportforireland.ie/transitData/PT_Data.html`: "This data is
licensed under CC BY 4.0". 102 agencies and 831 routes: Dublin Bus, Bus Éireann, Go-Ahead
Ireland, Irish Rail with the DART, Luas, TFI Local Link, private coaches, and the cross-border
services to Belfast and Derry. Built for Tuesday 2026-12-15: 96,878 connections arriving
07:00 to 09:00 (bus 92,549, rail 1,320, tram 3,009), 12,112 stops, 4,301 trips. The feed files
Expressway, Citylink, Aircoach and the other coaches as ordinary buses, so there is no coach
mode. The rail figure was counted again straight from the feed (160 trains in the window, 880
all day): the build reads all of it. Not in it: Translink's services inside Northern Ireland
(the box covers the north, so Belfast to Lisburn by bus has no timetable here). FlixBus has no
Irish feed (`https://gtfs.gis.flix.tech/gtfs_generic_ie.zip` answers 403). The Arranmore
ferry's own feed (the only active Irish entry in the Mobility Database that isn't an NTA file)
is not read.

**OpenStreetMap: Geofabrik's whole-island extract.** `europe/ireland-and-northern-ireland`
(420 MB); Geofabrik has no separate file for either part. Admin levels as read from the extract
and set in the code: 2 is "Éire / Ireland" (the home area; also the United Kingdom), 4 is
"Northern Ireland / Tuaisceart Éireann", 6 is the 26 counties ("County Meath": what is shown
after a place name). Not kept: 5, the provinces (nobody writes them in an address, and Ulster
crosses the border), and 7, which mixes the Republic's city and county councils with Northern
Ireland's eleven districts. So a place in the north shows no county and has "Northern Ireland /
Tuaisceart Éireann" among its names; "Northern Ireland" is also one of the region's country
names. Road profile `ie` (km/h; the 60 km/h rural local limit of February 2025 is `ie:local`).

**Homes: none yet; the region shows the apology.** The ladder, as tried on 2026-12-08:
- **1 API:** none open to us. Daft's documented API (`https://api.daft.ie/doc/v3/`) gives keys
  to advertisers through an account manager, and filters by named areas and counties only.
- **2 Scraped:** not built. Daft.ie, Rent.ie and Property.ie (one owner) answered a plain request
  with 403 ("Security Check"), MyHome.ie with 403 ("Service unavailable"); we stopped at each
  first refusal. **What would unlock it:** Daft's own gateway (`gateway.daft.ie`, POST
  `/api/v2/ads/listings`, headers `brand: daft`, `platform: web`) takes a box (`geoFilter`
  `MAP_SEARCH`: top, left, right, bottom) or a point and radius, according to two public clients
  on GitHub (`AnthonyBloomer/daftlistings`, `lortonx/daft-adverts-mcp`). Not called by us. A box
  with our own point-in-polygon filter would do, through the listings service's transports with
  an Irish proxy, as for Funda. Getting round a block needs Andrew's explicit yes: not yet asked.
- **3 Area links:** none found. No URL form on Daft or MyHome is known to carry a drawn shape
  (Daft's API types have only its own stored shape ids); neither site could be loaded to check.
- **4 Apology:** what the region ships with, and with no links under it: Daft's known URLs take
  its own area slugs, not coordinates, and no radius or box link could be verified. Someone
  opening a Daft map search in a real browser and copying the address bar would settle rungs 3
  and 4. PropertyPal lists the Republic too (coverage not measured): see Northern Ireland.

### Northern Ireland (`nir`)

Northern Ireland with the country just over the border (box `[-8.3, 53.9, -5.3, 55.4]`:
Letterkenny, Donegal town, Monaghan, Cavan, Dundalk), so that Derry, Strabane, Enniskillen and
Newry see both sides (`pipeline/hah/regions/nir.py`). The measure stops at the border.

**Northern Ireland Multiple Deprivation Measure 2017 (NIMDM 2017): adopted, at Small Area
level.** NISRA, on OpenDataNI:
`https://admin.opendatani.gov.uk/dataset/e202fde9-7f0b-4d88-8711-e18a8817cff8/resource/b29fa439-a314-4573-889e-648d3a118691/download/nimdm2017-sa.csv`
(466 kB, 4,537 rows, about 400 people each). Licence: UK Open Government Licence, as the
OpenDataNI record states. Ranks only (1 is the most deprived of 4,537) for the overall measure
and seven domains: Income, Employment, Health Deprivation and Disability, Education, Skills and
Training, Access to Services, Living Environment, Crime and Disorder. Each rank becomes a tenth
here (`rank_to_decile`: ranks 1 to 453 are 1), with no turning round; no ties, no blanks, and
all 4,537 areas are written. The Super Output Area file (890 areas of about 2,100 people, 93
columns with every ingredient) was not used: Small Areas are five times finer. **Why the
disability-related ingredients are kept:** the Health domain counts people with a long-term
health problem or disability, Employment counts incapacity-type benefits, Education has special
educational needs in two of its eight measures and Living Environment one measure of disabled
people in homes without adaptations. England's index has the same ingredients and the Great
Britain region shows those domains, so they are shown here too: the two parts of the UK should
not differ, and only domain ranks are published per Small Area, so an ingredient could not be
removed anyway. The Income domain's cuts by age (children, over-65s) exist only in the Super
Output Area file and are not read. The measure is from 2017 (data mostly 2015-16) on 2011
areas; NISRA has announced no replacement.

**Small Area boundaries 2011: NISRA, adopted.**
`https://admin.opendatani.gov.uk/dataset/519e5019-6726-445d-8821-12d88f164c1e/resource/b64d8909-883e-42b1-bc79-50dc43f6769e/download/sa2011.json`
(GeoJSON, 142 MB, full resolution, 4,537 polygons; `SA2011` matched every row of the index).
OGL. **The coordinates are Irish Grid (EPSG:29902) and the file declares no CRS**: reproject
explicitly (`s_srs`). The host answers GET only (a HEAD gives 403), and NISRA's shapefile links
return 404. Small Areas have no names, so each shows its Super Output Area's from the index
file ("Malone 1"); several share one.

**Postcodes: BT postcodes from GeoNames, adopted.**
`https://download.geonames.org/export/zip/GB_full.csv.zip` (15 MB, 1,839,678 rows for the whole
UK), CC BY 4.0 as GeoNames states it: 48,990 BT postcodes in 80 districts, all with a point
inside the box. GeoNames doesn't say where its BT points come from.

**ONS Postcode Directory, BT rows: noted, not used.** It has more (50,148 BT postcodes, 49,337
with coordinates) and better points, and the Small Area code of each. ONS's licences page
(`https://www.ons.gov.uk/methodology/geography/licences`): "If you also use the Northern Ireland
data (postcodes starting with 'BT'), you need a separate licence for commercial use direct from
Land and Property Services. We only issue a Northern Ireland End User Licence (for internal
business use only) with the data." No login is needed to download it; whether Andrew's "include
all" rule for addresses extends to it is his to decide. Code-Point Open, which Great Britain
uses, stops at Great Britain.

**Addresses: OpenStreetMap only; no open register exists.** Land & Property Services' Pointer is
licensed. OpenDataNI has only street names and place names (OSNI's gazetteers, OGL; seen in the
catalogue, not downloaded). The build's index holds 94,633 addresses.

**Timetables: none in the build yet (`feeds=None`).** Translink publishes TransXChange 2.4, not
GTFS, on OpenDataNI (OGL, no login), and nothing in the pipeline reads that yet. Three packages:
Metro and Glider (1.7 MB zipped, one 101 MB XML, valid 2026-11-12 to 2027-06-30), Ulsterbus and
Goldliner (4.4 MB, two XML files, 156 MB), NI Railways and Enterprise (111 kB, 5.6 MB of XML,
valid only to 2026-12-13, before the builds' service date: a newer file is needed). File names
carry dates and the resource URLs change with each upload, so find the current ones through
`https://admin.opendatani.gov.uk/api/3/action/package_search?q=translink`. Stops carry their
coordinates inline. **A TransXChange converter is the next job**; tools to try first:
planarnetwork's `transxchange2gtfs`, and `gtfsni` on PyPI (unofficial, untried). Translink is
not in the Mobility Database (only a Belfast bike share is).
**The Republic's national feed: tested, rejected for this region.** The NTA's `GTFS_All.zip`
(CC BY 4.0; see Ireland), clipped to the box for 2026-12-15, gave 1,442 connections (1,426 bus,
16 rail) at 781 stops, but 1,370 of them join two stops in the Republic's part of the box
(Donegal, Monaghan, Cavan and Louth's local buses); 41 join two stops in Northern Ireland and
31 cross the border, and only 38 stops are in Northern Ireland. It would have switched "Bus" on
with nothing behind it in Belfast, so the public transport modes are off until Translink's
timetables are read.

**OpenStreetMap: the same whole-island extract, clipped to the box** (Geofabrik's Great Britain
file leaves Northern Ireland out). Admin levels as set in the code: 4 is "Northern Ireland /
Tuaisceart Éireann" (the home area), 6 the Republic's counties over the border ("County
Donegal"), 7 Northern Ireland's eleven districts, which is what is shown after a place name
("Lisburn, Lisburn and Castlereagh District"). **The six counties people write ("Lisburn, County
Antrim") are mapped as `boundary=historic`** at level 6, which `AdminAreas` (`pipeline/hah/admin.py`)
doesn't read: it takes `boundary=administrative` only. Places in Monaghan and Louth, which have
no level 7 area in the extract, show nothing after the name. The box's north-east
corner holds the tip of Kintyre, which the extract doesn't cover: it is blank. Road profile
`gb` (mph; 30, 60, 70).

**Homes: none yet; the region shows the apology.** The ladder, as tried on 2026-12-08:
- **1 API:** none found. Daft's partner API has a `ni` country value, but its keys are for
  advertisers.
- **2 Scraped:** not built. PropertyPal is the one portal with real stock here; it and
  PropertyNews answered a plain request with a Cloudflare challenge (403), and we stopped.
  PropertyPal's `llms.txt` asks agents not to use its map endpoints or internal APIs, or to
  build a property database. Getting round a block needs Andrew's explicit yes: not yet asked.
- **3 Area links:** none usable. Rightmove and OnTheMarket take Great Britain's drawn-area links
  and answer 200, but list almost nothing: for Greater Belfast (about 600,000 people) 5 and 2
  homes for sale, 2 and 3 to rent. Zoopla's link answered 403 to a plain request and was not
  retried: untested in a browser.
- **4 Apology:** what the region ships with, and with no links under it. **What would unlock
  a link:** PropertyPal documents a place-name search in its `llms.txt`,
  `https://www.propertypal.com/search?pt=residential&st=sale|rent&q=<town>&min=&max=&minbeds=&maxbeds=`
  (never loaded here). It takes a place name, not coordinates, so `roughLink` would need a
  `{place}` value (the nearest town to the middle of the area). Two things to try by hand in a
  browser: whether Zoopla's polygon link shows Northern Ireland homes, and how PropertyPal's
  draw tool writes a shape into its URL.

### Norway (`no`)

The mainland and its coastal islands, as a ring of 47 corners (the country plus 25 km; box
`[3.92, 57.63, 31.97, 71.59]`), because Norway's rectangle holds half of Sweden and much of
Finland (`pipeline/hah/regions/no.py`). Svalbard and Jan Mayen are outside it.

**SSB table 06944, median household income after tax per delområde: adopted, as the one
indicator (`income`).** Statistisk sentralbyrå (Statistics Norway), through its keyless PxWebApi:
one POST to `https://data.ssb.no/api/v0/no/table/06944` (JSON-stat 2; all households, `InntSkatt`
and `AntallHushold`, the latest year; the answer is 234 kB). Licence, from
`https://www.ssb.no/diverse/lisens`: "Vi benytter lisensen Creative Commons Navngivelse 4.0
Internasjonal (CC BY 4.0)". The latest year is 2024: 1,545 delområder with a figure, in all 357
kommuner, 2,611,575 households, a median of 1,133 households per area (45 to 16,350; Oslo has
only 60 delområder). A figure in kroner, ranked here into tenths among Norway's delområder, 10
the highest (`zones/no.py`). **Why
income alone:** Norway publishes no small-area deprivation index, and this is the only national
socio-economic figure that is open below the kommune. Low income (tables 06947, 12944),
inequality (09114), overcrowding (14902, 14903) and education (09434) stop at the kommune and
the districts of Oslo, Bergen, Stavanger and Trondheim; the 2011 census tables per grunnkrets
are discontinued. So there is no overall indicator, and the levels are worded for income
("Avoid the lowest 30%" to "Highest 10%"). The figure is not adjusted for household size, so
areas where many people live alone (city centres, student areas) rank lower than they are, and
the help text says so. The table's split by household type (living alone, couples, single
parents) is family status: it is not read, as a filter or to standardise, and the reader raises
if an answer holds any type but all households.

**Levekårssoner (Helsedirektoratet and SSB): not used; look again in 2027 or 2028.** A new
sub-municipal geography for living-conditions statistics, still a pilot (SSB Klass classification
745: 1,137 zones in 66 kommuner on 2026-12-01). Oslo, Trondheim, Lillestrøm, Nordre Follo, Gjøvik
and about 290 smaller kommuner are not covered yet; the rollout runs by county through autumn
2027. Its statistics are on Helsedirektoratet's keyless API
(`https://statistikk-data.fhi.no/api/open/v1/nokkel/Table`): education level, persistent low
income, people not in work or education, debt and social assistance per zone (education, 2025:
1,134 of the 1,137 zones have a value). Several tables are split by immigration background,
which would be left out. No licence is stated on Helsedirektoratet's page. When it covers the
country it could replace the income figure with a proper index of several domains.

**SSB table 14737, the dwelling-value model per grunnkrets: rejected.** The coefficients of
SSB's model of dwelling values, per grunnkrets, dwelling type and age band (2024). Finer than a
delområde (areas of a few hundred people), but it is a modelled price, not income or hardship,
and many grunnkrets coefficients are 0 (price zones group grunnkretser). SSB's grid statistics
(250 m and 1 km) carry population, dwellings and buildings, not income or education.

**Boundaries: Kartverket's "Statistiske enheter grunnkretser", adopted.**
`https://nedlasting.geonorge.no/geonorge/Basisdata/Grunnkretser/GeoJSON/Basisdata_0000_Norge_4258_Grunnkretser_GeoJSON.zip`
(41.4 MB; a GeoJSON of 172 MB, UTF-8 with a byte-order mark, EPSG:4258). CC BY 4.0 per the
Geonorge metadata. 14,126 grunnkretser, joined into 1,547 delområder by the first six digits of
`grunnkretsnummer` (kommune 4, delområde 2); SSB's code is those six digits and `00`, and every
delområde with a figure found its boundary. Two have no figure (Oslo's 030104 Filipstad and
030157 Øyene). Each grunnkrets is repaired first (`ST_MakeValid`): four delområder (111101,
323202, 323203, 504901) came out with no outline from a plain union, because a grunnkrets in
each crosses itself. Names are SSB's labels, so many repeat across towns ("Sentrum").

**Addresses: Kartverket's "Matrikkelen - Adresse", the official register, adopted.**
`https://nedlasting.geonorge.no/geonorge/Basisdata/MatrikkelenAdresse/CSV/Basisdata_0000_Norge_4258_MatrikkelenAdresse_CSV.zip`
(151.9 MB zip, one semicolon-separated CSV of 813 MB, updated weekly). CC BY 4.0 ("Ingen
begrensninger på bruk" in the Geonorge metadata). 2,605,811 rows (2,571,521 with a street,
34,290 without), 76,933 distinct street names, 1,834 post towns, 3,375 postcodes; Svalbard's
rows are clipped out. Read with the `csv` schema (`Øst` is the longitude and `Nord` the latitude,
in degrees; house letters in `bokstav`, "Storgata 5B"). Post towns are in capitals in the file
("OSLO", "MO I RANA": all 1,834) and streets in their own case ("Henriks vei"), so only the towns
are title-cased (`title_city`); streets keep the register's case. **Held out of the index for
the search answer key:** Ålesund (kommune 1508; 22,133 addresses) and Lom (3434; 2,020), by
`kommunenummer`: 24,153 points held out, 2,546,438 indexed. The key is weak for Norway:
OpenStreetMap imports the same register, so the held-out addresses are in the index from OSM
anyway (see `ACCURACY.md`).

**Postcodes: from the address register.** Four digits before the post town ("0150 Oslo", the
leading zero kept), each put at the middle of its addresses: 3,368 in the build. Not used:
Kartverket's "Postnummerområder" polygons (CC BY 4.0, 3,450 polygons, 3,382 codes), Bring's
`postnummerregister-ansi.txt` (5,112 codes, PO boxes included, no coordinates, licence not
read) and GeoNames' `NO.zip` (place-level points: 1300, 1301 and 1302 Sandvika share one).

**Timetables: Entur's national feed, adopted.**
`https://storage.googleapis.com/marduk-production/outbound/gtfs/rb_norway-aggregated-gtfs-basic.zip`
(105.3 MB, rebuilt daily, no key). Licence, from
`https://developer.entur.org/stops-and-timetable-data`: "License: NLOD" (Norsk lisens for
offentlige data). 64 agencies (Ruter, Vy, SJ, Go-Ahead, Flytoget, Skyss, AtB, Kolumbus,
Hurtigruten, Norled, Fjord1 and others); routes: 3,627 bus, 251 ferry, 50 rail, 9 tram, 5 metro,
2 other. Built for Tuesday 2026-12-15: 314,325 connections arriving 07:00 to 09:00 (bus 302,449,
tram 5,334, metro 3,305, rail 2,024, ferry 1,213), 74,366 stops, 16,122 trips. The rail figure
was checked against the feed (1,606 rail trips run that day, 285 of them with a hop in the
window, 2,234 hops by a rough count): Norway's railway is small, so about 2,000 is right. The
feed files NOR-WAY Bussekspress (19 routes), Vy Buss (25) and FlixBus (7) as ordinary buses
(route type 3), so they ride as buses and there is no coach mode. Not read: Entur's extended
feed (`rb_norway-aggregated-gtfs.zip`, 569.4 MB, extended route types, which might separate the
coaches) and the Mobility Database's Norwegian entries (one Entur sub-feed, three Samtrafiken
feeds that need a key, two deprecated; the national file is not in the catalogue).

**OpenStreetMap: Geofabrik's Norway extract.** `europe/norway` (1,380 MB). Admin levels as set
in the code: 2 is "Norge" (the home area), 4 the fylke (county), which is shown after a place
name, 7 the kommune; Norway has no level 8. Road profile `no` (km/h: 50 in town, 80 outside,
110 on motorways; implied limits `no:urban`, `no:rural`, `no:motorway`, and `no:living_street`
at 15). Language `nb`: the number follows the street, and streets are recognised by their
ending in Bokmål and Nynorsk alike (`-veien` and `-vegen`, `-gate` and `-gata`, and the rest of
the `nb` list in `app/src/geocode.ts`); the report's count had the list matching 73,057 of the
register's 108,286 street names per kommune (67.5%); the endings it found missing (`-stubben`,
`-gutua`, `-toppen`, `-grenda` and others) are in the list now. Endings shared with farms and
places (`-lia`, `-åsen`, `-haugen`, `-dalen`) are left out. The
letters ø and æ are folded in search, so "Tromso" finds Tromsø. **The basemap is cut to
Norway's own outline and split into three files by zoom** (to z11, z12 alone, z13 alone: the
manifest's `basemap.more`), because the ring's basemap was 567 MB at z12 and the box's 1.4 GB:
244 MB, 246 MB and 438 MB.

**Homes: FINN.no links that carry the drawn area; none on our own map yet.** The ladder, as
tried on 2026-12-08:
- **1 API:** none found. FINN has partner and import APIs for agents and advertisers, not an
  open one to read (not researched further; `https://www.finn.no/api/search-qf`, named in old
  scrapers, returns 404).
- **2 Scraped:** not built (`listings=None`): a later job. FINN's search pages answered plain
  requests (a Safari User-Agent, 4 to 5 s apart, all 200, no challenge) with every listing in
  the page's data: id, address, coordinates, price, area, bedrooms, type, agent, photos on
  `images.finncdn.no`, 50 a page. The data is a React Router "turbo-stream", which an adapter
  must decode. Not tested: from hf2, paging, filters. Terms not read.
- **3 Area links: FINN.no, shipped** (`portals=["finn"]`; `finnUrl` in `engine/src/portals.ts`).
  `https://www.finn.no/realestate/homes/search.html?polylocation=<lon>+<lat>%2C<lon>+<lat>%2C…`
  for sale and `…/realestate/lettings/search.html?polylocation=…` to rent: longitude first, the
  ring closed by repeating the first point, four decimals. A square over Grünerløkka came back
  as "Egendefinert utsnitt" (custom area) with 75 homes for sale and 107 to rent, every
  coordinate inside it. **A 300-point ring round central Bergen, 5,159 characters, came back
  whole** (sale search; 214 results, 42 of the 43 on page 1 with coordinates inside the ring, the
  other 5 to 7 m outside it: rounding; the ring covers about half of its own box, so the shape
  is honoured, not its box). A 150-point ring (2,609 characters) gave 213. The app keeps the
  written ring to 1,500 characters (`POLYLINE_BUDGET.finn`). Not tested: rentals with a long
  ring, holes.
- **4 Rough links:** none set (`home_links=[]`), since the area link works. Verified and
  unused: `…/search.html?lat={lat}&lon={lon}&radius=<metres>` and
  `…/search.html?bbox={west},{south},{east},{north}`, for `homes` and `lettings`.
- **Others:** Hybel.no (rentals) takes a place slug in its path; no polygon found (one request).
  Not probed: Eiendom.no, Krogsveen, Husleie.no.

### Belgium (`be`)

The whole country in a box (`[2.4, 49.4, 6.5, 51.6]`: the country and about 8 km round it;
`pipeline/hah/regions/be.py`).

**Statbel fiscal income per statistical sector: adopted, as the one indicator (`income`).**
Statbel (`https://statbel.fgov.be/en/open-data/fiscal-statistics-income-statistical-sector`):
`TF_PSNL_INC_TAX_SECTOR.zip` (12.3 MB; one pipe-delimited table of 37.9 MB, income years 2005 to
2024; `CD_YEAR` is the income year, per Statbel's variable notes). Licence: CC BY 4.0, as
stated on Statbel's open-data pages. The measure is the median net taxable income per tax
declaration (`MS_MEDIAN_NET_TAXABLE_INC`), income year 2024: 20,453 rows, of which 18,196
sectors have a published median (Statbel prints `.` where there are too few declarations), and
every one of those joins the 2026 boundaries. They hold 99.68% of the 2026 population
(11,829,296 of 11,867,634). Ranked here into tenths among those sectors, 10 the highest
(`zones/be.py`). The 2024 file is already on the sector codes of the 2025 reform: against the
2024 boundaries only 10,664 match, so the boundaries must be 2025's or 2026's. **Why income
alone:** Belgium publishes no current index of deprivation (see BIMD below), and no open census
2021 table of unemployment or education per sector was found (the census pages give those per
municipality). So there is no overall indicator. The figure is per declaration, not per
household or adjusted for household size, so sectors of pensioners, students and single filers
read low: the help text says so. Nothing in it measures a protected characteristic. Statbel's
server answers the pipeline's User-Agent; curl's default gets a bot-check page (HTTP 200, HTML).

**Belgian Indices of Multiple Deprivation 2011 (BIMD 2011): rejected as the measure, used once
as a check.** Martina Otavova and others (UCLouvain, UHasselt, Sciensano); files on GitHub
(`bimd-project/bimd`, no licence file; the paper is CC BY 4.0). The only index of several
domains for Belgium: 18,764 sectors, deciles overall and for income, employment, education,
housing, health and crime, 1 the most deprived. Rejected because it is from 2011 and on the
sector codes from before the 2025 reform (it matches 18,754 of the 2024 polygons but only
10,295 of 2026's, and no machine-readable crosswalk was found); its employment domain counts
working-age people not working because of a disability, which can't be taken out of a
published score; and its crime domain is per municipality (589 distinct scores for 18,764
sectors), not a neighbourhood measure. No BIMD 2021 was found. **The check:** 9,588 of our
18,196 scored sectors still carry a code that is in BIMD's file; on those the Spearman rank
correlation between our income tenth and BIMD's overall decile is 0.67 (0.51 against BIMD's own
income domain, which counts low-income shares, not the median). The same direction, 13 years
apart; a matching code is not proof the area is unchanged. BIMD's figures are not in the build.

**Other Statbel tables per sector: noted, not used.** Cars per household
(`TF_CAR_HH_SECTOR_2024.zip`, link seen, not downloaded): households without a car is a classic
ingredient, but it follows city living (Ireland's test found the same). Not researched:
Brussels' "Monitoring des Quartiers" (145 quartiers), Flanders' `provincies.incijfers.be`,
Wallonia's WalStat.

**Boundaries: Statbel's statistical sectors 2026, adopted.**
`https://statbel.fgov.be/en/open-data/statistical-sectors-2026`:
`sh_statbel_statistical_sectors_3812_20260101.sqlite.zip` (38 MB; the zip holds a folder named
`….sqlite` with the 94 MB SpatiaLite file inside). CC BY 4.0. 20,781 polygons in EPSG:3812
(Belgian Lambert 2008; no WGS84 file is published, so they are reprojected), a median of 324
people each. 18,196 are written; the 2,585 left out have no figure or nobody living there. A
sector shows its name and its municipality ("Kuip, Gent"), because hundreds are called
"Centrum" or "Centre"; in Brussels both languages, French first ("Grand-Place / Grote Markt,
Bruxelles / Brussel"). Outside Brussels the file's name columns are identical in the three
languages. Reading the zip needs GDAL with SpatiaLite, and its brace form for the path
(`/vsizip/{archive}/inner`).

**Addresses: BeST Address (BOSA), adopted.** The federal merge of the three regions' registers
(Flanders' Adressenregister, Brussels' UrbIS, Wallonia's ICAR), `https://opendata.bosa.be`: one
zip of CSV per region, weekly (`…/download/best/openaddress-bevlg.zip` 153 MB, `-bebru.zip`
18 MB, `-bewal.zip` 59 MB). Licence as written on BOSA's page: "Creative Commons 4.0
Attribution", which settles the conflict between catalogues noted in the playbook below. (The
NGI GeoPackage listed on the same page is "non-commercial use only": not used.) The `csv`
schema reads one file, so `pipeline/scripts/make_best_csv.py` makes it
(`be/best-addresses.csv`, 305 MB, in 57 s): current addresses only, one row per house number
(box numbers dropped, the first row seen gives the point), the street in the municipality's
language, and in Brussels a row for each of French and Dutch, so "Rue de la Loi 16, Bruxelles"
and "Wetstraat 16, Brussel" are both found.

| Region | Rows in BOSA's file | Not current | No position or number | Boxes and repeats dropped | Rows written |
|---|---|---|---|---|---|
| Flanders | 4,228,009 | 338,844 | 35 | 1,124,265 | 2,764,865 |
| Brussels | 849,470 | 185,658 | 0 | 437,066 | 451,195 (226,746 addresses, most written twice) |
| Wallonia | 2,110,479 | 0 | 134,186 | 456,549 | 1,519,744 |

4,735,804 rows written (Dutch 2,989,314, French 1,711,881, German 34,609). **134,186 Walloon
rows have no position** (the file puts them at Lambert 0, 0) and are dropped: those addresses
are found only where OpenStreetMap has them. The town is the postal name where a postcode has
one ("Heverlee"), else the municipality; house numbers are kept as written ("40A"). Read with
the `csv` schema, not `openaddresses`, which title-cases every street ("Rue De La Loi"). **Held
out of the index for the search answer key:** Mechelen (NIS 12025, a Dutch-speaking city of
about 90,000) and Vielsalm (82032, French-speaking villages in the Ardennes): 37,365 points
held out, 4,698,439 indexed. BOSA's own caveat: quality is not yet sufficient for every use.

**Postcodes: from the address register.** Four digits before the town ("9000 Gent"), each put
at the middle of its addresses: 1,143 (9000 at 3.7186, 51.0517; 3000 at 4.7033, 50.8776; 1000 at
4.3588, 50.8456). No open file of postcode points from bpost was found. Not needed: GeoNames'
`BE.zip` (CC BY 4.0; 1,147 codes, one point per locality name).

**Timetables: GTFS.be's national feed, adopted.**
`https://data.gtfs.be/belgium/gtfs/be-gtfs.zip` (175 MB, rebuilt daily, no key; Mobility
Database `mdb-3685`). Agencies: NMBS/SNCB, De Lijn, LETEC (TEC), STIB, Eurostar, NS
International, GoVolta. Who runs GTFS.be is not stated on its site ("beta"); it republishes
the operators' data. **Licence as read** (`https://data.gtfs.be/LICENSE.txt`, 2026-12-08): a
text of its own. Commercial and non-commercial use; it permits "Providing passenger
information, journey planning, accessibility information and other derived services" and
forbids using the data to build or supply a database that competes with the publisher's "EPIAP
Database". No attribution clause; it is credited anyway. Built for Tuesday 2026-12-15: 303,553
connections arriving 07:00 to 09:00 (bus 268,071, tram 24,067, rail 6,192, metro 5,223), 52,344
stops, 14,701 trips. **Fallback if it goes:** the Belgian Mobility Company's four keyless
operator feeds (`https://api-management-opendata-production.azure-api.net/api/gtfs/feed/{nmbssncb,stibmivb,tec,delijn}/static/`,
all answered 200; licences not read). De Lijn's own URL needs a key. The Mobility Database's
other active Belgian rows are the same four operators and two French border networks, so its
catalogue is not read.

**FlixBus: no Belgian feed.** `https://gtfs.gis.flix.tech/gtfs_generic_be.zip` answers 403. The
Europe-wide `gtfs_generic_eu.zip` (34.5 MB) has 41 stops in Belgium's box and could be added as
a coach feed; it is not, so there is no coach mode.

**OpenStreetMap: Geofabrik's Belgium extract.** `europe/belgium` (701 MB). Admin levels as read
from the extract and set in the code: 2 is "België / Belgique / Belgien" (the home area: without
level 2 every Belgian place would rank as abroad), 4 the three regions, 6 the ten provinces,
which is what is shown after a place name, 8 the municipalities. **Brussels has no province**,
so a place there shows nothing after its name ("Ixelles"), while its names still hold the
municipality, the region and the country for matching. Road profile `be` (km/h: motorways 120,
built-up 50, residential streets 30). Belgium's general limit on open roads differs by region
(70 in Flanders and Brussels, 90 in Wallonia), and one profile can't hold that: the default is
80, and the regional implied limits are read where a road is tagged with one (`be-vlg:rural`
70, `be-wal:rural` 90, `be-bru:urban` 30, `be:zone30`, `be:living_street` 20,
`be:cyclestreet` 30). Language `be` (`LANGUAGES` in `app/src/geocode.ts`): one region with
Dutch street endings ("Bondgenotenlaan"), French leading street words ("Rue de la Loi") and
German endings ("Gospertstraße"), the number after the street in all three. Counted over
149,161 distinct streets in BeST: 68,499 of the 85,881 Dutch names (80%) end in a Dutch
ending, 52,300 of the 61,729 French names (85%) start with a French street word, and 513 of
the 1,551 German names end in a German ending; with Dutch alone none of the French ones would
be recognised as streets. OpenStreetMap writes Brussels' streets bilingually ("Rue de la Loi -
Wetstraat"), which groups with neither of BeST's rows, so a Brussels street is in the index
three times: either spelling is found.

**Homes: Immoweb links that carry the drawn area; none on our own map yet.** The ladder, as
tried on 2026-12-08:
- **1 API:** none found (not researched in depth).
- **2 Scraped:** not built (`listings=None`): a later job. Immoweb's search JSON answered a
  plain request with the polygon:
  `https://www.immoweb.be/en/search-results/house-and-apartment/for-sale?countries=BE&geoSearchAreas=<polyline>&page=1&orderBy=relevance`
  with `Accept: application/json` (200; `totalItems` 393, 60 a page; each result has its own
  latitude and longitude, address, price or rent, bedrooms, floor area, type, energy
  certificate, agency, photos on `media-resize.immowebstatic.be`). Seven requests in all that
  day from the Mac, a Safari User-Agent, spaced, all 200; not tried from hf2. Its `robots.txt`
  disallows `*countries=*` and `*orderBy*` for crawlers; terms not read.
- **3 Area links: Immoweb, shipped** (`portals=["immoweb"]`; `immowebUrl` in
  `engine/src/portals.ts`).
  `https://www.immoweb.be/en/search/house-and-apartment/for-rent?countries=BE&geoSearchAreas=<polyline>&page=1&orderBy=relevance`
  (and `/for-sale`): a Google encoded polyline, precision 5, latitude first, the ring closed. A
  box round central Leuven returned 154 rentals, the 60 on page 1 all inside it; the same ring
  longitude first returned none, and a nonsense string was ignored (9,960 results, all
  Belgium), so a bad polygon fails open. **A 401-point ring round Ghent's Korenmarkt, a link of
  2,311 characters, came back whole** (213 rentals, the 60 on page 1 all inside; a 151-point
  ring, 861 characters, gave the same 213). `minPrice`, `maxPrice` and `minBedroomCount` are
  verified: with 900, 1,300 and 2 a 41-point ring gave 110 rentals, page 1's rents €900 to
  €1,300 and bedrooms 2 to 3 (unfiltered, the same city ran €471 to €4,600 and 0 to 4). The
  app keeps the encoded area to 2,200 characters (`POLYLINE_BUDGET.immoweb`). Not tested: `for-sale` with a long ring, anything longer, the filters one at a time, holes.
- **4 Rough links:** none set (`home_links=[]`), since the area link works.
- **Others:** Zimmo answered the first request with a Cloudflare challenge (403), and we
  stopped; Logic-Immo.be redirects to it. Immoscoop has a draw-on-map tool that writes a
  `geoShape` polyline, but two direct tests returned no results: its URL shape is unverified.
  Immovlan and Realo have box or bounds fields in their pages; the parameters are unverified.

---

## Playbook: sources for a new geography

**Licences (Andrew, 2026-12-05):** "everything we can reasonably access data for [should] be
included regardless of license, I'm happy to be flexible with interpretations of licenses since
this is a public good, non commercial project". So: use any source reachable from a public
endpoint, or with the accounts Andrew has given (OpenAddresses), without asking about its terms;
still record the terms here honestly and credit as they ask. Don't get round logins, paywalls,
blocks or agreements signed for access.

### What the app needs, and what has worked

| Need | Worked so far | Look first | Tier |
|---|---|---|---|
| Roads (walk, cycle, drive) | OSM via Geofabrik | Geofabrik extract(s) covering the region plus a commuting buffer | global |
| Basemap | Protomaps planet build, extracted per region | the same; pick a max zoom under 500 MB | global |
| Walkability destinations | OSM POIs | OSM; Overture Places if thin | global (quality varies) |
| Gazetteer, named things, admin areas | OSM (`place=*`, names, `admin_level`) | OSM; check which `admin_level`s the country uses | global |
| Streets | OSM named highways (every one, numbered or not) | OSM | global |
| Addresses | OSM (GB: good; SC: a third), plus Census ranges in the US | the national or state address register, 911 points, OpenAddresses, Overture addresses | usually national |
| Postcodes / ZIPs | Code-Point Open (GB), Census ZCTA gazetteer (US) | the national postal or mapping agency's open centroid file; GeoNames postal codes as a last resort | usually national |
| Neighbourhood index | official deprivation indices (GB); our own index from census tables (US) | a published small-area deprivation index; else the statistics office's small-area census tables | hard |
| Index boundaries | ONS, Scottish Government, Census cartographic files | the same publisher as the index | national |
| Crime, schools | GB: domains of the deprivation index; US: nothing usable | the index's own domains; city open-data portals | hard |
| Listings | GB: portal links; US: Redfin, Realtor.com, RentCast | does a portal take a polygon in a URL? Then an API with a free tier | hard |
| Answer keys | Land Registry, OS Open Names, Code-Point (GB); NG911 points, ZCTA (US) | an address source that is not in the index; a national gazetteer | national |
| Public transport | OVapi (nl), BODS + rail GTFS (gb), Mobility Database feeds + Flix (us) | a national GTFS; national rail; every agency's feed (Mobility Database, Transitland); TravelTime where they're thin | usually national |
| Travel-time reference | TravelTime cache (GB, roads); TravelTime captures per region (public transport) | TravelTime (Andrew's agreement) | national |

### Tier 1: global, works anywhere (start here)

- **OSM extracts from Geofabrik** (`download.geofabrik.de`): continents, countries, US states,
  and many sub-national regions (German Länder, French régions, …). If the region crosses a
  border or needs a buffer, fetch the neighbours and use `roads/extract.py` `merge_and_clip`.
  The roads, walkability, gazetteer, find, admin and basemap steps then work unchanged.
- **OSM admin boundaries:** in the same pass (`admin.py`). Check which `admin_level` holds what
  in that country (the OSM wiki's `admin_level` table per country): GB uses 8 (district), 6
  (county), 5; US 6 (county), 4 (state). The adapter passes the levels and the one to show.
- **Protomaps:** any bbox; any max zoom under 500 MB a file. Size it first:
  `pmtiles extract https://build.protomaps.com/<build>.pmtiles /tmp/x.pmtiles --bbox=w,s,e,n --maxzoom=13 --dry-run`
  (the build key from `https://build-metadata.protomaps.dev/builds.json`).
- **Overture Maps** (unverified here): places, divisions, addresses (where it has them),
  buildings. The fastest check for whether a country has open address points at all. Read each
  theme's licence first.
- **OpenAddresses** (`batch.openaddresses.io`): a catalogue of address sources by country, state
  and county, each with its own licence. Our SC points came through it. Its source JSON names the
  original publisher; go to that publisher for terms.
- **GeoNames** postal codes and places: broad but uneven; use only when nothing national exists,
  and check its licence and per-country completeness first.

What OSM won't give you reliably: complete addresses outside Europe's best-mapped countries,
postcode points (OSM has `addr:postcode` on addresses but no centroid file), and any
socio-economic measure.

### Tier 2: national, usually exists (find it per country)

- **A statistics office's small-area tables.** Every census country publishes counts for small
  areas (GB: LSOA/data zone; US: block group/tract; NL: buurt; FR: IRIS; IE: small area). If a
  deprivation index isn't published, these are the ingredients for one, as we did with the ACS.
- **Postal-code centroids.** Usually the postal operator's (often paid) or the mapping agency's
  open derivative (Code-Point Open in GB). In the US the Census ZCTA file stands in for ZIPs.
- **National address registers.** Several European countries publish every address with
  coordinates as open data. These both fill the `addr` index and, held out by area, give an
  answer key.
- **911-style address points** (US): statewide NG911 data in the NENA field standard; some states
  publish it openly, some through OpenAddresses, some not at all. The US DOT National Address
  Database collects contributed state files.
- **Boundaries** for whatever geography the index uses, from the same publisher.

### Tier 3: hard (expect to compromise)

- **A neighbourhood index.** Check four things: is it published for small areas (not just
  districts)? Can we republish it, or something derived? Does any ingredient measure a protected
  characteristic (race, ethnicity, age, disability, family status, religion, language)? If so,
  leave that ingredient or theme out, even if it's in the official overall figure. Is its method
  sound (ADI's unstandardised inputs)? If nothing passes, build one from census tables (`acs.py`
  is the template: standardise, equal weights, rank within the region, 10 = least deprived),
  validate it against whatever published index exists (we got Spearman 0.85 against SVI theme 1),
  and never give it another index's name.
- **Crime.** Small-area open crime data is rare. GB gets it inside the deprivation indices. In the
  US, expect agency-level figures and a few city point feeds. Prefer a domain of an official index.
- **Schools.** Ratings are rarely open and republishable; locations usually are.
- **Listings.** Test in a real browser whether each portal accepts a drawn polygon in a URL (GB's
  three do; no US one does). If not, the listings service with polite adapters, a free-tier API
  as fallback, and Andrew's sign-off on terms. Probe from the machine the service runs on, a
  handful of requests, and stop at the first block.

### Known equivalents to check (a starting list, all **to verify**)

None of these has been downloaded or built by this project. A research pass on 2026-12-03 read
the publishers' pages where it could ("page read") or relied on search results ("search only").
Treat every licence and URL as a lead: before using one, read the publisher's own page, record
the result in an entry above, and change its status.

**United States**

| Need | Candidate | What's known (2026-12-03) | Questions |
|---|---|---|---|
| index, ZIPs, ranges for any state | ACS summary files, ZCTA gazetteer, TIGER ADDRFEAT | national, already used: change the FIPS code (NC is 37, GA 13) and the box; the cartographic block-group file is per state | none new |
| listings for any state | Redfin, Realtor.com, RentCast | add the region to `listings/hah_listings/config.py` with Redfin's `market` slug (`south-carolina`, `north-carolina`: confirm a new state's with one probe from hf2) | Realtor.com and RentCast are not probed per state |
| address points, national | US DOT **National Address Database (NAD)**, `transportation.gov/gis/national-address-database`; text and file-geodatabase downloads on data.transportation.gov | voluntary compilation of state, tribal and local points (about 90M records at release 19); coverage partial; licence unverified (DOT pages refused automated reads; catalogue says "public") | does it hold the state, complete? how fresh? |
| address points, North Carolina | **AddressNC** (NC OneMap) | **verified and adopted 2026-12-04**: a monthly statewide file geodatabase in a public bucket, "free and unrestricted use" (entry above). The ArcGIS service was never paged | could also fill South Carolina's 30-mile strip around Charlotte (not done) |
| address points, Georgia | Georgia GIO NG911 Data Program (`gio.ga.gov`) | no statewide address-points download found (search only; a 2024 list of state address sources has GA as "none") | NAD or county data instead |
| address points, any state | OpenAddresses `us/<st>/…` sources (`batch.openaddresses.io`) | licence per source; check the original publisher. Its copy can be years old (North Carolina's was from 2024): use the source JSON to find the publisher's file | statewide or per county? NENA fields? |
| ZIP points | USPS | no open ZIP point data found; ZCTA is the route | — |

**Europe**

| Country | Need | Candidate | What's known (2026-12-03) |
|---|---|---|---|
| Netherlands | addresses, buildings | **BAG** (Kadaster) via PDOK: GeoPackage and BAG Extract (ATOM), OGC API, WFS | listed as public domain / CC0 on data.overheid.nl (Kadaster's own page not read); the WFS/OGC services carry only a building's main address: use the GeoPackage or Extract |
| Netherlands | index | **Leefbaarometer** (`leefbaarometer.nl/page/Opendata`) | CC0, no attribution required (page read); 100 m grid, buurt, wijk, PC4, gemeente on the map; Excel and GeoPackage 2016–2024; every two years. Check which levels the downloads hold, and whether any ingredient is a protected characteristic |
| Netherlands | boundaries, key figures | **CBS Wijk- en Buurtkaart** | publishing the geometry allowed with credit to CBS and Kadaster (page read; full terms PDF not read) |
| Netherlands | postcodes | **CBS PC6/PC5/PC4 statistics**, PDOK `cbs/postcode6` | CC BY 4.0 per CBS and PDOK (search only); polygons, not points: centroids from BAG may be better |
| Ireland | index | **Pobal HP Deprivation Index** (data.gov.ie) | CC BY 4.0 **at Electoral Division level only**; Small Area scores need a licence from the authors (search only). Too coarse as published |
| Ireland | boundaries | CSO Small Areas 2022 (Tailte Éireann, data.gov.ie) | CC BY 4.0 (search only) |
| Ireland | addresses, postcodes | Eircode (ECAD), GeoDirectory | **not open**: sold through resellers; GeoNames has only routing keys. The address answer key will be the hard part |
| France | addresses | **Base Adresse Nationale** (`adresse.data.gouv.fr/donnees-nationales`) | Licence Ouverte 2.0 (etalab-2.0) (page read); CSV and more, daily |
| France | index | **INSEE Filosofi 200 m grid** (`insee.fr/fr/statistiques/7655475`) | 2019 incomes; cells with fewer than 11 tax households are imputed (`i_est_200`); licence not on the page (INSEE usually uses Licence Ouverte: unverified). Income only |
| Denmark | addresses | DAR / DAWA | DAR must be free by law; **the free DAWA API is being shut down** in favour of Datafordeler (account needed) (search only) |
| Norway | addresses | Kartverket Matrikkelen Adresse via Geonorge | CC BY 4.0, CSV/FGDB/GML. **In use since 2026-12-08: see [Norway](#norway-no)** |
| Belgium | addresses | BeST Address (national merge of the three regions) | BOSA's own page says "Creative Commons 4.0 Attribution" (read 2026-12-08; catalogues had differed, CC BY 4.0 vs CC0). **In use: see [Belgium](#belgium-be)** |
| EU | postcodes | **Eurostat GISCO postal code points** 2020 and 2024 | **CC BY-SA 4.0** (page read): share-alike may bind what we derive; some codes missing or misplaced |
| EU | population grid | GISCO Census 2021 1 km grid (V3, 2026-05-30) | licence not stated on the page (refers to Eurostat's copyright notice): unverified; too coarse for an index alone |
| EU | boundaries | GISCO NUTS, LAU | licence unclear: the administrative-units page suggests non-commercial use, with commercial use through EuroGeographics. Prefer national boundaries or OSM |
| EU | addresses | INSPIRE addresses theme | every member state must publish one; format, access and licence vary by country |

**Global**

| Need | Candidate | What's known (2026-12-03) |
|---|---|---|
| addresses | OpenAddresses | "all data openly licensed", licence per source; coverage report on batch.openaddresses.io |
| addresses | Overture addresses theme | see the Overture entry: 41 countries, per-source licences, not independent of OpenAddresses |
| postcodes | GeoNames postal codes (`download.geonames.org/export/zip/`) | CC BY 4.0 (GB also Royal Mail copyright). Partial: GB, CA, NL outward codes only in the main file (full codes in `_full` files); IE and MT first letters only; AR, BR, CL, CN truncated |
| places | Who's On First | licence per source (312 sources); credit and a link to its licence page required |
| index proxy | Meta Relative Wealth Index | low- and middle-income countries only, about 2.4 km² cells; licence unverified (CC BY-NC is often cited) |
| population | WorldPop; GHSL GHS-POP/SMOD | population and urbanisation, not deprivation; WorldPop licence unverified (probably CC BY 4.0); GHSL CC BY 4.0 per its AWS listing |

Ask of every candidate: who publishes it; the exact file and version; licence and attribution,
from the publisher's own page; may we republish it or a derivative (watch share-alike and
non-commercial clauses); geography and resolution; coverage and known gaps (count it against OSM
and against a published total); update cadence; size; how it's fetched (scriptable, or a browser
step like gov.scot); coordinate system; and whether any field is personal or a protected
characteristic.

### Checklist: is a source good enough?

1. **Licence.** Read the publisher's page. Can we publish the data or a derivative on a public
   site, free, with attribution? Note any extra terms (address data, non-commercial, "no
   solicitation"). If it needs Andrew's decision, ask before building.
2. **Fit with the rules.** Nothing at runtime except our own data host (`CLAUDE.md`). No keyed API
   on the critical path. Nothing that measures a protected characteristic as a "better area" filter.
3. **Coverage.** Count rows against an outside total (the census's household count, the 911
   file's points, the postal operator's code count). The SC lesson: 858k OSM addresses looked like
   a lot until compared with 3.1M real ones.
4. **Accuracy against an independent key.** Build the corpus first (next section), measure the
   baseline, add the source, measure again: first result right, top five, empty answers, median
   distance, by kind of query, **both regions** (a change for one must not move the other).
5. **Cost to the phone.** Shard sizes (`hah validate` fails above 3 MB), file count, total size
   per version (R2's free 10 GB is shared by every region, two versions each since 2026-12-04; Andrew approved up to about $5 a month beyond it), time to first
   result on a throttled connection.
6. **Upkeep.** Scriptable download (`Source(...)` with a cache key), a stable URL or a documented
   way to find the new one, an update cadence we can follow, and a `hah validate` count that
   would notice it shrinking.
7. **Record it here,** whatever the answer.

### Building an independent answer key for a new region

From `TESTING.md` and `app/corpus/search/README.md`:

- **Never grade the index against itself.** If a source goes into the index, it can't be the key.
  Either use a different source, or hold out a whole area (a county, or an urban and a rural one)
  from the index and sample the key from there only.
- **Addresses:** sample real addresses (a national register, 911 points, sales records) and write
  them the ways people type and paste them: Google's full form, with town, without commas, number
  and street only, flats and units. Tolerance: about 0.3 km for an address point, about 0.6 km for
  a postcode point.
- **Places:** a national gazetteer that isn't OSM, bare and as "Place, County": OS Open Names in
  GB; in the US the **Census place gazetteer** (used for North Carolina: incorporated places and
  census-designated places, bare and as "Place, NC"; tolerance the place's own radius). Not USGS
  GNIS: OSM's US place names were imported from it, so it would grade the index against itself.
  Candidates elsewhere (to verify): the BAG's `woonplaats` and `openbare ruimte` layers in the
  Netherlands, BAN's `lieux-dits` in France. The SC corpus still has no place cases, only
  addresses and ZIPs (`us_places("SC", …)` in `make_search_corpus.py` would add them).
- **Write the queries the way people write them, not the way the key spells them.** North
  Carolina's register says "North Carolina Highway 16"; Google says "NC-16" and people say "NC
  Highway 16". Scored the register's way, a kind of address that is 7% of the rural key looked
  almost entirely broken (3 of 43), which was the key's spelling, not the search.
- **Postcodes:** a sample from the postcode file (weak, since it's also the index, but it catches
  parsing bugs).
- **Adversarial:** give an agent the find script (`app/scripts/find.ts`) and sources the builders
  didn't use (Wikipedia lists, listing sites, employers, map-app links). Keep every failure.
- Seed the sampling; commit the cases (they're facts, not the dataset); set floors per kind in
  `thresholds.json`; run nightly against live data (`.github/workflows/live-checks.yml`).
- For travel times there's no open key: capture a TravelTime reference per region
  (`scripts/capture_traveltime_transit.py`; Andrew's agreement covers it; **100 hits a month**: ask him first);
  for walkability, Walk Score data where someone already
  has it (Austin); for an index, a published one to correlate against.

### What's region-specific in the code today

`ADDING-A-REGION.md` has the steps; these are the places that assume GB or a particular state
(found by grepping on 2026-12-03; the rows marked **done** were generalised when North Carolina
was added on 2026-12-04):

| Where | What | For a new US state | For a new country |
|---|---|---|---|
| `pipeline/hah/regions/<id>.py` | one module per region. **Done (2026-12-04, Texas):** every US state is one `UsState` (`regions/us_state.py`); its module holds only its configuration | copy `us_tx.py` and change the `UsState` | new module: sources, `build_*` functions, attribution |
| `area` (`hah/area.py`) | optional ring a region is clipped to instead of its rectangle (`us_nc.py` and `us_tx.py` have one, `us_sc.py` doesn't) | `scripts/make_area.py <fips>` draws one (the state plus 30 miles, less other countries) | the same |
| `GENERIC_STREET` in `pipeline/hah/find.py` **and** `app/src/geocode.ts` (must match) | **done:** no state's letters in either list; the app adds the home state's from the manifest's `geocode.state` (`Geocoder.generic`) | none | add the language's street words |
| `STREET_WORDS` in `find.py` and `geocode.ts` | English and Welsh street abbreviations | usually none | the language's abbreviations (straat, str., rue, av.) |
| `app/src/geocode.ts` `tailsFor` | strips "USA", "UK", "England", "Scotland", "Wales", "Cymru" and the manifest's state from the end of a query | none (state comes from `geocode.state`) | add the country's own names |
| `app/src/geocode.ts` (constructor) | data without `geocode.state` is assumed to be South Carolina when it uses ZIPs (only South Carolina data older than 2026-12-03 lacks it) | none: every state's manifest names its state | — |
| `geocode.postcode` (`uk` \| `us-zip`), `geocode.ts`, `geocode.py` | two postcode schemes; `build_postcodes` reads Code-Point in BNG (EPSG:27700); `parent_districts` is London's lettered districts | none | a new scheme (NL "1234 AB", IE Eircode, FR 5 digits) in the manifest, the parser, and a pipeline reader |
| `app/src/coords.ts` | OS grid references (on when the region isn't `us-zip`), a forgotten minus on US longitudes, Zillow/Redfin/Realtor.com link parsing | none | grid refs must be switched off by region, not by postcode scheme |
| `pipeline/hah/admin.py` | `levels`, `show_level`, `home` passed by the adapter; `ISO3166-2` suffix as an alternative name ("SC") | pass the state's name as `home` | choose the `admin_level`s |
| `pipeline/hah/tiger.py` | US Census address ranges | works for any state | US only |
| `pipeline/hah/zones/canonical.py` | `NATION_SOURCES` keyed `eng`/`wal`/`sco`; labels deprivation-centric | the US index has its own meta (`acs.hardship_meta`) | add a reader and nation code; add canonical ids rather than overload |
| `pipeline/hah/zones/acs.py` | the US index | change FIPS only | template for an own index |
| `pipeline/hah/roads/profiles.py` | drive speed defaults per profile (`gb`, `us`); UK "national" limits parsed only in `gb` | `us` | add a profile; check `maxspeed` conventions |
| `pipeline/hah/regions/gb_tuning.json` | GB's fitted drive factors | none (untuned) | none until there are references |
| `manifest.locale` | `en-GB` or `en-US` only | none | a non-English region needs translation work across the app |
| `pipeline/hah/known_places.json`, `app/corpus/search/*.jsonl`, `thresholds.json`, `pipeline/scripts/make_search_corpus.py`, `app/src/search.data.test.ts`, `app/e2e/live/personas.spec.ts` | per-region checks, named cases, journeys and corpus builders (`gb()`, `us_sc()`, `us_nc()`; **done:** `us_addresses`, `us_zips` and `us_places` serve any state) | add the region's known places, a few lines for its corpus, floors, named cases and a journey | the same |
| `pipeline/hah/address_points.py` | **done:** the `nena` reader selects only the fields a state's layer has, in its spelling | name the file, layer and held-out counties | a reader for the country's register, or the `openaddresses` schema |
| `app/src/config.ts` `REGIONS`, `app/public/_redirects`, `app/src/components/Flag.tsx`, `app/src/examples.ts` | region path, blurb, flag, example | add | add |
| `app/src/data/region.ts`, `app/src/data/elsewhere.ts` | **done:** the region question lists a country's regions together, by name; where two regions' boxes overlap, a point belongs to the one it is deepest inside | none | none |
| `listings/hah_listings/config.py` `REGIONS` | bbox, adapters, Redfin's `market` slug | add | portals differ entirely |
| `engine/src/portals.ts` | GB portal link builders | — | new builders if a portal takes polygons |
| `pipeline/scripts/calibrate_walkability.py` | calibrated on Austin only | — | spot-check towns you know |

### What the first run of this playbook taught (North Carolina, 2026-12-04)

- **Look for the bulk file before believing there isn't one.** The catalogue said AddressNC had
  only a feature service. OpenAddresses' source JSON named a (dead) file in a public bucket; the
  bucket lists, and the publisher's own download page reads the same listing.
- **Measure before and after, in a held-out area and outside it.** The held-out counties showed
  the address points did no harm (and cost three street-only cases); only the statewide reference
  showed what they add (84% to 98%). Either number alone would have misled.
- **A new region finds bugs in the old ones.** Named searches for North Carolina found a lookup
  bug that had been hiding every street spelled with an ordinal word in Great Britain too.
- **Check the neighbours.** A state with a 30-mile margin has four neighbours' towns in it; people
  type their states. Boundaries must survive the clip.
- **Draw the area, don't box it,** when the state isn't a rectangle; and size the storage before
  the build (`roadmap/05-new-regions.md`: about 580 MB a version for this state).
- **Same-day extracts**, or the merge fails.

### Order of work for a new region

1. **Tier 1 first:** an OSM-only build (roads, walkability, gazetteer, find, admin, basemap) with no
   index is already a working region for commuters. Choose the box (the region plus a commuting
   buffer) and the extracts it touches.
2. **The answer key before any address or place source:** pick sources that won't go in the index
   (or hold out an area), build the corpus, and measure what OSM alone gives. Every later source is
   judged against this baseline.
3. **The index** (Tier 3) and its boundaries. Decide anything borderline with Andrew (licence,
   protected characteristics, an own index vs a published one).
4. **Postcodes and addresses** (Tier 2), measured against step 2's key.
5. **Listings or portal links.**
6. **Record every source here as you go:** status, licence (checked), numbers.

### Wiring in a new source

A downloadable source is a `Source` (`pipeline/hah/sources.py`) in the region's module:

```python
BAG = Source(
    key="nl/bag-light.gpkg",                 # path under hah-data-cache/; the cache key
    url="https://…",                         # the publisher's stable download URL
    licence="CC0 1.0",                       # as read on the publisher's page
    attribution="Kadaster, Basisregistratie Adressen en Gebouwen (BAG)",
    manual=None,                             # instructions, if scripted downloads are blocked
)
path = fetch(BAG)                            # downloads once, then reads the cache
```

(The BAG URL and licence above are placeholders until verified.) Then: read it in a `build_*`
function of the region module; add a line to the region's `ATTRIBUTION` list (shown in the app's
"Data sources" panel, `app/src/components/InfoSheet.tsx`) and, for zones, to the `sources` in
`zones-meta.json`; add a count to `hah validate` if it fills an index; and stub the download in
pipeline tests (CI has no network and no GDAL). Paged APIs that aren't a single file (the ONS
ArcGIS service) get their own fetch function with its own cache file (`zones/boundaries.py`).

### Choosing the zone geography and admin levels

- **Zones:** use the smallest areas the index is published for, as long as that's roughly
  neighbourhood-sized: GB's LSOAs hold about 1,500 people, data zones 500–1,000, US block groups
  600–3,000. Areas of tens of thousands (Ireland's Electoral Divisions, ZIPs, districts) are too
  coarse to say "this side of town, not that side": say so in the entry, and prefer an own index
  from finer census tables if one is possible. Size is rarely the constraint: SC's 3,371 block
  groups make a 2.9 MB tileset, GB's 42,000 zones 53 MB.
- **Admin levels:** look up the country on the OSM wiki's `admin_level` table and pick two: the
  level people add after a place name ("…, Kent", "…, SC") as `show_level`, and the one below or
  above it. GB passes `(6, 8)` showing 6; SC `(4, 6)` showing 6 with `home` set to the state.
  Check a few real queries ("Place, County") in the corpus before and after.

### A first non-English or metric country

Faced with the Netherlands (2026-12-05). What it took, for the next one (Germany, France…):
- **Language of the UI:** English (Andrew, 2026-12-04). `manifest.locale` stays `en-GB`; place
  names stay as the country writes them.
- **Search:** `geocode.language` (`nl`) in the manifest switches on what the language needs in
  `geocode.ts`: the house number after the street ("Damrak 1", `numberFirst`), streets written
  as one word and recognised by their ending (`DUTCH_STREET_END`; not endings towns share, "-dam",
  "-hoven"), streets that start with an ordinal ("2e Weteringdwarsstraat"), and the label's order.
  The country's names at the end of an address ("Nederland", "Netherlands", "Holland", "NL") are
  dropped everywhere. Accents were already folded. A German region will need the same for
  "Hauptstraße 1" and "-straße"/"-str."; a French one puts the number first, as English does.
- **Postcodes:** a scheme per country (`geocode.postcode`: `nl`, shards by the four digits, with
  each four-digit area's middle in its shard), the parser in `geocode.ts`, `validate.py`'s lookup,
  and a builder (`build_nl_postcodes`, from the address register). "Postcode + house number" is
  how the Dutch give an address: it returns the postcode.
- **Units:** `units: "metric"` worked unchanged: km², km scale bar, kilometres in the area chips.
- **Roads:** a profile per country (`nl`: km/h defaults and its implied limits, `NL:urban` …).
- **Grid references:** OS grid references are off unless the postcode scheme is `uk`.
- **Admin levels:** check which level names the country itself (`home`): the Netherlands' level 2
  is the Kingdom, level 3 the European country; both are called "Nederland".
- **The time zone** (`ZONE_REGIONS`, `app/src/data/region.ts`) puts the country first in the list.

### The Netherlands: portals and listings APIs (2026-12-05)

Andrew asked for an official API first (the RentCast pattern). Researched without a browser
(funda.nl bot-checks every automated fetch; pararius.nl read with Firecrawl):
- **No read API is open to an outside site.** Funda's is for registered brokers and its media
  partners (third-party docs; Funda's own pages unreachable); HousingAnywhere's: "Currently, we
  are not onboarding new partners to the public API" (developers.housinganywhere.com); Realworks
  tokens cover one agency's listings; brainbay (NVM's data) requires "creating added value for
  NVM's real estate agents" (brainbay.nl); Huispedia has valuations, not listings; Kadaster and
  CBS have transactions and indices, not homes on the market. RapidAPI and Apify offer only scrapers.
- **The portals' terms forbid systematic reuse:** Pararius ("het niemand is toegestaan een
  substantieel gedeelte van het Woningaanbod op te vragen en te hergebruiken"; no screen
  scraping), Huislijn, Kamernet (8.2: no spiders, scrapers). Funda enforced its database right
  against Jaap.nl in 2007.
- **Links (the GB pattern) can carry a place and a radius, not a polygon:** Pararius
  `/huurwoningen/<slug>/straal-<N>` (N in 1, 5, 10, 25, 50; confirmed); Funda
  `/zoeken/koop?selected_area=["<slug>,<N>km"]` (and `/zoeken/huur`; from a scraper's docs,
  unverified on funda.nl). Funda's map view puts a box (`top_left_lat` …) in its URL and lets
  people draw an area; whether a drawn area or the box can be linked to is unverified: check by
  hand in a normal browser. **2026-12-06: Funda's search takes a drawn area (`custom_area`, an
  encoded polyline); the listings service now has a Funda adapter ([Funda](#funda)).**
- To watch: Homek, a broker-run rival to Funda planned for March 2027 (DutchNews, 2026-11).
- **2026-12-06, with Andrew's OK for one visible Chrome window:** Funda's map search takes a
  drawn area as `custom_area=<encoded polyline>`, **longitude first** in each pair (decoding
  Funda's own gave `[4.85663, 52.1472]`); `/zoeken/kaart/huur?custom_area=…` alone works (no place
  needed), for koop and huur; a 301-point ring (1,461 characters escaped) came back whole (1,626
  homes). The app's builder: `fundaUrl` (`engine/src/portals.ts`, budget 1,450). Its deep links
  from a fresh automated tab got 403 "Access Denied"; going there from its home page worked.
- **Probes from hf2 (2026-12-06):** Pararius: 403, Cloudflare "Just a moment...". Funda's
  website search: its bot check ("Je bent bijna op de pagina die je zoekt"). Funda's app search
  API (`listing-search-wonen.funda.io`): 401 "no token provided" (pyfunda's issue #15); with
  pyfunda's app fingerprint, HTTP/2 stream reset. **Funda's website search with `curl_cffi`
  impersonating Safari returned the real page** with our polygon (`custom_area`): 7 rentals, the
  same as the browser; Chrome's fingerprint got 403. Its `__NUXT_DATA__` holds each listing
  (address with postcode and `is_bag_address`, price, bedrooms, m², type, energy label,
  `photo_image_id` → `https://cloud.funda.nl/<id>?options=width=464`, agent, URL) but no
  coordinates: the listings service places them at their postcode's point from our own published
  BAG postcodes. Andrew approved getting round the bot checks (Funda's app API, Firecrawl,
  ProxyEmpire; 2026-12-06).

### Homes for a new region (required before it ships)

**Andrew's rule (2026-12-06):** finding a home to rent or buy is the last step of every journey,
so no region is published without some reasonable way to take it. Adding regions fast doesn't
change this. Work down the ladder, record every rung tried (what, terms, numbers) in this file,
and say in the region's PR which rungs it has.

1. **Homes on our own map, from an API.** An official listings API with a free or cheap tier,
   queried by the listings service (the RentCast pattern): low volume, rate limited, cached.
2. **Homes on our own map, scraped on demand.** If no API is open to us, an adapter in the
   listings service that fetches the portal's search for the drawn area when someone presses
   "Show homes" (the Redfin and Realtor.com pattern: low volume, spaced, cached, budgeted, stop
   at the first refusal). Portals' terms forbidding it don't stop us (Andrew's US decision,
   2026-11-30, applies everywhere); getting round an active block needs his explicit yes first.
   He gave it for the Netherlands (2026-12-06), and the service has the means for any source:
   transports (`transport.py`; [ProxyEmpire and Firecrawl](#proxyempire-and-firecrawl-transports-for-scraped-sources)),
   with a proxy IP in the region's own country. Try every portal before giving up on this rung.
3. **And as well: links that carry the drawn area.** A portal that takes the area as an encoded
   polygon in its URL (Zoopla, Rightmove and OnTheMarket do for GB): the area goes with the
   person, nothing is fetched by us. Offer these **in addition to** homes on our map wherever a
   portal supports it, not only as a fallback: some people prefer their usual site. (For the US
   this is still to do: the 2026-11-29 test found no US portal taking a drawn area in a link, see
   "US portal links"; re-test Zillow, Redfin, Realtor.com and others, since Andrew believes Zillow
   takes an encoded polygon.)
4. **Only when 1 to 3 all fail: an apology** (built 2026-12-06, `app/src/components/HomesFallback.tsx`,
   for every region). A region whose manifest has neither `listings` nor `portals` still shows the
   Homes button; it opens "Sorry: no homes to show here yet", asking anyone who knows a source to
   email **feedback@homearea.info** (catch-all routing to Andrew's Gmail; a test email reached the
   inbox 2026-12-06), so a new region can ship before a source is found. The same block appears
   **automatically when the listings service fails** ("Sorry: we can't fetch homes right now"),
   in any region. Under it go the region's rough links, `homeLinks` in the manifest
   (`build_manifest(home_links=…)`): URL templates filled with the area's middle, radius or box
   (`roughLink` in `engine/src/portals.ts`: `{lat}`, `{lon}`, `{km}`, `{km:1,5,10}`, `{miles}`,
   `{west}` …), said honestly to lose the area's shape. Add only templates tested on the site.

How to test a portal (rungs 2 and 3), in order: read its JS bundles and its help pages for URL
and API parameters; then a handful of spaced requests from hf2 (stop at the first refusal); a real
browser only with Andrew's OK (no pop-up windows: memory `no-popup-browsers`).

What each region has today:

| Region | 1 API | 2 Scraped | 3 Area links | 4 Apology |
|---|---|---|---|---|
| gb | — | — | Zoopla, Rightmove, OnTheMarket (polygon) | — (no listings service to fail) |
| us-* | RentCast (last fallback) | Redfin, Realtor.com | none: Redfin drops a drawn shape from its URLs (re-tested 2026-12-06); Zillow showed a human check and Realtor.com a 429 to the automated browser | the fallback if the service fails, with Redfin box links (state page + `viewport=`; from each state's next build) |
| nl | none open to us (2026-12-05) | Funda's web search with a Safari TLS fingerprint (`curl_cffi`), the polygon in `custom_area` (2026-12-06; Andrew approved), direct, else through ProxyEmpire (Dutch IPs), else Firecrawl; Pararius: Cloudflare challenge, not yet tried through them | **Funda** (`custom_area`, longitude first; tested 2026-12-06) | the fallback, if the service fails |
| nz | none open to us: Trade Me's API needs approved credentials | homes.co.nz's gateway (listings 0.8.0) | none verified | the fallback if the service fails |
| ie | none open to us: Daft's documented API gives keys to advertisers, and has no geographic filter beyond named areas (2026-12-08) | not built: Daft.ie, Rent.ie, Property.ie and MyHome.ie refused plain requests (403). The lead is Daft's gateway, which takes a box; it needs Andrew's yes to go round the block (not yet asked) | none found | **what the region ships with**, with no links: no radius or box link could be verified |
| nir | none found | not built: PropertyPal (the one portal with real stock) and PropertyNews refused plain requests (403); needs Andrew's yes (not yet asked) | none usable: Rightmove and OnTheMarket take the Great Britain polygon links but list almost nothing here (Greater Belfast: 5 and 2 for sale); Zoopla refused a plain request | **what the region ships with**, with no links; PropertyPal's place-name search would need a `{place}` value in `roughLink` |
| no | none found: FINN's APIs are for agents and advertisers | not built: FINN.no's search answers plain requests with listings and coordinates (a later job) | **FINN.no** (`polylocation`, longitude first; a 300-point ring, 5,159 characters, came back whole; 2026-12-08) | no listings service to fail; FINN's radius and box links are verified, not set |
| be | none found | not built: Immoweb's search JSON answers plain requests with the polygon (a later job); Zimmo: Cloudflare challenge | **Immoweb** (`geoSearchAreas`, encoded polyline, latitude first; a 401-point ring, 2,311 characters, came back whole; `minPrice`, `maxPrice`, `minBedroomCount` verified; 2026-12-08) | no listings service to fail; no rough links set |
