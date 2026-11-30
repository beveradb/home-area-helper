# homearea.info listings service

Returns homes for sale or to rent inside a polygon, for the map on homearea.info. Design:
`docs/superpowers/specs/2026-11-30-listings-service-design.md`. Plan:
`docs/superpowers/plans/2026-11-30-listings-service.md`.

It runs on the home server (hf1) behind the Cloudflare Tunnel. The static site works without it.

## Run and test

```bash
cd listings
uv sync
uv run pytest -q --cov=hah_listings          # no live network; recorded fixtures only
HAH_LISTINGS_DEV=1 HAH_LISTINGS_DB=/tmp/listings.sqlite uv run uvicorn hah_listings.app:app --port 8080
```

## Settings

Every default is a field of `Settings` in `hah_listings/config.py`. Override one with
`HAH_LISTINGS_<FIELD>` (for example `HAH_LISTINGS_CELL_DEG=0.1`, `HAH_LISTINGS_DB=/data/listings.sqlite`).

Secrets come from the environment only and are never logged:

| Variable | Use |
|---|---|
| `TURNSTILE_SECRET` | Verifies Turnstile tokens. Without it the service refuses to start, unless `HAH_LISTINGS_DEV=1` |
| `SESSION_KEY` | Signs session tokens. Required unless `HAH_LISTINGS_DEV=1` (then a random key is made at start) |
| `NTFY_TOKEN` | Alerts to ntfy. Without it alerts are skipped |
| `RENTCAST_KEY` | For the RentCast adapter (not built yet) |

`HAH_LISTINGS_DEV=1` with no `TURNSTILE_SECRET` accepts any non-empty Turnstile token. Use it
only for local development and tests.

## API

- `GET /healthz` → `{ok, sources: {redfin: "ok" | "open" | "budget"}}`. No auth, no upstream calls.
- `POST /v1/session` `{turnstileToken}` → `{token, expiresAt, lookupsLeft}`.
- `POST /v1/listings` with `Authorization: Bearer <token>` and
  `{region, channel: "buy" | "rent", polygon, filters?}` → homes inside the polygon.

Errors are `{error, retryAfter?}`: 400 (`invalid`, `too_wide`, `too_many_vertices`,
`outside_region`, `bad_request`), 401 (`session`, `turnstile`), 404 (`unknown_region`),
413 (`too_large`), 429 (`quota`), 503 (`unavailable`).

## Redfin: what was probed (2026-11-30, from hf1)

Five requests to redfin.com, one image `HEAD` to its photo CDN. All answered HTTP 200; no blocks.
The test area was one grid cell of downtown Charleston (lon -79.95 to -79.90, lat 32.75 to 32.80).

| # | Request | Result |
|---|---|---|
| 1 | Sale, no filters | 174 homes, all inside the cell |
| 2 | Rent, no filters | 170 homes |
| 3 | Sale with `min_price=600000&max_price=1500000&min_beds=3&max_beds=4` | 70 homes. Prices all in range, beds from 1 to 9: **the price names work, `min_beds` and `max_beds` are ignored** |
| 4 | Sale with `min_price`, `max_price`, `num_beds=3&max_num_beds=4` | 23 homes, exactly the homes from request 1 that match. **Beds are `num_beds` (minimum) and `max_num_beds`** |
| 5 | Rent with `min_price=1500&max_price=2500&num_beds=2&max_num_beds=3` | 11 homes, every one with a price range and a beds range that overlaps the filter. The same four names work for rentals |

So the adapter sends `min_price`, `max_price`, `num_beds` and `max_num_beds` on both channels.
The service applies the filters again in code. The property type filter is not sent upstream
(not probed); it is applied in the service only.

Other things the recordings showed:

- Sale responses begin with `{}&&`. **Rental responses do not**: they are plain JSON with
  `homes` at the top level and no `payload` or `resultCode`. The adapter accepts both.
- Rentals carry `propertyId` as a string, sales as a number.
- Rental `propertyType` 13 is used for some apartment buildings as well as townhouses, so a
  rental's `type` is a hint.

### Photos

- **Sale:** the search response has no photo URL, but it has what the URL is built from:
  `mlsId.value`, `dataSourceId`, `photos.value` (position ranges with a version, such as
  `0-53:0`) and `primaryPhotoDisplayLevel`. `additionalPhotosInfo` was empty for every home;
  there is no `alternatePhotosInfo` or `staticMapUrl`.
  The usual pattern,
  `https://ssl.cdn-redfin.com/photo/<dataSourceId>/mbphoto/<last 3 of mlsId>/genMid.<mlsId>_0.jpg`,
  was checked once with a `HEAD` for a home whose first photo has version `0`: HTTP 200,
  `image/jpeg`. The adapter emits `photo` for those homes only (93 of 174 in the recording).
  For other versions (`0-59:1`, `0-175:J,…`) the file name is different and **has not been
  verified**, so those homes get no `photo`. One more `HEAD` on a version-1 home would settle
  whether `genMid.<mlsId>_1.jpg` is right and roughly double the photo coverage.
- **Rent:** no usable photo. The response has only `photosInfo.photoRanges` (positions and
  a version) and a Google `staticMapUrl`; nothing to build an image URL from without another
  request. Rentals get no `photo`.

### Fixtures

`tests/fixtures/redfin_sale.json` and `redfin_rent.json` are requests 1 and 2, cut to five
homes each. Agent, broker, phone, email and attribution fields are removed, as are the map
key in `staticMapUrl` and the external listing links. The sale file holds the JSON after the
`{}&&` prefix; tests put the prefix back. `redfin_challenge.html` is hand-written.

To probe again (from the machine the service runs on, sparingly):

```bash
python -m hah_listings.cli probe redfin --channel buy --min-price 600000 --min-beds 3
```

It makes one request per channel, five seconds apart, and stops at the first block.
