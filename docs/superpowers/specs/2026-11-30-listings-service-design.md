# In-site property listings: design

**Date:** 2026-11-30   **Status:** approved by Andrew 2026-11-30 (build autonomously)   **Size:** a project

## Intent

Show live homes for sale or to rent as pins on homearea.info's own map, inside the areas a
search found, so a person can go from "where could I live?" to a specific home without
re-drawing the area on a portal.

**Why now.** No US portal accepts a drawn area in a link (Zillow needs a server-issued id,
Redfin keeps the shape out of the URL, Realtor.com is unconfirmed; see
`docs/roadmap/05-new-regions.md`). In GB the hand-off to Zoopla, Rightmove and OnTheMarket
works; in the US it would be a rough rectangle. Andrew's view is that the US region is not
useful until homes can be plotted on our own map.

## Goals

- For any result area, return the homes currently for sale or to rent that fall **inside the
  polygon**, and plot them.
- Tapping a home opens its real listing on the source site in a new tab.
- Return every field a source gives without extra requests or extra blocking risk; the app
  shows what is present and degrades to a plain pin when little is.
- Several sources per region with automatic fallback, because sources will break.
- Usable by any human without an account; not usable by scripts; damage bounded if abused.
- Polite to sources: low volume, hard rate limits, heavy caching.

## Non-goals

- Accounts, saved homes, alerts, price history, or browsing listings on our site.
- Re-hosting or caching photos.
- Great Britain listings (GB keeps its polygon portal links; the design must not prevent
  adding GB sources later).
- Official MLS feeds (about six MLSs for South Carolina, each needing a sponsoring broker).

## Anti-goals

- An open endpoint a stranger's script can use as a free listings API.
- Hammering a source, or trying to defeat a source's explicit challenge (captcha,
  press-and-hold, 429 block). A challenged adapter backs off and the next source is tried.
- The static site depending on the service: with hf1 down, everything except homes still works.

## Constraints

- Runs on hf1 (Docker Compose, residential IP, behind the existing Cloudflare Tunnel).
- The app is static and public, so it can hold no secret.
- This relaxes the repo's "no runtime third parties" rule in two named places only: the
  listings service, and Cloudflare Turnstile. The CSP and `CLAUDE.md` change to say so.
- Using a portal's unofficial endpoint is against its terms. Andrew accepts that for a
  low-volume, rate-limited, non-commercial service.

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Redfin's own search endpoint, plain HTTP from hf1 | Free, takes a polygon, rich fields with photo and link. Against terms; may be blocked |
| B | RentCast API | Legitimate, public display allowed. Radius only, no photo, no listing link; 50 free requests a month, then $74 per 1,000 |
| C | HomeHarvest (open-source Realtor.com client) | Free, rich fields. Against terms; radius only; broke repeatedly in Dec 2025 |
| — | MLS feeds, Zillow, scraper-as-a-service | Rejected: broker sponsorship; blocks even paid proxies; cost or keyword-only search |

**Chosen (Andrew):** all three as adapters behind one service, tried in order A, C, B.

**Spike result (2026-11-30, 15 requests from hf1, no blocks):** Redfin returned 230 for-sale
homes and 216 rentals, all inside a test square in Charleston, each with price, beds, baths,
coordinates and a listing path. The polygon is honoured only with the request shape the site
itself sends:

- Sale: `GET /stingray/api/gis?al=1&include_nearby_homes=true&market=south-carolina&mpt=99&num_homes=350&ord=redfin-recommended-asc&page_number=1&sf=1,2,3,5,6,7&start=0&status=9&uipt=1,2,3,4,5,6,7,8&poly=<viewport ring>&user_poly=<ring>`
- Rent: `GET /stingray/api/v1/search/rentals?al=1&market=south-carolina&num_homes=350&uipt=1,2,3,4&v=8&poly=<ring>`
- Rings are `lon lat` pairs, comma-separated, closed, percent-encoded. Responses start with
  `{}&&`. Holes are ignored. 350 homes is the cap per call. Without `market`, the polygon is
  silently ignored. A browser `User-Agent` is required.

Human check, also researched: nothing free tells a human from a paid solver or an agent
driving a real browser in 2026. Solver services pass Turnstile for about $1.20–1.45 per
1,000. Passkey "biometric" checks are spoofable in software and clutter the user's password
manager. Proof-of-work stops only naive scripts. **Chosen:** Cloudflare Turnstile verified
at the service, treated as a cost-raiser, with quotas and a global cap as the real bound.

## Design

### Parts

```
app (static)  ──1. Turnstile token──▶  listings service (hf1)  ──▶  adapters: redfin → realtor → rentcast
              ◀─2. session token────                              ◀──  cache (SQLite), limits, breaker
              ──3. polygon + channel─▶
              ◀─4. homes inside it──
```

- **Service:** Python (FastAPI), one container, SQLite file on a volume. Code in this repo
  under `listings/`; the Compose entry and tunnel ingress rule in `home-servers-config`.
  Python because HomeHarvest is a Python library. *(my call)*
