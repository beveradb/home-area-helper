/**
 * Property tests for the text handling in geocode.ts and for Geocoder.search on junk: nothing
 * typed or pasted may throw, fetch anything but the region's own files, or flood the list.
 */
import fc from "fast-check";
import { describe, expect, test } from "vitest";
import { cleanQuery, Geocoder, normalise, splitAddress, zipInAddress } from "./geocode";

const RUNS = { numRuns: 200 };

/** Pieces of addresses, postcodes and things people paste, so junk gets deep into each parser. */
const PIECES = [
  ..."0123456789",
  " ", "  ", ",", ", ", ".", "-", "/", "#", "'", "’", "`", "\t", "\n",
  "1620", "12a", "10-12", "4/2", "29201", "29208-1234", "PE1 1QL", "pe1", "SW1A", "SC", "S.C.", "USA", "U.S.A.", "UK", "South Carolina", "United States of America",
  "College St", "Main", "Street", "Rd", "Ave", "N", "Flat 2", "Apt 3B", "Suite", "University of", "station", "the", "of",
  "Café", "Ōtautahi", "İstanbul", "Straße", "ﬁ", "Ⅻ", "́", "\u0000", "‮", "﻿", "\uD800", "🏠", "👩‍👩‍👧", "مرحبا", "שלום", "日本",
  "<img src=x onerror=alert(1)>", "../", "..", "%2e%2e/", "?", "&", "=", "{c}", "{key}", "__proto__", "constructor",
  "geo:", "https://www.google.com/maps/", "@", "!3d", "!4d", "+", "87C4XX6C+W8", "XX6C+W8",
];
const pasted = fc.array(fc.constantFrom(...PIECES), { maxLength: 40 }).map((a) => a.join(""));
const junk = fc.oneof(fc.string(), fc.string({ unit: "binary" }), fc.string({ unit: "grapheme" }), pasted, pasted, pasted);

describe("address text helpers never throw on junk", () => {
  test("splitAddress", () => {
    fc.assert(
      fc.property(junk, (s) => {
        const r = splitAddress(s);
        return r === null || (typeof r.number === "string" && r.street.every((w) => typeof w === "string") && r.rest.every((w) => typeof w === "string"));
      }),
      RUNS,
    );
  });

  test("zipInAddress gives five digits or null", () => {
    fc.assert(fc.property(junk, (s) => { const z = zipInAddress(s); return z === null || /^\d{5}$/.test(z); }), RUNS);
  });

  test("normalise: only a-z, 0-9 and single spaces, and normalising twice changes nothing", () => {
    fc.assert(
      fc.property(junk, (s) => {
        const n = normalise(s);
        return /^(?:[a-z0-9]+(?: [a-z0-9]+)*)?$/.test(n) && normalise(n) === n;
      }),
      RUNS,
    );
  });

  test("cleanQuery leaves something to search whenever there was something besides commas and spaces", () => {
    fc.assert(
      fc.property(junk, (s) => {
        const q = cleanQuery(s);
        return typeof q === "string" && (!/[^,\s]/.test(s) || q.trim().length > 0);
      }),
      RUNS,
    );
  });

  test("long inputs stay quick (time-boxed)", () => {
    // ordinary text, 10,000 characters: well under a frame each
    const words = "Flat 2, 1620 College St, Columbia, SC 29208, USA ".repeat(200);
    for (const f of [splitAddress, cleanQuery, normalise, zipInAddress]) {
      const t0 = performance.now();
      f(words);
      expect(performance.now() - t0, f.name).toBeLessThan(50);
    }
  });
});

