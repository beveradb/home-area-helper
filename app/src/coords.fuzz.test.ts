/**
 * Property tests for coords.ts: every way of writing a point that it reads must come back as
 * that point, and nothing anyone can paste may throw or hang it.
 */
import fc from "fast-check";
import { describe, expect, test } from "vitest";
import type { LngLat } from "@homearea/engine";
import { decodePlusCode, encodePlusCode, formatPoint, parsePlace, recoverPlusCode, type ParsedPlace } from "./coords";

const RUNS = { numRuns: 200 };

/** A point anywhere, kept a little off the poles and the antimeridian (Plus Codes clamp there). */
const lat = fc.double({ min: -89.9, max: 89.9, noNaN: true, noDefaultInfinity: true });
const lng = fc.double({ min: -179.9, max: 179.9, noNaN: true, noDefaultInfinity: true });
const pt = fc.tuple(lng, lat);

const close = (a: LngLat, b: LngLat, tol: number) => Math.abs(a[0] - b[0]) <= tol && Math.abs(a[1] - b[1]) <= tol;

/** The point it read, or its other reading when the numbers could be either way round. */
function readsAs(p: ParsedPlace | null, want: LngLat, tol: number): boolean {
  if (p?.kind !== "point") return false;
  return close(p.at, want, tol) || (!!p.alt && close(p.alt, want, tol));
}

const wrapLng = (x: number) => ((((x + 180) % 360) + 360) % 360) - 180;

const hemi = (v: number, pos: string, neg: string) => (v < 0 ? neg : pos);

/** Degrees, minutes and seconds, floored so nothing rounds up to 60. */
function dmsParts(v: number) {
  const a = Math.abs(v);
  const d = Math.floor(a);
  const mf = (a - d) * 60;
  const m = Math.floor(mf);
  const s = Math.floor((mf - m) * 60 * 100) / 100;
  return { d, m, s, mDec: Math.floor(mf * 1000) / 1000 };
}

