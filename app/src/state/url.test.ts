import { describe, expect, test } from "vitest";
import { legacyToSearch, parseLegacyHash, readLegacySaved } from "./legacy";
import { loadSaved, SAVED_KEY, saveSearch } from "./saved";
import { DEFAULT_PREFS, newTarget, noFilters, type SearchState } from "./types";
import { EXAMPLES } from "../examples";
import { normaliseSearch } from "./types";
import { decodeSearch, encodeSearch, linkRegion } from "./url";

// The demo link that was live on homearea.info (see docs/legacy/LEGACY-APP.md)
const LEGACY_DEMO =
  "#%7B%22saved_date%22%3A%222022-08-03T08%3A58%3A23.453Z%22%2C%22targets%22%3A%5B%7B%22target%22%3A%22Peterborough%20railway%20station%2C%20PE1%201QL%22%2C%22walking%22%3A%2220%22%2C%22cycling%22%3A%2220%22%2C%22bus%22%3A%2220%22%2C%22coach%22%3A0%2C%22train%22%3A0%2C%22driving%22%3A%2220%22%2C%22deprivation%22%3A%227%22%2C%22income%22%3A0%2C%22crime%22%3A0%2C%22health%22%3A0%2C%22education%22%3A0%2C%22services%22%3A0%2C%22environment%22%3A0%2C%22fallbackradius%22%3A%221.%22%2C%22maxradius%22%3A%220.%22%2C%22minarea%22%3A%220.00001%22%2C%22simplify%22%3A%220.0001%22%2C%22buffer%22%3A%220.0001%22%7D%5D%7D";

const b64 = (o: unknown) => `#s=${btoa(JSON.stringify(o)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")}`;
const GB: [number, number, number, number] = [-8.7, 49.8, 1.8, 60.9];

