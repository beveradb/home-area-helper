# Analytics: what is counted, and where to look

Is anyone using homearea.info, from where, which regions, how far do they get, and do they open
listings? This page says what the site counts to answer that, why, and how to read it.

**The promise** (Andrew, 2026-12-13): no cookies, no visitor IDs, nothing personal, never what anyone
searched for. The site says "Free. No sign-up. No cookies." and, in How this works, "We count
visits, never what you search for. No cookies, nothing personal." No consent banner is needed for
this: nothing is stored on the device and nothing identifies a person. **Anything that would change
that is Andrew's decision first.** Do Not Track and GPC are not consulted (his call: nothing personal
is sent either way).

## What is collected

All of it is in `app/src/analytics.ts`, and only on `homearea.info` in a browser a person is driving
(not `localhost`, not `*.pages.dev` previews, not tests, e2e or the live checks' Playwright runs,
which set `navigator.webdriver`).

| Counter | What it receives | Where to read it |
|---|---|---|
| **Cloudflare Web Analytics** (site `homearea.info`, token in `cfBeaconToken.ts`, public by design and ignored by GitGuardian there alone) | Its beacon script's page loads: path (it strips the query and `#…` itself), referrer, country, browser, speed (Core Web Vitals) | Cloudflare dashboard → Analytics & Logs → Web Analytics → homearea.info; or the GraphQL API (`rumPageloadEventsAdaptiveGroups`) |
| **GoatCounter** (`homearea.goatcounter.com`) | Page views and named events built by `analytics.ts`: a path, the referring site's origin, the screen width. GoatCounter adds country and browser from the request and counts unique visits with a server-side hash that changes daily (no cookie) | <https://homearea.goatcounter.com>; API below |
| **Google Search Console** (`sc-domain:homearea.info`, owned by andrew.d.beveridge@gmail.com) | Nothing from the site: Google's own record of searches that showed or clicked homearea.info | <https://search.google.com/search-console?resource_id=sc-domain:homearea.info> |

A **page view** counts the region's address only: `/`, `/gb`, `/us/sc`… and `/alerts` (an address the
site doesn't have is counted as `/other`). The search, which lives after `#s=`, and an alert's token,
after `/alerts#`, are never sent.

