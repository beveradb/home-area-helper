/**
 * Grid-search a mode's tuning against the reference isochrones; prints median IoU per
 * candidate, best first. Used to produce pipeline/hah/regions/gb_tuning.json.
 *
 *   npx tsx bench/tune.ts --data ../pipeline/out/gb --refs <geojson> --mode drive
 */

import { readFileSync } from "node:fs";
import type { RoadMode } from "../src/roads";
import { DEFAULT_TUNING, type ModeTuning } from "../src/surface";
import { loadRefs, scoreOne } from "./accuracy";

const a = process.argv.slice(2);
const get = (k: string, d?: string) => {
  const i = a.indexOf(`--${k}`);
  return i >= 0 ? a[i + 1] : d;
};
const data = get("data", "../pipeline/out/gb")!;
const mode = get("mode", "drive") as RoadMode;
const manifest = JSON.parse(readFileSync(`${data}/manifest.json`, "utf8"));
const refs = loadRefs(get("refs")!, manifest.bbox).filter((r) => r.mode === mode);

const median = (xs: number[]) => {
  const s = [...xs].sort((p, q) => p - q);
  return s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2;
};

function candidates(): { label: string; t: ModeTuning }[] {
  const base = DEFAULT_TUNING[mode];
  const out: { label: string; t: ModeTuning }[] = [];
  if (mode === "drive") {
    for (const f of (get("factors", "1.2,1.5,1.8") as string).split(",").map(Number))
      for (const urban of (get("urban", "1.5,2.5,3.5") as string).split(",").map(Number))
        for (const over of (get("overhead", "180,360") as string).split(",").map(Number))
          for (const close of [400])
            out.push({
              label: `factor ${f} urban ${urban} overhead ${over} close ${close}`,
              t: { ...base, closeRadiusM: close, fillHolesM2: 3_000_000, overheadS: over, costs: { classFactor: new Array(16).fill(f), urbanFactor: urban } },
            });
  } else {
    for (const cap of [60, 120, 240])
      for (const close of [30, 60, 120])
        for (const f of mode === "cycle" ? [0.75, 0.85, 1.0] : [1.0])
          out.push({
            label: `cap ${cap} close ${close} factor ${f}`,
            t: { ...base, offNetworkCapS: cap, closeRadiusM: close, costs: { classFactor: new Array(16).fill(f), urbanFactor: 1 } },
          });
  }
  return out;
}

const results: { label: string; iou: number; ratio: number }[] = [];
for (const c of candidates()) {
  const scores = [];
  for (const r of refs) {
    try {
      scores.push(await scoreOne(data, manifest.roads, r, c.t));
    } catch {
      /* origin without network */
    }
  }
  const row = { label: c.label, iou: median(scores.map((s) => s.iou)), ratio: median(scores.map((s) => s.areaRatio)) };
  results.push(row);
  console.error(`${row.label}: IoU ${row.iou.toFixed(3)} ratio ${row.ratio.toFixed(2)} (n=${scores.length})`);
}
results.sort((p, q) => q.iou - p.iou);
console.log(JSON.stringify(results.slice(0, 5), null, 1));
