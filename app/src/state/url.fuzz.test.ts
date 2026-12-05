/**
 * Property tests for share links (`#s=`, v2 and v3) and 2019 links: anyone can make one, so
 * whatever is in it, decoding must not throw, and what comes out must be a search the app can
 * run safely: at most six places, on the map, with bounded times, known modes and filters.
 */
import fc from "fast-check";
import { describe, expect, test } from "vitest";
import { ALL_MODES } from "@homearea/engine";
import { entry, sanitiseMore } from "../homes/filters";
import { parseLegacyHash } from "./legacy";
import { newTarget, type SearchState, WALK_CHOICES } from "./types";
import { decodeSearch, encodeSearch, linkRegion, MAX_AREA_MILES, MAX_FALLBACK_MILES, MAX_MINUTES, MAX_RADIUS_MILES, MAX_TARGETS } from "./url";

const RUNS = { numRuns: 200 };
const GB: [number, number, number, number] = [-8.7, 49.8, 1.8, 60.9];
const INDICATORS = ["overall", "income", "crime"];

const b64url = (s: string) => {
  const bytes = new TextEncoder().encode(s);
  let bin = "";
  bytes.forEach((b) => (bin += String.fromCharCode(b)));
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
};
/** A share link around any JSON text (not only what JSON.stringify writes: "1e999" is Infinity). */
const linkOf = (json: string) => `#s=${b64url(json)}`;

/** Every value a decoded search may hold, checked against what the app will do with it. */
function assertSafe(s: SearchState | null, bbox?: [number, number, number, number], indicators?: string[]) {
  if (s === null) return;
  expect(s.targets.length).toBeGreaterThanOrEqual(1);
  expect(s.targets.length).toBeLessThanOrEqual(MAX_TARGETS);
  for (const t of s.targets) {
    expect(typeof t.id).toBe("string");
    expect(typeof t.label).toBe("string");
    expect(t.label.length).toBeLessThanOrEqual(200);
    if (t.at) {
      const [x, y] = t.at;
      expect(Number.isFinite(x) && Number.isFinite(y) && Math.abs(x) <= 180 && Math.abs(y) <= 90).toBe(true);
      if (bbox) expect(x >= bbox[0] && x <= bbox[2] && y >= bbox[1] && y <= bbox[3]).toBe(true);
    } else expect(t.at).toBeNull();
    expect(Object.getPrototypeOf(t.modes)).toBe(Object.prototype);
    for (const [m, v] of Object.entries(t.modes)) {
      expect(ALL_MODES).toContain(m);
      expect(Number.isInteger(v) && v! > 0 && v! <= MAX_MINUTES).toBe(true);
    }
    expect(t.fallbackMiles >= 0.1 && t.fallbackMiles <= MAX_FALLBACK_MILES).toBe(true);
    expect(t.maxMiles >= 0 && t.maxMiles <= MAX_RADIUS_MILES).toBe(true);
  }
  expect(["all", "any"]).toContain(s.combine);
  for (const [k, v] of Object.entries(s.filters.deprivation)) {
    expect(k).toMatch(/^[a-z]+$/);
    if (indicators) expect(indicators).toContain(k);
    expect(Number.isInteger(v) && v >= 2 && v <= 10).toBe(true);
  }
  expect(WALK_CHOICES).toContain(s.filters.walkability);
  const a = s.area;
  if (a?.kind === "circle") {
    expect(a.miles >= 0.1 && a.miles <= MAX_AREA_MILES).toBe(true);
    expect(typeof a.label).toBe("string");
    if (a.at) expect(a.at.every(Number.isFinite)).toBe(true);
  } else if (a?.kind === "bbox") {
    const [w, so, e, n] = a.bbox;
    expect(e > w && n > so).toBe(true);
    if (bbox) expect(w >= bbox[0] && e <= bbox[2] && so >= bbox[1] && n <= bbox[3]).toBe(true);
  } else expect(a).toBeNull();
  const p = s.prefs;
  expect(["buy", "rent"]).toContain(p.channel);
  expect(["any", "flats", "houses"]).toContain(p.propertyType);
  for (const k of ["minBeds", "maxBeds", "minPrice", "maxPrice"] as const)
    if (p[k] !== undefined) expect(Number.isInteger(p[k]) && p[k]! >= 0 && p[k]! <= 1e9).toBe(true);
  if (p.keywords !== undefined) expect(typeof p.keywords === "string" && p.keywords.length <= 100).toBe(true);
  if (p.more !== undefined) {
    expect(Object.keys(p.more).length).toBeLessThanOrEqual(40);
    for (const [k, v] of Object.entries(p.more)) expect(entry(k) && sanitiseMore({ [k]: v })).toEqual({ [k]: v });
  }
  // nothing reached Object.prototype
  expect(({} as Record<string, unknown>).polluted).toBeUndefined();
}

