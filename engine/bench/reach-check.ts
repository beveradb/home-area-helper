/**
 * A quick plausibility check of a built region: the area reached in N minutes from a point by
 * walking, cycling and public transport (each mode the timetables offer), as the engine draws it.
 * Transit should reach far more than walking from a city's main station (the Vancouver lesson of
 * 2026-12-09: a region shipped with its big feeds at zero connections).
 *
 *   npx tsx bench/reach-check.ts --data ../pipeline/out/hk --at 114.1582,22.2819 [--minutes 30]
 */

import { existsSync, readFileSync } from "node:fs";
import { FsDataSource } from "../test/fsdata";
import { LocalProjection, type LngLat } from "../src/geo";
import { gridForBBox, unionBBox } from "../src/grid";
import type { TransitMode } from "../src/manifest";
import { closeMask, fillHoles } from "../src/morph";
import { computeReach, DEFAULT_TUNING, rasterizeReach, type RoadsMeta, WALK_MS } from "../src/surface";
import { computeTransitReach, DEFAULT_TRANSIT_TUNING, rasterizeTransit, TransitData, type TransitMeta } from "../src/transit";

function arg(name: string): string | undefined {
  const a = process.argv.slice(2);
  const i = a.indexOf(`--${name}`);
  return i >= 0 ? a[i + 1] : undefined;
}

async function main() {
  const dir = arg("data")!;
  const at = arg("at")!.split(",").map(Number) as LngLat;
  const limit = Number(arg("minutes") ?? 30) * 60;
  const manifest = JSON.parse(readFileSync(`${dir}/manifest.json`, "utf8"));
  const roads: RoadsMeta = manifest.roads;
  const ds = new FsDataSource(dir);
  const proj = new LocalProjection(at);
  const km2 = (cells: number, cellM: number) => (cells * cellM * cellM) / 1e6;
  for (const mode of ["walk", "cycle"] as const) {
    const r = await computeReach(ds, roads, mode, at, limit, DEFAULT_TUNING[mode]);
    const grid = gridForBBox(proj, r.bbox, { padM: 300, minCellM: 40, maxCells: 2_000_000 });
    const secs = rasterizeReach(r, grid, limit);
    let n = 0;
    for (let c = 0; c < grid.size; c++) if (secs[c] <= limit) n++;
    console.log(`${mode} ${limit / 60} min: ${km2(n, grid.cellM).toFixed(1)} km²`);
  }
  const meta: TransitMeta | undefined = manifest.transit ?? (existsSync(`${dir}/transit-meta.json`) ? JSON.parse(readFileSync(`${dir}/transit-meta.json`, "utf8")) : undefined);
  if (!meta) return;
  const tuning = { ...DEFAULT_TRANSIT_TUNING, ...(meta.tuning ?? {}) };
  const data = new TransitData(ds, meta);
  for (const mode of Object.keys(meta.modes) as TransitMode[]) {
    const walk = await computeReach(ds, roads, "walk", at, limit, DEFAULT_TUNING.walk);
    const cap = Math.min(tuning.accessCapS, limit);
    const half = cap * WALK_MS + 100;
    const eg = gridForBBox(proj, { minX: -half, minY: -half, maxX: half, maxY: half }, { minCellM: 20, maxCells: 250_000 });
    const egSecs = rasterizeReach(walk, eg, cap);
    const tr = await computeTransitReach(data, mode, at, limit, (lon, lat) => {
      const c = eg.cellAt(...proj.toXY([lon, lat]));
      return c >= 0 ? egSecs[c] : Infinity;
    }, tuning);
    const grid = gridForBBox(proj, unionBBox(tr.bbox, walk.bbox), { padM: 300, minCellM: 40, maxCells: 2_000_000 });
    const a = rasterizeTransit(tr, grid, limit);
    const b = rasterizeReach(walk, grid, Math.min(limit, tuning.walkOnlyCapS));
    let mine: Uint8Array = new Uint8Array(grid.size);
    for (let c = 0; c < mine.length; c++) if (Math.min(a[c], b[c]) <= limit) mine[c] = 1;
    mine = fillHoles(closeMask(mine, grid, tuning.closeRadiusM), grid, tuning.fillHolesM2);
    let n = 0;
    for (let c = 0; c < mine.length; c++) n += mine[c];
    console.log(`${mode} ${limit / 60} min: ${km2(n, grid.cellM).toFixed(1)} km²`);
  }
}

void main();