describe("every accepted format reads back to the point", () => {
  test("formatPoint, read back", () => {
    fc.assert(fc.property(pt, (p) => readsAs(parsePlace(formatPoint(p)), p, 1e-5)), RUNS);
  });

  test("decimal pairs, latitude first, with any separator people use", () => {
    const sep = fc.constantFrom(", ", ",", " , ", " ", "; ", "  ", "\t");
    const wrap = fc.constantFrom(["", ""], ["(", ")"], ["( ", " )"]);
    fc.assert(
      fc.property(pt, sep, wrap, fc.integer({ min: 1, max: 7 }), ([x, y], s, [o, c], dp) => {
        const text = `${o}${y.toFixed(dp)}${s}${x.toFixed(dp)}${c}`;
        // "12 34" with no decimals is deliberately not read as coordinates
        return readsAs(parsePlace(text), [+x.toFixed(dp), +y.toFixed(dp)], 1e-6);
      }),
      RUNS,
    );
  });

  test("decimal pairs, longitude first: read either way round", () => {
    fc.assert(fc.property(pt, ([x, y]) => readsAs(parsePlace(`${x.toFixed(6)}, ${y.toFixed(6)}`), [+x.toFixed(6), +y.toFixed(6)], 1e-6)), RUNS);
  });

  test("decimal degrees with N/S/E/W (any case, with or without °)", () => {
    const deg = fc.constantFrom("°", "º", "", " °");
    const lower = fc.boolean();
    fc.assert(
      fc.property(pt, deg, lower, ([x, y], d, lo) => {
        const h = (s: string) => (lo ? s.toLowerCase() : s);
        const text = `${Math.abs(y).toFixed(5)}${d} ${h(hemi(y, "N", "S"))}, ${Math.abs(x).toFixed(5)}${d} ${h(hemi(x, "E", "W"))}`;
        return readsAs(parsePlace(text), [x, y], 1e-5);
      }),
      RUNS,
    );
  });

  test("degrees, minutes and seconds, in ASCII and Unicode marks, hemisphere before or after", () => {
    const marks = fc.constantFrom(["°", "'", '"'], ["°", "′", "″"], ["º", "'", '"'], [" ", " ", " "], ["d", "m", "s"]);
    fc.assert(
      fc.property(pt, marks, fc.boolean(), fc.constantFrom(" ", ", ", "  "), ([x, y], [D, M, S], before, sep) => {
        const one = (v: number, pos: string, neg: string) => {
          const { d, m, s } = dmsParts(v);
          const h = hemi(v, pos, neg);
          const body = `${d}${D}${m}${M}${s}${S}`;
          return before ? `${h}${body}` : `${body}${h}`;
        };
        const text = `${one(y, "N", "S")}${sep}${one(x, "E", "W")}`;
        return readsAs(parsePlace(text), [x, y], 1e-5);
      }),
      RUNS,
    );
  });

  test("degrees and decimal minutes", () => {
    fc.assert(
      fc.property(pt, fc.constantFrom("'", "′"), ([x, y], M) => {
        const one = (v: number, pos: string, neg: string) => `${dmsParts(v).d}°${dmsParts(v).mDec}${M}${hemi(v, pos, neg)}`;
        return readsAs(parsePlace(`${one(y, "N", "S")} ${one(x, "E", "W")}`), [x, y], 1e-4);
      }),
      RUNS,
    );
  });

  test("map links built from the point", () => {
    const name = fc.constantFrom("", "Columbia", "Café Nero", "100% Pizza", "Ōtautahi");
    const links: ((x: string, y: string, n: string) => string)[] = [
      (x, y, n) => `https://www.google.com/maps/place/${encodeURIComponent(n || "Here")}/@${y},${x},17z/data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d${y}!4d${x}`,
      (x, y) => `https://www.google.com/maps?q=${y},${x}`,
      (x, y) => `https://www.google.co.uk/maps/search/${y},+${x}?entry=ttu`,
      (x, y) => `https://www.google.com/maps/@${y},${x},15z`,
      (x, y) => `https://www.google.com/maps/dir/?api=1&destination=${y},${x}`,
      (x, y, n) => `https://maps.apple.com/?ll=${y},${x}${n ? `&q=${encodeURIComponent(n)}` : ""}`,
      (x, y) => `https://maps.apple.com/?coordinate=${y},${x}`,
      (x, y) => `https://www.openstreetmap.org/?mlat=${y}&mlon=${x}#map=17/${y}/${x}`,
      (x, y) => `https://www.openstreetmap.org/#map=17/${y}/${x}`,
      (x, y) => `www.bing.com/maps?cp=${y}~${x}&lvl=15`,
      (x, y) => `geo:${y},${x}`,
      (x, y, n) => `geo:0,0?q=${y},${x}${n ? `(${encodeURIComponent(n)})` : ""}`,
    ];
    fc.assert(
      fc.property(pt, fc.integer({ min: 0, max: links.length - 1 }), name, ([x, y], i, n) => {
        const xs = x.toFixed(6);
        const ys = y.toFixed(6);
        return readsAs(parsePlace(links[i](xs, ys, n)), [+xs, +ys], 1e-6);
      }),
      RUNS,
    );
  });

  test("full Plus Codes encoded from the point decode to within one cell", () => {
    fc.assert(
      fc.property(pt, fc.constantFrom("", " Columbia, SC", ", Leeds"), (p, after) => {
        const code = encodePlusCode(p);
        expect(code).toMatch(/^[23456789CFGHJMPQRVWX]{8}\+[23456789CFGHJMPQRVWX]{2}$/);
        const at = decodePlusCode(code);
        // a 10-digit code is a 0.000125° square: its centre is within half of that
        return !!at && close(at, p, 0.000064) && readsAs(parsePlace(code + after), p, 0.000064);
      }),
      RUNS,
    );
  });

  test("short Plus Codes recovered from a point nearby", () => {
    // dropping 2, 4 or 6 characters needs a reference within half of 20°, 1° or 0.05°
    const drop = fc.constantFrom([2, 9], [4, 0.45], [6, 0.022]);
    fc.assert(
      fc.property(
        fc.tuple(lng, fc.double({ min: -80, max: 80, noNaN: true })),
        drop,
        fc.double({ min: -1, max: 1, noNaN: true }),
        fc.double({ min: -1, max: 1, noNaN: true }),
        (p, [n, reach], dx, dy) => {
          const short = encodePlusCode(p).slice(n);
          // a real reference is on the map: one past the antimeridian is the same place from the other side
          const near: LngLat = [wrapLng(p[0] + dx * reach), p[1] + dy * reach];
          const at = recoverPlusCode(short, near);
          return !!at && Math.abs(wrapLng(at[0] - p[0])) <= 0.000064 && Math.abs(at[1] - p[1]) <= 0.000064;
        },
      ),
      RUNS,
    );
  });
});

/** Pieces of things people paste, so junk gets deep into each parser before it fails. */
const PIECES = [
  ..."0123456789",
  ".", ",", ";", "-", "+", " ", "  ", "\t", "\n", "°", "º", "'", "′", "″", '"', "N", "S", "E", "W", "n", "s", "d", "m", ":", "(", ")",
  "https://", "www.google.com/maps/", "maps.apple.com/?", "openstreetmap.org/", "bing.com/maps?", "geo:", "maps.app.goo.gl/", "place/",
  "@", "!3d", "!4d", "?", "&", "=", "q=", "ll=", "cp=", "~", "#map=", "/", "%", "%2", "%E0%A4%A", "%FF", "%00", "+",
  "87C4", "XX6C", "+W8", "CFGHJMPQRVWX", "0000",
  "🏠", "👩‍👩‍👧", "مرحبا", "שלום", "‮", "‏", "\u0000", "\u0007", "﻿", "\uD800", "́", "İ", "ß",
  "999", "1e308", "NaN", "Infinity", "-0", "__proto__",
];
const pasted = fc.array(fc.constantFrom(...PIECES), { maxLength: 60 }).map((a) => a.join(""));

