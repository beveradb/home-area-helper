import { describe, expect, test } from "vitest";
import { legacyToSearch, parseLegacyHash, readLegacySaved } from "./legacy";
import { loadSaved, SAVED_KEY, saveSearch } from "./saved";
import { DEFAULT_PREFS, newTarget, type SearchState } from "./types";
import { decodeSearch, encodeSearch } from "./url";

// The demo link that was live on homearea.info (see docs/legacy/LEGACY-APP.md)
const LEGACY_DEMO =
  "#%7B%22saved_date%22%3A%222022-08-03T08%3A58%3A23.453Z%22%2C%22targets%22%3A%5B%7B%22target%22%3A%22Peterborough%20railway%20station%2C%20PE1%201QL%22%2C%22walking%22%3A%2220%22%2C%22cycling%22%3A%2220%22%2C%22bus%22%3A%2220%22%2C%22coach%22%3A0%2C%22train%22%3A0%2C%22driving%22%3A%2220%22%2C%22deprivation%22%3A%227%22%2C%22income%22%3A0%2C%22crime%22%3A0%2C%22health%22%3A0%2C%22education%22%3A0%2C%22services%22%3A0%2C%22environment%22%3A0%2C%22fallbackradius%22%3A%221.%22%2C%22maxradius%22%3A%220.%22%2C%22minarea%22%3A%220.00001%22%2C%22simplify%22%3A%220.0001%22%2C%22buffer%22%3A%220.0001%22%7D%5D%7D";

describe("v2 share URLs", () => {
  test("round-trip keeps targets, modes, filters, radii and prefs", () => {
    const s: SearchState = {
      combine: "any",
      prefs: { ...DEFAULT_PREFS, channel: "buy", maxPrice: 400000 },
      targets: [
        newTarget({ label: "Café Nero, St Albans", at: [-0.3363, 51.7527], modes: { walk: 15, drive: 0 }, filters: { overall: 7, crime: 0 }, maxMiles: 5 }),
        newTarget({ label: "Unresolved", at: null, fallbackMiles: 2.5 }),
      ],
    };
    const hash = encodeSearch(s);
    expect(hash).toMatch(/^s=[A-Za-z0-9_-]+$/);
    const back = decodeSearch(`#${hash}`)!;
    expect(back.combine).toBe("any");
    expect(back.prefs.maxPrice).toBe(400000);
    expect(back.targets[0]).toMatchObject({ label: "Café Nero, St Albans", at: [-0.3363, 51.7527], modes: { walk: 15 }, filters: { overall: 7 }, maxMiles: 5 });
    expect(back.targets[1]).toMatchObject({ at: null, fallbackMiles: 2.5 });
  });

  test("untrusted links are clamped: minutes ≤ 120, deciles 2–10, coordinates inside the region", () => {
    const evil = { v: 2, c: "all", t: [{ l: "x", a: [999, 52], m: { drive: 100000, walk: -5, "<img>": 10 }, f: { overall: 99, income: 1 }, r: 1e9, x: 1e9 }] };
    const hash = `#s=${btoa(JSON.stringify(evil)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "")}`;
    const s = decodeSearch(hash, [-8.7, 49.8, 1.8, 60.9])!;
    expect(s.targets[0]).toMatchObject({ at: null, modes: { drive: 120 }, filters: { overall: 10 }, fallbackMiles: 30, maxMiles: 100 });
    const outside = { ...evil, t: [{ ...evil.t[0], a: [-80, 33] }] };
    const h2 = `#s=${btoa(JSON.stringify(outside)).replace(/=+$/, "")}`;
    expect(decodeSearch(h2, [-8.7, 49.8, 1.8, 60.9])!.targets[0].at).toBeNull();
  });

  test("garbage hashes decode to null", () => {
    expect(decodeSearch("#s=!!!")).toBeNull();
    expect(decodeSearch("#nothing")).toBeNull();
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
    expect(t.filters).toEqual({ overall: 7 });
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
    expect(s.targets[0].filters).toEqual({ access: 10 });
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
    saveSearch("Mine", { targets: [], combine: "all", prefs: DEFAULT_PREFS });
    expect(JSON.parse(localStorage.getItem(SAVED_KEY)!)).toHaveLength(2);
  });

  test("blocked storage doesn't break loading, and saving reports why it failed", () => {
    const blocked = { getItem: () => { throw new Error("SecurityError"); }, setItem: () => { throw new Error("SecurityError"); } } as unknown as Storage;
    expect(loadSaved(blocked)).toEqual([]);
    expect(() => saveSearch("x", { targets: [], combine: "all", prefs: DEFAULT_PREFS }, blocked)).toThrow(/isn't letting this site save/);
  });
});
