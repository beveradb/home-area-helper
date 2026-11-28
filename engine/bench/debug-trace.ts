import { readFileSync } from "node:fs";
import { FsDataSource } from "../test/fsdata";
import { snapToGraph, DEFAULT_TUNING } from "../src/surface";
import { TiledGraph, SLOT_SHIFT, FOREIGN_BIT } from "../src/roads";
const dir = "../pipeline/out-dev/gb";
const manifest = JSON.parse(readFileSync(`${dir}/manifest.json`, "utf8"));
const g = new TiledGraph(new FsDataSource(dir), "walk", manifest.roads.walk.z);
const src = await snapToGraph(g, [-0.2420, 52.5726], DEFAULT_TUNING.walk);
console.log("sources", src.length, src.slice(0, 3));
const s0 = src[0];
const slot = Math.floor(s0.id / SLOT_SHIFT), v = s0.id % SLOT_SHIFT;
const t = g.tiles[slot];
console.log("tile", t.x, t.y, "n", t.n, "v", v, "in", t.inOffset[v], t.inOffset[v + 1]);
for (let e = t.inOffset[v]; e < t.inOffset[v + 1]; e++) {
  const ref = t.srcRef[e];
  console.log(" edge", e, "ref", ref & FOREIGN_BIT ? `F${ref & ~FOREIGN_BIT}` : ref, "cost", t.costDs[e] / 10);
}
console.log("tiles keys", g.tiles.map((x) => `${x.x}/${x.y}:${x.n}`).join(" "));
