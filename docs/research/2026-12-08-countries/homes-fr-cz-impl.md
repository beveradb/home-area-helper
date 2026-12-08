# Homes for France (Bien'ici) and Czechia (Sreality): built, tested, not deployed

Worktree `the repo`. Listings 0.9.0 → 0.10.0.
Nothing committed, `pipeline/` and `docs/` untouched.

## Bien'ici (`fr`, adapter `bienici`)
- `GET www.bienici.com/realEstateAds.json?filters={size, from, page, filterType: rent|buy, propertyType: [house, flat], sortBy: publicationDate, sortOrder: desc, onTheMarket: [true], limit: <polyline, lat first>}` plus `minPrice`, `maxPrice`, `minBedrooms`, `maxBedrooms` (all four confirmed; `propertyType: [house]` too).
- Answer: `total`, `realEstateAds[]`: id, price (rent per month, charges in), rooms, bedrooms, area, year, type, city, postcode, quarter, photo, dates. No street.
- Paging `from`/`size`; size 300 works (3 MB). The adapter fetches 2 pages of 300.
- **Usable point: 463 of 500 ads, 93%** (exact 56; disc of 250 m or less 407; dropped: wider disc 8, commune only 29). Rentals 179/200, sales 284/300. Setting `bienici_max_blur_m` (250); `extra.placedWithinM` says the blur.
- One Lyon cell: 476 rentals, 1,649 sales, so busy sale cells are truncated at 600.
- 6 requests, all 200, no refusal.

## Sreality (`cz`, adapter `sreality`)
- `GET www.sreality.cz/api/v1/estates/search?category_main_cb=1,2&category_type_cb=1|2&limit&offset&lat_min…lon_max`, plus `price_from`, `price_to`, `category_sub_cb` (layouts; all confirmed).
- Result: hash_id, advert_name (area parsed from it), layout, `price_czk`, photo, locality with GPS. No date, baths or year.
- Limit 300 works; 2 pages. Brno cell: 182 rentals, 495 sales.
- **Usable point: 414 of 420, 98.6%** (quarter/ward centroids dropped; 133 are street-level, flagged `extra.placedBy`).
- Listing links need the real words (`/detail/prodej/dum/x/x/<id>` gave 404); the built links matched the site's own for 24 of 24 homes found in search pages another session had saved.
- 6 requests: 4 search (200), 2 detail-page checks (302 sign-in bounce, then 404). No refusal.

## Files
Created: `listings/hah_listings/adapters/{bienici,sreality}.py`, `listings/tests/test_{bienici,sreality}.py`, fixtures `bienici_{rent_lyon_p1,rent_lyon_p2,rent_lyon_filtered,sale_lyon,sale_lyon_houses}.json`, `sreality_{rent_brno_p1,rent_brno_p2,rent_brno_filtered,sale_brno}.json`.
Edited: `listings/hah_listings/{config.py,filters.json,cli.py}`, `listings/{pyproject.toml,uv.lock,README.md}`, `listings/tests/test_app.py`, `app/src/homes/{format.ts,format.test.ts,filters.test.ts}`, `app/public/_headers`, `app/src/csp.test.ts`.
CSP hosts: `https://file.bienici.com`, `https://d18-a.sdn.cz`.

## Tests
`uv run pytest`: 702 passed, coverage 97% (both adapters 100%). `npm test`: engine 81, app 516 passed. `tsc --noEmit`: clean.

## Manifest
- fr: `LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "bienici"}`
- cz: `LISTINGS = {"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "sreality"}`

## DATA-SOURCES.md entries
**Bien'ici (homes on our own map): adopted.** Estate agents' portal; listings service's only source for `fr` (`adapters/bienici.py`, listings 0.10.0, not deployed). `GET /realEstateAds.json?filters=…`, area as an encoded polyline (polygon honoured). Probed 2026-12-08 (Mac, 6 requests, all 200): Lyon cell 476 to rent, 1,649 for sale; filters honoured. 93% of ads have a point within 250 m (11% exact); the rest are left out. 300 lookups a day, 2 pages of 300, cached 12 h; a 403, 429 or non-JSON answer pauses it. Terms not read; rung 2 standing decision. Photos from `file.bienici.com`; credited "Listings via Bien'ici". SeLoger, Leboncoin, Logic-Immo, PAP, Figaro: refused, not used.

**Sreality (homes on our own map): adopted.** Seznam's portal; only source for `cz` (`adapters/sreality.py`). `GET /api/v1/estates/search` by box, clipped by us. Probed 2026-12-08 (Mac, 6 requests, no refusal): Brno cell 182 to rent, 495 for sale; price and layout filters honoured. 98.6% placed at address, GPS or street. Same limits. Terms not read. Photos from `d18-a.sdn.cz`; credited "Listings via Sreality.cz".

## Unfinished
- Bien'ici's link `https://www.bienici.com/annonce/<id>` was not opened in a browser (single-page app): check one before shipping.
- Sreality photos on any host other than `d18-a.sdn.cz` are dropped (only that host was seen).
- `app/scripts/listings-contract.ts` compares `filters.json` with the live service: deploy the service first.
- No DATA-SOURCES.md edit, no deploy, no images requested.
