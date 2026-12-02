/**
 * Search a region's place index from the command line, exactly as the app does:
 *
 *   npx tsx scripts/find.ts us-sc "612 joan st columbia sc"            # live data
 *   npx tsx scripts/find.ts gb "40 Iden Crescent, Staplehurst" --data http://localhost:8788
 *   npx tsx scripts/find.ts gb --near -1.55,53.8 "station road"       # ranked around a point
 *   echo "q1\nq2" | npx tsx scripts/find.ts gb --json -               # one query per line
 *
 * Prints the first five results: label, detail, kind, and [lon, lat].
 */
import { readFileSync } from "node:fs";
import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { geocoderFor } from "../src/geocode";

const args = process.argv.slice(2);
const opt = (name: string) => {
  const i = args.indexOf(name);
  return i >= 0 ? args.splice(i, 2)[1] : undefined;
};
const data = opt("--data") ?? process.env.HAH_DATA_URL ?? "https://data.homearea.info";
const nearArg = opt("--near");
const json = args.includes("--json") ? (args.splice(args.indexOf("--json"), 1), true) : false;
const [region, ...rest] = args;
if (!region || !rest.length) {
  console.error('usage: find.ts <region> [--data URL] [--near lon,lat] [--json] "query" | -');
  process.exit(2);
}
const index: RegionsIndex = await (await fetch(`${data}/regions.json`, { cache: "no-store" })).json();
const entry = index.regions.find((r) => r.id === region);
if (!entry) throw new Error(`no region ${region} at ${data} (have ${index.regions.map((r) => r.id).join(", ")})`);
const base = `${data}/${entry.path}`;
const manifest = (await (await fetch(`${base}/manifest.json`)).json()) as RegionManifest;
const geo = geocoderFor(manifest, base);
const near = nearArg ? (nearArg.split(",").map(Number) as [number, number]) : undefined;
const queries = rest[0] === "-" ? readFileSync(0, "utf8").split("\n").filter((l) => l.trim()) : [rest.join(" ")];
for (const q of queries) {
  const results = (await geo.search(q, near)).slice(0, 5);
  if (json) console.log(JSON.stringify({ q, results }));
  else {
    console.log(`\n${q}`);
    if (!results.length) console.log("  (nothing)");
    for (const r of results) console.log(`  ${r.label}  |  ${r.detail}  |  ${r.kind}  |  ${r.at.join(", ")}`);
  }
}