describe("Geocoder.search on junk", () => {
  const BASE = "https://data.test/us-sc";
  const row = (name: string, kind: string, x: number, y: number, ctx = "Columbia") => [name, kind, x, y, 100, ctx];
  const files: Record<string, unknown> = {
    "geocode/pc/292.json": { "29201": [-81.03, 34.0], "29208": [-81.02, 33.99] },
    "geocode/names/co.json": [row("Columbia", "city", -81.03, 34.0, ""), row("College Street", "suburb", -81.02, 33.99)],
    "geocode/names/ma.json": [row("Main Street", "neighbourhood", -81.03, 34.0)],
    "geocode/names/un.json": Array.from({ length: 40 }, (_, i) => row(`University ${i}`, "university", -81 + i / 1000, 34)),
    "geocode/find/keys/c.json": { col: 2, cof: 1 },
    "geocode/find/keys/s.json": { sta: -1, star: 3, sta_: 1 },
    "geocode/find/col.json": [row("College Cafe", "Cafe", -81.02, 33.99), row("Colonial Life Arena", "Arena", -81.03, 33.99)],
    "geocode/find/star.json": Array.from({ length: 20 }, (_, i) => row(`Starbucks ${i}`, "Cafe", -81 + i / 1000, 34)),
    "geocode/addr/keys/c.json": { col: 1 },
    "geocode/addr/keys/m.json": { mai: 1 },
    "geocode/addr/col.json": [["College Street", "Columbia, 29201", [["1620", -81.02447, 33.99882], ["1600", -81.0244, 33.9987]], [[1700, 1798, -81.03, 34.0, -81.02, 34.01]]]],
    "geocode/addr/mai.json": [["Main Street", "Columbia, 29201", [["", -81.03, 34.0]]]],
  };
  const calls: string[] = [];
  const fetchFn = (async (url: string) => {
    calls.push(String(url));
    const path = String(url).startsWith(`${BASE}/`) ? String(url).slice(BASE.length + 1) : null;
    const body = path === null ? undefined : files[path];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => JSON.parse(JSON.stringify(body)) } as Response;
  }) as unknown as typeof fetch;
  const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };
  const us = () => new Geocoder(BASE, fetchFn, { postcode: "us-zip", locale: "en-US", find, bbox: [-83.9, 31.6, -78, 35.7], centre: [-80.9, 33.9] });
  const gb = () => new Geocoder(BASE, fetchFn, { postcode: "uk", find, bbox: [-8.7, 49.8, 1.8, 60.9] });

  /** Every request stays under the region's own folder: no "..", no other host. */
  const inside = (u: string) => {
    const url = new URL(u);
    return url.origin === "https://data.test" && url.pathname.startsWith("/us-sc/geocode/") && !url.search && !/\.\.|%2e/i.test(u);
  };

  test("never throws, never fetches outside the base, never returns more than 8", async () => {
    await fc.assert(
      fc.asyncProperty(junk, fc.boolean(), fc.option(fc.tuple(fc.double({ min: -82, max: -80, noNaN: true }), fc.double({ min: 33, max: 35, noNaN: true })), { nil: undefined }), async (q, isUs, around) => {
        calls.length = 0;
        const r = await (isUs ? us() : gb()).search(q, around);
        expect(r.length).toBeLessThanOrEqual(8);
        for (const p of r) {
          expect(typeof p.label).toBe("string");
          expect(p.at.every(Number.isFinite)).toBe(true);
        }
        expect(calls.filter((c) => !inside(c))).toEqual([]);
      }),
      RUNS,
    );
  });

  test("resolve on junk never throws either", async () => {
    await fc.assert(
      fc.asyncProperty(junk, async (q) => {
        calls.length = 0;
        const r = await us().resolve(q);
        expect(r === null || r.at.every(Number.isFinite)).toBe(true);
        expect(calls.filter((c) => !inside(c))).toEqual([]);
      }),
      { numRuns: 100 },
    );
  });

  test("words that match many rows still give at most 8", async () => {
    expect((await us().search("starbucks")).length).toBeLessThanOrEqual(8);
    expect((await us().search("university")).length).toBe(8);
    expect(await us().search(",,,")).toEqual([]);
    expect(await us().search("../../../etc/passwd")).toEqual([]);
  });
});
