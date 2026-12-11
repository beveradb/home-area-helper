# The last five researched countries: Chile, Poland, Italy, Singapore, Brazil — 2026-12-10/11

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main (PRs #132 Chile, #135 Poland, #136 Italy, #137 Singapore, #138 Brazil)   **Status:** done: five regions live and checked in production (app 2.50.0, listings 0.26.0)

## Summary
Andrew (2026-12-10, `/recap` then "continue with the next countries on the queue list"): the queue
in `docs/DATA-SOURCES.md` "At a glance" held Italy, Poland, Singapore, Brazil and Chile. The lead ran
one agent per country in its own worktree (`../home-area-helper-<cc>`, branch
`feat/sess-20261210-add-<cc>`), from the second wave's brief plus a "Lessons from the second wave"
section. Chile, Italy, Poland and Brazil started together; Singapore when Chile finished. A network
drop killed all four first agents mid-work; `SendMessage` resumed each one. Each agent built,
validated and published its data in the cloud; the lead merged `origin/main` into each branch in
turn, bumped versions, ran every suite (JS, pipeline, listings, Playwright), had a reviewer agent
read the branch, deployed the listings service from the branch, opened the PR, merged after CI and
ran the live corpus and named searches. **The "At a glance" queue is now empty**: every country
researched on 2026-12-08 has shipped.

## What is live
| Region | Measure | Addresses | Timetables | Homes | Live search, first right |
|---|---|---|---|---|---|
| Chile `/cl` | own index per urban census zone (INE 2024: schooling, skilled work, unemployment), 4,835 zones | 3.61M INE census doors (via OpenAddresses) + OSM; no postcodes | DTPM Santiago, 19 regional city networks (2025 files, read a year back), FlixBus; pinned 2026-12-15 | Goplaceit, then Portal Inmobiliario (Chilean proxy); PI box links | 90% of 450 |
| Poland `/pl` | own index: 3,227 gmina parts + 1 km squares in big towns; half grid employment rate, half unemployment/education/PIT | 8.59M PRG points, 20,553 postcodes | 36 feeds, 535,681 connections, pinned 2026-12-15 | Otodom (its GraphQL with the polygon); Otodom `?geometry=` links | 97% of 660 |
| Italy `/it` | own index on 33,946 merged ISTAT 2021 sections (schooling, degrees, employment; age-standardised); MEF income per commune beside it | 20.4M ANNCSU | Trenitalia, Trenord, Italo, ~60 networks; read 2026-12-10 | Subito (point and radius); Idealista links carrying the area | 96% of 660 |
| Singapore `/sg` | own "type of home" score per URA subzone (GHS 2025 dwelling type), 217 of 332 | 126,754 (2020 OneMap copy + new HDB blocks), 122,098 postal codes | **estimated** frequency feed (`sg_transit.py`: busrouter.sg + 2021 headways; MRT/LRT from OSM) | 99.co's own search API; 99.co circle links | 95% of 525 |
| Brazil `/br` | own index per merged census sector (income, literacy, basic services), 146,104 areas, **ranked within each state** | 51.7M CNEFE doors, 862,840 CEPs | 2.23M connections (SPTrans, ARTESP, Rio, BH, Curitiba, Recife, Fortaleza, Porto Alegre); pinned 2026-12-15 | QuintoAndar, then ZAP Imóveis (Brazilian proxy); ZAP/VivaReal box links | see below |

Brazil's live corpus: 91.4% of 660 on the build; the live run after the 2.50.0 deploy is in the
"Afterwards" note at the end if it was added. Full live corpus with Brazil's search code: **all 80
regions above their floors**.

## Decisions (check these)
- **Brazil is one whole region** (Andrew's whole-countries rule), not the research's five IBGE
  regions; it fitted (geocode on an xlarge on-demand builder, 1 h 50). **Ranked within each state**
  (nationally, all of central São Paulo was the top tenth), as Canada by province.
- **Every measure is our own index** (no current published small-area one in any of the five):
  Chile's ISMT is 2017 (ours agrees per commune at Spearman 0.72); Italy validated against IDISE
  (median 0.64) and MEF income (0.73); Singapore against planning-area income (0.74).
- **Singapore's whole timetable is estimated**, and its addresses rest on a 2020 community copy of
  OneMap: the LTA DataMall key and a OneMap token both need a sign-up with a captcha (a human step
  for Andrew). Done by hand, they would give real headways and current addresses.
- **Poland registered a free GUS BDL API key** (`BDL_API_KEY`, in `~/Projects/beveradb/.envrc` and
  the builder's secrets) under the free-sign-ups rule.
- **Homes under the standing yes on blocks**, strict limits everywhere (≤150 lookups a day, 4 s
  pace; proxy-only sources 40–100): Otodom (robots.txt disallows its API), Subito (robots.txt
  forbids automated access; its JSON API, about 3× the homes, also disallowed and not used), 99.co
  (terms unread), Portal Inmobiliario, ZAP Imóveis.
- **Italy's transit is read on 2026-12-10**: Trenitalia's file for the timetable from 13 December is
  provisional (2,180 trips on the 15th against 8,472 on the 10th).
- **Accepted plausibility findings:** `measure-varies@Warsaw`, Naples at 0.9× walking (the check's
  point is on the Capodimonte hill), Salvador `no-timetable`.
- **GitGuardian:** its "JSON Web Tokens" in `listings/tests/fixtures/otodom_*.json` are OLX CDN image
  paths (file name and watermark, signed by OLX), not credentials. Explained on #135;
  `.gitguardian.yaml` ignores those three fixtures (it seems to take effect only from main). The
  check isn't required; #135–#138 merged with it red for that reason only.

## What changed beyond the region modules
- Listings adapters: `goplaceit`, `portalinmobiliario`, `otodom`, `subito`, `ninetynine`,
  `quintoandar`, `zapimoveis` (0.21.0 → 0.26.0; each deployed from its branch with main merged;
  contract check passed each time, 296 requests at the end).
- Languages in `app/src/geocode.ts`: `pl` (new: "ul.", "10/12" flats, "00-001 Warszawa"),
  `tidyItalian`, `tidySingapore` (+ short forms Bt/Jln/Lor/Upp), `tidyBrazilian` (inside
  `tidyPortuguese`), Chilean forms in `tidySpanish`. Road profiles `cl`, `pl`, `it`, `sg`, `br`.
- **Search for every region (Brazil):** when word-town keys fill every try the rarest typed word is
  looked up too; a place under its own name ranks a little above one with it only as an old name.
- `Source.headers` (`pipeline/hah/sources.py`); `geojson_features` takes a GDAL path string.
- Review fixes made by the lead: `test_cl` leaked `HAH_TRANSIT_DATE` into `test_transit` (CI red);
  a duplicate `LANGUAGE_GENERIC["it"]` left by the merge; `sg_transit` accepted a network whose bus
  services got no trips; `tidyBrazilian` dropped the door number on streets named with a number
  ("Rua 7 de Setembro, 200 - Centro"); a withheld (`X`) mean income read as R$1.

## Learnings / gotchas
- **Merging agent branches:** the union of "both added a line" is the common case, but stacking both
  sides of a hunk breaks wherever the hunk ends inside a structure (a TS object, a JSX fragment, a
  Python `RegionConfig(`, a `describe` block). What worked best for the last, biggest merge (Brazil):
  take main's file and re-apply the branch's own diff from the merge base (`patch --fuzz=3`), then
  apply rejected hunks by anchor; merge `filters.json` as JSON (append each list's new sources).
  Always run the typecheck and every suite after; `csp.test.ts` must list hosts in the header's order.
- **A region test that calls `build_transit` must `monkeypatch.setenv` then `delenv`
  `HAH_TRANSIT_DATE`**, or the pinned day leaks (`os.environ.setdefault`) into later tests.
- **An agent's `hah serve` on port 8797** breaks other worktrees' Playwright runs (the stub listings
  port). Serve on 8798+.
- **Data published before its listings code is deployed** makes `listings/deploy.sh`'s contract
  check report `unknown_region` for that region until its branch deploys (regions.json drives it).
  Harmless to users (the app only shows regions in `config.ts`).
- `hah cloud --cache` takes folders only (a file path makes an empty directory on the builder); a
  `--from` run needs `basemap` in `--cache` (basemap files are links into the cache).
- Walkability ran out of memory on a small builder for Chile: `--size large`.
- The publish's Cloudflare purge fails with "Authentication error" (warning only; `regions.json`
  catches up after its 5-minute cache).
- Three `test_at.py` tests fail on any machine whose shell has `MOBILITAETSVERBUENDE_*` set (they
  read the real account): run the pipeline suite with a clean environment (`env -i PATH=… HOME=…`).
- `overview-map.json` is 116 kB with all five (limit 120 kB): the next big country will need a
  coarser outline.

## Open threads & next steps
- **The queue is empty.** Next countries need research first: `docs/roadmap/05-new-regions.md`,
  "Europe (not researched yet)", then the rest of the world.
- **Brazil, doors on date-named streets:** "Rua 7 de Setembro 200" / "Avenida 9 de Julho 1000" find
  the street but "no number on our map" (the spelled-out "Sete de Setembro" finds nothing). The
  parsing is fixed; how the index files these streets' doors needs a look in the pipeline.
- **Brazil's income fix** takes effect only when the income table's small JSON
  (`br/…renda_responsavel….json` beside the zip in the cache) is made again: delete that derived
  JSON (not the source zip) before the next Brazil zones build.
- **Singapore:** Andrew to sign up by hand for LTA DataMall (picture captcha) and OneMap (reCAPTCHA)
  if real headways and current addresses are wanted; the Jurong Region Line (OSM: under construction).
- **January transit rebuilds:** cl, pl, br (pinned 2026-12-15), it (read 2026-12-10, provisional
  winter file), plus the earlier list (pt, ee, mx, fr, es, de; at/ch year constants). ARTESP's URL
  changes with each new file.
- Italy: Immobiliare.it's area link unverified (its anti-bot refused); Catania's metro and EAV's buses.
- Chile: the Red Regional app's backend (unofficial, no trip times) is Andrew's call; no regional trains.
- Poland: Bielsko-Biała and Grudziądz without timetables; SKM Warszawa counted twice; GUS PIT share
  reading for powiat cities unconfirmed.
- TravelTime references for all five (ask Andrew first).

## Related docs
- `docs/research/2026-12-08-countries/{cl,pl,it,sg,br}-impl.md` (each build's report)
- `docs/DATA-SOURCES.md` (each country's sources; "At a glance" now empty), `docs/DATA.md`, `docs/ACCURACY.md`
- Previous: `docs/sessions/2026-Q4/2026-12-10-more-countries.md`
