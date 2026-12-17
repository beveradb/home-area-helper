/**
 * Which region to show, and loading it. The rules, in order:
 *   1. a share link names its region (one without a region means Great Britain);
 *   2. then the address (`/us/sc`);
 *   3. then the choice remembered from last time;
 *   4. otherwise, with more than one region published, the app asks.
 */

import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { COUNTRIES, DATA_URL, DEFAULT_REGION, REGION_KEY, REGIONS } from "../config";

export type RegionEntry = RegionsIndex["regions"][number];

export interface LoadedRegion {
  manifest: RegionManifest;
  /** absolute URL of the region's version root */
  base: string;
}

async function getJSON<T>(url: string, fetchFn: typeof fetch, init?: RequestInit): Promise<T> {
  const r = await (init ? fetchFn(url, init) : fetchFn(url));
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`);
  return (await r.json()) as T;
}

/** The regions that are published, in the catalogue's order. */
export async function loadIndex(dataUrl = DATA_URL, fetchFn: typeof fetch = fetch): Promise<RegionEntry[]> {
  const idx = await getJSON<RegionsIndex>(`${dataUrl}/regions.json`, fetchFn, { cache: "no-cache" });
  if (!Array.isArray(idx?.regions) || !idx.regions.length) throw new Error("No regions are published yet.");
  return idx.regions;
}

export async function loadManifest(entry: RegionEntry, dataUrl = DATA_URL, fetchFn: typeof fetch = fetch): Promise<LoadedRegion> {
  const base = `${dataUrl}/${entry.path}`;
  return { manifest: await getJSON<RegionManifest>(`${base}/manifest.json`, fetchFn), base };
}

const CITIES = "/cities";
const tidy = (pathname: string) => pathname.toLowerCase().replace(/\/+$/, "");

/** "/us/sc/cities": a region's towns side by side (City Finder). */
export const citiesPath = (id: string): string | null => (REGIONS[id]?.path ? `${REGIONS[id].path}${CITIES}` : null);

export const isCitiesPath = (pathname: string): boolean => tidy(pathname).endsWith(CITIES) && regionFromPath(pathname) !== null;

/** The region an address names: "/us/sc" is "us-sc", and so is "/us/sc/cities". Null for the bare site or anything else. */
export function regionFromPath(pathname: string): string | null {
  const whole = tidy(pathname);
  const path = whole.endsWith(CITIES) ? whole.slice(0, -CITIES.length) : whole;
  return Object.keys(REGIONS).find((id) => REGIONS[id].path === path) ?? null;
}

export const pathFor = (id: string): string | null => REGIONS[id]?.path ?? null;

/**
 * Rules 1 to 3. Returns the region to load, or null when the person has to be asked (rule 4).
 * `link` is the region a share link in the address means, when there is one.
 */
export function decideRegion(regions: RegionEntry[], from: { link: string | null; path: string | null; remembered: string | null }): string | null {
  if (!regions.length) throw new Error("No regions are published yet.");
  const published = (id: string | null): id is string => !!id && regions.some((r) => r.id === id);
  // a link to somewhere not published opens the first region, as every link did before regions
  if (from.link) return published(from.link) ? from.link : regions[0].id;
  if (published(from.path)) return from.path;
  if (published(from.remembered)) return from.remembered;
  return regions.length === 1 ? regions[0].id : null;
}

/** "us" for "us-sc": regions of one country are listed together. */
export const countryOf = (id: string) => id.split("-")[0];

/** Regions of one country in a fixed order, whatever order they were published in: by name. */
const byName = (a: RegionEntry, b: RegionEntry) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);

/**
 * A first guess from the browser's time zone (no network): the Americas mean a US region, and a
 * time zone in `ZONE_REGIONS` that region (Amsterdam's, the Netherlands). A US time zone covers
 * many states, so the guess is the most populous one of them that is published (`ZONE_STATES`),
 * else the first state by name; `orderRegions` then lists every state before anything else.
 */
export function guessRegion(regions: RegionEntry[], timeZone: string | undefined): string {
  const states = timeZone?.startsWith("America/") ? regions.filter((r) => countryOf(r.id) === "us").sort(byName) : [];
  const zone = Object.keys(ZONE_STATES).find((z) => timeZone === z || timeZone?.startsWith(`${z}/`));
  const likely = zone ? ZONE_STATES[zone].map((st) => states.find((r) => r.id === `us-${st}`)).find(Boolean) : undefined;
  const us = likely ?? states[0];
  // (a country split into regions, Canada: its first region by name)
  const z = timeZone ? zoneRegion(timeZone) : undefined;
  const zoned = z ? (regions.find((r) => r.id === z) ?? regions.filter((r) => r.id.includes("-") && countryOf(r.id) === z).sort(byName)[0]) : undefined;
  return (zoned ?? us ?? regions.find((r) => r.id === DEFAULT_REGION) ?? regions[0]).id;
}

/**
 * The states that keep each US time zone, the most populous first (a zone with places under it,
 * "America/Indiana/Knox", is matched by its start). A guess for the example on the first
 * screen, no more: the list of states is always by name.
 */
const ZONE_STATES: Record<string, string[]> = {
  "America/New_York": ["ny", "fl", "pa", "oh", "ga", "nc", "nj", "va", "ma", "md", "sc", "ct", "wv", "nh", "me", "ri", "de", "vt", "dc"],
  "America/Chicago": ["tx", "il", "tn", "mo", "wi", "mn", "al", "la", "ok", "ia", "ar", "ms", "ks", "ne", "sd", "nd"],
  "America/Denver": ["co", "ut", "nm", "mt", "wy"],
  "America/Phoenix": ["az"],
  "America/Los_Angeles": ["ca", "wa", "or", "nv"],
  "America/Detroit": ["mi"],
  "America/Indiana": ["in"],
  "America/Kentucky": ["ky"],
  "America/Boise": ["id"],
  "America/North_Dakota": ["nd"],
  "America/Menominee": ["wi", "mi"],
  "America/Anchorage": ["ak"],
  "America/Juneau": ["ak"],
  "America/Sitka": ["ak"],
  "America/Nome": ["ak"],
};

/**
 * Time zones that are one region's country: a clock on Amsterdam time puts the Netherlands first.
 * A zone named here wins over "the Americas mean the USA" (Toronto's clock is Canada's). Northern
 * Ireland's clock is London's, so it can't be guessed.
 */
const ZONE_REGIONS: Record<string, string> = {
  "Europe/Amsterdam": "nl",
  "Europe/Dublin": "ie",
  "Pacific/Auckland": "nz",
  "Pacific/Chatham": "nz",
  "Europe/Paris": "fr",
  "Europe/Brussels": "be",
  "Europe/Madrid": "es",
  "Europe/Lisbon": "pt",
  "Europe/Oslo": "no",
  "Europe/Stockholm": "se",
  "Europe/Copenhagen": "dk",
  "Europe/Helsinki": "fi",
  "Atlantic/Reykjavik": "isl",
  "Europe/Luxembourg": "lu",
  "Europe/Prague": "cz",
  "Europe/Berlin": "de",
  "Europe/Busingen": "de",
  "Europe/Zurich": "ch",
  "Europe/Vienna": "at",
  "Europe/Rome": "it",
  "Europe/Vatican": "it",
  "Europe/San_Marino": "it",
  "Europe/Tallinn": "ee",
  "Europe/Warsaw": "pl",
  "Asia/Hong_Kong": "hk",
  "Asia/Singapore": "sg",
  // Mexico's clocks (a zone named here wins over "the Americas mean the USA": Tijuana's is Mexico's)
  "America/Mexico_City": "mx",
  "America/Monterrey": "mx",
  "America/Merida": "mx",
  "America/Cancun": "mx",
  "America/Matamoros": "mx",
  "America/Chihuahua": "mx",
  "America/Ciudad_Juarez": "mx",
  "America/Ojinaga": "mx",
  "America/Mazatlan": "mx",
  "America/Bahia_Banderas": "mx",
  "America/Hermosillo": "mx",
  "America/Tijuana": "mx",
  // Brazil's clocks
  "America/Sao_Paulo": "br",
  "America/Bahia": "br",
  "America/Fortaleza": "br",
  "America/Recife": "br",
  "America/Maceio": "br",
  "America/Belem": "br",
  "America/Araguaina": "br",
  "America/Santarem": "br",
  "America/Manaus": "br",
  "America/Cuiaba": "br",
  "America/Campo_Grande": "br",
  "America/Porto_Velho": "br",
  "America/Boa_Vista": "br",
  "America/Rio_Branco": "br",
  "America/Eirunepe": "br",
  "America/Noronha": "br",
  // Chile's clocks (Magallanes and Aysén keep summer time all year; Aysén's zone is new in 2025)
  "America/Santiago": "cl",
  "America/Punta_Arenas": "cl",
  "America/Coyhaique": "cl",
};
/** Countries with several time zones, by the start of the zone's name. */
const ZONE_PREFIXES: [string, string][] = [["Australia/", "au"]];
const CANADA_ZONES = new Set(["America/Toronto", "America/Vancouver", "America/Edmonton", "America/Winnipeg", "America/Halifax", "America/St_Johns", "America/Regina", "America/Moncton", "America/Montreal", "America/Thunder_Bay", "America/Nipigon", "America/Rainy_River", "America/Atikokan"]);
function zoneRegion(timeZone: string): string | undefined {
  return ZONE_REGIONS[timeZone] ?? ZONE_PREFIXES.find(([p]) => timeZone.startsWith(p))?.[1] ?? (CANADA_ZONES.has(timeZone) ? "ca" : undefined);
}

/**
 * Every region: the guessed one's country first (all of its regions, by name), then the other
 * countries in the catalogue's order, each country's regions by name.
 */
export function orderRegions(regions: RegionEntry[], first: string): RegionEntry[] {
  const countries = [...new Set([countryOf(first), ...regions.map((r) => countryOf(r.id))])];
  return countries.flatMap((c) => regions.filter((r) => countryOf(r.id) === c).sort(byName));
}

/**
 * The level "Where are you looking?" opens at: the countries (null), or, when changing from a
 * region that is part of a country (a US state), that country's regions.
 */
export function startLevel(now: string | null): string | null {
  return now && now.includes("-") && COUNTRIES[countryOf(now)] ? countryOf(now) : null;
}

export function browserTimeZone(): string | undefined {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone;
  } catch {
    return undefined;
  }
}

/** localStorage can throw (blocked storage): remembering is best-effort. */
export function rememberedRegion(): string | null {
  try {
    const chosen = localStorage.getItem(REGION_KEY);
    if (chosen) return chosen;
    // someone who used the site before there was a choice (anything of ours in storage) was
    // using Great Britain. Don't ask them, unless their clock says they're in the Americas now:
    // then they may well be looking somewhere new, and one question is cheaper than the wrong map
    const tz = browserTimeZone();
    if (tz?.startsWith("America/") || (tz && zoneRegion(tz))) return null;
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i) ?? "";
      if (k.startsWith("homearea.") || k.startsWith("hah_")) return DEFAULT_REGION;
    }
    return null;
  } catch {
    return null;
  }
}

/** Remember `id` only if nothing was chosen yet (e.g. on saving a search opened from a link). */
export function rememberRegionIfUnset(id: string): void {
  try {
    if (!localStorage.getItem(REGION_KEY)) localStorage.setItem(REGION_KEY, id);
  } catch {
    // best-effort
  }
}

export function rememberRegion(id: string): void {
  try {
    localStorage.setItem(REGION_KEY, id);
  } catch {
    // not remembered: the address still carries the region
  }
}
