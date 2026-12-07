# Listings transports: direct, ProxyEmpire, Firecrawl — 2026-12-06

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ d35fb0a (PR #72)   **Status:** shipped as listings 0.6.0 on hf2 (contract 24/24); Funda answering again

## Summary
Followed `docs/handoff/2026-12-06-proxyempire-firecrawl-handoff.md`. Funda still refused hf2
(403) at the start. Andrew pointed to `.envrc` for both accounts, and asked that proxies be in the
region's own country (Dutch sites trust Dutch IPs more). Built a transport chain for scraped
sources, wired Funda to it, deployed. After the deploy, direct from hf2 worked again.

## Andrew's decisions (2026-12-06)
- **Use both ProxyEmpire and Firecrawl**; credentials in the git-ignored `.envrc`
  (`PROXYEMPIRE_PROXY_ONE`, `FIRECRAWL_API_KEY`).
- **Country-specific proxies** when loading property data: done by setting `-country-<cc>-` in
  the proxy user on every request (the panel's per-country strings are the same gateway).

## What changed (PR #72, listings 0.6.0)
- `listings/hah_listings/transport.py`: `direct`, `proxyempire` (country per request, sticky
  `sid` renewed after a refusal), `firecrawl` (`/v2/scrape`, `rawHtml`, `proxy: enhanced`,
  `waitFor` 2 s, `maxAge` 0). A `Chain` per source in `transports_<source>` order; breakers per
  pair (`funda@direct`); budgets `budget_proxyempire` 150,000 kB/day and `budget_firecrawl` 200
  credits/day with 80% alerts; FYI alert on fallback; ACTION alert on Firecrawl 401/402/403;
  `Blocked` only when all refuse. Firecrawl: 1 results page a lookup (~12 s a page).
- Funda uses it; `cli probe --transport`; `/healthz` has `transports`; `Limits.spend(source, n)`.
- Secrets `PROXYEMPIRE_PROXY`, `FIRECRAWL_API_KEY` added to hf2's `homearea-listings.env`.
- Docs: DATA-SOURCES.md (ProxyEmpire and Firecrawl entry, Funda, ladder rung 2, nl row),
  listings README "Transports", OPERATIONS.md secrets.

## Findings
- Firecrawl on Funda: `proxy: auto` + `location: NL` failed (`SCRAPE_ALL_ENGINES_FAILED`);
  `enhanced` + `waitFor` gave 200 in 11.7 s (1 credit).
- ProxyEmpire on Funda from the Mac: 200, 187 kB. From hf2: the first IP was refused, the next
  (exit NL) got 200. Pricing ~$2.85–3.50/GB.
- Funda's block on hf2's own IP lifted within a day: direct got 200 at ~00:30 UTC 2026-12-07.
- GitGuardian flags a made-up `user:pw@host` in tests as a "Basic Auth String": build such
  strings from parts (the branch was squashed so the flagged commit left the PR).
- A fresh worktree needs `npm ci` before `deploy.sh`'s contract check (it failed on a missing
  `@homearea/engine`; the deploy itself had gone through).

## Decisions I made (check these)
- Budgets: ProxyEmpire 150 MB/day (≤ ~$0.45/day), Firecrawl 200 credits/day.
- `SCRAPE_ALL_ENGINES_FAILED` counts as a refusal (so the chain moves on), not a failure.
- Only Funda uses transports; Redfin and Realtor.com unchanged.

## Open threads & next steps
- **Retry once with a fresh ProxyEmpire IP before resting it** (one bad residential IP now rests
  it for an hour).
- Pararius (rentals, Cloudflare) as a second Dutch source through the transports (handoff step 4).
- Zillow for the US (handoff step 5).
- hf2's compose still labels the image `homearea-listings:0.3.2` (home-servers-config).
- Carried: rebuild GB, SC, NC, TX; New York's local build; Dutch abbreviations.

## Related docs
- `docs/DATA-SOURCES.md` (ProxyEmpire and Firecrawl), `listings/README.md` (Transports)
- Previous: `docs/sessions/2026-Q4/2026-12-06-homes-for-every-region.md`