- **Address:** `https://listings.homearea.info` through the existing tunnel. *(my call)*

### API

`POST /v1/session` `{ turnstileToken }` → `{ token, expiresAt, lookupsLeft }`
- Verifies with Cloudflare `siteverify` (checks `success` and `hostname`); rejects a
  Turnstile token it has seen before.
- Issues an HMAC-signed token, valid 30 minutes, bound to the caller's IP
  (`CF-Connecting-IP`) and a hash of its `User-Agent`.

`POST /v1/listings` (session token required, before anything else is done)
`{ region, channel: "buy" | "rent", polygon, filters?: { minPrice, maxPrice, minBeds, maxBeds, type } }` → 

```json
{ "source": "redfin", "fetchedAt": "...", "cached": true, "truncated": false,
  "fields": ["price", "beds", "baths", "sqft", "photo", "..."],
  "attribution": { "text": "Listings via Redfin", "url": "https://www.redfin.com" },
  "listings": [ { "id": "redfin:68653687", "lat": 32.79, "lon": -79.93, "url": "https://...",
                  "price": 2800000, "currency": "USD", "beds": 4, "baths": 3.5,
                  "type": "house", "address": "36 Mary St", "sqft": 3100, "photo": "https://..." } ] }
```

- `polygon` is one GeoJSON Polygon (outer ring plus holes): one result area per call.
- Always present per listing: `id`, `lat`, `lon`, `url`. Everything else is optional.
  Optional fields in the first version: `price`, `currency`, `pricePeriod`, `beds`, `baths`,
  `type`, `address`, `sqft`, `lotSqft`, `yearBuilt`, `daysOnMarket`, `status`, `photo`,
  `remarks`, `units` (rental buildings: a price and beds range). Adapters map whatever their
  source returns; unknown extras go in `extra` untouched.
- `fields` lists which optional fields this response actually carries, so the app can decide
  what to show without scanning.
- Errors: `401` no or bad session; `429` quota (with `retryAfter`); `503` every source
  unavailable (with `retryAfter`); `400` implausible polygon.
- CORS: `https://homearea.info` and local dev origins only.

### Lookup flow

1. Validate: polygon inside the region's bbox, at most 2,000 vertices, area at most
   2,500 km², body at most 64 KB.
2. Canonicalise for the cache: round coordinates to 4 decimals, simplify, hash with region
   and channel. Hit and fresh (12 hours): return it, charged to no quota.
3. Miss: take one unit from the session quota and the IP's daily quota, then try the region's
   adapters in order. Each is skipped if its breaker is open or its daily budget is spent.
4. The adapter fetches by the outer ring (or a covering radius), then the service trims to
   the true polygon, holes included, and drops duplicates.
5. If a source returns its cap (350), split the area in four and fetch each, up to 8 upstream
   calls per lookup; beyond that set `truncated: true`.
6. Store and return. If every adapter fails but a stale entry under 7 days old exists, return
   it with `cached: true` and its real `fetchedAt`.

### Adapters

One interface: `search(channel, ring, bbox) → listings`, plus `name`, `regions`, `needs`.

| Adapter | How | Notes |
|---|---|---|
| `redfin` | `httpx`, the two requests above | `market` comes from region config. Photo URL and remarks come in the same response |
| `realtor` | HomeHarvest library, radius covering the bbox | Pin the library version; trim to polygon |
| `rentcast` | Official API with a key, radius covering the bbox | No listing link: `url` is a web search for the address. Monthly request budget in config (default 50, the free tier) |

A browser-backed adapter (patchright) fits the same interface but none is needed today, so
none is built. *(my call; add when a source needs one)*

Per-region config lists adapters in order: `us-sc: [redfin, realtor, rentcast]`. A region
with none (GB) gets `404`, and the app does not offer homes there.

### Limits and protection

| Control | Default | Purpose |
|---|---|---|
| Session quota | 15 uncached lookups per 30-minute token | Bounds one visitor |
| Per-IP quota | 60 uncached lookups a day | Bounds one address across sessions |
| Upstream pacing | One request per source every 5 s, jittered | Politeness |
| Per-source daily budget | Redfin 400, Realtor 200 requests; RentCast 50 a month | Bounds our footprint |
| Circuit breaker | 403, 429, a challenge page or 3 parse failures opens it for 1 h, then 6 h, then 24 h | Stop on any sign of blocking |
| Cache | 12 h fresh, 7 days stale-if-error | Most repeat traffic never reaches a source |

- All defaults live in one config file. *(my calls; tune after a week of logs)*
- Alerts to ntfy topic `homelab-andrew`: a breaker opening, a budget passing 80%, every
  source down. One line per lookup in the log: time, IP, session, cache hit or miss, source,
  count.
- Later hardening, not in the first build: a Cloudflare WAF rule with Turnstile
  pre-clearance so unverified traffic never reaches hf1.

### App

- The region manifest gains an optional `listings: { url, channels }` block (schema,
  `pipeline/hah/manifest.py` and `engine/src/manifest.ts` together). No block, no homes.
- The area card's "Homes" action shows homes for that area on the map when the region has
  listings; where a region also has portal links, they stay in the same sheet.
