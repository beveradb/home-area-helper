import { describe, expect, test, vi } from "vitest";
import { decideRegion, guessRegion, loadIndex, loadManifest, orderRegions, pathFor, type RegionEntry, regionFromPath } from "./region";

const entry = (id: string, name: string): RegionEntry => ({ id, name, version: "v1", path: `${id}/v1`, bbox: [0, 0, 1, 1] });
const gb = entry("gb", "Great Britain");
const sc = entry("us-sc", "South Carolina");
const nc = entry("us-nc", "North Carolina");
const both = [gb, sc];

describe("region paths", () => {
  test("each region has an address, and the bare site has none", () => {
    expect(regionFromPath("/gb")).toBe("gb");
    expect(regionFromPath("/us/sc")).toBe("us-sc");
    expect(regionFromPath("/us/sc/")).toBe("us-sc");
    expect(regionFromPath("/US/SC")).toBe("us-sc");
    expect(regionFromPath("/")).toBeNull();
    expect(regionFromPath("")).toBeNull();
    expect(regionFromPath("/us")).toBeNull();
    expect(regionFromPath("/somewhere/else")).toBeNull();
    expect(pathFor("gb")).toBe("/gb");
    expect(pathFor("us-sc")).toBe("/us/sc");
    expect(pathFor("e2e")).toBeNull();
  });
});

