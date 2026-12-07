# Handoff: ProxyEmpire and Firecrawl as ways round bot checks for the listings service (written 2026-12-06)

For a new session. Read `CLAUDE.md`, the session record
`docs/sessions/2026-Q4/2026-12-06-homes-for-every-region.md`, `docs/DATA-SOURCES.md` ("Homes for a
new region", "The Netherlands: portals and listings APIs", Funda, Redfin), `listings/README.md`
and `docs/OPERATIONS.md` (listings service, `listings/deploy.sh`). Work in a worktree (`/start`).

## Why
Andrew's rule (2026-12-06): no region ships without a way to find homes, and on-demand scraping in
the listings service is rung 2 when there's no API. Regions are being added fast, and many
portals sit behind bot checks: Funda (Akamai), Pararius (Cloudflare), Zillow (PerimeterX
"Press & Hold"), Realtor.com (429s). **Andrew approved both ProxyEmpire and Firecrawl** (and
Funda's app API) for getting round them (2026-12-06), "since both will most likely end up being
required for scraping some sites for some regions anyway".

The immediate case: **Funda refused hf2 with HTTP 403 at ~23:55 UTC on 2026-12-06**, after three
200s earlier that day with `curl_cffi` impersonating Safari (probably hf2's IP flagged). Dutch
users currently get the "can't fetch homes right now" fallback (with Funda's polygon links).
Check first whether the block has lifted (one probe, below); either way, build these transports.

## The goal
A **transport** choice per adapter (and per region if useful), so any adapter can fetch through:
1. **direct** (today: httpx, or `curl_cffi` with impersonation for Funda);
2. **ProxyEmpire** residential proxies (the same request, through a proxy; can keep `curl_cffi`
   impersonation);
3. **Firecrawl** (its hosted browser fetches the page; returns HTML or markdown).

Chosen by config (`listings/hah_listings/config.py` Settings, e.g. `transport_funda = "direct"`
or a fallback order `direct,proxyempire,firecrawl`), with a budget and a cost guard each, and
falling back in order when one is `Blocked`. The Funda adapter already takes an injectable
`get` (`FundaAdapter(..., get=...)`, `self._get = get or self._curl_get`): that's the seam.

## What's known
- **Firecrawl:** the `firecrawl` CLI on Andrew's Mac is signed in: 98,972 of 100,000 plan credits
  left (2026-12-06; `firecrawl credit-usage`). The research agent read pararius.nl through it on
  2026-12-05 when WebFetch got 403. Find where the CLI keeps its key (or ask Andrew) and add
  `FIRECRAWL_API_KEY` to hf2's `/home/andrew/services/homearea-listings.env` (mode 600) and to
  `SECRET_ENV` in `config.py`. Read Firecrawl's docs for the scrape API (`/v2/scrape`?), its
  options for raw HTML (Funda's results are in `<script id="__NUXT_DATA__">`, so markdown
  won't do), wait-for, proxies/stealth mode, location (NL), and cost per page. Use
  `npx ctx7@latest` / the `firecrawl` skills for current docs.
- **ProxyEmpire:** no credentials found anywhere (2026-12-06): **ask Andrew** whether he has an
  account. Mentioned in the 2026-12-05 home-filters session as an option he named ("also look at
  other ways (Firecrawl, ProxyEmpire)"). Find its residential-proxy endpoint format
  (user:pass@host:port, country targeting NL/US, sticky sessions), pricing per GB, and how
  `curl_cffi`'s `proxies=` takes it.
- **Funda's pages:** a results page is about 210 kB; up to 3 pages a lookup; `budget_funda` 300
  lookups a day, so up to about 190 MB a day at the worst. Cost that for ProxyEmpire, and cap it.
- **Don't burn credits in tests:** recorded fixtures only (CLAUDE.md); one or two real requests
  per transport to confirm, from hf2 in a throwaway container (`docker run --rm …`), never the
  running `homearea-listings` container; stop at the first refusal.

## Steps
1. **Probe Funda once from hf2** (did the block lift?):
   `ssh homefanless2 'docker exec homearea-listings /app/.venv/bin/python -m hah_listings.cli probe funda --channel rent'`
   (the Mac may be off the home LAN: `homefanless2local` only works at home).
2. Read Firecrawl's and ProxyEmpire's docs and terms; ask Andrew for the ProxyEmpire account.
3. Design the transport layer (a small module, e.g. `hah_listings/transport.py`), with tests
   against recorded responses: each transport's request shape, `Blocked` detection (Firecrawl
   returns the challenge page's HTML with 200 sometimes: check the body), fallback order,
   per-transport budgets in the counters (`limits.py`), and an ntfy alert when a paid transport
   nears its daily cap.
4. Wire Funda to it first (`transport_funda`), then try **Pararius** (rentals; Cloudflare) as a
   second Dutch source through Firecrawl or ProxyEmpire: a new adapter, its filters in
   `filters.json`, `nl`'s `adapters` list.
5. Consider Zillow for the US (rung 2 and its polygon links: a person must pass its human check
   to see the URL a drawn area makes; ask Andrew to do it in a visible window).
6. Docs: `DATA-SOURCES.md` (each transport: what, cost, terms, numbers; the ladder table),
   `listings/README.md`, `OPERATIONS.md` (secrets on hf2), the ladder's rung 2 text.
7. Deploy with `listings/deploy.sh` (`HAH_HF2_HOST=homefanless2` away from home): the contract
   check runs at the end. Then one real lookup per transport.

## Watch out for
- The service rejects unknown request fields: it must be live before any app release that sends
  new ones (deploy order: service, data, app).
- Two sessions deploying the listings service from different branches overwrite each other:
  only from code merged with main (`deploy.sh` refuses otherwise).
- No pop-up browser windows without asking Andrew first (memory `no-popup-browsers`).
- Never print or commit keys; secrets only in hf2's env file and git-ignored `.envrc`.
