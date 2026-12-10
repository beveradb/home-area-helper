/**
 * Does the live listings service take what the app sends? For every region with listings, the
 * requests the app builds (defaults, and every filter set) go to POST /v1/check, which validates
 * them as /v1/listings would without asking any source; and /healthz's catalogue hash is compared
 * with this checkout's listings/hah_listings/filters.json. Exits 1 when a request is refused (then a
 * different catalogue is named as the likely cause); a different catalogue alone is a warning.
 *
 *   npx tsx scripts/listings-contract.ts                      # live data and services
 *   npx tsx scripts/listings-contract.ts --listings http://localhost:8080 --data http://localhost:8788
 *
 * Run by the live checks (.github/workflows/live-checks.yml) and by listings/deploy.sh. Born of
 * 2026-12-05, when an old service deployed over a new one refused every lookup while /healthz said ok.
 */
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { contractRequests } from "../src/homes/contract";
import type { Channel } from "../src/homes/types";

const args = process.argv.slice(2);
const opt = (name: string) => {
  const i = args.indexOf(name);
  return i >= 0 ? args.splice(i, 2)[1] : undefined;
};
const data = opt("--data") ?? process.env.HAH_DATA_URL ?? "https://data.homearea.info";
const override = opt("--listings");
const headers = { "Content-Type": "application/json", "User-Agent": "homearea-live-checks/1.0" };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

const local = createHash("sha256")
  .update(readFileSync(new URL("../../listings/hah_listings/filters.json", import.meta.url)))
  .digest("hex")
  .slice(0, 12);

type WithListings = RegionManifest & { listings?: { url: string; channels: Channel[] }; portals?: string[]; area?: [number, number][] };

const inRing = (x: number, y: number, ring: [number, number][]) => {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
};

/** A point inside the region's data: its box's middle, or the nearest point to it inside its area ring. */
function pointIn(m: WithListings): [number, number] {
  const [w, s, e, n] = m.bbox;
  const mid: [number, number] = [(w + e) / 2, (s + n) / 2];
  const ring = m.area;
  if (!ring || inRing(mid[0], mid[1], ring)) return mid;
  let best: [number, number] = mid;
  let bestD = Infinity;
  for (let i = 1; i < 40; i++)
    for (let j = 1; j < 40; j++) {
      const x = w + ((e - w) * i) / 40;
      const y = s + ((n - s) * j) / 40;
      const d = Math.hypot(x - mid[0], y - mid[1]);
      if (d < bestD && inRing(x, y, ring)) [best, bestD] = [[x, y], d];
    }
  return best;
}
/**
 * One /v1/check request. It takes 60 requests a minute from one address, and there are four for
 * each of sixty-odd regions: paced under that by the caller, and a 429 waits as long as it says
 * before asking again. A gateway error (Cloudflare's HTML 502 page) or a dropped connection is the
 * service restarting, as during a deploy (three Utah lookups in a row on 2026-12-09, none since):
 * asked once more, after the restart. /v1/check asks no source, so this costs nobody anything;
 * any other error fails at once.
 */
async function check(url: string, body: unknown, name: string): Promise<{ r: { status: number }; text: string }> {
  const ask = async () => {
    const r = await fetch(`${url}/v1/check`, { method: "POST", headers, body: JSON.stringify(body) });
    return { r, text: await r.text() };
  };
  const restarting = (s: number) => s >= 502 && s <= 504;
  let got: { r: { status: number }; text: string };
  try {
    got = await ask();
  } catch (e) {
    got = { r: { status: 0 }, text: String(e) };
  }
  if (got.r.status === 0 || restarting(got.r.status)) {
    console.log(`retry ${name}: ${got.r.status ? `HTTP ${got.r.status}` : got.text.slice(0, 80)}, asking again in 20 s`);
    await sleep(20_000);
    try {
      got = await ask();
    } catch (e) {
      return { r: { status: 0 }, text: String(e) };
    }
  }
  for (let again = 0; got.r.status === 429 && again < 3; again++) {
    const wait = Number((/"retryAfter":\s*(\d+)/.exec(got.text) ?? [])[1] ?? 30);
    await sleep((wait + 1) * 1000);
    got = await ask();
  }
  return got;
}

const index: RegionsIndex = await (await fetch(`${data}/regions.json`, { cache: "no-store" })).json();
const failures: string[] = [];
const warnings: string[] = [];
const services = new Set<string>();
let checked = 0;

for (const entry of index.regions) {
  const m = (await (await fetch(`${data}/${entry.path}/manifest.json`)).json()) as WithListings;
  if (!m.listings) continue;
  const at = pointIn(m);
  const url = (override ?? m.listings.url).replace(/\/$/, "");
  services.add(url);
  for (const { name, body } of contractRequests(m, at)) {
    const { r, text } = await check(url, body, name);
    checked++;
    if (r.status === 200) console.log(`ok    ${name}`);
    else {
      console.log(`FAIL  ${name}: HTTP ${r.status} ${text.slice(0, 200)}`);
      failures.push(`${name}: ${r.status} ${text.slice(0, 80)}`);
    }
    await sleep(1100);
  }
}

for (const url of services) {
  const h = (await (await fetch(`${url}/healthz`, { headers })).json()) as { ok?: boolean; version?: string; commit?: string; catalogue?: string };
  console.log(`${url}/healthz: ok=${h.ok} version=${h.version} commit=${h.commit} catalogue=${h.catalogue} (this checkout's: ${local})`);
  // A different catalogue fails only alongside a refused request. With every request taken, the
  // "every filter" ones included (/v1/check refuses a filter it doesn't know), the service is a
  // deploy ahead of its merge: the rule is that the service deploys first, and on 2026-12-09
  // two country sessions' windows (Estonia's, Mexico's) each turned every live check red.
  if (h.catalogue !== local) {
    const msg = `${url} runs filters catalogue ${h.catalogue ?? "(none)"} (commit ${h.commit}), this checkout has ${local}`;
    if (failures.length) failures.push(`${msg}: the service is out of step with the code`);
    else warnings.push(`${msg}, and takes every request this checkout's app sends: a deploy ahead of its merge? Merge it, or deploy from main.`);
  }
  if (!h.ok) failures.push(`${url}/healthz says ok=false`);
}

if (!checked) failures.push(`no region at ${data} has listings: nothing was checked`);
if (failures.length) {
  console.error(`\n${failures.length} problem(s):\n- ${failures.join("\n- ")}`);
  process.exit(1);
}
for (const w of warnings) console.log(`\nWARNING ${w}`);
console.log(`\nall ${checked} requests taken${warnings.length ? "" : `; catalogue ${local} matches`}`);
