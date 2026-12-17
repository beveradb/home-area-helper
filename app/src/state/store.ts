import type { Extent, LngLat, Mode, PointFacts, Query, QueryResult, RegionManifest } from "@homearea/engine";
import { create } from "zustand";
import { nameAreas, townsIn } from "../areaNames";
import { exampleFor } from "../examples";
import { geocoderFor, type Geocoder } from "../geocode";
import { DATA_URL, DEFAULT_REGION } from "../config";
import { decideRegion, isCitiesPath, loadIndex, startLevel, loadManifest, pathFor, type RegionEntry, regionFromPath, rememberedRegion, rememberRegion, rememberRegionIfUnset } from "../data/region";
import { engineWorker } from "../worker/client";
import { parseLegacyHash } from "./legacy";
import { deleteSaved, loadSaved, type SavedSearch, saveSearch } from "./saved";
import { type AnySearch, type AreaDraft, DEFAULT_PREFS, MILE_M, newTarget, noFilters, normaliseSearch, type SearchState, type TargetDraft, stationRide } from "./types";
import { type Phrases, t } from "../words";
import { decodeSearch, encodeSearch, linkRegion } from "./url";
import { track } from "../analytics";

export type Status = "idle" | "running" | "done" | "error";
export type View = "search" | "areas" | "saved" | "cities";
/** How the first question was answered: one place to get to, several, or none. */
export type SearchKind = "one" | "many" | "none";
export type Sheet =
  | { kind: "target"; id: string }
  | { kind: "area" }
  | { kind: "neighbourhood" }
  | { kind: "homes"; index: number }
  | { kind: "why" }
  /** How this works; `back`: where closing it returns, when it was opened from another sheet (the explainer's sources) */
  | { kind: "info"; back?: Sheet }
  | { kind: "check" }
  /** "How the scores are made"; closing it returns to `back` (How this works, the neighbourhood sheet) */
  | { kind: "method"; back?: Sheet }
  /** "Report a problem" (feedback/): where it was opened, what was happening, search contents it may offer to include; closing returns to `back` */
  | { kind: "feedback"; page: "info" | "about" | "homes" | "why" | "search" | "areas"; start?: "broken" | "idea" | "other"; doing?: string; offer?: { query?: string; detail?: string }; back?: Sheet };

/** A spot on the map being checked against the search ("why not here?"). */
export interface PointCheck {
  at: LngLat;
  /** what was searched for, when it came from the search box */
  label?: string;
  /** for a tapped spot: the nearest named place ("Near Five Points") */
  place?: string;
  /** null while it's worked out */
  facts: PointFacts | null;
  error?: string;
}
/**
 * Explanatory map layers, drawn only while "Why these areas?" is open: what was ruled out, how
 * far each way of travelling reaches, and the edge of where you chose to look. Opening the sheet
 * turns them all on; closing it leaves the answer (and the edge of the search, which is the edge
 * of the answer).
 */
export interface WhyLayers {
  excluded: boolean;
  extent: boolean;
  /** reach shapes switched off, by reachKey(target, mode) */
  hiddenReach: string[];
}
export const reachKey = (target: number, mode: string): string => `${target}:${mode}`;
export const allWhyLayers = (): WhyLayers => ({ excluded: true, extent: true, hiddenReach: [] });
export interface Notice {
  text: string;
  undo?: () => void | Promise<void>;
}

/** The first-visit questions. `region` is set when "Where are you looking?" is one of them. */
export interface Wizard {
  active: boolean;
  step: 1 | 2 | 3;
  kind: SearchKind | null;
  region?: boolean;
}

