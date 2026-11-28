/** Saved searches in localStorage, including a one-time import of the 2019 app's saves. */

import { LEGACY_SAVED_KEY, readLegacySaved } from "./legacy";
import type { SearchState } from "./types";

export const SAVED_KEY = "homearea.saved.v2";
const IMPORTED_FLAG = "homearea.legacyImported";

export interface SavedSearch {
  id: string;
  name: string;
  savedAt: string;
  search: SearchState;
}

export function loadSaved(storage: Storage = localStorage): SavedSearch[] {
  let saved: SavedSearch[] = [];
  try {
    saved = JSON.parse(storage.getItem(SAVED_KEY) ?? "[]");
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
    storage.setItem(SAVED_KEY, JSON.stringify(saved));
    storage.setItem(IMPORTED_FLAG, "1");
  }
  return saved;
}

export function saveSearch(name: string, search: SearchState, storage: Storage = localStorage): SavedSearch[] {
  const list = loadSaved(storage);
  const item: SavedSearch = { id: `s${Date.now().toString(36)}`, name, savedAt: new Date().toISOString(), search };
  const next = [item, ...list];
  storage.setItem(SAVED_KEY, JSON.stringify(next));
  return next;
}

export function deleteSaved(id: string, storage: Storage = localStorage): SavedSearch[] {
  const next = loadSaved(storage).filter((s) => s.id !== id);
  storage.setItem(SAVED_KEY, JSON.stringify(next));
  return next;
}
