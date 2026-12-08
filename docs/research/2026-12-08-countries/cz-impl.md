# Czechia (`cz`): implementation report, 2026-12-08

Files created (nothing else touched; nothing committed):

- `pipeline/hah/zones/cz.py`
- `pipeline/hah/regions/cz.py`
- `pipeline/tests/test_cz.py` (18 tests; `uv run pytest -q tests/test_cz.py tests/test_country.py`: 28 passed)
- `pipeline/scripts/make_ruian_csv.py`

Built into `pipeline/out/cz/`: zones and transit only. Cache: `hah-data-cache/cz` 531 MB,
`hah-data-cache/transit/cz` 180 MB.

## 1. What was built, with numbers

### Zones: own hardship index, municipalities + city boroughs

- **6,356 zones written** of 6,388 census areas (6,254 municipalities, less the 8 split cities,
  plus their 142 boroughs): 99.5%. Every scored area found a boundary. 32 municipalities have
  no figure (fewer than about 50 residents; "Vysoká Lhota", 16 people). RÚIAN has 6,392
  boundaries: the 4 extra are the military areas (Libavá, Hradiště, Boletice, Březina), which
  the census doesn't list. `zones.pmtiles` 16.4 MB; the step takes 28 s once the sources are cached.
- Indicators: `overall` (Economic hardship, chip "Hardship", hardship levels), `education`,
  `employment`; all featured. 6,356 / 6,386 / 6,356 areas.
- Measures in the overall score (equal weights, an area needs 3 of 4; "not stated" out of every
  denominator; a denominator under 20 is missing): unemployed / labour force; none-or-basic
  schooling / people 15+; no university degree / people 15+; ISCO groups 8+9 (machine operators,
  elementary occupations) / employed with a known occupation.
- Spot checks (overall / education / employment; 10 = least hardship):
  - bottom: Obrnice 1/1/1, Most 1/2/1, Trmice 1/1/1, Karviná 1/2/1, Chomutov 1/2/1,
    Ústí nad Labem-Neštěmice 1/1/1, Vítkovice (Ostrava) 1/1/1;
  - top: Praha 6 10/10/6, Černošice 10/10/8, Praha 1 10/10/4;
  - middle: Telč 8/8/6, Český Krumlov 5/7/2, Poruba (Ostrava) 8/9/2, Písek 8/9/4.
- Boundaries: RÚIAN shapefile exports. **Borough polygons were found**: the state file has no
  borough layer, but each municipality's own export does (`services.cuzk.gov.cz/shp/obec/epsg-5514/<code>.zip`,
  layer `MOMC_P`). Census `uzemi_kod` at level 44 = `MOMC_P.KOD` for all 142. Only the layers
  needed are read, by HTTP range requests (39 MB of the state's 253 MB zip, and under 1 MB per
  city); first run about 5 minutes on ČÚZK's slow server.
- A borough whose name doesn't say its city is written with it: "Poruba (Ostrava)".

### Addresses: `make_ruian_csv.py`

- Ran on `20261130_OB_ADR_csv.zip` (63.4 MB, 6,258 files, 3,024,881 rows) in 3 min 42 s →
  `hah-data-cache/cz/ruian-addresses.csv`: **2,617,781 rows, 163 MB**.
