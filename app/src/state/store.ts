import type { Extent, Mode, Query, QueryResult, RegionManifest } from "@homearea/engine";
import { create } from "zustand";
import { nameAreas } from "../areaNames";
import { EXAMPLES } from "../examples";
import { Geocoder } from "../geocode";
import { DATA_URL } from "../config";
import { loadRegion } from "../data/region";
import { engineWorker } from "../worker/client";
import { parseLegacyHash } from "./legacy";
import { deleteSaved, loadSaved, type SavedSearch, saveSearch } from "./saved";
import { type AnySearch, type AreaDraft, DEFAULT_PREFS, MILE_M, newTarget, noFilters, normaliseSearch, type SearchState, type TargetDraft } from "./types";
import { type Phrases, t } from "../words";
import { decodeSearch, encodeSearch } from "./url";

export type Status = "idle" | "running" | "done" | "error";
export type View = "search" | "areas" | "saved";
/** How the first question was answered: one place to get to, several, or none. */
export type SearchKind = "one" | "many" | "none";
export type Sheet =
  | { kind: "target"; id: string }
  | { kind: "area" }
  | { kind: "neighbourhood" }
  | { kind: "homes"; index: number }
  | { kind: "why" }
  | { kind: "info" };
/**
 * Explanatory map layers. Ruled-out areas and reach are off unless asked for ("Why these
 * areas?"); the outline of where you chose to look is on, because it is the edge of the answer.
 */
export interface WhyLayers {
  excluded: boolean;
  reach: boolean;
  extent: boolean;
}
export interface Notice {
  text: string;
  undo?: () => void;
}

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
  view: View;
  /** the three first-visit questions; inactive once answered or when a search was loaded */
  wizard: { active: boolean; step: 1 | 2 | 3; kind: SearchKind | null };
  sheet: Sheet | null;
  /** selected area (index into the result) and where it was chosen, so the other side follows */
  selectedArea: { index: number; from: "map" | "list" } | null;
  areaNames: Record<number, string>;
  /** true once the names are real place names (they start as positions: "2 miles north of ...") */
  areasNamed: boolean;
  areaWalk: (number | null)[] | null;
  /** targets that may run on their fallback circle alone (they came from a link or save) */
  fallbackOk: Record<string, boolean>;
  activeTarget: string | null;
  /** indicator the neighbourhood choropleth is coloured by (null = hidden) */
  choropleth: string | null;
  why: WhyLayers;
  saved: SavedSearch[];
  notice: Notice | null;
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
  setWhy(patch: Partial<WhyLayers>): void;
  setFilters(f: SearchState["filters"]): void;
  setView(v: View): void;
  chooseKind(kind: SearchKind): void;
  wizardGo(step: 1 | 2 | 3): void;
  finishWizard(): void;
  loadExample(): Promise<void>;
  openSheet(s: Sheet | null): void;
  selectArea(index: number | null, from?: "map" | "list"): void;
  run(): Promise<void>;
  load(search: AnySearch, opts?: { run?: boolean }): Promise<void>;
  save(name: string): void;
  removeSaved(id: string): void;
  shareUrl(): string;
  clear(): void;
  removeSavedWithUndo(id: string): void;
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

/**
 * Ready to run without being asked: runnable, and no placed target is still waiting for a way
 * to travel (which would flash a meaningless one-mile circle while the user is mid-answer).
 */
export function readyToRun(s: SearchState, fallbackOk: Record<string, boolean> = {}): boolean {
  return canRun(s) && s.targets.every((t) => !t.at || fallbackOk[t.id] || Object.values(t.modes).some((m) => (m ?? 0) > 0));
}

/** True while the answer on screen is for an earlier version of the search (or there's none yet). */
export function isPending(s: AppState): boolean {
  return !!s.manifest && readyToRun(s.search, s.fallbackOk) && s.resultFor !== JSON.stringify(toQuery(s.search)) && s.status !== "error";
}

/** The first question's answer implied by a search (for searches loaded from links or saves). */
export function kindOf(s: SearchState): SearchKind {
  const placed = s.targets.filter((t) => t.at).length;
  return placed > 1 ? "many" : placed === 1 ? "one" : "none";
}