- Turnstile loads only when someone first asks for homes, never on page load.
- Pins are pressable, so they follow DESIGN.md's one action colour; a pin opens a small card
  with whatever fields came back (photo if present) and one button, "View on Redfin", which
  opens the listing in a new tab. Rent or buy comes from the existing preference.
- States: loading; "No homes listed here right now"; "Homes aren't available right now"
  (service down or quota), with portal links if the region has them; a "showing the first N"
  note when `truncated`.
- Source attribution is shown wherever homes are.
- Photos are displayed straight from the source's own image host and never stored.
- CSP additions: `script-src` and `frame-src` `https://challenges.cloudflare.com`;
  `connect-src` `https://listings.homearea.info`; `img-src` the image hosts of the sources a
  region uses.
- Docs to update: `CLAUDE.md` (the third-party rule), `PRODUCT.md`, `DESIGN.md` (pins, the
  home card), `docs/ARCHITECTURE.md`, `docs/OPERATIONS.md` (deploying and watching the service).

### Secrets and deployment

- hf1 `.env`, never committed: Turnstile secret, token signing key, RentCast key.
- The Turnstile site key is public and lives in the app's config.
- Andrew creates the Turnstile widget and the RentCast account, or approves me doing so.

### Testing

- Adapters are tested against recorded responses; CI makes no live calls.
- Unit tests for trimming (holes included), canonicalising, quotas, breaker, splitting at the cap.
- A manual `listings probe <adapter>` command makes one real request per adapter from hf1.
- App: unit tests for the states; e2e against a stub service.

## Calls made after the builder review (mine unless marked)

These override anything above that disagrees.

1. **Filters go to the source.** Price, beds and type are sent upstream where the source
   supports them (the builder confirms Redfin's parameter names with one probe), applied
   again in the service, and included in the cache key. Without them a normal area hits the
   350 cap and returns homes outside the person's budget.
2. **Areas too big to fetch whole: open, Andrew's call.** See "Open questions".
3. **The Homes interaction.** In a region with listings, "Homes" opens an `edit` sheet (map
   stays visible) holding rent or buy, price and beds; pins appear as it is filled in, after
   a 600 ms pause. Changing a filter is a new lookup. This plan makes that form region-aware
   (currency, property types; the GB-only options stay GB-only).
4. **Waiting and cost.** A lookup is synchronous and answers within 20 s or returns what it
   has with `truncated: true`. At most 4 upstream calls per lookup. Quota is charged per
   upstream call, so one visitor cannot spend a source's daily budget: session quota 30
   upstream calls, per-IP 120 a day.
5. **The privacy promise changes, visibly.** The in-app line "Nothing you search for is sent
   anywhere" becomes true-with-an-exception: the Homes sheet says, before the first lookup,
   that showing homes sends the area's outline to homearea.info's server and loads listing
   details and photos from the source. No separate consent step; pressing "Show homes" is
   the act. Lookup logs are kept 14 days. `PRODUCT.md`, the README and `InfoSheet.tsx`
   change to match. *(Andrew should check this wording: it is a brand promise.)*
6. **Pins are not solid indigo.** Indigo pins on indigo areas would vanish, and ink pins that
   respond to a tap break the Ink Reports Rule. Proposal: a white price pill with an indigo
   edge (the existing "pills that float on the map" pattern, indigo because it is pressable).
   Settle it with the `/ux` review during the build and record it in DESIGN.md.

## Order of work

The service can be built and probed on its own. Showing pins needs a US region in the app,
so the South Carolina build (`docs/roadmap/05-new-regions.md`) runs alongside:

1. Listings service with the Redfin adapter, limits, cache, Turnstile; deployed to hf1.
2. South Carolina region data and the region question (separate plan).
3. App: homes on the map.
4. Realtor and RentCast adapters.

## Left to the builder

- Simplification tolerance for the upstream ring, and the exact covering radius for radius sources.
- De-duplicating the same home across sources (only matters once results are merged; the
  first version answers from one source per lookup).
- Pin clustering at low zoom, and the home card's layout, within DESIGN.md.
- Mapping each source's property types to a small common set.

## Open questions

- **Areas too big to fetch whole: decided (Andrew, 2026-11-30).** Homes load for the part of
  the area in the current map view and refresh as the map moves, with "zoom in to see homes"
  when the view is too wide. Andrew: "we'll definitely need to make sure the /ux is good for
  that". So the app sends the area polygon clipped to the view; to keep the cache useful the
  service snaps the view to fixed map cells (about 0.05° square) and caches per cell, channel
  and filter set, trimming to the polygon on the way out. A view wider than 12 cells asks
  for a zoom-in. *(cell size and the 12-cell limit are my calls)*

- Whether Redfin answers a state-wide `market` slug the same way for other states (checked
  for South Carolina only).
- Whether a Turnstile token obtained on `homearea.info` verifies cleanly for a service on
  `listings.homearea.info` (expected: yes, `siteverify` is origin-side).
- Realtor.com from hf1 is untested; HomeHarvest may be blocked on day one.
