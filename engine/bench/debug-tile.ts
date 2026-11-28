import { readFileSync } from "node:fs";
import { parseRoadTile, FOREIGN_BIT } from "../src/roads";
const t = parseRoadTile(new Uint8Array(readFileSync(process.argv[2])));
let sum = 0, foreign = 0, maxIn = 0;
for (let e = 0; e < t.m; e++) { sum += t.costDs[e]; if (t.srcRef[e] & FOREIGN_BIT) foreign++; }
for (let v = 0; v < t.n; v++) maxIn = Math.max(maxIn, t.inOffset[v + 1] - t.inOffset[v]);
console.log({ n: t.n, m: t.m, f: t.foreignTile.length, meanCostS: sum / t.m / 10, foreign, maxIn, last: t.inOffset[t.n], flags1: t.flags.filter((x) => x & 1).length });
