# Singapore (`sg`): implementation report, 2026-12-10

Branch `feat/sess-20261210-add-sg`. Built and published on `hah cloud` (small builder).

## What was built
- **Measure** (`zones/sg.py`): no published small-area index exists. Our own "Type of home" score
  per URA subzone from GHS 2025 residents by dwelling type (rungs 1 to 6, mean per subzone, tenths
  over 217 subzones with 500+ residents). Spearman 0.74 with planning-area income (share of working
  households on S$15,000+), 0.46 with graduates; floor area made it worse (0.64) and is left out.
  Ethnic group, age and sex tables not used.
- **Addresses** (`regions/sg.py`): OneMap's 2020 buildings (community copy, 141,726 records) plus
  HDB blocks built since (street from HDB's street code); planning area as the town; held out
  Clementi and Serangoon; the register's building and estate names as named things.
- **Postal codes:** register + HDB + GeoNames, 122,098; "560123", "Singapore 560123", "S(560123)".
- **Language `sg`** (app `tidySingapore`, `LANGUAGES.sg`; pipeline `LANGUAGE_GENERIC["sg"]`).
- **Timetables** (`regions/sg_transit.py`): a frequency feed made here. Buses from busrouter.sg
  (fresh stops, routes, first/last), headways from RushOwl's 2021 feed, times estimated; MRT/LRT
  from OSM route relations (Jurong Region Line, under construction, left out), run times estimated.
- **Homes:** 99.co adapter (`listings/.../ninetynine.py`) and 99.co circle links.

## Sign-ups tried (standing yes)
- **LTA DataMall:** the request form has a picture captcha: not done. Fallback used.
- **OneMap:** the sign-up has a reCAPTCHA: not done. Addresses from the 2020 copy + HDB instead.

## Homes ladder
1. API: none (HDB Flat Portal API 403 even with its Origin/Referer; behind a queue page).
2. Scrape: **99.co's own search API** answers plain requests with a browser fingerprint (its pages
   are behind Cloudflare). `query_type=user_location` + `query_coords` + `radius_max` is the only
   combination that limits the area (`map_bounds` alone is ignored). PropertyGuru refused every
   route (direct, SG proxy). Probes: 6 requests to 99.co, 4 of them through Firecrawl.
3. Links: 99.co's site takes the same parameters (checked: "322 properties for rent near my
   location" round Ang Mo Kio). No portal carries a drawn shape.

## Numbers
Run `20261211-030021-3204`: `hah validate` 25 checks, 0 failed; 280,775 connections on
2027-01-12 (bus 266,312, metro 14,463; one feed, not at 0); `hah plausible` 0 blocking, 0
warnings (transit 30 from the centre 9× walking); corpus 95.4% first right of 525.

## For Andrew to check
- The measure is housing type, not income; one value per subzone (median ~9,000 people).
- The timetable is estimated throughout; a DataMall key (a captcha sign-up, by hand) would give
  LTA's own headways and first/last buses: `sg_transit.py` would then read BusServices/BusRoutes.
- Addresses rest on a 2020 copy of OneMap (licence as the copy states); a OneMap token (also a
  captcha sign-up) would give current ones.
- 99.co's terms not read; the standing yes on blocks applies; 150 lookups a day, 4 s pace.
- Circle Line stage 6 (Keppel, Cantonment, Prince Edward Road) is in as OSM maps it open.

## Published
`sg/2026-12-10`, run `20261211-030709-c1f5` (validate 25 checks against live, 0 failed; plausible
0 blocking). Against the published data: corpus 95.4% first right of 525 (postal codes 100%), and
the 11 named Singapore searches pass. data.homearea.info's `regions.json` was still cached without
`sg` a few minutes after the publish (a cache-busting query showed it).

## Upgrade 2026-12-11

Branch `feat/sess-20261211-sg-datamall`, after Andrew registered for LTA DataMall and OneMap.

**DataMall: the key on file is not a DataMall key.** `SINGAPORE_DATAMALL_KEY` is the "SDK Account
Key" LTA's Extended OBU Library team emailed (an in-vehicle unit SDK); DataMall's API answers it
with 401 on every dataset. The API's AccountKey comes from
`datamall.lta.gov.sg/content/datamall/en/request-for-api.html`. The code is ready for it:
- **Buses** now come from DataMall's **BusRoutes** rows (stops in order, road distance to each,
  weekday first and last bus), read from busrouter.sg's raw copy of the same rows until the key
  works (`sgbusdata`, `data/v1/raw/bus-routes.datamall.json`, refreshed 2026-12-01). Run times
  from the road distance at **16 km/h** (stops included; DataMall's first and last buses imply a
  median 18 km/h end to end on empty roads), at least 30 s. 585 services with weekday trips, 780
  directions (12 have no weekday service).
- **Headways:** with the key, DataMall's **BusServices** (AM peak 06:30-08:30, AM off-peak to
  16:59 and before 06:30, PM peak 17:00-19:00, PM off-peak after; the middle of each range, as the
  API guide v6.11 defines them). Today: the 2021 feed for 638 directions, 12 minutes for 142.
- **MRT and LRT:** DataMall launched **GTFS Schedule (Train)** in August 2026 (API guide v6.9).
  With the key, the build reads it as its own feed (`sg-train`) and the made feed keeps only the
  buses; without it, OSM's lines with estimated run times as before. Untested against LTA's real
  file (no key): check its connections when it first runs.
- **Guards:** under 400 bus services with trips, or (with BusServices) under 90% of bus trips
  timed by them, or a train GTFS with under 1,000 stop times: the build stops.

**OneMap:** token, and a login for fresh ones (`SINGAPORE_ONEMAP_EMAIL`/`_PASSWORD`, added by
Andrew; `getToken` hands back the current token while it is valid, three days). No bulk download;
the search answers a six-digit code with its buildings, so `sg_onemap.py` asks code by code at
220 a minute (three in flight), every raw answer kept. A full pass (about 124,000 codes) would
take nine to ten hours: stopped at Andrew's word after 40,432 codes (sectors 00-41), then
gap-filled with the 1,804 codes HDB, GeoNames and OSM have that nothing had asked (OSM's from
Overpass, 28,410 codes, 2,214 not in the 2020 copy). In all 42,236 asked, 40,980 answered,
51,639 buildings; 1,950 codes new since 2020; 704 of the copy's codes no longer answered (left
out); 46,424 of 47,670 of the copy's rows for the asked codes unchanged. The register is OneMap's
answer where a code was asked, the 2020 copy elsewhere, then HDB. Postal codes 122,098 -> 123,540
in the region; address points 126,754 -> 126,885. The rest of the pass can be run later
(`python -m hah.regions.sg_onemap harvest --finish`, about six hours), then `hah cloud cache push`.

**Numbers** (run `20261211-214134-efd8`, published `sg/2026-12-11`): 286,035 connections on
2027-01-12 (bus 271,572, was 266,312; metro 14,463, unchanged); from Raffles Place transit 30
reaches 113.3 km², walk 30 12.3 (bus 30 48.0, was 37.8); `hah validate` 26 checks 0 failed;
`hah plausible` 0 blocking 0 warnings; corpus 95% first right of 525 (regenerated).

**Still estimated:** MRT and LRT run times (OSM lines), bus headways (2021 feed), bus run times
(distance at an assumed speed). **For Andrew:** request a DataMall API AccountKey (the form
above) and put it in `SINGAPORE_DATAMALL_KEY`; the next build then takes LTA's headways and
LTA's own train timetable.
