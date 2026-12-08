# Place-search corpus

Real queries, scored. Each region's file (`gb.jsonl`, `nl.jsonl`, `us-sc.jsonl`, `us-nc.jsonl`, `us-tx.jsonl`, …) holds a few hundred to a
thousand searches people would type or paste, each with the right answer taken from a source that
is **not** part of our index. That independence is the point: on 2026-12-02 every test passed
while ordinary home addresses found nothing, because the tests were written to fit the code and
the data. See `docs/handoff/2026-12-02-testing-handoff.md`.

| Region | Source of queries and answers | Licence |
|---|---|---|
| gb | HM Land Registry Price Paid (real addresses, England and Wales), located by OS Code-Point Open | OGL v3 |
| gb | OS Open Names: roads, towns, villages, hamlets, suburbs, stations | OGL v3 |
| gb | OS Code-Point Open: postcodes | OGL v3 |
| us-sc | South Carolina statewide NG911 address points (via OpenAddresses `us/sc/statewide`), **Sumter and Williamsburg counties only** | public record; not for commercial solicitation (SC Code 30-2-50) |
| us-sc | Census ZIP Code Tabulation Area gazetteer | public domain |
| us-nc | AddressNC, North Carolina's statewide address points (NC OneMap), **Wayne and Ashe counties only** | free and unrestricted use (nconemap.gov/pages/terms) |
| us-nc | Census place gazetteer: cities, towns and villages, and census-designated places | public domain |
| us-nc | Census ZIP Code Tabulation Area gazetteer | public domain |
| us-tx | StratMap Address Points (TxGIO), Texas's statewide address points, **McLennan and Milam counties only** | CC0 1.0 |
| us-tx | Census place gazetteer; Census ZCTA gazetteer | public domain |
| every other US state (`us-fl`, `us-pa`, …, from 2026-12-08) | OpenAddresses' sources for the state (`docs/OPENADDRESSES-US.md`), **only the two counties or ZIP codes the state's module holds out** (`pipeline/hah/regions/us_<st>.py`); Census place gazetteer; Census ZCTA gazetteer | per source; public domain |
| nl | BAG (Kadaster via PDOK), **Deventer and Westerwolde only**: addresses in five shapes; the BAG's woonplaatsen (places) | CC0 1.0 |
| nl | Postcodes from the built index (weak: it is the index) | CC0 1.0 |

Not answer keys: OpenStreetMap and Census TIGER (both are in the index).

**The held-out counties.** Since 2026-12-03 the 911 points are in the index too, except in two
counties kept out of it (`address_points.hold_out` in `pipeline/hah/regions/us_sc.py`): Sumter,
a city with an air base and suburbs, and Williamsburg, rural. The SC addresses are drawn from
those two alone, 300 each, so the corpus never grades the index against itself. They are
mid-sized on purpose: holding out Richland (Columbia) would cost the most-searched county the
exact points for good. Those two counties stay on OSM and Census ranges, as before; their
answers are what search does where no address register exists, which is most of the world.

**North Carolina** follows the same rule from its first build (2026-12-04): AddressNC's points are
in the index except in Wayne County (Goldsboro, Seymour Johnson Air Force Base and farmland) and
Ashe County (rural, in the Blue Ridge), and its 600 addresses are drawn from those two, 300 each.
Wake (Raleigh) and Mecklenburg (Charlotte) are not held out, for the same reason as Richland. It
also has 240 place cases from the Census place gazetteer, a source OpenStreetMap's place names
didn't come from: 80 incorporated places and 40 census-designated places, each bare ("Hobgood",
judged on the first five) and with the state ("Hobgood, NC"). The answer is the middle of the
place's own outline, so a result counts within the place's radius (at least 2 km). The ZIP cases
are a weak key in both states (the gazetteer is also the index): they catch a broken parser, not
missing data.

`reference/us-sc.jsonl` holds the statewide cases drawn before the points went in. Its answers
are now in the index, so it isn't scored nightly; score it by hand to compare builds
(`HAH_CORPUS_DIR=$PWD/corpus/search/reference …`). Don't hold out a different county without
re-drawing the corpus (`make_search_corpus.py us-sc` reads the hold-out from the region).

**The other US states (2026-12-08)** follow the same rule by one builder
(`make_search_corpus.py us-<st>`): 600 addresses from the state's two held-out counties, 40 ZIP
codes, and 80 incorporated places and 40 census-designated places each bare and with the state.
A state with few counties holds out two ZIP codes. Where a state's register has no towns or ZIP
codes (New Hampshire, Montana) every address case is a number and a street alone, judged on the
first five. A house number of only zeros ("0 Colby Rd", a parcel with no house) is never a case.
Floors are two points under what each state's first build scored.

## Run it

```sh
cd app
HAH_DATA_URL=https://data.homearea.info npx vitest run src/search.corpus.test.ts   # live
HAH_DATA_URL=http://localhost:8788 npx vitest run src/search.corpus.test.ts        # a local build (hah serve)
HAH_CORPUS_ONLY=gb ...                                                              # one region
```

It prints a scorecard per category (share right first, share in the first five, empty answers,
median distance of the first answer), writes every miss to `results/<region>.json`
(git-ignored), and fails when a category falls below its floor in `thresholds.json`.

A result counts when it is within the case's `km` of the answer (a postcode's point is near the
door, not at it) and, where `want` is set, of that kind. Cases with `top` are judged on the first
`top` results (a bare "Marston": there are many).

## Rebuild it

```sh
cd pipeline
uv run python scripts/make_search_corpus.py gb      # needs hah-data-cache/corpus/{pp-monthly.csv,opname_csv_gb.zip}
uv run python scripts/make_search_corpus.py us-sc   # needs hah-data-cache/corpus/sc-addresses-all.csv
uv run python scripts/make_search_corpus.py us-nc   # needs the region's address points (downloaded by a build) and us/2025_Gaz_place_national.zip
uv run python scripts/make_search_corpus.py us-tx   # the same; Texas's file is fetched once in a browser (see us_tx.py)
```

Sampling is seeded. Downloads and the SC export are described in the script's docstring. A new US
state is a few lines there (`us_addresses`, `us_zips`, `us_places`).

## When a real search fails

Add it to `src/search.data.test.ts` (the named, hand-checked cases), fix it, and re-run this corpus
to see that nothing else dropped. Raise a floor when a category improves for good.