/** Values of the wrong type or out of range, for any field. */
const odd = fc.oneof(
  fc.jsonValue({ maxDepth: 2 }),
  fc.constantFrom(1e308, -1e308, -0, 5e-324, 120.4, 120.6, 0.05, -5, 1e9, 1e10, "20", "", "NaN", null, true, [1, 2], { walk: 10 }),
);
const coord = fc.oneof(odd, fc.tuple(fc.double(), fc.double()), fc.tuple(fc.double({ min: -8, max: 1 }), fc.double({ min: 50, max: 60 })));
const oddKeys = fc.oneof(fc.constantFrom(...ALL_MODES, "teleport", "constructor", "__proto__", "toString", "hasOwnProperty", "Walk", "<img>", "overall", "income", "crime", "bogus"), fc.string());
const oddRecord = fc.dictionary(oddKeys, odd, { maxKeys: 8 });
const target = fc.record({ l: odd, a: coord, m: fc.oneof(oddRecord, odd), f: fc.oneof(oddRecord, odd), r: odd, x: odd }, { requiredKeys: [] });
const area = fc.oneof(
  odd,
  fc.record({ k: fc.constantFrom("c", "b", "x"), l: odd, a: coord, mi: odd, b: fc.oneof(odd, fc.array(fc.oneof(fc.double(), odd), { maxLength: 5 })) }, { requiredKeys: [] }),
);
const link = fc.record(
  {
    v: fc.oneof(fc.constantFrom(2, 3), odd),
    g: fc.oneof(fc.constantFrom("gb", "us-sc", "zz-nowhere", "<script>", "__proto__", "constructor", "a".repeat(40)), odd),
    c: fc.oneof(fc.constantFrom("all", "any"), odd),
    t: fc.oneof(fc.array(fc.oneof(target, odd), { maxLength: 12 }), odd),
    f: fc.oneof(oddRecord, odd),
    w: odd,
    e: area,
    p: fc.oneof(fc.record({ channel: odd, propertyType: odd, minBeds: odd, maxBeds: odd, minPrice: odd, maxPrice: odd, keywords: odd, includeShared: odd }, { requiredKeys: [] }), odd),
  },
  { requiredKeys: [] },
);

