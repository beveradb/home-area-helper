# homearea.info listings service

Returns homes for sale or to rent inside a polygon, for the map on homearea.info. Design:
`docs/superpowers/specs/2026-11-30-listings-service-design.md`. Plan:
`docs/superpowers/plans/2026-11-30-listings-service.md`.

It runs on the home server hf2 (moved from hf1, which is saturated) behind the Cloudflare Tunnel. The static site works without it.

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
| `RENTCAST_KEY` | The RentCast API key. Without it the RentCast source is not built and `/healthz` does not list it |
| `PROXYEMPIRE_PROXY` | ProxyEmpire's residential proxy as `host:port:user:password`. Without it the `proxyempire` transport is left out |
| `FIRECRAWL_API_KEY` | Firecrawl's API key. Without it the `firecrawl` transport is left out |
| `TRAVELTIME_APP_ID`, `TRAVELTIME_API_KEY` | TravelTime's API, through the guard (below). Without them `/v1/traveltime/*` answers 503 |
| `ADMIN_TOKEN` | The operator's bearer token for `/v1/traveltime/*`. Without it no one may call them |
| `POSTMARK_TOKEN` | The Postmark server token ("homearea alerts") that sends alert emails (`mailer.py`). Without it no alert can be set (the confirm email can't go) |
| `GITHUB_FEEDBACK_TOKEN` | A fine-grained GitHub token, Issues read and write on `beveradb/home-area-helper` only, for `POST /v1/feedback` ("Report a problem", `feedback.py`). Without it the form answers 503 and offers email |

`HAH_LISTINGS_DEV=1` with no `TURNSTILE_SECRET` accepts any non-empty Turnstile token. Use it
only for local development and tests.

## Metered APIs: the guard (`guarded.py`, from 2026-12-07)

Every call to a metered third-party API goes through the service, never from a browser or a script
(Andrew, 2026-12-07, after one scripted capture used TravelTime's whole month). For each API the guard:

- **records every successful raw response for good** (`api_cache`, keyed by the endpoint, the
  `Accept` format and the request body in canonical JSON) and answers the same request from it, free;
- **caps calls below the provider's**, in its units, per UTC day and calendar month, refusing
  before anything is sent: TravelTime `guard_traveltime_day` 10 and `guard_traveltime_month` 90
  searches (its free tier: 100 a month, 120 a minute);
- **charges before sending** (a call that dies half way still counts) and writes every call to a
  ledger (`api_calls`): when, what, the charge, the status;
- sends **one call at a time**, `guard_pace_s` apart, and **never retries**. A 429 closes the API
  until the 1st of next month and alerts (ntfy); so does nothing else;
- alerts at 80% of the month. Guard counters are never purged (a quiet fortnight would otherwise
  reset the month).

Operator endpoints (bearer `ADMIN_TOKEN`; visitors can't use them yet):

- `POST /v1/traveltime/<time-map|time-map/fast|time-filter|time-filter/fast>`: the body as TravelTime
  takes it; `Accept: application/geo+json` for GeoJSON. Answers with TravelTime's body and
  `X-Guard-Cached: 1|0`, `X-Guard-Charged: n`; refusals are 429 `{"error": "guard_day" | "guard_month" |
  "guard_closed"}`, TravelTime's own errors 502.
- `GET /v1/traveltime/usage` → today's and this month's use against the caps, `closedUntil`, how many
  answers are recorded, and the last 50 calls.

Areas captured before the guard existed are loaded into its record with
`docker exec homearea-listings /app/.venv/bin/python -m hah_listings.cli import-traveltime <file>`
(the 120 Dutch areas of 2026-12-06: `<cache>/transit/refs/nl-traveltime.geojson`).

## Email alerts (`alerts.py`, from 0.29.0)

An email when a new home that fits is listed in an area someone chose. Design:
`docs/superpowers/specs/2026-12-13-home-alerts-design.md`. Off unless `HAH_LISTINGS_ALERTS_ENABLED=1`.

- **Slots.** Regions that share a source form a pool (`config.alert_pools`): every US state and Canada
  share Redfin (10 slots), Ireland and Northern Ireland PropertyPal (6), every other region 3 (Estonia 2).
  An alert holds a slot while pending (48 h) or active (30 days from confirming or "Keep"). A pool also
  has a day's allowance of cells, `alert_share` (25%) of the smallest day budget among the sources its
  regions ask first; a new alert is refused (`full`, with `freesOn`) when its cells, counted once per
  cache key, would take the pool past it.
- **Budgets.** The daily run asks sources as the service's own caller (`service.Caller`): no visitor quota or
  per-request cap, but a source only while alerts have taken less than 25% of its day budget
  (`alerts:<source>`) and the budget itself is at most half used (`alert_reserve`). RentCast and Portal
  Inmobiliario are never asked. A cell that can't be had is left out that day, never served old.
- **New.** Each cell's homes are recorded as seen the first time it is filled (at confirming, or later),
  without an email, with the source that filled it; afterwards a home that fits and wasn't seen is new,
  but only while the same source fills the cell (a fallback's ids would all look new: its homes are just
  remembered). Postmark's error text is never logged (it can name the address), only its codes. Possible bait is left out unless the
  search asks for it. One email a local day from 07:00 in the pool's zone, only when something is new, at most
  10 homes listed.
- **Ending.** A reminder 3 days before the end, an "ended" email, and the rows deleted. A hard bounce or spam
  complaint (Postmark's webhook) deletes at once.

Routes (all JSON; the token is `<id>.<hmac>` from the email's link, sent in the body, never in a URL but the
one-click one):

- `GET /v1/alerts/regions` → `{<region>: {available, freesOn?}}` for regions with alerts.
- `POST /v1/alerts` `{turnstileToken, email, request, link?}` → `202 {status: "sent"}`, also when the address
  already has an alert (one per address): then its link is mailed instead (once an hour), so the answer
  never says who has one; `409 {error: "full", freesOn}`,
  `409 busy` (two at once for one address), `400 unsupported_region | bad_email | bad_request |` a polygon error,
  `401 turnstile`, `429 rate` (3 an hour and 5 a day per address, 30 a day for everyone), `503 unavailable`
  (the confirm email couldn't be sent; nothing is kept). `link` must start `https://homearea.info/`.
- `POST /v1/alerts/resend` `{turnstileToken, email}` → `202` always; mails the alert's link if there is one (once an hour).
- `POST /v1/alerts/view` `{token}` → `{status, region, channel, filters, polygon, link, email (masked), expires, actions}`, or `404 ended`.
- `POST /v1/alerts/act` `{token, action: confirm | keep | delete}` → the new state, or `404 ended`.
- `POST /v1/alerts/unsubscribe/<token>` (RFC 8058 one-click, `List-Unsubscribe-Post`) → deletes. A `GET` is 405.
- `POST /v1/alerts/postmark` (basic auth `postmark` / `ADMIN_TOKEN`): Postmark's bounce, spam-complaint and
  subscription-change webhook.
- `/healthz` → `alerts: {enabled, active, pending, sentToday, share}`; `share` gives each source alerts may ask:
  today's alert calls (`used`) against their cap (`cap`, 25% of `budget`), beside the source's own `budgetUsed`.

## API

- `GET /healthz` → `{ok, version, commit, catalogue, sources: {redfin: "ok" | "open" | "budget", realtor: …, rentcast: …, funda: …, homesnz: …}}`:
  one entry per source that was built (`open`: paused after a block; `budget`: its request budget is
  spent). `version` is the package's, `commit` the one `deploy.sh` deployed from (`unknown` otherwise),
  `catalogue` the first 12 hex of `filters.json`'s SHA-256. No auth, no upstream calls.
- `POST /v1/check` with the body `/v1/listings` takes → `{ok: true}`, or the error `/v1/listings`
  would give for that body (`bad_request`, `unknown_region`, `too_wide`, …). No session, no source
  asked, 60 a minute per address (`check_rate_per_min`). The live checks and `deploy.sh` send it the
  requests the live app builds (`app/scripts/listings-contract.ts`).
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
    50; `type` one of `any`, `flats`, `houses`; `more`, at most 40 filters from
    `hah_listings/filters.json` by id (`true` for a flag, `only`/`hide`/`either` for a kind of
    housing, a comma list of types, a number, `YYYY-MM-DD`, or text up to 100 characters), each
    valid for the channel. Anything else is `400 bad_request`.
  - Each home may carry `tags` (what its listing says, in the catalogue's words, and `ok:<id>` for
    each filter its source applied), `hoa`, `stories`, `garage`, `parking` and `availableFrom`.
  - `without`: for each filter, how many homes fail it alone (only counts above 0). `unchecked`:
    filters some homes couldn't be checked for, so were left out. `lookupsLeft`: the session's
    remaining upstream lookups.
  - A filter the first source takes goes upstream and is part of the cache key; one we can check
    on every home (`complete` in the catalogue) is applied to a fresh, uncapped cached answer
    without it, so it costs no request. See `docs/ARCHITECTURE.md`, "Home filters".
  - **Whole house** (`wholeHouse`, Redfin rentals typed house; `tags.py`): the listing's words decide
    when they say anything ("This apartment…", "condo", "apartment complex", "second-floor unit",
    "fourplex" → no; "cottage", "back house", "detached", "no shared walls" → yes, even with
    "Unit B"); otherwise a big building's unit number ("Unit 203", "Apt H201", "D-203") says no and
    anything else yes. "Unit B" alone doesn't: Andrew's own Austin back house had one. A duplex half
    counts as a house (Andrew, 2026-12-05). Redfin sends only the first ~300 characters of a
    description, so some listings say nothing either way.
  - **Possible bait** (`bait`, rentals; `bait.py`): a rental whose words are used at 5 or more
    different addresses, most of which (of those checked) aren't real addresses; or whose own
    address isn't real and whose rent is under 60% of the median for its bedrooms in its ZIP code
    (8 or more rentals, copied texts left out). "Real" means the number is on that street, near
    the listing, in the region's own published address files (`geocode/addr`, read from
    `data_url` and kept in memory); a street with fewer than 5 numbers there says nothing. A number that only falls inside a Census block's address range isn't counted as real: an invented number does too, and every US region has an address-point register (NG911, AddressNC, StratMap, NYS SAM, OpenAddresses). If the data host fails, checks pause for 5 minutes. The
    tag is added on each lookup (never cached with the cell) with the evidence in
    `extra.bait`: `copies`, `copiesNotFound` (a share), `notFound`, `rentShare`. Each lookup
    spends at most `bait_check_s` (6 s) checking new addresses; what's left is checked on a later
    one. The `seen` and `addresses` tables keep what each rental said and each address's answer
    for 30 days, so a copied text is counted across every lookup in the region. Measured on the
    cache on 2026-12-05: both Austin bait groups caught in full (396 "Looking for a one bedroom…"
    ads, 132 ShowMojo ads with one phone number), none of the other 1,832 Austin rentals, one of
    431 in Raleigh (an address AddressNC doesn't have, at half the area's rent), none in South
    Carolina.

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

## Sources

A region lists its sources in order (`REGIONS` in `config.py`; every US state is `redfin`, `realtor`,
`rentcast`; `nl` is `funda` alone, `nz` is `homesnz` alone, `au` is `viewau`, `fi` is `oikotie`, `se` is `homeq`, `fr` is `bienici`, `cz` is `sreality`,
`ie` is `daft` then `propertypal`, `nir` is `propertypal`, `dk` is `boligsiden` to buy and `boligportal` to rent, `de` is `immoscout`, `pt` is `casasapo`, `hk` is `centaline`, `ch` is `flatfox`, `ee` is `city24`, `mx` is `inmuebles24` then `casasyterrenos`, `at` is `willhaben`, `cl` is `goplaceit` then `portalinmobiliario`, `pl` is `otodom`, `it` is `subito`, `br` is `quintoandar` then `zapimoveis`).
A region may name a source for one channel only (`channels`): a lookup asks only the sources for
its channel. Each missing cell is asked of the first source that is not paused and has budget
left; if that one is blocked or fails, the next is tried. `app.py` builds only the sources whose
module exists and which are enabled.

| Source | How it is asked | What a home carries | Limits | Paused or disabled when |
|---|---|---|---|---|
| `redfin` | Redfin's own search endpoints, plain HTTP, the cell as a polygon | price, beds, baths, type, address, sqft, lot, year built, days on market, status, remarks; photo for about half the sale homes; rentals as price and beds ranges, no photo | 350 homes a request (`source_cap`); 400 requests a day (`budget_redfin`) | HTTP 403 or 429, or a page where JSON was expected: paused 1 h, then 6 h, then 24 h |
| `realtor` | Realtor.com's GraphQL search endpoint, called directly with `httpx` (not through HomeHarvest; see below), as a circle around the cell | the same fields, **with a photo and remarks for nearly every home, sale and rent**; rental buildings as price and beds ranges; listing link on realtor.com | **200 homes a request** (the source refuses more); 200 requests a day (`budget_realtor`) | The same as Redfin. No retries |
| `rentcast` | RentCast's official API with our key, as a circle around the cell | price, beds, baths, type, address, sqft, lot, year built, days on market, status; MLS name and number, office name. **No photo, no remarks, no listing link** (`url` is a web search for the address) | 500 homes a request; **50 requests a calendar month** (`budget_rentcast_month`, the free tier; UTC months) | **Not built without `RENTCAST_KEY`.** HTTP 429 pauses it like a block. 401 or 403 means our key was refused: logged as an error, treated as a failure, not as a block |
| `funda` (`nl` only) | funda.nl's website search with the cell drawn as `custom_area`, fetched with curl_cffi as Safari; up to 3 pages of 15 (`funda_max_pages`), paced `pace_s` apart | price, beds, type (house or apartment), address in Dutch order, floor area (`m2`, and `sqft` from it), plot, days listed, status, photo, energy label and rooms in `extra`. **Placed at the postcode's middle** (our `geocode/pc`), not the door | 45 homes a lookup; 300 lookups a day (`budget_funda`) | Its bot check page, HTTP 403 or 429: as Redfin. Our data host failing is a failure (retryable) |
| `homesnz` (`nz` only) | homes.co.nz's own JSON gateway (`POST /map/cards`), plain HTTP, the cell as an encoded polyline; one request of up to 350 homes, a second page for a busier cell (`homesnz_max_pages`), paced `pace_s` apart | price read from its words (**rents per week**, `pricePeriod: "week"`), beds, baths, floor area (`m2`, and `sqft` from it), address, its own coordinates, days listed, how it is sold (`status`: auction, tender, negotiation), photo, car spaces; house or flat only where the title says | 700 homes a lookup; 300 lookups a day (`budget_homesnz`) | HTTP 403 or 429, or an answer that isn't JSON: as Redfin. **No transports, no getting round a refusal** |
| `viewau` (`au` only) | view.com.au's own search page for the cell's box (`/for-rent/?topLeft=…&bottomRight=…`), plain HTTP; the homes are in the page's `__NEXT_DATA__`. **One request a lookup** | price read from the listing's words (**rents per week**, `pricePeriod: "week"`), beds, baths, type, address, its own coordinates, plot, days listed, auction day or under contract (`status`), photo, car spaces | **the search's first 200 homes** (the page holds no more and has no way to the rest); 300 lookups a day (`budget_viewau`) | HTTP 403 or 429, or a page without the data: as Redfin. **No transports, no getting round a refusal** |
| `oikotie` (`fi` only) | Oikotie's website search API with the three tokens its search page carries; **no box or polygon**: the postcodes near the cell (our `geocode/pc`, at most 8, nearest first), then up to 2 pages of 200 (`oikotie_max_pages`), paced `pace_s` apart | price (rents per month), beds (rooms less one), floor area (`m2`, and `sqft` from it), year built, type, address in Finnish order, its own coordinates, days listed, monthly charge when buying (`hoa`), photo; rooms, layout, floor and district in `extra` | 400 homes a lookup; 200 lookups a day (`budget_oikotie`) | HTTP 403 or 429, a page without its tokens, or an answer that isn't JSON: as Redfin. Our data host failing, or HTTP 401, is a failure (retryable). **No transports, no getting round a refusal** |
| `homeq` (`se` only; **rentals only**) | HomeQ's website search (`POST api.homeq.se/api/v3/search`), plain HTTP, the cell's box as `geo_bounds`; one request of up to 200 homes, a second page for a busier cell (`homeq_max_pages`). **A `buy` lookup asks nothing and finds nothing** | rent per month, beds (rooms less one), floor area, address, its own coordinates, the date it is free from, photo; student and senior flats tagged, youth housing and short leases said in `status` | 400 homes a lookup; 300 lookups a day (`budget_homeq`) | HTTP 403 or 429, or an answer that isn't JSON: as Redfin. **No transports, no getting round a refusal** |
| `bienici` (`fr` only) | Bien'ici's website search (`GET www.bienici.com/realEstateAds.json?filters=…`), plain HTTP, the cell as an encoded polyline (a polygon; its shape is honoured); one request of up to 300 homes (`bienici_page_size`), a second page for a busier cell (`bienici_max_pages`), paced `pace_s` apart | price (rents per month, charges included), beds, baths, type, floor area (`m2`, and `sqft` from it), plot, year built, days listed, the date it is free from, photo; quarter, postcode and town as the address (no street); a new development as a "from" range. **Most ads blur their position: a home is kept only when its point is exact or within 250 m** (`bienici_max_blur_m`; about 93% of ads), and says so in `extra.placedWithinM` | 600 ads a lookup; 300 lookups a day (`budget_bienici`) | HTTP 403 or 429, or an answer that isn't JSON: as Redfin. **No transports, no getting round a refusal** |
| `daft` (`ie`) | Daft's app gateway (`POST gateway.daft.ie/old/v1/listings`, the Android app's headers), the circle round the cell, nearest first; up to 2 pages of 50 (`daft_max_pages`), paced `pace_daft_s` apart; through the transports (`transports_daft`) | price in euro (rents per month or week; a Private Rental Sector block as a range of rents and bedrooms in `units`), beds, baths, type, floor area, days listed, photo; BER and how it is sold in `extra`. A new development is tagged `newHome` | 100 homes a lookup; **150 lookups a day** (`budget_daft`) | HTTP 403 or 429, or a page where JSON was expected, on every transport: as Redfin |
| `propertypal` (`nir`; `ie` after Daft) | PropertyPal's map API (`GET web.p.propertypal.app/v4/search-map/properties`, signed: `X-API-Signature`), the cell's box at zoom 18; **one request a lookup**; through the transports (`transports_propertypal`) | price in its own currency (rents per month or week), beds read from its short text, baths, type, address, its marker's point, days listed, photo; a development as a range of prices. **Homes stacked at a town's middle (a marker with homes from different postcode districts) are left out**; clusters left at zoom 18 make it `truncated` | what one answer holds; **150 lookups a day** (`budget_propertypal`) | as Daft; HTTP 401 (our signing key out of date) is a failure |
| `boligsiden` (`dk`; **for sale only**) | Boligsiden's website search API (`GET api.boligsiden.dk/search/cases`), the cell as a polygon; up to 2 pages of 100 (`boligsiden_max_pages`), paced `pace_boligsiden_s` apart; through the transports | price in kroner, beds (rooms less one), baths, type, floor area, plot, year built, days listed, address with floor and door, photo; kind, rooms, energy label and monthly owner's costs in `extra` | 200 homes a lookup; **150 lookups a day** (`budget_boligsiden`) | as Daft |
| `boligportal` (`dk`; **to rent only**) | BoligPortal's map API (`POST www.boligportal.dk/api/search/map`, the cell's box): every home's id and point, then their details (`POST /api/listings`) in up to 2 batches of 100 (`boligportal_batch`, `boligportal_max_batches`), paced `pace_boligportal_s` apart; through the transports | rent a month in kroner, beds (whole rooms less one), type, floor area, the date it is free, days listed, street when shown, photo; rooms (`roomShare`), student-only (`student`), parking and new builds tagged; extra costs, deposit, longest lease in `extra` | 200 homes a lookup (the newest); **100 lookups a day** (`budget_boligportal`) | as Daft |
| `immoscout` (`de`) | ImmoScout24's app API (`POST api.mobile.immobilienscout24.de/search/list`, the app's User-Agent, German texts asked for), the cell as a `shape` (an encoded polyline), newest first, flat swaps left out; up to 2 pages of 100 (`immoscout_max_pages`), paced `pace_immoscout_s` apart; through the transports (`transports_immoscout`) | price in euro (rents are cold rents a month), beds (whole rooms less one), type, floor area, address, its own point, days listed (to the day, where the source says it), photo; rooms, energy class, private seller, members-only (Suchen+) in `extra`. **Homes that show only their postcode are left out** (a quarter to two thirds of a page, 2026-12-08) | 200 homes a lookup (the newest); **150 lookups a day** (`budget_immoscout`) | as Daft |
| `flatfox` (`ch`) | Flatfox's public API, as its own search page uses it: the pins in the cell's box (`GET flatfox.ch/api/v1/pin/`, `offer_type` RENT or SALE, homes only: APARTMENT, HOUSE, SHARED; at most `flatfox_max_pins` 400, newest first), then the details of those inside the ring (`GET /api/v1/public-listing/?pk=…&expand=cover_image&limit=0`) in up to 2 batches of 50 (`flatfox_batch`, `flatfox_max_batches`), paced `pace_flatfox_s` apart; keyless; through the transports (`transports_flatfox`) | rent a month in francs (gross, with charges; net and charges in `extra`), beds (whole Swiss rooms less one: "3.5" is two), type, floor area, year built, the date it is free ("immediately" is today), days listed, address, the pin's point, cover photo; rooms in shared flats (`roomShare`), parking; floor, furnished, pets in `extra`. Mostly rentals: few homes for sale | 100 homes a lookup (the newest); **150 lookups a day** (`budget_flatfox`) | as Daft |
| `willhaben` (`at`) | willhaben's search pages (`GET www.willhaben.at/iad/immobilien/<kind>?sort=2&lat=…&lon=…&rows=100`: every advert in Austria, nearest first from the cell's middle; it has no box or polygon search), the search state read from `__NEXT_DATA__`; up to 2 pages of flats (`willhaben_rows`, `willhaben_max_pages`), stopping once a page reaches past the cell's farthest corner, then one page of houses unless flats alone were asked for, paced `pace_willhaben_s` apart; no price or size parameters (its `robots.txt` disallows them); through the transports (`transports_willhaben`) | price in euro (rents a month, as the list shows them), beds (rooms less one: the living room counts), type (terraced and semi-detached houses as townhouses), floor area, postcode and district, its point (`extra.placement`: a district's middle is "approximate"), days listed, photo; rooms in shared flats (`roomShare`); rooms, floor, balcony/terrace/garden, private seller in `extra`. **New-build projects, attics and adverts at willhaben's "somewhere in Vienna" point are left out**. In a busy cell the homes kept are the nearest its middle, not the newest | 300 homes a lookup; **150 lookups a day** (`budget_willhaben`). `robots.txt` forbids automated access in its preamble | as Daft |
| `goplaceit` (`cl`) | Goplaceit's map list (`GET api.goplaceit.com/api/v4/search/list`, nested `s[...]` query parameters as the website sends them), the cell's **box** (`s[in_viewport]` "south,west\|north,east"), houses and flats together; up to `goplaceit_page_size` (500) homes a request, a second page only after a full one (`goplaceit_max_pages`), paced `pace_goplaceit_s` apart; homes outside the ring dropped; keyless, answers plain requests; through the transports (`transports_goplaceit`) | price in pesos (Goplaceit gives dollars at its own fixed 947.8 pesos a dollar: turned back, to the thousand; rents a month), beds, baths, flat or house, floor area, its point, a 220-pixel photo (Goplaceit's S3 hosts only), the date listed in `extra.listed`. **No address or title**; the link is `goplaceit.com/propiedad/<id>` | 1,000 homes a lookup; **150 lookups a day** (`budget_goplaceit`) | as Daft |
| `portalinmobiliario` (`cl`, after Goplaceit) | Portal Inmobiliario's map view of the cell's **box** (`GET www.portalinmobiliario.com/<arriendo|venta>/<departamento|casa>/_DisplayType_M_item*location_lat:S*N,lon:W*E`), the search state read from the page's `_n.ctx.r=` script; one page of 100 flats, then one of houses unless one kind was asked for (`portalinmobiliario_max_pages`), paced `pace_portalinmobiliario_s` apart; **only through a Chilean residential IP** (`transports_portalinmobiliario` = `proxyempire`); a page without the state (Mercado Libre's captcha wall, its proof-of-work check) is a refusal | price in pesos (rents a month; a price in UF or dollars turned into pesos at the page's own rates, and kept as written in `extra.price`), beds, baths, flat or house, floor area (útiles), plot for houses, its point, the title (`remarks`), photo (http2.mlstatic.com). A new building's page gives ranges: `units` (from price, bedrooms) and `extra.m2Range` | 200 homes a lookup; **40 lookups a day** (`budget_portalinmobiliario`); a page is ~1.4 MB through the proxy | as Daft |
| `otodom` (`pl`) | Otodom's own GraphQL search, as its website's map and list use it (`POST www.otodom.pl/api/query`, `unifiedSearchAds`, the query written out so each advert's `location.coordinates` comes back), the cell as a GeoJSON polygon (`filterLocations.byGeometry`), flats or houses, newest first, price filters sent; 72 homes a page (the most it returns), up to 2 pages of flats (`otodom_max_pages`), then one page of houses unless flats alone were asked for, paced `pace_otodom_s` apart; homes outside the ring dropped; through the transports (`transports_otodom`) | rent a month in złoty (the building's charges on top in `extra.charges`), price, beds (rooms less one: the living room counts), flat, house or townhouse (semi-detached, terraced), floor area, year built, the date it is free, days listed, street and neighbourhood, its point (`extra.placement`: approximate within 100 or 500 m where Otodom says so), photo; parking, air conditioning, dishwasher (rent), basement and new builds (buy) tagged; rooms, floor, building, furnished, private seller in `extra`; charges a month for sale as `hoa` | 216 homes a lookup (the newest); **150 lookups a day** (`budget_otodom`). `robots.txt` disallows `/api/query` | as Daft |
| `subito` (`it`) | Subito's search pages by point and radius (`GET www.subito.it/annunci-locali/<affitto|vendita>/<appartamenti|ville-singole-e-a-schiera>/?rad=<m>&lat=…&lon=…`: every advert whose place is within the circle round the cell's middle that reaches its corners, newest first; it has no box or polygon search), the search state read from `__NEXT_DATA__`; the first page of 30 flats, then of houses unless flats alone were asked for, paced `pace_subito_s` apart; no paging (its `robots.txt` disallows `o=`) and no filter parameters; its JSON API (`hades.subito.it`, 100 a request) is not used: its `robots.txt` disallows everything; through the transports (`transports_subito`) | price in euro (rents a month), beds ("locali" less one: the living room counts), baths, type (a "schiera" house as a townhouse), floor area, the pin's address or the comune, its point (`extra.placement`: a pin at a wide zoom is "approximate"), days since put up, photo; parking, garage, air conditioning and new builds tagged; rooms, floor, furnished, garden, balcony, lift, short let, private seller in `extra`. **Adverts without a pin (about a third, mostly private landlords) are left out**. In a busy cell the homes kept are the newest in the circle | 60 homes a lookup; **150 lookups a day** (`budget_subito`). `robots.txt` forbids automated access in its preamble | as Daft |
| `inmuebles24` (`mx`) | Inmuebles24's website search (`POST www.inmuebles24.com/rplis-api/postings`, JSON), the cell drawn as a polygon (`coordenates`: "lat lon" points joined by commas; at most 100, a longer ring widened a little and simplified), flats, houses and houses in gated communities, newest first (`sort=more_recent`), price and bedroom filters sent; 30 homes a page, up to 2 pages (`inmuebles24_max_pages`), paced `pace_inmuebles24_s` apart; **only through a Mexican residential IP** (`transports_inmuebles24` = `proxyempire`: Cloudflare challenges every other route, 403) | price in pesos (rents a month; a price in dollars is left out and kept in `extra.price`), beds (recámaras), baths (half baths count a half), type, floor area, plot for houses, maintenance a month (`hoa`), parking, street and place, the advertiser's point (`extra.placement`), photo; building age in `extra`. A new building's page (`DEVELOPMENT`) gives where its units start (`units.minPrice`). **No days listed** | 60 homes a lookup (the newest); **100 lookups a day** (`budget_inmuebles24`); a page is ~280 kB through the proxy | as Daft |
| `casasyterrenos` (`mx`, after Inmuebles24) | Casas y Terrenos' map search (`POST www.casasyterrenos.com/api/search`, JSON), the cell's **box** (`searchBox` [north, east, south, west], its middle and height in metres, `isSearchArea`), flats and houses, the nearest the middle first, price filter sent; 240 homes a page, up to 2 pages (`casasyterrenos_page_size`, `casasyterrenos_max_pages`), paced `pace_casasyterrenos_s` apart; homes outside the ring dropped; through the transports (`transports_casasyterrenos`) | price in pesos (rents a month; dollars kept in `extra.price`), beds, baths, type, floor area, plot for houses, parking, colonia and municipality, its point, photo (Casas y Terrenos' own hosts only). Strongest in Jalisco; thin in Monterrey. **No days listed** | 480 homes a lookup; **150 lookups a day** (`budget_casasyterrenos`) | as Daft |
| `quintoandar` (`br`) | QuintoAndar's map search (`POST apigw.prod.quintoandar.com.br/house-listing-search/v2/search/list`, JSON), the cell's **box** (`filters.location.viewport`, its middle, `countryCode` BR), `businessContext` RENT or SALE, every kind of home (flats or houses alone when asked), newest first; 100 homes a page, up to 2 pages (`quintoandar_page_size`, `quintoandar_max_pages`), paced `pace_quintoandar_s` apart; keyless; homes outside the ring dropped; through the transports (`transports_quintoandar`) | price in reais (rents are the rent a month, "aluguel"; the month's total with condominium fee, IPTU and insurance in `extra.totalCost`, condominium fee plus IPTU in `extra.fees`), beds, baths, type, floor area, parking, street and neighbourhood, its point, cover photo (www.quintoandar.com.br/img/med/); new buildings (`newHome`), furnished in `extra`. Strongest for rentals in the big cities; thin elsewhere. **No days listed**. Price and bedroom filters are applied by the service, not sent | 200 homes a lookup (the newest); **150 lookups a day** (`budget_quintoandar`) | as Daft |
| `zapimoveis` (`br`, after QuintoAndar) | Grupo OLX's glue API behind ZAP Imóveis and VivaReal (`GET glue-api.zapimoveis.com.br/v2/listings`, `x-domain: .zapimoveis.com.br`), the cell's **box** (`viewport=east,north|west,south`), flats and houses (`usageTypes`, `unitTypes`, `unitSubTypes`, `unitTypesV3` together, as the website sends them: one alone is ignored and offices come back); 24 homes a page (its limit), up to 2 pages (`zapimoveis_max_pages`), paced `pace_zapimoveis_s` apart; **no photos asked for** (they were 90% of an answer); **only through a Brazilian residential IP** (`transports_zapimoveis` = `proxyempire`: Cloudflare refuses the Mac, 403) | price in reais (rents a month; the total with condominium fee and IPTU in `extra.totalCost`), beds, baths, type, floor area, parking, condominium fee (`hoa`, for sale; `extra.condoFee` to rent), yearly IPTU, street, number and neighbourhood, its point (**homes with only an approximate point are left out**), the date listed (`extra.listed`). Broad: every city | 48 homes a lookup; **100 lookups a day** (`budget_zapimoveis`); a page is ~25-30 kB through the proxy | as Daft |
| `city24` (`ee`) | City24's own search API, as its map search uses it (`GET api.city24.ee/et_EE/search/realties?address[cc]=1&tsType=rent|sale&unitType[]=Apartment&unitType[]=House&order[datePublished]=desc&boundingBox[nw]=lat,lon&boundingBox[se]=lat,lon`), the cell's box, cut to the ring; **one request a lookup** of `city24_page_size` (100) homes, newest first. Behind Cloudflare's managed challenge: refused direct and through an Estonian IP; **through Firecrawl** (`transports_city24`: direct, then firecrawl; one credit a lookup) | price in euro (rents a month), beds (the advertiser's bedrooms, else rooms less one), flat or house, floor area, plot, year built, days listed, street and number where shown, its own point, photo; rooms, floor, furnished, from the owner in `extra` | 100 homes a lookup (the newest); **60 lookups a day** (`budget_city24`) | as Daft |
| `casasapo` (`pt`) | Casa Sapo's drawn-area map (`POST casa.sapo.pt/pt-pt/realestate/getdrawareainfo`, a form): `SAVESHAPE` with the cell as WKT gives every advert's id and point; then the newest flats, houses and estates' pop-ups (`GETRE`) in up to 2 batches of 100 (`casasapo_batch`, `casasapo_max_batches`), paced `pace_casasapo_s` apart; through the transports (`transports_casasapo`) | price in euro (rents a month), beds (the typology: T2 is two bedrooms; the "+1" of T2+1 in `extra`), type (semi-detached and terraced houses as townhouses), floor area, street and parish, its point (`extra.placement`: the advertiser's own or approximate), photo. Rooms to rent, offices, shops, land and garages are left out. **No days listed, baths or town** | 200 homes a lookup (the highest ids); **150 lookups a day** (`budget_casasapo`). It answered 429 to a ninth request in about 90 s (2026-12-09) | as Daft |
| `centaline` (`hk`) | Centaline's map search (`POST hk.centanet.com/mapproject/api/Post/Search`, the header `lang: en`), the cell's **box** (the search keeps to the box of the points it is sent, not a polygon), clipped to the ring here; up to 2 pages of 100 (`centaline_max_pages`), paced `pace_centaline_s` apart; through the transports (`transports_centaline`) | price in Hong Kong dollars (rents a month), bedrooms, house or flat, saleable area in square feet (no m²), building, estate and street, its building's point, photo; gross area, building age and the date listed in `extra`. One agency's stock, not the whole market | 200 homes a lookup; **150 lookups a day** (`budget_centaline`) | as Daft |
| `sreality` (`cz` only) | Sreality's website search API (`GET www.sreality.cz/api/v1/estates/search`), plain HTTP, the cell's box as `lat_min`…`lon_max`; one request of up to 300 homes (`sreality_page_size`), a second page for a busier cell (`sreality_max_pages`), paced `pace_s` apart | price in koruna (rents per month), beds (a flat's rooms less one, from its layout: "2+kk"), type, floor area and plot read from the advert's name, address in Czech order, its own coordinates, photo; layout, quarter and district in `extra`. A home placed only at the middle of a quarter or ward is left out (about 1 in 70) | 600 homes a lookup; 300 lookups a day (`budget_sreality`) | HTTP 403 or 429, or an answer that isn't JSON: as Redfin. **No transports, no getting round a refusal** |

Realtor.com and RentCast take a centre and a radius, not a polygon. The radius is the distance
from the cell's centre to its corners (2.3 miles for a 0.05° cell in South Carolina), so the
circle covers about 1.7 times the cell's area. The adapters return everything the source sent;
the service trims to the polygon. `truncated` in the response means a source said it had more
homes for some cell than one request returns.

## Realtor.com: what was probed (2026-11-30, from hf1)

**It works, and `realtor` is enabled for `us-sc`, after `redfin`.** Four requests to
`https://www.realtor.com/frontdoor/graphql` (the limit set for this probe), at least 12 seconds
apart, all HTTP 200, no block or challenge. The area was the same Charleston cell as for Redfin
(centre -79.925, 32.775, radius 2.3 miles).

| # | Request | Result |
|---|---|---|
| 1 | Sale, no filters, `limit: 200` | 200 homes of a `total` of 265. 192 inside the cell. Every home has a position, a link, a price and a photo |
| 2 | Rent, no filters, `limit: 200` | 200 homes of a `total` of 465. 199 inside the cell. 198 with a photo; 16 are buildings given as ranges of price, beds and baths |
| 3 | Sale, no filters, `limit: 350` | HTTP 200 with a GraphQL error: `"limit" must be less than or equal to 200`. **200 is the most one request returns** |
| 4 | Rent with price 1,500 to 2,500 and 2 to 3 beds | The same error: the probe script still asked for 350. **A mistake in the probe; this request told us nothing new** |

What that leaves open:

- **The upstream price and beds filters are not confirmed by a probe.** The adapter sends
  `list_price: { min, max }` and `beds: { min, max }`, the form HomeHarvest sends. The service
  applies the filters again in code, so a filter the source ignored cannot show wrong homes; it
  would only make `truncated` more likely. One filtered request would settle it:
  `python -m hah_listings.cli probe realtor --channel rent --min-price 1500 --max-price 2500 --min-beds 2 --max-beds 3`.
- **A busy cell is truncated.** Downtown Charleston has 265 homes for sale and 465 to rent in
  the circle, and one request returns 200, in the source's own order. The adapter makes one
  request per cell and sets the cap flag when `total` is larger than what came back. Filters
  bring the count down. Fetching a second page (`offset: 200`) is not done.
- The search schema also has a `boundary` (GeoJSON) argument, which might take the cell itself
  instead of a circle. Not probed.

What the recordings showed:

- `description.baths` counts a half bath as one (4 full and 1 half is `5`). The adapter builds
  4.5 from `baths_full` and `baths_half`, which is what Redfin reports.
- Rentals often have no `list_date` (135 of 200), so no `daysOnMarket` for those.
- `location.neighborhoods` was null for every home.
- `primary_photo.href` is a small image on `ap.rdcpix.com` (file name ending `s.jpg`). The
  adapter passes that URL on unchanged. No image was requested.
- A contingent sale has `flags.is_contingent`; the adapter reports status `Contingent`
  (35 of 200), `Pending` for `is_pending`, otherwise `Active`.

### Why not the HomeHarvest library

HomeHarvest 2.1.0 (MIT, released 2026-11-24) was read and measured in a throwaway container on
hf1, without it making any request:

- Its `scrape_property(location, listing_type, radius, …)` takes a place name, ZIP or street
  address, **not coordinates**. `radius` applies only to an address, and every search first
  makes a second request to look the location up. `listing_type` is `for_sale`, `for_rent`,
  `sold`, `pending`; `return_type` is `pandas`, `pydantic` or `raw`; `limit` goes to 10,000 in
  pages of 200 fetched four at a time.
- It retries a 429 five times and a 5xx likewise. Our rule is to stop at the first refusal.
- It depends on pandas, numpy and its own HTTP client: **177 MB of installed packages** (pandas 75 MB, numpy
  66 MB), and importing pandas takes a fresh Python process from 40 MB to 83 MB of memory. The
  container has 256 MB.

Underneath, it posts one GraphQL query. The adapter posts the same kind of query itself with
the `httpx` client the service already has: **no new dependency, no change to the image**, one
request per cell, no retries. Its query asks for no agent, broker or office fields. It sends a
browser `User-Agent`, `Origin`, `Referer` and the site's `rdc-client-name` and
`rdc-client-version` headers, and not the `x-is-bot: false` or `sec-ch-ua` headers HomeHarvest
adds.

### Fixtures

`tests/fixtures/realtor_sale.json` and `realtor_rent.json` are requests 1 and 2, cut to five
homes each, remarks cut to about 200 characters, `count` and `total` set to 5. They hold no
agent, broker, office, phone or email data, because the query never asked for any.
`realtor_error.json` is request 3's answer as received.

## RentCast

Built from the public documentation (developers.rentcast.io). **No request has been made to
RentCast: there is no key yet.** The fixtures `rentcast_sale.json` and `rentcast_rent.json` are
hand-written in the documented shape, with made-up addresses and contacts.

- `GET https://api.rentcast.io/v1/listings/sale` or `/v1/listings/rental/long-term` with
  `latitude`, `longitude`, `radius` (miles), `status=Active`, `limit=500`, `offset=0`, and the
  key in the `X-Api-Key` header. Filters go upstream as ranges: `price=1500:2500`,
  `bedrooms=2:*`.
- The API answers HTTP 404 when nothing matches; that is an empty cell, not an error.
- The key is never logged and never part of an error message. `listingAgent` (name, phone,
  email, website) and the office's and builder's phone, email and website are dropped. The
  office name, builder name, MLS name and MLS number go in `extra`.
- With a key set, check it with one request per channel (two of the month's 50):
  `RENTCAST_KEY=… python -m hah_listings.cli probe rentcast`.

## Funda (the Netherlands)

`adapters/funda.py`; the source's entry in `docs/DATA-SOURCES.md` has what was probed and the terms.

- `GET https://www.funda.nl/zoeken/huur/` or `/zoeken/koop/` with `custom_area` (Google encoded
  polyline, precision 5, **longitude first**), `availability=available,negotiations`,
  `object_type=house,apartment` (else parking spaces come too), `price`, `bedrooms` and
  `floor_area` as `min-max` with either end open, and `page=N` from 2 on. A ring longer than
  1,400 encoded characters is simplified (a cell is 5 points, so only a caller's own ring would be).
- The page's `__NUXT_DATA__` script is a Nuxt devalue array; `devalue()` is our own decoder (after
  pyfunda, MIT). `pinia.search` has `listings`, `totalListingsCount` and `criteria`, which is what
  Funda read from the URL: the probe prints it, so a parameter that didn't take shows.
- Pages stop at a short page, at `totalListingsCount`, at a page with nothing new, or at
  `funda_max_pages`; the budget counts lookups, so 300 lookups can be up to 900 page requests a
  day. A block on page 2 is a block (page 1 is dropped).
- No coordinates in the results: `Postcodes` reads `regions.json` (hourly) and
  `<nl path>/geocode/pc/<4 digits>.json` from `data_url` (the last 1,000 shards kept), and a home
  goes at its postcode's point, kept only inside the cell. A postcode we don't have drops it.
- Filters (`filters.json`, `sources` has `funda`): `objectType` (house, apartment), `minM2`,
  `maxM2` go upstream and are checked here too; `newHome` and `maxDays` are checked here only.
  Each is complete, so a fresh unfiltered cell answers them with no request.
- Fixtures: `funda_rent.html` is the real Woerden rentals page (7 results, 2026-12-06) with one
  agent's personal name replaced; `funda_challenge.html` is hand-written.

```bash
python -m hah_listings.cli probe funda --channel buy --pages 2 --bbox=5.10,52.05,5.15,52.10 \
  --min-price 300000 --max-price 600000 --min-beds 2 --more minM2=60 --save /tmp/probe
```

It defaults to `--region nl` and a Woerden cell. Run it from hf2, where Safari impersonation was
tested, with `HAH_LISTINGS_PACE_S=25` to space pages. `--transport proxyempire` (or `firecrawl`,
or several, in order) fetches through those only; it prints which one answered.

## homes.co.nz (New Zealand)

`nz`'s only source, from listings 0.8.0 (2026-12-08): the JSON gateway behind homes.co.nz's own map
(the site is Trade Me's). `adapters/homesnz.py`; the source's entry in `docs/DATA-SOURCES.md` has the terms.

- `POST https://gateway.homes.co.nz/map/cards` with JSON `{"polylines": ["<the ring>"], "limit": 350,
  "page": 1, "for_sale": …, "for_rent": …, "display_rentals": …, "just_sold": false, "off_market": false}`.
  The ring is a Google encoded polyline, precision 5, **latitude first** (Funda's is longitude
  first). Rent sets `for_rent` and `display_rentals`, buy sets `for_sale`. No key, no cookie, a
  plain `User-Agent`.
- The answer is `{"map_items": null, "cards": [...], "clusters": null, "hits": n, "error": ""}`,
  newest first; `cards` is `null` when there are none. A card has `id` (the listing's), `state`
  (0 for sale, 3 to rent: any other is dropped), `point {lat, long}` (the home's own position),
  `url` (its page is `https://homes.co.nz/address` + that path), `display_price`, `date`,
  `tm_ids` (Trade Me's listing numbers), `branches` (the agency) and `property_details`:
  `display_address`, `num_bedrooms`, `num_bathrooms`, `num_car_spaces`, `garage_parking`,
  `floor_area` and `land_area` (m², from the council's record of the property, so now and then a
  whole building's), `ownership_type`, `unit_identifier`, `decade_built`, `headline`,
  `cover_image_url` (+ `_source`: `listing` for a photo, `map` for a drawn one, which is left out).
- **Prices are words.** `price` is always `null` and `display_price_short` always "TBC".
  `display_price` is "$720 per week" for every rental seen (207), and for sales "Asking price
  $590,000", "Enquiries over $999,000", "Price by negotiation", "Auction on 9 Dec, 12:30 pm",
  "Deadline sale by 8 Dec", "For sale by tender, 14 Dec" or empty. The adapter reads the dollar
  amount; a sale without one has no price and says how it is sold in `status`. **Rents stay per
  week** (`pricePeriod: "week"`, the first source that isn't monthly): the app says "pw" and
  labels the price filter "per week", and the price filters go upstream in the same units.
- **Pages.** `limit` is the page size and `page` (from 1) the next: 50 then 32 of 82 came with no
  home twice. `limit: 350` (`source_cap`) took: 172 of 172 in one answer of 1.2 MB (the largest
  seen, so a full page of 350 is untested). A lookup asks for a second page when `hits` says there
  are more, and no third (`homesnz_max_pages` 2); beyond 700 homes a cell is `truncated`.
- **Filters the gateway takes** (names from the site's script, each confirmed by a request):
  `rent_min`, `rent_max`, `rent_bedrooms`, `rent_bedrooms_max`, `rent_bathrooms` for rentals;
  `sale_min`, `sale_max`, `num_bedrooms`, `num_bedrooms_max` (`num_bathrooms`, unprobed) for
  sales. The adapter sends price and bedrooms; the service checks them again on what comes back.
  A sale with no stated price passes the gateway's price filter (it seems to use a figure it
  doesn't send) and ours (an unknown price is never hidden).
- Filters (`filters.json`, `sources` has `homesnz`): `minBaths`, `minM2`, `maxM2`, and `maxDays`
  when buying, all checked by us on every home, so none costs a request. No type filter: the
  gateway names no property type. `type` is `flat` for a unit title with a unit number, `house`
  for freehold with neither a unit number nor a "2/11" address, otherwise unknown.
- Photos are on `s3-ap-southeast-2.amazonaws.com/homes-listing-images/` (in the app's
  Content-Security-Policy by that path); any other host is dropped. No image was requested.
- What was probed (2026-12-08, from the Mac, 8 requests about 2 s apart, all HTTP 200): Ponsonby
  rent (35), sale page 1 (50 of 82) and page 2 (32); central Wellington sale (116) and rent (172)
  with `limit: 350`; Ponsonby rent with `rent_max` 700 and bedrooms 2 to 2 (4, the same four our
  own reading picks); Ponsonby sale 1 to 2 million with 3+ bedrooms (13, four of them unpriced);
  Ponsonby rent with `rent_bathrooms` 2 (9, as counted). Every home was inside its box.
- Fixtures: `homesnz_*.json` are six of those answers, cut to the fields the adapter reads, one
  photo each, the agency's name kept and every agent, phone number and email removed.

```bash
python -m hah_listings.cli probe homesnz --channel rent --max-price 700 --min-beds 2 --save /tmp/homesnz
```

One request per channel, the first page of one Wellington cell (`--bbox` for another).

## view.com.au (Australia)

`au`'s only source, from listings 0.9.0 (2026-12-08): view.com.au's own map search page (the site
was realestateview). `adapters/viewau.py`; the source's entry in `docs/DATA-SOURCES.md` has the
terms. realestate.com.au and Domain, where most Australian homes are listed, refuse scripted
requests and are not used.

- `GET https://view.com.au/for-rent/?topLeft=<north>,<west>&bottomRight=<south>,<east>` (and
  `/for-sale/`): a box, not a polygon, so the ring's box is asked for and homes outside the ring
  are dropped. No key, no cookie; a desktop Chrome `User-Agent`, as the US sources send.
- The answer is the website's page (0.75 to 0.85 MB). `<script id="__NEXT_DATA__">` →
  `props.pageProps.data`: `filterTotal` (how many the search found), `pins` (**the search's first
  200**, each a whole listing) and `listings` (the 25 of the page shown: the same homes, plus
  `availableAt`, `images` and the agents, which the adapter never reads). `props.pageProps.urlData`
  repeats what the site read from the URL, which is how each parameter below was confirmed.
- **No pages.** `page=2` moves the 25 `listings` on; the 200 pins are the same 200. `size=100` is
  read back in `urlData` and changes nothing. So one request a lookup, and a cell with more than
  200 homes is `truncated` (the Sydney cell probed: 515 to rent, 358 for sale).
- A pin has `id`, `saleMethod` (`Lease`; `Sale` or `Auction`), `status` (`On Market`, `Under
  Contract`), `location {lat, lon}`, `unitNumber`, `streetNumber`, `streetName`, `suburbName`,
  `state`, `postcode`, `isStreetHidden`, `priceText`, `priceFrom`, `isPriceHidden`, `bedrooms`,
  `bathrooms`, `carparks`, `primaryPropertyType` (House, Apartment & Unit, Studio, Townhouse, Villa,
  Land, Rural), `landSizeInSqm`, `heroImageUrl`, `imageUrlSlug`, `listingDetailLink`, `createdAt`,
  `auctionAt` (local time), `gnafId` (the address's id in the national address file), `agency`.
- **Prices are words first.** `priceText` is what the site shows: "$700 per week", "$650 pw",
  "$690", "Deposit Taken"; for sales "For Sale | $1,450,000", "Price guide $760,000 - $790,000"
  (the lower end is taken), "Auction", "Contact Agent". `priceFrom` is the figure the site
  searches by; it is missing when `isPriceHidden` (118 of 200 rentals, most of which still say
  their rent in words) and sometimes below the words' figure (900,000 beside "$925,000"). The
  adapter reads the words, then `priceFrom`. **Rents stay per week** (`pricePeriod: "week"`).
- **Filters the site takes** (each confirmed in `urlData` and in the homes returned):
  `priceFrom`, `priceTo` (weekly for rentals; a hidden price is still filtered by), bedrooms as a
  folder in the path, `/for-rent/2-bedrooms/` (that many or more), and `exactBeds=1` for exactly
  that many. `bedrooms=2` as a query parameter is ignored. The adapter sends these four; the
  service checks them again on what comes back.
- Filters (`filters.json`, `sources` has `viewau`): `objectType` (house or apartment; a townhouse
  or villa counts as a house, land and rural as neither), `minBaths`, and `maxDays` when buying,
  all checked by us on every home, so none costs a request. There is no floor area.
- `status` comes from fields, never from free text: "Auction on 12 Dec", "Under contract",
  "Deposit taken". A listing that hides its street is given its suburb as its address.
- Photos: `https://view.com.au/viewstatic/images/listing/<imageUrlSlug>/500-w/<file>`, as the
  page's own `<img>` tags are written (in the app's Content-Security-Policy by that folder). No
  image was requested.
- What was probed (2026-12-08, from the Mac, 6 requests 3 to 5 s apart, all HTTP 200), one cell
  of Sydney's inner west (151.15 to 151.20, -33.90 to -33.85): rent (515 found, 200 pins), sale
  (358, 200), rent `page=2` (the same 200 pins), rent `priceTo=700&bedrooms=2&exactBeds=1` (127:
  the price took, the bedrooms did not), sale `/3-bedrooms/` with `priceFrom`, `priceTo` and
  `size=100` (80, all 3 or more bedrooms, 1 to 3 million), rent `/2-bedrooms/` with `priceTo=700`
  and `exactBeds=1` (14, all two bedrooms: the same 14 as the two-bedroom homes of the 127).
- Fixtures: `viewau_*.html` are three of those pages, cut to a bare page around the
  `__NEXT_DATA__` fields the adapter reads, the agency's name kept and every agent, phone number
  and email removed (also from price words such as "Contact agent - <name> <number>").

```bash
python -m hah_listings.cli probe viewau --channel rent --max-price 700 --min-beds 2 --save /tmp/viewau
```

## Oikotie (Finland)

`fi`'s only source, from listings 0.9.0 (2026-12-08): the search behind asunnot.oikotie.fi, the
largest Finnish listings site. `adapters/oikotie.py`; terms in `docs/DATA-SOURCES.md`.

- The search page (`/vuokra-asunnot`, `/myytavat-asunnot`; 180 kB) carries
  `<meta name="api-token">`, `<meta name="loaded">` and `<meta name="cuid">`. They go as the
  headers `OTA-token`, `OTA-loaded`, `OTA-cuid` on every API call. No cookie is sent (the page
  sets several, one of them a bot-check vendor's; the API answered without them). How long the
  tokens last was not found: the adapter keeps them 10 minutes (`oikotie_token_ttl_s`), and an
  HTTP 401 drops them and fails that lookup, so the next reads the page afresh.
- `GET /api/3.0/location?query=00100` → a list of `{"card": {"name", "cardId", "cardType",
  "coordinates"}, "parent": {…}}`: the postcode itself (`cardType` 5) and, for a shorter query, up
  to six that start with it. 00100 is 14694, 00250 is 14705: the ids follow no rule, so each
  postcode costs one request the first time (kept in memory while the process lives).
- `GET /api/search?cardType=101&limit=200&offset=0&sortBy=published_sort_desc&locations=[[14694,5,"00100"],[14705,5,"00250"]]`
  (`cardType` 100 for sale, 101 to rent) → `{"found": n, "start": offset, "cards": [...]}`. Several
  postcodes go in one request. `limit=200` took (2 MB, 4 s); `offset=200` gave the other 74 of
  274, none twice. A card has `cardId`, `cardType`, `cardSubType` (the building: 1 a block of
  flats, 2 a row house, 4 a detached house; others left unsaid), `url`, `data` (`price` as words,
  "1 800 € / kk" or "348 000 €"; `rooms`, `roomConfiguration` "2h+k"; `sizeMin`, `sizeMax`,
  `buildYear`, `sizeLot`, `floor`, `buildingFloorCount`, `maintenanceFee`, `securityDeposit`,
  `newDevelopment`, `description`), `location` (`address`, `district`, `city`, `zipCode`,
  **`latitude`, `longitude`**), `meta.published`, `medias[]` (ten sizes of each photo), `company`.
- **No box or polygon.** A lookup searches the postcodes near its cell: those whose point (our
  own `geocode/pc/<two digits>.json`, a point inside each of Finland's 3,018 postcode areas) is
  within 1 km of the cell's box (`oikotie_reach_km`), nearest the middle first, **at most 8**
  (`oikotie_max_postcodes`). Homes are then kept by their own coordinates. A large postcode area
  whose point is further off is missed; when the cap leaves out a postcode whose point is inside
  the ring, the answer is `truncated`. All hundred shards are read once and kept a day. Until
  `fi` is published (or when the data host is down) every lookup fails softly: nothing is cached
  as empty and Oikotie is asked nothing.
- A cold lookup is the page, up to 8 postcode ids (0.5 s apart, `oikotie_pause_s`) and one or
  two searches (`pace_s` apart); a warm one is one or two searches.
- **Rooms, not bedrooms.** "2h" is two rooms and a kitchen. `beds` is `rooms` less one (a
  one-room flat is a studio; 112 of 200 Helsinki rentals), and `minBeds`/`maxBeds` go upstream as
  `roomCount[]` (one more each; 7 means 7 or more). `rooms` and the layout are kept in `extra`.
- **Filters Oikotie takes** (confirmed: `price[max]=1200&roomCount[]=2` returned 31 homes, all
  two rooms at up to 1,200 €, and our own reading of the unfiltered answer picks 29 of them, the
  other two lying beyond its first 200): `price[min]`, `price[max]`, `roomCount[]`. The page's
  form also has `size`, `constructionYear`, `buildingType`, `newDevelopment` (not probed).
- Filters (`filters.json`, `sources` has `oikotie`): `objectType`, `minM2`, `maxM2`, and when
  buying `minYear`, `maxYear`, `newHome`, `maxDays`, all checked by us on every home.
- Some cards are placed far from their postcode (6 of the 474 recorded for Helsinki carry
  coordinates in eastern Finland, five of them the same point): the ring check drops them. A parking space or a yard sold for a few hundred
  euros gets no price (under 10,000 € is not a home's).
- Photos are on `cdn.asunnot.oikotie.fi` (in the app's Content-Security-Policy); the 708 x 444
  JPEG is used. No image was requested.
- `robots.txt` disallows `/api*`. Recorded; the on-demand decision stands (see DATA-SOURCES).
- What was probed (2026-12-08, from the Mac, 7 requests 3 to 4 s apart, all HTTP 200): the rent
  page; `location?query=00100` and `?query=0010`; rent and sale for 00100 + 00250 with
  `limit=200` (298 and 274 found); sale `offset=200` (74); rent with `price[max]=1200` and
  `roomCount[]=2` (31).
- Fixtures: `oikotie_*.json` are those answers cut to the fields the adapter reads, one photo
  each, the office's name kept and nothing of the agents. `oikotie_page.html` is made up: the
  three meta tags with invented values.

```bash
python -m hah_listings.cli probe oikotie --channel rent --max-price 1200 --save /tmp/oikotie
```

It needs `fi` on the data host: the page, the cell's postcode ids, then one search per channel.

## HomeQ (Sweden, rentals only)

`se`'s only source, from listings 0.9.0 (2026-12-08): the search behind homeq.se, where landlords
list first-hand rental flats. `adapters/homeq.py`; terms in `docs/DATA-SOURCES.md`. **Nothing is
for sale on HomeQ**: the region's manifest offers `rent` alone, and a `buy` lookup that reaches
the service anyway asks HomeQ nothing and returns no homes (it is still counted as a lookup).
Hemnet and Booli, where homes for sale are, refuse scripted requests and are not used.

- `POST https://api.homeq.se/api/v3/search` with JSON `{"sorting": "publish_date.desc",
  "geo_bounds": {"min_lat", "min_lng", "max_lat", "max_lng"}, "zoom": 11, "page": 1, "amount": 200}`.
  No key, no cookie. A box, not a polygon (the site's own `shapes` were not probed).
- The answer is `{"results": [...], "total_hits": n, "total_listings": m}`, newest first. A
  result has `id`, `type` (`individual`, or `project`: a new building, with `active_ads` and no
  rent), `uri` (`/lagenhet/<id>-2rum-göteborg-…`, percent-encoded into the link), `title` (the
  street address), `city`, `municipality`, `county`, `location {lat, lon}`, `rent` (kronor a
  month), `rooms` (1.5 and 2.5 occur), `area` (m²), `date_access`, `audience` (`everyone`,
  `student`, `senior`, `youth`), `is_short_lease`, `images[]` on `media.homeq.se`.
- **Pages.** `amount` is the page size and `page` (from 1) the next: 200 then 89 of 289 came
  with none twice. A lookup asks for a second page when `total_hits` says there are more, and no
  third (`homeq_max_pages` 2); beyond 400 homes a cell is `truncated`. HomeQ is small: 289 homes
  in all of Göteborg, 12 in central Stockholm.
- **Rooms, not bedrooms**, as in Finland: `beds` is the whole rooms less one (1 and 1.5 rooms
  are studios), and `minBeds`/`maxBeds` go upstream as `min_room`/`max_room`, one more each.
- **Filters HomeQ takes** (confirmed: `min_rent` 8000, `max_rent` 10000, `min_room` 2,
  `max_room` 2 returned 27 homes, exactly the 27 our own reading of the two unfiltered pages
  picks). The adapter sends those four.
- Filters (`filters.json`, `sources` has `homeq`): `minM2`, `maxM2`, and `student` and `senior`,
  both hidden unless asked for (as for the American sources), all checked by us. Youth housing
  has no filter: it is shown and says so in `status`, as a short lease does.
- A project with no flats on offer (`active_ads` 0) is left out; one with some is shown without
  a rent, its name and count in `extra`.
- Photos are on `media.homeq.se` (in the app's Content-Security-Policy). No image was requested.
- What was probed (2026-12-08, from the Mac, 4 requests 3 to 4 s apart, all HTTP 200): central
  Stockholm (12, one a project); Göteborg (11.85 to 12.10, 57.60 to 57.80) page 1 (200 of 289)
  and page 2 (89); Göteborg with the four filters (27).
- Fixtures: `homeq_*.json` are those four answers cut to the fields the adapter reads, one photo
  each. The search sends no agents, phone numbers or emails.

```bash
python -m hah_listings.cli probe homeq --channel rent --max-price 12000 --save /tmp/homeq
```

## Bien'ici (France)

`fr`'s only source, from listings 0.10.0 (2026-12-08): the search behind bienici.com, the portal
French estate agents run together (homes to rent and for sale, national; no private sellers'
ads). `adapters/bienici.py`; terms in `docs/DATA-SOURCES.md`. SeLoger, Leboncoin, Logic-Immo,
PAP and Figaro Immobilier refuse scripted requests (DataDome, Cloudflare) and are not used.

- `GET https://www.bienici.com/realEstateAds.json?filters=<JSON>`, the JSON being
  `{"size": 300, "from": 0, "page": 1, "filterType": "rent"|"buy", "propertyType": ["house", "flat"],
  "sortBy": "publicationDate", "sortOrder": "desc", "onTheMarket": [true], "limit": "<polyline>"}`.
  No key, no cookie.
- **`limit` is the area: a Google encoded polyline (precision 5), latitude first.** A polygon, not
  a box: the research's L-shaped test returned nothing from the cut-out corner. The adapter sends
  the cell's ring (five points, closed); every ad of every answer was inside it.
- The answer is `{"total": n, "from": 0, "perPage": 300, "realEstateAds": [...]}`, newest first.
  An ad has `id`, `transactionType` (`rent`, `buy`), `adType` (also `prestige`, `lifeAnnuitySale`),
  `propertyType` (`flat`, `house`, and `programme`, a new development, which comes unasked),
  `price` (euros; a rent per month with `charges` in it; a `[least, most]` pair for a development),
  `roomsQuantity`, `bedroomsQuantity` (missing for 1 in 10), `bathroomsQuantity`,
  `showerRoomsQuantity`, `surfaceArea`, `landSurfaceArea`, `yearOfConstruction`, `floor`,
  `isFurnished`, `energyClassification`, `publicationDate`, `availableDate`, `city`, `postalCode`,
  `district.libelle` (the quarter), `photos[]` on `file.bienici.com`, and `blurInfo`. No street.
- **Positions are blurred** (`blurInfo.type`, with `position {lat, lon}`): `exact` is the home's
  own point; `disk` a point within `radius` metres of it (50, 100, 125, 250, 500 or 1000);
  `cityOrArrondissement` the middle of the commune. Of the 500 ads recorded (Lyon): exact 56
  (11%), a disc of 250 m or less 407 (81%), a wider disc 8, the commune only 29 (6%). **A home is
  kept when its point is exact or within `bienici_max_blur_m` (250) metres: 463 of 500, 93%**
  (rentals 179 of 200, sales 284 of 300; houses for sale alone 37 of 52). A kept home's
  `extra.placedWithinM` says how far off its pin may be. `HAH_LISTINGS_BIENICI_MAX_BLUR_M=0`
  keeps exact points alone (about 1 ad in 9).
- **Pages.** `size` is the page size (100 and 300 took) and `from` the offset: 100 then 100 of
  476 came with none twice. A lookup asks for a second page when `total` says there are more,
  and no third (`bienici_max_pages` 2): beyond 600 ads a cell is `truncated`, newest kept. One
  cell of central Lyon holds 476 rentals and 1,649 homes for sale, so city-centre sale lookups
  are truncated unless a price or bedroom filter narrows them. An answer of 300 is about 3 MB.
- **Filters Bien'ici takes** (confirmed: `minPrice` 700, `maxPrice` 1200, `minBedrooms` 2,
  `maxBedrooms` 2 returned 55 rentals, all in range, holding each of the 18 our own reading of
  the newest 200 picks; `propertyType: ["house"]` returned 52, all houses). The adapter sends
  those four, and narrows `propertyType` for `Filters.type`.
- Bedrooms: the ad's own count; where it gives none, its rooms ("pièces") less one.
- Filters (`filters.json`, `sources` has `bienici`): `objectType`, `minM2`, `maxM2`, `student`
  (student residences, hidden unless asked for), and when buying `minYear`, `maxYear`, `newHome`,
  `maxDays`; all checked by us. A life annuity sale (viager), a new development and a senior or
  student residence say so in `status`.
- A home's link is `https://www.bienici.com/annonce/<id>`: the site's pages are one script that
  routes on the id. **Not opened in a browser** (curl gets the same shell for any address).
- Photos are on `file.bienici.com` (in the app's Content-Security-Policy). No image was requested.
- What was probed (2026-12-08, from the Mac, 6 requests 3 to 4 s apart, all HTTP 200, about 1 s
  each; the first was lost to a mistake writing the file): one cell of central Lyon (4.80 to
  4.85, 45.75 to 45.80): rentals page 1 and page 2 (100 each of 476), sales (300 of 1,649),
  rentals with the four filters (55), houses for sale (52).
- Fixtures: `bienici_*.json` are those five answers cut to the fields the adapter reads, one
  photo each: no descriptions (some carry agents' phone numbers), titles, agencies or accounts.

```bash
python -m hah_listings.cli probe bienici --channel rent --max-price 1200 --save /tmp/bienici
```

## Sreality (Czechia)

`cz`'s only source, from listings 0.10.0 (2026-12-08): the search API behind sreality.cz
(Seznam), the country's main portal, homes to rent and for sale. `adapters/sreality.py`; terms in
`docs/DATA-SOURCES.md`. Bezrealitky and Reality.iDNES take no box and are not used.

- `GET https://www.sreality.cz/api/v1/estates/search?category_main_cb=1,2&category_type_cb=2&limit=300&offset=0&lat_min=…&lat_max=…&lon_min=…&lon_max=…`.
  No key, no cookie. `category_main_cb`: 1 flats, 2 houses (both with a comma: the answer's
  title read "Byty, domy"); `category_type_cb`: 1 sale, 2 rent. A box, not a polygon: the ring's
  box is asked for and homes outside the ring are dropped by the adapter.
- The answer is `{"pagination": {"limit", "offset", "total"}, "results": [...]}`. A result has
  `hash_id`, `advert_name` ("Pronájem bytu 2+1 112 m²"; "Prodej rodinného domu 197 m², pozemek
  329 m²"), `category_main_cb`, `category_sub_cb` (the layout, `{"name": "2+kk", "value": 4}`, or
  a house's kind), `category_type_cb`, `price_czk` (0 is "on request"), `price_unit_cb` (2 per
  month, 1 for the home), `advert_images[]` (`//d18-a.sdn.cz/…`), and `locality` (`gps_lat`,
  `gps_lon`, `street`, `housenumber`, `streetnumber`, `citypart`, `city`, `district`, their
  `…_seo_name`s, `inaccuracy_type`). No date, no bathrooms, no year built.
- **Where the point comes from** (`locality.inaccuracy_type`): `address` and `gps` are the
  home's own; `street` is a point on its street (kept; `extra.placedBy` says "street");
  `quarter` and `ward` are the middle of a district, and those homes are left out. Of the 420
  recorded (Brno): address 206, gps 75, street 133, quarter or ward 6: **414 of 420 kept, 98.6%**.
- **Pages.** `limit` is the page size (60 and 300 took) and `offset` the next: 60 then
  60 of 182 came with none twice. A lookup asks for a second page when `total` says there are
  more, and no third (`sreality_max_pages` 2); beyond 600 homes a cell is `truncated`. One cell
  of central Brno holds 182 rentals and 495 homes for sale. An answer of 300 is about 1.7 MB.
- **Layouts, not bedrooms.** "2+kk" is two rooms, one with a kitchenette; "2+1" two rooms and a
  kitchen. `beds` is the rooms less one (1+kk and 1+1 are studios; "6 a více" is five); an
  atypical flat, a single room and every house have none. `minBeds`/`maxBeds` go upstream as
  `category_sub_cb` (one bedroom is `4,5,16`: 2+kk, 2+1, and atypical flats, whose rooms are
  unknown); it narrows flats only, houses still come.
- **Filters Sreality takes** (confirmed: `price_from` 15000, `price_to` 25000,
  `category_sub_cb=4,5` returned 38 rentals, all in range, holding each of the 26 our own reading
  of the first 120 picks). The adapter sends those, and narrows `category_main_cb` for `Filters.type`.
- Filters (`filters.json`, `sources` has `sreality`): `objectType`, `minM2`, `maxM2`, and
  `roomShare` (a "Pokoj", one room of a shared flat), all checked by us. Floor area and plot are
  read from the advert's name.
- A home's link is `/detail/<prodej|pronajem>/<byt|dum>/<layout>/<town>-<quarter>-<street>/<hash_id>`,
  built from the result's own `…_seo_name`s (an empty street leaves its dash: `brno-zabrdovice-`).
  **The words matter**: `/detail/prodej/dum/x/x/<hash_id>` answered 404. Built links matched the
  site's own for all 24 homes that were both in our answers and in four search pages another
  session had saved that day.
- Photos are on `d18-a.sdn.cz` (in the app's Content-Security-Policy; a photo on any other host
  is left out). No image was requested.
- What was probed (2026-12-08, from the Mac, 6 requests 3 to 4 s apart, about 1 s each, no
  refusal): one cell of central Brno (16.60 to 16.65, 49.15 to 49.20): rentals page 1 and page 2
  (60 each of 182), sales (300 of 495), rentals with the three filters (38); then a home's page
  under made-up words, twice (a 302 to Seznam's sign-in bounce, as its pages give any first
  visit, then 404 with `?noredirect=1`).
- Fixtures: `sreality_*.json` are the four search answers cut to the fields the adapter reads,
  one photo each: no agencies (`premise`) or advertisers (`user_id`). The search sends no phone
  numbers or emails.

```bash
python -m hah_listings.cli probe sreality --channel rent --max-price 25000 --save /tmp/sreality
```

## Transports: direct, ProxyEmpire, Firecrawl

`hah_listings/transport.py`. A scraping adapter (Funda, Daft, PropertyPal, Boligsiden, BoligPortal)
fetches through a `Chain` of transports, in the order `transports_<source>` gives
(`HAH_LISTINGS_TRANSPORTS_FUNDA=direct,proxyempire,firecrawl`); a transport without its secret is
left out. A request may carry a JSON body (a POST: Daft, BoligPortal) and headers of its own
(PropertyPal's signature); Firecrawl can't send a body, so the POST sources use direct and
ProxyEmpire only. The four sources added in 0.12.0 share `adapters/chained.py`.

- `direct`: curl_cffi impersonating a browser, one session (cookies kept).
- `proxyempire`: the same through a residential IP in the source's country (`-country-nl-` in the
  proxy user, set per request), one sticky `sid` until a refusal, then a fresh session and IP.
- `firecrawl`: `/v2/scrape` with raw HTML and enhanced proxies; ~12 s a page, so a lookup through
  it fetches `firecrawl_max_pages` (1) page.

A refusal (the adapter's `refused`: HTTP 403/429 or its bot check page) opens that pair's breaker
(`funda@direct`, the usual 1 h, 6 h, 24 h steps) and the next transport is tried;
it is logged, not pushed. When every transport refuses, the chain raises `Blocked` and the source's own breaker
opens. A transport's failure (timeout, proxy down) is a `SourceError`: the lookup can be repeated.
Firecrawl answering 401/402/403 (key, credits) rests it with an ACTION push, once a week per
transport however many sources use it.

| Setting | Default | Meaning |
|---|---|---|
| `transports_funda` | `direct,proxyempire,firecrawl` | Funda's order |
| `transports_daft`, `transports_propertypal`, `transports_boligsiden`, `transports_boligportal`, `transports_immoscout`, `transports_casasapo`, `transports_centaline`, `transports_flatfox`, `transports_casasyterrenos`, `transports_willhaben`, `transports_otodom`, `transports_subito`, `transports_quintoandar` | `direct,proxyempire` | their order (an Irish, UK, Danish, German, Portuguese, Hong Kong, Swiss, Mexican, Austrian, Polish, Italian or Brazilian IP) |
| `transports_zapimoveis` | `proxyempire` | a Brazilian residential IP only (Cloudflare refuses the direct route) |
| `transports_inmuebles24` | `proxyempire` | a Mexican residential IP only (Cloudflare refuses the direct route) |
| `transports_goplaceit` | `direct,proxyempire` | a Chilean IP after the direct route |
| `transports_portalinmobiliario` | `proxyempire` | a Chilean residential IP only (Mercado Libre's wall turns the direct route away) |
| `transports_city24` | `direct,firecrawl` | City24's API is behind Cloudflare's managed challenge: Firecrawl gets through |
| `budget_proxyempire` | 150000 | kB received through ProxyEmpire a day, all sources (logged at 80%) |
| `budget_firecrawl` | 200 | Firecrawl credits (pages) a day, all sources (logged at 80%) |
| `firecrawl_max_pages` | 1 | Result pages a lookup fetches through Firecrawl |
| `firecrawl_timeout_s` | 30 | Firecrawl's own timeout for a page |

`/healthz` lists each scraping source's usable transports (`"transports": {"funda": [...]}`).

## Daft, PropertyPal, Boligsiden, BoligPortal (Ireland, Northern Ireland, Denmark)

From listings 0.12.0 (2026-12-08). Each was behind a bot check for its website's pages, and each
answered its own front end's or app's JSON API to plain requests from the Mac (curl_cffi as
Chrome); through ProxyEmpire (Irish, UK, Danish IPs) too. Andrew's rule (2026-12-08): getting
round a block is a yes as long as it can't harm the source and our own limits are strict and low,
so that even someone spamming us hands on only a trickle. So each has:

- a hard day budget of lookups (`budget_<source>`: Daft, PropertyPal, Boligsiden 150; BoligPortal
  100), across all visitors, on top of each visitor's quotas (`session_quota`, `ip_daily_quota`);
- at most 2 requests a lookup (BoligPortal 3: its map, then up to 2 batches of details), so at
  most 300 requests a day to any one of them (PropertyPal 150);
- its own pace (`pace_<source>_s`, 4 s, jittered) between lookups and between a lookup's
  requests: about 15 requests a minute at the very most;
- the cache (12 h fresh, 7 days stale), and the usual breaker on a refusal (1 h, 6 h, 24 h).

A spent budget or an open breaker is the usual 503 "can't fetch homes right now"; the app then
shows its links. What was probed, the fields, the terms and the links that carry an area are in
docs/DATA-SOURCES.md (Ireland, Northern Ireland, Denmark, Germany, Portugal, Switzerland, Mexico, Austria, Chile, Poland, Italy, Brazil).

```bash
python -m hah_listings.cli probe daft --channel rent --save /tmp/daft           # central Dublin
python -m hah_listings.cli probe propertypal --channel buy                       # central Belfast
python -m hah_listings.cli probe boligsiden --channel buy                        # inner Copenhagen
python -m hah_listings.cli probe boligportal --channel rent --transport proxyempire
python -m hah_listings.cli probe immoscout --channel both                        # central Berlin
python -m hah_listings.cli probe flatfox --channel rent                          # central Zürich
python -m hah_listings.cli probe city24 --channel rent --transport firecrawl     # Tallinn's old town (one Firecrawl credit)
python -m hah_listings.cli probe casasapo --channel rent                         # central Lisbon
python -m hah_listings.cli probe willhaben --channel both                        # central Vienna
python -m hah_listings.cli probe quintoandar --channel both                      # central São Paulo
PROXYEMPIRE_PROXY=… python -m hah_listings.cli probe zapimoveis --channel both  # the same cell
python -m hah_listings.cli probe goplaceit --channel both                        # Providencia and Ñuñoa (Santiago)
PROXYEMPIRE_PROXY=… python -m hah_listings.cli probe portalinmobiliario --channel rent  # the same cell
python -m hah_listings.cli probe otodom --channel both                           # central Warsaw
python -m hah_listings.cli probe subito --channel both                           # central Milan
python -m hah_listings.cli probe centaline --channel both                        # Quarry Bay and Taikoo Shing
PROXYEMPIRE_PROXY=… python -m hah_listings.cli probe inmuebles24 --channel both # Roma, Condesa, Juárez (Mexico City)
python -m hah_listings.cli probe casasyterrenos --channel both                   # the same cell
```

The probe runs each source's whole lookup for one cell (every request it makes, each answer saved
as `<source>_<sale|rent>_<n>.json`). Fixtures: `daft_*_dublin.json`, `propertypal_*_belfast.json`,
`boligsiden_sale_copenhagen.json`, `boligportal_{map,details}_copenhagen.json`,
`immoscout_{rent_berlin_mitte,buy_berlin_kopenick}.json`, the answers of 2026-12-08 cut to the fields read and with no sellers, agents or phone numbers;
`casasapo_{saveshape,getre}_{rent,buy}_lisbon.json` (2026-12-09, a box of central Lisbon, cut to a few points) and
`casasapo_busy.html`, its 429 page;
`centaline_{rent,buy}_taikoo_shing.json`, Centaline's answers of 2026-12-09 (English) cut to eight homes and the fields read (no agents' WhatsApp links);
`flatfox_{pins,details}_{rent,sale}_zurich.json` (2026-12-09), cut the same way;
`inmuebles24_{rent,sale}_cdmx.json` and `casasyterrenos_{rent,sale}_cdmx.json` (2026-12-09, the cell -99.20 to -99.15, 19.40 to 19.45), cut to eight or ten homes and the fields read (no publishers, agents, emails or phones), and `inmuebles24_challenge.html`, the Cloudflare page the Mac got without the proxy;
`willhaben_{rent,buy,houses_buy}_vienna.html` (2026-12-09, nearest first from Stephansplatz), cut to the search state, a few adverts and the fields read (no agencies);
`quintoandar_{rent,sale}_sao_paulo.json` and `zapimoveis_{rent,sale}_sao_paulo.json` (2026-12-10, the cell -46.67 to -46.63, -23.57 to -23.54), cut to eight to ten homes and the fields read (no photo lists).
`goplaceit_{rent,sale}_santiago.json` (2026-12-10, the box -70.62 to -70.60, -33.44 to -33.42), cut to ten or eleven homes; `portalinmobiliario_rent_santiago.html` (the same box), cut to the search state's first ten cards, the fields read and its currency rates (no agents), and `portalinmobiliario_wall.html`, the head of Mercado Libre's captcha wall.
`otodom_{rent,buy,houses_buy}_warsaw.json` (2026-12-10, Otodom's GraphQL answers, newest first, central and southern Warsaw), cut to eight adverts, two photos each and the attributes read (no agencies or contacts).
`subito_{rent,buy,houses_buy}_milan.html` (2026-12-10, 3 km round 45.465, 9.19), cut to the search state, a few adverts and the fields read (no descriptions or advertisers).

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

### A second state: North Carolina (2026-12-04, from hf2)

Three requests, 15 seconds apart, all HTTP 200, made with the probe in a throwaway container
started from the running service's image with the new `hah_listings/` mounted over
`/app/hah_listings` (the running container was not touched):

```bash
docker run --rm -v /tmp/<dir>/hah_listings:/app/hah_listings:ro homearea-listings:0.2.0 \
  /app/.venv/bin/python -m hah_listings.cli probe redfin --region us-nc --channel both --pause 15 \
  --bbox=-78.65,35.75,-78.60,35.80
```

| # | Request (`market=north-carolina`) | Result |
|---|---|---|
| 1 | Sale, one cell of downtown Raleigh (-78.65, 35.75 to -78.60, 35.80) | 214 homes, all inside the cell, 87 with a photo |
| 2 | Rent, the same cell | 158 homes, all inside the cell |
| 3 | Sale, one cell of Fort Mill, **South Carolina** (-80.95, 34.98 to -80.90, 35.03) | 63 homes, all inside the cell, links under `/SC/Fort-Mill/` |

**Every other state (2026-12-08, from hf2).** The 44 remaining states of the lower 48 and DC are a
table (`STATES` in `config.py`): the market is the state's name with hyphens. One sale request each
for three of them, 15 seconds apart, in a throwaway container as above, all HTTP 200 with homes
inside the cell: Vermont (`vermont`, Burlington, 98 homes), the District of Columbia
(`district-of-columbia`, 346 homes, links under `/DC/Washington/`) and West Virginia
(`west-virginia`, Charleston, 69 homes). The others were not probed: the pattern has now held for
eight states, and `market` only switches the polygon on.

So the market slug is the state's name in lower case with hyphens, and **`market` only switches
the polygon on: it does not confine the answer to that state.** A region's margin over the state
line gets homes from the same request. Realtor.com and RentCast take no state and were not
probed for North Carolina.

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
python -m hah_listings.cli probe realtor --pause 12 --save /tmp/probe
```

It makes one request per channel, five seconds apart (`--pause`), and stops at the first block.
`--more ID=JSON` adds a catalogue filter (`--more garage=true`), `--extra NAME=VALUE` a raw
Redfin parameter; the output summarises tags and fields, to see whether a filter took.
