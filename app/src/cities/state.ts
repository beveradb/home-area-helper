/** City Finder's own state: the region's towns, what was asked of them, and the journey times. */

import type { CitiesFile, CityTown, PricesFile } from "@homearea/engine";
import { create } from "zustand";
import { track } from "../analytics";
import { citiesPath, isCitiesPath, pathFor } from "../data/region";
import { canRun, useApp } from "../state/store";
import { DEFAULT_PREFS, newTarget, noFilters } from "../state/types";
import { engineWorker } from "../worker/client";
import { loadCities, loadPrices } from "./data";
import { type CityFilters, type CityJourney, noCityFilters, ofType, type TownMinutes } from "./filter";

interface CitiesState {
  /** the region version the towns are of */
  base: string | null;
  /** the towns as they are shown: with the prices of `homeType` where one is chosen */
  file: CitiesFile | null;
  /** the towns as the file has them */
  raw: CitiesFile | null;
  /** typical prices by type of home, where the region has them */
  prices: PricesFile | null;
  /** the type of home the prices are for (null: every type) */
  homeType: string | null;
  status: "idle" | "loading" | "ready" | "error";
  filters: CityFilters;
  minutes: TownMinutes;
  journeyStatus: "idle" | "running" | "error";
  journeyError: string | null;
  sort: string;
  selected: { id: string; from: "map" | "list" } | null;

  /** Show the towns (`replace`: the address already names them). */
  open(opts?: { replace?: boolean }): Promise<void>;
  load(): Promise<void>;
  setPeople(n: number): void;
  setValue(id: string, v: number): void;
  setJourney(j: CityJourney | null): Promise<void>;
  setSort(by: string): void;
  setHomeType(type: string | null): void;
  select(id: string | null, from?: "map" | "list"): void;
  clearFilters(): void;
  /** Look for areas in a town, keeping the journey that was asked for. */
  findAreas(town: CityTown): void;
  /** Back to the region's first question, where this was opened from. */
  leave(): void;
  reset(): void;
}

const start = () => ({
  base: null, file: null, raw: null, prices: null, homeType: null, status: "idle" as const, filters: noCityFilters(), minutes: null, journeyStatus: "idle" as const, journeyError: null, sort: "people", selected: null,
});

let journeySeq = 0;

/** Regions whose live towns were made before towns.json named the file, which was added beside them (2026-12-18). */
const PRICES_BEFORE_NAMED = new Set(["gb"]);

/** The file of prices by type of home beside the towns, or null where there is none. */
export function pricesFile(file: CitiesFile, regionId: string | null): string | null {
  const price = file.criteria.find((c) => c.id === "price");
  if (!price) return null;
  return price.byType ?? (regionId && PRICES_BEFORE_NAMED.has(regionId) ? "prices.json" : null);
}

