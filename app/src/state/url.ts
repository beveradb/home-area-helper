/**
 * Shareable search URLs: `#s=<base64url(JSON)>`, compact and versioned.
 *   {v:2, c:"all"|"any", t:[{l, a:[lon,lat], m:{walk:20}, f:{overall:7}, r:fallbackMiles, x:maxMiles}], p:{...prefs}}
 * Legacy (2019) URLs carried raw JSON in the hash and are handled by legacy.ts.
 */

import type { LngLat, PropertyPrefs } from "@homearea/engine";
import { DEFAULT_PREFS, newTarget, type SearchState, type TargetDraft } from "./types";

interface V2 {
  v: 2;
  c: "all" | "any";
  t: { l: string; a: LngLat | null; m: Record<string, number>; f: Record<string, number>; r?: number; x?: number }[];
  p?: Partial<PropertyPrefs>;
}

const nonZero = (o: Record<string, number | undefined>) =>
  Object.fromEntries(Object.entries(o).filter(([, v]) => typeof v === "number" && v > 0)) as Record<string, number>;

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

export function decodeSearch(hash: string): SearchState | null {
  const m = hash.replace(/^#/, "").match(/(?:^|&)s=([A-Za-z0-9_-]+)/);
  if (!m) return null;
  try {
    const v = JSON.parse(b64urlDecode(m[1])) as V2;
    if (v.v !== 2 || !Array.isArray(v.t)) return null;
    const targets: TargetDraft[] = v.t.map((t) =>
      newTarget({
        label: String(t.l ?? ""),
        at: Array.isArray(t.a) && t.a.length === 2 ? [Number(t.a[0]), Number(t.a[1])] : null,
        modes: nonZero(t.m ?? {}),
        filters: nonZero(t.f ?? {}),
        fallbackMiles: typeof t.r === "number" && t.r > 0 ? t.r : 1,
        maxMiles: typeof t.x === "number" && t.x > 0 ? t.x : 0,
      }),
    );
    return { targets, combine: v.c === "any" ? "any" : "all", prefs: { ...DEFAULT_PREFS, ...(v.p ?? {}) } };
  } catch {
    return null;
  }
}
