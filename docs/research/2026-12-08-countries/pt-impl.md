# Portugal (`pt`): implementation report, 2026-12-09

Branch `feat/sess-20261209-add-pt` (worktree `home-area-helper-pt`). Built only in the cloud
(`hah cloud run`, small builder, on demand after the first two spot builders were reclaimed in the
same wave). The research report is `pt.md`; what shipped is in `DATA-SOURCES.md` and `DATA.md`,
"Portugal (`pt`)".

## Decisions (session's, for Andrew to check)

1. **The mainland only.** Madeira and the Azores are left out: a region is one ring
   (`hah/area.py`), a ring round all three would be mostly ocean, and the Azores are in another
   time zone with no timetables. Madeira could be a small region later (two bus feeds). Spain left
   out its Canaries the same way.
2. **Our own index per parish, not EDI-PT.** The only published small-area index is EDI-PT, from
   the **2011** census (a score and quintile per parish on 2020 codes, figshare 7188554, no licence
   stated). Under the published-index rule it was considered and not shown, as Spain's IP2011 was:
   fifteen years old. It agrees loosely with ours (Spearman 0.33 over 2,872 parishes; overcrowding
   alone 0.44, income 0.05). If Andrew prefers a published index however old, `zones/pt.py` can read
   it as published.
3. **Income where INE doesn't publish a parish (2,140 of 2,874; 734 have their own) is the municipality's figure**, in
   both the index and the Income filter; the help text says so.
4. **Addresses from INE's own register via OpenAddresses** (the research said there was none: 2.3
   million doors, CC BY 4.0). Its street names are the postal service's short forms and drop
   articles; OSM's spelling wins where both have the street (grouped without articles and titles).
5. **Transit date pinned to Tuesday 2026-12-15** (`HAH_TRANSIT_DATE`): Metro de Lisboa, Metro do
   Porto, Carris and TCB end on 2026-12-31. STCP's latest file ended on 2026-11-26 and is read on
   the same weekday inside it. **Rebuild transit in January.**
6. **Homes:** Casa Sapo on the map (its drawn-area POST; 150 lookups a day, 4 s pace) under the
   standing yes; it 429ed our ninth request in 90 s during probing, so the Portuguese proxy matters.
   Imovirtual links carry the drawn area. No apology needed.

## Numbers

- Zones: 2,874 parishes, all joined to the BGRI 2021 (dissolved by `DTMNFR21`); five indicators.
- Addresses: 2,314,373 register doors (12,235 held out: postcode areas 3000, central Coimbra, and
  7100, Estremoz, where OSM numbers 88% and 85% of the doors; 15% nationally); 491,224 OSM numbers;
  142,812 postcodes and 524 four-digit areas.
- Transit (2026-12-15, 07:00–09:00): 210,463 connections, 23,918 stops, 22 feeds, none at 0. Bus
  201,028; rail 3,039 (CP 2,793, Fertagus 246); metro 5,158 (Lisboa 2,339, Porto 2,819); tram 1,115
  (Metro Sul do Tejo); ferry 76; coach 47 (not offered). Thirty minutes by any public transport
  from Rossio 56 km² (walking 3.3), from Porto São Bento 49 km², Braga 40 km².
- `hah validate`: 21 checks, 0 failed, 0 warnings. 625 MB, 18,064 files.
- Search corpus: 557 cases, **95% first right** (addresses 92–95%, towns 95%, villages 94%,
  postcodes 100%).

## What the corpus found, and the fixes

First build: 88% first right, addresses 80%. Fixes: a street named after a date ("Rua 5 de Outubro
14": the door number is the last number), titles the register gives and OSM doesn't ("Rua Doutor
António José de Almeida" is OSM's "Rua António José de Almeida": optional in search, left out of the
grouping key), "S" as Santa before a woman's name ("R S MARIA"), BRIG and CEL spelled out, and the
postal service's three-letter municipality codes dropped from localities ("Veiros Etz"). Then 95%.

## Left undone

- TravelTime measurement (asks Andrew first). Coimbra-B's train reach equalled walking in a quick
  check: not investigated.
- Rede Expressos, the north's and centre's regional buses, Porto's UNIR and Coimbra's SMTUC have no
  open feed in the catalogue.
- Imovirtual on the map (its list has no coordinates); Idealista.pt (DataDome).

## Runs and publish

- Validated build: `20261209-193926-6d4e` (the corpus and floors come from it).
- Published: `20261209-195245-66fe` (the same commit's build again, with `HAH_TRANSIT_DATE`, then
  `hah publish pt --no-live-checks --version 2026-12-09`); live as `pt/2026-12-09`. Its Cloudflare
  cache purge failed ("Authentication error"); `regions.json` already listed `pt` afterwards.
- Against live data: the corpus scores the same (95% first right) and the seven named searches pass.
- The listings service needs a deploy (Casa Sapo adapter, `pt` region) before "Show homes" works.
