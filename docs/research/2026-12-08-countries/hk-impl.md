# Hong Kong (`hk`): implementation report

2026-12-09. Branch `feat/sess-20261209-add-hk`, built and published in the cloud (`hah cloud`).
Research: `hk.md` beside this file. Sources and licences: `docs/DATA-SOURCES.md`, "Hong Kong
(`hk`)"; outputs: `docs/DATA.md`, "Hong Kong (`hk`)".

## What was built

- `pipeline/hah/zones/hk.py`: GHESI 2021 per Small Subunit Group, ranked into tenths (10 the most
  well-off), the 72 merged areas dissolved from their parts by name, zones named after the nearest
  OSM place.
- `pipeline/hah/regions/hk.py`: the `Country`; the Address Lookup Service read straight from its zip
  (`als_record`, `als_rows`); its estates, named buildings and villages as named things
  (`named_rows`); the Transport Department's trams with the stops between timed by distance
  (`td_trams`, `interpolate`).
- `pipeline/hah/osm_names.py`: the extract rewritten with English names (`<key>:en`, else the Latin
  part of "中文 English"), and `addr:city` dropped where it is the whole territory.
- Shared code, small and opt-in: `Country.english_names`, `Country.named`, `Country.context_kinds`
  (the kinds of place written after a street or a name: HK gives suburbs and towns, not "Hong
  Kong"); `build_find(named=, context_kinds=)`; `AddressPoints(schema="rows")`; `validate` accepts
  a region with no postcodes (`postcode: "none"`); road profile `hk`.
- App: region, path, flag (a bauhinia), clock (`Asia/Hong_Kong`), overview shape and outline,
  example (Central, 30 minutes by public transport, the better-off half) and its picture,
  Centaline's name and photo hosts (CSP), named searches, corpus and floors, a persona.
  `geocode.ts`: a street word that is also the town's last word no longer hides the street
  ("88 o king road tseung kwan o": the town's "o" was read as the street's, so "tseung kwan" came
  before it and the row was refused).
- Listings: `adapters/centaline.py` (rent and buy), config, catalogue, README, fixtures, tests.
- `engine/bench/reach-check.ts`: walk, cycle and each transit mode's area from a point, for the
  "transit beats walking at a station" check.

## Numbers

- **Zones:** 2,252 written of GHESI's 2,252 (2,180 SSUGs as they are, 72 dissolved from 162
  parts); 14 of C&SD's 2,342 SSUGs have no figure.
- **Addresses:** 182,271 buildings with a point read; 176,609 in the index (with a number and a
  street or village), 2,088 held out (Tseung Kwan O 1,290, Tsing Yi 798). OSM adds 63,202.
- **Named things:** 75,335, of which 49,624 from the register (estates, named buildings, villages).
- **Transit (Tuesday 2027-01-12):** 256,730 connections; bus 238,860, metro 8,683, tram 8,919,
  ferry 208, Peak Tram 60; community feed 251,801, trams 4,929; no feed at 0. Both feeds' calendars
  run to 2099, so the December holiday rule costs nothing. From Central: walk 30 min 7.8 km², any
  public transport 84.6 km² (11 times); Sha Tin 10.8 and 76.9.
- **Search corpus:** 379 cases, 93% first right on the cloud build (see DATA.md); named searches
  8 of 8.

## Decisions (for Andrew to check)

1. **GHESI as published, ranked into tenths** (it publishes a mean household decile, not a rank of
   areas). Its levels are worded as income's ("Avoid the lowest 30%" … "Highest 10%"), the chip
   "Economic status". No caution: no protected ingredient. No licence is stated on the data.
2. **English names everywhere,** from `name:en`; Chinese names are not indexed (search folds to
   ASCII; a Chinese index needs its own key scheme). The basemap's own labels still show both.
3. **Held-out areas:** Tseung Kwan O and Tsing Yi (OSM has 76% and 71% of their numbers), not a
   whole district.
4. **Trams from the official feed with interpolated stop times;** red minibuses and half the green
   minibuses are missing (no usable timetable). MTR headways are the community feed's.
5. **Homes: Centaline only, on the map** (one agency's stock, box search clipped to the area). No
   link carries the area: Centaline's list link is a hash its API makes. **Midland's guest token
   was left alone** (the research's advice): using it would add the other big agency.
6. **Country names dropped from a typed address:** "Hong Kong", "Hong Kong SAR", "HKSAR", "HK"; not
   "Kowloon" or "New Territories" (the app drops one name from the end, and "West Kowloon" is a
   place).
7. Sizes in **square feet** (saleable area), as Hong Kong lists them; no m² on the card.

## Not done

- Chinese search (`太古城`), and Chinese address forms (`太古城道18號`).
- Midland (token), hkp.com.hk, 28Hse; no portal link or rough link.
- TravelTime references (the key's month is spent): driving and transit unmeasured.
- The census's own figures (income, education) per Large Subunit Group as extra filters.
