/**
 * Accuracy benchmark: compare the engine's road-mode areas with reference isochrones
 * (TravelTime responses recovered from the legacy app's cache).
 *
 *   npm run bench:accuracy -w engine -- --data ../pipeline/out/gb --refs <traveltime-cache.geojson> [--out ../docs/ACCURACY.md] [--tuning tuning.json]
 *
 * Reference isochrones are "depart from origin" searches; the engine answers "arrive at
 * target". Walking and cycling are near-symmetric; driving differs on one-way systems, so
 * treat drive scores as a slight underestimate of agreement.
 */

import { readFileSync, writeFileSync } from "node:fs";
import type { MultiPolygon, Position } from "geojson";
import { FsDataSource } from "../test/fsdata";
import { LocalProjection, type LngLat } from "../src/geo";
import { extendBBox, gridForBBox, unionBBox } from "../src/grid";
import { closeMask, fillHoles } from "../src/morph";
import type { RoadMode } from "../src/roads";
import { computeReach, DEFAULT_TUNING, type ModeTuning, rasterizeReach, type RoadsMeta } from "../src/surface";
import { fillEvenOdd } from "../src/zones";

const MODE_MAP: Record<string, RoadMode> = { walking: "walk", cycling: "cycle", driving: "drive" };
const BANDS = [
  [0, 15],
  [16, 30],
  [31, 60],
  [61, 120],
] as const;

interface Ref {
  mode: RoadMode;
  minutes: number;
  origin: LngLat;
  geom: MultiPolygon;
  departure: string;
}

export interface Score {
  mode: RoadMode;
  minutes: number;
  origin: LngLat;
  iou: number;
  areaRatio: number; // engine / reference
  ms: number;
}

function args() {
  const a = process.argv.slice(2);
  const get = (k: string) => {
    const i = a.indexOf(`--${k}`);
    return i >= 0 ? a[i + 1] : undefined;
  };
  return { data: get("data") ?? "../pipeline/out/gb", refs: get("refs")!, out: get("out"), tuning: get("tuning"), only: get("mode"), limit: Number(get("limit") ?? 1e9) };
}

export function loadRefs(path: string, bbox: number[]): Ref[] {
  const fc = JSON.parse(readFileSync(path, "utf8"));
  const seen = new Set<string>();
  const out: Ref[] = [];
  for (const f of fc.features) {
    const mode = MODE_MAP[f.properties.mode];
    const minutes = f.properties.minutes as number;
    const origin = f.properties.origin as LngLat;
    if (!mode || minutes > 120) continue;
    if (origin[0] < bbox[0] || origin[0] > bbox[2] || origin[1] < bbox[1] || origin[1] > bbox[3]) continue;
    const key = `${mode}|${minutes}|${origin.join()}`;
    if (seen.has(key)) continue; // same query cached on several days
    seen.add(key);
    out.push({ mode, minutes, origin, geom: f.geometry, departure: f.properties.departure_time });
  }
  return out;
}

export async function scoreOne(dataDir: string, roads: RoadsMeta, ref: Ref, tuning: ModeTuning): Promise<Score> {
  const t0 = performance.now();
  const ds = new FsDataSource(dataDir);
  const limit = ref.minutes * 60;
  const reach = await computeReach(ds, roads, ref.mode, ref.origin, limit, tuning);
  const proj = new LocalProjection(ref.origin);
  let bbox = reach.bbox;
  const rb = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
  for (const poly of ref.geom.coordinates) for (const p of poly[0]) extendBBox(rb, ...proj.toXY(p as LngLat));
  bbox = unionBBox(bbox, rb);
  const grid = gridForBBox(proj, bbox, { padM: 300, minCellM: 25, maxCells: 1_500_000 });
  const secs = rasterizeReach(reach, grid, limit);
  let mine: Uint8Array = new Uint8Array(grid.size);
  for (let c = 0; c < mine.length; c++) if (secs[c] <= limit) mine[c] = 1;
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
  let a = 0;
  let b = 0;
  for (let c = 0; c < grid.size; c++) {
    const m = mine[c];
    const t = theirs[c] === 1 ? 1 : 0;
    inter += m & t;
    uni += m | t;
    a += m;
    b += t;
  }
  return { mode: ref.mode, minutes: ref.minutes, origin: ref.origin, iou: uni ? inter / uni : 1, areaRatio: b ? a / b : Infinity, ms: performance.now() - t0 };
}

