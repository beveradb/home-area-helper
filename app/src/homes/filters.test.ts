import { describe, expect, test } from "vitest";
import { activeCount, check, effective, entriesFor, passes, sanitiseMore, sourceFor, upstreamIds, withLegacy } from "./filters";
import type { Listing } from "./types";

const home = (tags: string[] = [], more: Partial<Listing> = {}): Listing => ({ id: "redfin:1", lat: 1, lon: 2, url: "https://www.redfin.com/x", source: "redfin", tags, ...more });

describe("the catalogue in the app", () => {
  test("each source and channel has its own entries", () => {
    const rent = entriesFor("redfin", "rent").map((e) => e.id);
    expect(rent).toEqual(expect.arrayContaining(["types", "dogs", "student", "wholeHouse", "moveIn", "walkScore"]));
    expect(rent).not.toContain("garage");
    expect(entriesFor("redfin", "buy").map((e) => e.id)).toEqual(expect.arrayContaining(["garage", "maxHoa", "minYear", "keywords"]));
    const gb = entriesFor("rightmove", "rent").map((e) => e.id);
    expect(gb).toEqual(expect.arrayContaining(["propertyTypes", "furnishTypes", "garden", "houseShare", "student"]));
    expect(gb).not.toContain("dogs");
  });

  test("where filters come from", () => {
    expect(sourceFor({ listings: { url: "x", channels: ["rent"] }, portals: [] })).toBe("redfin");
    expect(sourceFor({ portals: ["zoopla", "rightmove"] })).toBe("rightmove");
    // the Netherlands names its listings' source: Funda's filters, not Redfin's (dogs, laundry …)
    expect(sourceFor({ listings: { url: "x", channels: ["rent", "buy"], source: "funda" }, portals: ["funda"] })).toBe("funda");
    expect(entriesFor("funda", "buy").map((e) => e.id)).toContain("objectType");
    expect(entriesFor("funda", "rent").some((e) => e.id === "dogs")).toBe(false);
    // New Zealand: homes.co.nz's few (bathrooms, floor area, days listed when buying), none of Redfin's or Funda's types
    expect(sourceFor({ listings: { url: "x", channels: ["rent", "buy"], source: "homesnz" }, portals: [] })).toBe("homesnz");
    expect(entriesFor("homesnz", "rent").map((e) => e.id)).toEqual(["minBaths", "minM2", "maxM2"]);
    expect(entriesFor("homesnz", "buy").map((e) => e.id)).toEqual(["minBaths", "minM2", "maxM2", "maxDays"]);
    // Australia (view.com.au), Finland (Oikotie) and Sweden (HomeQ, rentals only): what each one's listings can answer
    expect(entriesFor("viewau", "rent").map((e) => e.id)).toEqual(["objectType", "minBaths"]);
    expect(entriesFor("viewau", "buy").map((e) => e.id)).toEqual(["objectType", "minBaths", "maxDays"]);
    expect(entriesFor("oikotie", "rent").map((e) => e.id)).toEqual(["objectType", "minM2", "maxM2"]);
    expect(entriesFor("oikotie", "buy").map((e) => e.id)).toEqual(["objectType", "minM2", "maxM2", "minYear", "maxYear", "newHome", "maxDays"]);
    expect(entriesFor("homeq", "rent").map((e) => e.id)).toEqual(["minM2", "maxM2", "student", "senior"]);
    expect(sourceFor({ listings: { url: "x", channels: ["rent"], source: "homeq" }, portals: [] })).toBe("homeq");
    // France (Bien'ici) and Czechia (Sreality)
    expect(entriesFor("bienici", "rent").map((e) => e.id)).toEqual(["objectType", "minM2", "maxM2", "student"]);
    expect(entriesFor("bienici", "buy").map((e) => e.id)).toEqual(["objectType", "minM2", "maxM2", "minYear", "maxYear", "newHome", "maxDays"]);
    expect(entriesFor("sreality", "rent").map((e) => e.id)).toEqual(["objectType", "minM2", "maxM2", "roomShare"]);
    expect(entriesFor("sreality", "buy").map((e) => e.id)).toEqual(["objectType", "minM2", "maxM2"]);
    expect(sourceFor({})).toBeNull();
  });

  test("defaults: students, income-restricted, 55+ and possible bait hidden for US rentals only", () => {
    expect(effective({}, "redfin", "rent")).toEqual({ student: "hide", incomeRestricted: "hide", senior: "hide", bait: "hide" });
    expect(effective({ student: "either" }, "redfin", "rent")).toEqual({ incomeRestricted: "hide", senior: "hide", bait: "hide" });
    expect(effective({}, "redfin", "buy")).toEqual({ senior: "hide" });
    expect(effective({}, "rightmove", "rent")).toEqual({ houseShare: "hide", retirement: "hide" });
    expect(effective({ dogs: true, garage: true }, "redfin", "rent")).toMatchObject({ dogs: true });
    expect(effective({ garage: true }, "redfin", "rent")).not.toHaveProperty("garage");
  });

  test("checks mirror the service's", () => {
    expect(check("student", home(["student"]), "hide")).toBe(false);
    expect(check("student", home([]), "hide")).toBe(true);
    expect(check("student", home(["student"]), "only")).toBe(true);
    expect(check("types", home(["house"]), "house,townhouse")).toBe(true);
    expect(check("types", home(["apartment"]), "house")).toBe(false);
    expect(check("types", home([]), "house")).toBe(true);
    expect(check("minBaths", home([], { baths: 1 }), 2)).toBe(false);
    expect(check("minBaths", home([]), 2)).toBe(true);
    expect(check("dogs", home(["dogs"]), true)).toBe(true);
    expect(check("dogs", home(["ok:dogs"]), true)).toBe(true);
    expect(check("dogs", home([]), true)).toBe(false);
    expect(check("walkScore", home([]), 70)).toBe(false);
    expect(check("maxHoa", home([]), 0)).toBe(true);
    expect(check("keywords", home([], { remarks: "Big PORCH, yard" }), "porch yard")).toBe(true);
  });

  test("passes: price and beds as the service, then every filter", () => {
    const h = home(["house"], { price: 1400, beds: 2 });
    expect(passes(h, { maxPrice: 1500, minBeds: 1, more: { types: "house" } })).toBe(true);
    expect(passes(h, { maxPrice: 1300 })).toBe(false);
    expect(passes(h, { more: { types: "apartment" } })).toBe(false);
    expect(passes({ ...h, price: undefined, units: { minPrice: 1000, maxPrice: 2000 } }, { maxPrice: 1200 })).toBe(true);
  });

  test("counts and upstream ids", () => {
    expect(activeCount({ student: "hide", dogs: true, roomShare: "either" }, "redfin", "rent")).toBe(1);
    expect(upstreamIds("redfin", "rent", { dogs: true, student: "hide", types: "house" })).toEqual(["dogs", "types"]);
  });

  test("sanitiseMore keeps what's valid, key by key", () => {
    const raw = { dogs: true, nope: true, student: "sometimes", types: "house,castle", minBaths: 2, moveIn: "2026-12-18", constructor: true, keywords: "x".repeat(150) };
    expect(sanitiseMore(raw)).toEqual({ dogs: true, minBaths: 2, moveIn: "2026-12-18", keywords: "x".repeat(100) });
    expect(sanitiseMore(Object.fromEntries(Array.from({ length: 1000 }, (_, i) => [`k${i}`, true])))).toEqual({});
    expect(sanitiseMore("x")).toEqual({});
  });
});

describe("old preferences", () => {
  test("propertyType and the include boxes become filters", () => {
    expect(withLegacy({ channel: "rent", propertyType: "houses" }, "redfin")).toEqual({ types: "house,townhouse" });
    expect(withLegacy({ channel: "rent", propertyType: "flats" }, "redfin")).toEqual({ types: "condo,apartment" });
    expect(withLegacy({ channel: "rent", propertyType: "houses" }, "rightmove")).toEqual({ propertyTypes: "detached,semi-detached,terraced,bungalow" });
    expect(withLegacy({ channel: "buy", propertyType: "any", includeShared: true, includeRetirement: true }, "rightmove")).toEqual({ houseShare: "either", sharedOwnership: "either", retirement: "either" });
    expect(withLegacy({ channel: "rent", propertyType: "houses", more: { types: "apartment" } }, "redfin")).toEqual({ types: "apartment" });
  });
});

describe("review fixes", () => {
  test("a home of no listed type fails a type filter", () => {
    expect(check("types", home(["otherType"]), "house")).toBe(false);
  });
});
