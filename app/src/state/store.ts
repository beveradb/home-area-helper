import type { Extent, Mode, Query, QueryResult, RegionManifest } from "@homearea/engine";
import { create } from "zustand";
import { Geocoder } from "../geocode";
import { DATA_URL } from "../config";
import { loadRegion } from "../data/region";
import { engineWorker } from "../worker/client";
import { parseLegacyHash } from "./legacy";
import { deleteSaved, loadSaved, type SavedSearch, saveSearch } from "./saved";
import { type AnySearch, type AreaDraft, DEFAULT_PREFS, MILE_M, newTarget, noFilters, normaliseSearch, type SearchState, type TargetDraft } from "./types";
import { decodeSearch, encodeSearch } from "./url";

export type Status = "idle" | "running" | "done" | "error";

export interface AppState {
  manifest: RegionManifest | null;
  regionBase: string | null;
  regionError: string | null;
  geocoder: Geocoder | null;
  search: SearchState;
  status: Status;
  result: QueryResult | null;
  error: string | null;
  /** search state the current result was computed from (to show "results are out of date") */
  resultFor: string | null;
  autoRun: boolean;
  activeTarget: string | null;
  /** indicator the neighbourhood choropleth is coloured by (null = hidden) */
  choropleth: string | null;
  hiddenLayers: Record<string, boolean>;
  saved: SavedSearch[];
  notice: string | null;
  /** the map's visible box [w, s, e, n], for "search the map view" */
  viewBBox: [number, number, number, number] | null;

  init(): Promise<void>;
  updateTarget(id: string, patch: Partial<TargetDraft>): void;
  setMode(id: string, mode: Mode, minutes: number): void;
  setFilter(indicator: string, min: number): void;
  setWalkability(min: number): void;
  setArea(area: AreaDraft | null): void;
  setViewBBox(b: [number, number, number, number]): void;
  addTarget(): void;
  removeTarget(id: string): void;
  setCombine(c: "all" | "any"): void;
  setPrefs(p: Partial<SearchState["prefs"]>): void;
  setActive(id: string | null): void;
  setChoropleth(id: string | null): void;
  toggleLayer(id: string): void;
  run(): Promise<void>;
  load(search: AnySearch, opts?: { run?: boolean }): Promise<void>;
  save(name: string): void;
  removeSaved(id: string): void;
  shareUrl(): string;
  clear(): void;
  dismissNotice(): void;
}

export function toExtent(a: AreaDraft | null): Extent | null {
  if (!a) return null;
  if (a.kind === "bbox") return { kind: "bbox", bbox: a.bbox, label: a.label || "the map view" };
  if (!a.at || !(a.miles > 0)) return null;
  return { kind: "circle", at: a.at, radiusM: a.miles * MILE_M, label: a.label || "the chosen area" };
}

export function toQuery(s: SearchState): Query {
  return {
    combine: s.combine,
    targets: s.targets
      .filter((t) => t.at)
      .map((t) => ({
        at: t.at!,
        label: t.label || "your target",
        modes: t.modes,
        fallbackRadiusM: Math.max(0.05, t.fallbackMiles) * MILE_M,
        maxRadiusM: t.maxMiles > 0 ? t.maxMiles * MILE_M : null,
      })),
    extent: toExtent(s.area),
    filters: { deprivation: s.filters.deprivation, ...(s.filters.walkability > 0 ? { walkability: s.filters.walkability } : {}) },
  };
}

/** Enough to run: a placed target, or an area to search. */
export function canRun(s: SearchState): boolean {
  return s.targets.some((t) => t.at) || toExtent(s.area) !== null;
}

const initialSearch = (): SearchState => ({ targets: [newTarget()], combine: "all", filters: noFilters(), area: null, prefs: { ...DEFAULT_PREFS } });

let runSeq = 0;

async function dataWasUpdated(manifest: RegionManifest | null): Promise<boolean> {
  if (!manifest) return false;
  try {
    const idx = await (await fetch(`${DATA_URL}/regions.json`, { cache: "no-cache" })).json();
    const live = idx.regions?.find((r: { id: string }) => r.id === manifest.id);
    return !!live && live.version !== manifest.version;
  } catch {
    return false;
  }
}

