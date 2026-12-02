# Place-search corpus

Real queries, scored. Each region's file (`gb.jsonl`, `us-sc.jsonl`) holds a few hundred to a
thousand searches people would type or paste, each with the right answer taken from a source that
is **not** part of our index. That independence is the point: on 2026-12-02 every test passed
while ordinary home addresses found nothing, because the tests were written to fit the code and
the data. See `docs/handoff/2026-12-02-testing-handoff.md`.

| Region | Source of queries and answers | Licence |
|---|---|---|
| gb | HM Land Registry Price Paid (real addresses, England and Wales), located by OS Code-Point Open | OGL v3 |
| gb | OS Open Names: roads, towns, villages, hamlets, suburbs, stations | OGL v3 |
| gb | OS Code-Point Open: postcodes | OGL v3 |
| us-sc | South Carolina statewide NG911 address points (3.1M, via OpenAddresses `us/sc/statewide`) | public record; not for commercial solicitation (SC Code 30-2-50) |
| us-sc | Census ZIP Code Tabulation Area gazetteer | public domain |

Not answer keys: OpenStreetMap and Census TIGER (both are in the index).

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
```

Sampling is seeded. Downloads and the SC export are described in the script's docstring.

## When a real search fails

Add it to `src/search.data.test.ts` (the named, hand-checked cases), fix it, and re-run this corpus
to see that nothing else dropped. Raise a floor when a category improves for good.