describe("which region to show (the rules, in order)", () => {
  test("1. a share link wins, even over a path and a remembered choice", () => {
    expect(decideRegion(both, { link: "gb", path: "us-sc", remembered: "us-sc" })).toBe("gb");
    expect(decideRegion(both, { link: "us-sc", path: "gb", remembered: "gb" })).toBe("us-sc");
  });

  test("1. a link to a region that isn't published falls back to the first one, as before regions", () => {
    expect(decideRegion(both, { link: "fr", path: null, remembered: "us-sc" })).toBe("gb");
    expect(decideRegion([sc], { link: "gb", path: null, remembered: null })).toBe("us-sc");
  });

  test("2. then the path", () => {
    expect(decideRegion(both, { link: null, path: "us-sc", remembered: "gb" })).toBe("us-sc");
    expect(decideRegion(both, { link: null, path: "gb", remembered: "us-sc" })).toBe("gb");
  });

  test("3. then the remembered choice", () => {
    expect(decideRegion(both, { link: null, path: null, remembered: "us-sc" })).toBe("us-sc");
    // a path or a memory of somewhere no longer published decides nothing
    expect(decideRegion(both, { link: null, path: "fr", remembered: "us-sc" })).toBe("us-sc");
    expect(decideRegion(both, { link: null, path: null, remembered: "fr" })).toBeNull();
  });

  test("4. otherwise ask, but only when there is a choice to make", () => {
    expect(decideRegion(both, { link: null, path: null, remembered: null })).toBeNull();
    expect(decideRegion([gb], { link: null, path: null, remembered: null })).toBe("gb");
    expect(decideRegion([sc], { link: null, path: "gb", remembered: "fr" })).toBe("us-sc");
    expect(() => decideRegion([], { link: null, path: null, remembered: null })).toThrow(/No regions/);
  });

  test("the question lists every region, the guessed one first", () => {
    expect(guessRegion(both, "America/New_York")).toBe("us-sc");
    expect(guessRegion(both, "America/Chicago")).toBe("us-sc");
    expect(guessRegion(both, "Europe/London")).toBe("gb");
    expect(guessRegion(both, "Asia/Tokyo")).toBe("gb");
    expect(guessRegion(both, undefined)).toBe("gb");
    expect(guessRegion([gb], "America/New_York")).toBe("gb");
    expect(guessRegion([sc, entry("jp", "Japan")], "Asia/Kolkata")).toBe("us-sc"); // no gb: the first published
    // a clock in a country with a map puts it first, the Americas included (Toronto is Canada's)
    expect(guessRegion([sc, gb, entry("fr", "France")], "Europe/Paris")).toBe("fr");
    expect(guessRegion([sc, gb, entry("ca", "Canada")], "America/Toronto")).toBe("ca");
    expect(guessRegion([sc, gb, entry("au", "Australia")], "Australia/Perth")).toBe("au");
    // Mexico's clocks, Tijuana's and Cancún's too
    expect(guessRegion([sc, gb, entry("mx", "Mexico")], "America/Mexico_City")).toBe("mx");
    expect(guessRegion([sc, gb, entry("mx", "Mexico")], "America/Tijuana")).toBe("mx");
    expect(guessRegion([sc, gb, entry("mx", "Mexico")], "America/Cancun")).toBe("mx");
    expect(guessRegion([sc, gb], "America/Mexico_City")).toBe("us-sc"); // not published: the Americas mean the USA
    // Chile's clocks, Punta Arenas' too
    expect(guessRegion([sc, gb, entry("cl", "Chile")], "America/Santiago")).toBe("cl");
    expect(guessRegion([sc, gb, entry("cl", "Chile")], "America/Punta_Arenas")).toBe("cl");
    expect(guessRegion([sc, gb], "America/Toronto")).toBe("us-sc");
    // a country in parts: a Toronto clock means a Canadian province, not a US state
    expect(guessRegion([sc, gb, entry("ca-on", "Ontario")], "America/Toronto")).toBe("ca-on");
    expect(orderRegions(both, "us-sc").map((r) => r.id)).toEqual(["us-sc", "gb"]);
    expect(orderRegions(both, "gb").map((r) => r.id)).toEqual(["gb", "us-sc"]);
    expect(orderRegions([gb, entry("fr", "France"), sc], "us-sc").map((r) => r.id)).toEqual(["us-sc", "gb", "fr"]);
  });

  test("a clock on Amsterdam time means the Netherlands, when it is published", () => {
    const nl = entry("nl", "Netherlands");
    expect(guessRegion([gb, sc, nl], "Europe/Amsterdam")).toBe("nl");
    expect(orderRegions([gb, sc, nl], "nl").map((r) => r.id)).toEqual(["nl", "gb", "us-sc"]);
    expect(guessRegion([gb, sc], "Europe/Amsterdam")).toBe("gb"); // not published: as before
    expect(guessRegion([gb, sc, nl], "Europe/London")).toBe("gb");
  });

  test("two US states: both before Great Britain in the Americas, by name whatever the catalogue's order", () => {
    for (const published of [[gb, sc, nc], [gb, nc, sc], [nc, gb, sc]]) {
      const guess = guessRegion(published, "America/New_York");
      expect(guess).toBe("us-nc"); // the time zone can't tell the Carolinas apart: the first by name
      expect(orderRegions(published, guess).map((r) => r.id)).toEqual(["us-nc", "us-sc", "gb"]);
    }
    // elsewhere Great Britain is first, and the states stay together in the same order
    expect(guessRegion([gb, sc, nc], "Europe/London")).toBe("gb");
    expect(orderRegions([gb, sc, nc], "gb").map((r) => r.id)).toEqual(["gb", "us-nc", "us-sc"]);
    expect(orderRegions([sc, gb, nc], "gb").map((r) => r.id)).toEqual(["gb", "us-nc", "us-sc"]);
    expect(regionFromPath("/us/nc")).toBe("us-nc");
    expect(pathFor("us-nc")).toBe("/us/nc");
  });
});