- 536,737 rows have an orientation number (NUMBER is that, the building's number in `CP`);
  2,081,044 have the building's number only; 1,148,755 have no street and use the village name.
- Left out: 406,765 addresses with a registration number ("č.ev.": cottages and huts, 13% of
  the register) and 335 with no position.
- Held out: **Písek** (`549240`, 4,506 addresses, 263 streets) and **Kunžak** (`546615`, 742
  addresses: a village with streets plus hamlets without, e.g. "Mosty 20").
- Postcodes: 2,677 distinct in the register (GeoNames has 2,694).

### Transit (`uv run hah build cz --only transit`, 6 s cached)

- **Service date 2026-12-15** (Tuesday). 61,205 stops, 26,939 trips, **338,714 connections**:
  bus 267,391, tram 47,360, rail 17,269, metro 5,723, coach 915, ferry 32, other 24.
  Modes offered: bus, coach, train, transit.

| Feed | Connections |
|---|---|
| `czptt` (all trains) | 10,190 (rail 10,108, replacement bus 82) |
| `jdf` (bus register, filtered) | 127,621 (bus 120,414, tram 6,342, coach 865) |
| `pid` (Prague + Central Bohemia) | 130,313 (bus 93,082, tram 26,069, metro 5,723, rail 5,383) |
| `idsjmk` (South Moravia, Brno) | 43,047 (bus 31,285, tram 10,693, rail 1,069) |
| `idzk` (Zlín region) | 14,183 (bus 13,474, rail 709) |
| `mdb-1901` (Olomouc DPMO) | 3,559 |
| `tld-7926` (Plzeň PMDP) | 9,751 |
| `flix-eu` | 50 coach |

- The rail figure was checked against the feed: CZPTT has 9,687 train trips running on 15 Dec
  (8,767 regional, 817 fast and long-distance), a full national day; about one connection per
  trip falls in the build's window, against 1.9 for buses.
- **Double counting, as checked.** The filtered bus file has no PID, IDS JMK, IDZK, Olomouc or
  Plzeň operators (agency names searched: no DPMB, KORDIS, DPMO, PMDP, DSZO; one Prague DPP
  route, the airport line 120), so those five own feeds add services and don't repeat buses.
  They do repeat **trains**: PID, IDS JMK and IDZK carry 7,161 rail connections that the
  national train feed also has. A `Feed` can't drop a route type, so they stay in twice (same
  as Spain's Catalan trains): more connections, no different journey.
- Feeds skipped: Mobility Database `mdb-767`/`mdb-860` (PID, read from pid.cz), `mdb-2155`
  (IDS JMK, read from data.brno.cz), `mdb-2904` (the old national bus copy, dead link), and
  **`mdb-1078`: Entur's all-Norway feed, catalogued under CZ with a box reaching Czechia**. The
  first build downloaded its 570 MB and got 0 connections; it is now in `CATALOGUE_SKIP` and
  the file is deleted.
- FlixBus: `gtfs_generic_cz.zip` answers 403, so the Europe-wide `flix("eu")` is read, as Spain does.
- Timing: the Czech timetable year changes on 13 December. Bus trips in the filtered file fall
  from 75,214 (8 Dec) to 68,179 (15 Dec), so some operators' new timetables aren't registered
  yet, and every Oběhy feed ends 19-20 December. Rebuild transit after mid-December.

### Region config

- Ring from `make_country_area.py CZE --home 12,48.4,19,51.2`: 48 corners, bbox
  `[11.71, 48.29, 19.23, 51.31]`, 121,782 km² (the country is 78,764). **Linz is inside the
  ring**; Dresden, Vienna, Bratislava, Wrocław, Katowice, Passau, Regensburg are outside.
- **Admin levels, checked in the Geofabrik extract** (not as the brief guessed): 2 "Česko",
  4 kraje ("Jihomoravský kraj"; Prague is "Praha"), **5 okresy** ("okres Jihlava"; in Prague
  "obvod Praha 2"), 6 ORP, 7 POÚ, 8 obce, 9 boroughs. Set `admin_levels=(2, 4, 5, 8)`,
  `show_level=5`, `home="Česko"`. A place shows as "Telč, okres Jihlava", as Czechs write it.
- Profile `"nl"` as a stand-in. Czech general limits: **50 in town, 90 outside, 130 motorway**
  (110 on a motorway or expressway inside a town; living street 20). `CZ:urban` etc. tags not checked.
- Postcode `PostcodeFormat(r"\d{3}\s?\d{2}", shard=2, position="before-town")`, rows from the register.
- `home_links`: four Sreality box templates, **each verified with one request to the page** for
  a box over central Brno (49.18-49.21, 16.59-16.63): flats to rent 278, flats for sale 605,
  houses for sale 7, houses to rent 1; every listing embedded in each page was inside the box.

## 2. Decisions for the owner to check

1. **An official index does exist as a table** (the research didn't find it): the Agency for
   Social Inclusion's *Index sociálního vyloučení 2025*, XLSX per municipality, on
   `mmr.gov.cz/cs/microsites/socialni-zaclenovani/index-socialniho-vylouceni/data-a-mapy`
   (also a 2016-2025 file). 0-30 points from five clean dimensions (housing benefit,
   subsistence benefit, debt enforcement, job seekers over 6 months, early school leaving).
   Not used as the measure: it stops at the municipality (nothing inside Prague or Brno) and
   41% of municipalities score 0 or 1. Its licence was not read. Used to validate ours.
2. **Validation is modest.** Spearman of our overall score against ISV 2025: **-0.38** over
   6,222 municipalities, -0.46 over the 1,217 with 1,000+ people aged 15+, -0.55 over the 220
   with 5,000+. Ireland's own index got 0.92 against Pobal. The two measure different things
   (benefit claims and debts in 2025 vs schooling and work in 2021), and unemployment alone
   agrees better (0.60 at 1,000+) than the four together.
3. **Tenure left out, and the evidence cuts both ways.** Rented share correlates 0.70 with ISV
   in municipalities of 1,000+ (0.40 over all); adding it as a fifth measure lifts agreement to
   -0.45 / -0.60. But the census doesn't separate council from private renting, and it moves
   every city centre down: Plzeň 3 and Poruba from 8 to 3, Brno-střed 10 to 7, Praha 2 10 to 8.
   Two of ISV's five parts are benefits tenants claim, so part of that agreement is mechanical.
   I kept it out; adding it is one line in `OVERALL` plus the table.
4. **The measure barely separates areas inside Prague and Brno.** Ranked among 6,356 areas that
   are mostly villages, 82 of the 86 Prague and Brno boroughs are in the top tenth and the other
   4 in the ninth (Praha 14 and Brno-sever are 10). 27% of people aged 15+ live in a
   tenth-decile area. Ranking by population (each tenth holding a tenth of the people) would
   spread the cities; the brief said to rank among areas, so that is what is built.
5. **Protected characteristics**: only three tables are downloaded (education, activity,
   occupation); the sex-split tables are read for both sexes only. Nothing on age, nationality,
   citizenship, religion, language, birthplace, marital status, children or households.
   Overcrowding left out (follows household size). A test asserts the source list.
6. **Cottage addresses dropped** (406,765, "č.ev."): their numbers run apart from house numbers,
   so "12" and "ev. 12" in one village would collide.
7. **House numbers**: NUMBER is the orientation number where one exists, else the building's.
   Someone typing "Vinohradská 1896/46" is read by the app as number 1896 (the part after the
   slash is dropped) and would get the nearest number, not the house. See the `cs` entry below.
8. **Licences as read on the publishers' pages**: ČSÚ CC BY 4.0 (its terms page); ČÚZK CC BY 4.0
   (its "Podmínky poskytování prostorových dat" page and the address dataset's metadata); PID
   "CC-BY", no version; IDS JMK "CC BY" (the data.brno.cz item's licence field); **Oběhy: no
   licence statement on obehy.cz or its feeds page**, CC0-1.0 only as Transitous catalogues it;
   IDZK: none stated. Sreality's terms not read.
9. IDZK is read from the publisher (`dataportal-files.bileto.net/id-zk-all.zip`, a year of
   dates), not the community copy Transitous lists: that copy is cut to the coming week, so it
   gave 0 connections for a date a week ahead.

## 3. Snippets for the lead session

### `pipeline/hah/known_places.json`

```json
"cz": [{"index": "names", "name": "Praha", "kind": "city"}, {"index": "names", "name": "Brno", "kind": "city"},
       {"index": "names", "name": "Masarykova univerzita", "kind": "university"},
       {"index": "pc", "code": "60200"}, {"index": "pc", "code": "78814"},
       {"index": "find", "name": "Karlův most"},
       {"index": "addr", "name": "Vinohradská", "town": "Praha"}]
```

(Whether `pc` codes are keyed "60200" or "602 00" follows `pattern_key`: digits only. The
university's and the bridge's OSM names are from memory: check them in the built index.)

### `app/src/config.ts` REGIONS

```ts
cz: { path: "/cz", blurb: "Bohemia, Moravia and Czech Silesia" },
```

### `app/src/examples.ts`

Masaryk University's rectorate, Žerotínovo náměstí 9, Brno: `[16.6052, 49.1988]` (the register's
point). Caption: "Within a 20 minute cycle of Masaryk University in Brno, in the lower half for
hardship" (`filters: { deprivation: { overall: 6 }, walkability: 0 }`). Alternative: Praha hlavní
nádraží, about `[14.4358, 50.0831]` (from memory).

### `make_overview_map.py` COUNTRY_REGIONS

```python
"cz": ("CZE", (12.0, 48.4, 19.0, 51.2)),
```

### `make_search_corpus.py` COUNTRIES

```python
"cz": lambda: country_cases("cz", "CZ", bbox=[11.71, 48.29, 19.23, 51.31], show=_spaced(3)),
```

(Postcodes shown "110 00", as Sweden's.) Held-out addresses for the answer key: rows of
`ruian-addresses.csv` with `OBEC` 549240 or 546615.

### `app/src/search.data.test.ts` (points from the register)

```ts
cz: [
  { q: "Brno", expect: { label: "Brno", kind: "city" }, near: [16.608, 49.195], km: 5 },
  { q: "602 00", expect: { label: "602 00", kind: "postcode" }, near: [16.605, 49.199], km: 3 },
  { q: "Vinohradská 46, Praha", expect: { label: "Vinohradská 46", kind: "address" }, near: [14.4414, 50.0769], km: 0.3 },
  { q: "Horní náměstí 1, 779 00 Olomouc", expect: { label: "Horní náměstí 1", kind: "address" }, near: [17.2499, 49.5943], km: 0.3 },
  { q: "Telč", expect: { label: "Telč" }, near: [15.453, 49.184], km: 3 },
  // held out of the index: found by the street, not the house
  { q: "Velké náměstí 1, Písek", expect: { kind: "address" }, near: [14.1464, 49.3084], km: 1 },
],
```

Other register points: Ovocný trh 5, Praha `[14.4239, 50.0864]`; Stodolní 1, Ostrava
`[18.2860, 49.8360]`; Masarykovo náměstí 1, Jihlava `[15.5912, 49.3961]`; náměstí Zachariáše z
Hradce 10, Telč `[15.4529, 49.1843]`. The 602 00 point is a guess at the code's middle.

### What a `cs` entry in `LANGUAGES` needs (`app/src/geocode.ts`, and `LANGUAGE_GENERIC` in `find.py`)

Measured on the register's 91,096 distinct streets:

- `numberAfter: true` ("Vinohradská 46").
- No `streetEnd`: Czech streets aren't compound words; most are an adjective or a genitive
  with no type word ("Vinohradská", "Boženy Němcové").
- `streetStart`: `namesti nam ulice ul trida tr nabrezi nabr` (folded). In the register:
  "náměstí" starts 471 streets and ends 838; "nám." starts 338 and ends 254 (the register itself
  abbreviates: "Alšovo nám."); "tř." 60; "nábřeží" ends 125. These words come **first or last**,
  so the entry needs them recognised at either end, and "nám." = "náměstí", "tř." = "třída",
  "nábř." = "nábřeží", "ul." = "ulice" as abbreviations in `STREET_WORDS`.
- The commonest first words are prepositions, not street types: Na 5,314, U 4,938, K 2,177,
  Pod 2,161, V 1,822, Za 1,235, Nad 1,060, Ke 913 ("Na Příkopě", "U Lužického semináře"). A
  query starting with one is very likely a street.
- **`ordinal`: a street that starts with a date**, `^\d{1,2}\.\s+\D` ("5. května" 151 streets,
  "1. máje" 128, "9. května" 111, "28. října" 100, "17. listopadu"). `NUMBER_AFTER`'s ordinal
  prefix is Dutch only (`\d{1,2}(?:e|ste|de)`), so "28. října 5" needs the dotted form added.
- **House numbers**: "1896/46" is číslo popisné / číslo orientační. People type the orientation
  number ("Vinohradská 46") where a town has them, the building number where it doesn't
  ("Husova 123", "Lhota 12"). The index holds the one people type. For the full form the app
  should look up the part **after** the slash first, then the part before (today
  `NUMBER_AFTER` keeps the part before and drops the rest). The building number is in the CSV's
  `CP` column if the index should carry both.
- Postcode before the town, often with the borough: "Vinohradská 46, 120 00 Praha 2". "Praha 2"
  should resolve to Praha.
- Marks are often left off when typing (á č ď é ě í ň ó ř š ť ú ů ý ž): fold them.

### `docs/DATA-SOURCES.md`

**Czechia: neighbourhood measure (adopted).** ČSÚ Census 2021 open data,
`https://csu.gov.cz/produkty/vysledky-scitani-2021-otevrena-data`, CC BY 4.0 (read on
`csu.gov.cz/podminky_pro_vyuzivani_a_dalsi_zverejnovani_statistickych_udaju_csu`). Long CSVs,
levels 43 (6,254 municipalities) and 44 (142 boroughs of 8 cities). Three tables read:
`sldb2021_vzdelani` (9.4 MB), `sldb2021_aktivita_pohlavi` (52 MB), `sldb2021_klasif_pohlavi`
(34.5 MB). Own index, 6,356 areas. Tenure (`sldb2021_byty_uzivani`) tested and left out.

**Czechia: Index sociálního vyloučení (validation only).** MMR / Agentura pro sociální
začleňování, `ISV_2025.xlsx` (625 kB, 6,258 municipalities, 0-30 points and five dimension
scores) on the "Data a mapy" page above; licence not read. Spearman with ours -0.38 / -0.46 /
-0.55 (all / 1,000+ / 5,000+). Not the measure: municipality only, 41% at 0-1 points.

**Czechia: boundaries (adopted).** RÚIAN shapefile exports, ČÚZK, CC BY 4.0 (read on
`cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx`).
State: `services.cuzk.gov.cz/shp/stat/epsg-5514/1.zip` (253 MB; `OBCE_P` 6,258). Boroughs:
`…/shp/obec/epsg-5514/<obec>.zip`, layer `MOMC_P` (not in the state file). EPSG:5514, cp1250.
Rebuilt daily; range requests work.

**Czechia: addresses and postcodes (adopted).** RÚIAN address points,
`https://vdp.cuzk.gov.cz/vymenny_format/csv/<last day of previous month>_OB_ADR_csv.zip`,
CC BY 4.0 (geoportal metadata record `CZ-00025712-CUZK_SERIES-MD_RUIAN-CSV-ADR-OB`). 63.4 MB,
6,258 files, 3,024,881 rows → 2,617,781 after `make_ruian_csv.py`; 2,677 postcodes. Slow server
(the 63 MB took 10 minutes).

**Czechia: timetables (adopted).** Oběhy project, `https://motis.obehy.cz/get-feeds/`:
`cz-czptt-gtfs.zip` (93 MB, 43 agencies), `cz-jdf-filtered-gtfs.zip` (26 MB, 215 agencies),
rebuilt daily from the open national register (CIS JŘ); no licence statement of its own,
CC0-1.0 per Transitous's `feeds/cz.json`. PID `data.pid.cz/PID_GTFS.zip` (CC-BY); IDS JMK
(data.brno.cz, CC BY); IDZK `dataportal-files.bileto.net/id-zk-all.zip` (none stated);
Olomouc and Plzeň via the Mobility Database mirror (Plzeň's own URL answers 500). FlixBus: no
Czech file, the EU one. Not used: Oběhy's unfiltered `cz-jdf-gtfs.zip` (357 MB, would repeat
the integrated systems); `www.spojenka.cz/jrdata/jizdnirady-gtfs.zip` (84 MB, answers 200,
named as CIS JŘ's own GTFS by the gtfs-rehost licence file: **not opened, worth a look** as an
official replacement for the community conversions); Liberec (inactive in the catalogue).

**Homes ladder row.** Czechia: rung 1 none found; rung 2 Sreality keyless JSON by box (ready,
no adapter yet); rung 3 none (no portal takes a polygon); rung 4 Sreality page box links, four
templates verified 2026-12-08 (shipped as `home_links`).

**Sreality JSON for a later adapter** (from the research; I made no API calls, only the four
page requests): `https://www.sreality.cz/api/v1/estates/search?category_main_cb=<1 flats|2 houses>&category_type_cb=<1 sale|2 rent>&limit=<n>&offset=<n>&lat_min=&lat_max=&lon_min=&lon_max=`
(underscores here, hyphens on the page). Returns `pagination {limit, offset, total}` and
`results[]` with `hash_id`, `advert_name`, `price_czk`, `price_czk_m2`, `price_unit_cb`,
`advert_images`, `locality {gps_lat, gps_lon, street, housenumber, citypart, city, district,
region, inaccuracy_type}`, `premise`. Paging by `offset`; the research got 60 per request, the
page embeds 22. No polygon parameter: fetch the box, clip ourselves. The page's embedded data
uses camelCase keys (`categoryMainCb`), so the two shapes differ.

### `docs/DATA.md` section

**Czechia (`cz`).** Area: the country plus 25 km (ring of 48 corners, 121,782 km²). Zones:
6,356 municipalities and city boroughs with homearea.info's hardship index from Census 2021
(overall, education, employment), `zones.pmtiles` 16.4 MB, 28 s. Addresses: 2,617,781 from
RÚIAN (163 MB CSV, made in 3 min 42 s), Písek and Kunžak held out; 2,677 postcodes. Transit:
service date 2026-12-15, 8 feeds, 61,205 stops, 338,714 connections (bus 267,391, tram 47,360,
rail 17,269, metro 5,723, coach 915), 6 s. Roads, geocode, walkability, basemap: not built here.

## 4. What didn't work or is left open

- **Not run** (the lead's steps): roads, geocode, walkability, basemap, manifest on a real
  build, validate, the search corpus. `read_points` on the real 163 MB CSV was not run either;
  only the unit test exercises it.
- The first address download finished but its shell never renamed the `.part` file; I checked
  the zip (6,258 members, CRC clean, size as the server reports) and renamed it by hand.
- ogr2ogr warns "several coordinate operations" for S-JTSK → WGS84; not investigated. Borders
  of neighbouring zones come from one layer, so they move together.
- The transit accuracy bench against TravelTime was not run (no calls made).
- No `cz` drive profile, no `cs` language entry, no Sreality listings adapter, no flag,
  example picture or overview shape: all for the lead.
- Unverified in this report: OSM names for the university and Karlův most in known places; the
  `CZ:urban` maxspeed tags; Sreality's terms; the ISV file's licence.
