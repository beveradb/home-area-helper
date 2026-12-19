import type { CitiesFile, RegionManifest } from "@homearea/engine";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

const minutesAt = vi.fn();
vi.mock("../worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn(async () => ({ ok: false, error: "x" })), areaWalkability: vi.fn(), minutesAt }) }));

import { citiesPath, isCitiesPath, regionFromPath } from "../data/region";
import { canRun, toQuery, useApp } from "../state/store";
import { hasCities, loadCities, loadPrices } from "./data";
import { facts } from "./words";
import { blockingFilter, matchTowns, leftOut, misses, noCityFilters, ofType, sortTowns, townAtPoint, townNames, unknown } from "./filter";
import { useCities } from "./state";

const crit = (id: string, kind: "count" | "share" | "money", levels: number[]) => ({ id, label: id, kind, how: "Counted.", source: { text: "x" }, levels });
const town = (id: string, people: number, values: Record<string, number>, lon = 0) =>
  ({ id, name: id.toUpperCase(), point: [lon, 52] as [number, number], people, outline: [[[lon, 52], [lon + 0.1, 52], [lon + 0.1, 52.1], [lon, 52]]] as [number, number][][], values });
const file: CitiesFile = {
  version: 1, built: "2026-12-16", missing: [], attribution: [],
  criteria: [crit("coffee", "count", [1, 3]), crit("fibre", "share", [0.5]), crit("price", "money", [200_000, 300_000])],
  towns: [town("big", 200_000, { coffee: 9, fibre: 0.9, price: 400_000 }), town("mid", 50_000, { coffee: 3, fibre: 0.4, price: 180_000 }, 1), town("scot", 20_000, { coffee: 0, fibre: 0.7 }, 2)],
};
const ids = (ts: { id: string }[]) => ts.map((t) => t.id);
const none = noCityFilters;

describe("addresses", () => {
  test("a region's towns have an address of their own, and it still names the region", () => {
    expect(citiesPath("us-sc")).toBe("/us/sc/cities");
    for (const p of ["/us/sc/cities", "/us/sc/cities/", "/US/SC/Cities"]) {
      expect(regionFromPath(p)).toBe("us-sc");
      expect(isCitiesPath(p)).toBe(true);
    }
    expect(isCitiesPath("/gb")).toBe(false);
    expect(regionFromPath("/cities")).toBeNull();
    expect(regionFromPath("/gb/cities/leeds")).toBeNull();
  });
});

describe("the file", () => {
  const at = (status: number, body: unknown = file) => vi.fn(async () => new Response(JSON.stringify(body), { status }));
  const m = (cities?: object) => ({ cities }) as unknown as RegionManifest;

  test("is found by its usual name when the manifest is older than it, and absent is not an error", async () => {
    const f = at(200);
    expect((await loadCities("https://d/gb/1", m(), f))!.towns).toHaveLength(3);
    expect(f.mock.calls[0]).toEqual(["https://d/gb/1/towns.json"]);
    expect(await loadCities("https://d/gb/1", m(), at(404))).toBeNull();
    await expect(loadCities("https://d/gb/1", m(), at(500))).rejects.toThrow("500");
  });

  test("whether a region has towns: the manifest says, else one small question; no answer means no button", async () => {
    const never = at(404);
    expect(await hasCities("b", m({ file: "towns.json", count: 3 }), never)).toBe(true);
    expect(never).not.toHaveBeenCalled();
    const ask = at(200);
    expect(await hasCities("b", m(), ask)).toBe(true);
    expect(ask.mock.calls[0]).toEqual(["b/towns.json", { method: "HEAD" }]);
    expect(await hasCities("b", m(), at(404))).toBe(false);
    expect(await hasCities("b", m(), vi.fn(async () => Promise.reject(new TypeError("offline"))))).toBe(false);
  });
});

const PRICES = {
  version: 1 as const, built: "2026-12-18", of: "price", how: "The middle price of that type.",
  types: [{ id: "flat", label: "Flat", price: "Typical flat price" }, { id: "detached", label: "Detached house", price: "Typical detached house price" }],
  towns: { big: { flat: 150_000, detached: 600_000 }, mid: { detached: 250_000 } },
};

describe("a type of home", () => {
  test("its prices stand in for every type's, under its own name", () => {
    const flats = ofType(file, PRICES, "flat");
    const price = flats.criteria.find((c) => c.id === "price")!;
    expect([price.label, price.how, price.levels]).toEqual(["Typical flat price", "The middle price of that type.", [200_000, 300_000]]);
    expect(flats.towns.map((t) => t.values.price)).toEqual([150_000, undefined, undefined]); // too few flats sold in the others
    expect(flats.towns[0].values.coffee).toBe(9); // the rest as it was
    expect(ofType(file, PRICES, null)).toBe(file);
    expect(ofType(file, null, "flat")).toBe(file);
  });

  test("the file is beside the towns, and a region without it has none", async () => {
    const f = vi.fn(async () => new Response(JSON.stringify(PRICES)));
    expect((await loadPrices("https://d/gb/1", "prices.json", f))!.types).toHaveLength(2);
    expect(f.mock.calls[0]).toEqual(["https://d/gb/1/prices.json"]);
    expect(await loadPrices("b", "prices.json", vi.fn(async () => new Response("", { status: 404 })))).toBeNull();
    // a type the file hasn't: as any type
    expect(ofType(file, PRICES, "castle")).toBe(file);
  });
});

describe("filters", () => {
  test("nothing asked for is every town", () => expect(ids(matchTowns(file, none(), null))).toEqual(["big", "mid", "scot"]));

  test("people, counts and shares are at least; prices at most", () => {
    expect(ids(matchTowns(file, { ...none(), people: 50_000 }, null))).toEqual(["big", "mid"]);
    expect(ids(matchTowns(file, { ...none(), values: { coffee: 3 } }, null))).toEqual(["big", "mid"]);
    expect(ids(matchTowns(file, { ...none(), values: { fibre: 0.5 } }, null))).toEqual(["big", "scot"]);
    expect(ids(matchTowns(file, { ...none(), values: { price: 300_000 } }, null))).toEqual(["mid"]);
  });

  test("a town with no figure misses only a filter on that figure", () => {
    expect(ids(matchTowns(file, { ...none(), values: { coffee: 0, price: 0 } }, null))).toContain("scot");
    expect(ids(matchTowns(file, { ...none(), values: { price: 300_000 } }, null))).not.toContain("scot");
  });

  test("a journey keeps the towns within it once it is known, and all of them until then", () => {
    const f = { ...none(), journey: { label: "L", at: [0, 51] as [number, number], mode: "train" as const, minutes: 60 } };
    expect(ids(matchTowns(file, f, null))).toHaveLength(3);
    expect(ids(matchTowns(file, f, { big: 61, mid: 60, scot: null }))).toEqual(["mid"]);
  });

  test("an empty list names the one filter that frees the most towns", () => {
    const f = { ...none(), people: 10_000, values: { coffee: 10, fibre: 0.5 } };
    expect(blockingFilter(file, f, null)).toEqual({ id: "coffee", towns: 2 });
    expect(blockingFilter(file, { ...none(), people: 1e9, values: { coffee: 99 } }, null)).toBeNull(); // no one filter does it
  });

  test("a looked-up place is the town whose streets it is in, else one close by", () => {
    expect(townAtPoint(file, [1.06, 52.05])?.id).toBe("mid"); // inside its outline
    expect(townAtPoint(file, [2.0, 51.95])?.id).toBe("scot"); // a few km from its middle
    expect(townAtPoint(file, [9, 40])).toBeNull();
  });

  test("a town that isn't in the list says what it misses", () => {
    const f = { ...none(), people: 100_000, values: { coffee: 1, fibre: 0.5 }, journey: { label: "L", at: [0, 51] as [number, number], mode: "train" as const, minutes: 60 } };
    expect(misses(file, f, { scot: 90 }, file.towns[2])).toEqual(["journey", "people", "coffee"]);
    expect(misses(file, f, { big: 20 }, file.towns[0])).toEqual([]);
  });

  test("a figure a town hasn't got is not the same as one that doesn't fit", () => {
    const f = { ...none(), values: { price: 300_000, coffee: 1 } };
    expect(misses(file, f, null, file.towns[2])).toEqual(["coffee"]);
    expect(unknown(file, f, file.towns[2])).toEqual(["price"]);
    expect(unknown(file, f, file.towns[0])).toEqual([]);
    // and how many towns a filter leaves out for that reason alone
    expect(leftOut(file, { ...none(), values: { price: 900_000 } }, null)).toEqual([{ id: "price", towns: 1 }]);
    expect(leftOut(file, { ...none(), people: 100_000, values: { price: 900_000 } }, null)).toEqual([]); // too small anyway
  });

  test("towns of one name are told apart by the bigger town near them", () => {
    const two = { ...file, towns: [town("cardiff", 400_000, {}), { ...town("n1", 70_000, {}, 0.2), name: "Newport" }, { ...town("n2", 20_000, {}, 9), name: "Newport" }, town("solo", 8_000, {}, 0.3)] };
    expect(townNames(two)).toEqual({ cardiff: "CARDIFF", n1: "Newport, near CARDIFF", n2: "Newport", solo: "SOLO" });
  });

  test("sorting is by one plain number; towns without it go last", () => {
    expect(ids(sortTowns(file.towns, "price", file, null))).toEqual(["mid", "big", "scot"]);
    expect(ids(sortTowns(file.towns, "coffee", file, null))).toEqual(["big", "mid", "scot"]);
    expect(ids(sortTowns(file.towns, "journey", file, { big: 70, mid: null, scot: 20 }))).toEqual(["scot", "big", "mid"]);
  });
});

describe("a town's journey in words", () => {
  const f = (minutes: number, more = {}) => ({ ...none(), journey: { label: "London", at: [0, 51] as [number, number], mode: "train" as const, minutes, ...more } });
  const said = (filters: ReturnType<typeof f>, m: number) => facts(file.towns[0], filters, file.criteria, { big: m }, "people")[1];
  test("says when only the streets by the station are near enough", () => {
    expect(said(f(60), 58)).toBe("58 min by train to London, only close to the station");
    expect(said(f(60), 45)).toBe("45 min by train to London");
    // a ride comes on top: the time is the train's
    expect(said(f(60, { toStation: "drive" }), 58)).toBe("58 min by train to London, plus a drive to the station");
    expect(said(f(60, { toStation: "cycle" }), 30)).toBe("30 min by train to London, plus a cycle to the station");
    expect(said(f(60, { mode: "bus", toStation: "cycle" }), 30)).toBe("30 min by bus to London"); // nobody cycles to a bus stop
    expect(said(f(60, { mode: "drive" }), 58)).toBe("58 min by car to London");
  });
});

describe("state", () => {
  const manifest = { id: "gb", bbox: [-6, 49, 2, 59], units: "imperial", cities: { file: "towns.json", count: 3 }, modes: {}, zones: { indicators: [] } } as unknown as RegionManifest;
  const journey = { label: "London", at: [-0.12, 51.5] as [number, number], mode: "train" as const, minutes: 60 };
  beforeEach(() => {
    minutesAt.mockReset();
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(file))));
    history.replaceState(null, "", "/gb");
    useApp.setState({ manifest, regionBase: "https://d/gb/1", regionId: "gb", view: "search", notice: null, sheet: null });
    useApp.getState().clear();
    useApp.setState({ notice: null });
    useCities.getState().reset();
  });
  afterEach(() => vi.unstubAllGlobals());

  test("opening loads the towns and gives them their address; another tab puts the region's back", async () => {
    await useCities.getState().open();
    expect([useApp.getState().view, location.pathname, useCities.getState().status]).toEqual(["cities", "/gb/cities", "ready"]);
    useApp.getState().setView("saved");
    expect(location.pathname).toBe("/gb");
  });

  test("opened directly in a region without them: back to the first screen, and told why", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 404 })));
    useApp.setState({ manifest: { ...manifest, cities: undefined } as RegionManifest, regions: [{ id: "gb", name: "Great Britain" }] as never });
    await useCities.getState().open();
    expect(useApp.getState().view).toBe("search");
    expect(location.pathname).toBe("/gb");
    expect(useApp.getState().notice?.text).toBe("Comparing towns isn’t ready for Great Britain yet.");
  });

  test("a type of home changes the prices, and Set all back to Any forgets it", async () => {
    vi.stubGlobal("fetch", vi.fn(async (url: string) => new Response(JSON.stringify(url.endsWith("prices.json") ? PRICES : file))));
    await useCities.getState().open();
    // they come after the towns, which don't wait for them
    await vi.waitFor(() => expect(useCities.getState().prices?.types).toHaveLength(2));
    useCities.getState().select("big");
    useCities.getState().setHomeType("flat");
    const s = useCities.getState();
    expect([s.homeType, s.selected, s.file!.towns[1].values.price]).toEqual(["flat", null, undefined]);
    useCities.getState().clearFilters();
    expect([useCities.getState().homeType, useCities.getState().file!.towns[1].values.price]).toEqual([null, 180_000]);
  });

  test("prices by type are asked for only where the towns say they're there: a 404 is kept by the edge too", async () => {
    const asked = async (towns: CitiesFile, region = "gb") => {
      useCities.getState().reset();
      useApp.setState({ regionId: region, regionBase: `https://d/${region}/1` });
      const f = vi.fn(async (url: string) => new Response(JSON.stringify(url.endsWith("prices.json") ? PRICES : towns)));
      vi.stubGlobal("fetch", f);
      await useCities.getState().load();
      await new Promise((r) => setTimeout(r, 0));
      return f.mock.calls.map((c) => String(c[0])).filter((u) => !u.endsWith("towns.json"));
    };
    const priced = file.criteria.map((c) => (c.id === "price" ? { ...c, byType: "prices.json" } : c));
    expect(await asked({ ...file, criteria: priced }, "nl")).toEqual(["https://d/nl/1/prices.json"]);
    // a price but no word of the file: nothing asked, but in Great Britain, whose live towns were made before the word
    expect(await asked(file, "nl")).toEqual([]);
    expect(await asked(file, "gb")).toEqual(["https://d/gb/1/prices.json"]);
    expect(await asked({ ...file, criteria: file.criteria.filter((c) => c.id !== "price") })).toEqual([]);
  });

  test("a changed choice lets go of the town that was picked, so the map can follow", async () => {
    await useCities.getState().open();
    for (const change of [() => useCities.getState().setPeople(10_000), () => useCities.getState().setValue("coffee", 1), () => void useCities.getState().setJourney(null), () => useCities.getState().clearFilters()]) {
      useCities.getState().select("big");
      change();
      expect(useCities.getState().selected).toBeNull();
    }
  });

  test("leaving goes to the first question, which is where it was opened from, with the search kept", async () => {
    await useCities.getState().open();
    useCities.getState().findAreas(file.towns[0]);
    history.pushState(null, "", "/gb/cities");
    await useCities.getState().open({ replace: true });
    useCities.getState().leave();
    const s = useApp.getState();
    expect([s.view, s.wizard.active, s.wizard.step, location.pathname]).toEqual(["search", true, 1, "/gb"]);
    expect(s.search.area).toMatchObject({ label: "BIG" });
  });

  test("a search loaded from here takes the region's own address, so its link is an ordinary one", async () => {
    await useCities.getState().open();
    await useApp.getState().load({ targets: [], area: { kind: "circle", label: "York", at: [-1, 53.9], miles: 3 } } as never);
    expect(location.pathname).toBe("/gb");
  });

  test("a connection that failed can be tried again, and isn't called missing", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 503 })));
    await useCities.getState().open();
    expect([useApp.getState().view, useCities.getState().status]).toEqual(["cities", "error"]);
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(file))));
    await useCities.getState().load();
    expect(useCities.getState().status).toBe("ready");
  });

  test("an answer for an earlier journey is dropped", async () => {
    await useCities.getState().open();
    let first!: (v: unknown) => void;
    minutesAt.mockImplementationOnce(() => new Promise((r) => (first = r))).mockResolvedValueOnce({ ok: true, minutes: [10, 20, null] });
    const a = useCities.getState().setJourney(journey);
    const b = useCities.getState().setJourney({ ...journey, minutes: 30 });
    await b;
    first({ ok: true, minutes: [50, 50, 50] });
    await a;
    expect(useCities.getState().minutes).toEqual({ big: 10, mid: 20, scot: null });
    expect(useCities.getState().journeyStatus).toBe("idle");
  });

  test("a journey that can't be worked out leaves the list as it was, with the reason", async () => {
    await useCities.getState().open();
    minutesAt.mockResolvedValue({ ok: false, error: "No drivable roads within 2 km of this point" });
    await useCities.getState().setJourney(journey);
    const s = useCities.getState();
    expect([s.journeyStatus, s.minutes, s.journeyError]).toEqual(["error", null, "No drivable roads within 2 km of this point"]);
    expect(matchTowns(file, s.filters, s.minutes)).toHaveLength(3);
  });

  test("Find areas here: the town to look in, and the journey still to be made", async () => {
    await useCities.getState().open();
    minutesAt.mockResolvedValue({ ok: true, minutes: [10, 20, null] });
    await useCities.getState().setJourney({ ...journey, toStation: "drive" });
    useCities.getState().findAreas(file.towns[1]);
    const s = useApp.getState();
    expect([s.view, s.wizard.active, s.wizard.step, s.wizard.kind, location.pathname]).toEqual(["search", true, 3, "one", "/gb"]);
    expect(s.search.area).toEqual({ kind: "bbox", label: "MID", bbox: [1, 52, 1.1, 52.1] });
    const q = toQuery(s.search);
    expect(q.targets).toHaveLength(1);
    expect(q.targets[0]).toMatchObject({ label: "London", modes: { train: 60 }, toStation: "drive" });
  });

  test("with no journey it is the whole town, and a search it replaces can be undone", async () => {
    useApp.getState().setArea({ kind: "circle", label: "York", at: [-1, 53.9], miles: 3 });
    useApp.setState({ resultFor: "answered" });
    await useCities.getState().open();
    useCities.getState().findAreas(file.towns[0]);
    expect(location.hash).toBe(""); // the replaced search isn't left in the address
    expect(toQuery(useApp.getState().search).targets).toEqual([]);
    expect(canRun(useApp.getState().search)).toBe(true);
    await useApp.getState().notice!.undo!();
    expect(useApp.getState().search.area).toMatchObject({ label: "York" });
  });
});

test("an American region reads the file's words in its own English", async () => {
  const body = { ...file, criteria: [{ ...file.criteria[0], label: "Better-off neighbourhoods", how: "Doctors’ surgeries and takeaways." }], missing: [{ id: "x", label: "Neighbourhood parks" }] };
  const read = (locale: string) => loadCities("b", { locale } as unknown as RegionManifest, vi.fn(async () => new Response(JSON.stringify(body))));
  const us = (await read("en-US"))!;
  expect([us.criteria[0].label, us.criteria[0].how, us.missing[0].label]).toEqual(["Better-off neighborhoods", "Doctors’ offices and takeout.", "Neighborhood parks"]);
  expect((await read("en-GB"))!.criteria[0].label).toBe("Better-off neighbourhoods");
});