describe("share URLs", () => {
  test("v3 round-trip keeps targets, modes, search-wide filters, area, radii and prefs", () => {
    const s: SearchState = {
      combine: "any",
      prefs: { ...DEFAULT_PREFS, channel: "buy", maxPrice: 400000 },
      filters: { deprivation: { overall: 7, crime: 0 }, walkability: 70 },
      area: { kind: "circle", label: "St Albans", at: [-0.3363, 51.7527], miles: 4 },
      targets: [
        newTarget({ label: "Café Nero, St Albans", at: [-0.3363, 51.7527], modes: { walk: 15, drive: 0 }, maxMiles: 5 }),
        newTarget({ label: "Unresolved", at: null, fallbackMiles: 2.5 }),
      ],
    };
    const hash = encodeSearch(s);
    expect(hash).toMatch(/^s=[A-Za-z0-9_-]+$/);
    const back = decodeSearch(`#${hash}`)!;
    expect(back.combine).toBe("any");
    expect(back.prefs.maxPrice).toBe(400000);
    expect(back.filters).toEqual({ deprivation: { overall: 7 }, walkability: 70 });
    expect(back.area).toEqual({ kind: "circle", label: "St Albans", at: [-0.3363, 51.7527], miles: 4 });
    expect(back.targets[0]).toMatchObject({ label: "Café Nero, St Albans", at: [-0.3363, 51.7527], modes: { walk: 15 }, maxMiles: 5 });
    expect(back.targets[1]).toMatchObject({ at: null, fallbackMiles: 2.5 });
  });

  test("a target-less search (map view + walkability) round-trips", () => {
    const s: SearchState = {
      combine: "all",
      prefs: DEFAULT_PREFS,
      filters: { deprivation: {}, walkability: 80 },
      area: { kind: "bbox", label: "the map view", bbox: [-2.65, 51.42, -2.53, 51.49] },
      targets: [newTarget()],
    };
    const back = decodeSearch(`#${encodeSearch(s)}`, GB)!;
    expect(back.area).toEqual(s.area);
    expect(back.filters.walkability).toBe(80);
    expect(back.targets[0].at).toBeNull();
  });

  test("v2 links (filters per target) merge into search-wide filters, strictest wins", () => {
    const v2 = { v: 2, c: "any", t: [{ l: "A", a: [-0.25, 52.57], m: { walk: 10 }, f: { overall: 5, income: 3 } }, { l: "B", a: null, m: {}, f: { overall: 8 } }] };
    const s = decodeSearch(b64(v2), GB)!;
    expect(s.filters).toEqual({ deprivation: { overall: 8, income: 3 }, walkability: 0 });
    expect(s.area).toBeNull();
    expect(s.targets).toHaveLength(2);
    expect(s.targets[0]).not.toHaveProperty("filters");
  });

  test("untrusted links are clamped: minutes ≤ 120, deciles 2–10, walkability bands, coordinates inside the region", () => {
    const evil = {
      v: 3, c: "all",
      t: [{ l: "x", a: [999, 52], m: { drive: 100000, walk: -5, "<img>": 10 }, r: 1e9, x: 1e9 }],
      f: { overall: 99, income: 1 }, w: 77, e: { k: "c", l: "Big", a: [-1, 52], mi: 1e9 },
    };
    const s = decodeSearch(b64(evil), GB)!;
    expect(s.targets[0]).toMatchObject({ at: null, modes: { drive: 120 }, fallbackMiles: 30, maxMiles: 100 });
    expect(s.filters).toEqual({ deprivation: { overall: 10 }, walkability: 70 }); // 77 snaps down to an offered 70
    expect(s.area).toMatchObject({ kind: "circle", miles: 50 });
    const outside = { ...evil, t: [{ ...evil.t[0], a: [-80, 33] }], e: { k: "b", l: "x", b: [-80, 33, -79, 34] } };
    const s2 = decodeSearch(b64(outside), GB)!;
    expect(s2.targets[0].at).toBeNull();
    expect(s2.area).toBeNull();
    expect(decodeSearch(b64({ v: 3, c: "all", t: [], w: 120 }), GB)).toBeNull(); // nothing to search
  });

  test("a region with an area: a place in its box but outside its ring is dropped, like one outside the box", () => {
    // North Carolina's clip ring (pipeline/hah/regions/us_nc.py)
    const area: [number, number][] = [
      [-82.2, 37.05], [-75.2, 37.05], [-75.2, 35.0], [-76.2, 34.2], [-77.6, 33.4], [-79.0, 33.4], [-80.0, 34.3], [-81.3, 34.35],
      [-82.6, 34.6], [-83.3, 34.5], [-84.9, 34.5], [-84.9, 35.5], [-84.2, 36.0], [-83.2, 36.6], [-82.2, 37.05],
    ];
    const bbox: [number, number, number, number] = [-84.9, 33.4, -75.2, 37.05];
    const link = (a: [number, number]) => b64({ v: 3, c: "all", t: [{ l: "x", a, m: { drive: 20 } }], e: { k: "c", l: "y", a, mi: 3 } });
    const atlanta: [number, number] = [-84.388, 33.749];
    const charlotte: [number, number] = [-80.8431, 35.2271];
    const inside = decodeSearch(link(charlotte), { bbox, area })!;
    expect(inside.targets[0].at).toEqual(charlotte);
    expect(inside.area).toMatchObject({ kind: "circle", at: charlotte });
    const outside = decodeSearch(link(atlanta), { bbox, area })!;
    expect(outside.targets[0]).toMatchObject({ label: "x", at: null }); // exactly as a point outside the box
    expect(outside.area).toMatchObject({ kind: "circle", at: null });
    expect(decodeSearch(link([-0.12, 51.5]), { bbox, area })!.targets[0].at).toBeNull();
    // a manifest without an area, and the box alone: as before
    expect(decodeSearch(link(atlanta), { bbox })!.targets[0].at).toEqual(atlanta);
    expect(decodeSearch(link(atlanta), bbox)!.targets[0].at).toEqual(atlanta);
    // a map view is a rectangle: its corners are held to the box, not the ring
    const view = decodeSearch(b64({ v: 3, c: "all", t: [], e: { k: "b", l: "", b: [-84.6, 33.6, -80, 36] } }), { bbox, area })!;
    expect(view.area).toMatchObject({ kind: "bbox", bbox: [-84.6, 33.6, -80, 36] });
  });

  test("garbage hashes decode to null", () => {
    expect(decodeSearch("#s=!!!")).toBeNull();
    expect(decodeSearch("#nothing")).toBeNull();
    expect(decodeSearch(b64({ v: 9, t: [] }))).toBeNull();
  });
});

