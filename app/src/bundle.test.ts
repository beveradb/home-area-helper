import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { expect, test } from "vitest";

// The map is a chunk of its own (map/lazy.tsx), so the app starts without MapLibre (2.63.0: the main
// chunk 400 KB -> 200 KB gzipped). One static import of it from the rest of the app would quietly
// put it back. Only these files may import the map's libraries, or map/style.ts, statically:
const MAP_SIDE = [/^map\/MapView\.tsx$/, /^map\/style\.ts$/, /^map\/cityLayer\.ts$/ /* imported by MapView alone */, /^map\/instance\.ts$/, /^homes\//, /^worker\//, /\.test\.tsx?$/];
const HEAVY = /^import\s+(?!type\b)[^;]*?from\s+"(maplibre-gl|@protomaps\/basemaps|pmtiles|(\.\.?\/)+(map\/)?style|\.\/MapView|(\.\.?\/)+map\/MapView)"/m;

const src = resolve(process.cwd(), "src"); // vitest runs from app/
const files = (dir: string): string[] => readdirSync(dir).flatMap((f) => (statSync(join(dir, f)).isDirectory() ? files(join(dir, f)) : /\.tsx?$/.test(f) ? [join(dir, f)] : []));

test("nothing outside the map's own chunk imports MapLibre, pmtiles, the basemap style or MapView", () => {
  const offenders = files(src)
    .map((f) => relative(src, f))
    .filter((f) => !MAP_SIDE.some((r) => r.test(f)))
    .filter((f) => HEAVY.test(readFileSync(join(src, f), "utf8")));
  expect(offenders).toEqual([]);
});

test("the towns' map layer stays in the map's chunk: only MapView imports it", () => {
  const importers = files(src).filter((f) => /from\s+"[^"]*cityLayer"/.test(readFileSync(f, "utf8"))).map((f) => relative(src, f));
  expect(importers).toEqual(["map/MapView.tsx"]);
});
