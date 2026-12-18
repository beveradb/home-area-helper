/**
 * Shareable search URLs: `#s=<base64url(JSON)>`, compact and versioned.
 *   v3: {v:3, c:"all"|"any", t:[{l, a:[lon,lat], m:{walk:20}, r:fallbackMiles, x:maxMiles, s:"cycle"|"drive" to the station}],
 *        f:{overall:7}, w:70, e:{k:"c", l, a, mi} | {k:"b", l, b:[w,s,e,n]}, p:{...prefs}}
 *        plus g:"us-sc", the region, on links for anywhere but Great Britain (a link without g
 *        means "gb", so Great Britain's links are what they always were).
 *   v2 (2026-11-28): filters per target, t[].f; decoded by merging them (strictest wins).
 * Legacy (2019) URLs carried raw JSON in the hash and are handled by legacy.ts.
 */

import { sanitiseMore } from "../homes/filters";
import { ALL_MODES, type LngLat, MAX_EXTENT_RADIUS_M, type PropertyPrefs } from "@homearea/engine";
import { DEFAULT_REGION } from "../config";
import { inRegion, type RegionExtent } from "../coords";
import { type AreaDraft, MILE_M, mergeTargetFilters, newTarget, type SearchState, snapWalk, stationRide, type TargetDraft } from "./types";

type LinkTarget = { l: string; a: LngLat | null; m: Record<string, number>; f?: Record<string, number>; r?: number; x?: number; s?: "cycle" | "drive" };
type LinkArea = { k: "c"; l: string; a: LngLat | null; mi: number } | { k: "b"; l: string; b: [number, number, number, number] };

interface Link {
  v: 2 | 3;
  g?: string;
  c: "all" | "any";
  t: LinkTarget[];
  f?: Record<string, number>;
  w?: number;
  e?: LinkArea;
  p?: Partial<PropertyPrefs>;
}

const nonZero = (o: Record<string, number | undefined>) =>
  Object.fromEntries(Object.entries(o).filter(([, v]) => typeof v === "number" && v > 0)) as Record<string, number>;

export const MAX_MINUTES = 120;
export const MAX_FALLBACK_MILES = 30;
export const MAX_RADIUS_MILES = 100;
export const MAX_AREA_MILES = Math.floor(MAX_EXTENT_RADIUS_M / MILE_M);
/** Links are written with numbers: anything else (a string, null, an array) is dropped, not coerced. */
const clamp = (v: unknown, lo: number, hi: number): number | null =>
  typeof v === "number" && Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : null;

const text = (v: unknown): string => (typeof v === "string" ? v.slice(0, 200) : "");
const isObject = (v: unknown): v is Record<string, unknown> => !!v && typeof v === "object" && !Array.isArray(v);

/**
 * Untrusted link input: keep only sane, bounded values (a link can't trigger a GB-wide search).
 * Only ways of travelling the app knows: "teleport" or "constructor" would reach the summary
 * and the engine as a mode.
 */
function sanitiseModes(m: unknown): Record<string, number> {
  if (!isObject(m)) return {};
  const out: Record<string, number> = {};
  for (const mode of ALL_MODES) {
    const n = Object.hasOwn(m, mode) ? clamp(m[mode], 0, MAX_MINUTES) : null;
    if (n && Math.round(n) > 0) out[mode] = Math.round(n);
  }
  return out;
}

/** `indicators`: the region's own; a filter on one it hasn't got would empty the map, with nothing on screen to undo it. */
function sanitiseFilters(f: unknown, indicators?: readonly string[]): Record<string, number> {
  if (!isObject(f)) return {};
  const out: Record<string, number> = {};
  for (const [k, v] of Object.entries(f)) {
    const n = clamp(v, 0, 10);
    if (n && n > 1 && /^[a-z]+$/.test(k) && !(k in Object.prototype) && (!indicators || indicators.includes(k))) out[k] = Math.round(n);
  }
  return out;
}

/** A place: a real point, and inside `region` (its box, and its area when it has one) when one is given. */
function sanitiseAt(a: unknown, region?: RegionExtent): LngLat | null {
  if (!Array.isArray(a) || a.length !== 2 || typeof a[0] !== "number" || typeof a[1] !== "number") return null;
  const [lon, lat] = a;
  if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lon) > 180 || Math.abs(lat) > 90) return null;
  if (region && !inRegion([lon, lat], region)) return null;
  return [lon, lat];
}

function sanitiseArea(e: unknown, region?: RegionExtent): AreaDraft | null {
  if (!isObject(e)) return null;
  const o = e;
  const label = text(o.l);
  if (o.k === "c") {
    const miles = clamp(o.mi, 0.1, MAX_AREA_MILES);
    return miles ? { kind: "circle", label, at: sanitiseAt(o.a, region), miles } : null;
  }
  if (o.k === "b" && Array.isArray(o.b) && o.b.length === 4) {
    // a map view is a rectangle: its corners are held to the region's box, not to its area (a
    // view of Charlotte's surroundings has corners outside North Carolina's ring)
    const box = region && { bbox: region.bbox };
    const sw = sanitiseAt([o.b[0], o.b[1]], box);
    const ne = sanitiseAt([o.b[2], o.b[3]], box);
    if (!sw || !ne || ne[0] <= sw[0] || ne[1] <= sw[1]) return null;
    return { kind: "bbox", label: label || "the map view", bbox: [sw[0], sw[1], ne[0], ne[1]] };
  }
  return null;
}