describe("share links: decoding never throws and only gives safe searches", () => {
  test("structured links with odd values everywhere", () => {
    fc.assert(
      fc.property(link, fc.boolean(), (l, boxed) => {
        const hash = linkOf(JSON.stringify(l));
        const s = boxed ? decodeSearch(hash, GB, INDICATORS) : decodeSearch(hash);
        assertSafe(s, boxed ? GB : undefined, boxed ? INDICATORS : undefined);
        const g = linkRegion(hash);
        expect(g === null || /^[a-z][a-z0-9-]{0,31}$/.test(g)).toBe(true);
      }),
      { numRuns: 400 },
    );
  });

  test("random hashes: base64 junk, truncated links, any JSON, any text", () => {
    const valid = linkOf(JSON.stringify({ v: 3, c: "all", t: [{ l: "Leeds", a: [-1.54, 53.79], m: { walk: 20 } }], p: { channel: "buy" } }));
    const hash = fc.oneof(
      fc.string(),
      fc.string({ unit: "binary" }).map((s) => `#s=${s}`),
      fc.string({ unit: fc.constantFrom(..."ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_=+/") }).map((s) => `#s=${s}`),
      fc.integer({ min: 0, max: valid.length }).map((n) => valid.slice(0, n)),
      fc.jsonValue().map((j) => linkOf(JSON.stringify(j) ?? "")),
      fc.string({ unit: "binary" }).map((s) => linkOf(s)),
      fc.string().map((s) => `#a=1&s=${s}&b=2`),
    );
    fc.assert(
      fc.property(hash, (h) => {
        assertSafe(decodeSearch(h, GB, INDICATORS), GB, INDICATORS);
        linkRegion(h);
      }),
      RUNS,
    );
  });

  test("numbers JSON.stringify can't write: 1e999 (Infinity), -1e999, NaN-ish", () => {
    const s = decodeSearch(linkOf('{"v":3,"c":"all","t":[{"l":"x","a":[1e999,-1e999],"m":{"walk":1e999,"cycle":-1e999},"r":1e999,"x":-1e999}],"w":1e999,"f":{"overall":1e999},"e":{"k":"c","l":"y","a":[0,0],"mi":1e999}}'));
    assertSafe(s);
    expect(s!.targets[0]).toMatchObject({ at: null, modes: {}, fallbackMiles: 1, maxMiles: 0 });
    expect(s!.filters).toEqual({ deprivation: {}, walkability: 0 });
    expect(s!.area).toBeNull();
  });

  test("wrong types are dropped, not coerced: strings, null and arrays for numbers", () => {
    const s = decodeSearch(linkOf(JSON.stringify({ v: 3, c: "all", t: [{ l: { x: 1 }, a: ["-1.5", "53.8"], m: { walk: "20", cycle: [15], drive: null, bus: true }, r: "2", x: null }, { l: "y", a: [null, null] }] })));
    assertSafe(s);
    expect(s!.targets[0]).toMatchObject({ label: "", at: null, modes: {}, fallbackMiles: 1, maxMiles: 0 });
    expect(s!.targets[1].at).toBeNull(); // was [0, 0]: null read as zero, a pin off the coast of Africa
  });

  test("a link with ten thousand targets keeps six, quickly", () => {
    const t = Array.from({ length: 10_000 }, (_, i) => ({ l: `T${i}`, a: [-1.5, 53.8], m: { walk: 10 } }));
    const hash = linkOf(JSON.stringify({ v: 3, c: "any", t }));
    const t0 = performance.now();
    const s = decodeSearch(hash, GB)!;
    expect(performance.now() - t0).toBeLessThan(500);
    expect(s.targets.map((x) => x.label)).toEqual(["T0", "T1", "T2", "T3", "T4", "T5"]);
  });

  test("junk in the target list is skipped, not the whole link", () => {
    const s = decodeSearch(linkOf(JSON.stringify({ v: 2, c: "all", t: [null, 7, "x", [1], { l: "Leeds", a: [-1.54, 53.79], m: { walk: 20 }, f: { overall: 6 } }] })), GB)!;
    expect(s.targets).toHaveLength(1);
    expect(s.targets[0]).toMatchObject({ label: "Leeds", modes: { walk: 20 } });
    expect(s.filters.deprivation).toEqual({ overall: 6 });
  });

  test("unknown modes and the region's unknown filters are dropped", () => {
    const s = decodeSearch(linkOf(JSON.stringify({ v: 3, c: "all", t: [{ l: "x", a: [-1.5, 53.8], m: { walk: 10, teleport: 5, constructor: 5, toString: 9 } }], f: { overall: 6, bogus: 8, constructor: 9 } })), GB, INDICATORS)!;
    expect(s.targets[0].modes).toEqual({ walk: 10 });
    expect(s.filters.deprivation).toEqual({ overall: 6 });
  });

  test("__proto__ in a link pollutes nothing", () => {
    const json = '{"v":3,"c":"all","__proto__":{"polluted":1},"t":[{"l":"x","a":[-1.5,53.8],"m":{"__proto__":{"polluted":1},"walk":10},"__proto__":{"polluted":1}}],"f":{"__proto__":{"overall":9}},"p":{"__proto__":{"channel":"buy"}},"e":{"__proto__":{"k":"c"}}}';
    const s = decodeSearch(linkOf(json))!;
    assertSafe(s);
    expect(s.targets[0].modes).toEqual({ walk: 10 });
    expect(s.filters.deprivation).toEqual({});
    expect(s.prefs.channel).toBe("rent");
    expect(s.area).toBeNull();
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();
  });

  test("deeply nested or huge links don't throw", () => {
    const deep = "[".repeat(100_000) + "]".repeat(100_000);
    expect(decodeSearch(linkOf(`{"v":3,"c":"all","t":${deep}}`))).toBeNull();
    expect(decodeSearch(linkOf(`{"v":3,"c":"all","t":[{"l":"x","m":${"{\"a\":".repeat(50_000)}1${"}".repeat(50_000)}}]}`))).not.toBeNull();
    expect(linkRegion(linkOf(`{"v":3,"g":${deep},"t":[]}`))).toBe("gb"); // a share link, but its region isn't one
    const big = linkOf(JSON.stringify({ v: 3, c: "all", t: [{ l: "x".repeat(1_000_000), a: [-1.5, 53.8] }] }));
    expect(decodeSearch(big)!.targets[0].label).toHaveLength(200);
  });

  test("a region id that isn't one falls back to Great Britain; an unpublished one is passed on as it is", () => {
    const g = (v: unknown) => linkRegion(linkOf(JSON.stringify({ v: 3, c: "all", t: [], g: v })));
    expect(g("zz-nowhere")).toBe("zz-nowhere"); // decideRegion opens the first region for these
    for (const bad of ["<script>", "__proto__", "Us-SC", 5, null, ["gb"], "a".repeat(40)]) expect(g(bad)).toBe("gb");
  });
});

