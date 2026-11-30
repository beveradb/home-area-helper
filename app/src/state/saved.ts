/**
 * Saved searches in localStorage, including a one-time import of the 2019 app's saves. Each
 * belongs to a region; those saved before regions existed are Great Britain's.
 */

import { DEFAULT_REGION } from "../config";
import { LEGACY_SAVED_KEY, readLegacySaved } from "./legacy";
import { type AnySearch, normaliseSearch, type SearchState } from "./types";

export const SAVED_KEY = "homearea.saved.v2";
const IMPORTED_FLAG = "homearea.legacyImported";

export interface SavedSearch {
  id: string;
  name: string;
  savedAt: string;
  /** region id */
  region: string;
  search: SearchState;
}

/** localStorage can throw (Safari with storage blocked, quota): saving is best-effort. */
function safely<T>(fn: () => T, fallback: T): T {
  try {
    return fn();
  } catch {
    return fallback;
  }
}

export function loadSaved(storage?: Storage): SavedSearch[] {
  return safely(() => loadSavedUnsafe(storage ?? localStorage), []);
}

function loadSavedUnsafe(storage: Storage): SavedSearch[] {
  let saved: SavedSearch[] = [];
  try {
    const raw = JSON.parse(storage.getItem(SAVED_KEY) ?? "[]") as (Omit<SavedSearch, "search" | "region"> & { search: AnySearch; region?: string })[];
    // searches saved before filters became search-wide carry them per target
    saved = (Array.isArray(raw) ? raw : []).flatMap((s) => {
      try {
        if (!s?.search || !Array.isArray(s.search.targets)) return [];
        return [{ ...s, region: typeof s.region === "string" && s.region ? s.region : DEFAULT_REGION, search: normaliseSearch({ ...s.search, targets: s.search.targets.filter((t) => t && typeof t === "object") }) }];
      } catch {
        return []; // one malformed entry mustn't hide (and then overwrite) the others
      }
    });
  } catch {
    saved = [];
  }
  if (!storage.getItem(IMPORTED_FLAG) && storage.getItem(LEGACY_SAVED_KEY)) {
    const legacy = readLegacySaved(storage).map((l, i) => ({
      id: `legacy-${i}`,
      name: l.name,
      savedAt: l.savedAt ?? "2019-01-01T00:00:00Z",
      region: DEFAULT_REGION,
      search: l.search,
    }));
    saved = [...saved, ...legacy];
    try {
      storage.setItem(SAVED_KEY, JSON.stringify(saved));
      storage.setItem(IMPORTED_FLAG, "1");
    } catch {
      // can't persist the import (quota): still show everything we read, and retry next time
    }
  }
  return saved;
}

export function saveSearch(name: string, search: SearchState, region: string = DEFAULT_REGION, storage?: Storage): SavedSearch[] {
  const list = loadSaved(storage);
  const item: SavedSearch = { id: `s${Date.now().toString(36)}${list.length.toString(36)}`, name, savedAt: new Date().toISOString(), region, search };
  const next = [item, ...list];
  const ok = safely(() => ((storage ?? localStorage).setItem(SAVED_KEY, JSON.stringify(next)), true), false);
  if (!ok) throw new Error("Your browser isn't letting this site save anything, so the search couldn't be saved. Use “Copy link” instead.");
  return next;
}

export function deleteSaved(id: string, storage?: Storage): SavedSearch[] {
  const next = loadSaved(storage).filter((s) => s.id !== id);
  safely(() => (storage ?? localStorage).setItem(SAVED_KEY, JSON.stringify(next)), undefined);
  return next;
}
