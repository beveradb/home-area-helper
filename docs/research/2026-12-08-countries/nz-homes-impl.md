# NZ homes: homes.co.nz adapter (`homesnz`), 2026-12-08

Built and tested, nothing deployed. Listings: 455 passed. `npm test`: engine 78, app 508 passed. `tsc --noEmit` clean.

## What the gateway returns
- `POST gateway.homes.co.nz/map/cards` → `{cards: [...]|null, hits, error: ""}`, newest first.
- **`price` is always null.** The price is words in `display_price`: "$720 per week" (all 207 rentals), "Asking price $590,000", "Enquiries over $…", "Price by negotiation", "Auction on…". About a third of sales have no figure.
- `state` 0 = sale, 3 = rent. No property type.
- Paging: `limit` + `page` work (50 + 32 of 82, no repeats). `limit: 350` returned 172 of 172; a full 350 is untested.
- Confirmed upstream filters: `rent_max`, `rent_bedrooms(_max)`, `rent_bathrooms`, `sale_min/max`, `num_bedrooms`. Unpriced sales pass its price filter.

## Requests
8, about 2 s apart, all HTTP 200, no refusal. My probes' User-Agent named `homearea-listings`; the adapter sends `Mozilla/5.0 (compatible; listings-lookup)`, a string not yet sent.

## Files
Created: `listings/hah_listings/adapters/homesnz.py`, `listings/tests/test_homes_nz.py`, six `listings/tests/fixtures/homesnz_*.json`.
Edited: `listings/hah_listings/{config.py,models.py,cli.py,filters.json}`, `listings/pyproject.toml` (0.8.0), `listings/uv.lock`, `listings/tests/test_app.py`, `listings/README.md`, `app/src/homes/{types.ts,client.ts,format.ts,FilterPanel.tsx}`, `app/src/words.ts`, `app/public/_headers`, `app/src/csp.test.ts`, `app/src/homes/{format,client,filters,FilterPanel}.test.*`, `DESIGN.md` (one clause).

## Decisions to check
- Module is `homesnz.py`, not `homes_nz.py`: `build_adapters` and the CLI import by adapter name.
- **Rents stay per week**: `pricePeriod` gains `"week"`. Cards say "$720 pw"; the filter label is "Rent, $ per week" (new `priceLabel` in `format.ts`). This also fixes Funda's label, which said "£".
- `money()` now uses `currencyDisplay: "narrowSymbol"`, so NZD shows "$", not "NZ$". Existing regions unchanged.
- Catalogue: `minBaths`, `minM2`, `maxM2`, `maxDays` (buy), checked locally. Price and beds go upstream. `type` is inferred from the title (unit title + unit number = flat; freehold without one = house): a guess.
- `filters.json` changed, so the catalogue hash changes: deploy the service before the app.

## Manifest
`LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "homesnz"}` (nz.py has `listings=None`).

## DATA-SOURCES.md entry
### homes.co.nz
- **What:** homes.co.nz's JSON gateway (Trade Me's site), the listings service's only source for `nz` (`adapters/homesnz.py`). Built in listings 0.8.0, not deployed.
- **Requests:** `POST https://gateway.homes.co.nz/map/cards`: `polylines` (encoded, latitude first), `limit`, `page`, channel flags, price and bedroom filters. No key or cookie.
- **Gives:** own coordinates, price as words (rents per week), beds, baths, floor area, address, agency, photo on S3 (`homes-listing-images`), page link. No property type.
- **Probed 2026-12-08 (Mac, 8 requests, all 200):** Ponsonby 35 to rent, 82 for sale; central Wellington 172 and 116; filters honoured.
- **Limits:** 300 lookups a day, up to 2 pages of 350, cached 12 h. A 403, 429 or non-JSON answer pauses it; getting round a refusal is not approved.
- **Terms:** not read; used under the rung 2 standing decision. Photos load from its host; credited "Listings via homes.co.nz".

## Unfinished
- No photo was fetched: whether the S3 URLs load in a browser is unchecked.
- A full 350-home page and `num_bathrooms` are unprobed.
- No NZ portal link, app version bump or e2e change. `docs/DATA-SOURCES.md` not edited.