/** [w, s, e, n] of a multipolygon's outer rings (null when empty). */
function boundsOf(polys: number[][][][]): [number, number, number, number] | null {
  let w = Infinity;
  let s = Infinity;
  let e = -Infinity;
  let n = -Infinity;
  for (const p of polys)
    for (const [x, y] of p[0] ?? []) {
      if (x < w) w = x;
      if (x > e) e = x;
      if (y < s) s = y;
      if (y > n) n = y;
    }
  return Number.isFinite(w) ? [w, s, e, n] : null;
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

/** The phrases for the loaded region's locale (British until a region says otherwise). */
export const useWords = (): Phrases => t(useApp((s) => s.manifest?.locale));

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
    view: "search",
    wizard: { active: true, step: 1, kind: null },
    sheet: null,
    selectedArea: null,
    areaNames: {},
    areasNamed: false,
    areaWalk: null,
    fallbackOk: {},
    activeTarget: null,
    choropleth: null,
    why: { excluded: false, reach: false, extent: true },
    saved: [],
    notice: null,
    viewBBox: null,

    async init() {
      set({ saved: loadSaved(), regionError: null });
      try {
        const { manifest, base } = await loadRegion();
        set({ manifest, regionBase: base, geocoder: new Geocoder(base, undefined, { postcode: manifest.geocode.postcode, locale: manifest.locale }) });
        await engineWorker().init(base, manifest);
      } catch (e) {
        console.error(`Couldn't load map data from ${DATA_URL}`, e);
        set({ regionError: "The map data didn’t load. Check your connection and try again." });
        return;
      }
      const hash = location.hash;
      const v2 = decodeSearch(hash, get().manifest?.bbox);
      const legacy = v2 ? null : parseLegacyHash(hash);
      if (v2) await get().load(v2, { run: true });
      else if (legacy) {
        set({ notice: { text: "This link was made with the 2019 version of Home Area Helper. It's been converted; times are now measured as arriving by 9am." } });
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
    setWhy: (patch) => set({ why: { ...get().why, ...patch } }),
    setFilters: (filters) => mutate((s) => ({ ...s, filters })),
    setView: (view) => set({ view }),
    openSheet: (sheet) => set({ sheet }),
    selectArea: (index, from = "list") => set({ selectedArea: index === null ? null : { index, from } }),

    chooseKind(kind) {
      const s = get().search;
      const placed = s.targets.filter((t) => t.at);
      let targets = s.targets;
      let area = s.area;
      if (kind === "none") {
        targets = [newTarget()];
        area = area ?? { kind: "circle", label: "", at: null, miles: 3 };
      } else {
        const want = kind === "one" ? 1 : Math.max(2, placed.length);
        targets = [...(placed.length ? placed : s.targets)].slice(0, kind === "one" ? 1 : undefined);
        while (targets.length < want) targets = [...targets, newTarget()];
        // an area chosen for a search without a commute doesn't carry over unless it was placed
        if (area?.kind === "circle" && !area.at) area = null;
      }
      set({ search: { ...s, targets, area }, wizard: { active: true, step: 2, kind }, activeTarget: kind === "none" ? null : targets[0].id });
    },
    wizardGo: (step) => set({ wizard: { ...get().wizard, step } }),
    finishWizard: () => set({ wizard: { ...get().wizard, active: false }, view: "areas" }),
    async loadExample() {
      const ex = EXAMPLES[get().manifest?.id ?? ""];
      if (ex) await get().load(ex.search, { run: true });
    },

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
        const result = out.result;
        const origin = ranWith.targets.find((t) => t.at) ?? (ranWith.area?.kind === "circle" && ranWith.area.at ? ranWith.area : null);
        const place = origin?.at ? { label: origin.label || "your pin", at: origin.at } : null;
        const imperial = manifest.units === "imperial";
        // names first from position alone; the gazetteer and walkability fill in when they arrive
        set({
          status: "done",
          result,
          resultFor: key,
          selectedArea: null,
          areaWalk: null,
          areasNamed: false,
          areaNames: nameAreas(result.areas, result.result.coordinates, null, place, imperial),
        });
        history.replaceState(null, "", `#${encodeSearch(ranWith)}`);
        const bbox = boundsOf(result.result.coordinates);
        if (bbox)
          void get()
            .geocoder?.near(manifest.geocode.near, bbox)
            .then((places) => {
              if (places && seq === runSeq) set({ areasNamed: true, areaNames: nameAreas(result.areas, result.result.coordinates, places, place, imperial) });
            })
            .catch(() => undefined);
        if (manifest.walkability && result.parts)
          void engineWorker()
            .areaWalkability()
            .then((areaWalk) => {
              if (seq === runSeq) set({ areaWalk });
            })
            .catch(() => undefined);
      } else {
        // A search failing after the data was republished (old version pruned) looks like
        // "no roads here"; check before blaming the user's pin.
        const updated = await dataWasUpdated(get().manifest);
        if (seq !== runSeq) return; // a newer run (or "start again") has moved on since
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
      const loaded = { ...search, targets, area };
      set({
        search: loaded,
        result: null,
        resultFor: null,
        activeTarget: targets[0]?.id ?? null,
        fallbackOk: Object.fromEntries(targets.map((t) => [t.id, true])),
        wizard: { active: false, step: 1, kind: kindOf(loaded) },
        view: "areas",
        sheet: null,
      });
      if (unresolved.length)
        set({ notice: { text: `Couldn't find ${unresolved.map((u) => `“${u}”`).join(", ")}. Search for it again or tap the map to place it.` } });
      if (opts.run) await get().run();
    },

    save(name) {
      try {
        set({ saved: saveSearch(name || "Untitled search", get().search) });
      } catch (e) {
        set({ notice: { text: e instanceof Error ? e.message : "Couldn't save the search." } });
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
      const before = { search: get().search, wizard: get().wizard, view: get().view, fallbackOk: get().fallbackOk };
      const had = canRun(before.search);
      set({
        search: initialSearch(),
        result: null,
        resultFor: null,
        status: "idle",
        error: null,
        wizard: { active: true, step: 1, kind: null },
        view: "search",
        sheet: null,
        selectedArea: null,
        areaNames: {},
        areaWalk: null,
        fallbackOk: {},
        notice: had ? { text: "Search cleared.", undo: () => set({ ...before, notice: null }) } : null,
      });
      history.replaceState(null, "", location.pathname);
    },
    removeSavedWithUndo(id) {
      const gone = get().saved.find((s) => s.id === id);
      set({ saved: deleteSaved(id) });
      if (gone)
        set({
          notice: {
            text: `Deleted “${gone.name}”.`,
            undo: () => {
              try {
                set({ saved: saveSearch(gone.name, gone.search), notice: null });
              } catch {
                set({ notice: { text: "Couldn't restore the search." } });
              }
            },
          },
        });
    },
    dismissNotice: () => set({ notice: null }),
  };
});
