import { readFileSync } from "node:fs";
import { FsDataSource } from "../test/fsdata";
import { computeReach } from "../src/surface";
import { haversineM } from "../src/geo";
import type { RoadMode } from "../src/roads";

const dir = process.argv[2];
const manifest = JSON.parse(readFileSync(`${dir}/manifest.json`, "utf8"));
const at: [number, number] = [Number(process.argv[3] ?? -0.25032), Number(process.argv[4] ?? 52.5746)];
for (const mode of ["walk", "cycle", "drive"] as RoadMode[]) {
  const ds = new FsDataSource(dir);
  const r = await computeReach(ds, manifest.roads, mode, at, 1200);
  let n = 0, maxD = 0, minT = Infinity;
  r.seconds.forEach((arr, s) => {
    const t = r.graph.tiles[s];
    arr.forEach((v, i) => {
      if (v <= 1200) {
        n++;
        maxD = Math.max(maxD, haversineM(at, [t.lonE6[i] / 1e6, t.latE6[i] / 1e6]));
      }
      if (v < minT) minT = v;
    });
  });
  console.log(mode, { tiles: r.graph.tiles.length, settled: r.settled, reached: n, maxDistM: Math.round(maxD), bytes: ds.bytesRead });
}