describe("share links: what's encoded comes back", () => {
  test("any search the app can make round-trips (to 5 decimal places)", () => {
    const at = fc.option(fc.tuple(fc.double({ min: -8, max: 1.8, noNaN: true }), fc.double({ min: 49.8, max: 60.9, noNaN: true })), { nil: null });
    const modes = fc.dictionary(fc.constantFrom(...ALL_MODES), fc.integer({ min: 1, max: MAX_MINUTES }));
    const tgt = fc.record({
      label: fc.string({ maxLength: 200 }),
      at,
      modes,
      fallbackMiles: fc.constantFrom(0.25, 0.5, 1, 2, 5, 30),
      maxMiles: fc.constantFrom(0, 1, 5, 100),
    });
    const search = fc.record({
      targets: fc.array(tgt, { minLength: 1, maxLength: MAX_TARGETS }),
      combine: fc.constantFrom("all" as const, "any" as const),
      dep: fc.dictionary(fc.constantFrom(...INDICATORS), fc.integer({ min: 2, max: 10 })),
      walk: fc.constantFrom(...WALK_CHOICES),
      channel: fc.constantFrom("buy" as const, "rent" as const),
      maxPrice: fc.option(fc.integer({ min: 1, max: 1e9 }), { nil: undefined }),
    });
    const r5 = (v: number) => Math.round(v * 1e5) / 1e5 + 0; // -0 is written as 0
    fc.assert(
      fc.property(search, (x) => {
        const s: SearchState = {
          targets: x.targets.map((t) => newTarget(t)),
          combine: x.combine,
          filters: { deprivation: x.dep, walkability: x.walk },
          area: null,
          prefs: { channel: x.channel, propertyType: "any", ...(x.maxPrice ? { maxPrice: x.maxPrice } : {}) },
        };
        const back = decodeSearch(`#${encodeSearch(s, "gb")}`, GB, INDICATORS)!;
        assertSafe(back, GB, INDICATORS);
        expect(back.combine).toBe(s.combine);
        expect(back.filters).toEqual(s.filters);
        expect(back.prefs.channel).toBe(s.prefs.channel);
        expect(back.prefs.maxPrice).toBe(s.prefs.maxPrice);
        back.targets.forEach((t, i) => {
          const want = s.targets[i];
          expect(t.label).toBe(want.label);
          expect(t.modes).toEqual(want.modes);
          expect(t.fallbackMiles).toBe(want.fallbackMiles);
          expect(t.maxMiles).toBe(want.maxMiles);
          // rounding to 5 places can only move a point on the box's edge out of it
          if (want.at && t.at) expect(t.at).toEqual([r5(want.at[0]), r5(want.at[1])]);
        });
      }),
      RUNS,
    );
  });
});

describe("2019 links never throw and convert to safe searches", () => {
  const legacyTarget = fc.record(
    {
      target: odd,
      walking: odd, cycling: odd, bus: odd, coach: odd, train: odd, driving: odd,
      deprivation: odd, income: odd, crime: odd, health: odd, education: odd, services: odd, environment: odd,
      fallbackradius: odd, maxradius: odd,
    },
    { requiredKeys: [] },
  );
  const legacy = fc.oneof(
    fc.record({ saved_date: odd, name: odd, targets: fc.oneof(fc.array(fc.oneof(legacyTarget, odd), { maxLength: 10 }), odd) }, { requiredKeys: [] }),
    fc.array(fc.oneof(legacyTarget, odd), { maxLength: 10 }),
    fc.jsonValue(),
  );

  test("structured 2019 searches with odd values", () => {
    fc.assert(
      fc.property(legacy, (l) => {
        const s = parseLegacyHash(`#${encodeURIComponent(JSON.stringify(l))}`);
        assertSafe(s);
        if (s) for (const t of s.targets) expect(t.label.trim()).not.toBe("");
      }),
      RUNS,
    );
  });

  test("any text after the #, including broken percent-encoding", () => {
    const hash = fc.oneof(
      fc.string(),
      fc.string({ unit: "binary" }).map((s) => `#${s}`),
      fc.array(fc.constantFrom("%", "%7B", "%5B", "%22", "%E0%A4%A", "%FF", "{", "[", "\"targets\":", ":", ",", "]", "}", "x"), { maxLength: 30 }).map((a) => `#${a.join("")}`),
    );
    fc.assert(fc.property(hash, (h) => assertSafe(parseLegacyHash(h))), RUNS);
  });
});

describe("home filters in links", () => {
  const IDS = ["dogs", "student", "types", "minBaths", "moveIn", "keywords", "garage", "constructor", "__proto__", "nope"];
  test("any filters object decodes to known filters with valid values, at most 40", () => {
    fc.assert(
      fc.property(fc.dictionary(fc.oneof(fc.constantFrom(...IDS), fc.string()), fc.jsonValue(), { maxKeys: 60 }), (more) => {
        const s = decodeSearch(linkOf(JSON.stringify({ v: 3, c: "all", t: [], e: { k: "b", l: "x", b: [-1, 51, 0, 52] }, p: { channel: "rent", more } })));
        assertSafe(s, GB, INDICATORS);
      }),
      RUNS,
    );
  });
});
