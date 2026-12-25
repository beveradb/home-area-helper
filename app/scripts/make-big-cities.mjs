#!/usr/bin/env node
/**
 * src/data/big-cities.json, from the GeoNames snapshot (engine/plausible/towns.json): every city of
 * 150,000 or more in the countries we cover, as [lon, lat, thousands of people, name, region].
 * Place search uses it to prefer the big city's namesake (geocode.ts) and to know which region a
 * city named in a query is in (data/elsewhere.ts). Run after a new country: node scripts/make-big-cities.mjs
 */
import { readFileSync, writeFileSync } from "node:fs";

const towns = JSON.parse(readFileSync(new URL("../../engine/plausible/towns.json", import.meta.url), "utf8"));
const CODES = { IS: "isl" };
const names = JSON.parse(readFileSync(new URL("../src/seo/names.json", import.meta.url), "utf8"));
const regionOf = (cc, admin) => (cc === "US" ? `us-${admin.toLowerCase()}` : cc === "GB" && admin === "NIR" ? "nir" : (CODES[cc] ?? cc.toLowerCase()));
const r2 = (n) => Math.round(n * 100) / 100;
const rows = towns
  .map(([name, lon, lat, people, cc, admin]) => [r2(lon), r2(lat), Math.round(people / 1000), name.replace(/ City$/, ""), regionOf(cc, admin)])
  .filter(([, , thousands, , region]) => thousands >= 150 && names[region]);
writeFileSync(new URL("../src/data/big-cities.json", import.meta.url), `[\n${rows.map((r) => JSON.stringify(r)).join(",\n")}\n]\n`);
console.log(`${rows.length} cities`);
