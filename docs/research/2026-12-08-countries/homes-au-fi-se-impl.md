# Homes for au, fi, se: listings 0.9.0 (built, not deployed)

All three adapters are built and tested. 17 real requests, all HTTP 200, no refusal or challenge.

## What each source returns

- **view.com.au (`viewau`, 6 requests).** The page's `__NEXT_DATA__` has `pins`: the search's first 200 homes with coordinates, price words, beds, baths, car spaces, type, plot, photo. **No paging**: `page=2` returns the same 200 pins and `size` is ignored, so it is one request a lookup, `truncated` above 200 (the Sydney cell: 515 to rent, 358 for sale). `priceFrom`, `priceTo`, `/N-bedrooms/` in the path and `exactBeds=1` all took. Rents are per week.
- **Oikotie (`oikotie`, 7 of 8).** As briefed; `limit=200` and `offset` work, and several postcodes go in one search. Each postcode id costs one small request (kept in memory). I chose **at most 8 postcodes**, those whose point is within 1 km of the cell's box, nearest first, and 2 pages (400 homes). `price[min/max]` and `roomCount[]` took. `beds` is rooms less one.
- **HomeQ (`homeq`, 4 of 6).** As briefed; `amount=200` took, and page 2 gave the other 89 of 289. `min_rent`, `max_rent`, `min_room`, `max_room` took (27 homes, exactly our own reading). A `buy` lookup asks nothing and returns nothing. `beds` is rooms less one.

## Files

- **Created** in `listings/`: `hah_listings/adapters/{viewau,oikotie,homeq}.py`, `tests/test_{viewau,oikotie,homeq}.py`, and fixtures `viewau_{rent,sale,rent_filtered}.html`, `oikotie_{rent,sale_p1,sale_p2,rent_filtered,location_00100}.json`, `oikotie_page.html` (invented tokens), `homeq_{stockholm,goteborg_p1,goteborg_p2,goteborg_filtered}.json`.
- **Edited** in `listings/`: `hah_listings/{config.py,cli.py,filters.json,models.py}` (models: a comment only), `tests/test_app.py`, `README.md`, `pyproject.toml` and `uv.lock` (0.9.0).
- **Edited** in `app/`: `src/homes/format.ts` (`SOURCES` and `MONEY` are there, not in `client.ts`), `src/homes/format.test.ts`, `src/homes/filters.test.ts`, `public/_headers`, `src/csp.test.ts`.
- Photo hosts added to the CSP: `https://view.com.au/viewstatic/images/`, `https://cdn.asunnot.oikotie.fi`, `https://media.homeq.se`.

## Tests

- `uv run pytest`: 565 passed, coverage 97%.
- `npm test`: engine 78 passed, app 513 passed and 1 skipped.
- `npx tsc --noEmit`: clean.

## Manifest `LISTINGS`

```python
# au
{"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "viewau"}
# fi
{"url": "https://listings.homearea.info", "channels": ["rent", "buy"], "source": "oikotie"}
# se
{"url": "https://listings.homearea.info", "channels": ["rent"], "source": "homeq"}
```

## DATA-SOURCES.md entries (not written: the lead adds them)

- **view.com.au** (au; rent and sale; listings 0.9.0, not deployed). Its map search page for a cell's box, the homes read from `__NEXT_DATA__`. One request a lookup, first 200 homes, 300 lookups a day. Rents per week. Probed 2026-12-08: 6 requests, all 200. Terms not read; the rung 2 decision. realestate.com.au and Domain refuse and are not used.
- **Oikotie** (fi; rent and sale; listings 0.9.0, not deployed). `/api/search` with the page's three tokens, by up to 8 postcodes near the cell (our postcode points), homes kept by their own coordinates; 400 homes a lookup, 200 lookups a day. Probed 2026-12-08: 7 requests, all 200. `robots.txt` disallows `/api*`; terms not read; the rung 2 decision.
- **HomeQ** (se; rentals only; listings 0.9.0, not deployed). `POST api.homeq.se/api/v3/search` with the cell's box; 400 homes a lookup, 300 lookups a day. Probed 2026-12-08: 4 requests, all 200. Terms not read; the rung 2 decision. Nothing for sale: Hemnet and Booli refuse.

## Unfinished or to confirm

- Nothing is deployed; the service must go out before the app, because the filter catalogue changed.
- **Oikotie works only once `fi` is published**: until then every lookup fails softly and caches nothing. A cold lookup makes up to 11 requests (page, 8 ids, 2 searches).
- Oikotie's page sets a bot-check vendor's cookie (DataDome). Nothing was challenged and no cookie is sent, but it is the likeliest of the three to start refusing.
- Oikotie's token lifetime is unknown: tokens are kept 10 minutes, and a 401 fails that lookup so the next one refetches them.
- Oikotie's building codes 2 (row house) and 4 (detached) were each seen on one card only.
- All three adapters send a desktop Chrome `User-Agent`, as the Redfin and Realtor adapters do; a plainer one was not tried, since a refusal would have ended work on the source.
- No photo was fetched, so the image URLs are unverified by request (view.com.au's is copied from the page's own `<img>` tags).
- `beds` as rooms less one for Finland and Sweden is my choice.
- A `se` buy lookup that reaches the service is still charged as a lookup.
- The pipeline region modules still say `listings=None`.

Full probe notes are in `listings/README.md`, one section per source.
