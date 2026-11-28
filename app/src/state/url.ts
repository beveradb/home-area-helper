/**
 * Shareable search URLs: `#s=<base64url(JSON)>`, compact and versioned.
 *   {v:2, c:"all"|"any", t:[{l, a:[lon,lat], m:{walk:20}, f:{overall:7}, r:fallbackMiles, x:maxMiles}], p:{...prefs}}
 * Legacy (2019) URLs carried raw JSON in the hash and are handled by legacy.ts.
 */

import type { LngLat, PropertyPrefs } from "@homearea/engine";
import { newTarget, type SearchState, type TargetDraft } from "./types";

interface V2 {
  v: 2;
  c: "all" | "any";
  t: { l: string; a: LngLat | null; m: Record<string, number>; f: Record<string, number>; r?: number; x?: number }[];
  p?: Partial<PropertyPrefs>;
}

const nonZero = (o: Record<string, number | undefined>) =>
  Object.fromEntries(Object.entries(o).filter(([, v]) => typeof v === "number" && v > 0)) as Record<string, number>;

export const MAX_MINUTES = 120;
export const MAX_FALLBACK_MILES = 30;
export const MAX_RADIUS_MILES = 100;
const clamp = (v: unknown, lo: number, hi: number): number | null => {
  const n = Number(v);
  return Number.isFinite(n) ? Math.min(hi, Math.max(lo, n)) : null;
};

/** Untrusted link input: keep only sane, bounded values (a link can't trigger a GB-wide search). */
function sanitiseModes(m: unknown): Record<string, number> {
  if (!m || typeof m !== "object") return {};
  const out: Record<string, number> = {};
  for (const [k, v] of Object.entries(m)) {
    const n = clamp(v, 0, MAX_MINUTES);
    if (n && /^[a-z]+$/.test(k)) out[k] = Math.round(n);
  }
  return out;
}

function sanitiseFilters(f: unknown): Record<string, number> {
  if (!f || typeof f !== "object") return {};
  const out: Record<string, number> = {};
  for (const [k, v] of Object.entries(f)) {
    const n = clamp(v, 0, 10);
    if (n && n > 1 && /^[a-z]+$/.test(k)) out[k] = Math.round(n);
  }
  return out;
}

function sanitiseAt(a: unknown, bbox?: [number, number, number, number]): LngLat | null {
  if (!Array.isArray(a) || a.length !== 2) return null;
  const [lon, lat] = a.map(Number);
  if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lon) > 180 || Math.abs(lat) > 90) return null;
  if (bbox && (lon < bbox[0] || lon > bbox[2] || lat < bbox[1] || lat > bbox[3])) return null;
  return [lon, lat];
}

function sanitisePrefs(p: unknown): PropertyPrefs {
  const o = (p && typeof p === "object" ? p : {}) as Record<string, unknown>;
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

export function encodeSearch(s: SearchState): string {
  const v: V2 = {
    v: 2,
    c: s.combine,
    t: s.targets.map((t) => ({
      l: t.label,
      a: t.at ? [Math.round(t.at[0] * 1e5) / 1e5, Math.round(t.at[1] * 1e5) / 1e5] : null,
      m: nonZero(t.modes),
      f: nonZero(t.filters),
      ...(t.fallbackMiles !== 1 ? { r: t.fallbackMiles } : {}),
      ...(t.maxMiles ? { x: t.maxMiles } : {}),
    })),
    p: s.prefs,
  };
  return `s=${b64urlEncode(JSON.stringify(v))}`;
}

export function decodeSearch(hash: string, bbox?: [number, number, number, number]): SearchState | null {
  const m = hash.replace(/^#/, "").match(/(?:^|&)s=([A-Za-z0-9_-]+)/);
  if (!m) return null;
  try {
    const v = JSON.parse(b64urlDecode(m[1])) as V2;
    if (v.v !== 2 || !Array.isArray(v.t)) return null;
    const targets: TargetDraft[] = v.t.slice(0, 6).map((t) =>
      newTarget({
        label: String(t.l ?? "").slice(0, 200),
        at: sanitiseAt(t.a, bbox),
        modes: sanitiseModes(t.m),
        filters: sanitiseFilters(t.f),
        fallbackMiles: clamp(t.r, 0.1, MAX_FALLBACK_MILES) ?? 1,
        maxMiles: clamp(t.x, 0, MAX_RADIUS_MILES) ?? 0,
      }),
    );
    if (!targets.length) return null;
    return { targets, combine: v.c === "any" ? "any" : "all", prefs: sanitisePrefs(v.p) };
  } catch {
    return null;
  }
}
