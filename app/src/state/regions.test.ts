/** The region rules end to end in the store: which region loads, the question, changing, failing. */
import type { RegionManifest } from "@homearea/engine";
import { beforeEach, describe, expect, test, vi } from "vitest";

vi.mock("../worker/client", () => ({
  engineWorker: () => ({ init: vi.fn(async () => undefined), run: vi.fn(async () => ({ ok: false, error: "no engine in this test" })), areaWalkability: vi.fn() }),
}));

import { REGION_KEY } from "../config";
import { loadSaved } from "./saved";
import { stepCount, useApp } from "./store";
import { newTarget, noFilters, type SearchState } from "./types";
import { encodeSearch } from "./url";

const GB_BBOX = [-8.7, 49.8, 1.8, 60.9];
const SC_BBOX = [-83.9, 31.6, -78.0, 35.7];
const manifestFor = (id: string, bbox: number[], extra: object = {}) =>
  ({
    id,
    name: id,
    version: "v1",
    bbox,
    units: "imperial",
    arriveBy: "09:00",
    portals: [],
    modes: { walk: { label: "Walk", enabled: true } },
    zones: { indicators: [], nations: {}, decileNote: "" },
    geocode: { postcodes: "", names: "" },
    attribution: [],
    ...extra,
  }) as unknown as RegionManifest;

const INDEX = {
  regions: [
    { id: "gb", name: "Great Britain", version: "v1", path: "gb/v1", bbox: GB_BBOX },
    { id: "us-sc", name: "South Carolina", version: "v1", path: "us-sc/v1", bbox: SC_BBOX },
  ],
};
let index = INDEX;
let broken: string[] = [];

const search = (label: string, at: [number, number]): SearchState => ({
  targets: [newTarget({ label, at, modes: { walk: 10 } })],
  combine: "all",
  filters: noFilters(),
  area: null,
  prefs: { channel: "rent", propertyType: "any" },
});
const CHARLESTON: [number, number] = [-79.94, 32.78];
const LEEDS: [number, number] = [-1.5476, 53.7949];

const initial = useApp.getState();

beforeEach(() => {
  index = INDEX;
  broken = [];
  localStorage.clear();
  history.replaceState(null, "", "/");
  useApp.setState({ ...initial, regionPending: true }, true);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const u = String(url);
      if (broken.some((b) => u.includes(b))) return { ok: false, status: 503, json: async () => ({}) };
      if (u.endsWith("/regions.json")) return { ok: true, status: 200, json: async () => index };
      if (u.endsWith("/gb/v1/manifest.json")) return { ok: true, status: 200, json: async () => manifestFor("gb", GB_BBOX) };
      if (u.endsWith("/us-sc/v1/manifest.json")) return { ok: true, status: 200, json: async () => manifestFor("us-sc", SC_BBOX, { locale: "en-US" }) };
      return { ok: false, status: 404, json: async () => null };
    }),
  );
});

const app = () => useApp.getState();