describe("legacy imports", () => {
  test("the 2019 demo URL (strings, '1.' floats) converts", () => {
    const s = parseLegacyHash(LEGACY_DEMO)!;
    expect(s.combine).toBe("any");
    expect(s.targets).toHaveLength(1);
    const t = s.targets[0];
    expect(t.label).toBe("Peterborough railway station, PE1 1QL");
    expect(t.at).toBeNull();
    expect(t.modes).toEqual({ walk: 20, cycle: 20, bus: 20, drive: 20 });
    expect(s.filters).toEqual({ deprivation: { overall: 7 }, walkability: 0 });
    expect(t.fallbackMiles).toBe(1);
    expect(t.maxMiles).toBe(0);
  });

  test("2019 links are bounded too: at most 6 targets, radii capped", () => {
    const many = Array.from({ length: 20 }, (_, i) => ({ target: `Place ${i}`, walking: "10", fallbackradius: "999", maxradius: "999" }));
    const s = legacyToSearch({ targets: many })!;
    expect(s.targets).toHaveLength(6);
    expect(s.targets[0]).toMatchObject({ fallbackMiles: 30, maxMiles: 100 });
  });

  test("old array-only format, services→access, caps", () => {
    const s = legacyToSearch([{ target: "Leeds", driving: "300", services: "12", walking: "" }])!;
    expect(s.targets[0].modes).toEqual({ drive: 120 });
    expect(s.filters.deprivation).toEqual({ access: 10 });
  });

  test("v2 hashes and junk aren't treated as legacy", () => {
    expect(parseLegacyHash("#s=abc")).toBeNull();
    expect(parseLegacyHash("#hello")).toBeNull();
    expect(parseLegacyHash("#%7Bbroken")).toBeNull();
  });

  test("legacy saved searches are imported once", () => {
    localStorage.clear();
    localStorage.setItem("hah_saved_searches", JSON.stringify([{ saved_date: "2020-01-01", targets: [{ target: "York", walking: "10" }] }]));
    expect(readLegacySaved(localStorage)).toHaveLength(1);
    expect(loadSaved()).toHaveLength(1);
    expect(loadSaved()).toHaveLength(1); // not duplicated on the second load
    saveSearch("Mine", { targets: [], combine: "all", filters: noFilters(), area: null, prefs: DEFAULT_PREFS });
    expect(JSON.parse(localStorage.getItem(SAVED_KEY)!)).toHaveLength(2);
  });

  test("searches saved with per-target filters load with search-wide filters", () => {
    localStorage.clear();
    const old = { id: "s1", name: "Old", savedAt: "2026-11-28T10:00:00Z", search: { combine: "all", prefs: DEFAULT_PREFS, targets: [{ ...newTarget({ label: "York" }), filters: { overall: 6 } }] } };
    const odd = { id: "s2", name: "Odd", savedAt: "2026-11-28T10:00:00Z", search: { targets: [null, { ...newTarget({ label: "Leeds" }) }], filters: null } };
    localStorage.setItem(SAVED_KEY, JSON.stringify([old, { broken: true }, odd]));
    const [s, s2] = loadSaved();
    expect(loadSaved()).toHaveLength(2);
    expect(s2.search.targets).toHaveLength(1);
    expect(s.search.filters).toEqual({ deprivation: { overall: 6 }, walkability: 0 });
    expect(s.search.area).toBeNull();
    expect(s.search.targets[0]).not.toHaveProperty("filters");
  });

  test("blocked storage doesn't break loading, and saving reports why it failed", () => {
    const blocked = { getItem: () => { throw new Error("SecurityError"); }, setItem: () => { throw new Error("SecurityError"); } } as unknown as Storage;
    expect(loadSaved(blocked)).toEqual([]);
    expect(() => saveSearch("x", { targets: [], combine: "all", filters: noFilters(), area: null, prefs: DEFAULT_PREFS }, "gb", blocked)).toThrow(/isn't letting this site save/);
  });

  test("saved searches are tagged with their region; untagged ones are Great Britain's", () => {
    localStorage.clear();
    const search = { targets: [newTarget({ label: "York" })], combine: "all" as const, filters: noFilters(), area: null, prefs: DEFAULT_PREFS };
    localStorage.setItem(SAVED_KEY, JSON.stringify([{ id: "s1", name: "Before regions", savedAt: "2026-11-28T10:00:00Z", search }]));
    expect(loadSaved().map((s) => [s.name, s.region])).toEqual([["Before regions", "gb"]]);
    saveSearch("Charleston", search, "us-sc");
    saveSearch("Leeds", search); // no region given: Great Britain
    expect(loadSaved().map((s) => [s.name, s.region])).toEqual([["Leeds", "gb"], ["Charleston", "us-sc"], ["Before regions", "gb"]]);
    // the migration is written back the next time anything is saved
    expect(JSON.parse(localStorage.getItem(SAVED_KEY)!).map((s: { region: string }) => s.region)).toEqual(["gb", "us-sc", "gb"]);
    // 2019 saves were all Great Britain
    localStorage.clear();
    localStorage.setItem("hah_saved_searches", JSON.stringify([{ saved_date: "2020-01-01", targets: [{ target: "York", walking: "10" }] }]));
    expect(loadSaved()[0].region).toBe("gb");
  });
});

describe("regions in share links", () => {
  // Captured from the code before regions existed (2026-11-30): a Great Britain link must not change by a byte.
  const GB_EXAMPLE =
    "s=eyJ2IjozLCJjIjoiYWxsIiwidCI6W3sibCI6IkxlZWRzIHN0YXRpb24iLCJhIjpbLTEuNTQ3Niw1My43OTQ5XSwibSI6eyJjeWNsZSI6MzB9fV0sImYiOnsib3ZlcmFsbCI6Nn0sInciOjcwLCJwIjp7ImNoYW5uZWwiOiJyZW50IiwicHJvcGVydHlUeXBlIjoiYW55In19";
  const GB_AREA =
    "s=eyJ2IjozLCJjIjoiYW55IiwidCI6W3sibCI6IiIsImEiOm51bGwsIm0iOnt9fV0sImYiOnsib3ZlcmFsbCI6NiwiY3JpbWUiOjh9LCJ3Ijo3MCwiZSI6eyJrIjoiYyIsImwiOiJMZWVkcyIsImEiOlstMS41NDkxMiw1My44XSwibWkiOjN9LCJwIjp7ImNoYW5uZWwiOiJidXkiLCJwcm9wZXJ0eVR5cGUiOiJmbGF0cyIsIm1heFByaWNlIjozMDAwMDB9fQ";
  const area: SearchState = {
    targets: [{ id: "a", label: "", at: null, modes: {}, fallbackMiles: 1, maxMiles: 0 }],
    combine: "any",
    filters: { deprivation: { overall: 6, crime: 8 }, walkability: 70 },
    area: { kind: "circle", label: "Leeds", at: [-1.54912345, 53.8], miles: 3 },
    prefs: { channel: "buy", propertyType: "flats", maxPrice: 300000 },
  };

  test("a Great Britain link is byte-identical to one made before regions existed", () => {
    const example = normaliseSearch(EXAMPLES.gb.search);
    expect(encodeSearch(example)).toBe(GB_EXAMPLE);
    expect(encodeSearch(example, "gb")).toBe(GB_EXAMPLE);
    expect(encodeSearch(area)).toBe(GB_AREA);
    expect(encodeSearch(area, "gb")).toBe(GB_AREA);
  });

  test("another region's link carries its id, and reads back the same search", () => {
    const hash = encodeSearch(area, "us-sc");
    expect(hash).not.toBe(GB_AREA);
    expect(JSON.parse(atob(hash.slice(2).replace(/-/g, "+").replace(/_/g, "/")))).toMatchObject({ v: 3, g: "us-sc" });
    expect(linkRegion(`#${hash}`)).toBe("us-sc");
    expect(decodeSearch(`#${hash}`)).toMatchObject({ combine: "any", filters: area.filters, area: { label: "Leeds", miles: 3 } });
  });

  test("a link without a region means Great Britain; something that isn't a link names none", () => {
    expect(linkRegion(`#${GB_EXAMPLE}`)).toBe("gb");
    expect(linkRegion(b64({ v: 2, c: "all", t: [{ l: "York", a: [-1.08, 53.96], m: { walk: 10 } }] }))).toBe("gb");
    expect(linkRegion(b64({ v: 3, c: "all", t: [], g: "us-sc" }))).toBe("us-sc");
    for (const g of [7, "", "US-SC", "../etc", "a".repeat(40), null, { id: "x" }]) expect(linkRegion(b64({ v: 3, c: "all", t: [], g }))).toBe("gb");
    expect(linkRegion("")).toBeNull();
    expect(linkRegion("#hello")).toBeNull();
    expect(linkRegion("#s=!!!")).toBeNull();
    expect(linkRegion(b64({ v: 9, t: [] }))).toBeNull();
    expect(linkRegion(LEGACY_DEMO)).toBeNull(); // 2019 links are read by legacy.ts, and mean Great Britain
  });
});

describe("home filters in share links", () => {
  const withPrefs = (p: unknown) => `#s=${btoa(JSON.stringify({ v: 3, c: "all", t: [], e: { k: "b", l: "x", b: [-1, 51, 0, 52] }, p })).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")}`;

  test("round-trip by catalogue id", () => {
    const s = { targets: [], combine: "all" as const, filters: noFilters(), area: { kind: "bbox" as const, label: "x", bbox: [-1, 51, 0, 52] as [number, number, number, number] }, prefs: { ...DEFAULT_PREFS, more: { student: "either", dogs: true, types: "house" } } };
    expect(decodeSearch(encodeSearch(s))!.prefs.more).toEqual({ student: "either", dogs: true, types: "house" });
  });

  test("unknown ids and bad values are dropped one by one", () => {
    const back = decodeSearch(withPrefs({ channel: "rent", more: { dogs: true, nope: 1, student: "maybe", minBaths: 2 } }));
    expect(back!.prefs.more).toEqual({ dogs: true, minBaths: 2 });
  });

  test("a link without filters has none", () => {
    expect(decodeSearch(withPrefs({ channel: "rent" }))!.prefs.more).toBeUndefined();
  });
});