const median = (xs: number[]) => {
  const s = [...xs].sort((p, q) => p - q);
  return s.length ? (s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2) : NaN;
};

export function summarise(scores: Score[]): string {
  const lines = ["| Mode | Minutes | n | Median IoU | Median area ratio (engine / TravelTime) | Median time |", "|---|---|---|---|---|---|"];
  for (const mode of ["walk", "cycle", "drive"] as RoadMode[]) {
    for (const [lo, hi] of BANDS) {
      const s = scores.filter((x) => x.mode === mode && x.minutes >= lo && x.minutes <= hi);
      if (!s.length) continue;
      lines.push(`| ${mode} | ${lo}–${hi} | ${s.length} | ${median(s.map((x) => x.iou)).toFixed(2)} | ${median(s.map((x) => x.areaRatio)).toFixed(2)} | ${Math.round(median(s.map((x) => x.ms)))} ms |`);
    }
    const all = scores.filter((x) => x.mode === mode);
    if (all.length)
      lines.push(`| **${mode}** | all | ${all.length} | **${median(all.map((x) => x.iou)).toFixed(2)}** | ${median(all.map((x) => x.areaRatio)).toFixed(2)} | |`);
  }
  return lines.join("\n");
}

async function main() {
  const a = args();
  const manifest = JSON.parse(readFileSync(`${a.data}/manifest.json`, "utf8"));
  const tuning: Record<RoadMode, ModeTuning> = structuredClone(DEFAULT_TUNING);
  const overrides = a.tuning ? JSON.parse(readFileSync(a.tuning, "utf8")) : manifest.tuning ?? {};
  for (const [m, o] of Object.entries(overrides) as [RoadMode, Record<string, unknown>][]) {
    const t = tuning[m];
    if (o.offNetworkCapS !== undefined) t.offNetworkCapS = o.offNetworkCapS as number;
    if (o.closeRadiusM !== undefined) t.closeRadiusM = o.closeRadiusM as number;
    if (o.fillHolesM2 !== undefined) t.fillHolesM2 = o.fillHolesM2 as number;
    if (o.overheadS !== undefined) t.overheadS = o.overheadS as number;
    if (o.classFactor) t.costs.classFactor = o.classFactor as number[];
    if (o.urbanFactor !== undefined) t.costs.urbanFactor = o.urbanFactor as number;
  }
  const refs = loadRefs(a.refs, manifest.bbox).filter((r) => !a.only || r.mode === a.only).slice(0, a.limit);
  const scores: Score[] = [];
  for (const r of refs) {
    try {
      const s = await scoreOne(a.data, manifest.roads, r, tuning[r.mode]);
      scores.push(s);
      process.stderr.write(`${r.mode} ${r.minutes}m @${r.origin.map((v) => v.toFixed(3))} IoU ${s.iou.toFixed(2)} ratio ${s.areaRatio.toFixed(2)}\n`);
    } catch (e) {
      process.stderr.write(`skip ${r.mode} ${r.minutes}m @${r.origin}: ${(e as Error).message}\n`);
    }
  }
  const table = summarise(scores);
  console.log(table);
  if (a.out) {
    const doc = readFileSync(a.out, "utf8");
    const start = "<!-- accuracy:start -->";
    const end = "<!-- accuracy:end -->";
    const block = `${start}\n_Generated ${new Date().toISOString().slice(0, 10)} by \`npm run bench:accuracy\` against data version ${manifest.version}._\n\n${table}\n${end}`;
    writeFileSync(a.out, doc.includes(start) ? doc.replace(new RegExp(`${start}[\\s\\S]*${end}`), block) : `${doc}\n${block}\n`);
  }
  writeFileSync("bench/last-scores.json", JSON.stringify(scores, null, 1));
}

if (process.argv[1]?.endsWith("accuracy.ts")) void main();
