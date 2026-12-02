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

/** The place a 2019 target names: text (or a number, like a ZIP), never "[object Object]". */
const placeText = (v: unknown): string => (typeof v === "string" || typeof v === "number" ? String(v).trim() : "");

export function legacyToSearch(raw: LegacySearch): SearchState | null {
  const list = Array.isArray(raw) ? raw : raw?.targets;
  if (!Array.isArray(list) || !list.length) return null;
  const targets = list
    .slice(0, 6)
    .filter((t) => t && typeof t === "object" && !Array.isArray(t) && placeText(t.target))
    .map((t) => {
      // rounded, as the app offers them: a time that rounds to 0 is off, and a decile below 2 is no filter
      const modes: Record<string, number> = {};
      for (const [k, m] of Object.entries(MODE_KEYS)) if (Math.round(num(t[k])) > 0) modes[m] = Math.min(120, Math.round(num(t[k])));
      const filters: Record<string, number> = {};
      for (const [k, f] of Object.entries(FILTER_KEYS)) if (Math.round(num(t[k])) >= 2) filters[f] = Math.min(10, Math.round(num(t[k])));
      return {
        ...newTarget({
        label: placeText(t.target).slice(0, 200),
        at: null, // geocoded on load
        modes,
        fallbackMiles: num(t.fallbackradius) > 0 ? Math.min(30, Math.max(0.1, num(t.fallbackradius))) : 1,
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
      // shown as text: a name or date that isn't a string (hand-edited storage) would break the list
      const named = !Array.isArray(s) && typeof s.name === "string" && s.name.trim() ? s.name.slice(0, 200) : `Search #${i + 1} (2019 app)`;
      return [{ name: named, savedAt: !Array.isArray(s) && typeof s.saved_date === "string" ? s.saved_date : undefined, search }];
    });
  } catch {
    return [];
  }
}
