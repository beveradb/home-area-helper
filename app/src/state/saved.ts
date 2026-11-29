/** Saved searches in localStorage, including a one-time import of the 2019 app's saves. */

import { LEGACY_SAVED_KEY, readLegacySaved } from "./legacy";
import { type AnySearch, normaliseSearch, type SearchState } from "./types";

export const SAVED_KEY = "homearea.saved.v2";
const IMPORTED_FLAG = "homearea.legacyImported";

export interface SavedSearch {
  id: string;
  name: string;
  savedAt: string;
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
    const raw = JSON.parse(storage.getItem(SAVED_KEY) ?? "[]") as (Omit<SavedSearch, "search"> & { search: AnySearch })[];
    // searches saved before filters became search-wide carry them per target
    saved = (Array.isArray(raw) ? raw : []).flatMap((s) => {
      try {
        if (!s?.search || !Array.isArray(s.search.targets)) return [];
        return [{ ...s, search: normaliseSearch({ ...s.search, targets: s.search.targets.filter((t) => t && typeof t === "object") }) }];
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

export function saveSearch(name: string, search: SearchState, storage?: Storage): SavedSearch[] {
  const list = loadSaved(storage);
  const item: SavedSearch = { id: `s${Date.now().toString(36)}`, name, savedAt: new Date().toISOString(), search };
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
