import { CF_TOKEN } from "./cfBeaconToken";

/**
 * Counting how the site is used, without cookies and without anything personal (docs/ANALYTICS.md).
 *
 * Two counters, both only on the live site (homearea.info) and never under automation (tests,
 * e2e, the live checks' Playwright runs):
 * - Cloudflare Web Analytics: its beacon script, which counts page loads and speed. It strips the
 *   address's query and `#…` (where a search lives) before sending.
 * - GoatCounter: requests we build here, so exactly what is sent is written below. A page view sends
 *   the region's address (`/gb`, `/us/sc`, or `/`), the referring site's origin and the screen width.
 *   A named event sends its name and the region id (`search/us-sc`). Nothing typed, no places,
 *   coordinates, outlines, prices or filter values.
 *
 * Andrew's decisions (2026-12-13): cookieless aggregate counts; these events; count everyone (Do
 * Not Track and GPC aren't consulted: nothing personal is sent either way).
 */

export const ANALYTICS_HOST = "homearea.info";
export const GOATCOUNTER = "https://homearea.goatcounter.com/count";
export const CF_BEACON = "https://static.cloudflareinsights.com/beacon.min.js";
export { CF_TOKEN };

/**
 * Every event, and when it is sent. The detail is a region id, a sheet's kind or an error's kind:
 * never free text.
 */
export type EventName =
  | "region" // someone picked a region (not one restored from a link or a remembered visit)
  | "link-opened" // arrived through a shared search link
  | "search" // a search found areas
  | "search-none" // a search found no area that fits
  | "homes" // "Show homes" pressed
  | "homes-empty" // homes were asked for and none came back
  | "homes-failed" // homes were asked for and the service, the connection or the person check failed
  | "homes-check-slow" // the person check before homes took over 10 s or asked them to do something (2026-12-13)
  | "listing" // a listing opened (on the property site)
  | "portal" // a property site's own search opened
  | "saved" // a search saved in this browser
  | "shared" // a search's link copied
  | "alert-offered" // "Email me new homes here" shown (2026-12-14: home alerts, Andrew's OK)
  | "alert-set" // an alert asked for; its confirm email sent
  | "alert-full" // a region's alert slots were all taken when someone looked
  | "alert-confirmed" // an alert confirmed from its email
  | "alert-kept" // an alert kept for 30 more days
  | "alert-stopped" // an alert stopped and deleted from its page
  | "cities" // City Finder opened (2026-12-16: these three, Andrew's OK)
  | "cities-filter" // one of its filters switched on; the detail is the filter's id, never its value
  | "cities-pick" // "Find areas here" pressed on a town (never which)
  | "help" // How this works, How the scores are made or Why these areas? opened
  | "error"; // data-load, script, homes

/** Sent every time: each is a person's click. The rest are sent once per page load for each detail. */
const EVERY_TIME = new Set<EventName>(["listing", "portal", "saved", "shared", "cities-pick"]);

type Transport = (url: string) => void;

const beacon: Transport = (url) => {
  try {
    if (navigator.sendBeacon?.(url)) return;
  } catch {
    // fall through to fetch
  }
  void fetch(url, { method: "GET", mode: "no-cors", keepalive: true, credentials: "omit" }).catch(() => undefined);
};

let transport: Transport | null = null;
const sent = new Set<string>();

/** Counting happens only on the live site, in a browser a person is driving. */
export function shouldCount(loc: Pick<Location, "hostname"> = location, nav: Partial<Pick<Navigator, "webdriver">> = navigator): boolean {
  return loc.hostname === ANALYTICS_HOST && !nav.webdriver;
}

/** A detail is an id: lowercase letters, digits and dashes, short. Anything else is dropped. */
const clean = (detail: string | null | undefined): string | null => {
  if (!detail) return null;
  const d = detail.toLowerCase().replace(/\//g, "-");
  return /^[a-z0-9-]{1,24}$/.test(d) ? d : null;
};

/** The address counted for a page view: the path only, and only one the site has. */
export function countedPath(pathname: string, known: (path: string) => boolean): string {
  const p = pathname.replace(/\/+$/, "") || "/";
  return p === "/" || known(p) ? p : "/other";
}

/** The referrer's origin, or nothing for this site itself. */
export function referrerOrigin(ref: string, self: string): string {
  try {
    const o = new URL(ref).origin;
    return o === self || o === "null" ? "" : o;
  } catch {
    return "";
  }
}

const url = (params: Record<string, string | number | boolean>): string => {
  const q = Object.entries(params)
    .filter(([, v]) => v !== "" && v !== false)
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
    .join("&");
  return `${GOATCOUNTER}?${q}&rnd=${Math.random().toString(36).slice(2, 7)}`;
};

/** Count a named event. Does nothing off the live site or before `startAnalytics`. */
export function track(name: EventName, detail?: string | null): void {
  if (!transport) return;
  const d = clean(detail);
  const path = d ? `${name}/${d}` : name;
  if (!EVERY_TIME.has(name)) {
    if (sent.has(path)) return;
    sent.add(path);
  }
  transport(url({ p: path, t: path, e: true }));
}

/**
 * Start counting (main.tsx, once): the page view, Cloudflare's beacon, and script errors.
 * `known` says whether a path is a region's address.
 */
export function startAnalytics(known: (path: string) => boolean, opts: { transport?: Transport; force?: boolean } = {}): void {
  if (transport || !(opts.force || shouldCount())) return;
  transport = opts.transport ?? beacon;
  transport(url({ p: countedPath(location.pathname, known), r: referrerOrigin(document.referrer, location.origin), s: screen.width }));
  if (!opts.transport) {
    const s = document.createElement("script");
    s.defer = true;
    s.src = CF_BEACON;
    s.dataset.cfBeacon = JSON.stringify({ token: CF_TOKEN });
    document.head.appendChild(s);
  }
  addEventListener("error", () => track("error", "script"));
  addEventListener("unhandledrejection", () => track("error", "script"));
}

/** Tests: forget what was sent and stop counting. */
export function resetAnalytics(): void {
  transport = null;
  sent.clear();
}
