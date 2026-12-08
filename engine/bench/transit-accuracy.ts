/**
 * Public transport accuracy: our timetable areas against TravelTime's (both arrive-by searches at
 * the same time on the same day; pipeline/scripts/capture_traveltime_transit.py captures them).
 *
 *   npx tsx bench/transit-accuracy.ts --data ../pipeline/out/nl --refs <nl-traveltime.geojson> [--mode bus] [--tuning '{"accessCapS":900}']
 *
 * `--data` needs manifest.json (its `roads`), roads/walk and transit/; the manifest's `transit`, or
 * transit-meta.json when the manifest predates it. References for another day or arrival time
 * than the timetables' are left out (and counted).
 */

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import type { MultiPolygon, Position } from "geojson";
import { FsDataSource } from "../test/fsdata";
import { LocalProjection, type LngLat } from "../src/geo";
import { extendBBox, gridForBBox, unionBBox } from "../src/grid";
import type { TransitMode } from "../src/manifest";
import { closeMask, fillHoles } from "../src/morph";
import { contourMask } from "../src/contour";
import { computeReach, DEFAULT_TUNING, rasterizeReach, type RoadsMeta, WALK_MS } from "../src/surface";
import { computeTransitReach, DEFAULT_TRANSIT_TUNING, rasterizeTransit, TransitData, type TransitMeta, type TransitTuning } from "../src/transit";
import { fillEvenOdd } from "../src/zones";

interface Ref {
  mode: TransitMode;
  minutes: number;
  label: string;
  origin: LngLat;
  geom: MultiPolygon;
}

interface Score {
  mode: TransitMode;
  minutes: number;
  label: string;
  iou: number;
  areaRatio: number;
  ms: number;
  bytes: number;
  /** our area, for --geojson */
  geom?: MultiPolygon;
}

function args() {
  const a = process.argv.slice(2);
  const get = (k: string) => {
    const i = a.indexOf(`--${k}`);
    return i >= 0 ? a[i + 1] : undefined;
  };
  return { data: get("data")!, refs: get("refs")!, mode: get("mode"), tuning: get("tuning"), out: get("out"), geojson: get("geojson") };
}

function transitMeta(dir: string): TransitMeta {
  const m = JSON.parse(readFileSync(`${dir}/manifest.json`, "utf8"));
  if (m.transit) return m.transit;
  const t = JSON.parse(readFileSync(`${dir}/transit-meta.json`, "utf8"));
  return { stops: "transit/stops.bin", date: t.date, windowStartS: t.windowStartS, windowS: t.windowS, trips: t.trips, layers: t.layers, modes: t.modes };
}

async function scoreOne(dir: string, roads: RoadsMeta, data: TransitData, ref: Ref, tuning: TransitTuning): Promise<Score> {
  const t0 = performance.now();
  const before = data.bytesLoaded;
  const ds = new FsDataSource(dir);
  const limit = ref.minutes * 60;
  const walk = await computeReach(ds, roads, "walk", ref.origin, limit, DEFAULT_TUNING.walk);
  const proj = new LocalProjection(ref.origin);
  const cap = Math.min(tuning.accessCapS, limit);
  const half = cap * WALK_MS + 100;
  const eg = gridForBBox(proj, { minX: -half, minY: -half, maxX: half, maxY: half }, { minCellM: 20, maxCells: 250_000 });
  const egSecs = rasterizeReach(walk, eg, Math.min(limit, cap));
  const tr = await computeTransitReach(data, ref.mode, ref.origin, limit, (lon, lat) => {
    const c = eg.cellAt(...proj.toXY([lon, lat]));
    return c >= 0 ? egSecs[c] : Infinity;
  }, tuning);
  const rb = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
  for (const poly of ref.geom.coordinates) for (const p of poly[0]) extendBBox(rb, ...proj.toXY(p as LngLat));
  const grid = gridForBBox(proj, unionBBox(unionBBox(tr.bbox, walk.bbox), rb), { padM: 300, minCellM: 40, maxCells: 2_000_000 });
  const a = rasterizeTransit(tr, grid, limit);
  const b = rasterizeReach(walk, grid, Math.min(limit, tuning.walkOnlyCapS));
  let mine: Uint8Array = new Uint8Array(grid.size);
  for (let c = 0; c < mine.length; c++) if (Math.min(a[c], b[c]) <= limit) mine[c] = 1;
  mine = fillHoles(closeMask(mine, grid, tuning.closeRadiusM), grid, tuning.fillHolesM2);
  const theirs = new Int32Array(grid.size).fill(0);
  for (const poly of ref.geom.coordinates) {
    const rings = poly.map((ring: Position[]) =>
      ring.map((p) => {
        const [x, y] = proj.toXY(p as LngLat);
        return [(x - grid.x0) / grid.cellM, (y - grid.y0) / grid.cellM] as [number, number];
      }),
    );
    fillEvenOdd(rings, grid.w, grid.h, theirs, 1);
  }
  let inter = 0;
  let uni = 0;
  let na = 0;
  let nb = 0;
  for (let c = 0; c < grid.size; c++) {
    const m = mine[c];
    const t = theirs[c] === 1 ? 1 : 0;
    inter += m & t;
    uni += m | t;
    na += m;
    nb += t;
  }
  return { geom: contourMask(mine, grid), mode: ref.mode, minutes: ref.minutes, label: ref.label, iou: uni ? inter / uni : 1, areaRatio: nb ? na / nb : Infinity, ms: performance.now() - t0, bytes: data.bytesLoaded - before };
}