describe("many US states", () => {
  const st = (code: string, name: string) => entry(`us-${code}`, name);
  const states = [st("al", "Alabama"), st("az", "Arizona"), st("ca", "California"), st("co", "Colorado"), st("il", "Illinois"), st("in", "Indiana"), st("mi", "Michigan"), st("ny", "New York"), st("tx", "Texas")];

  test("a US time zone means the most populous published state that keeps it, not the first by name", () => {
    const guess = (tz: string, among = states) => guessRegion([gb, ...among], tz);
    expect(guess("America/New_York")).toBe("us-ny");
    expect(guess("America/Chicago")).toBe("us-tx");
    expect(guess("America/Denver")).toBe("us-co");
    expect(guess("America/Phoenix")).toBe("us-az");
    expect(guess("America/Los_Angeles")).toBe("us-ca");
    expect(guess("America/Detroit")).toBe("us-mi");
    expect(guess("America/Indiana/Indianapolis")).toBe("us-in");
    // Texas not published: the next most populous Central state
    expect(guess("America/Chicago", states.filter((r) => r.id !== "us-tx"))).toBe("us-il");
    // a zone none of whose states is published (Alaska), or not a US one: the first state by name
    expect(guess("America/Anchorage")).toBe("us-al");
    expect(guess("America/Toronto")).toBe("us-al");
    // the list is by name whatever the guess
    expect(orderRegions([gb, ...states], "us-tx").map((r) => r.id).slice(0, 3)).toEqual(["us-al", "us-az", "us-ca"]);
  });
});

describe("loading", () => {
  test("the index, then one region's manifest from its versioned folder", async () => {
    const fetchFn = vi.fn(async (url: string) => ({
      ok: true,
      json: async () => (String(url).endsWith("regions.json") ? { regions: both } : { id: "us-sc", version: "v1" }),
    })) as unknown as typeof fetch;
    const regions = await loadIndex("https://data.test", fetchFn);
    expect(regions.map((r) => r.id)).toEqual(["gb", "us-sc"]);
    const loaded = await loadManifest(regions[1], "https://data.test", fetchFn);
    expect(loaded).toEqual({ manifest: { id: "us-sc", version: "v1" }, base: "https://data.test/us-sc/v1" });
    expect(fetchFn).toHaveBeenLastCalledWith("https://data.test/us-sc/v1/manifest.json");
  });

  test("an empty or failing index is an error", async () => {
    const empty = (async () => ({ ok: true, json: async () => ({ regions: [] }) })) as unknown as typeof fetch;
    await expect(loadIndex("https://data.test", empty)).rejects.toThrow(/No regions/);
    const down = (async () => ({ ok: false, status: 503, json: async () => ({}) })) as unknown as typeof fetch;
    await expect(loadIndex("https://data.test", down)).rejects.toThrow();
    await expect(loadManifest(gb, "https://data.test", down)).rejects.toThrow();
  });
});

import { rememberRegionIfUnset } from "./region";
import { REGION_KEY } from "../config";

test("rememberRegionIfUnset keeps an existing choice and fills an empty one", () => {
  localStorage.clear();
  rememberRegionIfUnset("us-sc");
  expect(localStorage.getItem(REGION_KEY)).toBe("us-sc");
  rememberRegionIfUnset("gb");
  expect(localStorage.getItem(REGION_KEY)).toBe("us-sc");
  localStorage.clear();
});

describe("someone who used the site before there were regions", () => {
  const zone = (timeZone: string) => vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone } as Intl.ResolvedDateTimeFormatOptions);

  test("in Britain: still Great Britain, without asking", async () => {
    const { rememberedRegion } = await import("./region");
    localStorage.clear();
    localStorage.setItem("homearea.saved", "[]");
    zone("Europe/London");
    expect(rememberedRegion()).toBe("gb");
    vi.restoreAllMocks();
  });

  test("in the Netherlands: asked once too", async () => {
    const { rememberedRegion } = await import("./region");
    localStorage.clear();
    localStorage.setItem("homearea.saved", "[]");
    zone("Europe/Amsterdam");
    expect(rememberedRegion()).toBeNull();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  test("in the Americas: asked once, since they may be looking somewhere new", async () => {
    const { rememberedRegion, rememberRegion } = await import("./region");
    localStorage.clear();
    localStorage.setItem("homearea.saved", "[]");
    zone("America/New_York");
    expect(rememberedRegion()).toBeNull();
    rememberRegion("us-sc"); // their answer is kept, wherever they are
    expect(rememberedRegion()).toBe("us-sc");
    vi.restoreAllMocks();
    localStorage.clear();
  });
});
