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

Limits on callers and load (all in memory, per process, reset on restart):

| Setting | Default | Meaning |
|---|---|---|
| `listings_rate_per_min` | 30 | `/v1/listings` requests a session may make per minute, cache hits included |
| `listings_ip_rate_per_min` | 60 | The same, per client address across its sessions |
| `session_rate_per_10min` | 10 | `/v1/session` requests per client address per 10 minutes |
| `max_concurrent_lookups` | 4 | Lookups worked on at once |
| `lookup_queue_s` | 5 | How long an extra lookup waits for a slot before `503 busy` |
| `max_bbox_cells` | 256 | A polygon whose bounding box spans more cells is `too_wide` before any geometry is done |
| `turnstile_hostnames` | empty | Hostnames a Turnstile token must have been solved on. Empty accepts any; the service logs a warning at startup when it is empty outside development mode. The deployment sets it |

Upstream calls to one source go one at a time. A request that cannot get its turn within its
deadline (`deadline_s`) returns what it has. Two requests that need the same missing cell share
one upstream call; only the first is charged quota for it.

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
- `POST /v1/session` `{turnstileToken}` → `{token, expiresAt, lookupsLeft}`. A Turnstile token
  is used up once Cloudflare has given a definite answer about it, good or bad. If Cloudflare
  cannot be reached the answer is `503 verify_unavailable` and the same token may be sent again.
- `POST /v1/listings` with `Authorization: Bearer <token>` and
  `{region, channel: "buy" | "rent", polygon, filters?}` →
  `{source, fetchedAt, cached, partial, incomplete, truncated, fields, attribution, listings}`.
  - `incomplete`: some part of the polygon could not be served at all (not even from an old
    copy), so homes may be missing from the answer.
  - `partial`: the answer is incomplete **and** repeating the same request will fetch more.
    `incomplete` without `partial` means a retry now would not help (every source is paused
    or out of budget for the missing part).
  - `truncated`: a source hit its result cap for some part of the area.
  - Filters: `minPrice`, `maxPrice` from 0 to 1e9; `minBeds`, `maxBeds` whole numbers from 0 to
    50; `type` one of `any`, `flats`, `houses`. Anything else is `400 bad_request`.

The caller's address is Cloudflare's `CF-Connecting-IP` header and nothing else. Outside
development mode a request without it (one that did not come through Cloudflare) gets
`400 no_client_ip` on `/v1/session` and `/v1/listings`; the socket peer and `X-Forwarded-For`
are never used. An IPv6 address counts as its /64 for quotas, rate limits and the address a
session token is bound to.

Errors are `{error, retryAfter?}`:

| Status | `error` | When |
|---|---|---|
| 400 | `bad_request` | Body is not valid JSON, a field is missing or of the wrong type, or a filter number is out of range |
| 400 | `invalid`, `too_wide`, `too_many_vertices`, `outside_region` | The polygon |
| 400 | `no_client_ip` | No `CF-Connecting-IP` header outside development mode |
| 401 | `session` | Missing, malformed, forged or expired session token, or one from another address or browser |
| 401 | `turnstile` | Turnstile token refused, already used, or longer than 2,048 characters |
| 404 | `unknown_region` | No such region, or it has no listings source |
| 413 | `too_large` | Body over `max_body_bytes` |
| 429 | `rate` | Too many requests per minute (or sessions per 10 minutes); `retryAfter` says when |
| 429 | `quota` | The session's or the address's allowance of upstream lookups is spent |
| 503 | `busy` | Too many lookups under way; `retryAfter` 5 |
| 503 | `unavailable` | No source could serve any of the area; `retryAfter` says when to try again |
| 503 | `verify_unavailable` | Cloudflare's Turnstile check could not be reached; the token is still good |

Only lookups that called a source are written to the `log` table. Cache hits are logged at
debug level only.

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