export const useApp = create<AppState>((set, get) => {
  const mutate = (fn: (s: SearchState) => SearchState) => set({ search: fn(get().search) });
  const mapTarget = (id: string, fn: (t: TargetDraft) => TargetDraft) =>
    mutate((s) => ({ ...s, targets: s.targets.map((t) => (t.id === id ? fn(t) : t)) }));

  return {
    manifest: null,
    regionBase: null,
    regionError: null,
    geocoder: null,
    search: initialSearch(),
    status: "idle",
    result: null,
    error: null,
    resultFor: null,
    autoRun: false,
    activeTarget: null,
    choropleth: null,
    hiddenLayers: {},
    saved: [],
    notice: null,
    viewBBox: null,

    async init() {
      set({ saved: loadSaved() });
      try {
        const { manifest, base } = await loadRegion();
        set({ manifest, regionBase: base, geocoder: new Geocoder(base) });
        await engineWorker().init(base, manifest);
      } catch (e) {
        set({ regionError: `Couldn't load map data from ${DATA_URL}. ${e instanceof Error ? e.message : ""}`.trim() });
        return;
      }
      const hash = location.hash;
      const v2 = decodeSearch(hash, get().manifest?.bbox);
      const legacy = v2 ? null : parseLegacyHash(hash);
      if (v2) await get().load(v2, { run: true });
      else if (legacy) {
        set({ notice: "This link was made with the 2019 version of Home Area Helper. It's been converted; times are now measured as arriving by 9am." });
        await get().load(legacy, { run: true });
      }
    },

    updateTarget: (id, patch) => mapTarget(id, (t) => ({ ...t, ...patch })),
    setMode: (id, mode, minutes) => mapTarget(id, (t) => ({ ...t, modes: { ...t.modes, [mode]: minutes } })),
    setFilter: (ind, min) => mutate((s) => ({ ...s, filters: { ...s.filters, deprivation: { ...s.filters.deprivation, [ind]: min } } })),
    setWalkability: (min) => mutate((s) => ({ ...s, filters: { ...s.filters, walkability: min } })),
    setArea: (area) => mutate((s) => ({ ...s, area })),
    setViewBBox: (viewBBox) => set({ viewBBox }),
    addTarget: () => {
      const t = newTarget();
      mutate((s) => ({ ...s, targets: [...s.targets, t] }));
      set({ activeTarget: t.id });
    },
    removeTarget: (id) => mutate((s) => ({ ...s, targets: s.targets.length > 1 ? s.targets.filter((t) => t.id !== id) : [newTarget()] })),
    setCombine: (combine) => mutate((s) => ({ ...s, combine })),
    setPrefs: (p) => mutate((s) => ({ ...s, prefs: { ...s.prefs, ...p } })),
    setActive: (activeTarget) => set({ activeTarget }),
    setChoropleth: (choropleth) => set({ choropleth }),
    toggleLayer: (id) => set({ hiddenLayers: { ...get().hiddenLayers, [id]: !get().hiddenLayers[id] } }),

    async run() {
      const { search, manifest } = get();
      if (!manifest) return;
      const q = toQuery(search);
      if (!canRun(search)) {
        set({ status: "error", error: "Pick a place you need to get to (search for it, or click the map), or choose an area to search." });
        return;
      }
      const seq = ++runSeq;
      const key = JSON.stringify(q);
      const ranWith = search;
      set({ status: "running", error: null });
      const out = await engineWorker().run(q);
      if (seq !== runSeq) return; // a newer run superseded this one
      if (out.ok && out.result) {
        set({ status: "done", result: out.result, resultFor: key, autoRun: true });
        history.replaceState(null, "", `#${encodeSearch(ranWith)}`);
      } else {
        // A search failing after the data was republished (old version pruned) looks like
        // "no roads here"; check before blaming the user's pin.
        const updated = await dataWasUpdated(get().manifest);
        set({
          status: "error",
          error: updated
            ? "The map data has been updated since this page loaded. Reload the page to use the new data."
            : out.error ?? "Something went wrong running the search.",
        });
      }
    },

    async load(raw, opts = {}) {
      const search = normaliseSearch(raw);
      const geo = get().geocoder;
      const unresolved: string[] = [];
      let area = search.area;
      if (area?.kind === "circle" && !area.at && area.label && geo) {
        const r = await geo.resolve(area.label);
        if (r) area = { ...area, at: r.at };
        else unresolved.push(area.label);
      }
      const targets = await Promise.all(
        search.targets.map(async (t) => {
          if (t.at || !t.label || !geo) return t;
          const r = await geo.resolve(t.label);
          if (!r) unresolved.push(t.label);
          return r ? { ...t, at: r.at } : t;
        }),
      );
      set({ search: { ...search, targets, area }, result: null, resultFor: null, activeTarget: targets[0]?.id ?? null });
      if (unresolved.length)
        set({ notice: `Couldn't find ${unresolved.map((u) => `“${u}”`).join(", ")}. Search for it again or click the map to place it.` });
      if (opts.run) await get().run();
    },

    save(name) {
      try {
        set({ saved: saveSearch(name || "Untitled search", get().search) });
      } catch (e) {
        set({ notice: e instanceof Error ? e.message : "Couldn't save the search." });
      }
    },
    removeSaved(id) {
      set({ saved: deleteSaved(id) });
    },
    shareUrl() {
      return `${location.origin}${location.pathname}#${encodeSearch(get().search)}`;
    },
    clear() {
      runSeq++;
      set({ search: initialSearch(), result: null, resultFor: null, status: "idle", error: null, autoRun: false });
      history.replaceState(null, "", location.pathname);
    },
    dismissNotice: () => set({ notice: null }),
  };
});