**Email alerts** keep more than anything else on the site, on hf2 only, and only while an alert runs:
the email address, the search (area, rent or buy, price, bedrooms, filters) and its link, and the ids
of listings already sent. No IP, no open or click tracking (Postmark's tracking is off). Postmark keeps
a copy of each email for its default 45 days (a shorter period is a paid add-on). The service counts
alerts set and emails sent (`/healthz` → `alerts`); the app's events are below.

## Events

Each is `name/detail`; the detail is a region id (`gb`, `us-sc`), a sheet's kind or an error's kind,
never free text (`analytics.ts` drops anything that isn't a short id). Most are sent once per page load
for each detail; the four marked "every" are a person's clicks and are sent each time.

| Event | Sent when | Where it's sent from |
|---|---|---|
| `region/<id>` | someone picks a region (not one restored from a link or a remembered visit) | `store.chooseRegion` |
| `link-opened/<id>` | the page opened from a shared search link | `store.init` |
| `search/<id>` | a search found areas | `store.run` |
| `search-none/<id>` | a search found no area that fits | `store.run` |
| `homes/<id>` | "Show homes" pressed | `HomesController.start` |
| `homes-empty/<id>` | homes asked for, none came back | `HomesController` |
| `homes-failed/<id>` | the listings service, the connection or the person check failed | `HomesController` |
| `homes-check-slow/<id>` | Cloudflare's person check before homes took over 10 s or asked the person to do something (Andrew, 2026-12-13): does the check lose people? | `homes/turnstile.ts` |
| `alert-offered/<id>` | "Email me new homes here" shown under the homes (Andrew OK'd the six alert events, 2026-12-14) | `alerts/AlertForm.tsx` |
| `alert-full/<id>` | every alert slot in the region taken when someone looked | `alerts/AlertForm.tsx` |
| `alert-set/<id>` | an alert asked for; its confirm email sent | `alerts/AlertForm.tsx` |
| `alert-confirmed/<id>` | an alert confirmed on its page | `alerts/AlertPage.tsx` |
| `alert-kept/<id>` | an alert kept for 30 more days | `alerts/AlertPage.tsx` |
| `alert-stopped/<id>` | an alert stopped and deleted on its page (not one-click unsubscribes from a mail client: the service counts those) | `alerts/AlertPage.tsx` |
| `listing/<id>` (every) | a listing opened on the property site: **the success measure** | `ListingsSheet.tsx` |
| `portal/<id>` (every) | a property site's own search opened (portal links, fallback links) | `HomesSheet.tsx`, `HomesFallback.tsx` |
| `saved/<id>` (every) | a search saved in this browser | `store.save` |
| `shared/<id>` (every) | a search's link copied | `store.shareUrl` |
| `cities/<id>` | City Finder ("Compare towns") opened (Andrew OK'd these three, 2026-12-16) | `cities/state.ts` |
| `cities-filter/<people\|journey\|home-type\|criterion id>` | one of its filters switched on: which filter, never its value or a place | `cities/state.ts` |
| `cities-pick/<id>` (every) | "Find areas here" pressed on a town (never which town) | `cities/state.ts` |
| `help/<info\|method\|why>` | How this works, How the scores are made, Why these areas? opened | `store.openSheet` |
| `error/<data-load\|script\|homes\|cities-load>` | map data didn't load; an uncaught script error; a homes lookup threw | `store`, `analytics.ts`, `HomesController` |

The funnel for one region reads: page view `/<path>` → `search/<id>` → `homes/<id>` → `listing/<id>`.
GoatCounter shows each event's **visitors** (unique per day) and **pageviews** (raw count).

Adding an event: add it to `EventName` with a comment, call `track(name, detail)` from the store or a
controller where possible (components belong to the UI lane), add it to this table. A new kind of
detail must still be an id you'd defend to Andrew; never a place, value or text.

## Reading the numbers from a session

- **GoatCounter API**: token `GOATCOUNTER_TOKEN` in the repo `.envrc` (git-ignored; read statistics
  and export, the homearea site only). The site is `homearea`, under Andrew's account (sign in at
  beveradb.goatcounter.com, andrew@beveridge.uk). Dates are RFC 3339; send `Content-Type: application/json`.
  ```sh
  direnv exec . bash -c 'curl -s -H "Content-Type: application/json" -H "Authorization: Bearer $GOATCOUNTER_TOKEN" \
    "https://homearea.goatcounter.com/api/v0/stats/hits?start=2026-12-13T00:00:00Z&limit=100"' | jq '.hits[] | {path, count}'
  ```
  `stats/total`, `stats/hits`, `stats/toprefs`, `stats/locations`, `stats/browsers` take `start`/`end`.
- **Search Console**: the `gsc-server` MCP tools use the Nomad Karaoke login. homearea.info is on Andrew's
  personal account, whose token is `~/.config/homearea/gsc-token.json` (scopes: webmasters,
  siteverification; made with the same OAuth client, `~/.config/mcp-gsc/client_secrets.json`). Query it
  with `google.oauth2.credentials` + `AuthorizedSession` against
  `https://www.googleapis.com/webmasters/v3/sites/sc-domain%3Ahomearea.info/searchAnalytics/query`.
  Verification is the `google-site-verification=…` TXT record on homearea.info: don't remove it.
- **Cloudflare**: `CLOUDFLARE_API_TOKEN` (read) in `~/Projects/beveradb/.envrc`, GraphQL at
  `https://api.cloudflare.com/client/v4/graphql`, dataset `rumPageloadEventsAdaptiveGroups` filtered by
  `siteTag: "9960a494878f4e2680fa8b75a5466e91"`. Changing the site needs `CLOUDFLARE_WRITE_ALL_TOKEN`.

## A usage summary, on request

There is no scheduled report (Andrew, 2026-12-13): he asks a session for "a homearea usage summary"
when he wants one. Make it from these, for the period he names (default: the last 7 days), in a
few short lines he can read on a phone:

1. **Visits and where from**: GoatCounter `stats/total` (visits, unique visitors) and `stats/toprefs`;
   Cloudflare's page loads by country (`rumPageloadEventsAdaptiveGroups`, dimensions `countryName`,
   `requestPath`). Leave out `/setup-test` (a test hit, 2026-12-13).
2. **Which regions**: GoatCounter page views by path (`/gb`, `/us/sc`…) and `region/<id>` events.
3. **How far people got**, per region: page view → `search/<id>` → `homes/<id>` → `listing/<id>` (the
   success measure), with `search-none`, `homes-empty`, `homes-failed` and `homes-check-slow` beside it.
4. **Search**: Search Console `searchAnalytics/query` (dimensions `query` and `page`; impressions,
   clicks, position) with the personal token.
5. **Feedback and breakage**: issues labelled `feedback` in the period (`gh issue list -l feedback`),
   `error/*` events, and `/healthz` → `health` for any source not `ok`.

Say plainly when the numbers are too small to mean much. Never infer anything about a person.

## Feedback ("Report a problem")

People report problems and ideas through a form (`app/src/feedback/`) that becomes a public GitHub issue
labelled `feedback` (+ `broken` or `idea`): <https://github.com/beveradb/home-area-helper/issues?q=label%3Afeedback>.
The form lists what goes with the message before it is sent (region, app version, where it was opened,
what the app says was happening, the browser's name); search contents (what was typed, the "Why here?"
lines, the search's link) go only when the person ticks them. A contact goes to Andrew alone (ntfy, and
the listings service's database for 90 days). Where it is offered: How this works (both versions), the
Homes apology (no source / sources not answering), "Why here?", a place search with no match, and
Areas when nowhere matches. Server side: `docs/OPERATIONS.md`, "Report a problem".

## Sitemap and region pages

`app/public/sitemap.xml` lists the home page and every region's address; `robots.txt` names it.
It is written from `REGIONS` (`app/src/sitemap.ts`) and `sitemap.test.ts` fails when they differ:
`UPDATE_SITEMAP=1 npx vitest run src/sitemap.test.ts` rewrites it. Submitted to Search Console.

Each region's address is its own page (2026-12-13, app 2.62.0; how they are made: `docs/ARCHITECTURE.md`,
"Region pages"): its own title ("Find the right area to rent or buy in Great Britain | Home Area
Helper"), description, canonical address, share picture (the region's example) and structured data
(`WebApplication`, `BreadcrumbList`), and the first screen's text with "About the data in <region>"
readable without JavaScript. `/alerts` is never indexed (`X-Robots-Tag: noindex` in `_headers`) and
stays out of the sitemap.

**Speed, before and after** (Lighthouse 12, phone profile, a local production build of each,
devtools throttling, `/gb`): first contentful paint 4.4 s → 1.6 s, speed index 3.2 s → 1.7 s,
layout shift 0.022 → 0, largest contentful paint 4.4 s → 4.8 s, performance 75 → 77. LCP is the
pitch paragraph as the app redraws it: the page paints it at 1.6 s, but React replaces the page's
markup when it mounts, and Chrome counts that later paint. Live site before the change:
`/` 72 (LCP 5.1 s), `/gb` 79 (LCP 3.6 s).

Then the map became a chunk of its own (2.63.0; the main chunk 400 KB → 200 KB gzipped), so the app
mounts without waiting for MapLibre. Same method, 2.62.0 → 2.63.0: `/gb` performance 77 → 91, LCP
4.9 s → 3.0 s, FCP 1.5 s → 1.4 s; `/` performance 71 → 86, LCP 5.3 s → 3.6 s, FCP 4.4 s → 2.5 s;
CLS 0 throughout.

**Search Console follow-through** (to do once there are a few weeks of data): which queries
appear and which region pages are indexed (`gsc-server` tools); adjust titles from what people search.