export const useCities = create<CitiesState>((set, get) => ({
  ...start(),

  async open({ replace } = {}) {
    const { regionId, regionBase } = useApp.getState();
    const path = regionId && citiesPath(regionId);
    if (!path) return;
    if (get().base !== regionBase) get().reset(); // another region's towns, or its older version's
    if (location.pathname !== path) history[replace ? "replaceState" : "pushState"](null, "", path);
    useApp.setState({ view: "cities", sheet: null });
    track("cities", regionId);
    if (get().status !== "ready" && get().status !== "loading") await get().load();
  },

  async load() {
    const { manifest, regionBase: base, regionId, regions } = useApp.getState();
    if (!manifest || !base) return;
    set({ base, status: "loading" });
    try {
      const file = await loadCities(base, manifest);
      if (get().base !== base) return; // another region was chosen meanwhile
      if (file) {
        set({ file, raw: file, status: "ready" });
        // the prices of each type of home, only where the towns name the file: the edge keeps a 404 as
        // long as a file, so asking on the chance would hide one added later
        const byType = pricesFile(file, regionId);
        if (byType)
          void loadPrices(base, byType)
            .then((prices) => get().base === base && set({ prices }))
            .catch((e) => console.error("Couldn't load the prices by type of home", e));
        return;
      }
      set({ status: "idle" });
      const name = regions?.find((r) => r.id === regionId)?.name ?? manifest.name;
      if (useApp.getState().view === "cities") useApp.getState().setView("search");
      useApp.setState({ notice: { text: `Comparing towns isn’t ready for ${name} yet.` } });
    } catch (e) {
      if (get().base !== base) return;
      console.error("Couldn't load the towns", e);
      set({ status: "error" });
      track("error", "cities-load");
    }
  },

  setPeople(people) {
    if (people) track("cities-filter", "people");
    set({ filters: { ...get().filters, people }, selected: null });
  },
  setValue(id, v) {
    if (v) track("cities-filter", id);
    set({ filters: { ...get().filters, values: { ...get().filters.values, [id]: v } }, selected: null });
  },

  async setJourney(journey) {
    const seq = ++journeySeq;
    const { file, filters, sort } = get();
    set({
      filters: { ...filters, journey }, selected: null, minutes: null, journeyError: null, journeyStatus: journey ? "running" : "idle",
      // someone who asks about a journey wants the nearest first; without one there is no such order
      sort: journey && sort === "people" ? "journey" : !journey && sort === "journey" ? "people" : sort,
    });
    if (!journey || !file) return;
    track("cities-filter", "journey");
    const out = await engineWorker()
      .minutesAt(
        { at: journey.at, label: journey.label, modes: { [journey.mode]: journey.minutes }, fallbackRadiusM: 1, ...(journey.toStation && journey.toStation !== "walk" ? { toStation: journey.toStation } : {}) },
        file.towns.map((t) => t.point),
      )
      .catch(() => ({ ok: false as const, error: "The journey times couldn’t be worked out. Check your connection and try again." }));
    if (seq !== journeySeq) return; // asked again since
    if (out.ok) set({ minutes: Object.fromEntries(file.towns.map((t, i) => [t.id, out.minutes[i]])), journeyStatus: "idle" });
    else set({ journeyStatus: "error", journeyError: out.error });
  },

  setSort: (sort) => set({ sort }),
  setHomeType(homeType) {
    if (homeType) track("cities-filter", "home-type");
    const { raw, prices } = get();
    set({ homeType, file: raw && ofType(raw, prices, homeType), selected: null });
  },
  select: (id, from = "list") => set({ selected: id ? { id, from } : null }),
  clearFilters() {
    journeySeq++;
    const raw = get().raw;
    set({ filters: noCityFilters(), minutes: null, journeyStatus: "idle", journeyError: null, sort: "people", selected: null, homeType: null, file: raw });
  },

  findAreas(town) {
    const app = useApp.getState();
    track("cities-pick", app.regionId);
    const { journey } = get().filters;
    const prior = canRun(app.search) ? { search: app.search, wizard: app.wizard, fallbackOk: app.fallbackOk } : null;
    const pts = town.outline.flat();
    const lons = pts.map((p) => p[0]);
    const lats = pts.map((p) => p[1]);
    const target = journey
      ? newTarget({ label: journey.label, at: journey.at, modes: { [journey.mode]: journey.minutes }, ...(journey.toStation ? { toStation: journey.toStation } : {}) })
      : newTarget();
    app.setView("search");
    history.replaceState(null, "", location.pathname); // the search it replaces leaves the address
    useApp.setState({
      search: {
        targets: [target],
        combine: "all",
        filters: noFilters(),
        area: { kind: "bbox", label: town.name, bbox: [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)] },
        prefs: { ...DEFAULT_PREFS, ...app.search.prefs },
      },
      // where and how are answered: what the neighbourhood should be like is next
      wizard: { ...app.wizard, active: true, step: 3, kind: journey ? "one" : "none" },
      result: null,
      resultFor: null,
      activeTarget: target.id,
      fallbackOk: {},
      sheet: null,
      notice: prior ? { text: "Your search was replaced.", undo: () => useApp.setState({ ...prior, result: null, resultFor: null, notice: null }) } : null,
    });
  },

  leave() {
    const { regionId, setView, wizard } = useApp.getState();
    const path = regionId && pathFor(regionId);
    if (path && isCitiesPath(location.pathname)) history.pushState(null, "", path);
    useApp.setState({ wizard: { ...wizard, active: true, step: 1 } });
    setView("search");
  },

  reset() {
    journeySeq++;
    set(start());
  },
}));
