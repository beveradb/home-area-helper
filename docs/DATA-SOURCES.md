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

**How sources are refreshed** (2026-12-13, `docs/REFRESH.md`): builds read a cached file
whenever it exists, and the cache keeps every file. A scheduled refresh downloads again what
changes on its own: OpenStreetMap extracts (and the copies clipped from them), the Protomaps
basemap, and every timetable (each month; derived feeds are made again from their parents; feeds
found through an API are found again). Address registers made by scripts and index editions stay
as cached and are remade by hand on publication. What the inventory found about update rhythms,
for the next session that automates them:

| Source | Publisher's rhythm | Read today |
|---|---|---|
| Geofabrik / openstreetmap.fr extracts | daily | each whole refresh (quarterly) |
| Protomaps planet build | daily (the second newest is used) | each whole refresh |
| National timetables (gtfs.de, OVapi, Entur, Rejseplanen, Fintraffic, Samtrafiken, NTA, BODS, Luxembourg, CZPTT/PID) | daily or weekly, often only about a month ahead (gtfs.de) | each timetable refresh (monthly) |
| ÖBB, Swiss national, Austrian Verbünde | one file per timetable year, changing on the second Sunday of December | the year follows the build date (`timetable_year`) |
| BAG (NL), BD-Adresses (LU), BAN (FR), RÚIAN (CZ), Matrikkelen (NO), ALS (HK), BeST (BE) | daily to monthly | by hand (kept cached) |
| BEV (AT) | April and October | by hand |
| NAR (CA) | twice a year (`NAR_RELEASE`) | by hand |
| G-NAF (AU) | quarterly | by hand |
| Paavo (FI) | yearly, January | by hand (`EDITION`) |
| SIMD (Scotland), Leefbaarometer (NL) | SIMD 2026 due; Leefbaarometer every two years (2026 due) | by hand |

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
| [GeoNames `cities15000`](#geonames-cities15000) | every region | targets for `hah plausible` (each region's biggest towns) | in use (2026-12-09; test only, nothing published) | CC BY 4.0; a snapshot is kept in the repo |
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
| [HM Land Registry Price Paid](#hm-land-registry-price-paid) | gb (England, Wales) | City Finder: typical house price per town; answer key: real addresses | in use (2026-12-16) | OGL v3 plus address-data terms (see entry) |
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
| [Global Human Settlement Layer R2023A (GHS-SMOD, GHS-POP)](#global-human-settlement-layer) | every region | City Finder: which places are towns, their outlines and populations | in use (2026-12-16) | CC BY 4.0; yes, credited |
| [Ofcom Connected Nations 2026](#broadband-for-city-finder) | gb | City Finder: gigabit broadband per town | in use (2026-12-17), downloaded in a browser twice a year | reproduced free with acknowledgement; yes, credited |
| [OpenFreeMap](#openfreemap) | any | alternative basemap | researched, not tried | unverified |
| [Mapbox, IoD 2019, SIMD16, Eurostat cities](#retired-2019-app-sources) | gb, EU | the 2019 app | retired | — |
| [European candidates](#european-candidates) | NL, IE, FR, BE, DK | future regions | researched, not tried | see playbook |
| [IMD23, University of Auckland](#new-zealand-nz) | nz | neighbourhood measure (overall and seven domains, crime included) and the SA2 shapes | in use (2026-12-08) | CC BY 4.0 NZ; yes |
| [NZDep2023, University of Otago](#new-zealand-nz) | nz | index candidate | rejected: sole-parent families among its ingredients, only the combined figure published | CC BY 4.0 |
| [GeoNames postal codes](#new-zealand-nz) | nz (and other countries without an open postcode file) | postcode points | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [New Zealand's regional GTFS feeds](#new-zealand-nz) | nz | public transport: twelve regional feeds | in use (2026-12-08) | CC BY 4.0 where stated; five not stated |
| [homes.co.nz](#new-zealand-nz) | nz | homes for sale and to rent (listings service) | in use (listings 0.8.0) | terms not read; the rung 2 decision |
| [CSO Census 2022 SAPS](#ireland-ie) | ie | education and employment per Small Area (until 2026-12-08 also our own "Economic hardship" index, now replaced) | in use (2026-12-08) | CC BY 4.0 (as data.gov.ie lists it); yes |
| [Pobal HP Deprivation Index 2022](#ireland-ie) | ie | the neighbourhood measure (`overall`, "Deprivation"), per Small Area, with a caution (lone parents, age dependency) | in use (2026-12-08, Andrew's rule: use the published index) | none stated on the Small Area layer (Electoral Division files CC BY 4.0): Andrew to confirm; credited |
| [Tailte Éireann Small Areas 2022](#ireland-ie) | ie | zone shapes | in use (2026-12-08) | CC BY 4.0; yes |
| [GeoNames postal codes, `IE`](#ireland-ie) | ie | Eircode routing keys (139 points) | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [NTA `GTFS_All.zip`](#ireland-ie) | ie | public transport: every licensed operator, cross-border services | in use (2026-12-08); tested and rejected for nir | CC BY 4.0 |
| [Daft.ie](#ireland-ie) | ie | homes to rent and for sale (listings service: its app gateway, a point and radius) | in use (listings 0.12.0, 2026-12-08); the site itself refused plain requests (403) | not read; Andrew's rule on blocks (2026-12-08); hard limits |
| [Rent.ie, Property.ie, MyHome.ie](#ireland-ie) | ie | homes | refused plain requests (403); not needed | not read |
| [NIMDM 2017, NISRA](#northern-ireland-nir) | nir | neighbourhood measure (overall and seven domains, crime included), per Small Area | in use (2026-12-08) | OGL; yes |
| [NISRA Small Areas 2011](#northern-ireland-nir) | nir | zone shapes | in use (2026-12-08) | OGL; yes |
| [GeoNames postal codes, `GB_full`](#northern-ireland-nir) | nir | BT postcode points (48,990) | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [ONS Postcode Directory, BT rows](#northern-ireland-nir) | nir | postcode points | noted, not used | Northern Ireland End User Licence (internal business use only) |
| [Translink TransXChange (OpenDataNI)](#northern-ireland-nir) | nir | public transport | not yet usable: needs a converter (next job) | OGL |
| [PropertyPal](#northern-ireland-nir) | nir, ie (second) | homes to rent and for sale (listings service: its map's signed API, a box); map link with a centre and zoom | in use (listings 0.12.0, 2026-12-08); the site's pages refused plain requests (403) | its `llms.txt` asks agents not to use its map endpoints; Andrew's rule on blocks (2026-12-08); hard limits |
| [PropertyNews, Zoopla; Rightmove, OnTheMarket](#northern-ireland-nir) | nir | homes | the first two refused plain requests (403); the last two take the area link but list almost nothing | not read |
| [Boligsiden](#denmark-dk) | dk | homes for sale (listings service: its search API, a polygon); a link that carries the drawn area | in use (listings 0.12.0, 2026-12-08) | the API's robots.txt disallows all; Andrew's rule on blocks (2026-12-08); hard limits |
| [BoligPortal](#denmark-dk) | dk | homes to rent (listings service: its map API, a box, then details); a box link | in use (listings 0.12.0, 2026-12-08); the site's pages refused plain requests (403) | terms forbid automated use without consent; Andrew's rule on blocks (2026-12-08); hard limits |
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
| [ABS Census 2021 DataPack, SA1](#australia-au) | au | income and employment per SA1 (until 2026-12-08 also our own "Economic hardship" index, now replaced) | in use (2026-12-08) | CC BY 4.0; yes |
| [SEIFA 2021, ABS](#australia-au) | au | the IRSD as the neighbourhood measure (`overall`, with a caution: disability, one-parent families, separation and divorce, poor English); the IEO as `education`. IRSAD and IER not used (they add little) | in use (2026-12-08; the IRSD since Andrew's rule that day) | CC BY 4.0; yes |
| [ASGS Edition 3 SA1 boundaries, ABS](#australia-au) | au | zone shapes | in use (2026-12-08) | CC BY 4.0; yes |
| [G-NAF, Geoscape Australia](#australia-au) | au | address points, postcode points, the held-out answer key | in use (2026-12-08) | Open G-NAF End User Licence Agreement (CC BY 4.0 terms plus a restriction on compiling mailing lists); yes |
| [Australia's state GTFS feeds](#australia-au) | au | public transport: a feed per state or operator, each read on its own clock | in use (2026-12-08); Hobart's file has expired and Canberra's buses need a key | "Creative Commons Attribution" (New South Wales), CC BY 4.0 (Victoria, Queensland, Canberra light rail); the rest not stated or not read |
| [view.com.au](#australia-au) | au | homes for sale and to rent (listings service), and box links | in use (listings 0.9.0) | terms not read; the rung 2 decision |
| [realestate.com.au, Domain](#australia-au) | au | homes | refused plain requests (429; 403); Domain's API needs an approved account | not read |
| [Paavo postal code area statistics 2026, Statistics Finland](#finland-fi) | fi | our "Economic hardship" index, income, education and employment, per postcode area; zone shapes; postcode points | in use (2026-12-08) | CC BY 4.0; yes |
| [Grid database (Ruututietokanta), Statistics Finland](#finland-fi) | fi | index candidate: the same figures per 250 m and 1 km cell | rejected: paid, behind a login, and its basic licences forbid passing data on | paid licences |
| [Ryhti building addresses (Syke)](#finland-fi) | fi | address points | not used yet: a paged service in projected coordinates with no bulk file; a converter is a later job (addresses are OpenStreetMap's alone) | CC BY 4.0 |
| [GeoNames postal codes, `FI`](#finland-fi) | fi | postcode points | not used: Åland is in a separate file and 34 of Paavo's codes are missing | CC BY 4.0 |
| [Fintraffic national GTFS dump](#finland-fi) | fi | public transport: every operator in one feed | in use (2026-12-08) | CC BY 4.0 |
| [Oikotie](#finland-fi) | fi | homes for sale and to rent (listings service) | in use (listings 0.9.0) | terms not read; the rung 2 decision |
| [Etuovi, Vuokraovi](#finland-fi) | fi | homes | not used: both answered plain requests; no link takes a drawn area, a box or a point | not read |
| [SCB DeSO tables `TAB6685`, `TAB6534`, `TAB6680`](#sweden-se) | se | neighbourhood measure: SCB's socio-economic index worked out per DeSO, with income, education and employment | in use (2026-12-08) | CC0; credited |
| [SCB socio-economic index per RegSO, `TAB6586`](#sweden-se) | se | the official index; used as the check (0.997) | check only: areas twice the size | CC0 |
| [SCB DeSO 2025 boundaries](#sweden-se) | se | zone shapes; RegSO names | in use (2026-12-08) | CC0; credited |
| [Lantmäteriet Belägenhetsadress](#sweden-se) | se | address points | not used: needs a Geotorget account and a legal review (files answer 401) | `CC-BY-4.0` in its STAC catalogue, under terms for personal data |
| [GeoNames postal codes, `SE`](#sweden-se) | se | postcode points (18,887 codes at 1,613 points) | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [Samtrafiken GTFS Sverige 2](#sweden-se) | se | public transport: every operator in one feed | in use (2026-12-08) | CC0 1.0 |
| [GTFS Sweden 3, GTFS Regional](#sweden-se) | se | public transport with platforms | not used: need a key (403 without one) | not read |
| [HomeQ](#sweden-se) | se | homes to rent (listings service), and a box link | in use (listings 0.9.0) | terms not read; the rung 2 decision |
| [Hemnet, Booli; Qasa](#sweden-se) | se | homes for sale; second-hand rentals | refused plain requests (403; 429); going round needs the owner's yes | not read |
| [Statistics Iceland Census 2021 by smásvæði](#iceland-isl) | isl | our "Economic hardship" index, income, education and employment, per small area | in use (2026-12-08) | CC BY 4.0; yes |
| [Statistics Iceland smásvæði 2021](#iceland-isl) | isl | zone shapes | in use (2026-12-08) | "No conditions apply to access and use"; credited |
| [Staðfangaskrá (HMS)](#iceland-isl) | isl | address points in both case forms, postcode points, the held-out answer key | in use (2026-12-08) | Iceland's government open licence (modelled on the UK OGL v3); yes |
| [Byggðastofnun postcode table](#iceland-isl) | isl | the town of each postcode | in use (2026-12-08) | free to copy, reuse and publish; credited |
| [GeoNames postal codes, `IS`](#iceland-isl) | isl | postcode points | rejected: 82 distinct points for 195 rows | CC BY 4.0 |
| [Strætó GTFS](#iceland-isl) | isl | public transport: the capital's, the country's, Akureyri's and Reykjanesbær's buses | in use (2026-12-08) | Strætó's open data licence (modelled on the UK OGL); yes |
| [Igloo (myigloo.is)](#iceland-isl) | isl | homes to rent: a box link | link in use (2026-12-08); listings on our map not built | terms not read |
| [fasteignir.visir.is; mbl.is](#iceland-isl) | isl | homes for sale | not used: postcode lists only, no coordinates; mbl.is refused (403) | not read |
| [STATEC commune tables `DF_C1600`, `DF_X026`](#luxembourg-lu) | lu | our "Economic hardship" index, salaries and employment, per commune | in use (2026-12-08) | CC0 as catalogued on data.public.lu; credited |
| [STATEC indice socio-économique 2017](#luxembourg-lu) | lu | index candidate | rejected: single-parent households among its ingredients; values only in a PDF | reproduction allowed with the source cited |
| [ACT Limites administratives](#luxembourg-lu) | lu | zone shapes (communes) | in use (2026-12-08) | CC0; credited |
| [ACT BD-Adresses](#luxembourg-lu) | lu | address points, postcode points, the held-out answer key | in use (2026-12-08) | CC0; credited |
| [Luxembourg national GTFS](#luxembourg-lu) | lu | public transport: trains, tram and every bus network in one feed | in use (2026-12-08) | CC BY as catalogued on data.public.lu |
| [athome.lu](#luxembourg-lu) | lu | homes: links that carry the drawn area | link in use (2026-12-08); listings on our map not built | terms not read |
| [ČSÚ Census 2021 open data](#czechia-cz) | cz | our "Economic hardship" index, education and employment, per municipality and city borough | in use (2026-12-08) | CC BY 4.0; yes |
| [Index sociálního vyloučení 2025 (MMR)](#czechia-cz) | cz | index candidate; a check on ours (Spearman −0.38 over all municipalities, −0.55 over those of 5,000 adults or more) | not used as the measure: municipality only, 0 or 1 point for 41% of municipalities | not read |
| [RÚIAN shapefile exports (ČÚZK)](#czechia-cz) | cz | zone shapes: municipalities, and the boroughs of the eight split cities | in use (2026-12-08) | CC BY 4.0; yes |
| [RÚIAN address points (ČÚZK)](#czechia-cz) | cz | address points, postcode points, the held-out answer key | in use (2026-12-08) | CC BY 4.0; yes |
| [Oběhy GTFS from the national timetable register (CIS JŘ)](#czechia-cz) | cz | public transport: every train, and the register's buses, trolleybuses and trams | in use (2026-12-08); rebuild after the mid-December timetable change | none stated by obehy.cz; CC0-1.0 as catalogued by Transitous |
| [PID; IDS JMK; IDZK; Olomouc and Plzeň](#czechia-cz) | cz | public transport: the integrated systems left out of the bus register's file | in use (2026-12-08) | PID "CC BY", no version; IDS JMK CC BY (data.brno.cz); IDZK, Olomouc, Plzeň: not stated |
| [Sreality.cz](#czechia-cz) | cz | homes to rent and to buy (listings service), and box links | in use (listings 0.10.0) | terms not read; the rung 2 decision |
| [Bezrealitky.cz; Reality.iDNES.cz](#czechia-cz) | cz | homes | not used: no box or drawn area found in their searches | not read |
| [Statistics Canada Census Profile 2021, dissemination areas](#ontario-ca-on) | ca, ca-on | income, education and employment per dissemination area (until 2026-12-08 also our own "Economic hardship" index, now replaced) | in use (2026-12-08) | Statistics Canada Open Licence; credited as it asks |
| [Canadian Index of Multiple Deprivation 2021](#ontario-ca-on) | ca, ca-on (every province) | the neighbourhood measure: its four dimensions from the province's regional layer, ranked within the province, each with a caution; and the zone shapes | in use (2026-12-08, Andrew's rule: use the published index) | Open Government Licence – Canada (the file); the publication page says Statistics Canada Open Licence; credited |
| [Statistics Canada 2021 boundary file (`lda_000b21a_e.zip`)](#ontario-ca-on) | ca-on | zone shapes | blocked: 403 with a browser check; its ArcGIS layer timed out | not read |
| [National Address Register (Statistics Canada)](#ontario-ca-on) | ca, ca-on | address points, postal code points, the held-out answer key | in use (2026-12-08) | Statistics Canada Open Licence (and the Open Government Licence – Yukon for Yukon's rows); credited as it asks |
| [GeoNames postal codes, `CA_full.csv.zip`](#ontario-ca-on) | ca, ca-on | postal code points the register has no address for (18,538 of 299,797) | in use (2026-12-08) | CC BY 4.0; yes, credited |
| [Mobility Database, Canadian feeds; FlixBus North America](#ontario-ca-on) | ca, ca-on | public transport: a feed per agency (43), each read on its own clock | in use (2026-12-08); Burlington's feed starts in January 2027, Guelph's is inactive | each agency's own terms as catalogued ("not stated" for 24 of the 43), not read one by one; FlixBus ODbL 1.0 as catalogued |
| [Redfin.ca](#ontario-ca-on) | ca, ca-on | homes for sale (listings service; for `ca` one market serves every province: Redfin.ca searches by the drawn shape, checked 2026-12-08) | in use (listings 0.11.0) | terms not read; the rung 2 decision |
| [Kijiji](#ontario-ca-on) | ca-on | homes to rent: a link by point and radius | link in use (2026-12-08); listings on our map not built | terms not read |
| [REALTOR.ca; Zolo, Rentals.ca, Zumper, PadMapper](#ontario-ca-on) | ca-on | homes | refused plain requests (403, or a bot-check page); going round needs the owner's yes | not read |
| [F-EDI 2021, French European Deprivation Index (MapInMed, Anticipe; Santé publique France)](#france-fr) | fr | the neighbourhood measure (`overall`, "Deprivation"), per IRIS, ranked into tenths, with a caution (large households, single parents, foreign nationality, unmarried people) | in use (2026-12-08, Andrew's rule: use the published index) | Licence Ouverte 2.0; yes, credited |
| [INSEE Filosofi 2021 200 m grid; census 2022 IRIS bases](#france-fr) | fr | income, education and employment per IRIS | in use (2026-12-08) | Licence Ouverte 2.0; yes, credited |
| [IGN and INSEE Contours… IRIS 2024](#france-fr) | fr | zone shapes | in use (2026-12-08) | Licence Ouverte 2.0; yes |
| [Base Adresse Nationale](#france-fr) | fr | address points, postcode points, the held-out answer key | in use (2026-12-08) | Licence Ouverte 2.0; yes |
| [transport.data.gouv.fr GTFS catalogue (259 feeds)](#france-fr) | fr | public transport | in use (2026-12-08) | per dataset: Licence Ouverte 2.0, ODbL, Licence Mobilités, or not stated |
| [Bien'ici](#france-fr) | fr | homes to rent and buy on our map (listings service), and links that carry the drawn area | in use (listings 0.10.0; links 2026-12-08) | terms not read; the rung 2 decision |
| [FDep20 (Cnam, Santé publique France)](#france-fr) | fr | a check on F-EDI (communes only) | not used | none stated |
| [Countries researched on 2026-12-08](#researched-on-2026-12-08-not-yet-shipped) | es, ca, dk, de, hk, it, pt, ch, at, ee, pl, sg, mx, br, cl | every need, per country | researched (Spain built, not shipped) | see section |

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
- **City Finder (2026-12-16):** the middle price of category A sales (ordinary, full price) over the
  twelve whole months before the newest month on file, per town, from 20 sales up, rounded to
  £1,000. Read from the yearly files (`pp-2026.csv`, 93 MB; `pp-2025.csv`, 175 MB) on
  `prod1.publicdata.landregistry.gov.uk`; the older `prod.` address redirects there. Postcodes place
  each sale and aren't published. Showing typical prices is the use the address terms name
  ("residential property price information services").
- **By type of home (2026-12-18):** the same sales split by the register's property type (flat,
  terraced, semi-detached, detached; "other" is left out of the types but stays in the all-types
  figure), each from 20 sales up, in `prices.json`. Of Great Britain's 1,314 towns, 1,136 have at
  least one type: semis 1,080, detached 1,052, terraced 1,039, flats 608. Bedrooms aren't recorded.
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

### GeoNames `cities15000`

- **What:** every populated place in the world of 15,000 or more people, with its point,
  population, country and first-level area (a US state's postal code; `NIR` for Northern Ireland).
- **File:** `https://download.geonames.org/export/dump/cities15000.zip` (3.4 MB, tab-separated).
  CC BY 4.0 (the export's readme.txt, checked on 2026-12-09).
- **Used for:** the targets of `hah plausible` (`docs/TESTING.md`, "Plausibility"). A region's
  biggest towns are searched from with the real engine, and the answers are compared. It is a
  list kept apart from every build, so a region can't pass by leaving its towns out.
- **Snapshot:** `engine/plausible/towns.json`, 31,766 towns as `[name, lon, lat, population,
  country, admin1]`. It skips districts of a city (`PPLX`) and historical places. Made by
  `pipeline/scripts/make_plausible_towns.py`. It's in the repo so CI calls nothing but
  data.homearea.info.
- **Limits:**
  - Some points sit on a park or a hill (Montréal: Mount Royal). For transit, the search starts
    from the busiest 500 m of stops within 3 km.
  - Boroughs carry their own population (Brooklyn), so a town within 15 km of a bigger one is
    skipped.
- **Status:** test only since 2026-12-09. Nothing from it is published.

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
cached under `transit/<region>/` in the data cache. The Mobility Database catalogue and every
feed taken from it (with the US agencies' own feeds and Flix's) is downloaded again when the
cached copy is older than 7 days, falling back to the cached copy if that fails (`Feed.max_age_days`,
since 2026-12-09: before then a feed was read as first downloaded, forever, and Tulsa's build had
no buses although its feed was current). Other regions' feeds are still read as cached: some are
made from another file and cached under its URL (Victoria, EMT Madrid, Hong Kong's trams), and
Luxembourg's URL is an API page; each needs its own way to refresh. Andrew's decision (2026-12-06): the address
rule applies to timetables (any publicly reachable feed, terms recorded, credited; no logins or
getting round blocks).

| Region | Feed | Licence and terms | Numbers (2026-12-15 timetables) |
|---|---|---|---|
| nl | **OVapi** `https://gtfs.ovapi.nl/nl/gtfs-nl.zip` (295 MB, daily; every Dutch operator: NS and international trains, buses, trams, metros, ferries) | `licenses.txt`: CC0 1.0 except shapes (ODbL) and the two fare tables (CC BY-NC-ND), which we don't read. README: "You are free to use this data, but there is no service level agreement… nor are you allowed to say you represent or impersonate any of the transit agencies." Send an identifying User-Agent | 272,728 connections: bus 240,553, rail 6,504, metro 4,583, tram 20,765, ferry 323. Calendar to 2027-12-11 |
| gb | **BODS** `https://data.bus-data.dft.gov.uk/timetable/download/gtfs-file/all/` (2.2 GB, rebuilt daily; downloads without signing in) | OGL v3 | 1,694,255 connections. **Covers all of GB, not just England** (checked 2026-12-06): Scotland (127 operators, CalMac's ferries, Glasgow Subway, Edinburgh Trams) and Wales come through Traveline; London Underground, DLR, Tramlink, Thames Clippers and the cable car are in it. Not in it: the Overground and the Elizabeth line (National Rail) |
| gb | **planarnetwork/gb-transit** `gtfs-national-rail-only.zip` (26 MB, nightly from GitHub releases) | built from the Rail Delivery Group's DTD timetable ("Rail Settlement Plan data licence"); the site says only "Timetable data is supplied under licence". Andrew accepted it (2026-12-06). The "national rail only" variant leaves out the Tube and buses BODS has | 31,349 connections (rail, with the Overground and Elizabeth line). Calendar 2026-12-06 to 2027-03-06 |
| gb (later) | Rail Data Marketplace **NWR Schedule** (Network Rail CIF) via UK2GTFS | OGL v3 ("may be made freely available or otherwise distributed"). Needs a free account: Andrew registered 2026-12-06 (approval up to 3 working days) | to replace planar's feed. RDG's "Timetable – Full Refresh" (research only) and Darwin Timetable Files (internal use) are not publishable |
| us-* | **Mobility Database** catalogue `https://files.mobilitydatabase.org/feeds_v2.csv`; each feed from its mirror `files.mobilitydatabase.org/mdb-N/latest.zip` (no key, even for feeds whose own URL needs one) | per feed; most agencies state none. BART: "non-exclusive, limited and revocable rights to use, reproduce, and redistribute BART Data". 511 SF Bay feeds: the 511 terms. Amtrak (`mdb-11`): no licence; released after a FOIA request | `us_feeds` takes every active feed whose box touches the state's: SC 21 feeds, 26k connections; NC 59, 78k; TX 43, 201k; NY 169, 684k (subway 54k, rail 5k incl. Metro-North, LIRR, NJ Transit); CA 159, 314k. A feed with no stops or a broken file is skipped and logged (3 of ~450) |
| us-* | **Agencies' own feeds** where the catalogue's copy is stale (`PUBLISHER_FEEDS` in `regions/us_state.py`, since 2026-12-09): MCTS Milwaukee `kamino.mcts.org/gtfs/google_transit.zip`, IndyGo `realtime.indygo.net/InfoPoint/gtfs-zip.ashx`, Sun Tran Tucson `GTFS-RT.suntran.com/TMGTFSRealTimeWebService/Static/SunTranGTFS.zip`, PSTA St. Petersburg `psta.net/latest/google_transit.zip`, Rock Region METRO Little Rock `gtfs.rrmetro.cadavl.com/RRMETRO/GTFS/GTFS_RRMETRO.zip`, WRTA Worcester `gtfs.wrta.cadavl.com/WRTA/GTFS/GTFS_WRTA.zip`, GTA Greensboro `trackmygta.com/gtfs`, FAX Fresno `gis4u.fresno.gov/downloads/zip/fax_gtfs.zip` (not reachable from the Mac on 2026-12-09); and, stale at the publisher too, read on the nearest Tuesday inside their dates: MARTA `itsmarta.com/google_transit_feed/google_transit.zip` (to 2026-12-11), Mountain Metro Colorado Springs `coloradosprings.gov/document/googletransit.zip` (to 2026-10-24), Omaha Metro `ometro.com/wp-content/uploads/GTFSRT/google_transit.zip` (to 2026-12-12; replaces `mdb-2261`) | **MCTS** (https://www.ridemcts.com/policies/developer-terms, read 2026-12-09): a "non-exclusive, limited and revocable license to reproduce, display, perform, redistribute and otherwise use" the data, on conditions: every representation says the product "is not sponsored or operated by MTS or MCTS", gives the date the data was last updated and the date it is valid through; no MCTS marks or logos. Met by `Feed.credit`: the app's credits line names MCTS with both dates and the statement. The others: none stated on the publishers' pages found (Sun Tran's developer page was a 404) | Found by `hah plausible` (2026-12-09: Milwaukee, Indianapolis, Tucson, St. Petersburg, Little Rock, Worcester, Greensboro, Fresno, Atlanta, Colorado Springs and Omaha with no service). Each catalogue entry is `inactive` (Omaha's is active but ends 2026-12-12), its mirror copy stale; Transitland's atlas (`transitland-atlas`, `static_current`) had each agency's current URL. Departures 07:00-09:00 within 1.5 km of the city's busiest stops, on each feed's day: MCTS 1,832, WRTA 1,054, IndyGo 1,014, Sun Tran 843, GTA 759, PSTA 473, Rock Region 440 |
| us-* | **Flix** `https://gtfs.gis.flix.tech/gtfs_generic_us.zip` (FlixBus and Greyhound, 45 MB, daily) | ODbL 1.0 as Transitland and others catalogue it; Flix states none. Its agency time zone is UTC (the step converts); routes are filed as buses (marked coaches) | only 5–55 connections a state in the morning window, so "Intercity bus" isn't offered on its own; they count in "any public transit" |
| gb (alternative) | FlixBus GB `gtfs.gis.flix.tech/gtfs_generic_gb.zip` | ODbL as catalogued | not used: BODS has coaches (2,935 connections) |

Checked and left as they are (2026-12-09), from the plausibility check's list: the feeds serving Columbus GA, Boise, Fort Wayne, Lexington, Norfolk and Virginia Beach, the Tri-Cities and Tampa are current and run little service near the centre (60-430 departures 07:00-09:00). Orlando's LYNX and Huntsville's Orbit time only their timepoints (90% and 92% of stops untimed): `read_feed` times the others between them since 2026-12-09 (as GTFS says), where it used to drop them. Tulsa's feed is current: the build had read an old cached copy. Zaragoza (2026-12-11): the national access point's file (`nap.transportes.gob.es`, dataset 975 "Transporte urbano de Zaragoza", file 1176, Avanza Grupo; the Ministry's open-data licence, commercial use allowed, `/licencia-datos`) is byte for byte the Mobility Database's `mdb-2773`. Avanza's buses are in its calendar.txt only to 2026-10-05, the tram (calendar_dates.txt) to 2026-12-31, so on 2026-12-15 only the tram ran (1,149 connections). `mdb-2773` is read on a Tuesday inside its calendar.txt dates (`Feed.weekday_by_calendar`: 2026-09-29, 19,048 connections, 17,899 by bus) until Avanza publishes the next; `mdb-2801`, the tram alone, is no longer read twice. The NAP's API (`/api/Fichero/download/{ficheroId}`, an `ApiKey` header) needs a free account: Andrew's key is `SPAIN_NAP_GOB_KEY` in home-area-helper/.envrc, unused while the mirror keeps up.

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

### Global Human Settlement Layer

- **What:** the European Commission Joint Research Centre's R2023A grids for 2025: settlement
  classes at 1 km (GHS-SMOD, V2-0) and population at 1 km and 100 m (GHS-POP, V1-0), worldwide.
- **Where:** read in windows over HTTP from the JRC's public AWS bucket (`jrc-ghsl`), never
  downloaded whole (the 100 m population file is 5.7 GB); Great Britain takes 16 s. The same files
  are on the JRC's own server (`jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL`).
- **Licence:** CC BY 4.0, from the `copyright.txt` beside the data (read 2026-12-16): credit, and
  say what was changed. `towns.json` and the manifest carry the credit.
- **Tested (2026-12-16/17):** the published idea of a town (every cell of class 21 and up, joined)
  puts London, Slough, Reading and Stevenage in one, and Amsterdam with Rotterdam, so joined areas
  are split between the OSM towns inside. Leaving class 21 out instead (tried first) works in Great
  Britain and the Netherlands but loses American suburbs: Charleston and Charlotte came out at a
  quarter of their size. With it, against the census (median of the towns sampled): Great Britain
  1.09 (London 0.94, Peterborough 0.91, Woking 0.84, Stockport 1.43), California 1.05, South
  Carolina 1.05, the Netherlands 1.11. Widest misses are where a city's official line is drawn
  tightly (Spartanburg 2.06) or water cuts it up (Charleston 0.28: its western half counts with
  its own suburbs).
- **Refresh:** a new release every few years; change the two URLs in `pipeline/hah/cities/towns.py`.

### Broadband for City Finder

- **Ofcom Connected Nations 2026** (July 2026 data, published 2026-12-01): "Fixed broadband
  coverage", 32 MB, from the "Data downloads 2026" page. The site answers scripts with 403; its
  check passes by itself in an ordinary browser, so a session with Playwright's Chrome can fetch it
  (done 2026-12-17). Cached as `broadband/gb/202607-fixed-broadband-coverage.zip` and kept in S3.
  New data each spring and December: download, push, change `OFCOM` in `hah/cities/extras.py`.
  **By postcode and output area it gives gigabit availability, not full fibre**; full fibre is only
  by council, which would give every town in a county the same figure. So the criterion is
  "Gigabit broadband" and says it includes cable. Terms (Ofcom's copyright page, read 2026-12-17):
  may be reproduced free of charge, accurately, acknowledged as Ofcom copyright with its title.
- **FCC National Broadband Map** (US): the summary by place needs an API token from a free account
  (401 without one); the site refuses scripted page reads. Not in use yet.
- **Ookla open tiles**: CC BY-NC-SA, speeds people measured rather than what can be bought. Not used.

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
Income domain counts MSD's income-tested benefits per 1,000 people, not tax credits (income: kept).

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

**CSO Census 2022 Small Area Population Statistics (SAPS): adopted; since 2026-12-08 for
education and employment only.** (What follows is the first build's own index, retired the same
day for Pobal's: below.)
Central Statistics Office
(`https://www.cso.ie/en/census/census2022/census2022smallareapopulationstatistics/`). One file,
`https://www.cso.ie/en/media/csoie/census/census2022/SAPS_2022_Small_Area_UR_171024.csv`
(39.6 MB, 795 columns of counts, 18,919 Small Areas and a national row). Licence: CC BY 4.0 as
data.gov.ie lists the CSO's datasets; the CSO's own copyright page returned 404 on the day, so
its wording is unread. homearea.info's former "Economic hardship" index was five rates,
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

**Pobal HP Deprivation Index 2022: adopted as the measure (2026-12-08, Andrew's rule).** The
index people know (Pobal; Trutz Haase and Jonathan Pratschke). Until that afternoon it was only
fetched to validate our own index (Spearman 0.916); then Andrew: "if there's a public
deprivation index dataset which can be used, we should use it. It's not our decision to make
re. what characteristics are acceptable to include". **Where:** Pobal serves the Small Area
scores only in its own public ArcGIS layer, item `9e0e876cb65d420b91ef60aa07669e33` (owner
PobalMaps, public, no token;
`https://services8.arcgis.com/AF8wcIoCeDo33LsM/arcgis/rest/services/PobalHPDeprivationIndexSmallArea2022/FeatureServer/84`).
The build reads it through Pobal's open-data hub's CSV export,
`https://datadownload-pobal.hub.arcgis.com/api/download/v1/items/9e0e876cb65d420b91ef60aa07669e33/csv?layers=84`
(redirects to a hub.arcgis.com export; 3.76 MB, 18,919 rows; cached as
`ie/pobal-hp-2022-small-areas.csv`). The hub's catalogue doesn't list the item: its 18 items stop
at Electoral Division, County, LDC and SICAP lot. **Terms (checked 2026-12-08):** the Small Area
item states none (`licenseInfo`, `accessInformation` and `description` are empty; the hub's API
says `license: none`). Pobal's ED item for 2022 says "licensed under a Creative Commons
Attribution 4.0 International license (CC-BY 4.0), except where otherwise stated", and
data.gov.ie lists the ED dataset as CC BY 4.0. A February 2024 INOU bulletin quoting Pobal's
launch says "at Small Area level on license with authors". pobal.ie timed out on the day (read
through archive.org); haase.ie did not answer. **Used as a publicly served file, credited to
Pobal with the authors named: Andrew to confirm, or to ask Pobal (pobalmaps@pobal.ie).**
**Fields:** `small_area_id` (equals `SA_PUB2022` and SAPS's `GEOGID` for all 18,919),
`pobal_hp_index_2022` (the relative score: mean about 0, -56.14 to 29.37; higher is more
affluent), `pobal_hp_description_2022` (Pobal's bands: under -30 extremely disadvantaged, then
very disadvantaged, disadvantaged, marginally below and above average, affluent, very affluent,
over 30 extremely affluent; no Small Area is extremely affluent in 2022), population, and seven
of the ten ingredients. **Ingredients** (Pobal's 2022 briefing, table 1): ten Census measures in
three dimensions (demographic vitality, social class composition, labour market situation): age
dependency, population change, low education, high education, professional and managerial,
persons per room, lone parents, low-skilled, male unemployment, female unemployment. Age
dependency (age) and lone parents (family status) are protected characteristics, so the filter
carries a caution: "This score counts lone parents and the share of children and older people
among its measures. Use it to understand an area, not to rule people out." **How it is used:**
`zones/ie.py`; the score is ranked into tenths among the Small Areas (10 the most affluent),
`overall` "Deprivation", featured; every Small Area has one (18,919). **Validation:** Spearman of
Pobal's score with our old own index 0.916 (18,899), with the SAPS education indicator 0.893
(18,887), with the unemployment indicator 0.736 (18,906). Our own index is retired; `education`
and `employment` stay as plain Census figures.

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

**Homes: Daft, then PropertyPal, in the listings service (listings 0.12.0, 2026-12-08).** Andrew's
rule, the same day: getting round a block on a portal "is always a 'yes' from me, as long as
we're not doing anything which could harm the underlying service, and as long as we ensure we
strictly self-impose reasonable, low volume rate limits against those underlying services, so even
if our site gets attacked/spammed by someone malicious, we aren't handing on any high volume
scraping/spammy traffic to any underlying data source." The ladder:
- **1 API:** none open to us. Daft's documented API (`https://api.daft.ie/doc/v3/`) gives keys
  to advertisers through an account manager, and filters by named areas and counties only.
- **2 Scraped: Daft's app gateway, in use** (`listings/hah_listings/adapters/daft.py`).
  `POST https://gateway.daft.ie/old/v1/listings` with the Android app's headers (`brand: daft`,
  `platform: android`, `version: 9.8.1`), curl_cffi as Chrome: **200 from the Mac with no proxy**
  (2026-12-08), and 200 through ProxyEmpire with an Irish IP. The website's own endpoint
  (`/api/v2/ads/listings`, `platform: web`) and its pages answered 403 (Cloudflare "Service
  Unavailable"). The box form (`geoFilter.geoSearchType: MAP_SEARCH`) is ignored by this endpoint
  (it answered all 3,293 rentals in Ireland), so the cell is asked as `POINT_AND_RADIUS` (`rad` in
  metres: 1,000 round central Dublin gave 120 rentals) sorted by `distance`, and homes outside the
  ring are dropped. A page holds at most 50 (asking 100 gave 50); a home is about 40 kB (photos in
  nine sizes), so a page is about 2 MB. Live probe, the cell -6.30 to -6.25, 53.30 to 53.35
  (central Dublin): **for sale 624 in the circle, 25 of the first 49 inside the cell (date order);
  to rent 569 in the circle, 44 of the first 50, all inside the cell (distance order)**. A
  dense Dublin cell is `truncated` at 100 homes. Fields: price text ("€2,000 per month", "From
  €2,395 per month" for a block let by a Private Rental Sector landlord, whose units give the
  range), bedrooms, bathrooms, type, floor area, BER, date listed, photo on `media.daft.ie`.
  Rent.ie and Property.ie (Daft's owner) and MyHome.ie were not needed.
  **PropertyPal** (see Northern Ireland) is the second source: it lists the Republic too, and a
  lookup goes to it when Daft is paused or its budget is spent.
- **Limits (both sources, hard, across all visitors):** Daft `budget_daft` 150 lookups a day, at
  most 2 requests each (`daft_max_pages`), so at most 300 requests a day; `pace_daft_s` 4 s
  (jittered) between lookups and between a lookup's pages, so about 15 a minute at the very most.
  Answers are cached 12 h (a day's budget covers 150 cells per channel). A spent budget or a
  refusal (breaker: 1 h, 6 h, 24 h) is the service's usual "can't fetch homes right now".
  Transports: direct, then ProxyEmpire (Irish IP; `transports_daft`). Firecrawl can't send a POST.
- **3 Area links:** none found. No URL form on Daft or MyHome is known to carry a drawn shape
  (Daft's API types have only its own stored shape ids). PropertyPal's map link takes a centre
  and zoom (see Northern Ireland), and covers the Republic.
- **4 Apology:** the fallback when both sources are down. Daft's known URLs take its own area
  slugs, not coordinates. Terms: Daft's robots.txt on the gateway is a 404; the site's own was
  behind the same check.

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

**Homes: PropertyPal in the listings service (listings 0.12.0, 2026-12-08)**, under Andrew's rule
of the same day on getting round blocks (quoted under Ireland). The ladder:
- **1 API:** none found. Daft's partner API has a `ni` country value, but its keys are for
  advertisers.
- **2 Scraped: PropertyPal's map API, in use** (`listings/hah_listings/adapters/propertypal.py`).
  The site's pages and static files answer a Cloudflare challenge (403) to curl_cffi as Safari or
  Chrome; through ProxyEmpire with a UK IP they answered 200, which is how its JavaScript was read.
  The map asks `GET https://web.p.propertypal.app/v4/search-map/properties?category=residential
  &saleType=sale|rent&currency=GBP&q=&format=geoJson&north=&south=&east=&west=&zoom=18` (the site
  reaches it as `/_wapi/…`) with a header `X-API-Signature`, the HMAC-SHA256 of the whole URL keyed
  with the `integrityKey` in its `_app` bundle (a constant every browser receives; if it changes,
  answers turn 401, the breaker pauses the source, and `HAH_LISTINGS_PROPERTYPAL_KEY` takes the
  new one). **This API answered 200 from the Mac with no proxy**, and through ProxyEmpire (UK IP;
  one SSL error from the proxy first). Each marker is a point with its homes; at zoom 18 a cell's
  homes are almost all apart (a few "2 properties" clusters are counted as `truncated`). Homes with
  no point of their own are stacked at the town's middle (central Belfast held homes from BT3, BT5
  and BT8): **a marker whose homes are in different postcode districts is left out**. Live probe,
  the cell -5.95 to -5.90, 54.55 to 54.60 (central Belfast): **for sale 221 homes, to rent 222**
  (one request each, about 900 kB). Fields: price with its currency and how often a rent is paid,
  bedrooms (from "2 Bed Ground Floor Apartment"), bathrooms, style (type), date listed, status
  (sale agreed and let agreed are left out), photo on `media.propertypal.com`. No floor area.
  PropertyPal's `llms.txt` asks agents not to use its map endpoints or internal APIs, or to build
  a property database: we ask one cell at a time, on a visitor's request, under the limits below,
  and keep nothing beyond the 7-day cache. PropertyNews was not needed.
- **Limits (hard, across all visitors):** `budget_propertypal` 150 lookups a day, one request
  each (150 requests a day at most); `pace_propertypal_s` 4 s (jittered) between lookups, about
  15 a minute at the very most; answers cached 12 h. A spent budget or a refusal is the usual
  "can't fetch homes right now". Transports: direct, then ProxyEmpire (UK IP;
  `transports_propertypal`).
- **3 Area links:** none that carry a drawn shape. PropertyPal's draw tool posts the shape to
  `/search-map/polygons` and gets stored polygon ids back, so a shape can't be written into a
  link by us. **Its map takes a centre and zoom:** `https://www.propertypal.com/map/property-for-sale/northern-ireland?region={lat},{lng},{zoom}`
  (and `/map/property-to-rent/…`), read by its map page (`region` split into lat, lng, zoom: seen
  in `pages/map-*.js`); the page loaded 200 through a UK proxy (its map is drawn in the browser).
  Rightmove and OnTheMarket take Great Britain's drawn-area links but list almost nothing here.
- **4 Apology:** the fallback when PropertyPal is down, with the map link above.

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

### Australia (`au`)

The six states, the Northern Territory and the ACT as one region, in a box
(`[112.9, -43.8, 153.7, -9.1]`; `pipeline/hah/regions/au.py`). The research suggested one region
per state; the owner's rule is whole countries, so it is one. The north edge is at 9.1°S, not
10°S, because thirteen inhabited SA1s in the Torres Strait lie north of 10°S (Boigu, Saibai, the
Murray Islands). Lord Howe, Norfolk, Christmas and the Cocos Islands are outside.

**Census 2021 General Community Profile DataPack, SA1: adopted; since 2026-12-08 for `income`
(G02) and `employment` (G43) only.** (What follows is the first build's own "Economic hardship"
index, retired the same day for SEIFA's IRSD: below.) Australian Bureau of Statistics:
`https://www.abs.gov.au/census/find-census-data/datapacks/download/2021_GCP_SA1_for_AUS_short-header.zip`
(382 MB; 119 CSVs, 2.35 GB unzipped). Licence: CC BY 4.0, from the licence readme inside the zip.
Tables G01, G02, G33, G34 and G43 are read. Six measures, none a protected characteristic:
median weekly household income (its logarithm), households on under $650 a week, unemployment,
people aged 15 and over who left school before Year 12, people aged 15 and over without a
bachelor's degree or higher, and households without a motor vehicle. Each is clipped to its 1st
to 99th percentile, standardised, turned so that higher is better off and averaged with equal
weights; the score is ranked across Australia into tenths, 10 the least hardship
(`pipeline/hah/zones/au.py`). An SA1 is scored if it has at least 20 people, at least five of the
six measures, and a score from the ABS on some SEIFA index (the ABS's own exclusions): 59,295
SA1s. That is 126 fewer than SEIFA's 59,421: 13 in the other territories, 51 with under 20
people, 62 with fewer than five measures. `income` is the median weekly household income and
`employment` the unemployment rate, each ranked into tenths (59,295 and 59,237 SA1s).
**Validation:** Spearman 0.90 against SEIFA's IRSAD score over the 59,234 SA1s that have both
(the US index got 0.85 against SVI theme 1). Each measure alone against IRSAD: income 0.84, no
degree 0.83, left school early 0.78, low income 0.63, unemployment 0.46, no vehicle 0.23. **Left
out on purpose:** everything on disability, family or household type, marital status, age,
Indigenous status, birthplace, ancestry, language and religion, and renting from a housing
authority (a stand-in for income source). **Tried and dropped:** the DataPack's "average people
per bedroom", its only crowding figure at SA1: it rises with children in a household, so it
measures family size, and it ran the wrong way against every other measure (with it the
correlation was 0.87). **What the index can't avoid:** household income and leaving school early
both follow age, and "under $650 a week" is not adjusted for household size (there is no
equivalised income at SA1), so it picks up single pensioners. Few cars pulls the inner cities'
figure down. Rent or mortgage stress and internet access are not in the 2021 SA1 DataPack, and
no national small-area crime or health figures exist (crime is per state police force).

**SEIFA 2021 at SA1: the IRSD adopted as the measure (2026-12-08, Andrew's rule), the Index of
Education and Occupation as `education`; IRSAD and IER not used.** Australian Bureau of Statistics, Socio-Economic Indexes for Areas 2021
(released 27 April 2023): one workbook, `Statistical Area Level 1, Indexes, SEIFA 2021.xlsx`
(24 MB; the URL is in `zones/au.py`). Licence: CC BY 4.0, as the ABS's copyright page states for
its website. 59,421 SA1s have at least one score (a median of 409 people each). **Until the
afternoon of 2026-12-08 the broad indexes were rejected** because each single score has
protected characteristics among its ingredients; then Andrew: "if there's a public deprivation
index dataset which can be used, we should use it. It's not our decision to make re. what
characteristics are acceptable to include". **Ingredients** (ABS technical paper 2021,
"Construction of the indexes", checked 2026-12-08): the IRSD's 15 variables are INC_LOW,
CHILDJOBLESS, NOYR12ORHIGHER, LOWRENT, UNEMPLOYED, OCC_LABOUR, DISABILITYU70, ONEPARENT,
OVERCROWD, OCC_DRIVERS, SEPDIVORCED, NOEDU, OCC_SERVICE_L, NOCAR, ENGLISHPOOR. Protected among
them: DISABILITYU70 (people under 70 who need assistance with core activities), ONEPARENT,
SEPDIVORCED and ENGLISHPOOR. IRSAD (23 variables) has the first three of those; IER (14) has
ONEPARENT and LONE (lone-person households); the IEO (8) has none. **How it is used**
(`zones/au.py`): `overall` "Socio-economic disadvantage" is the IRSD's national decile as
published (59,280 SA1s, 59,268 in the states and mainland territories; decile 1 the most
disadvantaged, this project's way round), featured, with the caution "This score counts
disability, one-parent families, separation and divorce, and poor English among its measures.
Use it to understand an area, not to rule people out." `education` is the IEO's decile as
published (59,397 zones have it). A zone is any SA1 the ABS scored (59,408). **Validation**
(Spearman of the IRSD score, 2026-12-08): with our old own index 0.89 (59,234), median household
income 0.83 (59,280), the unemployment rate -0.57 (59,230), IEO 0.79, IRSAD 0.94, IER 0.79.
**IRSAD not used:** it ranks within 0.94 of the IRSD and adds only the advantaged end, which
income and the IEO already show. **IER not used:** income, rent, tenure and household type,
0.78 with median household income, which is here as a plain figure. SEIFA 2026 is not out.

**Boundaries: ASGS Edition 3 (2021) SA1s, adopted.** Australian Bureau of Statistics,
`SA1_2021_AUST_SHP_GDA2020.zip` (100.6 MB; the URL is in `zones/au.py`). CC BY 4.0. 61,845
features, 61,791 with a shape, in GDA2020 (EPSG:7844), which is used as WGS84 (within about
1.8 m); simplified to about 2 m (120 MB as GeoJSON lines in the cache). Every scored SA1 found
its boundary. SA1s have no names, so a zone is called by its SA2 (a suburb or district). The
other territories (codes starting 9: Jervis Bay, Christmas, Cocos and Norfolk Islands) are left
out. Lord Howe Island's one SA1 is outside the box; its zone is still written.

**Addresses: G-NAF, adopted.** The Geocoded National Address File, Geoscape Australia, on
data.gov.au (`https://data.gov.au/data/dataset/geocoded-national-address-file-g-naf`),
quarterly. The file's name changes every quarter, so the current one is found through
data.gov.au's CKAN API: the November 2026 release, `g-naf_nov26_allstates_gda2020_psv_121.zip`
(1.73 GB; 7.85 GB unzipped), pipe-separated tables per state. **Licence as read:** the "Open
G-NAF End User Licence Agreement": CC BY 4.0 terms plus one restriction (not to be used to
compile addresses for sending mail without checking them against another source). Credited as
it asks: "G-NAF © Geoscape Australia licensed by the Commonwealth of Australia under the Open
Geo-coded National Address File (G-NAF) End User Licence Agreement." The `openaddresses` schema
reads one file, so `pipeline/scripts/make_gnaf_csv.py` makes it (`au/gnaf-addresses.csv`,
634 MB, in 4 min 16 s, peak memory 1.7 GB), reading the tables straight from the zip:
principal addresses, not retired, with a street number and a confidence of 0 or more, one row
per number per street (of "1/12", "2/12" and "12 King Street", the building's own row if there
is one, else the first flat's). Addresses with only a lot number are dropped; ranges are
written "12-14"; the street type is spelled out ("George Street"). 10,550,777 rows from 15.1
million principal addresses (293,102 are ranges):

| State | Rows written |
|---|---|
| New South Wales | 3,006,187 |
| Victoria | 2,886,967 |
| Queensland | 2,086,290 |
| Western Australia | 1,214,177 |
| South Australia | 854,126 |
| Tasmania | 283,697 |
| Australian Capital Territory | 144,896 |
| Northern Territory | 71,880 |
| Other territories | 2,557 |

**Held out of the index for the search answer key:** postcodes 7250 (Launceston, Tasmania's
second city: 23,098 points) and 2671 (West Wyalong and the villages round it, rural New South
Wales: 2,695): 25,793 points held out, 10,522,388 indexed. The CSV is made by a script and its
source address is a web page, so the region's geocode step stops with a message when the CSV is
missing (a plain fetch would save the page under the CSV's name). Not fetched: "G-NAF Core"
(one flat table, on Geoscape's own site).

**Postcodes: from G-NAF.** Four digits after the suburb and state ("Newtown NSW 2042"); the
Northern Territory's start with 0 ("0800"), so they are kept as text. Each is put at the middle
(median) of its G-NAF addresses, the held-out postcodes' included: 2,639 (`au/gnaf-postcodes.csv`,
80 kB; the ABS's postal areas number 2,644). **Fallback, not needed:** GeoNames' `AU.zip` (CC BY
4.0; 3,170 distinct postcodes, one point per locality), read only if the G-NAF CSV is missing.

**Timetables: each state's own feed, adopted; no national feed exists.** All without a key.
Licences as their publishers' pages or catalogue entries say:

| State | Feed | Licence as read | Connections, 07:00 to 09:00 |
|---|---|---|---|
| New South Wales | Transport for NSW "Timetables Complete GTFS", every operator in the state (`opendata.transport.nsw.gov.au`, the CKAN download; 277 MB) | "Creative Commons Attribution" | 362,037 (bus 351,398, rail 6,132, tram 2,254, metro 1,685, ferry 462, coach 106) |
| Victoria | Transport Victoria "GTFS Schedule" (`opendata.transport.vic.gov.au`; 276 MB): a zip of eight zips, one per kind of service, unpacked into `transit/au/vic-N.zip` | CC BY 4.0 | metropolitan buses 134,991, trams 28,473, metropolitan trains 7,233, regional buses 4,100, regional trains 569, regional coaches 372, SkyBus 128 |
| Queensland | Translink: South East Queensland (`https://gtfsrt.api.translink.com.au/GTFS/SEQ_GTFS.zip`) and 18 regional feeds on the same host (`<CODE>_GTFS.zip`) | CC BY 4.0 (read on data.qld.gov.au) | South East Queensland 82,701 (bus 78,379, rail 2,996, tram 956, ferry 370); the 18 regional feeds 10,157 together (Townsville 2,772, Cairns 2,345, Toowoomba 1,510, Rockhampton–Yeppoon 1,212) |
| Western Australia | Transperth (`transperth.wa.gov.au`; 28.5 MB) | Transperth's spatial data terms: page not read | 118,118 (bus 115,413, rail 2,690, ferry 15) |
| South Australia | Adelaide Metro (`gtfs.adelaidemetro.com.au`; 17.9 MB) | not stated | 57,240 (bus 55,037, rail 1,241, tram 960, ferry 2) |
| Tasmania | Metro Tasmania: Hobart, Launceston, Burnie (`metrotas.com.au`, one file each) | not stated | Launceston 2,855; Burnie 1,075; **Hobart none** |
| Northern Territory | Darwin's buses (`dipl.nt.gov.au`; 1.4 MB) | terms page not read | 2,877 |
| ACT | Canberra light rail, from the Mobility Database (`mdb-935`) | CC BY 4.0 | 560 |
| small | SkyBus Melbourne and Hobart, Byron Bay Express, Bruny Island ferry, from the Mobility Database | not stated | 127; 14; 1; 7 |

Built for Tuesday 2026-12-15 (37 of the 39 feeds with dates cover it): 813,635 connections (bus
756,547, tram 33,203, rail 13,628, metro 8,918, ferry 861, coach 478), 135,198 stops, 33,013
trips. **Each feed is read on its own clock.** The region has no single time zone (five
different offsets on the mainland in summer), so `timezone=None` and "arrive by 09:00" is local
time in every state. Modes: bus, coach, "Train, metro & tram" and any public transport; ferries
count only under the last. Melbourne's suburban trains are GTFS route type 400, which is filed
as metro. New South Wales' feed includes 8,572 school bus routes (type 712), counted as buses.
**Missing: Hobart's buses.** Metro Tasmania's Hobart file ended on 2026-10-03 (the Mobility
Database marks it inactive), and the state's GTFS page (`transport.tas.gov.au`) answered 403 to
a scripted request, so we stopped; the feed stays listed for when it is renewed. **Missing:
Canberra's buses.** Transport Canberra's feed
(`https://transport.api.act.gov.au/gtfs/data/gtfs/v2/gtfs.zip`) answers 401: it needs an API
key. Nothing on the day: Victoria's interstate feed (The Overland to Adelaide, not daily) and
Translink's Warwick feed. **Rejected:** Translink's `SEQ_SCH_GTFS.zip` (school services only).
The Mobility Database's catalogue has 119 Australian rows, 32 of them active schedule feeds; the
providers read from their publishers above are skipped in it.

**Coaches: no long-distance feed.** No feed was found for Greyhound or Firefly, and
`http://gtfs.gis.flix.tech/gtfs_generic_au.zip` answers 403: FlixBus has none for Australia.
The coach mode holds the coaches inside the state feeds (New South Wales 106, Victoria 372).

**OpenStreetMap: Geofabrik's Australia extract.** `australia-oceania/australia` (981 MB).
Geofabrik has no state extracts for Australia. Admin levels as read from the extract and set in
the code: 2 is "Australia" (the home area), 4 the states and territories, 6 the local government
areas. The state is shown after a place name, in full ("Richmond, Victoria": there is a
Richmond in five states). The manifest's country names include the states and territories and
their abbreviations (NSW, VIC, QLD, WA, SA, TAS, ACT, NT), so "12 King Street, Newtown NSW 2042"
reads as street, suburb, state, postcode. Road profile `au` (km/h: motorways 110, open roads
100, built-up 50; implied limits `au:urban` 50, `au:rural` 100, `au:motorway` 110, `au:school`
40). Western Australia's and the Northern Territory's rural default is 110, which one profile
can't hold. English, the number before the street, kilometres. **A fix found here and applied
to every region:** a city mapped in OpenStreetMap both as a point and as its whole outline kept
the outline's middle, which for Sydney is Greater Sydney's, 40 km west, and carried the larger
population, so "Sydney" went there. The point now wins (`_PlaceHandler` in
`pipeline/hah/geocode.py`). The box holds Papua New Guinea's south coast, Port Moresby included;
the basemap is cut to Australia's outline and the extract is Australia's alone, so none of it is
in the map, the roads or the search.

**Homes: on our own map from view.com.au, for renting and buying, and its box links as well.**
The ladder, as tried on 2026-12-08:
- **1 API:** none open to us. Domain's API (`developer.domain.com.au`) has a residential
  listings search with coordinates, but sign-up asks for a corporate email address and its
  packages are added once agreed with an account manager: it needs an approved account. No
  public listings API from realestate.com.au was found (not researched further).
- **2 Scraped: view.com.au, shipped for renting and buying** (listings 0.9.0, deployed;
  `listings/hah_listings/adapters/viewau.py`). view.com.au (formerly realestateview) is a
  national portal, smaller than the two big ones (a search of all New South Wales found 14,603
  rentals). Its map search page,
  `https://view.com.au/for-rent/?topLeft=<north>,<west>&bottomRight=<south>,<east>` (and
  `/for-sale/`), answers plain requests (no key, no cookie); the homes are in the page's
  `__NEXT_DATA__`: each with its own coordinates, address, price words, bedrooms, bathrooms, car
  spaces, type, plot size and a photo on `view.com.au/viewstatic/images/`. A box, not a polygon,
  so homes outside the drawn area are dropped by the service. **One request a lookup, and the
  first 200 homes of a cell**: the page holds no more (`page=2` returns the same 200 and `size`
  is ignored), so a busier cell is marked as cut short (the Sydney inner-west cell probed: 515
  to rent, 358 for sale). 300 lookups a day. **Rents are per week**, as Australia quotes them,
  and stay per week. `priceFrom`, `priceTo`, bedrooms as a folder in the path (`/2-bedrooms/`)
  and `exactBeds=1` took. Probed that day: 6 requests, 3 to 5 s apart, all 200. Terms not read;
  the rung 2 decision. Getting round a refusal is not approved: a 403 or 429 pauses the source.
  **The others refused a plain request, and we stopped at each:** realestate.com.au 429 (a
  Kasada bot check), Domain 403 (Akamai), Allhomes 403, Homely 403 and rent.com.au 403
  (Cloudflare), Flatmates 429, property.com.au 429. realestate.com.au and Domain are where most
  Australian homes are listed; adapters for them need the owner's yes (not yet asked).
- **3 Area links:** none found (`portals=[]`). No portal link carries a drawn area: view.com.au
  takes a box only, and the two big portals could not be read.
- **4 Rough links: view.com.au box links, for renting and buying** (`home_links`):
  `https://view.com.au/for-rent/?topLeft={north},{west}&bottomRight={south},{east}` (and
  `/for-sale/`): the north-west corner, then the south-east, latitude first. Verified with one
  request each over central Brisbane: 463 homes to rent and 692 for sale, every listing and map
  pin returned inside the box. Leads for Domain (`startloc`, `endloc`) and realestate.com.au
  (`boundingBox`) are from memory and unverified: not set.

### Finland (`fi`)

The mainland and Åland as one region: the country plus 25 km, as a ring of 46 corners (box
`[18.93, 59.42, 32.23, 70.46]`; `pipeline/hah/regions/fi.py`), because Finland's rectangle holds
a lot of Sweden, Russia and Estonia. Natural Earth keeps Åland as a country of its own, so the
ring is made from the two joined.

**Paavo postal code area statistics 2026: adopted, as the ingredients of our own index
(`overall`), with `income`, `education` and `employment` beside it.** Statistics Finland
(Tilastokeskus): the layer `postialue:pno_tilasto_2026` of its WFS
(`https://geo.stat.fi/geoserver/postialue/wfs`, asked for as GeoJSON with `srsName=EPSG:4326`;
25.0 MB, no key, one request). Licence as read on Statistics Finland's terms of use page:
"Statistics Finland's open data materials and public content of the web service are covered by
the Creative Commons Attribution 4.0 International licence" (CC BY 4.0); credit "Source:
Statistics Finland".
Each of the 3,018 postcode areas of January 2026 has its polygon and 104 figures, for 31
December 2024 (workplaces apart); `-1` marks a suppressed figure (fewer than 30 inhabitants).
The next edition is due in January 2027. **Finland publishes no index of deprivation for small
areas** (none was found), so homearea.info makes its own, the way the US one is made
(`zones/fi.py`, `index.combine`): five measures, each standardised across the areas, turned so
that higher is better and averaged with equal weights; an area needs four of the five. The
measures: the median disposable income of inhabitants aged 18 or over (`hr_mtu`); households in
the lowest income class, the lowest two tenths nationally by income per consumption unit, as a
share of households (`tr_pi_tul / tr_kuty`); the unemployed as a share of the labour force
(`pt_tyott / (pt_tyoll + pt_tyott)`); adults with basic education only
(`ko_perus / ko_ika18y`); and adults without a degree
(`1 - (ko_al_kork + ko_yl_kork) / ko_ika18y`). The household figure was taken over the personal
one (`hr_pi_tul`), which counts students and partners without earnings as poor. A rate is
worked out only over 30 people or households or more, Paavo's own threshold for publishing.
The score is ranked into tenths, 10 the least hardship. The label is "Economic hardship" and
the help text says it is not an official index. Median income, basic education only and
unemployment are also indicators on their own. **2,817 areas are written** (99.9% of the
population: 5,551,305 of 5,557,765); the 201 left out are 17 with nobody living in them, 74
with every figure suppressed, and the rest with fewer than four measures (the largest has 65
inhabitants). **Protected characteristics:** nothing about age, sex, household type, language
or origin is read: not the age and sex structure, pensioners, children or the households' life
stage, and not the student count (not protected, but it would mark student districts as poor).
Paavo has no figure for language, nationality, origin, religion or disability. A test watches
which columns the reader touches. Kept, borderline: education falls with age across a
population, so the two education measures lean a little against areas with many old people.
**Why postcode areas, and how coarse they are:** they are the only open small-area statistics
(see the grid below). Half of the areas have fewer than 435 inhabitants, but most people live
in big ones: 58% in areas of more than 5,000 people, 26% in areas of more than 10,000 (the
largest has 31,156), and Helsinki's 84 areas have a median of about 7,600. In the cities one
figure covers a whole district; the note under the scale says so. **Ranked by area, not by
people:** most areas are small rural ones, so the cities sit high (41 of Helsinki's 83 scored
areas are in the top tenth and 3 in the bottom two), and "the top 10%" covers far more than a
tenth of the people. Student districts rank low on income (Hervanta in Tampere is 1), and
nothing corrects for it. There is no published index to validate ours against.

**Grid database (Ruututietokanta; 250 m, 1 km and 5 km cells): rejected.** Statistics Finland
(`https://stat.fi/fi/palvelut/tilastodatapalvelut/paikkatietoaineistot/ruututietokanta`). The
same kinds of figure per cell, and the real answer for the cities, but paid ("Maksullinen"),
downloaded with a username and password, and its basic licences forbid passing data on. **The
open population grid: not used.** `https://geo.stat.fi/geoserver/vaestoruutu/wfs`: population,
sex and three age bands per 1 km cell, nothing about hardship. Not checked: the Helsinki
region's own small-area statistics, Eurostat's 1 km census grid.

**Boundaries: the same Paavo layer, adopted.** The polygons come with the figures (cut at the
coastline; the server reprojects them from EPSG:3067), so there is no second file. CC BY 4.0.
An area shows its Finnish name (`nimi`: "Taka-Töölö"); the Swedish one (`namn`) is not
carried. They are statistical postcode areas, drawn from buildings' postcodes: a building near
an edge can have a different postcode from the area it is drawn in (Statistics Finland's user
manual).

**Addresses: OpenStreetMap alone; Syke's Ryhti register not used yet.** The open register is
the Built Environment Information System's building addresses (Ryhti), run by the Finnish
Environment Institute (Syke): `https://paikkatiedot.ymparisto.fi/geoserver/ryhti_building/wfs`,
layer `ryhti_building:open_address`, 3,877,163 points with Finnish and Swedish street names,
postcode and post town. Licence as catalogued on avoindata.suomi.fi: "The open data content of
the dataset is part of SYKE's open data (CC BY 4.0)". It has no bulk file: it is a paged service
in projected coordinates (about 39 pages of 100,000 rows, about 1 GB of CSV, about 40 minutes),
one point per building, so a converter has to come first: a later job. Until then the build
indexes OpenStreetMap's addresses (1,098,852 on 227,815 streets). **Nothing is held out**, so
addresses are not scored (`ACCURACY.md`). The Digital and Population Data Services Agency's
(DVV) older file ended on 14.3.2025; a frozen copy (3,931,654 rows, extracted 3.2.2025) is on
`nic.funet.fi`, a possible answer key. Not used: OpenAddresses' `fi/countrywide-fi` and `-sv`
(the same Syke data; downloads need its account); the National Land Survey's services (401
without a key).

**Postcodes: a point inside each Paavo polygon, adopted.** Five digits, written before the post
town ("00100 Helsinki"). 3,018 points, one per postcode area (00100 at 24.9293, 60.1722), from
the same file as the zones (CC BY 4.0). Paavo has only the codes of areas with buildings people
live in, so PO-box and company codes ("00102 Eduskunta") are not found. **GeoNames `FI.zip`:
not used.** `https://download.geonames.org/export/zip/FI.zip` (CC BY 4.0): 3,576 rows, 592 of
them codes Paavo lacks, but Åland is in a separate file (`AX.zip`, 37 rows) and 34 of Paavo's
codes are missing from it. Posti's weekly files (`https://www.posti.fi/webpcode/`) list every
code with its names in both languages and no coordinates; their terms could not be read.

**Timetables: Fintraffic's national GTFS dump, adopted, alone.**
`https://mobility.mobility-database.fintraffic.fi/static/finland_gtfs.zip` (516 MB, rebuilt
daily, no key), compiled from the national access point. Licence as stated on its index page:
"CCBY4.0" (CC BY 4.0). 246 agencies from 184 source feeds: VR's trains, HSL, Föli (Turku),
Nysse (Tampere), the Waltti cities, OnniBus, FlixBus, ferries. Its stop times are 2.6 GB
unpacked. Built for Tuesday 2026-12-15: 262,154 connections arriving 07:00 to 09:00 (bus
249,383, tram 8,439, metro 1,940, rail 1,715, ferry 677), 52,501 stops, 10,706 trips. **Checked
for double counting**, since the dump merges 184 feeds: of 59,351 trips running that day, 85
are exact repeats of another (same stops, same times), almost all inside one small operator's
own data; HSL, Föli, Nysse and VR each appear once. The rail figure was checked against
Digitraffic's own passenger feed for the same day and window: 213 trains there, 208 here. The
feed files OnniBus, Matkahuolto's operators and FlixBus as ordinary buses (route type 3), so
they ride as buses and there is no coach mode. **Not used:** the operators' own feeds and the
Mobility Database's 20 Finnish schedule feeds (the big operators' own, which the dump already
holds: reading both would count them twice; the two lists were not matched feed by feed);
Digitraffic's rail feed (`https://rata.digitraffic.fi/api/v1/trains/gtfs-passenger.zip`: the
same trains; it answers 406 without `Accept-Encoding: gzip`; licence not read); Matkahuolto's
national file (403); Digitransit's routing data (401 without a key).
`https://gtfs.gis.flix.tech/gtfs_generic_fi.zip` answers 403: FlixBus has no feed of its own
for Finland.

**OpenStreetMap: Geofabrik's Finland extract.** `europe/finland` (780 MB; Åland is inside it).
Admin levels as set in the code: 2 is "Suomi / Finland" (the home area, checked on relation
54224; level 3 would not do, since it splits the mainland from Åland), 4 the regions
(maakunnat), 8 the municipalities, which is what is shown after a place name ("Kallio,
Helsinki"). Road profile `fi` (km/h: built-up 50, outside 80, with trunk 90, secondary 70 and
tertiary 60; motorways 100, the winter figure, since they are signed 120 in summer and 100 in
winter and the timetables are December's; implied limits `fi:urban` 50, `fi:rural` 80,
`fi:trunk` 100, `fi:motorway` 100). The 50 and 80 are from the OSM wiki's table of default
limits; the motorway figures are from general knowledge, not read from a source. Language `fi`
(`LANGUAGES` in `app/src/geocode.ts`): the number follows the street ("Mannerheimintie 30"),
and streets are recognised by their ending, Finnish (`-katu`, `-tie`, `-kuja`, `-polku`,
`-raitti`, `-kaari`, `-rinne` and the rest of the list) and Swedish (`-gatan`, `-vägen`,
`-gränden`, `-stigen` and others). Counted on a 100,000-row sample of the Ryhti register
(41,813 distinct Finnish street names, 10,088 Swedish): `-tie` 62%, `-katu` 9%, `-kuja` 8%,
`-polku` 4%; `-vägen` 52%, `-gränden` or `-gränd` 10%, `-gatan` 9%. Endings that towns share
(`-mäki`, `-saari`, `-niemi`, `-järvi`, `-lahti`, `-kylä`) are left out. **Swedish names are a
known gap:** only `name`, `name:en` and a few other name tags are indexed, so the Swedish name
of a Finnish place ("Helsingfors", "Åbo") does not find the city, and a street in a bilingual
municipality is found under the name OpenStreetMap gives it. **The basemap is cut to Finland's
own outline, with Åland, and split into two files by zoom** (the manifest's `basemap.more`): to
z12 310 MB, z13 alone 253 MB.

**Homes: to rent and for sale on our own map from Oikotie; no link of any kind.** The ladder,
as tried on 2026-12-08:
- **1 API:** none open to us. Oikotie documents one (`https://docs.asunnot.oikotie.fi/`), with
  keys for real estate companies only ("The api is not available for private users"), and it
  returns a broker's own listings, not a search of the market. No public API was found for
  Etuovi or Vuokraovi.
- **2 Scraped: Oikotie, shipped for renting and buying** (listings 0.9.0, deployed;
  `listings/hah_listings/adapters/oikotie.py`; the manifest's `listings.source` is `oikotie`).
  Oikotie Asunnot (`asunnot.oikotie.fi`) is the largest Finnish portal by its own count (51,997
  homes for sale and 27,943 to rent that day). Its search page carries three tokens in meta
  tags, which go as headers on `GET /api/search` (`cardType` 100 for sale, 101 to rent): JSON,
  no key, no cookie, each home with its own coordinates, address, price, rooms, floor area and
  photos on `cdn.asunnot.oikotie.fi`. **It takes no box or polygon**, only its own place ids,
  so a lookup searches by postcode: up to 8 postcodes whose point is within 1 km of the cell's
  box, nearest first, and the homes are placed by Oikotie's own coordinates and kept if they
  are inside the drawn area. The postcode points are the region's own published ones
  (`geocode/pc/` on data.homearea.info), so **it works only once `fi` is published**. Each
  postcode's id costs one small request the first time. Pages of 200, two a lookup (400 homes),
  200 lookups a day. A large postcode area whose point is further off than 1 km is missed; when
  the cap of 8 leaves out a postcode whose point is inside the area, the answer is marked as
  cut short. Probed that day: a search of Helsinki by municipality, 7,779 for sale; postcode
  00250 to rent, 119 found and 119 returned, all with coordinates; two postcodes in one
  request, 274 as 200 and then 74; `price[max]` and `roomCount[]` obeyed (31 homes). All
  answered 200. Listings count rooms ("2h" is two rooms and a kitchen), so a home's bedrooms
  are its rooms less one. Its `robots.txt` disallows `/api*`; terms not read; the rung 2
  decision. The page sets a bot-check vendor's cookie (DataDome); nothing was challenged.
  Getting round a refusal is not approved: a 403 or 429 pauses the source. **Etuovi and
  Vuokraovi (Alma Media): not used.** Both answered a plain request for a municipality's page
  (Vuokraovi: 4,577 rentals in Helsinki, 30 a page, each with coordinates; Etuovi: 7,109 for
  sale); Etuovi's map search looks to take a box, unverified. Not probed: Tori,
  Kiinteistömaailma, the landlords' own sites (Lumo, SATO), Jokakoti.
- **3 Area links:** none verified (`portals=[]`). No Finnish portal was found to take a drawn
  area in a link; their map views were not opened in a browser.
- **4 Rough links:** none (`home_links=[]`). No link that takes a box or a point was verified
  either: Oikotie's links take its own place ids, Etuovi's and Vuokraovi's a municipality's
  name (`https://www.vuokraovi.com/vuokra-asunnot/helsinki`), and `roughLink` has no
  placeholder for either. So if the listings service fails, the apology has no links.

### Sweden (`se`)

The country plus 25 km, as a ring of 48 corners (box `[10.58, 55.0, 24.88, 69.42]`;
`pipeline/hah/regions/se.py`), because Sweden's rectangle holds much of Norway and Finland.
Gotland and Öland are inside; so is the Danish shore of the Øresund (Copenhagen), with roads and
places from the Swedish extract's margin only and no neighbourhood figure.

**SCB's socio-economic index, worked out per DeSO: adopted.** Statistiska centralbyrån
(Statistics Sweden) publishes a "Socioekonomiskt index" (table `TAB6586`, the measure behind the
Segregationsbarometern) for 3,363 RegSO areas: the mean of three percentages (low economic
standard; pre-secondary education only; social assistance for ten months or more, or unemployed
for over six), higher being worse. We make the same index for the 6,160 DeSO 2025 areas (232 to
3,041 people, a median of 1,657) from SCB's DeSO tables for 2024 (`zones/se.py`): `TAB6685` (low
economic standard, all ages: SCB's own figure), `TAB6534` (pre-secondary education only, among
everyone aged 25 to 65) and, as a stand-in for the third, the unemployed as a share of people
aged 20 to 65 (`TAB6680`), because SCB publishes nothing per DeSO on the length of social
assistance or unemployment. The formula is SCB's, (V1 + V2 + V3) / 3, then ranked into tenths, 10
the lowest score (the best conditions). API:
`https://statistikdatabasen.scb.se/api/v2/tables/<table>/data?…&codelist[Region]=vs_DeSO2025&outputFormat=csv`
(no key; ISO-8859-1; 150,000 cells a request, 30 calls per 10 seconds). Licence, from
`https://www.scb.se/vara-tjanster/oppna-data/`: CC0 ("Vi använder licensen CC0 för dessa data");
SCB suggests "Källa: SCB". 6,160 zones written of 6,160: every area has all three ingredients.
Scores run from 0.8 to 43.8, a median of 7.4. Four indicators: `overall` ("Socio-economic
conditions"), `income` (V1), `education` (V2), all featured, and `employment` (the stand-in,
worded as plain unemployment). Overall, education and employment have 616 areas in every tenth;
**income is lumpy** (332 to 779 a tenth), because V1 is published in whole percentages (71
distinct values) and equal values share a tenth. No ingredient is a protected characteristic.
Only "all ages" and "both sexes, 20 to 65" are requested, and the reader ignores any other row.
The reference year is 2024 for all three: `TAB6534` and `TAB6680` also have 2025, `TAB6685`
does not, and from 2025 SCB adds random noise to counts. A DeSO has no name, so each shows its
RegSO's ("Rinkeby", "Djursholm södra"); several DeSO share one. No crime, health or housing
figure was found at this level in SCB's catalogue.

**The official index per RegSO (`TAB6586`): used as the check only.** Exact, but the areas are
twice the size (3,363, about 3,100 people each), with no finer domains. The DeSO figures, added
up to RegSO weighted by population, against the published index for 2024
(`zones_se.compare_with_official()` repeats it on the cached files):

| | Pearson | Spearman | Mean difference (points) | RegSO compared |
|---|---|---|---|---|
| The index made here against the published one | 0.997 | 0.997 | 0.56 | 3,362 |
| V1, low economic standard | 0.9997 | | 0.20 | 3,363 |
| V2, pre-secondary education only | 0.997 | | 0.32 | 3,363 |
| V3, the stand-in (unemployed / population 20 to 65) | 0.92 | 0.87 | 1.73 | 3,362 |

One RegSO (`2523R011`) has no published figure. The stand-in is the weak part on its own, but it
is a third of the index and moves with the other two. The published index runs from 1.2 to 38.2,
a median of 7.45. It is the fallback if the DeSO version is not wanted.

**Other stand-ins for the third ingredient: measured the same way, rejected.** The share of
adults with any social assistance in the year (`TAB6683`, component 170; 0.92 Pearson and 0.83
Spearman against the official V3) is suppressed in 690 of the 6,160 DeSO and comes in whole
percentages (24 distinct values). Unemployed over the labour force (0.92 and 0.88) is slightly
worse on the whole index than over the population. The share with labour-market support
(`TAB6683`, component 110; 0.87 and 0.82) is worse. Not employed over the population (0.75 and
0.79) counts students and the retired. Unemployed plus social assistance (0.95 and 0.90) needs
the suppressed table.

**Not read (protected characteristics).** SCB's DeSO tables by Swedish or foreign background,
region of birth, citizenship, age, civil status and household type (`TAB6571`, `TAB6572`,
`TAB6569`, `TAB6574`, `TAB6570`, `TAB6568`), `TAB5723`, `TAB5741`, and Ohälsotalet (`TAB5751`,
sickness and disability benefit days).

**Boundaries: SCB's DeSO 2025, adopted.** SCB's open geodata
(`https://www.scb.se/vara-tjanster/oppna-data/oppna-geodata/demografiska-statistikomraden-deso/`),
CC0. WFS `https://geodata.scb.se/geoserver/stat/wfs` (its capabilities give fees and access
constraints as "NONE"), layer `stat:DeSO_2025` as a GeoPackage (41.8 MB, EPSG:3006, reprojected
by `ogr2ogr`; about 2.5 minutes: the server is slow). 6,160 polygons, joined on `desokod` (the
table's code less its `_DeSO2025` suffix). Names from `stat:RegSO_2025` as a CSV of `regsokod`
and `regsonamn` (166 kB, no shapes); Malmö's 91 RegSO are published as "RegSO-Lindängen" and the
prefix is dropped. **The polygons run over lakes and out to sea**, and nothing in the zones
build clips them to land.

**Addresses: OpenStreetMap alone; Lantmäteriet's register not used.** Lantmäteriet's
"Belägenhetsadress Nedladdning, vektor" is free ("Avgift: Nej") and marked `CC-BY-4.0` in its
public STAC catalogue (`https://api.lantmateriet.se/stac-vektor/v1/collections`: 290 files, one
per municipality, 324.7 MB), but it needs a Geotorget account and a legal review of the applicant
("Juridisk prövning: Ja"), and its files answer 401 without one. So it is not read. OpenStreetMap
has 1,010,072 objects with a house number in Sweden (taginfo, data to 2026-11-30), about 27% of
some 3.7 million addresses (that total is from a search, not counted); the build indexes 998,484
of them. **Nothing is held out**: there is no register outside the index to hold out, so
addresses are not scored (`ACCURACY.md`). Not read: OpenAddresses' 18 municipal sources
(Stockholm, Göteborg, Malmö, Uppsala and others; downloads need its account). Overture has no
addresses for Sweden (it is not in its attribution list).

**Postcodes: GeoNames `SE.zip`, adopted.** `https://download.geonames.org/export/zip/SE.zip`
(96.6 kB), CC BY 4.0. Five digits, written "123 45" before the town. 18,887 codes, all in the
build, but only 1,613 distinct points: a code sits at its town's point (1,141 Stockholm codes
share one), so **a postcode finds the town, not the street**. No open national file was found:
PostNord's is not open and Lantmäteriet's addresses need the account above. Better points would
come from OpenStreetMap's `addr:postcode` (564,205 objects), not done.

**Timetables: GTFS Sverige 2, adopted.** Samtrafiken i Sverige AB, through Trafiklab
(`https://www.trafiklab.se/api/gtfs-datasets/gtfs-sverige-2/`). Licence as read there: CC0 1.0.
`https://api.resrobot.se/gtfs/sweden.zip` (72.0 MB) answers without a key, although Trafiklab's
page documents `?key=`; the Mobility Database keeps the same file
(`https://files.mobilitydatabase.org/mdb-2661/latest.zip`, `GTFS_MIRROR` in `regions/se.py`; not
wired in as an automatic fallback). 75 agencies: SJ, SL, Västtrafik, Skånetrafiken, every county
operator, Mälartåg, Öresundståg, FlixBus, ferries. Stop areas, not platforms; no shapes. Built
for Tuesday 2026-12-15: 412,380 connections arriving 07:00 to 09:00 (bus 387,762, tram 12,537,
metro 5,833, rail 5,581, ferry 667), 43,540 stops, 24,485 trips. The rail figure was checked
against the feed: 6,369 rail departures in the window (SL's commuter trains 2,606, Skånetrafiken
836, Västtrafik 751, Öresundståg 452, Mälartåg 352, SJ 300, and the rest), which fits. The
transit step leaves out 2,015 trips of route type 1501 (taxi: on-demand services). The feed
files express coaches and FlixBus as buses (types 700 and 702), so they ride as buses and there
is no coach mode. `https://gtfs.gis.flix.tech/gtfs_generic_se.zip` answers 403: FlixBus has no
feed of its own for Sweden.

**GTFS Sweden 3 and GTFS Regional: not used.** `opendata.samtrafiken.se` answers 403 without a
key ("This API cannot be called with an empty API key"; keys are free with a Trafiklab account).
The Mobility Database has keyless copies (`mdb-2939`, GTFS Sweden 3, 970.6 MB: platforms and
more detail, not inspected). Its other Swedish feeds are each one operator's part of the
national feed and would count it twice, so its catalogue is not read.

**OpenStreetMap: Geofabrik's Sweden extract.** `europe/sweden` (1,077 MB). Admin levels as set in
the code: 2 is "Sverige" (the home area), 4 the län (county, 21), which is shown after a place
name, 7 the kommun (290); 6 is sameby (Sámi villages), not for search. Road profile `se` (km/h:
motorways 110, built-up 50, and by class outside towns: trunk 90, primary 80, secondary 70,
tertiary 60; Sweden's base speed outside built-up areas is 70; implied limits `se:urban` 50,
`se:rural` 70, `se:trunk` 90, `se:motorway` 110). Language `sv` (`LANGUAGES` in
`app/src/geocode.ts`): the number follows the street ("Storgatan 1"), and streets are recognised
by their ending (`-gatan`, `-vägen`, `-stigen`, `-gränd`, `-torget`, `-allén`, `-backen` and the
rest of the list); the list is from general knowledge, not counted in the data. Place endings
(`-torp`, `-by`, `-berg`, `-vik`, `-holm`) are left out. **The basemap is cut to Sweden's own
outline and split into three files by zoom** (to z11, z12 alone, z13 alone: the manifest's
`basemap.more`): 310 MB, 269 MB and 412 MB.

**Homes: rentals on our own map from HomeQ; nothing for buying.** The ladder, as tried on
2026-12-08:
- **1 API:** none open to us. Booli's API answers (403, "Request must contain callerId, unique,
  time and hash"): it needs a registered caller id, and whether new ones are issued is unknown.
  HomeQ's documented API (`https://api.homeq.se/api-docs/`) gives keys to landlords only.
- **2 Scraped: HomeQ, shipped for renting** (listings 0.9.0, deployed;
  `listings/hah_listings/adapters/homeq.py`; the manifest's `listings.channels` is `rent`
  alone). HomeQ is where landlords list first-hand rental flats. The search behind its website,
  `POST https://api.homeq.se/api/v3/search` with the drawn area's box as `geo_bounds`, answers
  plain requests with JSON (no key, no cookie): each flat with its own coordinates, address,
  rent, rooms, floor area and photos on `media.homeq.se`. A box, not a polygon, so homes outside
  the drawn area are dropped by the service. Pages of 200, two a lookup (400 homes), 300 lookups
  a day. Probed that day: a Stockholm box 132 hits; a box over Göteborg 289, as 200 and then 89;
  `min_rent`, `max_rent`, `min_room` and `max_room` obeyed (27 homes, exactly our own reading of
  the unfiltered pages). All answered 200. Listings count rooms, so a flat's bedrooms are its
  rooms less one. Terms not read; the rung 2 decision. Getting round a refusal is not approved:
  a 403 or 429 pauses the source. **For sale: not built.** Hemnet (the dominant portal) and
  Booli answered the first plain request with a Cloudflare challenge (403), and we stopped;
  getting round that needs the owner's yes (not yet asked). Qasa (Blocket Bostad, second-hand
  rentals) answered 429 ("Vercel Security Checkpoint"). Noted, not built: Bostadsförmedlingen i
  Stockholm (`https://bostad.stockholm.se/AllaAnnonser/`, 491 listings with coordinates as JSON;
  Stockholm county's rental queue only).
- **3 Area links:** none found (`portals=[]`). No Swedish portal was seen to take a drawn shape;
  Hemnet and Booli could not be read.
- **4 Rough links: a HomeQ box link, for renting** (`home_links`):
  `https://www.homeq.se/search?min_lat={south}&max_lat={north}&min_lng={west}&max_lng={east}`.
  Read in the page's own code, which takes the four from the query or the hash and needs no
  `zoom`; not opened in a browser. **Buying has nothing**: no link to Hemnet or Booli is
  verified (third-party notes give `location_ids[]` and `areaIds`, their own place ids).
- **Others:** Bovision (a smaller portal, for sale and to rent) has server-rendered pages by
  place with coordinates; `geoLat`, `geoLon` and `maxDistanceMeters` in the URL were ignored
  (one test). Bostadsportal (rentals) is by city only, with no coordinates seen. Not probed:
  Boneo, the big brokers' own sites, Boplats Göteborg, Boplats Syd.

### Iceland (`isl`)

The island with Vestmannaeyjar and Grímsey in a box (`[-24.7, 63.2, -13.3, 66.7]`;
`pipeline/hah/regions/isl.py`). The id is `isl` because `is` is a Python keyword; the site's
address is `/is`.

**Statistics Iceland's 2021 census by smásvæði: adopted, as the ingredients of our own index.**
Iceland publishes no index of deprivation (searched in English and Icelandic). Hagstofa Íslands'
register-based census of 1 January 2021 is published for 205 smásvæði ("minor statistical output
areas": 821 to 3,166 people, a median of 1,700). Three PC-Axis files, one GET each, no key:
`https://px.hagstofa.is/pxen/Resources/PX/Databases/Ibuar/manntal/2021/<folder>/<TABLE>.px`
(`6_tekjurheimila/CEN1604` income, 56 kB; `4_vinnumarkadur/CEN1402` activity, 113 kB;
`3_menntun/CEN1304` attainment, 134 kB; ISO-8859-15). The PX-Web API answered 429 to every call
for about ten minutes during research; the file route never refused, so the pipeline uses it.
Licence, from `https://statice.is/publications/open-data-access`: content "may be reused,
copied, and shared in any format or medium for any purpose as long as Statistics Iceland is
credited as the author in accordance with the Creative Commons Attribution 4.0 International (CC
BY 4.0) license", and "If statistics from Statistics Iceland are altered in any way, the
institution should not be credited as the source for the changes made to the data": so the
inputs are credited and the index is called ours. The index (`zones/isl.py`): income (the mean
equivalised household income, and the share of households in the national lowest fifth),
employment (registered unemployment, unemployed over employed plus unemployed, ages 16 to 74)
and education (basic education only, and a degree, among people of 25 and over), each
standardised, the three averaged with equal weights and ranked into tenths, 10 the least
hardship. 205 of 205 areas written; each tenth has 20 or 21. Four indicators: `overall`
("Economic hardship"), `income`, `education`, all featured, and `employment`. Across the areas
(lowest, median, highest): mean equivalised monthly income 490,631, 686,043 and 1,205,000 ISK;
households in the lowest fifth 8.2%, 18.7%, 42.4%; unemployment 1.0%, 6.2%, 43.3%; basic
education only 7.8%, 28.7%, 51.4%; a degree 13.2%, 34.3%, 65.5%. Each domain's score against the
overall: income 0.87, employment 0.73, education 0.71. The splits by sex and age are read as
denominators only, and a test changes every split cell to show the ranks don't move. **Limits:**
the census date is in the first pandemic winter, so unemployment is high where tourism is
(Suðurnes, central Reykjavík, Vík and the south coast), and those places are likely ranked lower
than they would be today: the employment help text says so and `employment` is not featured.
And 205 areas is few: outside the capital region a whole town or district is one area, which the
coverage note says. Area names are Statistics Iceland's Icelandic labels with their serial
("Reykjavík: Vesturbær norður - 0101").

**Other census tables: not read, or not used.** Protected characteristics or proxies for them:
age and sex (CEN1104), immigrants and background (CEN1204, CEN1410), family and household type
(CEN1501, CEN1502, CEN1510, CEN1515), households with no adult in work (CEN1612, which counts
people on disability pension). Tenure (CEN1608) is left out: three in four households own, and
renting marks the centre, students and the newly arrived more than hardship. Cars (CEN1616): in
central Reykjavík no car is a choice. Overcrowding (CEN1707) follows household size. CEN1603,
income by tenth for the 42 talningarsvæði, is too coarse (about 8,500 people each). **Crime:**
Statistics Iceland's WFS has crime layers per region only (9 features): not usable. No health
figure was found below the eight regions.

**Boundaries: Statistics Iceland's smásvæði 2021, adopted.** One WFS GET from the national
geoserver (5.5 MB of GeoJSON, WGS84 on request, so no GDAL is needed):
`https://gis.is/geoserver/Hagstofan/wfs?service=WFS&version=1.1.0&request=GetFeature&typeName=Hagstofan:smasvaedi_2021&outputFormat=application/json&srsName=EPSG:4326`.
Catalogue record `26cf063e-51b3-459e-afd2-934b55250d48` on `gatt.lmi.is`: "No conditions apply
to access and use"; credited as Statistics Iceland's under its CC BY 4.0 statement. 205
MultiPolygons, joined on `smsv`: all 205 table codes found their boundary (`IS`, the total, and
`s9999`, people who could not be placed, are left out). The polygons are cut at the coast: they
add up to 102,623 km².

**Addresses: Staðfangaskrá (HMS), the national register, adopted.** Húsnæðis- og
mannvirkjastofnun (the Housing and Construction Authority) serves the whole register from its
geoserver as one CSV (38 MB, updated daily, no key):
`https://gis.fasteignaskra.is/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=public:Stadfangaskra&outputFormat=csv`.
Licence, from the catalogue record
(`https://gatt.lmi.is/geonetwork/srv/api/records/%7BA879D973-CA98-49D7-AA50-7BC35047E461%7D`):
the Icelandic government's open licence for public information, modelled on the UK Open
Government Licence v3 (free, perpetual, commercial use; state the source), credited "Byggir á
upplýsingum frá HMS". The old `skra.is` and `fasteignaskra.is` CSV links are dead. 140,094 rows,
one per address point (an entrance, a plot, a farm, a summer house), not per flat; coordinates
already in degrees (`E_HNIT_WGS84`, `N_HNIT_WGS84`). **Icelandic declines street names, and an
address is written in the dative**: the street is "Laugavegur" (`HEITI_NF`: signs, maps,
OpenStreetMap) but the address is "Laugavegi 26" (`HEITI_TGF`: envelopes and most listings), and
people type either. So `pipeline/scripts/make_isl_addresses_csv.py` writes a row for each form
(`isl/stadfangaskra.csv`, 12 MB): 113,003 numbered addresses become 194,395 rows (112,972
nominative, 81,423 dative: the two forms differ on 72% of numbered addresses). 24,278 rows with
no house number (farms, summer houses and plots, which have a name instead) are left out, and
are found only where OpenStreetMap has them as places. Read with the `csv` schema. **Held out of
the index for the search answer key**, by municipality number (`SVFNR`): Akranes (3000, a town
across the bay from Reykjavík; 2,285 addresses, 3,472 rows) and Dalabyggð (3811, rural:
Búðardalur and the farms round it; 312 addresses, 509 rows): 3,981 rows held out, 190,414
indexed. OpenStreetMap carries an import of this register (104,516 objects with a house number
against the register's 115,816 numbered points), so it could not be the answer key itself.
Streets that are only in OpenStreetMap have the nominative alone.

**Postcodes: from the address register; the towns from Byggðastofnun.** Three digits before the
town ("101 Reykjavík"), each put at the middle of its addresses: 175 in the build (101 at
-21.9355, 64.1457; 600, Akureyri, at -18.1012, 65.6766). The register has no town names, so
each postcode's town comes from Byggðastofnun's table (the Regional Development Institute, which
looks after postcodes): WFS layer `byggdastofnun:postnumer` on `gis.natt.is` as a CSV of
`postnumer`, `stadur` and `flokkun_postnumera` (10 kB, 201 rows, 176 codes). Licence, from its
catalogue record (`22e98d21-a86b-4b62-ad58-a6d17703b612`): "Öllum er heimilt að afrita, endurnýta
og birta gögnin að vild", credited "Byggt á gögnum frá Byggðastofnun". Its notes are cut off
("Akureyri, dreifbýli" becomes "Akureyri"). It calls 815 and 816 "Ölfus" where people say
Þorlákshöfn, and 230, 260 and 262 "Reykjanesbær" where many say Keflavík or Njarðvík. Its
polygons (5.8 MB) are not used: they could turn a drawn area into a postcode list for the
for-sale portal below. **GeoNames' `IS.zip`: rejected for the points** (CC BY 4.0; 195 rows but
82 distinct points: 26 codes share one Reykjavík point). It is still the search corpus's source
of place names.

**Timetables: Strætó's feed, adopted.** `https://opendata.straeto.is/data/gtfs/gtfs.zip` (21 MB,
no key; the Mobility Database's only Icelandic feed, `tld-4056`, so its catalogue is not read).
Licence as read on `https://www.straeto.is/en/open-data`: modelled on the UK Open Government
Licence, "a perpetual licence for the permanent use of the information anywhere, free of
charge"; copying, publishing, adapting and commercial use allowed; credit the source. Three
agencies: Strætó (the capital's buses and the country routes it runs: 51 to Selfoss, Vík and
Höfn, 55 to Keflavík airport, 57 between Akureyri and Reykjavík and others), Akureyri's town
buses and Reykjanesbær's. Built for Tuesday 2026-12-15: 12,087 connections arriving 07:00 to
09:00, all bus, 1,213 stops, 525 trips. Checked against the feed: 2,659 trips run that day, 554
of them starting between 05:00 and 08:59, which fits. Modes: bus and any public transport.
**In no feed found:** Ísafjörður's and Vestmannaeyjar's town buses, the ferries (Herjólfur,
Baldur, Hrísey, Grímsey), airport coaches, domestic flights. Iceland has no railway, and FlixBus
doesn't run there (not probed).

**OpenStreetMap: Geofabrik's Iceland extract.** `europe/iceland` (65 MB). Admin levels as counted
in the extract and set in the code: 2 is "Ísland" (the home area), 5 the eight regions
(landshlutar), 6 the 61 municipalities (sveitarfélög), which is what is shown after a place name.
A municipality's name is often not the town's ("Sveitarfélagið Árborg" for Selfoss,
"Akureyrarbær"); register addresses carry the postal town instead. Road profile `is` (km/h: 90
on paved open roads, by class trunk 90, primary 85, secondary 75, tertiary 65; built-up 50;
implied limits `is:urban` 50 and `is:rural` 90). The law (Umferðarlög 77/2019) gives 50 in
built-up areas, 90 on paved roads outside them and 80 on gravel; there are no motorways, in law
or in the extract. Driving takes no account of a road's surface (the 80 on gravel), and the
highland F-roads, closed in winter, are not treated apart. Language `is` (`LANGUAGES` in
`app/src/geocode.ts`): the number follows the street ("Laugavegur 12", "Bragagata 34B"), and
streets are recognised by their ending in the
nominative and the dative (`-gata` and `-götu`, `-vegur` and `-vegi`, `-braut`, `-stígur` and
`-stíg`, `-stræti`, `-tröð`, `-sund`, `-torg`). Those eight are the safe ones, counted in the
register's nominative column (rows): -gata 10,393, -braut 9,793, -vegur 9,278, -stígur 2,129,
-stræti 1,398, -tröð 847, -sund 746, -torg 106. Endings that towns and farms share (`-holt`,
`-tún`, `-hlíð`, `-ás`, `-staðir`, `-nes`, `-vík`) are left out. Search folds ð to d, þ to th and
æ to ae, and drops accents, so "Hafnarfjordur" finds Hafnarfjörður. Basemap to z13.

**Homes: a rough link to Igloo for renting; buying has only the apology.** The ladder, as tried
on 2026-12-08:
- **1 API:** none found. HMS publishes registers of sales and leases, not homes on the market.
- **2 Scraped:** not built (`listings=None`): a later job, renting only. Igloo's own search JSON,
  `https://rent-api.myigloo.is/api/listings/` with `sw_lat`, `sw_lng`, `ne_lat`, `ne_lng`,
  answered plain requests (no key or cookie): a count, and items with price, size, rooms,
  address, coordinates and photos; with `include_locations=true` every match's point. A box
  over central Reykjavík returned 210, the 12 on the page all inside it; 938 listings
  nationwide that day. No polygon parameter was seen. Igloo sells an API product; the endpoint
  is the website's own. Terms not read.
- **3 Area links:** none (`portals=[]`): no Icelandic portal was found to take a polygon.
- **4 Rough links: Igloo, for renting** (`home_links`, a box):
  `https://myigloo.is/listings?sw_lat={south}&sw_lng={west}&ne_lat={north}&ne_lng={east}`. The
  server-rendered page honours the box: one round Akureyri returned 13 homes, all inside it.
  **Buying ships with the apology**: no site takes a box or a point.
- **Others:** fasteignir.visir.is (the biggest for-sale portal reached) searches by postcode
  list only: `/ajaxsearch/getresults?stype=sale&zip=101` returned 563 results as an HTML
  fragment, 25 cards a page, with no coordinates. A link by postcode list is in its script
  (`/search/results/?stype=sale#/?zip=101,105,107`), not opened in a browser and not set: it
  would need the drawn area turned into postcodes. Terms not read. mbl.is/fasteignir answered
  the first request with a Cloudflare challenge (403), and we stopped. leiga.is registers
  leases and has no listings. Not probed: bland.is, Facebook groups, agencies' own sites.

### Luxembourg (`lu`)

The whole country in a box (`[5.59, 49.36, 6.67, 50.27]`: the country and about 10 km round it;
`pipeline/hah/regions/lu.py`). Arlon, Bastogne, Bitburg, Trier's main station and the centre of
Thionville are inside; Metz, Saarbrücken and Liège are not. **The margin has no roads**:
Geofabrik's Luxembourg extract ends just past the border, so roads, places and walkability stop
there, while the basemap and the timetable's cross-border stops reach into it. The Lorraine,
Rheinland-Pfalz, Saarland and Belgium extracts would fill it (not done).

**STATEC's commune tables (lustat): adopted, as the ingredients of our own index.** Luxembourg
publishes nothing socio-economic below the commune, and no current index (see below). Two tables
from STATEC's lustat, each one small CSV by plain GET, no key (the dataflow version must be 1.1):
`https://lustat.statec.lu/rest/data/LU1,DF_C1600,1.1/M030..A?startPeriod=2020&format=csvfilewithlabels`
(the median monthly salary by municipality, 84 kB) and `…/LU1,DF_X026,1.1/C6..A?…` (the
unemployment rate by municipality, from IGSS and ADEM, 529 kB). Licence: CC0 as catalogued on
data.public.lu (`cc-zero`); lustat's own licence page was not read. The latest year with figures
for at least 90 communes is read: 2025 for both, 100 communes each (salary €3,473 to €7,048,
Luxembourg City €6,000; unemployment 2.5% to 10.8%). The index (`zones/lu.py`): the two
standardised, turned so that higher is better, averaged with equal weights and ranked into
tenths among the 100 communes, 10 the least hardship; ten communes in each tenth. Three
indicators, all featured: `overall` ("Economic hardship"), `income` (labelled "Salaries",
because it is a salary: it leaves out pensions, benefits and the self-employed) and
`employment`. It is never called STATEC's. The join is by name, since STATEC's codes are its own
and not LAU2: all 100 match, with one alias ("Redange-sur-Attert" for the boundary file's
"Redange/Attert"), and the build fails if fewer than 98 find both figures. **Limits:** a commune
is the finest area there is, so Luxembourg City (about 130,000 people) is one area, and so is
each southern town: the decile note and every help text say so. STATEC's own caution on the
unemployment table: IGSS and ADEM place people by postcode, some postcodes cross commune
borders, and it "recommends very careful use". The salary table's notes don't say whether a
commune's figure is for people living or working there; the ranking (Niederanven,
Weiler-la-Tour, Schuttrange at the top) reads as residents. Not confirmed from STATEC. No
commune table exists for education, for people on REVIS or for occupations (all 907 lustat
dataflows looked through).

**STATEC's "indice socio-économique par commune" (2017): rejected.** Made with the Ministère de
l'Intérieur for sharing out the communes' funding (press release N° 22-2017, read). One of its
five ingredients is the share of single-parent households (family status), and its values are
published only as a table in a PDF bulletin (Bulletin du STATEC n° 2/2017, not fetched). No
newer edition was found.

**Census 2021 by commune, and finer grids: rejected.** The census tables on lustat are by age,
sex, citizenship, country of birth, marital status and household type: not read. STATEC's 1 km
census grid is on the geoportal as map layers of population and nationality only, with no
income and no file to download. Eurostat's 2021 census grid (566 MB, not downloaded) has no
income either, by its documentation. The Ville de Luxembourg's "Observatoire social" reports are
PDFs for one commune (the one tried answered 503). **Noted, not used:** the Observatoire de
l'Habitat's advertised rents for the capital's 24 quartiers (CC0 on data.public.lu): a housing
cost, not hardship, and using it to split the capital would be a product decision.

**Boundaries: ACT's "Limites administratives du Grand-Duché de Luxembourg", adopted.**
Administration du cadastre et de la topographie, on data.public.lu, CC0, updated monthly.
`https://data.public.lu/fr/datasets/r/39af91a6-9ce4-4c18-8271-313b3ad7c7f5` (the portal's
permalink to `limadmin.geojson`, 1.2 MB). Not a FeatureCollection: one JSON object with a
collection per level; its `communes` collection has 100 MultiPolygons, already WGS84, with
`COMMUNE`, `CANTON` and `LAU2`. 100 of 100 written. The zone's code is the `LAU2`, which is also
the address register's.

**Addresses: ACT's "Adresses géoréférencées (BD-Adresses)", the national register, adopted.**
`https://data.public.lu/fr/datasets/r/5cadc5b8-6a7d-4283-87bc-f9e58dd771f7` (the permalink to
`addresses.csv`, 28 MB, weekly). CC0. Semicolons, UTF-8 with a byte-order mark, WGS84 and LUREF
coordinates; read as published with the `csv` schema. 179,831 rows, 542 localities, 4,201
postcodes; 15 rows have no number. The town is the `localite`, not the commune: it is what an
address is written with. House numbers keep the register's capital letter ("2A"). The
publisher's caveats: a point sits on the parcel or its largest building, not the door; several
addresses can share one; not every address has a position yet. Streets are in one language
each, as the commune registers them. **Held out of the index for the search answer key**, by
LAU2 code: Ettelbruck (0605, a northern town; 2,421 addresses) and Wincrange (0502, rural: 27
villages with Luxembourgish street names; 1,953): 4,374 points held out, 175,442 indexed.
OpenStreetMap has 171,920 objects with a house number in the extract, about 96% of the
register's count, so the held-out communes' addresses are largely in the index from there.

**Postcodes: from the address register.** Four digits, written before the town with the
country's letter ("L-1468 Luxembourg"); the register has the digits alone. Each is put at the
middle of its addresses: 4,200 codes with a point (one of the 4,201 has only a numberless
address). Very fine: 3,019 of the codes cover a single street. **Each is filed twice, as "1468"
and as "L1468"** (8,400 entries in the build), and the pattern is `(?:L[-\s]?)?\d{4}`, so
"L-1468", "L1468" and "1468" are all found: with the digits alone the app did not read the code
out of "L-1468", where it follows a hyphen. Not needed: GeoNames' `LU.zip` (CC BY 4.0; 4,330
codes written "L-4968", 134 of them not in the register).

**Timetables: the national feed, adopted.** "Horaires et arrêts des transport publics (GTFS)",
Administration des transports publics, on data.public.lu; no key. Licence: CC BY as catalogued
there (`cc-by`). The file's name changes every week, so there is no fixed URL: the dataset's API
(`https://data.public.lu/api/1/datasets/horaires-et-arrets-des-transport-publics-gtfs/`) is read
and the newest zip among its resources taken (`gtfs-20261202-20270702.zip`, 20.5 MB). CFL's
trains, Luxtram, the RGTR's national buses, the capital's AVL buses, TICE in the south and the
cross-border lines (Trier, Saarburg, Bastogne) in one feed. Built for Tuesday 2026-12-15: 52,304
connections arriving 07:00 to 09:00 (bus 50,126, tram 1,295, rail 883), 2,745 stops, 3,042
trips. (The published build, 2026-12-09, is read for Tuesday 2027-01-12: 48,053 connections, 2,696
stops.) The rail count looked low and was checked against the feed: 992 rail trips that day,
1,504 of their stop times arriving between 06:00 and 09:00, so 883 is right for five CFL lines.
The feed's agencies say `Europe/Berlin`; the region says `Europe/Luxembourg`: the same clock.
Modes: bus, "Train & tram", any public transport. The Mobility Database's two entries (`mdb-1108`,
`mdb-3132`) are stale copies of this feed, both inactive, so its catalogue is not read.

**FlixBus: no Luxembourg feed.** `gtfs_generic_lu.zip` answers 403. The Europe-wide file has five
stops in the box and could be added as a coach feed; it is not, so there is no coach mode.

**OpenStreetMap: Geofabrik's Luxembourg extract.** `europe/luxembourg` (48 MB). Admin levels as
counted in the extract and set in the code: 2 is "Lëtzebuerg" (the home area: the country's
`name` in OpenStreetMap is Luxembourgish), 6 the 12 cantons, 8 the 100 communes, which is what
is shown after a place name ("Kirchberg, Luxembourg", "Belval, Sanem"). **`country_names` leaves
out "Luxembourg" itself** ("Grand Duchy of Luxembourg", "Grand-Duché de Luxembourg", "LU"): the
capital has the country's name, and "…, Luxembourg" at the end of an address is the city. Road
profile `lu` (km/h: motorways 130, open roads 90, built-up 50; implied limits `lu:urban` 50,
`lu:rural` 90, `lu:motorway` 130). Motorways are 110 in the wet (`maxspeed:conditional`), which
is not read. Language `fr` (`LANGUAGES` in `app/src/geocode.ts`): the number comes first, and a
comma after it ("13, rue Erasme") is read as part of the address. Counted over the register's
8,744 pairs of street and locality: 60.9% start with a French kind of street the `fr` entry
knows (75.9% of addresses). The rest are Luxembourgish, which no language entry covers: a
preposition and a field name (`am` 363, `op` 342, `an` 241, `um` 238) or one word (about 1,500
streets, 20,500 addresses, ending `-strooss`, `-wee`, `-gaass`, `-bierg`, `-pad`). French first
words the entry lacks: `montée` (51), `val` (13), `domaine` (11), `grand-rue` (27). Basemap to
z14.

**Homes: athome.lu links that carry the drawn area; none on our own map yet.** The ladder, as
tried on 2026-12-08:
- **1 API:** none found (not searched in depth).
- **2 Scraped:** not built (`listings=None`): a later job. athome.lu's search pages answered
  plain requests (a desktop browser User-Agent, 11 requests that day, all but one mistyped URL
  200) with the results as JSON in the page (`window.__INITIAL_STATE__`: `search.total`,
  `search.list`, 20 a page; each home with its coordinates, address, price, type, bedrooms,
  floor area and photos). Its `robots.txt` sets `Crawl-delay: 1` and disallows `/search/`, not
  `/srp/`; terms not read. Not tried from hf2.
- **3 Area links: athome.lu, shipped** (`portals=["athome"]`; `athomeUrl` in
  `engine/src/portals.ts`).
  `https://www.athome.lu/en/srp/?tr=rent&geopolygon=<JSON>` (and `tr=buy`), the JSON
  `{"polygon":[[lat,lon],…]}` percent-encoded: latitude first, the ring closed by repeating the
  first point. A rectangle round the centre of Esch-sur-Alzette returned 453 rentals, the 20 on
  the page all inside it, and 684 homes for sale. **A 100-point ring over Luxembourg City, a
  link of 2,784 characters, came back whole** (3,134 rentals, the 20 on the page all inside the
  ring, which has five lobes so that the test means something). **Rings of 200 points (5,499
  characters, with filters) and 300 points (8,128) returned an empty page**, HTTP 200 and no
  error, so a link that is too long would show no homes. The app keeps a ring to about 85
  points (`POLYLINE_BUDGET.athome`), four decimals. Not tested: where between 100 and 200
  points the limit is, an open ring, holes, the page in a real browser. The price and bedroom
  parameters in the site's script (`price_min`, `price_max`, `bedrooms_min`) are unverified by
  a fetch (the one request with them also had the long ring), so the link carries none.
- **4 Rough links:** none set (`home_links=[]`), since the area link works. In the site's
  script, not fetched: `…/srp/?tr=rent&distance=<lat>,<lon>,<km>`.
- **Others:** immotop.lu answered the first request with a captcha page (403), and we stopped.
  wortimmo.lu searches by its own location ids and a radius; vivi.lu's search is a POST form.
  No linkable area was found on either.

### Czechia (`cz`)

The whole country as a ring (`pipeline/hah/regions/cz.py`): the country and 25 km round it, 48
corners (`scripts/make_country_area.py CZE --home 12,48.4,19,51.2`), box
`[11.71, 48.29, 19.23, 51.31]`, 121,782 km² where the country is 78,764. A rectangle would have
been about 180,600 km², two thirds of it Germany, Poland, Austria and Slovakia. Linz is inside
the ring; Dresden, Vienna, Bratislava, Wrocław, Katowice, Passau and Regensburg are not. Roads,
places and walkability come from Geofabrik's Czech Republic extract alone, so they end where
that extract does. The basemap is cut to Czechia's outline: the map is blank beyond the border.

**ČSÚ's Census 2021 open data: adopted, as the ingredients of our own index.** Český statistický
úřad (the Czech Statistical Office), `https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data`
(about 110 CSV datasets, each with a metadata JSON). Licence: CC BY 4.0, as read on
`csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu`. Long CSVs, one
row per indicator, category and area; `uzemi_cis` says the level: 43 the municipality (obec,
6,254) and 44 the city borough (městská část or městský obvod, 142, in the eight cities the
census splits: Prague 57, Brno 29, Ostrava 23, Plzeň 10, Opava 9, Pardubice 8, Ústí nad Labem 4,
Liberec 2). Below the municipality only population and dwellings are published (basic settlement
units, `sldb2021_obyv_byt_cob_zsj`), and the census has no income. Three tables are read:
`sldb2021_vzdelani` (education, 9.4 MB), `sldb2021_aktivita_pohlavi` (economic activity, 52 MB)
and `sldb2021_klasif_pohlavi` (occupation, 34.5 MB); the last two are split by sex and only the
both-sexes rows are read. The index (`zones/cz.py`): four rates, each over the people who
answered ("not stated" is out of every denominator, and a denominator under 20 makes the rate
missing): the unemployed of the labour force; people of 15 and over with no schooling or basic
school only; people of 15 and over without a university degree; and people working as plant and
machine operators, assemblers or in elementary occupations (major groups 8 and 9), of the
employed whose occupation is known. Each is standardised, the four are averaged with equal
weights (an area needs three of them), and the areas are ranked into tenths among Czechia's
areas, 10 the least hardship. Three indicators, all featured: `overall` ("Economic hardship"),
`education` (the two schooling rates) and `employment` (unemployment alone). It is never called
the Czech Statistical Office's, nor the index of social exclusion. **6,356 areas written** of
6,388 (6,246 municipalities and 142 boroughs): 32 municipalities with fewer than about 50
residents have no figure. **Not read:** every table about age, sex, nationality, citizenship,
religion, mother tongue, birthplace, marital status, children, households and families (a test
asserts the list of sources). **Considered and left out:** rented dwellings
(`sldb2021_byty_uzivani`): the census doesn't tell a council flat from a private let, and as a
fifth measure it moves every city centre down (Plzeň 3 and Poruba from the 8th tenth to the 3rd,
Praha 2 from the 10th to the 8th); and people per room, which follows the size of the household.
**Limits:** a city without boroughs is one area (Olomouc, České Budějovice and Hradec Králové,
about 100,000 people each), and Prague's biggest parts hold over 100,000 people. Most areas are
villages of a few hundred people.

**Index sociálního vyloučení 2025: not used as the measure; used once, to check ours.** The
Agency for Social Inclusion (Agentura pro sociální začleňování, Ministry of Regional
Development): `ISV_2025.xlsx` (625 kB, 6,258 municipalities) on
`mmr.gov.cz/cs/microsites/socialni-zaclenovani/index-socialniho-vylouceni/data-a-mapy`, which
also has a 2016 to 2025 file. 0 to 30 points per municipality, 30 the most excluded, from five
parts: housing benefit, subsistence benefit, people in debt enforcement, job seekers of over six
months and early school leaving. None is a protected characteristic. Its licence was not read.
Why it is not the measure: it stops at the municipality, so it says nothing inside Prague or
Brno, and it gives 0 or 1 point to 41% of municipalities. **Our index agrees with it only
modestly:** Spearman rank correlation of our overall score with its points (the split cities as
wholes; negative because its points rise with exclusion) −0.38 over all 6,222 scored
municipalities, −0.46 over the 1,217 with 1,000 or more people aged 15 and over, −0.55 over the
220 with 5,000 or more. Ireland's own index got 0.92 against Pobal's. The two count different
things: benefit claims and debts in 2025, against the schooling and work of everyone in 2021.
Unemployment alone gives 0.39 over all and 0.60 over those with 1,000 or more. With renting as a
fifth measure the figures are −0.45 and −0.60, but two of the official index's five parts are
benefits that tenants claim, so some of that agreement is mechanical. **Our index also barely
separates boroughs inside Prague and Brno:** ranked among 6,356 areas that are mostly villages,
82 of the two cities' 86 boroughs are in the top tenth and the other 4 in the ninth, and 27% of
people aged 15 and over live in a tenth-decile area. Ranking by population (each tenth holding a
tenth of the people) would spread the cities; it is not what is built.

**Eurostat's Census 2021 1 km grid: not used.**
`https://gisco-services.ec.europa.eu/census/2021/Eurostat_Census-GRID_2021_V3.zip`. Czechia has
44,323 populated cells, 42,474 of them with a count of the employed, which is the one usable
ingredient (its birthplace and age columns must be left out). It could split Prague's big parts
and the cities without boroughs. Not built.

**Boundaries: RÚIAN's shapefile exports, adopted.** RÚIAN is the register of territorial
identification, addresses and real estate, kept by ČÚZK (the Czech Office for Surveying, Mapping
and Cadastre). Licence: CC BY 4.0, as read on ČÚZK's "Podmínky poskytování prostorových dat"
page
(`cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx`).
Municipalities: the state file `https://services.cuzk.gov.cz/shp/stat/epsg-5514/1.zip` (253 MB,
rebuilt daily), layer `OBCE_P` (6,258). **The state file has no borough layer.** Boroughs come
from each split city's own export, `…/shp/obec/epsg-5514/<municipality code>.zip`, layer
`MOMC_P`. S-JTSK / Krovak East North (EPSG:5514), names in Windows-1250; turned into WGS84 by
`ogr2ogr`. Only the layers needed are read, by HTTP range requests: 39 MB of the state zip and
under 1 MB a city; the first run took about 5 minutes on ČÚZK's slow server. The join is by
code: the census's `uzemi_kod` is `OBCE_P.KOD` at level 43 and `MOMC_P.KOD` at level 44, for all
142 boroughs, and every scored area found a boundary. RÚIAN has 6,392 such boundaries, the
census 6,388: the 4 extra are the military areas (Libavá, Hradiště, Boletice, Březina). A
borough whose name doesn't say its city is written with it: "Poruba (Ostrava)". Not looked
into: `ogr2ogr` warns of "several coordinate operations" for S-JTSK to WGS84 (neighbouring
zones come from one layer, so their borders move together).

**Addresses: RÚIAN's address points, the national register, adopted.**
`https://vdp.cuzk.gov.cz/vymenny_format/csv/<last day of the month before>_OB_ADR_csv.zip`
(ČÚZK; CC BY 4.0, as read in the dataset's geoportal metadata record
`CZ-00025712-CUZK_SERIES-MD_RUIAN-CSV-ADR-OB`). The file of 2026-11-30: 63.4 MB, 6,258 CSV files,
one per municipality, 3,024,881 rows; semicolons, Windows-1250, positions in S-JTSK (its
`Souřadnice Y` and `X` are positive westings and southings: EPSG:5514's easting is −Y and its
northing −X). The server is slow: the 63 MB took 10 minutes. `pipeline/scripts/make_ruian_csv.py`
makes it into the one WGS84 CSV the pipeline reads (`cz/ruian-addresses.csv`, 163 MB, in 3 min
42 s), **2,617,781 rows**, read with the `csv` schema (the `openaddresses` one title-cases every
street: "Na PříKopě"). **The number is the one people write after the street.** A Czech building
has a číslo popisné (the building's number in its part of the municipality, "1896") and, in
towns that use them, a číslo orientační (its number on the street, "46", sometimes with a
letter). The full form is "Vinohradská 1896/46"; people write "Vinohradská 46". The file's
`NUMBER` is the orientation number where the address has one (536,737 rows), else the building's
(2,081,044); the building's number is kept beside it in `CP`. 1,148,755 rows have no street and
use their part of the municipality as the street, as Czech addresses do ("Lhota 12"). **Left
out:** 406,765 addresses with a registration number ("č.ev.": weekend cottages and garden huts,
13% of the register), which are numbered apart from the houses, so "12" and "ev. 12" in one
village would be two buildings with one number; and 335 addresses with no position. **Held out
of the index for the search answer key**, by municipality code: Písek (549240, a town; 4,506
addresses on 263 streets) and Kunžak (546615, rural: a village with streets and hamlets without,
"Mosty 20"; 742 addresses): 5,248 points held out, 2,612,533 indexed.

**Postcodes: from the address register.** The PSČ, five digits written "110 00", before the
town ("Vinohradská 46, 120 00 Praha 2"). Each is put at the middle of its addresses in the
register, the held-out municipalities' too: 2,677 codes. The pattern is `\d{3}\s?\d{2}`, so
"110 00" and "11000" are both read. A cross-check only: GeoNames' `CZ.zip` (213 kB, 15,507 rows)
has 2,694 distinct codes.

**Timetables: the Oběhy project's conversions of the national register, and five systems' own
feeds, adopted.** Czechia has no official national GTFS. The Ministry of Transport's national
timetable register (CIS JŘ) is open (`https://portal.cisjr.cz/pub/`, no login) in its own
formats (JDF for buses, XML for rail, NeTEx). The Oběhy project converts it to GTFS daily
(`https://motis.obehy.cz/get-feeds/`): `cz-czptt-gtfs.zip` (every train; 93 MB, 43 agencies,
among them cross-border ŽSR, ÖBB, DB and PKP Intercity) and `cz-jdf-filtered-gtfs.zip` (the
register's buses, trolleybuses and trams; 26 MB, 215 agencies; "filtered" means the systems that
publish their own feed are taken out). **Licence: obehy.cz states none of its own**; CC0-1.0 as
Transitous catalogues the two feeds (`feeds/cz.json`, read 2026-12-08). The systems left out of
the bus file are read from their publishers: Prague and Central Bohemia (PID,
`https://data.pid.cz/PID_GTFS.zip`, 53.5 MB; "CC BY" on `pid.cz/o-systemu/opendata`, no version
given); South Moravia and Brno (IDS JMK, 9.0 MB, from data.brno.cz, whose licence field says
CC BY); the Zlín region (IDZK, `https://dataportal-files.bileto.net/id-zk-all.zip`, a year of
dates; no licence stated); and Olomouc's (DPMO, `mdb-1901`) and Plzeň's (PMDP, `tld-7926`) city
transport from the Mobility Database's mirror (licence not stated in its catalogue; Plzeň's own
URL answers 500). FlixBus publishes no Czech file (`gtfs_generic_cz.zip` answers 403), so its
Europe-wide feed is read, as coaches. Built for Tuesday 2026-12-15: **338,714 connections**
arriving 07:00 to 09:00 (bus 267,391, tram 47,360, rail 17,269, metro 5,723, coach 915, ferry
32, other 24), 61,205 stops, 26,939 trips. Modes: bus, coach, "Train, metro & tram", any public
transport.

| Feed | Connections |
|---|---|
| `czptt` (all trains) | 10,190 (rail 10,108, replacement bus 82) |
| `jdf` (the bus register, filtered) | 127,621 (bus 120,414, tram 6,342, coach 865) |
| `pid` (Prague and Central Bohemia) | 130,313 (bus 93,082, tram 26,069, metro 5,723, rail 5,383, ferry 32, other 24) |
| `idsjmk` (South Moravia, Brno) | 43,047 (bus 31,285, tram 10,693, rail 1,069) |
| `idzk` (Zlín region) | 14,183 (bus 13,474, rail 709) |
| `mdb-1901` (Olomouc) | 3,559 (bus 2,219, tram 1,340) |
| `tld-7926` (Plzeň) | 9,751 (bus 6,835, tram 2,916) |
| `flix-eu` | 50 (coach) |

The rail figure was checked against the feed: CZPTT has 9,687 train trips running on 15
December (8,767 regional, 817 fast and long-distance), a full national day, and about one
connection a trip falls in the window, against 1.9 for buses. **Trains are in twice where an
integrated system carries them:** PID, IDS JMK and IDZK hold 7,161 rail connections that the
national train feed also has. A feed can't drop one kind of vehicle, so they stay: more
connections, no different journey (the same as Spain's Catalan trains). Buses are not repeated:
the filtered bus file has no PID, IDS JMK, IDZK, Olomouc or Plzeň operators (agency names
searched; one Prague route, the airport's line 120, is in it). **Rebuild the timetable after
mid-December.** The Czech timetable year changes on 13 December 2026. Bus trips in the filtered
file fall from 75,214 on 8 December to 68,179 on 15 December, so some operators' new timetables
were not yet registered, and the Oběhy feeds end on 19 or 20 December. **Not used:** the
Mobility Database's copies of PID (`mdb-767`, `mdb-860`) and IDS JMK (`mdb-2155`), read from
their publishers instead; `mdb-2904`, an old copy of the bus register (dead link, 404);
**`mdb-1078`, Entur's feed of all Norway**, which the catalogue files under CZ with a box that
reaches Czechia (570 MB, 0 connections; now skipped); Oběhy's unfiltered `cz-jdf-gtfs.zip`
(357 MB; it would repeat the integrated systems); the community copy of IDZK that Transitous
lists (`hoermalmeister.github.io/gtfs-rehost/idzk`), which is cut to the coming week and gave 0
connections for a date a week ahead; Liberec (`dpmlj.cz/gtfs.zip`, 404). **Worth a look, not
opened:** `www.spojenka.cz/jrdata/jizdnirady-gtfs.zip` (84 MB, answers 200), which the
gtfs-rehost licence file names as CIS JŘ's own GTFS: an official file in place of the community
conversions, if that is what it is.

**OpenStreetMap: Geofabrik's Czech Republic extract.** `europe/czech-republic` (955 MB on
2026-12-07). Admin levels as counted in the extract and set in the code: 2 is "Česko" (the home
area), 4 the regions (kraje: "Jihomoravský kraj"; Prague is "Praha"), 5 the districts (okresy:
"okres Jihlava"; in Prague "obvod Praha 2"), 8 the municipalities (obce). Levels 6 and 7 (ORP
and POÚ, the administrative catchments of bigger towns) are left out: nobody writes them in an
address. Level 9 is the boroughs, not read. The district is shown after a place name ("Telč,
okres Jihlava"), as Czechs write it: town names repeat a lot. `country_names`: "Czechia",
"Czech Republic", "Česko", "Cesko", "Česká republika", "CZ". Road profile `cz` (km/h: motorways
130, open roads 90, built-up 50; implied limits `cz:urban` 50, `cz:rural` 90, `cz:trunk` 110,
`cz:motorway` 130, `cz:living_street` 20). The law's 110 on a motorway or expressway inside a
town is read only where it is tagged. Whether the extract uses the `CZ:` tags was not counted.
Language `cs` (`LANGUAGES` in `app/src/geocode.ts`, `LANGUAGE_GENERIC` in `find.py`): the number
comes after the street, and **of a number written "1896/46" the second, the number on the
street, is the address**. Street words the entry knows: `ulice`, `třída`, `náměstí`, `nábřeží`.
Counted over the register's 91,096 distinct streets: most carry no such word at all (an
adjective or a genitive: "Vinohradská", "Boženy Němcové"); "náměstí" starts 471 and ends 838;
the commonest first words are prepositions (Na 5,314, U 4,938, K 2,177, Pod 2,161, V 1,822, Za
1,235, Nad 1,060, Ke 913: "Na Příkopě"). **Not in the entry:** the register's own abbreviations
("nám." starts 338 streets and ends 254, "tř." 60), and streets that start with a date ("5.
května" 151 streets, "1. máje" 128, "28. října" 100). Basemap to z13, one file.

**Homes: Sreality on our own map, to rent and to buy, and Sreality's box links as well; no link
carries a drawn area.** The ladder, as tried on 2026-12-08:
- **1 API:** none found (not searched beyond the portals).
- **2 Scraped: Sreality.cz, shipped** (Seznam's portal, the country's main one;
  `listings/hah_listings/adapters/sreality.py`, listings 0.10.0, deployed; `listings.channels`
  rent and buy; the only source for `cz`). The search API behind its own website:
  `GET https://www.sreality.cz/api/v1/estates/search?category_main_cb=1,2&category_type_cb=<1 sale|2 rent>&limit=300&offset=0&lat_min=…&lat_max=…&lon_min=…&lon_max=…`,
  no key and no cookie. (The older `…/api/cs/v2/estates` answers 404.) **A box, not a polygon:**
  the drawn area's box is asked for and homes outside the area are dropped by the adapter. Each
  home has its own coordinates, and `locality.inaccuracy_type` says how they were made: the
  home's own (`address`, `gps`), a point on its street (`street`: kept, and said in
  `extra.placedBy`), or the middle of a quarter or ward, which is left out. Of 420 homes recorded
  for Brno: address 206, gps 75, street 133, quarter or ward 6, so **414 of 420 kept, 98.6%**.
  One cell of central Brno holds 182 rentals and 495 homes for sale. A lookup is one request of
  up to 300 homes and a second page for a busier cell (600 homes a lookup; 300 lookups a day).
  Price and layout filters go upstream (`price_from`, `price_to`, `category_sub_cb`; confirmed
  by a request). Czech flats are named by their rooms ("2+kk", "2+1"): `beds` is the rooms less
  one. Prices in koruna, rents per month. No date, bathrooms or year built in the answer. Probed
  from the Mac with 6 requests (4 searches, all 200; 2 checks of a home's page), no refusal. A
  403, a 429 or an answer that isn't JSON pauses the source: no transports, no getting round a
  refusal. A home's link is built from the result's own words
  (`/detail/<prodej|pronajem>/<byt|dum>/<layout>/<town>-<quarter>-<street>/<id>`); the built
  links matched the site's own for 24 of 24 homes. Photos come from `d18-a.sdn.cz` (in the
  app's Content-Security-Policy; a photo on any other host is left out). **Sreality's terms
  were not read**; the rung 2 standing decision.
- **3 Area links:** none (`portals=[]`). No Czech portal was found to take a drawn area in a
  link: Sreality's page data has a box and a radius only; Bezrealitky and Reality.iDNES below.
  Not tested in a browser.
- **4 Rough links: Sreality's search page by box, shipped** (`home_links`, four templates):
  `https://www.sreality.cz/hledani/<pronajem|prodej>/<byty|domy>?lat-min={south}&lat-max={north}&lon-min={west}&lon-max={east}`.
  Each was checked with one request for a box over central Brno (49.18 to 49.21, 16.59 to
  16.63): 278 flats to rent, 605 flats and 7 houses for sale, 1 house to rent, every listing
  embedded in the page inside the box. **The parameters take hyphens here** (underscores in the
  API): with `lat_min=` the page ignores the box and shows the whole country. Whether the page
  opens as a map or a list was not seen (no browser).
- **Others:** Bezrealitky.cz (owner-direct listings) answered one request (200); its pages carry
  listings with coordinates, but areas are OpenStreetMap relation ids, not boxes, and whether its
  GraphQL API takes a boundary is unverified. Reality.iDNES.cz answered one request (200, 29
  listings in the HTML); it has a radius parameter, and no box or map parameter was found.
  Neither is used.

### Ontario (`ca-on`)

The first Canadian province, at `/ca/on`. Canada goes province by province, as the USA goes
state by state: the country's OpenStreetMap extract is 6.49 GB, people look for a home and
commute within a province, and every source splits by province code. What provinces share is in
`pipeline/hah/regions/ca_province.py`; Ontario's own settings are in `ca_on.py`. The box
(`[-95.55, 41.4, -73.95, 57.15]`) is the province's dissemination areas and about 30 km more, so
Gatineau and Detroit are on the map, but only Ontario's own extract is built: roads, places and
addresses stop at the border and the basemap is cut to the province's outline. Ottawa's
commuters from Gatineau and Windsor's from Detroit are not served yet. Kilometres, British
spelling (`locale="en-GB"`: neighbourhood, centre). In the app a clock on Canadian time offers a
Canadian province first, and Ontario's row carries Canada's flag. The overview map has no shape
for provinces yet (a later job, with Quebec).

**Census Profile, 2021 Census, dissemination areas: adopted; since 2026-12-08 for `income`,
`education` and `employment` only** (DAs with 100 people or more). (What follows is the first
build's own "Economic hardship" index, retired the same day for the CIMD: below.) Statistics Canada,
through the Census Profile web service, no key:
`https://api.statcan.gc.ca/census-recensement/profile/sdmx/rest/data/STC_CP,DF_DA/A5..1.<ids>.1`
with `Accept: text/csv`. Licence: Statistics Canada Open Licence (read at
`https://www.statcan.gc.ca/en/reference/licence`), credited as it asks: "Adapted from Statistics
Canada, … This does not constitute an endorsement by Statistics Canada of this product." One
request for 12 characteristics over all 57,936 dissemination areas (DAs) in Canada took 2 min
42 s and is written as one small CSV per province (`ca/profile-da-<pruid>.csv`). Six measures,
none a protected characteristic: median after-tax household income in 2020 (its logarithm),
people in low income by the after-tax low-income measure (LIM-AT), unemployment, people aged 25
to 64 with no certificate, diploma or degree, households in core housing need, and dwellings
needing major repairs. Each is clipped to its 1st to 99th percentile, standardised within the
province, turned so that higher is better off and averaged with equal weights; the score is
ranked among Ontario's own DAs into tenths, 10 the least hardship, as each US state is ranked
within itself (`pipeline/hah/zones/ca.py`). A rate whose denominator is under 30 counts as
missing. A DA is scored if it has at least 100 people, at least four of the six measures, and
one of the two income measures among them: without an income figure "economic hardship" would
be schooling and housing alone.

| | Ontario |
|---|---|
| DAs in the Census Profile | 20,468 |
| With 100 people or more | 20,134 |
| Scored | 19,744 (14,131,615 of 14,223,942 people: 99.4%) |
| Not scored | 334 DAs under 100 people; 390 (86,502 people) with no income figures published |
| Written to `zones.pmtiles` | 19,732 (12 scored DAs have no polygon: see the boundaries) |

`income` is the median after-tax household income (19,744 DAs), `education` people aged 25 to 64
with no certificate and those with a postsecondary one, combined with equal weights (19,741),
and `employment` the unemployment rate (19,737), each ranked within the province. The education
figures are for ages 25 to 64, not 15 and over: older people left school earlier, so the wider
group follows age. **Left out on purpose:** everything the Profile has on age, family and
household type, marital status, Indigenous identity, visible minority, immigration, birthplace,
language, religion and disability; also government transfers (mostly pensions and child
benefits: age and family by proxy), crowding (it follows family size, as in Australia) and
tenure. **What the index can't avoid:** 2020 incomes were lifted at the bottom by pandemic
benefits and the labour figures are May 2021's; counts in the Profile are randomly rounded to 5,
and the last four measures come from the long form, a 25% sample, so one small DA's rank is
rough. Student streets rank as high hardship (by the University of Waterloo: overall 1, income
1, education 10), as in every other region. No national small-area crime or health figures
exist (crime is per police service). The index is ours: it is never called the CIMD.

**Canadian Index of Multiple Deprivation 2021 (CIMD): adopted as the measure (2026-12-08,
Andrew's rule), and for its boundaries.** Statistics Canada, catalogue 45-20-0001, one file
geodatabase (176 MB):
`https://ftp.maps.canada.ca/pub/statcan_statcan/Economic-indicators_Indicateur-economique/multiple_deprivation/2021/multiple_deprivation_2021.gdb.zip`.
Licence: the federal geospatial platform's record gives the Open Government Licence – Canada;
the publication page (user guide, `https://www150.statcan.gc.ca/n1/pub/45-20-0001/452000012023002-eng.htm`,
read 2026-12-08) says "Use of this publication is governed by the Statistics Canada Open Licence
Agreement". Both allow reuse with credit; credited as the OGL asks ("Contains information
licensed under the Open Government Licence – Canada"). **Until the afternoon of 2026-12-08 it was
rejected** (no overall score, and protected characteristics inside each dimension); then Andrew:
"if there's a public deprivation index dataset which can be used, we should use it". **What it
is:** four dimensions, each one principal-component score per DA, published as scores and
quintiles (1 the least deprived, 5 the most; a higher score is more deprived), and no overall
score (the guide says users "may" sum the quintiles themselves: we don't). A national layer
(`multiple_deprivation_can_DA`) and regional ones computed separately: `_qc_`, `_on_`, `_bc_`,
`_atl_` (the four Atlantic provinces), `_prairies_` (Manitoba, Saskatchewan, Alberta); no
territory. **Ingredients** (the user guide's national model; which load on each dimension varies
by region): residential instability (apartments, living alone, owned dwellings reversed, movers
in five years, married or common-law reversed, median household income reversed); economic
dependency (participation rate reversed, aged 65 and over, employment rate reversed, the
dependency ratio, government transfers); ethno-cultural composition (foreign-born, visible
minority, no knowledge of English or French, persons per room, recent immigrants); situational
vulnerability (Indigenous identity, homes needing major repairs, aged 25 to 64 without a high
school diploma, single-parent families, median dwelling value reversed). **How it is used**
(`zones/ca.py`): each dimension's score from the **province's regional layer**, ranked among the
province's DAs into tenths (10 the least deprived), as four indicators: `vulnerability`
(featured), `dependency`, `instability`, `ethnocultural`, each with a caution naming its
protected ingredients (Indigenous identity and single-parent families; age; living alone and
marital status; immigration, birthplace, visible minorities and language). Ontario: 20,159 DAs
have the CIMD; 20,177 zones in all with the Census figures. **Validation** (Ontario's layer,
Spearman, 2026-12-08), each dimension's score with median after-tax household income and with
our old own index (turned round):

| Dimension | With income | With the old own index | With its own quintile |
|---|---|---|---|
| Situational vulnerability | -0.62 | 0.70 | 0.98 |
| Residential instability | -0.73 | 0.65 | 0.98 |
| Economic dependency | -0.35 | 0.28 | 0.98 |
| Ethno-cultural composition | 0.16 | 0.10 | 0.98 |

Against the national layer the old own index got 0.75 (situational vulnerability) and 0.32
(economic dependency) over 19,732 DAs. Ethno-cultural composition runs with income, not against
it: it measures immigration and language, not hardship (Manitoulin's mean tenth is 9.4,
Toronto's 3.1).

**Boundaries: the 2021 cartographic dissemination areas as carried in the CIMD's geodatabase,
adopted.** Layer `multiple_deprivation_can_DA`: the land-only DA polygons for the 55,726 DAs the
CIMD scored (every province's but those with fewer than 40 people or suppressed figures; no
territory). Ontario has 20,159 polygons for its 20,468 DAs. **12 of the 19,744 DAs we score
(9,526 people) have no polygon** and are not on the map; 99.94% found one, so `min_share` stays
at 0.98. DAs have no names: a zone is called by its number and its census division
("Dissemination area 35204831, Waterloo"). **Blocked: Statistics Canada's own boundary file**,
`lda_000b21a_e.zip` on `www12.statcan.gc.ca`, answered 403 with a browser check to the
pipeline's User-Agent (2026-12-08), and every query of its ArcGIS layer
(`geo.statcan.gc.ca/…/Cartographic_boundary_files/MapServer/12`) timed out (504 after 60 s). We
did not try to get round either. The basemap's outline is a simplified union of the DA polygons
(35 polygons, 1,381 points, `ca/outline-35.geojson`); islets under about 200 m that are more
than 2 km from other land are outside it.

**Addresses: the National Address Register, adopted.** Statistics Canada, catalogue 46-26-0002,
the June 2026 release: `https://www150.statcan.gc.ca/n1/pub/46-26-0002/2022001/202606.zip`
(1.67 GB; twice a year, `YYYYMM.zip` in the same folder). **Licence as read:** "made available
for free under the Statistics Canada Open Licence. The NAR also contains information licensed
under the Open Government Licence – Yukon". The `csv` schema reads one file, so
`pipeline/scripts/make_nar_csv.py on` makes it (`ca/nar-on.csv`, 309 MB, in 1 min 54 s), reading
the province's `Addresses` files straight from the zip: one row per civic number per street per
municipality (a tower's units are one row), 6,246,543 register rows to **4,164,847 address
points** in 516 municipalities; 4,157,165 carry a postal code. Building points are in Statistics
Canada's Lambert projection (EPSG:3347) and are turned into degrees with pyproj; about 11% of
rows have no building point and take the middle of their block face. Streets are spelled out as
people write them: "King Street West", "McCowan Road", "Highway 7", "Line 21", "Fire Route 91",
"14th Street West", "Rue Principale Est". The town is the mailing one ("Scarborough", "North
York", not "Toronto" for both). Rows with no civic number, no street or no point are left out;
a fraction ("12 1/2") is left as 12. **Held out of the index for the search answer key:** the
City of Peterborough (`Peterborough (CY)`, 26,855 points) and the Township of Chatsworth in Grey
County (`Chatsworth (TP)`, 2,837): 29,692 held out, 4,135,155 indexed. The hold-out is by the
census subdivision's name and type, not its code (the code is only in the register's `Locations`
files, a join on 4.5 million ids). The CSV is made by a script and its source address is a web
page, so the geocode step stops with a message when the CSV is missing. Not in the register: 290
Bremner Boulevard (the CN Tower; 222 Bremner carries its postal code). The register's zip is
kept in the cache for the next province.

**Postal codes: from the register, filled from GeoNames.** `A1A 1A1`, written after the town and
province ("Toronto, ON M5V 3L9"), typed with or without the space; Ontario's start with K, L, M,
N or P. Canada Post's own file is not open. Each code is put at the middle of its addresses in
the register, the held-out municipalities' included: 281,259 codes. **GeoNames' `CA_full.csv.zip`
(CC BY 4.0; 6 MB) fills the codes the register has no address for:** 18,538 in Ontario (6%:
offices and other large-volume receivers, Parliament's `K1A 0A6` among them), which adds a
credit line. 299,797 postal codes in all, in 533 three-character areas (the first half, "M5V",
is searchable on its own). The origin of GeoNames' full file is not documented.

**Timetables: each agency's own feed from the Mobility Database, adopted; no national feed
exists.** None needs a key. The feeds are read from the catalogue's mirror
(`https://files.mobilitydatabase.org/<id>/latest.zip`), which still answers where an agency's
own address has moved (York Region Transit's is a 404). By the build report, 52 active or
future Canadian feeds meet Ontario's box; 42 are used, with FlixBus's North American feed
(`https://gtfs.gis.flix.tech/gtfs_generic_us.zip`, ODbL 1.0 as catalogued): **43 feeds**, none
failed. Built for Tuesday 2026-12-15 (39 of the 40 feeds with dates cover it): 393,688
connections arriving between 07:00 and 09:00, 46,714 stops, 15,579 trips.

| Kind | Connections | From |
|---|---|---|
| Bus | 369,433 | TTC 114,034; OC Transpo 41,266; York Region 27,322; MiWay 23,881; Hamilton 22,319; Brampton 22,258; STO (Gatineau) 15,884; London 15,703; Grand River Transit 13,671; Durham 11,711; 26 more |
| Tram (streetcar, light rail) | 17,247 | TTC 16,027; OC Transpo's O-Train 876; ION (Waterloo) 344 |
| Metro (subway) | 6,414 | TTC |
| Rail | 546 | GO Transit 441; UP Express 61; VIA Rail 44 |
| Coach | 48 | FlixBus 25; Ontario Northland 22; Orléans Express 1 |

Licences as catalogued: each agency's own open-data terms (a link for 18 of the 43; "not stated"
for 24), not read one by one. **Each feed is read on its own clock** (`timezone=None`): north-west
Ontario is on Central time, so "arrive by 09:00" is local time everywhere. Modes: bus, "Train,
subway & streetcar" and any public transport; the coach mode is off (48 connections, which count
under any public transport). The rail figure is small because it is the morning window only.
**Gaps:** Burlington Transit has no connections (its catalogued feed starts on 2027-01-10: a
build after that date picks it up). Guelph Transit is missing (the catalogue marks its feed
inactive; its own file dates from January 2026). Peterborough, Brantford, Woodstock and Cobourg
are not in the catalogue and were not looked for elsewhere. **Left out on purpose:** ten Quebec
feeds whose boxes meet Ontario's but which never enter it (`QUEBEC_ONLY` in `ca_on.py`: STM, the
exo networks, Mont-Tremblant, Laurentides, Montcalm, Haut-Saint-Laurent, Rouyn-Noranda);
Gatineau's (STO, Transcollines) and Orléans Express come into Ottawa and stay. No US feed is
added (136 meet the box: Detroit, Buffalo, Cleveland, Chicago): only Ontario's roads are built,
so nobody could walk to their stops.

**OpenStreetMap: Geofabrik's Ontario extract.** `north-america/canada/ontario` (1,018,905,613
bytes on 2026-12-08). Admin levels as read from the extract and set in the code: 4 is the
province (`name=Ontario`, the home area; `ISO3166-2=CA-ON`), 6 the counties, regional
municipalities and single-tier cities (Toronto, Ottawa, Guelph, Peterborough), 8 the
municipalities, Toronto's former ones among them (Scarborough, North York, Etobicoke, York, East
York). `show_level=6`: a place shows its municipality or county ("The Annex, near Toronto"), not
"Ontario", which would tell nothing apart inside one province. The manifest's country names are
"Canada", "CA", "ON", "Ont." and "Ontario", so "200 University Avenue West, Waterloo, ON N2L
3G1" reads as street, city, province, postal code. The extract also holds its neighbours'
boundaries (Québec, Michigan, New York, Ohio); places there are marked away from home. Road
profile `ca` (km/h: motorways 100, open roads 80, built-up 50; implied limits `ca:urban` 50,
`ca:rural` 80, `ca:motorway` 100 and the same per province, `ca-on:urban`). English, the number
before the street, no `language` entry. **Known gap:** Canada Post's street abbreviations `crt`,
`terr`, `pky`, `conc`, `sdrd`, `hts`, `gt` and `trl` are not in the search's abbreviation list
(`st`, `rd`, `ave`, `blvd`, `dr`, `cres`, `hwy` are). The basemap is cut to the province's
outline, in two files by zoom, because zooms 0 to 13 in one file is 573 MB (a file may be 500 MB)
and the box alone 1.3 GB.

**Homes: for sale on our own map from Redfin.ca; for rent a Kijiji link.** The ladder, as tried
on 2026-12-08:
- **1 API:** none open to us. CREA's DDF (the national feed behind REALTOR.ca) needs a member
  agent's opt-in and a data agreement (from secondary sources: CREA's own page was a 404).
- **2 Scraped: Redfin.ca, for sale** (listings 0.11.0): the existing Redfin adapter with the
  region's own site (`redfin_origin="https://www.redfin.ca"` in the `ca-on` region of
  `listings/hah_listings/config.py`, `redfin_market="ontario"`, prices in CAD). The request and
  the answer have the same shape as the US ones. The research's probe with the drawn area over
  central Toronto returned 350 homes (the cap), all inside the area; photos are on the same host
  as the US ones (`ssl.cdn-redfin.com`, already in the CSP). **No rentals:** Redfin.ca's rentals
  endpoint answers with no homes, so `listings.channels` is `buy` only. The lookup budget is
  shared with the US states. **The others refused a plain request, and we stopped at each:**
  REALTOR.ca (403, "Sorry, you have been blocked"), Zolo and Rentals.ca (403, Cloudflare), Zumper
  and PadMapper (a bot-check page with no content). Getting round them needs the owner's yes
  (not asked). Kijiji's search page carries each rental's coordinates and answers plain
  requests: an adapter for renting is a later job.
- **3 Area links:** none (`portals=[]`). No portal link carries a drawn area: REALTOR.ca could
  not be read, and Redfin drops a drawn shape from its URLs (the US finding).
- **4 Rough links: Kijiji, homes to rent, by point and radius** (`home_links`):
  `https://www.kijiji.ca/b-apartments-condos/canada/c37l0?ll={lat}%2C{lon}&radius={km}`
  (category `c37` is long-term rentals, `l0` all of Canada). Checked with one request over
  central Guelph, 3 km: 212 homes to rent, the 40 on the page all within 2.9 km. REALTOR.ca's
  box link (from third-party documentation) is unverified and not set.

**The next province.** Already shared: `ca_province.py` (one call of `province()` with the
code, name, box, view, extract and two held-out municipalities), the index (`zones/ca.py` takes
any province's Statistics Canada code), the census file for every province and territory (the
same request cached them all), the CIMD geodatabase, the register's zip, and
`make_nar_csv.py <code>`, which must be run before a province's first geocode step. To settle
per province: the Quebec-style list of neighbours' feeds to leave out, Redfin's market name
(only `ontario` has been tried), and two municipalities to hold out, checked for uniqueness
(the hold-out is by name and type, and parish and municipality names repeat in Quebec). **Quebec
adds the French work:** street words come before the name ("1234 rue Sainte-Catherine Ouest"),
which the `fr` language entry already handles (`language="fr"` in `province()`), and Centris,
Quebec's own listings site, whose results page answered a plain request (its map search was not
probed). Quebec's rural default is 90 km/h, where the `ca` profile has 80. Ottawa-Gatineau
straddles the two provinces: each needs the other's roads to serve its commuters.

### Denmark (`dk`)

The whole country with Bornholm and Christiansø, as a ring of the country plus 25 km
(`[7.66, 54.3, 15.59, 58.02]`; `pipeline/hah/regions/dk.py`; pipeline built 2026-12-08, evening,
not yet published). Greenland and the Faroes are not part of it. Research:
`docs/research/2026-12-08-countries/dk.md`.

**Datafordeleren: the key works.** Since DAWA closed (1 October 2026) the parish boundaries and
the address register are only on Datafordeleren, behind a free account's API key
(`DATAFORDELER_API_KEY`, in `~/Projects/beveradb/.envrc`; the pipeline reads it from the
environment, adds it to the request only, and never writes it to the cache, a log or an error).
Documentation: "Fildownload DAGI" and "Fildownload på Datafordeleren" (`confluence.sdfi.dk/x/r4BwCQ`,
`/x/CVUPCQ`, now on `confluence.kds.dk`). The parameter is **`apikey`**, lower case:
`https://api.datafordeler.dk/FileDownloads/GetAvailableFileDownloads?Register=DAGI&apikey=…`
answered 200 (11,704 files listed, 17:27 UTC 2026-12-08), and
`https://api.datafordeler.dk/FileDownloads/GetFile?Register=DAGI&LatestTotalForEntity=Sogneinddeling&type=current&format=gpkg&apikey=…`
returned `DAGI_V4_Sogneinddeling_TotalDownload_gpkg_Current_285.zip` (22 MB; one GeoPackage of
50 MB). DAGI's version 4 is the current model (version 1 stopped updating; the `_250000`-style
generalised entities are empty stubs). Files are generated each Sunday night and kept seven days,
so the `LatestTotalForEntity` form is used, not a file name. The service is slow (150 to 500
kB/s).

**Parishes: DAGI `Sogneinddeling`, adopted.** 2,094 current parishes (layer `sogneinddeling`,
ETRS89 / UTM 32N, 3D multipolygons with a height of 0, dropped), columns `sognekode` (four
digits, the join key) and `navn`. Licence CC BY 4.0, from Datafordeler's terms for DMI/KDS
geographic data (`https://datafordeler.dk/vejledning/brugervilkaar/dmikg-geografiske-data/`):
"CC BY 4.0 licens gælder for frie geografiske data … Du skal kreditere Danmarks Meteorologiske
Institut, Kort og Grunddata på et passende sted". **Merged parishes:** StatBank's 2025 figures
still count 14 parishes that DAGI has since merged into 6 (9360 Skellerup-Ellinge, 9361
Fuglse-Krønge-Torslunde, 9362 Hjerk-Harre, 9363 Holsted-Sankt Peders, 9364
Houlbjerg-Granslev-Haurum, 9367 Nordrupøster-Farendløse); `zones/dk.py` adds the parts into the
new parish by name (StatBank's Danish parish names from its table metadata). All 2,094 DAGI
parishes get a figure.

**The measure: our own index of unemployment and education, adopted (lead's rule: an own index
of clean census measures when no published index exists).** Statistics Denmark's StatBank API,
keyless, one GET each, codes not labels, church membership left out of the query so that StatBank
sums it away (`FKMED` is religion and never reaches the pipeline):
`https://api.statbank.dk/v1/data/KMSTA005/CSV?lang=en&valuePresentation=Code&SOGN=*&SOCIO=*&Tid=2025`
(167 kB: people 15+ by socio-economic status, 1 January 2025) and
`…/KMST007A/CSV?…&SOGN=*&UDDANNELSEF=*&Tid=2025` (414 kB: highest education completed, 1 October
2025). Licence, read on `https://www.dst.dk/en/presse/kildeangivelse`: "can be used free of
charge commercially as well as non-commercially. It is, however, required to indicate the
source. This corresponds to the license known as Creative Commons, CC 4.0 BY"; credited as
Statistics Denmark, own calculations. Three indicators: `employment` (unemployed ÷ employed plus
unemployed: parish median 2.1%, range 0.7% to 6.8%), `education` (primary school only, median
27%, and a higher education H40 to H80, median 28%, of those whose education is known;
standardised and averaged) and `overall`, "Work and education", the two standardised and
averaged with equal weights, ranked into tenths, 10 the best conditions. Small parishes (200 have
under 200 adults; the smallest 22) have each rate pulled towards the national one by 100 people
(unemployment) or 50 (education). **Not used:** "outside the labour force" (it measures age),
ancestry (KMSTA001), age and sex (SOGN1, KM5, KMGALDER), church tables. **No income table exists
below the 98 municipalities**, nor crime, health or housing: so it is not called deprivation.

**Validation.** Nothing exists per parish to check against. Added up to the 98 municipalities
(weighted by adults), the overall score correlates 0.76 (Spearman 0.84) with average disposable
income (INDKP101, 2024) and −0.56 (−0.62) with the share in families at risk of poverty (IFOR12P,
60% of median, 2024). Education alone: 0.73 with income, −0.22 with poverty; unemployment alone:
0.34 with income, −0.69 with poverty. Across parishes the two domains hardly correlate (0.03):
city parishes are highly educated with more unemployment, rural ones the reverse, so the overall
mixes two different things, and each is offered as its own filter. Face check: the lowest are
Gellerup (Aarhus), Vollsmose (Odense) and Tingbjerg (Copenhagen); the highest Rungsted,
Søllerød, Virum and Risskov. Unemployment is counted on 1 January, so towns with seasonal work
rank low on it (Skagen: 3.5%, bottom tenth).

**Addresses: DAR (Danmarks Adresseregister), from Datafordeleren's file download.** CC BY 4.0,
credit as above (`…/brugervilkaar/danmarks-adresseregister-dar/`). `pipeline/scripts/make_dar_csv.py`
joins two V4 total downloads: `Husnummer` (470 MB zipped; `husnummertekst`,
`adgangsadressebetegnelse` "Pragtstjernevej 2, Tørring, 7620 Lemvig", `status`, `adgangspunkt`)
and `Adressepunkt` (324 MB; `id_lokalId`, `position` as WKT in UTM 32N). Status 2 and 3 kept
(provisional, in force). First run (2026-12-08, 75 s once downloaded): 2,706,559 house numbers,
87,341 closed or withdrawn, 5 without a number, **2,619,212 rows written** (131 MB), every one
with its point. Held out by postcode for the search answer key: 6760 Ribe and 7800 Skive (21,102
rows held out, 2,598,110 indexed); 1,089 postcodes. OpenStreetMap carries the same addresses (2.6 million, copied daily from DAR by the
`autoAWS` bot), so DAR adds an official answer key more than coverage. `Husnummer` also carries
each address's DAGI parish (`sogneinddeling`), the fallback for parish shapes if DAGI's polygons
ever go.

**Postcodes:** four digits before the post town, each at the middle of its DAR addresses.
GeoNames' `DK.zip` (1,159 rows) is the corpus's source of place names only.

**Timetables: Rejseplanen's national feed, adopted.** `https://www.rejseplanen.info/labs/GTFS.zip`
(53.4 MB, keyless, last modified 2026-11-30; the Mobility Database's `mdb-1292` is the same file).
Licence now verified on Rejseplanen Labs' "Retningslinjer for Labs"
(`labs.rejseplanen.dk/hc/da/articles/21553298043165`, read through Firecrawl past its Cloudflare
check): "Adgang til Rejseplans data sker under Creative Commons BY 4.0 licens"; static data may be
used commercially; "Use it – don't abuse it!": don't alter the data so it differs from the
original or present it misleadingly. FlixBus has no Danish feed (`gtfs_generic_dk.zip` → 403).

**Roads and places:** Geofabrik `europe/denmark` (499 MB). Profile `dk` (50 urban, 80 rural,
130 motorway; `DK:urban`, `DK:rural`, `DK:motorway`, `DK:zone30/40`). Admin levels 2, 4 (5
regioner), 7 (98 kommuner, shown after a place). Language `da` (already in `LANGUAGES`).

**Homes: Boligsiden to buy and BoligPortal to rent, in the listings service (listings 0.12.0,
2026-12-08)**, under Andrew's rule of the same day on getting round blocks (quoted under Ireland).
The region names each source for one channel (`channels` in `listings/hah_listings/config.py`),
so a lookup asks only the one for its channel. The ladder:
- **1 API:** none open to us.
- **2 Scraped, for sale: Boligsiden's search API, in use** (`adapters/boligsiden.py`).
  `GET https://api.boligsiden.dk/search/cases?polygon=<lon,lat|…>&addressTypes=…&per_page=100&page=1`,
  curl_cffi as Chrome: **200 from the Mac with no proxy**, and through ProxyEmpire (Danish IP). The
  cell goes as a polygon (longitude first, `|`-joined, closed); `addressTypes`, `priceMin`/`priceMax`,
  `numberOfRoomsMin`/`Max` and `areaMin`/`areaMax` each narrowed the answer (467 homes in a box of
  inner Copenhagen; 214 with 4 rooms or more; 98 with 150 m² or more). `per_page=100` is honoured.
  A home is about 35 kB (its building records and sale history). Live probe, the cell 12.55 to
  12.60, 55.65 to 55.70 (inner Copenhagen): **100 homes on the first page, all inside, of more
  than 200**; two pages a lookup at most, so a dense cell is `truncated` at 200. Rooms (værelser)
  count the living room: bedrooms are rooms less one, and the bedroom filters go up as rooms.
  Home pages: `https://www.boligsiden.dk/adresse/<slugAddress>` (200, canonical, through a Danish
  IP). Terms: the API's robots.txt disallows everything; the website is behind Cloudflare's check.
  Boliga (Cloudflare) was not needed.
- **2 Scraped, to rent: BoligPortal's map API, in use** (`adapters/boligportal.py`). The site's
  pages answer Cloudflare's block page (403) to plain requests (200 through a Danish IP); its
  JSON endpoints answered **200 from the Mac with no proxy**: `POST https://www.boligportal.dk/api/search/map`
  with `{"filter": {categories, min/max_monthly_rent, min_lat…max_lng}, "bbox": {…}}` gives every
  home to let in the box as a point (543 in the cell above, 93 kB), and `POST /api/listings` with
  up to 100 ids gives their details (rent a month, rooms, m², kind, the date it is free, students
  only, parking, photo on `image-lambda.boligportal.dk`, the street when shown). Live probe, the
  same cell: **200 homes placed** (the newest 200 of 543 inside: `truncated`), three requests.
  BoligPortal's robots.txt says crawling "is not permitted without written permission" and its
  terms forbid automated use without consent: recorded here for Andrew; the limits below keep it
  to a trickle on visitors' requests. Findboliger.dk (town pages with coordinates) is the
  fallback if BoligPortal turns us away for good.
- **Limits (hard, across all visitors):** Boligsiden `budget_boligsiden` 150 lookups a day, at
  most 2 requests each (300 a day); BoligPortal `budget_boligportal` 100 lookups a day, at most 3
  requests each (the map, then up to 2 batches of 100 details: 300 a day). Both `pace_*_s` 4 s
  (jittered) between lookups and between a lookup's requests, about 15 requests a minute at the
  very most. Answers cached 12 h. A spent budget or a refusal is the usual "can't fetch homes
  right now". Transports: direct, then ProxyEmpire with a Danish IP (`transports_boligsiden`,
  `transports_boligportal`).
- **3 Area links: Boligsiden's website takes the drawn area**, as its API does:
  `https://www.boligsiden.dk/tilsalg?polygon=<lon,lat|lon,lat|…|first>` (`|` as `%7C`). Checked
  2026-12-08 through a Danish IP: the page's title said "Se 467 boliger til salg", the API's count
  for the same polygon. EDC's `https://www.edc.dk/soeg/?polygon=<lat,lon,lat,lon,…>` (latitude
  first, ring left open) is read by its own JavaScript, its results unconfirmed. For rentals,
  BoligPortal's map page carries a box: `https://www.boligportal.dk/lejeboliger/?min_lat=…&max_lat=…&min_lng=…&max_lng=…`
  (the `current_url` its map API returns for the box; through a Danish IP the page said 335
  results, the map API's count for the same box).
- **4 Apology:** the fallback when a source is down, with the links above.

### France (`fr`)

Metropolitan France with Corsica, as a ring of the country plus 25 km (23 corners, box
`[-5.5, 41.11, 9.88, 51.34]`; `pipeline/hah/regions/fr.py`, `zones/fr.py`). Overseas
départements are not part of it. Research: `docs/research/2026-12-08-countries/fr.md` and
`fr-impl.md` (the overnight build). Built in the cloud on 2026-12-08 (evening): see `DATA.md`.

**Neighbourhood measure: F-EDI 2021 as published, adopted.** The French European Deprivation
Index 2021 per IRIS (MapInMed and Anticipe, Inserm U1086, Caen), on Santé publique France's Odissé:
`https://odisse.santepubliquefrance.fr/api/explore/v2.1/catalog/datasets/french-european-deprivation-index-f-edi-2021-par-iris/exports/csv`
(5.6 MB, `;`, 48,577 rows, metropolitan France only, no blanks; dataset metadata: Licence Ouverte
2.0, publisher "MapInMed et Anticipe"). Columns `iris`, `typ_iris`, `edi` (score, higher is more
deprived), `quintile`. It was left out overnight for its protected ingredients; Andrew's rule of
the same afternoon (use a published index as its publisher presents it, with a caution) brings
it in. Its ten ingredients: households without a car, overcrowding, non-owners, unemployment,
manual and lower-grade jobs, low education, and four protected ones: households of six or more,
single-parent households, foreign nationality, unmarried people. Caution shown under the filter:
"This score counts large households, single parents, foreign nationality and unmarried people
among its measures. Use it to understand an area, not to rule people out." Ranked into tenths
among metropolitan France's IRIS by homearea.info (the publishers give fifths). Its geography is
2023: 48,554 of its codes match the 2024 boundaries; 15 IRIS of merged communes have INSEE's
figures only. **Checks** (Spearman, F-EDI turned so that higher is better off): the old own index
0.80 (46,777 IRIS), mean standard of living 0.64, poverty share -0.72, unemployment -0.76, no
diploma -0.58. Spot checks (mean decile, 10 least deprived): Neuilly-sur-Seine 8.4, Versailles
7.8, Paris 7e 7.1, Paris 16e 6.3; La Courneuve 1.1, Saint-Denis 1.2, Roubaix 1.4,
Clichy-sous-Bois 1.8, Marseille 15e 1.9. Central Paris ranks lower than on income because no car
and renting count as deprivation in F-EDI. **Not used**: FDep20 (communes only, no licence
stated); homearea.info's own four-measure index (overnight build; kept in code as a check).

**Income, education, employment: INSEE, adopted** (beside the index, as plain figures).
Filosofi 2021 200 m grid (`https://www.insee.fr/fr/statistiques/8735162`; 91.6 MB zip, 2,298,582
metropolitan cells; `ind`, `men`, `men_pauv`, `ind_snv` read) summed into IRIS: the mean standard
of living (Spearman 0.975 against Filosofi's own IRIS medians over 14,046 IRIS). Census 2022 IRIS
bases for activity (`/statistiques/8647006`) and diplomas (`/statistiques/8647010`): unemployment
15-64, no diploma 15+. Licence Ouverte 2.0 (INSEE's legal page); credit "Insee". insee.fr serves
under 0.5 MB/s and does not resume.

**Boundaries: IGN and INSEE, Contours… IRIS 2024, adopted.**
`https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS` (42.3 MB `.7z`, GeoPackage in
Lambert-93), 48,569 polygons, `code_iris`. Licence Ouverte 2.0.

**Addresses and postcodes: Base Adresse Nationale, adopted.**
`https://adresse.data.gouv.fr/data/ban/adresses/latest/csv/adresses-france.csv.gz` (949 MB, rebuilt
daily; 26,130,031 rows, 25,294,560 in the box). Licence Ouverte 2.0. One byte in the file is not
UTF-8 (a lenient codec in `regions/fr.py`). 6,049 postcodes at the mean of their addresses.
Colmar (68066) and Florac-Trois-Rivières (48061) held out. Streets: 2,156,794 street-and-commune
pairs; several street words are in thousands of communes ("l'Église" about 6 MB of rows, "Jean",
"Grande", "Moulin", "Général", "Saint"), so a word still over 4 MB after the lighter-word rule is
split by town (`TOWN_SPLIT` in `find.py`: rows also filed under "leglise-colmar", which the app
looks up from the town typed). **Not needed**: La Poste's Hexasmal (no coordinates), GeoNames FR
(commune centroids; a quarter CEDEX).

**Timetables: transport.data.gouv.fr, adopted.** No national feed. The national access point's
dataset API (`https://transport.data.gouv.fr/api/datasets`, keyless) lists 568 GTFS resources;
`fr_feeds` keeps 259 (SNCF national, IDFM, seven regional aggregates, the networks outside them,
FlixBus's European file, BlaBlaCar Bus; `plan_feeds` says why each other one is left out).
Licences per dataset: 182 Licence Ouverte 2.0, 61 ODbL, 2 Licence Mobilités, 14 not stated.
Overnight build: 1,689,682 connections for Tuesday 2026-12-15; the published build (2026-12-09)
was read for Tuesday 2026-12-08: 1,661,695 connections. Six feeds unreadable (two hosts
timing out, one malformed). EPCI and département to région from `https://geo.api.gouv.fr`.

**Homes: Bien'ici, on our map and in links that carry the drawn area.** The ladder, 2026-12-08:
rung 1 (an API): none. Rung 2 (on demand): Bien'ici's `realEstateAds.json` takes a polygon; the
listings adapter (`adapters/bienici.py`, listings 0.10.0, deployed; `/healthz` "bienici": "ok")
gives rentals and homes for sale, kept where an ad's point is within 250 m of the home (most ads
blur their position). Rung 3 (a link with the area): Bien'ici's
`/recherche/{location|achat}/zone-recherchee?limite=<polyline, latitude first>&camera=<zoom>_<lon>_<lat>`,
checked in headless Chrome: the page sent the polyline unchanged as its search's `limit` for rings
of 40, 200 and 300 points (1,409 characters), a pentagon round central Lyon gave 514 rentals and
1,592 homes for sale; without `camera` it searched its default view instead. Price and bedroom
parameters not checked. SeLoger, Leboncoin, Logic-Immo, PAP: 403 with DataDome to a plain fetch;
not tried further.

### Spain (`es`)

The mainland and the Balearic Islands (`pipeline/hah/regions/es.py`; built in the cloud on
2026-12-08). Research: `docs/research/2026-12-08-countries/es.md`, build report `es-impl.md`.

**The measure: our own index, kept (Andrew's rule: a published index where one can be used).**
No current small-area deprivation index is published for Spain: the Sociedad Española de
Epidemiología's IP2011 is from the 2011 census and has no stated licence, its IP2021 is not
published (checked again 2026-12-08), and the Basque Government's 2021 index covers Euskadi
only. So the index is homearea.info's own, of clean measures: INE's Atlas de distribución de renta
de los hogares 2024 (net income per person, median income per consumption unit, share below 60%
of the median) and Censo anual 2024 (unemployment; first stage of secondary or less, and no
higher education), equal weights, at least four of five, ranked among 35,047 sections. Spearman
0.83 against IP2011 over 31,939 sections. Not read: nationality, birthplace, age, sex, household
type. No caution is needed (no protected characteristic among its ingredients).

**INE Atlas de distribución de renta de los hogares (ADRH) — adopted.** Per census section, 2024
figures on the sections of 2025-01-01, through INE's JSON service per province (table ids in
`zones/es.py`), filtered to the variables used. CC BY 4.0 (INE's Aviso legal).

**INE Censo anual de población, tables 66594 and 66592 — adopted.** Activity and education per
section, `https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/<table>.csv` (375 and 354 MB). CC BY 4.0.

**INE census section boundaries (`seccionado_2025.zip`) — adopted.** CC BY 4.0. Its folder name
isn't UTF-8: unpacked with Python.

**CartoCiudad addresses through OpenAddresses' countrywide file — adopted.**
`https://data.openaddresses.io/cache/uploads/jeffdefacto/2026-11-11-5r8yr/es_addresses.csv.zip`
(481.5 MB, no login), CC BY 4.0, "CartoCiudad, © Sistema Cartográfico Nacional (scne.es)".
Converted by `scripts/make_cartociudad_csv.py` to 13.37 million points. **Held out:** Valladolid
(47186) and Tàrrega (25217). They were Logroño and Cangas de Onís; but OpenStreetMap numbers only
15% of Spain's doors (2.25 million numbered points against CartoCiudad's 14.6 million; Logroño
16%, Cangas de Onís 2%), so a held-out address there could only come back as its street, often
hundreds of metres from the door, and the corpus measured OSM's coverage rather than the search.
Valladolid (85%) and Tàrrega (93%) are among the best covered (`scripts/es_osm_address_coverage.py`;
also Bilbao 97%, Vitoria 92%, Palma 91%, A Coruña 88%). CartoCiudad also keeps street names that
have since changed (Logroño's "Calle Milicias", "Calle García Morato"): with the register in the
index both the old and the OSM name are found.

**Postcodes:** 10,460 at the middle of their CartoCiudad doors; GeoNames ES as a fallback only.

**Timetables — adopted, with gaps.** The publishers' own files (Renfe, CRTM Madrid, EMT Madrid
without its `frequencies.txt`, FGC, Valencia, Bizkaia, Málaga, Mallorca, Vigo) and the Mobility
Database's mirror for the rest (Catalonia from ATM's integrated feed), plus FlixBus's Europe-wide
feed. Fixed on 2026-12-08:
- **Metro de Madrid**: CRTM's last public file (published 2025-05-30) runs to 2026-05-27 and no
  newer one is public without a key; its timetable is a headway per line and hour, so it is read
  on the same weekday inside its dates (`Feed.same_weekday`; the date is in the feed's
  `readOn`). **Vigo** publishes one rolling week: read the same way.
- **Andalusia's metropolitan consortia** (`mdb-2721`: Sevilla, Málaga, Granada, Cádiz interurban
  buses) is UTF-8 after all; its stop names have quotes inside quotes left undoubled (`"Oasis "
  Viveros ""`), and DuckDB's sniffer took the file for one column. Every feed is now read with
  the comma said and not strictly (`transit.read_feed`): 15,826 connections from it in the window.
- On 2026-12-15: 101 of 111 feeds with connections, 729,857 in all (689,628 before; Metro de
  Madrid 13,303, Vigo 8,546, Andalusia 15,826).
- Still thin: Ouigo and iryo (the mirror's copies expire), former FEVE lines. A free account at
  nap.transportes.gob.es would give current copies (a login: not done).

**Homes:** Fotocasa (ladder row below): on the map to rent and buy, and area links.

### Germany (`de`)

The whole country as one region, clipped to a ring of the country plus 20 km (`[5.47, 46.99,
15.43, 55.35]`; `pipeline/hah/regions/de.py`), built in the cloud (2026-12-08). Research:
`docs/research/2026-12-08-countries/de.md`. Licences below were read on each publisher's own page
on 2026-12-08.

**The measure: GISD 2023, as published (Andrew, 2026-12-08: use a public deprivation index where
one exists).** The Robert Koch-Institut's German Index of Socioeconomic Deprivation, release 2026
v0.1 (data year 2023), `GISD_Bund.tsv` pinned to commit `c29045c` of
`github.com/robert-koch-institut/German_Index_of_Socioeconomic_Deprivation_GISD`. Licence (README,
"Lizenz"): CC BY 4.0, the RKI named as source; citation Michalski et al. (2026), Zenodo,
doi:10.5281/zenodo.18983808. Its nine ingredients (education, employment, income; no protected
characteristic, so no caution) are combined per municipality (Gemeinde, 10,775 in 2023); the
published deciles `gisd_10` (1 the least deprived tenth, counted over municipalities) are turned
round to 11 − decile. **One value per municipality:** Berlin, Hamburg, Munich and every other city
is one area, and the filter's help and coverage note say so. **Boundaries:** BKG's VG250-EW at
31 December 2023 (the state GISD uses; the current 2025 file misses 25 of GISD's municipalities
after mergers), layer `vg250_gem`, `GF = 4` (land), joined on `AGS`: all 10,775 joined; the 203
boundaries without a value are unpopulated forest districts. Licence (gdz.bkg.bund.de):
dl-de/by-2-0, "© BKG (year) dl-de/by-2-0" with the data-sources note. Spot checks (published
decile, 10 the most deprived): Munich 1, Hamburg 2, Dresden 3, Berlin 5, Duisburg 10.
**Not used:** the Zensus 2022 grid (rent per m², vacancy, ownership, living space per person; no
income, unemployment or education). Rent is price, not deprivation, and would need ranking within
each housing market (our judgement); the others mostly measure city against suburb; a grid filter
would need its own 200,000-cell layer. Left for later if a rent filter is wanted.

**Addresses: the Länder's house coordinates, 15 of 16.** Read from OpenAddresses' processed output
of each Land's statewide source (one schema for fifteen layouts; `scripts/make_de_csv.py`, run on
the builder with `OPENADDRESSES_API_KEY`, which is in SSM for `hah cloud`). Bavaria sells its house
coordinates (LDBV, €0.15 an address) and publishes only building outlines openly: its addresses
are OpenStreetMap's. Licences on the publishers' pages:

| Land | Licence | Credit asked for | Postcodes in the file |
|---|---|---|---|
| Berlin | dl-de/zero-2-0 | none | yes |
| Brandenburg | dl-de/by-2-0 | © GeoBasis-DE/LGB (year), dl-de/by-2-0 | yes |
| Baden-Württemberg | dl-de/by-2-0 | Datenquelle: LGL, www.lgl-bw.de, dl-de/by-2-0 | no ("ohne Postinformationen") |
| Bremen | CC BY 4.0 | © GeoBasis-DE / Landesamt GeoInformation Bremen (year) | yes |
| Hessen | dl-de/zero-2-0 | none | no ("ohne postalische Angaben") |
| Hamburg | dl-de/by-2-0 | Freie und Hansestadt Hamburg, LGV | see DATA.md |
| Mecklenburg-Vorpommern | CC BY 4.0 | ©GeoBasis-DE/MV/CC BY 4.0 | see DATA.md |
| Niedersachsen | CC BY 4.0 | LGLN (year), CC BY 4.0 | see DATA.md |
| Nordrhein-Westfalen | dl-de/zero-2-0 | none | no |
| Rheinland-Pfalz | dl-de/by-2-0 | ©GeoBasis-DE / LVermGeoRP (year), dl-de/by-2-0, www.lvermgeo.rlp.de | see DATA.md |
| Schleswig-Holstein | CC BY 4.0 | ©GeoBasis-DE/LVermGeo SH/CC BY 4.0 | yes (cadastre's, not checked against Deutsche Post) |
| Saarland | dl-de/by-2-0 | © GeoBasis DE/LVGL-SL (year) | yes |
| Sachsen | dl-de/by-2-0 | Quelle: GeoSN, dl-de/by-2-0 | see DATA.md |
| Sachsen-Anhalt | dl-de/by-2-0 | © GeoBasis-DE / LVermGeo ST | no |
| Thüringen | CC BY 4.0 (the page's text; its licence button still links dl-de/by-2-0) | © GDI-Th | see DATA.md |

Five of these reach OpenAddresses as its own cached uploads (Brandenburg, Mecklenburg-Vorpommern,
Niedersachsen, Schleswig-Holstein, Saarland); the data and licence are still the Land's. Some
Länder write the municipality's title after a comma ("Flensburg, Stadt"): the converter keeps the
town alone. Held out for the search corpus: the town of Quedlinburg (by name: Sachsen-Anhalt's
file has no postcodes) and postcode 24937, central Flensburg.

**Postcodes:** five digits before the town. Each code at the middle of its addresses where a
Land's file carries postcodes, else GeoNames' `DE.zip` (CC BY 4.0, "a link to www.geonames.org").

**Timetables:** gtfs.de's free "Germany Full" feed (`download.gtfs.de/germany/free/latest.zip`,
370 MB; from DELFI e.V.'s national NeTEx; CC BY 4.0 per gtfs.de/en/feeds/de_full/; no shapes;
each daily rebuild covers the next 30 days, so rebuild transit within a month of publishing), and
FlixBus's European feed as coaches. The step's own choice of day skips the weeks around Christmas and New
Year, so in December no Tuesday falls inside the feed's 30 days and it picked 2027-01-12, after the
feed ends (0 connections): build with `HAH_TRANSIT_DATE=2026-12-15` (1,780,186 connections: bus
1,517,923, rail 65,819, tram 146,840, metro 48,930, ferry 281; FlixBus 99, under the 200 a mode needs). DELFI's own GTFS needs a login: not used.

**Roads:** Geofabrik's Germany extract; profile `de`: 50 in town, 100 outside, motorways 130 (no
general limit: 130, the advisory speed, also for `maxspeed=none`); `DE:urban`, `DE:rural`,
`DE:motorway`, `DE:zone30`, `walk` understood. Untuned.

**Homes: ImmoScout24, on the map and in links.**
- *On the map* (listings 0.13.0, `listings/hah_listings/adapters/immoscout.py`): the JSON API
  behind ImmoScout24's app (`api.mobile.immobilienscout24.de/search/list`) takes the drawn cell
  as an encoded polyline, rent and buy, newest first; it answered plain requests (no robot check).
  About half the homes show only a postcode and are left out (central Berlin, rent: 122 of 200
  placed; buy: 49 of 200). Limits: 150 lookups a day, 4 s apart, 2 pages of 100, 12 h cache,
  pause after a refusal; a German proxy as fallback. **Terms:** ImmoScout24's terms of use §8.2
  forbid automated queries ("Eine automatisierte Abfrage durch Skripte, Bots, Crawler … sind nicht
  gestattet"); its robots.txt allows `/Suche/`, and the API host has none. Shipped under Andrew's
  standing yes (2026-12-08: low, self-imposed limits; as BoligPortal's terms forbid it too), but
  flagged for him.
- *A link that carries the drawn area* (`immoscoutUrl`, `engine/src/portals.ts`):
  `/Suche/shape/<wohnung|haus|immobilie>-<mieten|kaufen>?shape=<base64 of a Google encoded
  polyline, latitude first, ring left open; + → _, / → -, = → .>`; checked live through Firecrawl
  (2026-12-08): the research's sample reproduces byte for byte, three kinds opened "im
  gezeichneten Suchgebiet", a 300-point ring came back whole, price and rooms obeyed.
- *Radius links* (`home_links`): `/Suche/radius/immobilie-<mieten|kaufen>?centerofsearchaddress=;;;;;&geocoordinates={lat};{lon};{km}`
  (checked with immobilie-kaufen, 2.3 km).
- Not used: Immowelt (DataDome; no coordinate or polygon parameter found), Kleinanzeigen and
  WG-Gesucht (search by their own place ids only; no coordinate link).

### Switzerland (`ch`)

The whole country as one region, clipped to a ring of the country plus 15 km (`[5.71, 45.64,
10.71, 47.99]`; `pipeline/hah/regions/ch.py`), built in the cloud (2026-12-09). Research:
`docs/research/2026-12-08-countries/ch.md`; build report: `ch-impl.md` beside it. Licences
below were read on each publisher's own page.

**The measure: the median equivalised net income per commune (ESTV, tax year 2022).** No open
deprivation index exists (Swiss-SEP 3, per building neighbourhood, is released only under a signed
research contract with the Swiss National Cohort), and nothing on income, education or work is
published openly below the commune. The Federal Tax Administration's "Statistische Kennzahlen
direkte Bundessteuer, natürliche Personen", file `statistik-dbst-np-kennzahlen-ohne-2022.xlsx`
(all taxpayers, with and without a tax bill), sheet `Gemeinden - Communes`, column
`median_reinka`: the net income of the middle taxpayer, adjusted for household size. Ranked into
tenths among the 2,148 communes (10 the highest incomes); one indicator, `income`, as Belgium's.
No protected characteristic; no caution. **One value per commune:** Zürich, Geneva, Basel, Bern
and Lausanne are each one area, and the filter's help and coverage note say so; most communes are
small (median about 1,700 people). People taxed at source are not counted. Licence: **none
stated** on the ESTV's statistics pages ("© ESTV"; federal administration content). The median
was chosen over the mean (Wollerau's mean is three times its median) and over taxable income
(net income less social deductions; it ranks almost the same). Spot checks, median equivalised
net income (CHF): Wollerau 69,600, Küsnacht 68,667, Zürich 52,550, Bern 47,550, Basel 45,300,
the median commune 46,300, Genève 38,900, Lugano 37,700, Chiasso 30,658. **Boundaries:** swisstopo's swissBOUNDARIES3D of January 2022 (the commune list
the ESTV file uses: all 2,148 joined; the 2026 release has 2,131 after mergers), layer
`tlm_hoheitsgebiet`, `objektart = 'Gemeindegebiet'`, `icc = 'CH'`, joined on `bfs_nummer`.
Licence (swisstopo "Terms of use for free geodata"): free use, changes and commercial use, with
"©swisstopo". Not used: city quarters (Zürich's 34, CC0; Basel's Wohnviertel; FSO City
Statistics): a mixed map of communes and quarters from other years and definitions would need
rescaling within each city. Worth doing for Zürich first if the flat cities matter.

**Addresses: swisstopo's official directory of building addresses** (`Amtliches Verzeichnis der
Gebäudeadressen`, one CSV, 143 MB zipped, updated daily; ©swisstopo, free geodata terms), in LV95
only: projected to WGS84 with pyproj on the builder (`make_addresses` in `regions/ch.py`). Real
addresses with a door number are kept (planned ones and the register's own sub-numbers such as
"31.1" are not); a street with two names ("Bahnhofstrasse/Rue de la Gare", Biel/Bienne) is filed
under each. 3,310,801 rows on 2026-12-09; 2,466,671 points kept (the
official addresses with a door number, almost exactly: the non-official ones are mostly second
buildings numbered "31.1"); 10,866 held out. Held out for the search corpus, one commune per language: Langnau im Emmental
(902), Delémont (6711), Biasca (5281).

**Postcodes:** four digits before the town ("8001 Zürich"), each at the middle of its addresses;
swisstopo's official directory of localities (`ortschaftenverzeichnis_plz_4326.csv.zip`, WGS84,
©swisstopo) for codes no address carries.

**Languages:** German, French, Italian and Romansh street names in one region:
`language="ch"` (the number after the street in all, German streets as one word, French and Italian
kinds first; "Str.", "Av.", "Ch.", "Rte" written out), as Belgium's `be`. Places' `name:de`,
`name:fr`, `name:it` and `name:rm` are searchable ("Genf", "Sitten", "Neuenburg").

**Timetables:** opentransportdata.swiss's national GTFS (every operator in the Swiss timetable:
SBB, BLS, PostBus, the city networks, boats, cable cars), free and without registration; terms
(opentransportdata.swiss/en/terms-of-use): "Users are not required to register or pay in order
to obtain and use the file-based data", may be processed and published, cite
opentransportdata.swiss. **The dataset is per timetable year**: `timetable-2027-gtfs2020` (from
13 December 2026) is read from this build; change `GTFS_YEAR` each December. Built for Tuesday 2027-01-12 (the step's own choice; the
2027 file covers it): 371,913 connections in the morning window (bus 314,456, tram 29,358, rail
18,421, cable cars and funiculars 8,035, metro 1,499, boats 135); no feed at zero.
FlixBus's European feed as coaches.

**Roads:** Geofabrik's Switzerland extract; profile `ch`: 50 in town, 80 outside, motorways 120
(Autostrassen 100); `CH:urban`, `CH:rural`, `CH:motorway`, `CH:trunk`, `CH:zone30` understood.
Untuned.

**Homes: Flatfox on the map, and Flatfox's search in a box link.**
- *On the map* (`listings/hah_listings/adapters/flatfox.py`): Flatfox's public JSON API, the one
  its own search page uses (checked headless, 2026-12-09): `GET /api/v1/pin/?west&south&east&north
  &offer_type=RENT|SALE&object_category=…&max_count=400` (pins in a box, newest first; no polygon:
  cut to the drawn ring here), then `GET /api/v1/public-listing/?pk=…&expand=cover_image&limit=0`
  (details, up to 2 batches of 50). Keyless; answered plain requests. Mostly rentals: in a box
  over Zürich 18 homes for sale against 400+ to rent; over 1,000 for sale nationally. A real probe
  (central Zürich, rent, 2026-12-09): 100 homes placed, 81 with a photo, 34 rooms in shared flats.
  Limits as every portal since 2026-12-08: 150 lookups a day, 4 s apart, 12 h cache, a Swiss proxy
  as fallback. **Terms:** the API is documented (`flatfox.ch/en/docs/api/`, PublicListing; the
  docs describe keys for advertisers' own resources); no terms page reachable without the cookie
  wall was found (`/en/terms/` is 404). Flagged for Andrew.
- *Box links* (`home_links`): `https://flatfox.ch/en/search/?east=…&north=…&south=…&west=…&offerType=RENT|SALE`;
  checked headless (2026-12-09): the page asked its pins for exactly that box and offer type.
- *No link that carries the drawn area:* Homegate, ImmoScout24.ch (both SMG, as Flatfox),
  Newhome and Comparis answered 403 to a plain fetch (research, 2026-12-08); not retried, since
  Flatfox gives homes on the map.

### Austria (`at`)

The whole country as one region, clipped to a ring of the country plus 15 km (`[9.29, 46.18,
17.42, 49.21]`; `pipeline/hah/regions/at.py`), built in the cloud (2026-12-09). Research:
`docs/research/2026-12-08-countries/at.md`; build report: `at-impl.md` beside it. Licences
below were read on each publisher's own page.

**The measure: homearea.info's own index of economic hardship per commune, Vienna by district
(Statistik Austria, 2024).** Austria publishes no small-area index (checked again 2026-12-09:
Statistik Austria's open-data catalogue, Stadt Wien's, data.gv.at). Everything finer than the
commune is sold (the Zählsprengel packages and the 250 m grid; income on the grid €9,267.30 a
package, for internal or scientific use), and Vienna publishes nothing socio-economic per
Zählbezirk (only counts of buildings, dwellings and workplaces). So: Statistik Austria's
"Gemeindeergebnisse der Abgestimmten Erwerbsstatistik und Arbeitsstättenzählung ab 2011"
(`OGDEXT_AEST_GEMTAB_1.csv`, **CC BY 4.0**, register count of 31 October 2024): 2,115 units (2,092
communes and Vienna's 23 districts), three measures standardised and averaged with equal weights
(`index.combine`): the unemployment rate (`ALQ_15PLUS`), the share with tertiary education
(`EDU_15_TER`) and the share with compulsory schooling only (`100 − EDU_15_SEK − EDU_15_TER`).
Two more indicators from one measure each: education (compulsory only) and employment
(unemployment). Left out: the employment rate (largely an age effect: students, early retirement),
age shares, foreign nationals, household size and families. No protected characteristic is an
ingredient; no caution. **No income:** none is open per commune (the wage-tax statistics are open
per Land only). **One value per commune:** Graz, Linz, Salzburg and Innsbruck are each one area,
and Vienna's districts hold 16,000 to 227,000 people; the help and coverage note say so, and
`plausible_accepted.json` records it. **Validation:** Spearman **0.84** against Vienna's net
income per employee by district (Stadt Wien, wage-tax statistics 2021, `vie-bez-biz-ecn-inc-sex-2002f.csv`,
23 districts). Ten inner and western districts (Innere Stadt, Neubau, Josefstadt, Alsergrund,
Währing, Mariahilf, Wieden, Hietzing, Döbling, Landstraße) rank in the least-hardship tenth of
Austria; seven (Favoriten, Simmering, Brigittenau, Meidling, Floridsdorf, Rudolfsheim-Fünfhaus,
Ottakring) in the most. Graz and Innsbruck rank 9, Salzburg 7, Linz 2 (unemployment 7.9%, and
29% with compulsory schooling only). **Boundaries:** Statistik Austria's communes of 1
January 2024 (`STATISTIK_AUSTRIA_GEM_20240101`, WFS, shapefile in EPSG:31287, CC BY 4.0): 2,115
polygons with Vienna as its 23 districts, the same list as the 2024 figures (the 2025 layer has
Söchau merged into Fürstenfeld; the 2026 layer has Vienna as one polygon).

**Addresses: the Austrian address register** (BEV, "Adresse Relationale Tabellen –
Stichtagsdaten", `data.bev.gv.at/download/Adressregister/Adresse_Relationale_Tabellen_Stichtagsdaten.zip`,
118.5 MB, record date **1 October 2026**; BEV's own product page answers 403 to curl). Licence
(the zip's `Licensing_Conditions.txt`): unlimited use, every release must quote "© Österreichisches
Adressregister, data of the record date …" (CC BY 4.0 on data.gv.at). `ADRESSE.csv` (2,529,222
rows) joined to `STRASSE.csv` (street names per commune: `GKZ` + `SKZ`) and `GEMEINDE.csv` (the
town written is the commune's name, "Wien" for Vienna). Coordinates are in three Gauss-Krüger
zones, named on each row (`EPSG` 31254, 31255, 31256): projected to WGS84 with pyproj on the
builder (`make_addresses` in `regions/at.py`). The number is the first number and its letter
("12a"; a range "16-18" is filed under 16); plot-number addresses ("GNR 1512", 17,553) are left
out: **2,509,832 addresses** kept. A rural address is written on its locality ("Obertiefenbach
9"), which the register files as the street: kept so. Held out for the search corpus: Dornbirn
(80301; OSM numbers 11,791 doors there against 11,904 in the register) and Baden (30604):
17,938 addresses.

**Postcodes:** four digits before the town ("1070 Wien"), each at the middle of its addresses in
the register. GeoNames' AT file (more codes: post office boxes, big recipients) is not needed.

**Language:** `language="at"` (LANGUAGES in `app/src/geocode.ts`, LANGUAGE_GENERIC in `find.py`):
German streets, mostly one word, with Vienna's kinds ("Zeile", "Kai", "Lände", "Gürtel");
"Str." and "…g." written out; a flat's parts after the number left out ("Neubaugasse 12/3/14",
"Stiege 2", "Top 5", "Tür 7"); "A-1070" read as 1070.

**Timetables (keyless only):**
- **Wiener Linien and Wiener Lokalbahnen** (`wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip`,
  rebuilt daily, about 99 MB; Stadt Wien OGD, CC BY 4.0): Vienna's U-Bahn, trams, city buses and
  the Badner Bahn.
- **ÖBB** (`static.oebb.at/open-data/soll-fahrplan-gtfs/GTFS_Fahrplan_2026.zip`, 174 MB, files
  inside a folder; data.oebb.at, CC BY 4.0): every train in Austria, S-Bahn included. **A file a
  timetable year:** 2026's ends on 12 December 2026, and 2027's was not out on 2026-12-09 (404).
  So the day is pinned to **Thursday 2026-12-10** (`TRANSIT_DATE`); change `OEBB_YEAR` and the
  date when 2027's appears.
- FlixBus's European feed as coaches.
- **Used (since 2026-12-10): the Mobilitätsverbünde Österreich's data platform** (`data.mobilitaetsverbuende.at`,
  "Datenlizenz Mobilitätsverbünde Österreich", an open licence, accepted once in its web page by
  Andrew's account): GTFS per Verbund for the 2027 timetable year (VOR 125 MB, Steiermark 64 MB,
  Tirol 72 MB, Oberösterreich 51 MB, Salzburg 24 MB, Kärnten 22 MB, Vorarlberg 18 MB, Linz AG
  4.6 MB, and rail 172 MB; dataset list from its public API
  `/api/public/v1/data-sets?tagFilterModeInclusive=true`). Downloads need a Keycloak token (realm
  `dbp-public`, client `dbp-public-ui`, password grant) and the accepted licence (without it: HTTP
  451). Andrew registered on 2026-12-10 (the sign-up has a reCAPTCHA); the account is
  `MOBILITAETSVERBUENDE_EMAIL` / `MOBILITAETSVERBUENDE_PASSWORD` (`.envrc`, and the builder's
  secrets). A token lasts five minutes, so the build logs in for each file (`mvo_download`). It
  reads data sets 52–58, 66 and 69 on Tuesday 2027-01-12: **296,309 connections** (run
  `20261210-185737-4442`): VOR 121,958 (Vienna's metro 8,397 and trams 25,934 among them),
  Steiermark 43,106 (Graz's trams 4,712), Tirol 28,128, Salzburg 25,370, Oberösterreich 22,937,
  Vorarlberg 21,983, Kärnten 14,350, Linz AG 10,343 (bus 6,691, tram 3,652), rail 8,074, FlixBus 60.
  Without the account the build falls back to the keyless files (86,552 connections, no buses or
  trams outside Vienna), which `hah plausible` fails (Linz). Transitland mirrors these files behind
  its own API token; the Mobility Database holds no copy.
- **The cities' own feeds (checked 2026-12-10, none keyless):** data.gv.at's catalogue holds GTFS
  only for Wiener Linien and ÖBB. Linz AG Linien publishes line shapes and stops (GML, yearly, on
  `data.linz.gv.at/katalog/linz_ag/linz_ag_linien/`) and a keyless trip-planner API (EFA XML,
  "Elektronische Fahrplanauskunft … Sollzeit", CC BY 4.0), but no timetable file: its GTFS entry
  points to the Verbünde's platform. Graz (Verbund Linie) offers a TRIAS service only after an
  e-mailed agreement (`ogdtrias@verbundlinie.at`), with no redistribution of the access data.
  Salzburg and Innsbruck (IVB): nothing found. The Mobility Database: Wiener Linien only (Bean
  Shuttle deprecated, OVapi mis-tagged AT). Transitland: every Austrian feed is its mirror of the
  Verbünde's files behind its own API token. So **the Verbünde's platform is the source** (above). A timetable could be rebuilt for Linz alone from the EFA
  API's departure boards (about 1,000 stops), a sizeable converter: not attempted.

**Roads:** Geofabrik's Austria extract; profile `at`: 50 in town, 100 outside, motorways 130
(Autostraßen, mostly `trunk`, 100); `AT:urban`, `AT:rural`, `AT:motorway`, `AT:trunk`,
`AT:zone:30` understood. Untuned.

**Homes: willhaben on the map, and willhaben's nearest-first search in links.**
- *On the map* (`listings/hah_listings/adapters/willhaben.py`): willhaben's own search pages,
  sorted by distance from the drawn cell's middle (`sort=2&lat=…&lon=…`, the site's "in der
  Nähe"), read from the page's `__NEXT_DATA__`; every advert carries its point. Up to two pages
  of 100 flats and one of houses a lookup, cut to the ring. Probe (Stephansplatz, 2026-12-09):
  22,110 flats to rent in Austria, the 200 nearest within 0.8 km; 44,657 flats for sale; 16,535
  houses for sale; 1,555 houses to rent. Adverts on Vienna's stand-in point (by the cathedral,
  for "somewhere in Vienna") and new-build projects are left out. **Terms:** willhaben's
  `robots.txt` forbids automated access altogether ("It is expressively forbidden to use spiders,
  search robots or other automatic methods"), and disallows price, size and keyword parameters;
  under Andrew's standing yes (2026-12-08) it is used with strict limits: 150 lookups a day, 3
  requests each, 4 s apart, 12 h cache, an Austrian proxy as fallback. Flagged for Andrew.
- *Links* (`home_links`, shape `circle`): willhaben's flats to rent, flats for sale and houses for
  sale, nearest the drawn area's middle first (`…?sort=2&lat={lat}&lon={lon}`). No Austrian portal
  link carries a drawn shape or a box (willhaben searches by its own area ids; ImmoScout24.at's
  `shapeId` and derStandard's map URLs not worked out).

### Poland (`pl`)

The whole country as one region, clipped to a ring of the country plus 15 km (`[13.83, 48.79,
24.43, 55.05]`; `pipeline/hah/regions/pl.py`), built in the cloud (2026-12-10). Research:
`docs/research/2026-12-08-countries/pl.md`; build report: `pl-impl.md` beside it.

**Neighbourhoods: homearea.info's own hardship index (GUS Local Data Bank + Eurostat's census
grid).** No published small-area index (looked for again 2026-12-10: GUS's poverty maps,
"Mapy ubóstwa", stop at the powiat; EUROREG's local deprivation studies of 2015-16 are PDFs of
the 2011 census; GUS's own census grid is population by sex and age only). Built as Estonia's:
- *Per unit* (GUS, Bank Danych Lokalnych, level 6, keyed API): registered unemployed as a share
  of people of working age, 2024 (variable 79214); census 2021 education of people aged 13 and
  over, as shares of those whose education is known: higher (1671257) and primary or less
  (1671263 + 1671264) of all (1671256) less not known (1671265); the gmina's share of its
  residents' PIT per person, **2023** (149128: from 2024 a new financing law sets the shares and
  small gminas jump, Perzów 2,315 to 4,384 zł), cut for the 66 cities with powiat rights to the
  gmina's part (38.34 / 48.59: their budgets carry the powiat's share too). Warsaw's 18 districts
  have their own unemployment and education; Kraków's and Łódź's delegatury have none in BDL (the
  city's figures). Left out: social assistance (as much the gmina's policy as need), anything by
  age, sex, nationality or disability.
- *Area by area*: Eurostat's 2021 grid (1 km, `EMP / Y_1564`), shared among units by PRG's
  address points; **in towns whose urban unit has at least 30,000 people aged 15 to 64, each
  square cut to the unit is an area of its own** (Wrocław, Poznań and Gdańsk are one gmina each
  in the statistics).
- `overall` = the two halves averaged; ranked in tenths of people aged 15 to 64 (equal values
  share a tenth). Indicators `employment` (grid), `education`, `income` (PIT).
- *Areas:* GUGiK's register of boundaries (PRG), cadastral units (`jednostki ewidencyjne`, 3,227:
  gminas, the town and rural parts of mixed gminas, Warsaw's districts, Kraków's and Łódź's
  delegatury), TERYT codes matching BDL's units.
- *Licences:* BDL free to reuse with the source named; Eurostat "© European Union", re-use with
  the source and changes stated; PRG free for any use. **BDL's anonymous access was exhausted on
  2026-12-10** (its variables list answered 429 to every anonymous client, the builder's too), so
  a free key was registered with `ANDREW_SIGNUP_EMAIL` (`BDL_API_KEY` in `~/Projects/beveradb/.envrc`
  and the builder's secrets; sent as `X-ClientId`).
- *Numbers:* 15,036 areas written (units outside the bigger towns, 1 km squares in them); BDL level 6
  gave unemployment for 3,899 units, education for 3,799, PIT for 2,477 gminas. Plausibility: Warsaw's
  centre is all in the upper half (accepted, as Prague's).

**Addresses: PRG address points** (GUGiK, `opendata.geoportal.gov.pl/prg/adresy/PunktyAdresowe/POLSKA.zip`,
565 MB, Last-Modified 2026-12-10; "free for any use"). One shapefile, EPSG:2180, Deflate64 in the
zip (`7z` on the builder), fields `NUMER_PORZ, KOD_POCZT, NAZWA_ULC, NAZWA_MSC, TERYT_GMI`.
`NAZWA_ULC` is the bare name for an "ulica" ("Rodzinna") and keeps other kinds written out
("Plac Wolności", "Aleja 3 Maja", "Osiedle Młodych"); a village without streets has none (the
village is then the street). A number written as two ("10/12", a building on two plots) is filed
under its first. Held out: Piotrków Trybunalski (1062011) and Konstantynów Łódzki (1008011),
14,003 and 4,758 numbers in OSM (Overpass, 2026-12-10).
8,592,574 numbered points read (all of the region's rows).

**Postcodes:** `NN-NNN` before the town, from the register (each code at the middle of its
points). 20,553 codes.

**Timetables:** no national feed. Checked 2026-12-10 (each feed's trips on Tuesday 2026-12-15):
- Rail: `mkuran.pl/gtfs/polish_trains.zip` (every operator, from PKP PLK; PKP PLK and Koleje
  Mazowieckie public-sector terms), 7,598 trips; WKD (`wkd.zip`, CC0) ends 2026-12-12: read on its
  last Tuesday (`same_weekday`).
- Cities: Warsaw (`mkuran.pl/gtfs/warsaw.zip`: buses, trams, metro as frequencies, SKM; ZTM terms),
  GZM/Katowice (`gzm.zip`, CC BY 4.0; the gtfs-proxies release has no weekday service after
  12-04), Kraków (ZTP's three files, CC BY 4.0), **Łódź** (found: ZDiT's
  `otwarte.miasto.lodz.pl/wp-content/uploads/2025/06/GTFS.zip`, current despite the path; no
  licence named), **Wrocław** (its portal moved to `open-data.cui.wroclaw.pl` with a new address
  per weekly file; ODT's mirror `data.odt.org.pl/gtfs/wroclaw-gtfs.zip`, CC0), Poznań (no licence
  named), Gdańsk (CC BY), Gdynia (CC BY), Szczecin (CC0), Białystok, Lublin, Bydgoszcz, Radom,
  Toruń, Elbląg, Ełk, Wejherowo, Gorzów (mkuran, CC0), Kielce and Rzeszów (city terms),
  Częstochowa and Zielona Góra (ODT mirrors), Rybnik, Wałbrzych, Kalisz (kasznia.net, CC BY 4.0),
  and Olsztyn, Opole, Tarnów, Płock, Legnica, Koszalin from zbiorkom.live's open copies (licence
  not found: its pages need JavaScript). FlixBus's European file.
- Rolling files (Poznań, Wrocław, Gdańsk two weeks ahead; Warsaw and rail to early January) are
  downloaded again when a week old. Not found: Bielsko-Biała, Grudziądz; almost no regional buses
  (PKS). SKM Warszawa is in both the rail and Warsaw files.
- Build (2026-12-15): 535,681 connections (bus 413,938, tram 104,217, rail 14,235, metro 3,226,
  coach 65), 48,658 stops, 29,265 trips; no feed at zero; Warsaw 124,075, GZM 66,756, Wrocław 39,270.

**Roads:** Geofabrik's Poland extract (2.1 GB); profile `pl`: built-up 50, open roads 90,
expressways 120 (`trunk` 110), motorways 140; `PL:urban`, `PL:rural`, `PL:expressway`,
`PL:motorway`, `PL:living_street`, zones understood. Untuned.

**Homes: Otodom on the map, and Otodom links that carry the drawn area.**
- *On the map* (`listings/hah_listings/adapters/otodom.py`): Otodom's own search API
  (`POST www.otodom.pl/api/query`, `unifiedSearchAds`, the query its map and list use) with the
  cell as a GeoJSON polygon, newest first, price filters; the query is sent written out (the site
  sends a hash) with `location.coordinates` added, so every advert has its point (`mapDetails.radius`
  0 for most; 100 or 500 m marked approximate). Up to 2 pages of 72 flats and 1 of houses a
  lookup; homes outside the cell dropped. Probe (central Warsaw, 2026-12-10): 145 to rent, 142 for
  sale placed; a central Warsaw box held 966 rentals of about 25,700 nationally. Limits: 150
  lookups a day, 4 s apart, 12 h cache, a Polish proxy as fallback. **Terms:** robots.txt
  disallows `/api/query` (except `?crawl=true`); terms of service not read. Standing yes; flagged.
  The map's pin call (`unifiedSearchMapPins`) clusters on a fixed grid: not used.
- *Links* (`portals: ["otodom"]`, `engine/src/portals.ts`): `otodom.pl/pl/wyniki/<wynajem|sprzedaz>/<mieszkanie|dom>/cala-polska?geometry=<encoded polyline>`,
  the same platform as Imovirtual: filtered on the server (a central Warsaw box: 966 rentals; a
  301-point ring came back whole).
- *Others tried:* OLX's API (`/api/v1/offers/?lat&lon&distance` 400 without a city id; points
  blurred; robots.txt disallows `/api/`); Gratka and Morizon (`mapBounds`/`mapArea` in their
  search, no coordinates seen); Nieruchomosci-online (a point per advert in its search page: a
  possible fallback, not built).
### Italy (`it`)

The whole country as one region: the mainland, Sicily, Sardinia and the small islands, clipped to
one ring of the country plus 15 km (`[6.39, 35.33, 18.71, 47.25]`; a hull, since the islands are
many: the sea and Corsica in it hold no data; `pipeline/hah/regions/it.py`), built in the cloud
(2026-12-10). San Marino and the Vatican are in Geofabrik's extract and so in the region, without
neighbourhood figures. Research: `docs/research/2026-12-08-countries/it.md`; build report:
`it-impl.md` beside it. Licences below were read on each publisher's own page.

**The measure: homearea.info's own index of economic hardship per small area, from ISTAT's census
of 2021.** Italy publishes no national small-area index (checked again 2026-12-10): IDISE 2023
covers 161 communes, each scaled to its own mean ("comparable only within a commune"), and IFC
and IVSM are per commune (IVSM from the 2011 census). So: ISTAT's "Basi territoriali e variabili
censuarie" (`esploradati.istat.it/databrowser/DWL/PERMPOP/SUBCOM/Dati_regionali_2021.zip`, 254.5
MB, 20 regional workbooks, **CC BY 4.0** in ISTAT's description of the data): 503,909 populated
census sections, counts. Three measures, **each indirectly standardised for age** (older Italians
left school earlier; students and the retired aren't in work): the share with lower secondary
schooling or less (`P86`+`P87`+`P88`), the share with a degree (`P90`) and the number in work aged
15 to 64 (`P101`), each as observed over expected, the expected count from the area's six broad
age bands times Italy's national rates per band (Eurostat's Labour Force Survey for 2021,
`edat_lfse_03` and `lfsa_ergan`, read 2026-12-10; 75+ estimated, as the survey stops at 74),
scaled together to the census's national totals (`NATIONAL_RATES`, `calibrated` in `zones/it.py`).
Estimating the rates from the sections themselves failed three ways (free, bounded and
shape-constrained least squares): their age structures are too alike, and too tied to what each
area is like. Ratios are shrunk towards 1 by 10 expected
people. The three are standardised and averaged with equal weights (`index.combine`) and ranked
into tenths, 10 the least hardship. Indicators: `overall`, `education` (low schooling),
`employment`. Left out: citizenship (`IT*`, `ST*`), household size (`PF*`), empty dwellings
(`A3`: holiday homes). No protected characteristic is an ingredient (age is used only to
standardise); no caution. **Income** is its own indicator: MEF's mean total income per taxpayer
per commune, tax year 2024 (Dipartimento delle Finanze, `Redditi_e_principali_variabili_IRPEF_su_base_comunale_CSV_2024.zip`,
7,897 communes; CC BY 4.0 as dati.gov.it lists it; the page states no licence). The postcode-level
file (41 cities) is not used: no postcode boundaries are open.

**Areas.** Sections are tiny (median about 50 people), so they are merged into areas of at least
1,500 residents (`MIN_POP`): a commune of fewer than 3,000 people is one area; in a larger one,
within each of ISTAT's first-level sub-communal areas (`COM_ASC1`: Rome's municipi, Milan's
municipi…), the sections are put in Hilbert-curve order through their centres and cut into runs
of at least 1,500 people (a short last run joins the one before; empty sections go with their
neighbours). **33,947 areas** from 756,376 section polygons (ISTAT's `R01_21.zip` … `R20_21.zip`,
WGS 84 / UTM 32N, CC BY 4.0), dissolved with shapely on the builder (20 minutes). Names: the
commune, and its sub-communal area where it has them ("Roma, Municipio I").

**Validation** (`scripts/it_validate_index.py`, on the builder): 62 of the 161 IDISE communes could be joined (their IDISE areas are ISTAT's sub-communal areas; the others
use areas the census file doesn't name). Spearman's rho between our score summed over each IDISE area and
IDISE (turned so both rise with less hardship): **median 0.64**, above 0.5 in 40, below 0 in 3. Rome
0.61 (146 areas), Milan 0.72, Naples 0.87, Turin 0.79, Palermo 0.92, Genoa 0.86, Bologna 0.48,
Florence 0.26. IDISE has income, work intensity and housing in it, which ours can't. Against MEF's
mean income per commune (our score summed per commune): **rho 0.73** over 7,890 communes.

**Addresses: ANNCSU** (Archivio Nazionale dei Numeri Civici delle Strade Urbane, Agenzia delle
Entrate and ISTAT; the national file `anncsu.open.agenziaentrate.gov.it/age-inspire/opendata/anncsu/getds.php?INDIR_ITA`,
336.7 MB zip, a 2.2 GB CSV of 1 December 2026; **CC BY 4.0** as dati.gov.it lists it, the
ANNCSU site states none). 27.4 million numbers, three quarters with coordinates; rows without
coordinates, without a number (`snc`) or with number 0 are left out. The file has no commune
name and no postcode: the commune's Italian name comes from ISTAT's list of communes
(`Elenco-comuni-italiani.csv`, CC BY 4.0). Street names are in capitals without accents ("VIA SAN
NICOLO'"): written in Italian title case with the accent put back ("Via San Nicolò"; `title_it`),
and OpenStreetMap's spelling wins wherever it has the street. The number keeps its letter
("12a", "12bis") and Florence's and Genoa's red numbers their "r" ("12r"). **20,440,757 addresses** kept (numbered, with coordinates)
**Held out** for the search corpus: Verona (023091) and Bergamo (016024), two of the
best-numbered cities in OpenStreetMap (`scripts/it_osm_address_coverage.py`, 2026-12-10: 97% and
93% of ANNCSU's numbers found within 60 m in OSM; for comparison Milan 62%, Rome 13%, Naples 4%:
OSM alone would not do).

**Postcodes (CAP):** five digits before the town ("20121 Milano"). ANNCSU has none and Poste
Italiane's are not open: each code at the median of OpenStreetMap's addresses that carry it
(at least three; 2.7 million tagged), else GeoNames' point (CC BY 4.0). 4,849 codes in the build.

**Language:** `language="it"` (LANGUAGES in `app/src/geocode.ts`, `tidyItalian`; LANGUAGE_GENERIC
in `find.py`; LANGUAGE_NAME_STOP in `geocode.py`): the number after the street, the kinds of
street first (via, viale, piazza, corso, vicolo, largo, lungotevere, Venice's calle, campo and
fondamenta, località, frazione…), short forms written out ("V.le", "P.zza", "C.so", "L.go"),
"n."/"civico"/"snc" dropped, "Via Roma, 12" read as "Via Roma 12", a red number ("12 rosso",
"12/r") as "12r", the stair and flat after the number left out ("scala B", "int. 4"), and the
province's two letters after the town dropped ("20121 Milano MI", "Rho (MI)"). Places show their
province (OSM level 6).

**Timetables:** no national feed is open (the national access point, `cciss.it/nap`, needs a
login). Read (`feeds()` in `regions/it.py`) on **Thursday 2026-12-10** (pinned, `TRANSIT_DATE`:
before the timetable change of 13 December, as Trenitalia's file for the new timetable is
provisional; Palermo's file ends on 2026-12-31):
- **The Mobility Database's Italian feeds** (its mirrors, keyless): Trenitalia's national file
  (built by BusOne from the NAP's NeTEx), Italo, Trenord, ATM Milano, Roma Servizi per la
  Mobilità (ATAC and the others), GTT Torino, ANM Napoli, AMT Genova, Cotral, Autolinee Toscane
  (the whole region), GEST (Florence's trams), Tuscany's regional trains, ACTV, STA (South
  Tyrol), Trentino Trasporti, TPL FVG, START Romagna, SETA, TEP, AMTAB (Bari), CTM (Cagliari),
  ARST, EAV and more. Left out as duplicates (`SKIP_IDS`): Trenitalia's regional pieces, a second
  Italo, ACTV, GTT and Trentino, Autolinee Toscane's networks one by one; and Catania's metro
  (its file ended in February 2025).
- **BusOne's own files** (`proxy.busone.app/<slug>/gtfs.zip`) for networks the Mobility Database
  lacks: TPER (Bologna), AMTS (Catania), ATV (Verona), Brescia, ATM Messina, ASF (Como),
  Autoguidovie, Arriva, Valle d'Aosta, Dolomiti Bus, CO.S.MO., ATAF Foggia, Contram, Giachino,
  GrandaBus. **Terms** (its page and `X-BusOne-Terms` header, read 2026-12-10): free for
  individuals and non-profits, other organisations need written permission; credit "BusOne
  (https://busone.app) e fonte originale"; redistribution and derivatives allowed. It asks
  clients to identify themselves (`X-BusOne-Client`, `X-BusOne-Use`): the build sends
  "homearea.info" and **`personal`** (session's call: Andrew's free, non-commercial site; check).
- **AMAT Palermo** from the city's open data (`opendata.comune.palermo.it/…/amat_gtfs.zip`, to
  2026-12-31; the Mobility Database lists it inactive).
- FlixBus's Italian feed as coaches.

**980,949 connections** on Thursday 2026-12-10, 07:00-09:00 (run `20261211-033405-59e2`): bus
919,447, tram 24,066, metro 17,440, rail 17,300, ferry 1,644, coach 229; 150,970 stops, 55,300
trips. Biggest: Autolinee Toscane 123,666, Rome 120,683, ATM Milano 62,400 (metro 9,851, tram
13,418), TPER Bologna 44,378, STA 43,350, Cotral 41,867, TPL FVG 41,006, GTT 28,839, AMT Genova
26,829, ANM Napoli 21,266, AMAT Palermo 18,622, Trenitalia 10,439 (rail 9,695), Trenord 3,984.
At zero: Valle d'Aosta's buses (no weekday service inside its dates). Not read on the day itself:
CTM Cagliari (its file starts 2026-12-11: read on Thursday 2026-12-17). EAV's trains 321 (its
buses' timetable ended 2025-10-31). FlixBus 229.

**Roads:** Geofabrik's Italy extract (2.3 GB); profile `it`: 50 in town, 90 outside, main dual
carriageways (mostly `trunk`) 110, autostrade 130; `IT:urban`, `IT:rural`, `IT:trunk`,
`IT:motorway`, `IT:zone30` understood. Untuned. ZTL (limited-traffic zones) count only where
tagged as access restrictions.

**Homes: Subito on the map, Idealista's drawn area in links.**
- *On the map* (`listings/hah_listings/adapters/subito.py`): Subito's own search by point and
  radius (`/annunci-locali/<affitto|vendita>/<appartamenti|ville-singole-e-a-schiera>/?rad=&lat=&lon=`,
  the site's "vicino a un punto"): the circle round the cell's middle that reaches its corners,
  newest first, read from the page's `__NEXT_DATA__`, cut to the ring by each advert's pin.
  Probe (central Milan, 3 km, 2026-12-10, from the Mac, direct, all 200): 885 flats to rent in
  the circle, 21 of the first 30 with a pin, 14 inside the box; 870 flats for sale, 29 of 30 with
  a pin, 11 inside; 11 houses for sale, 9 with a pin; no houses to rent. Round the Duomo at 2 km:
  432 flats to rent, every pin within 2.00 km. About a third of adverts (mostly private
  landlords) have no pin and are left out. Photos on `images.sbito.it` (in the CSP). **Terms:**
  Subito's `robots.txt` (read 2026-12-10) forbids automated access in its preamble, allows `/`,
  and disallows paging (`o=`), `/hades/`, `/li?`, `/vi/` and `/utente/`: so only page one of each
  search is fetched, and no filter parameters are sent. The JSON API behind it
  (`hades.subito.it/v1/search/items`, keyless, 100 a request) answered but its robots.txt is
  `Disallow: /`: not used (it would triple the homes per lookup; Andrew's call). Under Andrew's
  standing yes on blocks (2026-12-08): 150 lookups a day, 2 requests each, 4 s apart, 12 h cache,
  an Italian proxy as fallback.
- *Links that carry the area* (`portals: ["idealista"]`, `idealistaUrl` in `engine/src/portals.ts`):
  Idealista's `/aree/affitto-case/` and `/aree/vendita-case/` with `shape=((<polyline>))`,
  latitude first, ring closed. Fetched through Firecrawl on 2026-12-10: a 2 × 1 km box in central
  Milan gave "607 case in affitto nella tua zona disegnata", every address on the page inside it;
  a 251-point ring gave "2.327 case in vendita nella tua zona disegnata" and came back whole.
  Immobiliare.it's `vrt=lat,lng;…` could not be checked: DataDome refused an Italian proxy (403)
  and Firecrawl timed out twice. Casa.it refused (DataDome).
- *Rough links* (`home_links`, shape `circle`): Subito's radius search for flats to rent, flats
  for sale and houses for sale (`rad` in metres, rounded up to 1, 2, 3, 5, 10, 20 or 50 km; 2 and
  3 km fetched for real).

### Portugal (`pt`)

The mainland as one region, clipped to a ring of the country plus 25 km (`[-9.86, 36.66, -5.88,
42.46]`; `pipeline/hah/regions/pt.py`), built in the cloud (2026-12-09). Research:
`docs/research/2026-12-08-countries/pt.md`; build report `pt-impl.md`. **Madeira and the Azores are
left out** (session's decision): a region is one ring, the Azores are 1,400 km out in another time
zone with no timetables, and Madeira would be a small region of its own (it has two bus feeds); Spain
left out its Canaries the same way.

**The measure: our own index per parish (freguesia), because no current published one exists.**
Re-checked on 2026-12-09 under the published-index rule: the only small-area index is EDI-PT, the
Portuguese European Deprivation Index (Ribeiro et al.; figshare article 7188554, `EDI_2011.xlsx`,
no licence stated), built from the **2011** census (described on 18,084 census block groups; the
public file has a score and quintile for each of 3,082 parishes on their 2020 codes): fifteen years
old, so not shown, as Spain's IP2011 (the owner may decide otherwise). It agrees only loosely with
ours: Spearman 0.33 over 2,872 parishes (overcrowding alone 0.44, unemployment 0.32, income 0.05). INE publishes
no index. Ours is made from INE's keyless indicator service (`pindica.jsp`; CC BY 4.0 per INE's
terms page and each indicator's dados.gov.pt entry): unemployment (`0012328`), share with a degree
(`0012316`), share who finished lower secondary (`0012315`), overcrowded households over households
(`0012480` / `0012470`), all Census 2021, and the median gross income declared per taxpayer, 2024
(`0012749`; published for 787 parishes with 2,000+ taxpayers, the municipality's figure elsewhere).
Equal weights, ranked among the mainland's 2,874 parishes. Nothing about age, sex, nationality,
religion or disability goes in. Boundaries: the BGRI 2021 subsections (`BGRI21_CONT.zip`, 247 MB;
"acesso público sem restrições") dissolved by `DTMNFR21`, which is the indicators' parish code: all
2,874 joined. **Coarse in the big cities:** Lisbon has 24 parishes and Porto 7 (20,000 to 70,000
people each); the help text says so. The census's small areas (about 725 people) carry housing
counts only: not used.

**Addresses: INE's address dataset, 2,314,373 doors** (research said there was no open register:
there is). INE publishes its building register's addresses as INSPIRE Addresses
(`inspire.ine.pt/AD/atom/downloadservice.html`, down for maintenance on 2026-12-09), CC BY 4.0
("Instituto Nacional de Estatística, I.P."), and OpenAddresses serves its copy (`pt/countrywide`,
dated 2026-02-23) without a login: `v2.openaddresses.io/batch-prod/job/946702/source.geojson.gz`,
203 MB, 5,911,139 rows (one per dwelling; mainland 5,669,971). Streets are in the postal
service's short form, in capitals and often without their article ("R FLORES" for Rua das Flores):
`scripts/make_pt_addresses_csv.py` spells out the kind of street and the common titles and keeps one
row per door; the index groups a register street with OpenStreetMap's of the same words without
articles (`find.py`, `street_group_key`), so OSM's spelling is shown where OSM has the street.
OpenStreetMap numbers 609,353 doors, 15% of INE's (`scripts/pt_osm_address_coverage.py`).
Held out for the answer key: postcode areas 3000 (central Coimbra, 88% in OSM) and 7100 (Estremoz,
85%).

**Postcodes:** seven digits "1000-289" before the town; each at the middle of its INE addresses
(the four-digit area searchable alone). Not used: Eurostat GISCO's 2020 points (198,393, CC BY-SA
4.0; the register is newer and its own) and GeoNames' (a code at its locality).

**Timetables** (publishers' files first; licences as stated, mostly none):
| Feed | Source | Connections 07:00–09:00, Tue 2026-12-15 |
|---|---|---|
| CP (national rail, Lisbon and Porto suburban) | `publico.cp.pt/gtfs/gtfs.zip` | 2,793 rail |
| Metro de Lisboa | `metrolisboa.pt/google_transit/googleTransit.zip` (ends 2026-12-31) | 2,339 metro |
| Metro do Porto | linked from `metrodoporto.pt/pages/337` (the upload's number changes: read from the page) | 2,819 metro |
| STCP (Porto buses) | Porto's CKAN (`dadosabertos.cm-porto.pt`, CC0; newest upload read from the catalogue) | 26,217 bus (its file ended 2026-11-26: read on Tuesday 2026-11-24) |
| Carris Metropolitana | `api.carrismetropolitana.pt/gtfs` | 105,385 bus |
| Fertagus | `fertagus.pt/GTFSTMLzip/Fertagus_GTFS.zip` | 246 rail |
| Carris (Lisbon), Metro Sul do Tejo, Transtejo, TCB Barreiro, MobiCascais, TUB Braga, the Algarve's Vamus and town networks, AUTNA | the Mobility Database's mirror | 37,180; 1,115 tram; 76 ferry; 2,955; 8,444; 9,903; 4,891 + 6,049; 4 |
| FlixBus Europe | `gtfs.gis.flix.tech/gtfs_generic_eu.zip` | 47 coach (under 200: not offered) |

Total 210,463 connections, 23,918 stops; no feed at 0. Left out: TML's combined file (mdb-3412,
the Lisbon agencies again), Transtejo's older entry, three Leiria-area feeds that ended in 2025,
STCP's inactive catalogue entry. **Built with `HAH_TRANSIT_DATE=2026-12-15`**: Metro de Lisboa,
Metro do Porto, Carris and TCB end on 2026-12-31, and the step's own choice would have been
2027-01-12. Rebuild transit in January when their new files are out. Missing: Rede Expressos, the
north's and centre's regional buses, Porto's suburban buses (UNIR), Coimbra's SMTUC (inactive). Check:
30 minutes of transit from Rossio reaches 56 km² (walking 3.3), from Porto São Bento 49 km².

**Roads:** Geofabrik's Portugal extract, clipped to the ring; profile `pt`: 50 in town, 90 outside,
100 on vias reservadas, 120 on motorways; `PT:urban`, `PT:rural`, `PT:motorway` understood. Untuned.

**Homes: Casa Sapo on the map, Imovirtual links.**
- *On the map* (`listings/hah_listings/adapters/casasapo.py`): Casa Sapo's "Desenhar zona" map
  search, POSTed as its own script does: `SAVESHAPE` with the cell as WKT returns every advert with a
  point, then `GETRE` for price, typology, area and photo (at most 3 requests a lookup, 4 s apart,
  150 lookups a day, 12 h cache, pause after a refusal; a Portuguese proxy as fallback). Central
  Lisbon box: 680 adverts to rent (345 homes with a point), 1,912 for sale. robots.txt does not
  cover these paths; content signals `search=yes, ai-input=yes, ai-train=no`; terms page not read.
  Its ninth request in about 90 s from one IP was answered 429 ("tráfego fora do normal").
- *A link that carries the drawn area* (`imovirtualUrl`, `engine/src/portals.ts`):
  `imovirtual.com/pt/resultados/<arrendar|comprar>/<apartamento|moradia>/todo-o-pais?geometry=<encoded
  polyline, latitude first, closed>`; checked 2026-12-09 ("Desenho no mapa": 980 rentals in a
  central Lisbon box; a 300-point ring came back whole). robots.txt disallows `/api/query` and
  `?…map=1`, not `geometry=`.
- Not used: Idealista.pt (DataDome), Supercasa (Cloudflare challenge), CustoJusto (not inspected).

### Hong Kong (`hk`)

The whole territory as one region, clipped to a ring of Hong Kong plus about 3 km (`[113.78,
22.12, 114.47, 22.61]`; `pipeline/hah/regions/hk.py`), built in the cloud (2026-12-09). Research:
`docs/research/2026-12-08-countries/hk.md`; the build: `hk-impl.md` beside it.

**The measure: GHESI 2021, as published (Andrew, 2026-12-08: use a public index where one
exists).** The Health Bureau's General Household Economic Status Index, built with C&SD and the
Rating and Valuation Department from 2021 census households (method: BMC Public Health 2024,
doi:10.1186/s12889-024-21067-7, CC BY-NC-ND 4.0). Workbook per Small Subunit Group, public ArcGIS
item `cf9b4d7fbb3c4aca930095105b9f9720` (sheet `SSUG`, 2,252 areas). **Licence: none stated**
(`licenseInfo` null on the item; the dashboard has a disclaimer only; the paper says the area
figures "are available for online public access"): used under the standing decision, credited to
the Health Bureau. Ingredients: income per household member, live-in workers, owned outright,
housing type, subdivided units, saleable area per member, rateable value per foot: no protected
characteristic, so no caution. Each area's figure is the mean of its households' territory-wide
deciles (1 the most well-off): ranked into tenths here and turned round (10 the most well-off).
72 areas are merged SSUGs (`…(A)`, named "[113/24] & [113/25]"): dissolved from their parts,
found by name in C&SD's boundaries (all 72). 14 of C&SD's 2,342 SSUGs have no GHESI figure. Zones
are named after the nearest OpenStreetMap neighbourhood, suburb, town or village within 2 km.
**Boundaries:** C&SD's 2021 SSUGs on CSDI (`censtatd_rcd_1635933365202_19171`, GeoJSON in WGS84),
data.gov.hk terms (free, commercial use allowed, attribution). **Not used:** C&SD's census tables
per Large Subunit Group (income, education, housing), which could make an own index: the published
one comes first.

**Addresses: the Address Lookup Service's bulk file** (Digital Policy Office,
`www.als.gov.hk/data/ALS-GeoJSON.zip`, monthly; data.gov.hk terms). 18 district files, 182,274
buildings (the public rental flats' 3D file is not read). Read straight from the zip
(`AddressPoints(schema="rows")`): number and street, else number and village (more than half are
village houses); the town is the first part of its location name where it has one ("Shap Pat
Heung, Yuen Long" is Shap Pat Heung). Its **housing estates, named buildings and villages** go into
search as named things (`Country.named`): people give an estate where others give a postcode.
Held out for the answer key: Tseung Kwan O and Tsing Yi (by location name; OpenStreetMap has 76%
and 71% of their numbers within 50 m, so the corpus measures search rather than OSM). Chinese
names are in the file but not indexed: search folds text to ASCII, and a Chinese index needs its
own key scheme (not cheap; left for later).

**No postcodes:** Hong Kong has none (Hongkong Post). `postcode` is unset (`none` in the manifest).

**Names:** OSM writes "黃竹坑道 Wong Chuk Hang Road" in one `name` tag, with `name:en` and
`name:zh` beside it. The extract is rewritten once with English names (`hah/osm_names.py`:
`<key>:en`, else the Latin part) for every step; `addr:city` holding the whole territory ("Hong
Kong", "九龍") is dropped. A street or a name is written with its suburb or new town
(`context_kinds`), not "Hong Kong".

**Timetables:** the **Hong Kong Community GTFS** (Just Use Wheels; `files.mobilitydatabase.org/mdb-2933`,
filed under `CN` in the Mobility Database; rebuilt daily; data ODbL, code MIT): MTR (ten lines),
Light Rail, KMB, Citybus, about half the green minibuses, New Lantao Bus, MTR Bus, ferries; every
stop timed (MTR headways are the project's, built from MTR's published frequencies, not an MTR
timetable). Plus **trams and the Peak Tram from the Transport Department's feed**
(`static.data.gov.hk/td/pt-headway-en/gtfs.zip`, data.gov.hk terms), which the community feed
lacks: TD times only each trip's first and last stop, so the stops between are timed by distance
along the line (`td_trams` in `hk.py`). Not covered: red minibuses (no timetable anywhere), the
other half of the green minibuses, residents' buses, cross-boundary coaches.

**Roads:** Geofabrik's `asia/china/hong-kong` extract (38 MB; a strip of Shenzhen with it); profile
`hk`: 50 wherever unsigned, expressways 80 unless signed (70 to 110 are), `HK:urban` and
`HK:rural` 50. Untuned.

**Homes: Centaline on the map.**
- *On the map* (`listings/hah_listings/adapters/centaline.py`): Centaline's map search
  (`POST hk.centanet.com/mapproject/api/Post/Search`, no key, no cookie; `lang: en` for English
  names and pages) takes the four corners of a view and keeps to their **box**, so the cell's box
  is sent and the homes are clipped to the drawn area. Rent and sale, 100 a page, two pages a
  lookup, 4 s apart, 150 lookups a day, 12 h cache; a Hong Kong proxy as fallback. Probed
  2026-12-09 (8 requests, all 200): a box over Taikoo Shing, 97 to rent and 546 for sale; through
  the adapter, Quarry Bay and Taikoo Shing gave 200 of each, every one inside. Prices in HK$
  (rents a month), saleable area in square feet, the building's point. One agency's stock.
  **Terms:** not found; robots.txt disallows `/centanetapi/api/` (another path) and asks a crawl
  delay of 1 s.
- *A link that carries the area:* **none.** Centaline's list page takes only a hash
  (`?q=…`) that its API makes from a search (`/api/Post/CalculateHash`); its map script reads no
  coordinates from the URL (2026-12-09). Midland's list page reads none either, and its API needs
  the guest token in its page (401 without; left alone, as the research advised). 28Hse searches
  by its own district ids; Squarefoot, Spacious and House730 refused plain requests (research).
  No radius or box link either.

### Singapore (`sg`)

The whole country as one region, clipped to Singapore's subzones widened by about 400 m (the
middle of the Johor Strait at the Causeway: Johor Bahru stays out; `[103.598, 1.203, 104.095,
1.478]`; `pipeline/hah/regions/sg.py`), built in the cloud (2026-12-10). Research:
`docs/research/2026-12-08-countries/sg.md`; the build: `sg-impl.md` beside it. Everything from
data.gov.sg is under the **Singapore Open Data Licence 1.0** (read: commercial use, redistribution
and derivatives allowed; name the source, link the licence, imply no endorsement), fetched through
its poll-download API (`hah/datagov_sg.py`: a signed S3 link per request, HTTP 201 as often as
200, about three calls in ten seconds without a key).

**The measure: our own "Type of home" score per URA subzone** (no published small-area index:
the research's search stands). From the General Household Survey 2025's residents by subzone and
type of dwelling (`d_59f9cd511cc4ba054f4007f9c3bbe405`): each resident's home is a rung (1- and
2-room HDB 1, 3-room 2, 4-room 3, 5-room and executive 4, condominium and other flats 5, landed 6;
"Others" left out), a subzone's score is the mean rung, ranked into tenths over the **217
subzones with 500 or more residents** (236 have any). Validated against GHS 2025 planning-area
figures: Spearman **0.74** with the share of working households earning S$15,000 a month or more
(29 areas), 0.46 with the share of graduates. Adding floor area (`d_10013e9a…`) made it worse
(0.64): left out. Not used: the subzone tables by ethnic group and by age and sex (protected).
Words: "Type of home", from "Smaller public flats" to "Private and landed homes", with the
income levels' words; the help text says it is not income and not an official index.
**Boundaries:** URA Master Plan 2019 subzones, no sea (`d_8594ae9ff96d0c708bc2af633048edfb`, 332
polygons, WGS84), joined by name (all match).

**Addresses: OneMap's register, the 2020 copy topped up with OneMap's current answers**
(2026-12-11). The base is the community copy `github.com/xkjyeah/singapore-postal-codes`,
`buildings.json` (141,726 records gathered 2017-2020; the copy says OneMap's Open Data Licence and
has none of its own: used under Andrew's include-all rule, credited to SLA's OneMap). **OneMap's
own search** (`/api/common/elastic/search`, token from Andrew's free account, registered
2026-12-11; `hah/regions/sg_onemap.py`) answers a six-digit postal code with every building that
has it; there is no bulk download, and a shorter prefix is fuzzy (bus stops, house numbers) and
stops at 100 results, so it is read one code at a time at 220 calls a minute (OneMap allows 250),
every raw answer kept (`sg/onemap-search-2026-12.jsonl.gz` in the S3 cache; a build never calls
OneMap). A full pass over every known code (about 124,000) would take nine to ten hours: it was
stopped (Andrew, 2026-12-11: too long for one region) after **40,432 codes** (every known code
from 009901 to 418413, in order: postal sectors 00 to 41, the centre and the inner ring), then **gap-filled** with the 1,804 codes HDB's blocks, GeoNames
and OpenStreetMap (`addr:postcode`, 28,410 codes from Overpass) have that neither the copy nor the
pass had asked: **42,236 codes asked, 40,980 answered, 51,639 buildings**. For a code asked,
OneMap's answer replaces the copy's (47,670 of the copy's rows were asked: 46,424 unchanged, 704
codes no longer answered and left out); every other code keeps the 2020 copy's rows. **New
since 2020: 1,950 codes** that only HDB, GeoNames or OSM knew of. Then **HDB's blocks** for any
code still missing (`d_16b157c52ed637edd6ba1232e026258d`, 13,509 blocks; their street from the
other blocks with HDB's street code, else GeoNames). Terms (read 2026-12-11): OneMap's Terms of
Use; its data under the Singapore Open Data Licence; credit "OneMap, Singapore Land Authority".
The token lasts three days: the harvest logs in with `SINGAPORE_ONEMAP_EMAIL` and
`SINGAPORE_ONEMAP_PASSWORD` (`/api/auth/post/getToken`) for a fresh one. To finish the pass later:
`uv run python -m hah.regions.sg_onemap harvest --finish` carries on where it stopped (about 80,000
codes, six hours). Every address is block (or house) number and street, its planning area as the
town. **The register's building and estate names** are named things in search (a name on three
buildings or more, or ending "Estate" or "Conservation Area", is an Estate at their middle;
otherwise a Building with its address). Held out for the answer key: Clementi and Serangoon
planning areas.

**Postal codes:** six digits, one per building (`PostcodeFormat(r"\d{6}", shard 2)`, "Postal
code", areas by the first two digits, "Postal sector"): the register's, HDB's blocks, then
GeoNames (`SG.zip`, CC BY 4.0) for any code neither has: **123,547 codes** (122,098 before the
2026-12-11 top-up). Typed as "560123",
"Singapore 560123" or "S(560123)" (`tidySingapore` in `app/src/geocode.ts`).

**Language (`language: "sg"`):** English, the number first. "Blk"/"Block" before the number and
the unit ("#05-67") are dropped; short street words are spelled out (Bt, Jln, Lor, Upp, Ctrl,
Nth, Sth, Kg, Tg, Hts, Pk, C'wealth, Ind; Ave, St, Rd, Dr, Cres were already); Malay kinds of
street that come first (Jalan, Lorong, Lengkok, Persiaran, Taman) are never the word a street is
filed under (`LANGUAGE_GENERIC["sg"]`). OSM's `name` is English (no `english_names`).

**Timetables: a feed made here** (`hah/regions/sg_transit.py`): no official GTFS.
**Buses: LTA DataMall's BusRoutes and BusServices, read directly since 2026-12-13** (API
AccountKey `SINGAPORE_DATAMALL_ACCOUNT_KEY`, from `datamall.lta.gov.sg/content/datamall/en/request-for-api.html`,
also in SSM `/homearea/env/` and GitHub secrets; the older `SINGAPORE_DATAMALL_KEY` is an Extended OBU
Library SDK key, which the API answers with 401). 500 rows a call, a second apart, cached raw once a month
as `transit/sg/datamall-<dataset>-<YYYYMM>.json`. 587 services, 782 directions. **Headways from
BusServices** (AM peak 06:30-08:30, AM off-peak to 17:00 and before 06:30, PM peak to 19:00, PM off-peak
after; the middle of each range of minutes; the build refuses the feed if under 90% of bus trips get them):
759 directions, 7 from the 2021 RushOwl feed (`mdb-1076`), 16 every 12 minutes, 12 with no weekday
service. Without a working key the same BusRoutes rows come from **busrouter.sg's raw copy**
(`github.com/cheeaun/sgbusdata`, `data/v1/raw/bus-routes.datamall.json`, MIT; cached as
`transit/sg/sgbusdata-raw-bus-routes-datamall.json`) with 2021 headways. **Times between stops** from
DataMall's road distances at **16 km/h**, stops included, at least 30 s (DataMall's first and last buses
imply a median 18 km/h end to end on empty roads; the per-stop first-bus times are whole minutes and go
backwards on 40% of routes, so they are not used as run times). Licence: Singapore Open Data Licence
(DataMall's API terms). Stops' names and places: busrouter.sg (`stops.min.json`).
**MRT and LRT: DataMall's GTFS Schedule (Train), since 2026-12-13** (`GTFSScheduleTrain`; the API answers
a signed S3 `link`, lower case, valid 15 minutes; cached as `transit/sg/datamall-GTFSScheduleTrain-<YYYYMM>.zip`,
read as its own feed `sg-train`). Feed version 0.1, 2025-01-01 to 2026-12-31: **it runs out at the end of
December**; the monthly re-read should pick up LTA's next one (check January's refresh). Checked: East-West
Jurong East to City Hall 28.5-29.5 minutes on 1,010 trips, North-South stations 2-3 minutes apart.
Before 2026-12-13 the MRT and LRT were OSM's route relations timed at 50 s a stop plus 0.052 s a metre.
**279,824 connections** on 2026-12-15 (bus 260,654, MRT 16,141, LRT 3,029; 286,035 before). From Raffles
Place, transit 30 reaches 104.6 km² against 12.3 walking (113.3 before; bus 30 47.9, train 30 90.4, 94.8
before: LTA's trains are a little slower than the estimate was) (`hah plausible`). The made bus feed has one weekday service, 2026-01-01 to 2027-12-31. Cached as `transit/sg/sg-network-v2.zip`: bump the
version when the module changes.

**Roads:** Geofabrik's `asia/malaysia-singapore-brunei` extract, clipped; profile `sg`: 50
wherever unsigned, expressways 90, trunk 70, residential 40; `maxspeed` is numeric. Untuned.

**Homes: 99.co on the map, and 99.co links round the area.**
- *On the map* (`listings/hah_listings/adapters/ninetynine.py`): the search API 99.co's website
  calls (`GET www.99.co/api/v11/web/search/listings`) with `query_type=user_location`,
  `query_coords` and `radius_max` (metres): the homes within the radius, nearest first, each
  with its building's point, price (S$, rents a month), beds, baths, floor area, HDB/condo/landed,
  year built, listed date, photo (pic2.99.co, in the CSP). Found in its scripts on 2026-12-10: a
  `map_bounds` box alone, or a point with any other query type, is ignored (all 23,208 rentals
  come back). The cell's middle and the radius to its farthest corner are sent (at most 4 km);
  homes are cut to the area; rooms in shared flats are tagged `roomShare`. Up to two pages of
  50, 4 s apart, **150 lookups a day**, 12 h cache. **Its pages sit behind Cloudflare, its API
  not:** direct (browser fingerprint) answered from the US and through a Singapore proxy; the
  transports are direct, ProxyEmpire (SG), Firecrawl. Probed with 6 requests (4 through
  Firecrawl). **Terms:** not read (the site's pages refuse plain fetches).
- *Links* (`home_links`, shape `circle`): the same search on 99.co's site
  (`/singapore/rent|sale?query_coords=…&query_type=user_location&query_limit=radius&radius_max=…`),
  the radius rounded up to 1-4 km. Checked through Firecrawl: Ang Mo Kio's rent link showed "322
  properties for rent near my location", the API's count. No portal carries a drawn shape.
- *Tried:* PropertyGuru (Cloudflare challenge, every route), HDB's Flat Portal API
  (`api.homes.hdb.gov.sg`, 403 with its own Origin and Referer; behind a queue page), PropNex
  (answers, but no box or coordinates in its lists): not built.

### Mexico (`mx`)

The whole country as one region, clipped to a ring of the country plus 15 km (`[-118.55, 14.38,
-86.54, 32.88]`; `pipeline/hah/regions/mx.py`), built in the cloud (2026-12-09). Research:
`docs/research/2026-12-08-countries/mx.md`; build report `mx-impl.md`. The ring, simplified
outwards, takes in sea and a strip of Texas, Guatemala and Belize: the Mexican extract has no data
there, and the map is cut to Mexico's land.

**The measure: CONAPO's Índice de marginación urbana 2020, as published**, per urban AGEB (INEGI's
census tract; median 1,512 people): 50,790 tracts in all 32 states, 98.9 million of 126 million
people. File `conapo.segob.gob.mx/work/models/CONAPO/Datos_Abiertos/Marginacion/IMU_2020.zip` (16 MB;
`IMU_2020.xls`, read with `xlrd`), page `gob.mx/conapo/documentos/indices-de-marginacion-2020-284372`,
gob.mx open data ("Libre Uso MX", attribution; the terms page itself not read). Eleven ingredients,
all shares of people or homes (school attendance 6–14, basic education 15+, health cover, drainage,
electricity, piped water, earth floors, fridge, internet, mobile phone, overcrowding): **no protected
characteristic, so no caution**. A higher `IM_2020` is less marginalised (DP2 method); ranked into
tenths, 10 the least marginalised. Beside it, two of our own sums of its published shares
(standardised, equal weights): education (`P6A14NAE`, `SBASC`) and housing (`OVSDE`, `OVSEE`, `OVSAE`,
`OVPT`, `OVHAC`); Spearman with the overall tenths 0.83 and 0.86. **Rural Mexico is unshaded**:
CONAPO's locality index (`IML_2020`) is on another scale and isn't mixed in. Not used: CONEVAL's
rezago social per AGEB (61,430 tracts but five grades, no score; the site may disappear with
CONEVAL). Boundaries: INEGI's Marco Geoestadístico 2020 (`mg_2020_integrado.zip`, 258 MB), layer
`00a`, `Ambito = 'Urbana'`, EPSG:6372 from the `.prj`; `CVEGEO` joins all 50,790 (INEGI "Términos de
libre uso": commercial use allowed, credit "Fuente: INEGI"). Each tract is named after the nearest
OpenStreetMap neighbourhood or suburb within 1.5 km (most colonias are mapped so) and its
municipality ("Roma Norte, Cuauhtémoc"), else CONAPO's locality names.

**Addresses: INEGI's geographic addresses via OpenAddresses, 12.9 million doors** (the research found
no register: there is one). OpenAddresses' `mx/countrywide` (INEGI's data preserved by digital-guard,
`preserv-MX` `_pk0002.01`; "INEGI TERMS OF FREE USE OF INFORMATION", attribution, no share-alike),
job 793708 of 2026-03-20, served without a login at
`v2.openaddresses.io/batch-prod/job/793708/source.geojson.gz` (849 MB): 31,236,822 rows with
municipality, state, colonia and a five-digit postcode; 16.5 million are "SN" (no number).
`scripts/make_mx_addresses_csv.py` (run on the builder) keeps rows with a door number ("230A";
"999-A" is "999A"; lots like "5006L12" dropped), title-cases the capitals ("Calle 3 de Mayo"), drops
streets INEGI couldn't name ("CALLE NINGUNO", "OTRO SIN REFERENCIA", "RASGO MONTE"), and one row per
number per street per municipality: 12,864,270 (`mx/inegi-addresses.csv.gz`, 154 MB); 12,752,808
in the ring after 111,462 held out. OpenStreetMap numbers 1.1 million doors, 7.7% of INEGI's (`scripts/mx_osm_address_coverage.py`), but
Guanajuato's were imported: held out for the answer key, Irapuato (99.3% of 85,084 doors) and Lagos
de Moreno, Jalisco (95.9% of 26,405). Mexico City's rows carry the city, not the alcaldía, as people
and OpenStreetMap write it.

**Postcodes:** five digits before the town ("06700 Ciudad de México"), each at the middle of its
INEGI addresses; GeoNames' `MX.zip` (CC BY 4.0, 32,448 codes) for codes no address has.

**Timetables: every schedule feed on Codeando México's transport data hub** (`hdtp.codeandomexico.org`,
its list `…/api/feeds`, each publisher's file mirrored at `…/gtfs/<code>.zip`, refreshed 2026-12-04;
licences as the hub gives them). No national feed; FlixBus has no Mexican feed (`gtfs_generic_mx.zip`
403). Connections between 07:00 and 09:00, Tuesday 2026-12-15 (`HAH_TRANSIT_DATE`):
| Feed (hub code) | Publisher, licence | Connections |
|---|---|---|
| `mex-cdmx-cdmx` | SEMOVI, Mexico City (Metro, Metrobús, RTP, Trolebús, Tren Ligero, Cablebús, Tren Suburbano, concession corridors, Pumabús); CC BY 4.0; frequency-based | 380,852 (bus 365,029, metro 13,889, light rail 1,002, Cablebús 872, rail 60) |
| `mex-cdmx-cdmx-metrobus` | Metrobús's own; ODC-By 1.0 | 28,843 bus |
| `mex-cdmx-elinsurgente` | Tren El Insurgente (Banobras; made by Codeando México); ODC-By 1.0 | 89 rail |
| `mex-jal-jalisco-setran` | SETRAN Jalisco (Guadalajara's Mi Tren, Mi Macro, buses; Puerto Vallarta; Lagos de Moreno; Tepatitlán); not stated | 523,340 (bus 521,342, metro 1,998) |
| `mex-yuc-yucatan-vayven` | Va y Ven (Mérida, Valladolid, Tizimín); not stated | 50,528 bus |
| `mex-qro-queretaro-qrobus` | Qrobús; not stated (file ends 2026-10-17: read on 2026-10-13) | 57,172 bus |
| `mex-oax-oaxaca-binnibus`, `-huatulco`, `-salinacruz` | SEMOVI Oaxaca; ODC-By 1.0 or not stated | 30,153; 841; 18,061 bus |
| `mex-mich-zamora` | Dirección de Movilidad de Zamora; CC BY 4.0 | 28,381 bus |
| `mex-ags-ags` | Aguascalientes; CC BY-SA 4.0 (file ended 2025-12-31: read on 2025-12-30) | 24,171 bus |
| `mex-mex-jilotepec`, `mex-bcs-cabosanlucas` | Estado de México; IMPLAN Los Cabos | 6,186; 21,861 bus |

Total 1,170,478 connections, 40,176 stops; **no feed at 0**. **Mexico City's SEMOVI feed** (file of
2024-12-19, the latest; Mobility Database `mdb-1830`, "inactive") runs twelve of its thirteen
services, Metro's and RTP's among them, to 2025-12-31: its span holds 2026-12-15 but only one small
2026 service does, so Metro would have been at 0. It is read on the same weekday a year before,
inside its 2025 services (`Feed.within`, new): frequencies hardly change. Metrobús is in both
SEMOVI's feed and its own (duplicate connections do no harm). **Left out: Toluca**
(`mex-mex-toluca`, made from OSM): every one of its 622 routes every 5 minutes from 05:00 to 23:00
(a placeholder) with a stop every few metres (469 a trip): 7.7 million connections in two hours,
twenty times Mexico City's. **And four timed at one made-up speed**: Oaxaca's concession routes,
Puerto Escondido, Uruapan and Zitácuaro run every trip at 48.7 km/h as the crow flies (city buses in
the other feeds average 13 to 18), every 5 to 8 minutes; from central Oaxaca they made 30 minutes by
bus reach 176 km², twice Mexico City's. Most feeds are frequency-based estimates (`frequencies.txt`), and
several carry placeholder dates (2000–2100); every hub feed is read on the same weekday inside its
own dates. **Missing: Monterrey, Puebla, León, Tijuana, Juárez, Torreón** (no open feed found).
Intercity coaches (ADO, ETN, Primera Plus): none open.

**Roads:** Geofabrik's Mexico extract (650 MB), profile `mx` (session): autopistas 110, open roads
80, built-up 50, local streets 30 (Mexico City's local limit; topes slow most others); `MX:urban`,
`MX:rural`, `MX:motorway`, `MX:trunk` understood. Untuned.

**Search:** language `es` with Mexico's forms (`tidySpanish`, `app/src/geocode.ts`): "#12" and
"No. 12", "Int. 4", "Depto. 302", "Local 5" dropped, "C.P. 06700" read as the postcode, a colonia
part ("Col. Roma Norte", "Fracc. …", the town's "Centro") left out when a town follows it, "CDMX"
and "D.F." read as Ciudad de México, states' short forms at the end ("N.L.", "Gto.", "Edo. Méx.")
written out, "Blvd.", "Calz.", "Priv.", "Cda.", "Prol.", "Cto.", "And.", "Rtno." spelled out, a
street named after a date ("Calle 5 de Mayo 12") keeps its date (the door number is the last
number; INEGI's spelled-out days are written in figures by the converter), and Mérida's "Calle 60
#500 x 55 y 57" read as door 500 on Calle 60.

**Homes: Inmuebles24 on the map, then Casas y Terrenos; Mercado Libre box links.**
- *On the map* (`listings/hah_listings/adapters/inmuebles24.py`): Inmuebles24's own website search
  (`POST /rplis-api/postings`, Navent's platform, Grupo QuintoAndar), the cell as a polygon in
  `coordenates` ("lat lon" pairs), newest first, 30 a page, 2 pages (60 homes a lookup); 100 lookups
  a day, 4 s apart, 12 h cache, **only through a Mexican residential IP** (ProxyEmpire): Cloudflare
  answers 403 "Just a moment" to the Mac's curl and a Safari fingerprint. Boxes of about 4 × 5 km:
  Monterrey 1,334 to rent and 1,346 for sale, central Guadalajara 889 to rent, central Mexico City
  2,699 for sale and 2,702 to rent. Its terms forbid any "máquina, software, herramienta, agente u
  otro mecanismo para navegar o buscar" but its own (item (e), read through Firecrawl); robots.txt
  doesn't disallow `/rplis-api/`. Andrew's standing yes on blocks, with the limits above.
- *Then* (`adapters/casasyterrenos.py`): Casas y Terrenos' map search (`POST /api/search`, the
  cell's box, nearest the middle first, 240 a page, 2 pages; homes outside the area dropped; 150
  lookups a day, direct, the proxy as fallback). Mexico City 869 for sale and 304 to rent,
  Guadalajara 2,075 and 790, Monterrey 37 and 59 (thin). Its terms forbid scripts, robots and
  crawlers; no robots.txt (404).
- *Links*: no Mexican portal takes a drawn area in a link (Inmuebles24 keeps a drawn area in the
  page; `?coordenates=` in a URL is ignored: it showed the national 31,521). **Mercado Libre's map
  view by box** (`inmuebles.mercadolibre.com.mx/<renta|venta>/_DisplayType_M_item*location_lat:S*N,lon:W*E`):
  checked through the Mexican proxy on 2026-12-09, Monterrey box 1,349 to rent and 1,435 for sale
  (the page names the box as its location filter), central Mexico City 934 flats to rent. It lists
  land and premises too.
- Not built: Lamudi, Vivanuncios, Propiedades.com and Mercado Libre's own listings answered 200
  through the Mexican proxy (they refused plain requests in the research). Mercado Libre's API needs
  an OAuth token (403 keyless).
- Photos: Inmuebles24's from `img10.naventcdn.com/avisos/`, Casas y Terrenos' from its S3 buckets and
  `cdn.casasyterrenos.com` (in the CSP); photos on agents' own hosts are dropped.

### Chile (`cl`)

Continental Chile with Chiloé and the southern islands as one region, clipped to a ring of the
country plus 15 km (`[-76.12, -56.28, -65.82, -17.15]`; `pipeline/hah/regions/cl.py`), built in the
cloud (2026-12-10). Easter Island and Juan Fernández are out. The default view opens on Santiago
(the country is 4,300 km long). Research: `docs/research/2026-12-08-countries/cl.md`; build
report: `cl-impl.md` beside it.

**The measure: homearea.info's own index of education and work per urban census zone**
(`pipeline/hah/zones/cl.py`), from INE's Censo de Población y Vivienda 2024. **The published
small-area index was checked first and is out of date:** the Observatorio de Ciudades UC's ISMT
(keyless ArcGIS, `services9.arcgis.com/kKJR3Qt68ohAWuet/…/ISMT_2022_actualizado/FeatureServer/20`,
4,846 zones; CC BY-NC 4.0) is the 2017 census on 2017's zones, which don't match 2024's; no 2024
edition by 2026-12-10 (the Observatorio's services, the `ismtchile` package's site, a web search).
The Ministry of Social Development's Índice de Prioridad Social is per commune, Santiago region
only. So, as Portugal beside a 2011 index, our own from the fresh census:
- *Table:* `storage.googleapis.com/bktdescargascenso2024/Datos_agregados/Base_zona_localidad_CPV24.zip`
  (2.9 MB; `;`-separated, decimal comma, suppressed cells `*`): 15,006 rows, 5,161 urban zones
  (`AREA_C` 1, 16.0 million people), 9,845 rural localities (median 106 people: left unshaded) and
  each commune's "contenedor comunal" (`COD_ZONA` 999: people the census couldn't place; no
  boundary, left out). Zones under 100 people aren't ranked: **4,835 ranked zones**.
- *Index:* mean years of schooling of adults (`prom_escolaridad18`), the share of workers who are
  managers, professionals or technicians (ISCO 1–3 of 1–9; the armed forces, 0, in neither: the
  usual stand-in for income, which the census doesn't ask) and unemployment
  (`n_desocupado / (n_ocupado + n_desocupado)`), standardised, equal weights, tenths (10 the
  least hardship; hardship wording). Beside it: `education` (schooling) and `employment`
  (unemployment) from one measure each, and `housing` (overcrowded homes, homes beyond repair,
  households living in another's home: the ISMT's own housing ingredients, on 2024 figures).
  Left out: indigenous peoples, migrants and nationality, religion, disability, age, sex, marital
  status and household make-up. No caution needed. Schooling and skilled work correlate 0.93
  (Spearman), schooling and employment 0.66; the index and housing 0.52.
- *Check against the ISMT (2017):* per commune (mean of zones, 316 communes in both), Spearman
  0.72. Lowest communes: Curanilahue, Lota, Cartagena, La Pintana, Lo Espejo, Coronel; highest:
  Vitacura, Providencia, Las Condes, Ñuñoa, La Reina, Lo Barnechea.
- *Boundaries:* INE's Cartografía Censo 2024, national GeoPackage
  (`…/Cartografia/GPKG/Cartografia_censo2024_Pais.zip`, 765 MB), layer `Zonal_CPV24` (SIRGAS 2000,
  EPSG:4674), `ID_ZONA` (a number) joined to the table's (Santiago's region: 1,865 polygons, 1,863
  rows). Each zone is named after the nearest OSM neighbourhood or suburb within 1.5 km and its
  commune ("Bellavista, Providencia"), else the commune.
- *Licence* (`ine.gob.cl/terminos-de-uso-y-licencia-de-datos-abiertos`, read in research): **CC
  BY-SA 4.0**: what we derive (the index, the zone tiles) is offered under the same licence.

**Addresses: INE's census addresses via OpenAddresses** (the research found no register: there is
one). OpenAddresses' `cl/countrywide` (INE's geocoded addresses preserved by digital-guard,
`preserv-CL` `_pk0004.02`; "Chile government transparency law", attribution to INE, no
share-alike), job 942462 of 2026-10-23, served without a login at
`v2.openaddresses.io/batch-prod/job/942462/source.geojson.gz` (116 MB): 4,219,988 rows with
commune and region, no postcode. `scripts/make_cl_addresses_csv.py` (run by the build when the CSV
is missing) keeps 3,650,239: a door number (leading zeros dropped; "SN" left out: 167,624), a
street INE could name ("SIN NOMBRE" and bare numbers like "6", Calle or Pasaje unknown, left out:
92,662), one row per number per street per commune (309,463 repeats: flats). INE writes most
streets without their kind and many without accents ("IRARRAZAVAL"): at build time each takes the
spelling of the OSM street nearby with the same name less its kind and accents ("Avenida
Irarrázaval"; `osm_spelling` in `regions/cl.py`), so a street is one entry spelled as people write
it. OpenStreetMap numbers about half of INE's doors in Santiago's richer communes and far fewer
elsewhere (Overpass, 2026-12-10: Vitacura 55%, Ñuñoa 51%, Las Condes 45%, Santiago 35%, Puerto
Montt 20%, Valdivia 11%, Concepción 8%): **Vitacura and Ñuñoa are held out** for the answer key.
Overture's addresses for Chile were not checked (INE's file is the government's own).

**Postcodes: none** (session). Correos de Chile's seven-digit codes are almost never written; the
only open list (GeoNames' `CL.zip`, CC BY 4.0) has 346 codes, one per commune. `hah validate`
allows a region without postcodes (Hong Kong's precedent).

**Timetables:**
- *Santiago:* DTPM's GTFS (Red buses, Metro, EFE's Tren Nos and Rancagua services, the airport
  bus), keyless, its current file read from `www.dtpm.cl/index.php/noticias/gtfs-vigente` at build
  time (`GTFS_20261114_v2.zip`, 12.8 MB, valid to 2026-12-31; the name changes with each service
  plan, about every two months). Licence not stated. **Day pinned to Tuesday 2026-12-15**
  (`TRANSIT_DATE`; 8 December is a holiday).
- *The regions' city buses:* the División de Transporte Público Regional (Ministerio de
  Transportes) publishes GTFS for 19 systems on `dtpr.gob.cl` (keyless; licence not stated): Gran
  Valparaíso (139 routes), Gran Concepción (102), Temuco (34), Antofagasta, Iquique–Alto Hospicio,
  Calama, Tocopilla, Puerto Montt, Osorno, Valdivia, Villarrica, Castro, Quellón, Punta Arenas,
  Buin–Paine, Tomé, Linares, Quintero–Puchuncaví and Chillán (2022). One agency each, three weekly
  services, every trip timed. **Their calendars end on 2025-12-31** (the site was rebuilt on
  2025-12-08 and the files not refreshed): each is read on the same weekday inside its own dates
  (`Feed.same_weekday`). The URLs change with each upload: the current ones are the files attached
  to the site's "GTFS" pages (`dtpr.gob.cl/wp-json/wp/v2/pe?search=gtfs`, then
  `/wp-json/wp/v2/media?parent=<id>`).
- *Coaches:* FlixBus's Chilean feed, `gtfs.gis.flix.tech/gtfs_generic_chile.zip` (568 kB; 26 routes,
  Iquique to Puerto Montt; `gtfs_generic_cl` answers 403), times in UTC.
- *Not used:* the Red Regional app's backend (`phone.dtpr.transapp.cl`, keyless, current, 23
  cities including Rancagua, Talca, La Serena–Coquimbo, Arica, Copiapó, Ovalle and Metro
  Valparaíso's trains): unofficial, worked out from the app by a third party, and its files have
  stops, routes and service hours but no trip times (a timetable would have to assume frequencies):
  **for Andrew to decide**. The Mobility Database's and datos.gob.cl's 2016 files (Temuco, Coquimbo,
  Rancagua, Talca) answer 404. **Missing:** Rancagua, Talca, La Serena–Coquimbo, Arica, Copiapó,
  Ovalle, and every EFE regional train (Metro Valparaíso, Biotrén, Corto Laja, Santiago–Chillán):
  no GTFS anywhere (a student's Biotrén file on GitHub has no licence and a broken time zone).

**Roads:** Geofabrik's Chile extract (353 MB), profile `cl` (session; Ley de Tránsito): autopistas
120, trunk 100, open roads 100, built-up 50, primaries 70 and secondaries 60 (most are city
avenues), residential 40; `CL:urban`, `CL:rural`, `CL:motorway`, `CL:trunk` understood. Untuned.
Admin levels 2 (Chile, home), 4 (regions, shown after a place), 6 (provinces), 8 (communes).

**Search:** language `es` with Chile's forms (`tidySpanish`, `app/src/geocode.ts`): "Pje."/"Psje."
(Pasaje), "Av."/"Avda.", "Gral.", "Pdte.", "Libertador B. O'Higgins", a flat or office after the
number ("Depto. 502", "Dpto 21", "Of. 301", "Block 3 Depto 21") left out, and a region as the last
part ("…, Santiago, Región Metropolitana", "RM", "V Región", "Región del Biobío") left out.

**Homes: Goplaceit on the map, then Portal Inmobiliario; Portal Inmobiliario box links.**
- *On the map* (`listings/hah_listings/adapters/goplaceit.py`): Goplaceit's website map list (GET,
  the cell's box), every home with its own point, flats and houses together, up to 500 a request,
  2 pages; plain requests (a Chilean ProxyEmpire IP as fallback); 150 lookups a day, 4 s apart,
  12 h cache. Probe (2026-12-10, 5 requests): a Providencia box, 117 to rent and 461 flats for sale,
  all inside it. Prices come in US dollars at Goplaceit's fixed rate (947.8 pesos, inferred: 67 of
  112 prices land on round pesos at it) and are turned back to pesos to the nearest thousand. No
  address or title; small photos. Its robots.txt disallows the website's map and listing pages,
  not the API host.
- *Then* (`adapters/portalinmobiliario.py`): Portal Inmobiliario's map view of the box (Mercado
  Libre's; a 1.4 MB page of 100 homes with titles, photos and points; UF prices turned into pesos at
  the page's rate), one page of flats and one of houses, **only through a Chilean residential IP**
  and often stopped by Mercado Libre's captcha wall anyway (the probe: one page through, the next
  try from another Chilean IP walled; Firecrawl walled): 40 lookups a day. Mercado Libre's terms
  forbid automated access; the wall is an active block (Andrew's standing yes, strict limits).
- *Links*: no Chilean portal takes a drawn area in a link. **Portal Inmobiliario's map view by box**
  (`portalinmobiliario.com/<arriendo|venta>/<departamento|casa>/_DisplayType_M_item*location_lat:S*N,lon:W*E`,
  Mercado Libre's scheme): checked through the proxy, the Providencia box answered "100 de 417
  inmuebles en esta área", every one inside it (only `arriendo/departamento` was fetched; a person's
  own browser passes the wall). TocToc builds a `viewboard=W,S,E,N` link in its code, but the page
  still showed the whole commune: not used.
- Tried and not built: TocToc (its search API answers 403 `recaptcha_required`; its commune pages
  carry points but take no box), iCasas (no coordinates in its lists; its map endpoint is disallowed
  in robots.txt), inmuebles.mercadolibre.cl (a proof-of-work bot check). Yapo (Cloudflare 403),
  Económicos (no coordinates) and Houm not retried. Mercado Libre's API needs a token (403 keyless).
- Photos: Goplaceit's from `goplaceit.s3.amazonaws.com` and `gpi-resized-img.s3.amazonaws.com`,
  Portal Inmobiliario's from `http2.mlstatic.com` (in the CSP).

### Estonia (`ee`)

The whole country as one region, clipped to a ring of the country plus 15 km (`[21.55, 57.36,
28.48, 59.83]`; `pipeline/hah/regions/ee.py`), built in the cloud (2026-12-09). Research:
`docs/research/2026-12-08-countries/ee.md`; build report: `ee-impl.md` beside it.

**The measure: homearea.info's own index of hardship, in two halves** (`pipeline/hah/zones/ee.py`).
Estonia publishes no deprivation index (looked for again: nothing at settlement or asum level;
Statistics Estonia's own 1 km grid is population by sex and age only; its old grid map
application is closed). Two sources, each the finest of its kind:
- *Eurostat's Census 2021 grid* (1 km, V3 of 2026, `Eurostat_Census-GRID_2021_V3.zip`, 566 MB;
  the Estonian squares read once into a small cache file): `EMP / Y_1564`, people employed per
  person aged 15 to 64. 13,332 Estonian squares with people of working age. Each square's counts
  are shared among the areas it touches by the address register's homes in each (every flat
  counted), so a square half town, half forest goes to the town. Areas with fewer than 100 people
  of 15 to 64 pool with their municipality's other small areas. Licence (the zip's `read.me`):
  "Copyright European Union 2026", re-use with the source named and changes stated.
- *Statistics Estonia's census 2021 tables by place of residence* (keyless PxWeb API, POST,
  JSON-stat; CC BY-SA 4.0, share-alike): `RL21132` activity status (unemployment rate, ages 15 to
  64) and `RL21302` education (ages 25 to 64: basic or less, and higher). Its places are the 79
  municipalities, Tallinn's 8 districts, Kohtla-Järve's 5, about 50 towns listed as settlement
  units of their own, and 32 "rest of the municipality" rows: every area maps to one (none left
  without). Its code is county, municipality, settlement unit and kind (`003707840176L6`
  Haabersti), which is how areas are matched.

`overall` is the two halves with equal weight (the area's employment rate; its census unit's
three measures standardised and averaged), then ranked **into tenths of people aged 15 to 64,
not of areas** (`people_deciles`): ranked by area, 4,000 villages fill the tenths and all 84 of
Tallinn's asumid land in the top two. Indicators: `overall` (featured, "Hardship"), `employment`
(the grid rate) and `education` (per census unit). Left out: the grid's age, sex, birthplace and
moving columns; every census table about ethnic nationality, language, citizenship, religion,
disability, household or family; `RL21142` (main source of subsistence: its benefits include
students' allowances, which mark Tartu). No caution needed. Nothing published to validate
against.

**Areas:** Statistics Estonia's settlement units of 2021 (`SA_ASULAD_2021.zip`, 4,712, CC BY-SA
4.0), with the 13 units that the Land and Spatial Development Board's unofficial areas
(`mitteametlikud_piirkonnad.shp.zip`, refreshed daily; its open data licence) cover whole
replaced by their asumid or unofficial districts: Tallinn's 8 districts by 84 asumid, Tartu by 33,
Pärnu, Narva, Viljandi, Rakvere, Elva, Võru, Maardu, Kehra, Loksa. 4,872 areas, 4,627 with a
figure.

**Addresses: the national address system (ADS)**, Maa- ja Ruumiamet, extract 17 "valid addresses
with postal code" (`vv17_20261120_004740.zip`, 29.7 MB, 1,375,834 rows). The extract list
(`aks.geoportaal.ee/aks-open-api/public/valjav6te`) answered HTTP 500 on 2026-12-09, so the file is
named in the module (rebuilt every 30 days under a new name; once in the cache it stays).
`viitepunkt_x` is the northing, `viitepunkt_y` the easting (the description has them reversed).
Made into one row per door (313,667: flats counted, not kept; "Uus tn 15" filed as "Uus 15", as
OpenStreetMap writes it) and 435,745 other addresses (farm names, no number) for postcodes and
homes; road and forest parcels ("… L9", "… metskond 146") dropped. Held out for the corpus:
Viljandi linn and Saue vald. Licence (Land Board's address page): "ADS data is open data, so
there is no license agreement"; name the Land Board as the provider.

**Postcodes:** five digits before the town ("10117 Tallinn"), each at the middle of its addresses in
the same extract.

**Language:** `et` (the number after the street; "tn"/"tänav" dropped and "maantee", "puiestee"
written short as the index has them).

**Timetables:** the ministry's national GTFS (`eu-gtfs.remix.com/estonia_unified_gtfs.zip`,
mdb-3235, rebuilt daily; "open data freely available to anyone", no licence named); peatus.ee's
own URL is dead. FlixBus's European feed as coaches.

**Roads:** Geofabrik's Estonia extract; profile `ee`: 50 in town, 90 outside, 100 on the dual
carriageways where untagged; `EE:urban`, `EE:rural`, `EE:living_street`. Untuned.

**Homes: City24 on the map, through Firecrawl; no links.**
- *On the map* (`listings/hah_listings/adapters/city24.py`): City24's own search API, read from its
  website's code (2026-12-09): `GET api.city24.ee/et_EE/search/realties?address[cc]=1&tsType=rent|sale
  &unitType[]=Apartment&unitType[]=House&order[datePublished]=desc&itemsPerPage=100
  &boundingBox[nw]=lat,lon&boundingBox[se]=lat,lon`: every listing with its own point, price,
  rooms and bedrooms, area, year built, date, photo. Cloudflare's managed challenge refuses it
  direct and through an Estonian residential IP; **Firecrawl's enhanced proxy gets the JSON** (one
  credit a lookup). A real probe (Tallinn's old town, rent): 100 homes, all with a photo and a
  point. Limits: 60 lookups a day, one request each, 12 h cache. Terms: not found (the site is
  behind the challenge). City24's public MCP endpoint (`mcp.city24.ee/_mcp`, keyless) searches by
  place name only, without coordinates: not used.
- *kv.ee* (the largest) and *kinnisvara24.ee*: their pages answer through an Estonian IP
  (ProxyEmpire), but kv.ee's map API answers `missing_token` (a token its browser check sets) and
  kinnisvara24.ee's search sits behind a Turnstile check. kinnisvara24.ee's robots file names
  `polygons`/`hulknurk` and `bounds` parameters; kv.ee's map takes `lat`, `lng`, `distance` (a
  circle) and a `poly` hash. Neither could be confirmed to show the area, so no links ship.

## Researched on 2026-12-08, not yet shipped

**The queue of countries to add next is the "At a glance" table below** (kept current: a
country leaves it when it ships). A new session asked for "more countries" starts there: pick the
easiest rows first, read the country's report, build with `hah cloud` (`ADDING-A-REGION.md`).
Shipped since this research: Denmark (2026-12-08, #91); France, Spain and Germany (2026-12-09,
#98, #97, #105); Canada as one region (2026-12-09, #100); Portugal, Hong Kong, Switzerland, Estonia, Mexico and Austria (2026-12-09/10); Chile, Poland and Brazil (2026-12-10); Italy and Singapore (2026-12-11). Their notes below are kept as history.

The whole country as one region (Andrew: whole countries, as Canada; not the research's five IBGE
regions), clipped to a ring of the country plus 15 km (`[-74.72, -34.48, -34.05, 6.01]`;
`pipeline/hah/regions/br.py`; Fernando de Noronha and Trindade left out), built in the cloud
(2026-12-10). Research: `docs/research/2026-12-08-countries/br.md`; build report `br-impl.md`.

**The measure: homearea.info's own index of economic hardship from IBGE's 2022 census, per census
sector, small sectors merged.** No current small-area index is published (checked again
2026-12-10): IPEA's IVS and Atlas Brasil's IDHM per UDH and CIDACS's Índice Brasileiro de Privação
(IBP) are all from the 2010 census. So, from IBGE's "Agregados por Setores Censitários" (national
CSVs on `ftp.ibge.gov.br/Censos/Censo_Demografico_2022/`, semicolon-separated, Latin-1; a count of
one or two is suppressed as `X`, read as 1): the household heads' mean monthly income
(`…Rendimento_do_Responsavel/Agregados_por_setores_renda_responsavel_BR_20260508_csv.zip`: `V06001`
heads, `V06004` mean), literacy (`…alfabetizacao_BR.zip`: `V00900`/`V00901` people of 15 or over who
can/can't read and write) and the homes (`…caracteristicas_domicilio2_BR_20250417.zip`, 80 MB: mains
water `V00111`, the toilet's drain `V00309`…`V00316`, rubbish `V00397`…`V00402`, a bathroom of the
home's own `V00494`/`V00495`). Three parts, standardised and averaged with equal weights
(`index.combine`): the log of income, literacy, and basic services (the mean of four standardised
shares: no mains water, no sewer or septic tank joined to it, no rubbish collection, no bathroom of
its own). **Ranked into tenths within each state** (session's decision: ranked across the country,
nearly all of central São Paulo fell in the top tenth; Canada ranks within each province for the
same reason). Indicators: overall (hardship words, as the US index), income, education (literacy),
housing (basic services). **No protected characteristic is an ingredient** (colour or race,
indigenous, quilombola, kinship and demography tables not read; nor any variable split by the
head's colour, race or sex): no caution. **Sectors merged:** 468,099 sectors with a median of 414
people; each one under 1,000 people joins its touching neighbour group with the fewest people,
smallest first, within its municipality and never across a favela's edge (IBGE's `CD_FCU`) or
between town and countryside (`zones/br.py`, `merge_groups`). Figures are summed from the
sectors' counts. Boundaries: IBGE's sector mesh with attributes, one GeoPackage per state
(`…/malha_com_atributos/setores/gpkg/UF/<UF>/<UF>_setores_CD2022.gpkg`, unzipped; SIRGAS 2000,
read as WGS84). Each zone is named after its biggest sector's favela, bairro, subdistrict or
district, with the municipality ("Consolação, São Paulo"). **Licence:** IBGE's data is free to
use citing the source ("Fonte: IBGE"); its terms page was not read. IVS/IDHM were not used as a
check (2010, and their download is a JavaScript app).

**Addresses: IBGE's national address list (CNEFE, Censo 2022)**, 27 state files
(`ftp.ibge.gov.br/Cadastro_Nacional_de_Enderecos_para_Fins_Estatisticos/Censo_Demografico_2022/Arquivos_CNEFE/CSV/UF/<code>_<UF>.zip`,
4.8 GB): 111,102,875 rows (one per dwelling or establishment), in capitals without accents, the
street in three columns (kind, title, name) and no town name (the municipality's code).
`scripts/make_br_addresses_csv.py` (run by the geocode step on the builder; 30 minutes) keeps a row
per number per street per municipality with a point of level 1 to 4 (the door, a flat moved off it,
estimated on the street, the block face): **51,769,747 doors**; 27,132,472 rows have no number
("SN") and 32,175,750 are more flats at a door. Names are title-cased without accents ("Rua
Doutor Joao de Barros"): `find.py` groups Portuguese street names without accents, articles and
titles, so OpenStreetMap's spelling (with accents) is shown wherever OSM has the street. The town
written is the municipality's own name from IBGE's sector table. **Brasília's addresses aren't
streets and numbers** ("SQS 308 Bloco A"): CNEFE files them as names without a number, so the
Federal District keeps only 17,663 doors (its CEPs still give a point each). Held out for the
search corpus: Cruz Alta (Rio Grande do Sul, `4306106`; OSM numbers 98.2% of its 21,370 doors) and
Mucuri (Bahia, `2922003`; 97.3% of 14,231), chosen with `scripts/br_osm_address_coverage.py` on the
builder (OSM has 1.69 million numbered points in Brazil; Curitiba 64%, Fortaleza 40%, Recife 20%).

**Postcodes (CEP):** eight digits written "01310-100", last in an address ("…, São Paulo - SP,
01310-100"); each at the middle of its CNEFE addresses, the first five digits an area of their own
("01310"). GeoNames is truncated for Brazil (one "-000" code per municipality) and the postal
service's directory (DNE) is sold.

**Language:** `language="pt"`, Portugal's, with Brazil's forms in the shared tidy-up
(`tidyBrazilian` in `app/src/geocode.ts`): parts after a hyphen ("Rua Augusta, 123 - Consolação,
São Paulo - SP"), the state's two letters ("- SP", "/RJ") left out, the bairro between the street
and the town left out, "CEP" before the code left out and a code before the town put last, the flat
after the number ("apto 42", "bloco B", "casa 2", "sala 501", "fundos") left out, and the short forms
"Rod.", "Cel.", "Mal.", "Pres.", "Gov.", "N. Sra.", "Jd.", "Vl.", "Pq.". Titles CNEFE and OSM give
or leave out (Marechal, Governador, Deputado, Vereador, Senador…) are not part of a street's key.

**Timetables (keyless only; read for Tuesday 2026-12-15, `TRANSIT_DATE`, as Belo Horizonte's,
Curitiba's and ARTESP's files end on 2026-12-31):**
- São Paulo: **SPTrans** (`sptrans.com.br/umbraco/Surface/PerfilDesenvolvedor/BaixarGTFS?memberName=sptrans`,
  keyless at this URL; frequency-based, to 2027-07-01), its buses with the Metrô's and CPTM's lines;
  **ARTESP** (`dadosabertos.artesp.sp.gov.br`, CC BY; the file of 2026-12-03), São Paulo state's
  intercity and EMTU's metropolitan lines (Grande São Paulo, Campinas, Baixada Santista, Sorocaba).
  A new ARTESP file every month or two, under a new resource id: change the URL.
- Rio de Janeiro: SMTR's city buses and BRT (the Mobility Database's mirror, `mdb-3721`; the
  publisher's `dados.mobilidade.rio/gtfs/schedule`, CC BY 4.0, answers again).
- Belo Horizonte: BHTRANS and its supplementary lines (`mdb-9`, `mdb-687`; to 2026-12-31).
- Curitiba: URBS, a volunteer's weekly conversion (`github.com/benaytms/urbs-gtfs`).
- Recife: Grande Recife's buses, metro and VLT (`mdb-3704`; the publisher's URL didn't answer).
- Fortaleza: METROFOR (`info.metrofor.ce.gov.br/gtfs_file`); ETUFOR's buses from its December
  2022 to March 2023 file (`mdb-1863`), the last with weekday trips: the current one (April to July
  2026, `mdb-3692`) has trips only for Saturday's and Sunday's services.
- Porto Alegre: EPTC (`mdb-7`, September to December 2025, the latest; read on the same weekday
  inside it). Ceará's intercity buses (ARCE, `mdb-2935`, to 2025-12-31).
- **Left out:** Natal's community feed (`github.com/gustavo186/gtfs_onibus_natal`, from Moovit's
  data): a median 40.6 km/h as the crow flies, a tenth over 74: estimated, not timetabled.
  Salvador's only files are an unofficial 2024 copy in a university's repository (LabIA-UFBA).
- **Not found keyless (checked 2026-12-10):** Brasília (Semob-DF publishes none; an
  access-to-information request was filed in October 2026), Salvador, Campinas' city buses (EMDEC),
  Goiânia, Manaus, Belém, Vitória, Florianópolis, the Metrô's and CPTM's own feeds (SPTrans's
  carries their lines), Rio's MetrôRio, SuperVia, VLT and ferries, Trensurb, CBTU. FlixBus has no
  Brazilian feed (403). The jqueguiner/gtfs catalogue's Brazilian city feeds are synthesised.
- **2,232,578 connections** between 07:00 and 09:00 on 2026-12-15, 90,995 stops, no feed at 0:
  SPTrans 871,801 (metro 11,036, CPTM 4,782), Rio 348,523, ARTESP 278,210, Grande Recife 173,781,
  BHTRANS 173,244 + 18,550, Curitiba 118,084, EPTC 116,612, ETUFOR 100,653, ARCE 32,676, METROFOR 444.

**Roads:** Geofabrik's Brazil extract (2.1 GB); profile `br` (Código de Trânsito Brasileiro art.
61): rural dual carriageways 110, single 100; in town arterials 60, local streets 30; primary 70 and
secondary 60 (town arterials as often as rural highways). `BR:urban`, `BR:rural` understood. Untuned.

**Homes: QuintoAndar on the map, ZAP Imóveis after it; ZAP's and VivaReal's map views in links.**
- *On the map* (`listings/hah_listings/adapters/quintoandar.py`): QuintoAndar's own box search
  (`apigw.prod.quintoandar.com.br/house-listing-search/v2/search/list`, POST, keyless), rent and
  sale, two pages of 100, newest first, cut to the polygon by each home's point. Probe
  (2026-12-10): central São Paulo 3,578 to rent and 8,646 for sale in the box; central Campinas 556
  and 2,573. Strongest in the big cities. robots.txt allows `/` and `/imovel/<id>`; terms not read
  in full. Then **ZAP Imóveis** (`zapimoveis.py`): Grupo OLX's glue API with a viewport, through a
  Brazilian residential IP (Cloudflare refuses others): central São Paulo 9,001 to rent and 37,026
  for sale; 24 a page. It is asked only when QuintoAndar refuses or fails. Limits: 150 (QuintoAndar)
  and 100 (ZAP) lookups a day, 4 s pace, 12 h cache, a pause after a refusal (standing yes).
- *Links* (`home_links`, shape `box`): ZAP Imóveis to rent and for sale, VivaReal to rent
  (`…/aluguel/?transacao=aluguel&viewport={east},{north}%7C{west},{south}`; checked through the
  proxy: 30 of 30 inside the box). They show commercial listings too. No Brazilian portal link
  carries a drawn shape.
- Refused or not usable: Mercado Livre's map URL (reCAPTCHA through the proxy and Firecrawl), OLX
  (answers through the proxy but ignores the area; no coordinates), VivaReal's API (the same adverts
  as ZAP's), QuintoAndar's links (a place name only). Imovelweb not tried.

#98, #97, #105); Canada as one region (2026-12-09, #100); Portugal, Hong Kong, Switzerland, Estonia, Mexico and Austria (2026-12-09/10); Brazil (2026-12-10). Their notes below are kept as history.
Two rules changed after the reports were written (Andrew, 2026-12-08): use a published index
wherever one exists, with a short caution if it counts protected characteristics (so "a check
only" verdicts on published indices no longer stand); and getting round a portal's block is a
standing yes, with strict self-imposed limits (so "refused" homes blockers are worth a retry).

The same session researched more countries than it shipped. Two were built and then held back;
the rest have a research report and nothing else. The full notes are in
`docs/research/2026-12-08-countries/` (`<cc>.md`; build reports `<cc>-impl.md`): read a country's
report before starting on it. Every URL was fetched that night unless a report says unverified,
and "unverified" is repeated here wherever it matters.

### Built but not shipped

France moved to "Countries added on 2026-12-08" when it was finished (evening, built in the cloud).

#### Spain (`es`)

Finished on 2026-12-08 (evening) in its own PR: see "Spain (`es`)" above, under the countries
added that day. What held it back, and what was done:
- The place-name shards `de`, `la` (11.8, 11.2 MB) and `ca` (6.8 MB): names are no longer filed
  under "de" and "la", nor under Spanish articles (`LANGUAGE_NAME_STOP["es"]`: "el" alone was
  5.4 MB after the first fix), and a shard still over 3 MB is split by three letters
  (`geocode.namesSplit`, read by the app).
- Address search at 56 to 67%: most misses were the held-out municipalities themselves, where
  OpenStreetMap numbers 16% (Logroño) and 2% (Cangas de Onís) of the doors, so the answer could
  only be a street hundreds of metres away, or a street renamed since the cadastre's name. Held
  out now: Valladolid and Tàrrega (85% and 93%). And the app reads Spanish addresses as people
  write them ("C/", "Avda.", "nº", "s/n", a comma before the number, floor and door after it)
  and puts "Lugar Onao 19" at the hamlet.

### Researched only

#### Canada beyond Ontario (`ca`)

*Shipped (see above); kept as the research record.*

No overall grade in the report. **By province**, as with US states: Quebec next, then British
Columbia and Alberta, Manitoba, Saskatchewan, a "Maritimes" region, Newfoundland and Labrador;
the territories last or never. **Measure:** our own index per dissemination area from the 2021
Census Profile (keyless API, all 57,936 areas in one request). The published index (CIMD 2021)
has a protected ingredient in every dimension: a check only. Weakness: 2020 incomes and May
2021 jobs (pandemic), a 25% sample. **Addresses and postcodes:** the National Address Register
(1.67 GB, split by province; about 16.9 million addresses, estimated): a new reader.
**Timetables:** no national feed; 134 active keyless feeds in the Mobility Database (Quebec 31).
**Homes:** Redfin.ca answers the US adapter (sales; only `market=ontario` tried); Kijiji for
rentals (radius); REALTOR.ca, Rentals.ca, Zumper, Zolo, Point2Homes and REW refused; no area
link. **Quebec needs** French street words (type before the name), Centris (answered, not
examined) and Ottawa-Gatineau's other half. **Blocker: the complete boundary file is behind
Statistics Canada's browser check (one manual download).**

#### Denmark (`dk`)

*Shipped (see above); kept as the research record.*

**Medium.** **Measure:** no published index; our own from Statistics Denmark's parish tables
(keyless API, CC BY 4.0): unemployment (KMSTA005) and education (KMST007A). Weakness: two
ingredients, no income below municipality, and parishes are coarse in cities (several of 20,000
to 40,000 people; about 2,104 live parishes). **Addresses and postcodes:** OpenStreetMap, which
a bot syncs daily from the official register (2,616,196 house numbers, in effect all of them);
four-digit postcodes from the same addresses. **Timetables:** Rejseplanen's national feed,
keyless, 53.4 MB, 26 agencies (licence CC BY 4.0 from a search snippet: unverified).
**Homes:** Boligsiden's keyless API takes a polygon (for sale; 218 hits in a box over Odense);
Findboliger's pages for rentals (coordinates in the page, by town); BoligPortal, Boliga and
Boligzonen refused. EDC links carry a drawn area (`polygon=lat,lon,…`, read in its own JS; the
result not confirmed in a browser). **Blocker: parish boundaries (and the address register)
moved behind a free Datafordeler account and API key when DAWA closed on 2026-10-01. Everything
else is ready: it needs the owner to create the account.** (The account and key exist since
2026-12-08 and the pipeline side is built: see "Denmark (`dk`)" above.)

#### Germany (`de`)

*Shipped (see above); kept as the research record.*

**Medium-hard.** **Measure: there is no small-area one.** GISD 2023 (Robert Koch-Institut, CC BY
4.0) is built per municipality and is flat inside cities (all 191 Berlin postcodes share one
score); the Zensus 2022 grid has rent per m² (98.1% of people at 1 km) but no income,
unemployment or education. The report suggests GISD plus rent ranked within the Kreis, on the
1 km grid, or GISD alone with flat cities: **the owner's choice**, since the first is a price
proxy. **Addresses:** 15 of 16 Länder publish house coordinates (15 files; none for Bavaria;
licences read from OpenAddresses, not the publishers); OpenStreetMap has 20.9 million house
numbers and would do for a first build. **Postcodes:** OpenStreetMap's own postcode areas
(8,327). **Timetables:** gtfs.de's free national feed (370 MB, CC BY 4.0, about 30 days ahead,
no shapes); DELFI's own needs registration. **Homes:** ImmoScout24 and Immowelt refused (robot
check, DataDome); Kleinanzeigen and WG-Gesucht answer but search by their own place ids.
**ImmoScout24's drawn-area link (`/Suche/shape/…?shape=`, base64 of an encoded polyline,
decoded from a public sample) needs one check in a real browser** before it ships. **Built
2026-12-08: see "Germany (`de`)" above** (GISD as published, the Länder's coordinates, ImmoScout24
on the map and in links).

#### Hong Kong (`hk`)

*Shipped (see above); kept as the research record.*

**Medium.** **Measure:** the Health Bureau's General Household Economic Status Index 2021:
2,252 small subunit groups (median 1,293 people), no protected ingredient. Weakness: no licence
stated, and 72 merged areas must be dissolved from their parts (the 1,738 larger groups need
only 3). **Addresses:** the government's Address Lookup Service bulk file (182,274 buildings, in
English and Chinese); OpenStreetMap has about 36%. **No postcodes exist:** search has to index
estate and building names instead, and needs a "no postcodes" setting. **Timetables:** the
community feed (Just Use Wheels, ODbL) has the MTR and fully timed stops but lacks trams and
half the green minibuses; the official feed has no MTR and times only each trip's first and last
stop. Both are filed under `CN` in the Mobility Database. **Homes:** Centaline's keyless search
takes a box (not a polygon: clip it), rent and sale, and a hash link carries the box (its map
view unverified); Midland answered 401 without its page-embedded guest token (**the owner's
decision**); Squarefoot, Spacious and House730 refused. No hard blocker.

#### Italy (`it`)

*Shipped (see "Italy (`it`)" above); kept as the research record.*

**Medium to hard.** **Measure: no national small-area index and no small-area income.** Our own
from ISTAT's 2021 census sections would have two domains only (education, employment), and the
**503,909 populated sections are tiny** (median 52 people in Liguria): they must be merged to
500 to 1,500 people first. Checks: IDISE 2023 (161 communes, comparable only within a commune)
and tax income by commune. **The owner decides whether two domains are enough**, or whether
income by commune is shown beside it. **Addresses:** ANNCSU is open (CC BY 4.0; 27,427,853 rows,
75.6% with coordinates, no postcode in it). **Postcodes:** GeoNames (4,736 codes at place
points). **Timetables:** no national feed (the access point is behind a login); 106 active feeds
in the Mobility Database, and a third party's proxy (BusOne) with Trenitalia's national file,
free for personal and non-profit use. Gaps: Sicily and most of the south. **Homes:**
Immobiliare.it, Idealista and Casa.it refused; Subito answered with coordinates (its robots file
forbids automatic access). Immobiliare's drawn-area link (`vrt=lat,lng;…`) comes from a
scraper's documentation: not confirmed, needs a check by hand.

#### Portugal (`pt`)

*Shipped (see "Portugal (`pt`)" above); kept as the research record. Two findings changed: INE's
address dataset is open (2.3 million doors, via OpenAddresses), and Imovirtual takes a drawn area
in a link (`geometry=`).*

**Medium.** **Measure:** our own index per parish (3,092 freguesias) from INE's keyless
indicator API (CC BY 4.0): unemployment, education, overcrowding, and income where published
(787 parishes; the municipality's otherwise). Weakness: Lisbon's 24 and Porto's 7 parishes hold
20,000 to 70,000 people each, and the 2021 census sections (about 725 people) carry housing
figures only. **Addresses:** no open register; OpenStreetMap has about 17% of buildings.
**Postcodes** stand in: seven digits is one street, and Eurostat GISCO's file has 198,393 with
their own points (CC BY-SA 4.0). **Timetables:** no national feed; rail (CP), Lisbon, Porto,
Braga and the Algarve; missing Rede Expressos and the north's and centre's regional buses.
**Homes:** Casa Sapo answered with coordinates and takes a drawn polygon by POST (fetchable, not
linkable); Imovirtual answered (no coordinates in its list); Idealista.pt and Supercasa refused.
No area link verified (Idealista's `shape` is unverified). Madeira and the Azores are left out.
No decision is waiting: the cost is the coarse measure and thin addresses.

#### Switzerland (`ch`)

**Medium.** **Measure: commune level only.** The federal tax administration's key figures per
commune (2,131; median equivalised net income, tax year 2022; no licence stated). Half the
population lives in the 177 communes of more than 10,000, and Zürich is one commune of about
440,000. The small-area index (Swiss-SEP) needs a signed contract. Cities could be filled one by
one (Zürich's 34 quarters are open, CC0). **Addresses and postcodes:** swisstopo's official
directory (3,310,801 addresses, in Swiss coordinates only: project them). **Timetables:** one
keyless national feed (290 MB); its address carries the timetable year and changes each
December. **Homes:** Flatfox's keyless API gives pins in a box (1,000 at most; no polygon),
mostly rentals (18 for sale in a box over Zürich; its terms unread); Homegate, ImmoScout24,
Newhome and Comparis refused. No area link; Flatfox's own page takes a box (effect unverified).
**The owner decides whether a commune-level measure is good enough to ship.**

#### Austria (`at`)

**Medium to hard.** **Measure: commune level only**, with Vienna as 23 districts: our own index
from Statistik Austria's commune table (CC BY 4.0; unemployment, education, employment rate; no
income). 109 units of more than 10,000 people hold 49%. Everything finer is sold (income on the
250 m grid: €9,267.30 a package, for internal or scientific use). **Addresses and postcodes:**
the national address register (2,523,036 addresses, each row in one of three coordinate zones,
named per row). **Timetables: no keyless national feed** (registration and a licence agreement);
keyless are Vienna's network and ÖBB's trains only, so nothing for Graz, Linz, Salzburg,
Innsbruck or regional buses. **Homes:** willhaben answered with coordinates on every listing
(search by its own area ids); ImmoScout24.at, derStandard and immowelt.at answered too. No area
link found, and rough links need a table of willhaben's ids. **Owner's decisions: the
commune-level measure, and whether to register for the national timetables** (or use
TravelTime where ours is missing).

#### Estonia (`ee`)

*Shipped (see "Estonia (`ee`)" above); kept as the research record. Two findings changed: City24's
own search API takes a box and answers through Firecrawl, and Statistics Estonia's census gives
Tallinn's districts and about 20 towns apart, so the measure has two halves (grid and census).*

**Medium.** **Measure:** no index and no socio-economic table below municipality or Tallinn's 8
districts. The one finer figure is the employed count on Eurostat's 2021 census grid (1 km;
16,530 populated cells, median 9 people, so it needs merging); the report suggests that alone,
or blended with a municipality index (Statistics Estonia, CC BY-SA 4.0). Nothing to validate
against. **Addresses and postcodes:** the national address system's extract 17 (1,375,834
addresses with postcodes; its x and y are the other way round from its own description).
**Timetables:** one keyless national feed (`estonia_unified_gtfs.zip`, 63 agencies; no licence
named). **Homes:** kv.ee, city24.ee (and its API) and kinnisvara24.ee all refused. City24 runs a
public, keyless MCP endpoint that searches by place name: 50 results, no coordinates, no box,
no paging, terms not found. No link template verified. **Blocker: homes. The owner decides
whether to rely on City24's endpoint or let the listings service's transports try the portals.**

#### Poland (`pl`)

**Medium to hard** (researched less deeply). **Measure:** no index; our own from the statistics
office's Local Data Bank per gmina and city district (4,198 units; the variables were not
chosen), refined in cities by the Eurostat grid's employment rate. Weakness: Kraków, Łódź,
Wrocław, Poznań and Gdańsk are one gmina each. **Addresses and postcodes:** the national address
points (8,651,893, with postcodes; a 565 MB zip that Python's `zipfile` cannot read): three
times the Netherlands, so check shard sizes and the storage budget. **Timetables:** no national
feed; a community rail feed (`mkuran.pl`) and about 25 city feeds; Wrocław refused, none found
for Łódź, almost no rural buses. **Homes:** Otodom's pages answer but its list has no
coordinates and a map box in the URL did not filter on the server; OLX answered; no area link
found. **Blocker: homes. As researched, Poland would ship on the apology plus a place link,
unless Otodom's map call is worked out in a browser.**

#### Singapore (`sg`)

*Shipped (see above); kept as the research record. Timetables were estimated from busrouter.sg,
OSM and the 2021 feed; 99.co's API answered where its pages refuse.*

No overall grade in the report. **Measure:** no index; income and education are published only
for planning areas (55). Our own "housing affluence" score per subzone (332; 223 with 500
residents or more; median 9,260 people) from dwelling type: in a trial it agreed with
planning-area income at Spearman 0.74. Not a deprivation index, and coarse. **Addresses:** no
open register (OneMap needs a token); OpenStreetMap is good here (166,435 house numbers).
**Postcodes:** six digits, one per building: GeoNames (121,135 codes, from about 2020) topped up
from housing-board and OpenStreetMap data. **Blockers: no timetables and no homes source.**
There is no official GTFS; the one keyless feed is from 2021; fresh bus routes exist without
headways; nothing current for rail: it needs a hand-built frequency feed, or the owner's free
transport-authority key. PropertyGuru, 99.co, SRX, EdgeProp and Carousell refused, as did the
housing board's flat portal; PropNex answers but has no box search. Every link template is
unverified. Next: a browser session on 99.co and PropertyGuru, and the owner's call on
transports.

#### Mexico (`mx`)

*Shipped (see above); kept as the research record. The register it says is missing exists
(INEGI's addresses via OpenAddresses), and the refused portals answered through a Mexican proxy.*

**Medium.** **Measure (the easy part):** CONAPO's urban marginalisation index 2020: 50,790
urban areas (AGEBs; median 1,512 people; 98.9 million of 126 million people), eleven
ingredients, none protected, and every code joins INEGI's 2020 boundaries. A higher score means
less marginalised. Weakness: urban only (the rural index is on another scale), and the licence
wording is unverified. **Addresses:** no open register; OpenStreetMap is sparse (no figure
obtained). **Postcodes:** GeoNames (32,448 codes). **Timetables:** no national feed; a civic
hub's 25 feeds cover Mexico City, Guadalajara, Mérida, Querétaro, Toluca and Oaxaca; none found
for Monterrey, Puebla, León, Tijuana, Juárez or Torreón. **Blocker: homes.** Mercado Libre's API
now needs a token (403). Refused: Inmuebles24, Vivanuncios, Lamudi, Propiedades.com, Mercado
Libre's site (captcha), Century 21, Trovit and EasyBroker. Only Casas y Terrenos answered
(coordinates in the page; strongest in Jalisco, elsewhere unchecked). No area or box link
verified. Next: the owner reads the map URLs in a browser, and decides on Firecrawl.

#### Brazil (`br`)

*Shipped (see above), as one region, not split; kept as the research record.*

**Medium, and big:** split into the five official regions, Sudeste first. **Measure:** no current
published index (the IVS is from the 2010 census, for about 20 metro regions); our own from the
2022 census by sector: the household head's income, illiteracy, sanitation. Weakness: 468,099
sectors with a median of 414 people, so noisy ranks and very large zone tiles (about 190,000
sectors in Sudeste alone). **Addresses and postcodes:** the census address list (CNEFE 2022) is
open, with coordinates and a postcode on every row (about 4.8 GB zipped; only the Federal
District was read: 1,318,887 rows). **Timetables:** São Paulo, Rio de Janeiro (from a mirror),
Belo Horizonte, Curitiba (a volunteer's) and Fortaleza's metro; none for Brasília, Salvador,
Campinas, Goiânia, Manaus or Belém. **Homes:** QuintoAndar's keyless search takes a box (one
request: 1,903 hits, every point inside), strongest for rentals in the big cities; Chaves na
Mão answered. Refused: ZAP, VivaReal, OLX, Imovelweb, Loft and Mercado Livre (captcha). No area
link. **The owner decides whether to try ZAP and VivaReal through Firecrawl for breadth.**

#### Chile (`cl`)

*Shipped (see above); kept as the research record. The register it says is missing exists (INE's
census addresses via OpenAddresses), the regions publish city bus timetables (DTPR), and Goplaceit
answers plain requests with points.*

**Medium** (researched last and least). **Measure:** our own index per census zone from the
2024 census (5,161 urban zones, median 2,936 people): schooling, occupation and housing. No
income (the census doesn't ask). The licence is CC BY-SA 4.0: what we derive is share-alike
(flagged for the owner). A published index (ISMT, on 2017 zones, CC BY-NC) is a check only.
**Addresses:** no register; OpenStreetMap (no figure obtained). **Postcodes:** seven digits and
rarely used; GeoNames has one per commune. **Timetables:** Santiago only (the DTPM feed, whose
file name changes with each service plan); nothing for Valparaíso or Concepción. **Blocker:
homes.** Mercado Libre's API answered 403; Portal Inmobiliario (the largest) is behind its
captcha wall; Yapo refused; TocToc's map page answers but is an app whose data call was not
found; Económicos answered without coordinates. No keyless source and no link confirmed. Next:
read Portal Inmobiliario's and TocToc's map URLs in a browser, and find TocToc's data call.

### At a glance

| Country | Difficulty | Measure | Homes | Blocker |
|---|---|---|---|---|

Empty since 2026-12-11: every country researched on 2026-12-08 has shipped (the last, Italy,
Poland, Singapore, Brazil and Chile, on 2026-12-10/11). The next countries need research first:
`docs/roadmap/05-new-regions.md`, "Europe (not researched yet)", and the rest of the world.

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

**Published indices and protected characteristics (Andrew, 2026-12-08).** "If there's a public
deprivation index dataset which can be used, we should use it. It's not our decision to make re.
what characteristics are acceptable to include or not, that's the responsibility of the
governments or other organizations who produce those scores." Where a single published score
counts a protected characteristic, the indicator carries a short `caution` (`Indicator.caution`
in the zones module; `words.caution` in the manifest), shown as a quiet hint under the filter
while it is in use. The audit of that day (ingredients checked against each publisher's
technical report):

| Region | Index | Caution on | Why |
|---|---|---|---|
| au | SEIFA 2021 IRSD | overall | disability (under 70, needing assistance), one-parent families, separated or divorced, poor English |
| ie | Pobal HP 2022 | overall | lone parents; age dependency |
| ca-on (every province) | CIMD 2021 | all four dimensions | Indigenous identity, single-parent families; age; living alone, marital status; immigration, birthplace, visible minority, language |
| gb | IoD 2025, WIMD 2025, SIMD 2020v2 | overall, health, employment; education (England only) | disability benefits in Health and Employment in all three; England's adult skills count people who can't speak English well |
| nir | NIMDM 2017 | overall, health, employment, education, living environment | long-term health problem or disability; incapacity benefits; special educational needs; disabled people in homes without adaptations |
| nz | IMD23 | none | no domain names a protected characteristic in the brief report. Not verified: whether the Income domain's "main benefits" include Sole Parent Support or Supported Living Payment, and whether Employment's Jobseeker Support includes its Health Condition and Disability type (both likely) |
| nl | Leefbaarometer 3.0 | none | 3.0 dropped migration background, age, benefits, household make-up and education. Borderline: social cohesion includes a life-stage mix (heterogeneity of household stages), not a share of any group |
| se | SCB socio-economic index | none | low economic standard, pre-secondary education, unemployment |
| US states, fi, is, cz, lu, es, fr, no, be | our own indices or single figures | none | built from measures with no protected characteristic |

GB's and NIR's cautions appear at their next rebuild.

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
| `app/src/config.ts` `REGIONS`, `app/src/seo/regions.json` (`npm run region-snapshot`), `app/src/components/Flag.tsx`, `app/src/examples.ts` | region path, blurb, its page's facts, flag, example | add | add |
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

**Email alerts follow the homes source (2026-12-14).** A region with a day-budgeted source on our map
gets email alerts automatically: `config.alert_pools` joins regions that share a source and gives each
pool a few slots and 25% of the source's day budget (listings README, "Email alerts"). Not available:
regions with only portal links (GB, Belgium…), and sources that count a month (RentCast) or are a scarce
fallback (Portal Inmobiliario). A new source with a small budget may need its own `ALERT_SLOTS` entry.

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
| ie | none open to us: Daft's documented API gives keys to advertisers, and has no geographic filter beyond named areas (2026-12-08) | **Daft's app gateway** (point and radius round the cell, POST), then **PropertyPal's** map API (listings 0.12.0, 2026-12-08; Andrew's yes on blocks); direct, else ProxyEmpire (Irish or UK IP) | none that carry a shape; PropertyPal's map takes a centre and zoom (`region=lat,lng,zoom`) | the fallback if both sources are down |
| nir | none found | **PropertyPal's map API** (the box, signed; listings 0.12.0, 2026-12-08; Andrew's yes on blocks); direct, else ProxyEmpire (UK IP) | none that carry a shape: PropertyPal stores a drawn shape server-side; its map takes a centre and zoom (`region=lat,lng,zoom`). Rightmove and OnTheMarket take the GB polygon links but list almost nothing here | the fallback if PropertyPal is down |
| dk | none open to us | **Boligsiden's search API** for sale (the polygon) and **BoligPortal's map API** to rent (the box, then details; listings 0.12.0, 2026-12-08; Andrew's yes on blocks); direct, else ProxyEmpire (Danish IP) | **Boligsiden** (`tilsalg?polygon=`, longitude first, points joined with `%7C`; its count matched the API's, 2026-12-08); BoligPortal's box (`min_lat`…`max_lng`); EDC's polygon link unconfirmed | the fallback if a source is down |
| no | none found: FINN's APIs are for agents and advertisers | not built: FINN.no's search answers plain requests with listings and coordinates (a later job) | **FINN.no** (`polylocation`, longitude first; a 300-point ring, 5,159 characters, came back whole; 2026-12-08) | no listings service to fail; FINN's radius and box links are verified, not set |
| be | none found | not built: Immoweb's search JSON answers plain requests with the polygon (a later job); Zimmo: Cloudflare challenge | **Immoweb** (`geoSearchAreas`, encoded polyline, latitude first; a 401-point ring, 2,311 characters, came back whole; `minPrice`, `maxPrice`, `minBedroomCount` verified; 2026-12-08) | no listings service to fail; no rough links set |
| au | none open to us: Domain's API needs an approved account (2026-12-08) | **view.com.au's own map search** by the drawn area's box, for renting and buying (listings 0.9.0; one request a lookup, the first 200 homes of a cell; rents per week). realestate.com.au and Domain refused plain requests (429; 403); needs Andrew's yes (not yet asked) | none found: no Australian portal link carries a drawn area (the two big portals could not be read) | the fallback if the service fails, with view.com.au box links for renting and buying (central Brisbane: 463 and 692 homes, all inside the box; 2026-12-08) |
| fi | none open to us: Oikotie's documented API gives keys to real estate companies only, for their own listings (2026-12-08) | **Oikotie's own search**, for renting and buying (listings 0.9.0): it takes no box, so a lookup searches up to 8 postcodes near the area and places homes by Oikotie's own coordinates; it needs the region's published postcode points. Etuovi and Vuokraovi answered plain requests and are not used | none verified: no Finnish portal was found to take a drawn area in a link (not opened in a browser) | the fallback if the service fails, with no links: no box or point link could be verified (the portals take a municipality or their own place ids) |
| se | none open to us: Booli's API needs a registered caller id; HomeQ's documented API gives keys to landlords only | **renting: HomeQ's own search** by the drawn area's box (listings 0.9.0; `listings.channels` is rent only). Buying: not built: Hemnet and Booli refused plain requests (403, Cloudflare); needs Andrew's yes (not yet asked) | none found: no Swedish portal was seen to take a drawn shape (Hemnet and Booli could not be read) | the fallback if the service fails, with a HomeQ box link for renting (read in the page's code, not opened in a browser). **Buying has nothing verified** |
| isl | none found: HMS publishes sales and leases, not homes on the market | not built: Igloo's own search JSON takes a box and answers plain requests (a later job, renting only). Buying: fasteignir.visir.is answers by postcode list only, with no coordinates; mbl.is: Cloudflare challenge | none: no Icelandic portal takes a polygon | **what buying ships with** (no link takes a box or a point). Renting has a rough link: **Igloo** by box (`myigloo.is/listings?sw_lat=…`; a box round Akureyri returned 13 homes, all inside; 2026-12-08) |
| lu | none found | not built: athome.lu's `/srp/` pages carry the results as JSON and answer plain requests (a later job); immotop.lu: captcha (403) | **athome.lu** (`geopolygon`, JSON `{"polygon": [[lat, lon], …]}`, latitude first; a 100-point ring, 2,784 characters, came back whole; 200 and 300 points returned an empty page, so the app keeps to about 85; 2026-12-08) | no listings service to fail; no rough links set |
| cz | none found | **Sreality's own search API** by the drawn area's box, for renting and buying (listings 0.10.0; up to two requests of 300 homes a lookup; homes outside the area dropped; 98.6% of homes have a usable point). Bezrealitky and Reality.iDNES take no box and are not used | none found: no Czech portal link carries a drawn area (not tested in a browser) | the fallback if the service fails, with Sreality box links for flats and houses, to rent and for sale (central Brno: 278, 1, 605 and 7 homes, every one in the page inside the box; 2026-12-08) |
| ca-on | none open to us: CREA's DDF needs a member agent's opt-in and a data agreement (2026-12-08) | **for sale: Redfin.ca** through the Redfin adapter with the region's own site (`redfin_origin`; listings 0.11.0; `market=ontario`, CAD). To rent: not built (Kijiji's search page carries coordinates: a later job). REALTOR.ca, Zolo, Rentals.ca, Zumper and PadMapper refused plain requests; needs Andrew's yes (not yet asked) | none found: no Canadian portal link carries a drawn area (REALTOR.ca could not be read; Redfin drops a drawn shape from its URLs) | the fallback if the service fails, with a **Kijiji** link for renting by point and radius (central Guelph, 3 km: 212 homes, the 40 on the page all within 2.9 km; 2026-12-08). **Renting has no homes on our map** |
| es | none open to us: Idealista's API needs an approved account | **Fotocasa's own search pages** for the drawn area (`searchArea=<code>`, the ring in Fotocasa's point encoding), to rent and to buy (listings 0.13.0, `adapters/fotocasa.py`): the results are JSON in the page (`__initial_props__`), 30 homes a page, each at its own point; 150 lookups a day, two pages a lookup, 4 s apart, cached 12 h. robots.txt allows the search paths and disallows price, room and sort parameters, so none are sent. Probed 2026-12-08 (10 requests, all 200 but one 404 for a wrong path) | **Fotocasa** (`searchArea`, both channels: `engine/src/portals.ts`) | not needed |
| ch | **Flatfox's public API** (documented, keyless): pins in the drawn area's box, then details (listings, `adapters/flatfox.py`, 2026-12-09); mostly rentals, thin for sale | not needed; Homegate, ImmoScout24.ch, Newhome and Comparis refused plain fetches (2026-12-08) | none that carry a shape | the fallback if Flatfox is down, with **Flatfox** box links to rent and for sale (checked headless, 2026-12-09) |
| at | none found | **willhaben's own search pages**, nearest first from the cell's middle (`sort=2&lat&lon`; listings `willhaben`, 2026-12-09): rent and buy, flats then houses, at most 3 requests a lookup, 4 s apart, 150 lookups a day; an Austrian proxy as fallback. Its robots.txt forbids automated access (Andrew's standing yes; flagged). ImmoScout24.at, derStandard and immowelt.at answered plain fetches in research (not built) | none: no Austrian portal link carries a drawn area or a box | the fallback if the service fails, with **willhaben** links nearest the area's middle first (flats to rent, flats for sale, houses for sale) |
| pl | none found | **Otodom's own search API** (`unifiedSearchAds` with the cell as a polygon and each advert's point; listings `otodom`, 2026-12-10): rent and buy, flats then houses, at most 3 requests a lookup, 4 s apart, 150 lookups a day; a Polish proxy as fallback. robots.txt disallows `/api/query` (standing yes; flagged). OLX, Gratka, Morizon tried; Nieruchomosci-online a possible fallback | **Otodom** (`?geometry=` encoded polyline, as Imovirtual) | the fallback if the service fails, with the Otodom area links |
| it | none open to us: Immobiliare.it's and Idealista's APIs are partner-only (not applied for) | **Subito's own search pages** by point and radius (`/annunci-locali/…/?rad=&lat=&lon=`; listings `subito`, 2026-12-10): rent and buy, flats then houses, the first page of 30 each (robots.txt disallows paging), at most 2 requests a lookup, 4 s apart, 150 lookups a day, cut to the ring by each advert's pin; adverts without a pin (about a third) left out; an Italian proxy as fallback. Its JSON API (`hades.subito.it`) answered but its robots.txt disallows everything: not used. Immobiliare.it (DataDome: 403 direct and through an Italian proxy; Firecrawl timed out), Idealista.it (403 direct) and Casa.it (403, DataDome) refused plain fetches | **Idealista** (`/aree/…-case/?shape=((…))`, encoded polyline, latitude first, closed; checked through Firecrawl 2026-12-10). Immobiliare's `vrt=` unverified (blocked) | the fallback if the service fails, with **Subito** point-and-radius links (flats to rent, flats for sale, houses for sale) |
| pt | none open to us: Idealista's API needs an approved account (not tried) | **Casa Sapo's own map search** (`SAVESHAPE` with the cell as WKT, then `GETRE` for details; listings `casasapo`, 2026-12-09): rent and buy, at most 3 requests a lookup, 4 s apart, 150 lookups a day; a Portuguese proxy as fallback. Imovirtual's list has no coordinates (not built); Idealista.pt and Supercasa refused | **Imovirtual** (`geometry=`, encoded polyline, latitude first; both channels; flats or houses) | not needed |
| hk | none found | **Centaline's map search** by the cell's box, clipped to the area, to rent and for sale (`adapters/centaline.py`, 2026-12-09; 150 lookups a day, two pages of 100, 4 s apart); Midland's API needs its page's guest token (left alone); Squarefoot, Spacious and House730 refused | none: Centaline's list link is a hash its API makes, and no Hong Kong portal reads coordinates from a URL (2026-12-09) | the fallback if the service fails, with no links |
| mx | none open to us: Mercado Libre's search API needs an OAuth token (403 keyless) | **Inmuebles24's website search** (`POST /rplis-api/postings`, the cell as a polygon in `coordenates`; newest 60 a lookup; 100 lookups a day, 4 s apart; **only through a Mexican residential IP**: Cloudflare refuses others; 2026-12-09, Andrew's standing yes on blocks), then **Casas y Terrenos' map search** by box (direct; strong in Jalisco and Mexico City, thin in Monterrey). Lamudi, Vivanuncios, Propiedades.com and Mercado Libre answered through the proxy: not built | none: no Mexican portal takes a drawn area in a link (Inmuebles24 ignores `?coordenates=` in a URL) | the fallback if the service fails, with **Mercado Libre** map links by box, to rent and for sale (Monterrey box: 1,349 and 1,435; 2026-12-09) |
| br | none: Mercado Livre's API is closed to keyless use | **QuintoAndar's own box search** (`POST apigw.prod.quintoandar.com.br/house-listing-search/v2/search/list`, keyless, direct; rent and sale, two pages of 100; 150 lookups a day, 4 s apart; 2026-12-10), then **ZAP Imóveis' glue API** with a viewport, **only through a Brazilian residential IP** (Cloudflare refuses others; 100 a day; asked when QuintoAndar refuses). OLX ignores the area; VivaReal's API repeats ZAP's adverts | none: no Brazilian portal takes a drawn area in a link | the fallback if the service fails, with **ZAP Imóveis** (rent, sale) and **VivaReal** (rent) map views by box (`viewport`; 30 of 30 inside, 2026-12-10) |
| cl | none open: Mercado Libre's API (Portal Inmobiliario's owner) needs a token (403 keyless) | **Goplaceit's map list** by the cell's box (direct, each home's own point; 150 lookups a day, 4 s apart; 2026-12-10), then **Portal Inmobiliario's map view** of the box through a Chilean residential IP (often walled by Mercado Libre's captcha; 40 a day; Andrew's standing yes on blocks). TocToc (reCAPTCHA), iCasas (no coordinates) not built | none: no Chilean portal takes a drawn area in a link (TocToc's `viewboard` didn't apply) | the fallback if the service fails, with **Portal Inmobiliario** map links by box (flats to rent, flats for sale, houses for sale; Providencia box: 417 flats to rent, 2026-12-10) |
| ee | none open: City24's MCP endpoint (keyless) searches by place name only, no coordinates | **City24's own search API** (`api.city24.ee/et_EE/search/realties`, `boundingBox[nw]`/`[se]`, newest first, its own points): behind Cloudflare's managed challenge, fetched through **Firecrawl** (one credit a lookup; `adapters/city24.py`, 2026-12-09; 60 lookups a day). kv.ee and kinnisvara24.ee answer pages through an Estonian IP, but kv.ee's map API wants a token its browser check sets and kinnisvara24.ee's search a Turnstile check | none confirmed: kv.ee's `poly=` is a server-side hash; kinnisvara24.ee takes `polygons=`/`hulknurk=` (its robots file lists them) behind Turnstile; City24's site needs a browser | the fallback if City24 is down, with no links |
| sg | none found: HDB's flat portal API refused (403); URA's and LTA's APIs are past deals or need keys | **99.co's search API** (`api/v11/web/search/listings`, `query_type=user_location`, a point and radius round the cell, nearest first; listings `ninetynine`, 2026-12-10): rent and buy, two pages of 50, 4 s apart, 150 lookups a day; its pages are behind Cloudflare, its API answers direct (ProxyEmpire SG, Firecrawl as fallbacks). PropertyGuru refused every route | none carry a drawn shape | **99.co** links round the area's middle (rent, sale; radius 1-4 km), checked 2026-12-10 |
