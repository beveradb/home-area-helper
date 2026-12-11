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
