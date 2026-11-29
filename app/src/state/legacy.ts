/**
 * Importing searches made with the 2019 app: share URLs of the form `/#<url-encoded JSON>` and
 * saved searches in localStorage["hah_saved_searches"]. Values were strings ("20", "1."),
 * radii in miles, and targets were free-text addresses (geocoded again on load).
 */

import { DEFAULT_PREFS, newTarget, normaliseSearch, type SearchState } from "./types";

type LegacyTarget = Record<string, string | number>;
type LegacySearch = { saved_date?: string; name?: string; targets: LegacyTarget[] } | LegacyTarget[];

const MODE_KEYS: Record<string, string> = { walking: "walk", cycling: "cycle", bus: "bus", coach: "coach", train: "train", driving: "drive" };
const FILTER_KEYS: Record<string, string> = {
  deprivation: "overall",
  income: "income",
  crime: "crime",
  health: "health",
  education: "education",
  services: "access",
  environment: "environment",
};

const num = (v: unknown): number => {
  const n = parseFloat(String(v ?? "0"));
  return Number.isFinite(n) ? n : 0;
};

export function legacyToSearch(raw: LegacySearch): SearchState | null {
  const list = Array.isArray(raw) ? raw : raw?.targets;
  if (!Array.isArray(list) || !list.length) return null;
  const targets = list
    .slice(0, 6)
    .filter((t) => t && typeof t === "object" && String(t.target ?? "").trim())
    .map((t) => {
      const modes: Record<string, number> = {};
      for (const [k, m] of Object.entries(MODE_KEYS)) if (num(t[k]) > 0) modes[m] = Math.min(120, Math.round(num(t[k])));
      const filters: Record<string, number> = {};
      for (const [k, f] of Object.entries(FILTER_KEYS)) if (num(t[k]) > 0) filters[f] = Math.min(10, Math.round(num(t[k])));
      return {
        ...newTarget({
        label: String(t.target).trim().slice(0, 200),
        at: null, // geocoded on load
        modes,
        fallbackMiles: num(t.fallbackradius) > 0 ? Math.min(30, num(t.fallbackradius)) : 1,
        maxMiles: num(t.maxradius) > 0 ? Math.min(100, num(t.maxradius)) : 0,
        }),
        filters,
      };
    });
  if (!targets.length) return null;
  // The 2019 app combined targets with OR; keep that behaviour for imported searches.
  return normaliseSearch({ targets, combine: "any", prefs: { ...DEFAULT_PREFS } });
}

/** `#%7B%22saved_date%22...` or `#{"targets":...}` */
export function parseLegacyHash(hash: string): SearchState | null {
  const body = hash.replace(/^#/, "");
  if (!body || body.startsWith("s=")) return null;
  try {
    const decoded = decodeURIComponent(body);
    if (!/^[[{]/.test(decoded)) return null;
    return legacyToSearch(JSON.parse(decoded));
  } catch {
    return null;
  }
}

export const LEGACY_SAVED_KEY = "hah_saved_searches";

export function readLegacySaved(storage: Storage): { name: string; savedAt?: string; search: SearchState }[] {
  try {
    const raw = JSON.parse(storage.getItem(LEGACY_SAVED_KEY) ?? "[]") as LegacySearch[];
    return raw.flatMap((s, i) => {
      const search = legacyToSearch(s);
      if (!search) return [];
      const named = !Array.isArray(s) && s.name ? s.name : `Search #${i + 1} (2019 app)`;
      return [{ name: named, savedAt: Array.isArray(s) ? undefined : s.saved_date, search }];
    });
  } catch {
    return [];
  }
}