const r5 = (v: number) => Math.round(v * 1e5) / 1e5;

function sanitisePrefs(p: unknown): PropertyPrefs {
  const o = isObject(p) ? p : {};
  const more = sanitiseMore(o.more);
  const num = (v: unknown) => {
    const n = clamp(v, 0, 1e9);
    return n ? Math.round(n) : undefined;
  };
  return {
    channel: o.channel === "buy" ? "buy" : "rent",
    propertyType: o.propertyType === "flats" || o.propertyType === "houses" ? o.propertyType : "any",
    minBeds: num(o.minBeds),
    maxBeds: num(o.maxBeds),
    minPrice: num(o.minPrice),
    maxPrice: num(o.maxPrice),
    includeShared: o.includeShared === true,
    includeRetirement: o.includeRetirement === true,
    keywords: typeof o.keywords === "string" ? o.keywords.slice(0, 100) : undefined,
    ...(Object.keys(more).length ? { more } : {}),
  };
}

function b64urlEncode(s: string): string {
  const bytes = new TextEncoder().encode(s);
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function b64urlDecode(s: string): string {
  const b64 = s.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((s.length + 3) % 4);
  const bin = atob(b64);
  return new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0)));
}

/** `region` is written only when it isn't Great Britain. */
export function encodeSearch(s: SearchState, region?: string | null): string {
  const a = s.area;
  const v: Link = {
    v: 3,
    ...(region && region !== DEFAULT_REGION ? { g: region } : {}),
    c: s.combine,
    t: s.targets.map((t) => ({
      l: t.label,
      a: t.at ? [r5(t.at[0]), r5(t.at[1])] : null,
      m: nonZero(t.modes),
      ...(t.fallbackMiles !== 1 ? { r: t.fallbackMiles } : {}),
      ...(t.maxMiles ? { x: t.maxMiles } : {}),
      ...(stationRide(t) ? { s: stationRide(t)! } : {}),
    })),
    f: nonZero(s.filters.deprivation),
    ...(s.filters.walkability > 0 ? { w: s.filters.walkability } : {}),
    ...(a
      ? {
          e:
            a.kind === "circle"
              ? { k: "c" as const, l: a.label, a: a.at ? [r5(a.at[0]), r5(a.at[1])] : null, mi: a.miles }
              : { k: "b" as const, l: a.label, b: a.bbox.map(r5) as [number, number, number, number] },
        }
      : {}),
    p: s.prefs,
  };
  return `s=${b64urlEncode(JSON.stringify(v))}`;
}

function parseLink(hash: string): Link | null {
  const m = hash.replace(/^#/, "").match(/(?:^|&)s=([A-Za-z0-9_-]+)/);
  if (!m) return null;
  try {
    const v = JSON.parse(b64urlDecode(m[1])) as Link;
    return v && (v.v === 2 || v.v === 3) && Array.isArray(v.t) ? v : null;
  } catch {
    return null;
  }
}

/**
 * The region a share link is for: its `g`, or Great Britain when it has none (every link made
 * before regions). Null when the hash isn't a share link. Read this first: a link's places
 * are only kept if they fall inside its own region (`decodeSearch(hash, manifest)`).
 */
export function linkRegion(hash: string): string | null {
  const v = parseLink(hash);
  if (!v) return null;
  return typeof v.g === "string" && /^[a-z][a-z0-9-]{0,31}$/.test(v.g) ? v.g : DEFAULT_REGION;
}

/** The most places a search takes (the editor's own limit): a link with more keeps the first six. */
export const MAX_TARGETS = 6;

/**
 * The search in a share link, every value checked: null when it isn't one. `within`: the region
 * (its manifest, or just its box): places outside its box, or outside its area when it has one,
 * are dropped. `indicators`: the region's neighbourhood measures (filters on any other are dropped).
 */
export function decodeSearch(hash: string, within?: RegionExtent | [number, number, number, number], indicators?: readonly string[]): SearchState | null {
  const v = parseLink(hash);
  if (!v) return null;
  const region = Array.isArray(within) ? { bbox: within } : within;
  try {
    // a target that isn't an object is skipped, not the whole link
    const raw = (v.t as unknown[]).filter(isObject).slice(0, MAX_TARGETS) as LinkTarget[];
    const targets: TargetDraft[] = raw.map((t) =>
      newTarget({
        label: text(t.l),
        at: sanitiseAt(t.a, region),
        modes: sanitiseModes(t.m),
        fallbackMiles: clamp(t.r, 0.1, MAX_FALLBACK_MILES) ?? 1,
        maxMiles: clamp(t.x, 0, MAX_RADIUS_MILES) ?? 0,
        ...(t.s === "cycle" || t.s === "drive" ? { toStation: t.s } : {}),
      }),
    );
    const area = v.v === 3 ? sanitiseArea(v.e, region) : null;
    if (!targets.length && !area) return null;
    const deprivation = v.v === 2 ? mergeTargetFilters(raw.map((t) => sanitiseFilters(t.f, indicators))) : sanitiseFilters(v.f, indicators);
    const w = clamp(v.w, 0, 90) ?? 0;
    return {
      targets: targets.length ? targets : [newTarget()],
      combine: v.c === "any" ? "any" : "all",
      filters: { deprivation, walkability: snapWalk(w) },
      area,
      prefs: sanitisePrefs(v.p),
    };
  } catch {
    return null;
  }
}