describe("choosing a region", () => {
  test("first visit with two regions: the question is step 1 of 4, and choosing loads the region at its path", async () => {
    await app().init();
    expect(app()).toMatchObject({ manifest: null, regionId: null, regionPending: false });
    expect(app().regionAsk).toMatchObject({ from: "first" });
    expect(app().regions!.map((r) => r.id)).toEqual(["gb", "us-sc"]);
    expect(stepCount(app())).toEqual({ n: 1, of: 4 });
    await app().chooseRegion("us-sc");
    expect(app().manifest!.id).toBe("us-sc");
    expect(app()).toMatchObject({ regionId: "us-sc", regionAsk: null, regionBase: expect.stringMatching(/\/us-sc\/v1$/) });
    expect(location.pathname).toBe("/us/sc");
    expect(localStorage.getItem(REGION_KEY)).toBe("us-sc");
    expect(document.documentElement.lang).toBe("en-US");
    expect(stepCount(app())).toEqual({ n: 2, of: 4 }); // the three questions follow as 2, 3 and 4
    app().chooseKind("one");
    expect(stepCount(app())).toEqual({ n: 3, of: 4 });
    // going back from the first of the three returns to the question; the same answer changes nothing
    app().wizardGo(1);
    app().askRegion();
    expect(stepCount(app())).toEqual({ n: 1, of: 4 });
    await app().chooseRegion("us-sc");
    expect(app()).toMatchObject({ regionAsk: null, wizard: { active: true, step: 1, region: true } });
    // starting again later doesn't ask again: three steps
    app().clear();
    expect(stepCount(app())).toEqual({ n: 1, of: 3 });
  });

  test("one region published: no question, three steps, as before", async () => {
    index = { regions: [INDEX.regions[0]] };
    await app().init();
    expect(app().manifest!.id).toBe("gb");
    expect(app().regionAsk).toBeNull();
    expect(stepCount(app())).toEqual({ n: 1, of: 3 });
    expect(location.pathname).toBe("/gb");
    expect(document.documentElement.lang).toBe("en-GB");
  });

  test("a remembered choice is used on the bare address, and the address follows", async () => {
    localStorage.setItem(REGION_KEY, "us-sc");
    await app().init();
    expect(app().manifest!.id).toBe("us-sc");
    expect(app().regionAsk).toBeNull();
    expect(location.pathname).toBe("/us/sc");
    expect(stepCount(app())).toEqual({ n: 1, of: 3 });
  });

  test("a path wins over the remembered choice, and becomes it", async () => {
    localStorage.setItem(REGION_KEY, "gb");
    history.replaceState(null, "", "/us/sc");
    await app().init();
    expect(app().manifest!.id).toBe("us-sc");
    expect(localStorage.getItem(REGION_KEY)).toBe("us-sc");
  });

  test("a Great Britain link opened by someone who last used South Carolina loads Great Britain", async () => {
    localStorage.setItem(REGION_KEY, "us-sc");
    history.replaceState(null, "", `/us/sc#${encodeSearch(search("Leeds station", LEEDS))}`);
    await app().init();
    expect(app().manifest!.id).toBe("gb");
    expect(app().search.targets[0]).toMatchObject({ label: "Leeds station", at: LEEDS }); // not clamped away by South Carolina's box
    expect(location.pathname).toBe("/gb");
    expect(app().wizard.active).toBe(false);
    expect(localStorage.getItem(REGION_KEY)).toBe("us-sc"); // opening someone's link doesn't change your own choice
  });

  test("a link names its region before its places are checked against that region's box", async () => {
    localStorage.setItem(REGION_KEY, "gb");
    history.replaceState(null, "", `/gb#${encodeSearch(search("College of Charleston", CHARLESTON), "us-sc")}`);
    await app().init();
    expect(app().manifest!.id).toBe("us-sc");
    expect(app().search.targets[0]).toMatchObject({ label: "College of Charleston", at: CHARLESTON });
    expect(location.pathname).toBe("/us/sc");
    expect(app().shareUrl()).toMatch(/\/us\/sc#s=/);
  });

  test("a 2019 link means Great Britain", async () => {
    localStorage.setItem(REGION_KEY, "us-sc");
    history.replaceState(null, "", `/#${encodeURIComponent(JSON.stringify({ targets: [{ target: "York", walking: "10" }] }))}`);
    await app().init();
    expect(app().manifest!.id).toBe("gb");
  });
});

describe("changing region", () => {
  test("Change returns to the question; choosing the same region keeps the search", async () => {
    localStorage.setItem(REGION_KEY, "gb");
    await app().init();
    await app().load(search("Leeds station", LEEDS));
    app().askRegion();
    expect(app()).toMatchObject({ regionAsk: { from: "change", view: "areas" }, view: "search", sheet: null });
    expect(stepCount(app())).toBeNull(); // not one of the first-visit questions this time
    await app().chooseRegion("gb");
    expect(app()).toMatchObject({ regionAsk: null, view: "areas" });
    expect(app().search.targets[0].label).toBe("Leeds station");
    expect(app().notice).toBeNull();
  });

  test("a place found in another region moves the search there, with how you'd travel and the walkability", async () => {
    localStorage.setItem(REGION_KEY, "gb");
    await app().init();
    const s = search("Leeds station", LEEDS);
    await app().load({ ...s, filters: { ...s.filters, walkability: 70 } });
    const modes = app().search.targets[0].modes;
    await app().moveToRegion("us-sc", { label: "29401", at: [-79.932, 32.777] }, "target");
    expect(app().manifest!.id).toBe("us-sc");
    expect(app().search.targets[0]).toMatchObject({ label: "29401", at: [-79.932, 32.777], modes });
    expect(app().wizard).toMatchObject({ active: true, step: 2, kind: "one" });
    expect(app().notice!.text).toBe("Now looking in South Carolina.");
    expect(app().notice!.undo).toBeTypeOf("function"); // the search it replaced comes back with Undo
  });

  test("leaving Search while changing region keeps the region", async () => {
    localStorage.setItem(REGION_KEY, "gb");
    await app().init();
    await app().load(search("Leeds station", LEEDS));
    app().askRegion();
    app().setView("saved");
    expect(app().regionAsk).toBeNull();
    expect(app().manifest!.id).toBe("gb");
  });

  test("choosing another region clears the search, and Undo brings back both", async () => {
    localStorage.setItem(REGION_KEY, "gb");
    await app().init();
    await app().load(search("Leeds station", LEEDS));
    app().askRegion();
    await app().chooseRegion("us-sc");
    expect(app().manifest!.id).toBe("us-sc");
    expect(app().search.targets[0].at).toBeNull();
    expect(app()).toMatchObject({ view: "search", result: null, wizard: { active: true, step: 1 } });
    expect(location.pathname).toBe("/us/sc");
    expect(location.hash).toBe("");
    expect(app().notice!.text).toBe("Search cleared.");
    await app().notice!.undo!();
    expect(app().manifest!.id).toBe("gb");
    expect(app().search.targets[0]).toMatchObject({ label: "Leeds station", at: LEEDS });
    expect(app()).toMatchObject({ view: "areas", notice: null, wizard: { active: false } });
    expect(location.pathname).toBe("/gb");
    expect(localStorage.getItem(REGION_KEY)).toBe("gb");
  });

  test("with nothing to lose there is no notice", async () => {
    localStorage.setItem(REGION_KEY, "gb");
    await app().init();
    app().askRegion();
    await app().chooseRegion("us-sc");
    expect(app().notice).toBeNull();
  });
});

describe("when data doesn't load", () => {
  test("a region that fails shows the error with a way back to the question", async () => {
    await app().init();
    broken = ["/us-sc/v1/manifest.json"];
    await app().chooseRegion("us-sc");
    expect(app()).toMatchObject({ manifest: null, regionError: "The map data didn’t load. Check your connection and try again." });
    app().askRegion();
    expect(app()).toMatchObject({ regionError: null, regionAsk: { from: "first" } });
    await app().chooseRegion("gb");
    expect(app().manifest!.id).toBe("gb");
    expect(app().regionError).toBeNull();
  });

  test("Try again retries the region that was chosen", async () => {
    await app().init();
    broken = ["/us-sc/v1/manifest.json"];
    await app().chooseRegion("us-sc");
    broken = [];
    await app().init();
    expect(app().manifest!.id).toBe("us-sc");
    expect(app().regionError).toBeNull();
  });

  test("no index at all: the error, and nothing to choose from", async () => {
    broken = ["/regions.json"];
    await app().init();
    expect(app()).toMatchObject({ regions: null, regionAsk: null, regionPending: false });
    expect(app().regionError).toMatch(/didn’t load/);
  });
});

describe("saved searches belong to a region", () => {
  test("a save is tagged with the region it was made in", async () => {
    localStorage.setItem(REGION_KEY, "us-sc");
    await app().init();
    await app().load(search("College of Charleston", CHARLESTON));
    app().save("Campus");
    expect(loadSaved().map((s) => [s.name, s.region])).toEqual([["Campus", "us-sc"]]);
    app().removeSavedWithUndo(app().saved[0].id);
    app().notice!.undo!();
    expect(loadSaved().map((s) => [s.name, s.region])).toEqual([["Campus", "us-sc"]]);
  });
});