const junk = fc.oneof(
  fc.string(),
  fc.string({ unit: "binary" }),
  fc.string({ unit: "grapheme" }),
  pasted,
  pasted,
  fc.string({ unit: fc.constantFrom(",", ".", "'", '"', "°", "-", " "), maxLength: 2000 }),
);

/** A parse result that the app can use safely, whatever it is. */
function sane(p: ParsedPlace | null): boolean {
  if (p === null) return true;
  switch (p.kind) {
    case "point":
      return [p.at, ...(p.alt ? [p.alt] : [])].every(([x, y]) => Number.isFinite(x) && Number.isFinite(y) && Math.abs(x) <= 180 && Math.abs(y) <= 90);
    case "text":
      return typeof p.text === "string" && p.text.trim().length > 0;
    case "short-link":
      return true;
    case "short-plus-code":
      return typeof p.code === "string" && typeof p.locality === "string";
  }
}

describe("junk never throws, and answers quickly", () => {
  test("parsePlace on random text", () => {
    fc.assert(fc.property(junk, (s) => sane(parsePlace(s))), { numRuns: 400 });
  });

  test("a short Plus Code completed across the antimeridian stays on the map", () => {
    expect(recoverPlusCode(encodePlusCode([179, 10]).slice(2), [-179, 10])).toEqual([179.000063, 10.000063]);
    expect(recoverPlusCode(encodePlusCode([-179.9, 10]).slice(4), [179.9, 10])).toEqual([-179.899937, 10.000063]);
  });

  test("short Plus Code recovery and formatPoint on any numbers", () => {
    const anyNum = fc.oneof(fc.double(), fc.constantFrom(NaN, Infinity, -Infinity, 1e308, -0));
    fc.assert(
      fc.property(junk, anyNum, anyNum, (s, x, y) => {
        const at = recoverPlusCode(s, [x, y]);
        decodePlusCode(s);
        formatPoint([x, y]);
        return at === null || (Array.isArray(at) && at.length === 2);
      }),
      RUNS,
    );
  });

  test("10,000-character inputs of every awkward shape take under 50 ms", () => {
    const n = 10_000;
    const shapes = [
      "1" + " ".repeat(n) + "x", // was: more than a minute (spaces shared out every possible way)
      "1.5" + " ".repeat(n) + "x",
      "N 1" + " ".repeat(n) + "x",
      "1°" + "\t".repeat(n) + "x",
      "1 1 ".repeat(n / 4) + "x",
      "1,".repeat(n / 2),
      ",".repeat(n),
      "1".repeat(n),
      "°'\"".repeat(n / 3),
      "🏠".repeat(n / 2),
      "‮مرحبا".repeat(n / 6),
      "\u0000".repeat(n),
      "https://www.google.com/maps/" + "%".repeat(n),
      "https://www.google.com/maps/" + "@1.1,".repeat(n / 5),
      "https://www.google.com/maps?q=1" + "+".repeat(n) + "x",
      "https://www.google.com/maps/place/" + "%E0%A4%A".repeat(n / 8),
      "https://www.google.com/maps/" + "!3d1".repeat(n / 4),
      "geo:0,0?q=1," + " ".repeat(n) + "x",
      "geo:0,0?q=1,1" + " ".repeat(n) + "(x",
      "geo:" + "1".repeat(n),
      "8".repeat(n) + "+",
      "87C4XX6C+W8 " + "Columbia ".repeat(n / 9),
    ];
    parsePlace(shapes[0].slice(0, 50)); // warm up
    for (const s of shapes) {
      const t0 = performance.now();
      expect(sane(parsePlace(s))).toBe(true);
      const ms = performance.now() - t0;
      expect(ms, `${JSON.stringify(s.slice(0, 30))}… took ${ms.toFixed(0)} ms`).toBeLessThan(50);
    }
  });

  test("random 10,000-character inputs take under 50 ms each", () => {
    const long = fc.array(fc.constantFrom(...PIECES), { minLength: 2000, maxLength: 4000 }).map((a) => a.join("").slice(0, 10_000));
    fc.assert(
      fc.property(long, (s) => {
        const t0 = performance.now();
        parsePlace(s);
        return performance.now() - t0 < 50;
      }),
      { numRuns: 30 },
    );
  });
});