const median = (xs: number[]) => {
  const s = [...xs].sort((p, q) => p - q);
  return s.length ? (s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2) : NaN;
};

export function summarise(scores: Score[]): string {
  const lines = ["| Mode | Minutes | n | Median IoU | Lowest IoU | Median area ratio (ours / TravelTime) | Median time |", "|---|---|---|---|---|---|---|"];
  for (const mode of ["bus", "train", "transit"] as TransitMode[]) {
    for (const minutes of [30, 60]) {
      const s = scores.filter((x) => x.mode === mode && x.minutes === minutes);
      if (!s.length) continue;
      lines.push(`| ${mode} | ${minutes} | ${s.length} | ${median(s.map((x) => x.iou)).toFixed(2)} | ${Math.min(...s.map((x) => x.iou)).toFixed(2)} | ${median(s.map((x) => x.areaRatio)).toFixed(2)} | ${Math.round(median(s.map((x) => x.ms)))} ms |`);
    }
    const all = scores.filter((x) => x.mode === mode);
    if (all.length) lines.push(`| **${mode}** | all | ${all.length} | **${median(all.map((x) => x.iou)).toFixed(2)}** | | ${median(all.map((x) => x.areaRatio)).toFixed(2)} | |`);
  }
  return lines.join("\n");
}

async function main() {
  const a = args();
  const manifest = existsSync(`${a.data}/manifest.json`) ? JSON.parse(readFileSync(`${a.data}/manifest.json`, "utf8")) : null;
  const roads: RoadsMeta = manifest?.roads;
  const meta = transitMeta(a.data);
  const tuning: TransitTuning = { ...DEFAULT_TRANSIT_TUNING, ...(meta.tuning ?? {}), ...(a.tuning ? JSON.parse(a.tuning) : {}) };
  const data = new TransitData(new FsDataSource(a.data), meta);
  const fc = JSON.parse(readFileSync(a.refs, "utf8"));
  let skipped = 0;
  const refs: Ref[] = fc.features
    .map((f: { properties: { mode: TransitMode; minutes: number; label: string; origin: LngLat }; geometry: MultiPolygon }) => ({ ...f.properties, geom: f.geometry }))
    .filter((r: Ref & { arrival_time?: string }) => {
      const want = `${meta.date}T${String(Math.floor((meta.windowStartS + meta.windowS) / 3600)).padStart(2, "0")}:${String(((meta.windowStartS + meta.windowS) % 3600) / 60).padStart(2, "0")}`;
      if (!r.arrival_time?.startsWith(want)) {
        skipped++;
        return false;
      }
      return (!a.mode || r.mode === a.mode) && !!meta.modes[r.mode];
    });
  if (skipped) process.stderr.write(`${skipped} references are for another day or time than the timetables (${meta.date}): left out\n`);
  const scores: Score[] = [];
  for (const r of refs) {
    const s = await scoreOne(a.data, roads, data, r, tuning);
    scores.push(s);
    process.stderr.write(`${r.mode} ${r.minutes}m ${r.label}: IoU ${s.iou.toFixed(2)} ratio ${s.areaRatio.toFixed(2)} ${Math.round(s.ms)} ms\n`);
  }
  const table = summarise(scores);
  console.log(table);
  console.log(`transit bytes loaded (all searches): ${(data.bytesLoaded / 1e6).toFixed(1)} MB`);
  if (a.out) writeFileSync(a.out, JSON.stringify(scores.map(({ geom: _g, ...x }) => x), null, 1));
  if (a.geojson)
    writeFileSync(a.geojson, JSON.stringify({ type: "FeatureCollection", features: scores.map(({ geom, ...p }) => ({ type: "Feature", geometry: geom, properties: p })) }));
}

void main();