export interface AppState {
  /** the regions that are published (null until the catalogue has loaded) */
  regions: RegionEntry[] | null;
  /** the region loaded, or being loaded */
  regionId: string | null;
  /**
   * "Where are you looking?" is on screen: on a first visit with several regions and nothing
   * to decide between them, or because the person asked to change. `view` is where to return
   * to if they keep the region they have.
   */
  regionAsk: { from: "first" | "change"; view: View } | null;
  /** true until we know whether the question has to be asked (the catalogue is loading) */
  regionPending: boolean;
  /** the region a row or a shape of "Where are you looking?" is pointed at (the list and the overview map light up together) */
  regionHover: string | null;
  /** "Where are you looking?": null for the countries, or the country whose regions are shown */
  regionLevel: string | null;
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
  wizard: Wizard;
  sheet: Sheet | null;
  /** selected area (index into the result) and where it was chosen, so the other side follows */
  selectedArea: { index: number; from: "map" | "list" } | null;
  areaNames: Record<number, string>;
  /** a huge area's biggest towns, for its card ("Includes Lisburn, Bangor and Newtownards") */
  areaTowns: Record<number, string[]>;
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
  /** Show "Where are you looking?" (from the info sheet, the back arrow, or a region that failed). */
  askRegion(): void;
  /** Show the countries (null) or one country's regions, in the list and on the overview map. */
  setRegionLevel(level: string | null): void;
  /** Answer it. A different region clears the search (with Undo); the same one changes nothing. */
  chooseRegion(id: string): Promise<void>;
  /**
   * Switch region and use a place found there: as the first place to get to, or as the town
   * to look around. Used when a search finds the place in another region.
   */
  moveToRegion(id: string, place: { label: string; at: LngLat }, role: "target" | "area"): Promise<void>;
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
  /** "See an example first" before a region is chosen: enters that region, then shows its example */
  showExample(regionId: string): Promise<void>;
  openSheet(s: Sheet | null): void;
  selectArea(index: number | null, from?: "map" | "list"): void;
  /** the spot being checked, shown with a pin and the "Why not here?" sheet */
  check: PointCheck | null;
  checkPoint(at: LngLat, label?: string): Promise<void>;
  run(): Promise<void>;
  load(search: AnySearch, opts?: { run?: boolean; undoable?: boolean }): Promise<void>;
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

/** The search the shown answer was worked out for (the current one until the first answer). */
export function resultQuery(s: Pick<AppState, "resultFor" | "search">): Query {
  if (s.resultFor)
    try {
      return JSON.parse(s.resultFor) as Query;
    } catch {
      // fall through to the current search
    }
  return toQuery(s.search);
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
        ...(stationRide(t) ? { toStation: stationRide(t)! } : {}),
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
let regionSeq = 0;

/** A share link or a 2019 link in the address: the region it means (null when there's neither). */
function regionOfLink(hash: string): string | null {
  return linkRegion(hash) ?? (parseLegacyHash(hash) ? DEFAULT_REGION : null);
}

/** Nothing in the address or in memory says which region: the catalogue decides whether to ask. */
function mustWaitToKnow(): boolean {
  if (typeof location === "undefined") return false;
  return !regionOfLink(location.hash) && !regionFromPath(location.pathname) && !rememberedRegion();
}

/**
 * The region the address names (/gb, /us/sc), known before the list of regions loads, so the first
 * screen can say it from the start, as the region's pre-rendered page does. Null when the address
 * names none, or a share link names another.
 */
export function addressRegion(): string | null {
  if (typeof location === "undefined") return null;
  const path = regionFromPath(location.pathname);
  const link = regionOfLink(location.hash);
  return path && (!link || link === path) ? path : null;
}

/**
 * The region to name on the first screen before its data has loaded: the address's, while no
 * region has been decided yet or the decided one is the address's. Null once the data is in, and
 * while another region loads (a region change, an Undo: the address still names the old one).
 */
export function earlyRegion(s: Pick<AppState, "manifest" | "regionError" | "regionId">): string | null {
  if (s.manifest || s.regionError) return null;
  const a = addressRegion();
  return a && (!s.regionId || s.regionId === a) ? a : null;
}

/** How far through the first-visit questions: null when they aren't on screen. */
export function stepCount(s: Pick<AppState, "wizard" | "view" | "regionAsk">): { n: number; of: number } | null {
  if (!s.wizard.active || s.view !== "search") return null;
  const extra = s.wizard.region ? 1 : 0;
  return { n: s.regionAsk ? 1 : s.wizard.step + extra, of: 3 + extra };
}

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

  const blank = () => ({
    search: initialSearch(),
    result: null,
    resultFor: null,
    status: "idle" as Status,
    error: null,
    sheet: null,
    check: null,
    selectedArea: null,
    areaNames: {},
    areaTowns: {},
    areaWalk: null,
    fallbackOk: {},
  });

  /** Load a region's data and make it the one on screen. False (with `regionError` set) when it fails. */
  const enterRegion = async (id: string): Promise<boolean> => {
    const seq = ++regionSeq;
    const entry = get().regions?.find((r) => r.id === id) ?? get().regions?.[0];
    if (!entry) return false;
    set({ regionId: entry.id, manifest: null, regionBase: null, geocoder: null, regionError: null, choropleth: null, viewBBox: null });
    try {
      const { manifest, base } = await loadManifest(entry);
      if (seq !== regionSeq) return false; // another region was chosen meanwhile
      await engineWorker().init(base, manifest);
      if (seq !== regionSeq) return false;
      set({ manifest, regionBase: base, geocoder: geocoderFor(manifest, base) });
      document.documentElement.lang = manifest.locale ?? "en-GB";
    } catch (e) {
      if (seq !== regionSeq) return false;
      console.error(`Couldn't load map data for ${entry.id} from ${DATA_URL}`, e);
      set({ regionError: "The map data didn’t load. Check your connection and try again." });
      track("error", "data-load");
      return false;
    }
    // the address names the region (no reload), keeping any search in it
    const path = pathFor(entry.id);
    // (an address that names the region's towns keeps them: App opens them once this is done)
    if (path && location.pathname !== path && !(isCitiesPath(location.pathname) && regionFromPath(location.pathname) === entry.id)) history.replaceState(null, "", `${path}${location.search}${location.hash}`);
    return true;
  };

  return {
    regions: null,
    regionId: null,
    regionAsk: null,
    regionHover: null,
    regionLevel: null,
    regionPending: mustWaitToKnow(),
    manifest: null,
    regionBase: null,
    regionError: null,
    geocoder: null,
    check: null,
    search: initialSearch(),
    status: "idle",
    result: null,
    error: null,
    resultFor: null,
    // an address that names the towns shows them from the start, not the first question on the way
    view: typeof location !== "undefined" && isCitiesPath(location.pathname) ? "cities" : "search",
    wizard: { active: true, step: 1, kind: null },
    sheet: null,
    selectedArea: null,
    areaNames: {},
    areaTowns: {},
    areasNamed: false,
    areaWalk: null,
    fallbackOk: {},
    activeTarget: null,
    choropleth: null,
    why: allWhyLayers(),
    saved: [],
    notice: null,
    viewBBox: null,

    async init() {
      set({ saved: loadSaved(), regionError: null });
      let regions: RegionEntry[];
      try {
        regions = await loadIndex();
      } catch (e) {
        console.error(`Couldn't load the list of regions from ${DATA_URL}`, e);
        set({ regionPending: false, regionError: "The map data didn’t load. Check your connection and try again." });
        track("error", "data-load");
        return;
      }
      const hash = location.hash;
      const path = regionFromPath(location.pathname);
      const id = decideRegion(regions, { link: regionOfLink(hash), path, remembered: rememberedRegion() });
      set({ regions, regionPending: false, ...(get().view === "cities" && id !== path ? { view: "search" as const } : {}) });
      if (!id) {
        // nothing decides it and there's a choice: ask, as the first of four questions
        set({ regionAsk: { from: "first", view: "search" }, regionLevel: null, wizard: { ...get().wizard, region: true } });
        return;
      }
      // an address someone typed or followed is a choice; opening a shared link isn't
      if (id === path) rememberRegion(id);
      if (!(await enterRegion(id))) return;
      // the link's places are read against its own region's box, now that it's loaded
      const m = get().manifest;
      const v2 = decodeSearch(hash, m ?? undefined, m?.zones.indicators.map((i) => i.id));
      const legacy = v2 ? null : parseLegacyHash(hash);
      if (v2 || legacy) track("link-opened", get().regionId);
      if (v2) await get().load(v2, { run: true });
      else if (legacy) {
        set({ notice: { text: "This link was made with the 2019 version of Home Area Helper. It's been converted; times are now measured as arriving by 9am." } });
        await get().load(legacy, { run: true });
      }
    },

    askRegion() {
      const s = get();
      set({
        regionAsk: { from: s.manifest ? "change" : "first", view: s.view },
        regionHover: null,
        // changing from a state: its country's states, with it among them
        regionLevel: s.manifest ? startLevel(s.regionId) : s.regionLevel,
        view: "search",
        sheet: null,
        regionError: null,
        // asked during the first-visit questions, it counts as one of them
        wizard: s.wizard.active ? { ...s.wizard, region: true } : s.wizard,
      });
    },

    setRegionLevel(level) {
      set({ regionLevel: level, regionHover: null });
    },

    async chooseRegion(id) {
      const s = get();
      rememberRegion(id);
      track("region", id);
      if (s.manifest && s.regionId === id) {
        set({ regionAsk: null, view: s.regionAsk?.view ?? s.view });
        return;
      }
      // what Undo puts back: the region that was showing, and the search in it
      const before = s.manifest && s.regionId ? { regionId: s.regionId, search: s.search, wizard: s.wizard, view: s.regionAsk?.view ?? s.view, fallbackOk: s.fallbackOk } : null;
      const had = !!before && canRun(before.search);
      runSeq++;
      set({ ...blank(), regionAsk: null, notice: null, view: "search", wizard: { active: true, step: 1, kind: null, region: true } });
      history.replaceState(null, "", location.pathname); // the old region's search leaves the address
      await enterRegion(id);
      if (before && had)
        set({
          notice: {
            text: "Search cleared.",
            undo: async () => {
              const { regionId, ...rest } = before;
              set({ notice: null });
              rememberRegion(regionId);
              runSeq++;
              set({ ...blank(), regionAsk: null, view: before.view });
              if (await enterRegion(regionId)) set(rest); // the search runs again by itself
            },
          },
        });
    },

    async moveToRegion(id, place, role) {
      const before = get();
      const kind = before.wizard.kind;
      // what the person meant carries over: how they'd travel, how far around, how walkable.
      // Deprivation measures differ by region, so those start again.
      const firstTarget = before.search.targets[0];
      const modes = firstTarget?.modes;
      const miles = before.search.area?.kind === "circle" ? before.search.area.miles : 3;
      const walkability = before.search.filters.walkability;
      await get().chooseRegion(id);
      const s = get();
      if (s.regionId !== id || !s.manifest) return;
      if (role === "area") {
        s.chooseKind("none");
        s.setArea({ kind: "circle", label: place.label, at: place.at, miles });
      } else {
        s.chooseKind(kind === "many" ? "many" : "one");
        const first = get().search.targets[0];
        const usable = Object.fromEntries(Object.entries(modes ?? {}).filter(([m]) => s.manifest?.modes[m as Mode]?.enabled));
        get().updateTarget(first.id, { label: place.label, at: place.at, ...(Object.keys(usable).length ? { modes: usable } : {}) });
      }
      if (walkability && s.manifest.walkability) get().setWalkability(walkability);
      const name = s.regions?.find((r) => r.id === id)?.name ?? s.manifest.name;
      const notice = get().notice;
      set({ notice: { text: `Now looking in ${name}.`, ...(notice?.undo ? { undo: notice.undo } : {}) } });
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
    removeTarget: (id) => {
      const targets = get().search.targets;
      const at = targets.findIndex((t) => t.id === id);
      const gone = targets[at];
      const last = targets.length === 1;
      mutate((s) => ({ ...s, targets: s.targets.length > 1 ? s.targets.filter((t) => t.id !== id) : [newTarget()] }));
      // a place that was chosen took some finding: taking it out can be undone, and Undo puts back
      // only that place, so whatever was changed since stays changed
      if (gone?.at)
        set({
          notice: {
            text: `Removed ${gone.label || "the place"}.`,
            undo: () => {
              const now = get().search.targets;
              const blank = last && now.length === 1 && !now[0].at;
              const back = blank ? [gone] : [...now.slice(0, at), gone, ...now.slice(at)];
              set({ search: { ...get().search, targets: back }, notice: null });
            },
          },
        });
    },
    setCombine: (combine) => mutate((s) => ({ ...s, combine })),
    setPrefs: (p) => mutate((s) => ({ ...s, prefs: { ...s.prefs, ...p } })),
    setActive: (activeTarget) => set({ activeTarget }),
    setChoropleth: (choropleth) => set({ choropleth }),
    setWhy: (patch) => set({ why: { ...get().why, ...patch } }),
    setFilters: (filters) => mutate((s) => ({ ...s, filters })),
    // leaving Search while "Where are you looking?" is up to change region means not changing it
    setView: (view) => {
      const { regionId, manifest, search, resultFor } = get();
      const path = regionId && pathFor(regionId);
      // City Finder has an address of its own: leaving it puts the region's back, with its search
      if (view !== "cities" && path && isCitiesPath(location.pathname)) history.pushState(null, "", `${path}${resultFor && manifest ? `#${encodeSearch(search, manifest.id)}` : ""}`);
      set(get().regionAsk?.from === "change" && view !== "search" ? { view, regionAsk: null } : { view });
    },
    // the checked spot goes with its sheet: another sheet, or none, takes the pin away
    openSheet: (sheet) => {
      if (sheet?.kind === "info" || sheet?.kind === "method" || sheet?.kind === "why") track("help", sheet.kind);
      set(sheet?.kind === "check" || sheet?.kind === "feedback" ? { sheet } : sheet?.kind === "why" ? { sheet, check: null, why: allWhyLayers() } : { sheet, check: null });
    },
    selectArea: (index, from = "list") => set({ selectedArea: index === null ? null : { index, from } }),
    async checkPoint(at, label) {
      const resultFor = get().resultFor;
      set({ check: { at, label, facts: null }, sheet: { kind: "check" } });
      try {
        const facts = await engineWorker().explain(at);
        // a newer check, or a changed search, makes this one stale
        if (get().check?.at !== at || get().resultFor !== resultFor) return;
        set({ check: facts ? { at, label, facts } : { at, label, facts: null, error: "Search first, then check a spot." } });
        // a tapped spot is named by the nearest place, so it reads "Near Five Points"
        if (facts && !label) {
          const m = get().manifest;
          const near = await get().geocoder?.near(m?.geocode.near, [at[0] - 0.02, at[1] - 0.015, at[0] + 0.02, at[1] + 0.015]).catch(() => null);
          const best = near
            ?.map((p) => ({ name: p[0], d: Math.hypot((p[2] - at[0]) * Math.cos((at[1] * Math.PI) / 180), p[3] - at[1]) }))
            .sort((a, b) => a.d - b.d)[0];
          const c = get().check;
          if (best && c?.at === at && !c.label) set({ check: { ...c, place: `Near ${best.name}` } });
        }
      } catch {
        if (get().check?.at === at) set({ check: { at, label, facts: null, error: "Couldn’t check that spot. Try again." } });
      }
    },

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
      set({ search: { ...s, targets, area }, wizard: { ...get().wizard, active: true, step: 2, kind }, activeTarget: kind === "none" ? null : targets[0].id });
    },
    wizardGo: (step) => set({ wizard: { ...get().wizard, step } }),
    finishWizard: () => {
      set({ wizard: { ...get().wizard, active: false }, view: "areas" });
    },
    async loadExample() {
      const m = get().manifest;
      const ex = m ? exampleFor(m) : undefined;
      if (ex) await get().load(ex.search, { run: true, undoable: true });
    },
    async showExample(regionId) {
      await get().chooseRegion(regionId);
      if (get().regionId === regionId && get().manifest) await get().loadExample();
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
          areaTowns: {},
        });
        history.replaceState(null, "", `#${encodeSearch(ranWith, manifest.id)}`);
        track(result.areas.length ? "search" : "search-none", manifest.id);
        const bbox = boundsOf(result.result.coordinates);
        if (bbox)
          void get()
            .geocoder?.near(manifest.geocode.near, bbox)
            .then((places) => {
              if (!places || seq !== runSeq) return;
              const areaNames = nameAreas(result.areas, result.result.coordinates, places, place, imperial);
              set({ areasNamed: true, areaNames, areaTowns: townsIn(result.areas, result.result.coordinates, places, areaNames) });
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
      // what Undo puts back when a saved search or the example replaces one that was answered
      const prior = opts.undoable && canRun(get().search) ? { search: get().search, wizard: get().wizard, view: get().view, fallbackOk: get().fallbackOk } : null;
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
      // loaded from the towns: the address goes back to being the region's, so its link is this search
      const id = get().regionId;
      const path = id && pathFor(id);
      if (path && isCitiesPath(location.pathname)) history.replaceState(null, "", `${path}${location.hash}`);
      const undo = prior
        ? () => {
            runSeq++;
            set({ ...prior, activeTarget: prior.search.targets[0]?.id ?? null, result: null, resultFor: null, notice: null }); // it runs again by itself
          }
        : undefined;
      if (unresolved.length)
        set({ notice: { text: `Couldn't find ${unresolved.map((u) => `“${u}”`).join(", ")}. Search for it again or tap the map to place it.`, ...(undo ? { undo } : {}) } });
      else if (undo) set({ notice: { text: "Your search was replaced.", undo } });
      if (opts.run) await get().run();
    },

    save(name) {
      try {
        const region = get().regionId ?? DEFAULT_REGION;
        // saving writes our storage, which would otherwise read as "used GB before regions"
        rememberRegionIfUnset(region);
        set({ saved: saveSearch(name || "Untitled search", get().search, region) });
        track("saved", region);
      } catch (e) {
        set({ notice: { text: e instanceof Error ? e.message : "Couldn't save the search." } });
      }
    },
    removeSaved(id) {
      set({ saved: deleteSaved(id) });
    },
    shareUrl() {
      track("shared", get().regionId);
      return `${location.origin}${location.pathname}#${encodeSearch(get().search, get().regionId)}`;
    },
    clear() {
      runSeq++;
      const before = { search: get().search, wizard: get().wizard, view: get().view, fallbackOk: get().fallbackOk };
      const had = canRun(before.search);
      set({
        ...blank(),
        wizard: { active: true, step: 1, kind: null },
        view: "search",
        regionAsk: null,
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
                set({ saved: saveSearch(gone.name, gone.search, gone.region), notice: null });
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
