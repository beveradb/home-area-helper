/**
 * Is a region's answer believable? Real searches at its biggest towns, with the real engine, and
 * the rules in `plausible/checks.ts` (docs/TESTING.md, "Plausibility").
 *
 *   # a build on disk (hah plausible runs this before hah publish)
 *   npx tsx scripts/plausible.ts --region ca --data ../pipeline/out/ca
 *   # a published version, by URL
 *   npx tsx scripts/plausible.ts --region ca --data https://data.homearea.info/ca/2026-12-09b
 *   # every live region, a few towns each (CI, on engine PRs)
 *   npx tsx scripts/plausible.ts --all --towns 2
 *
 * Options: --towns N (default 5), --out DIR (plausible.json and plausible.md; default: the build
 * when --data is a folder), --accept rule[@Town]=reason (repeatable), --host URL (the data site:
 * regions.json and other regions' plausible.json for peers), --jobs N (regions at once, --all),
 * --baseline FILE (--all: findings already known don't block: plausible/baseline.json),
 * --write-baseline FILE (--all: record today's findings as known).
 *
 * Exits 1 when anything blocks: a FAIL, or a warning not accepted (here, or for the region in
 * pipeline/hah/plausible_accepted.json).
 */
import { existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { PMTiles } from "pmtiles";
import {
  applyAccepted,
  blocking,
  busiestSpots,
  CITY_POP,
  stopsNear,
  markKnown,
  type Finding,
  peerFindings,
  type PeerRow,
  peerRows,
  pickTowns,
  type RegionResult,
  regionFindings,
  ROAD_QUERIES,
  sheet,
  type Town,
  type TownMeasure,
  type TownRow,
  TRANSIT_MINUTES,
} from "../plausible/checks";
import { type DataSource, HttpDataSource } from "../src/data";
import type { RegionManifest, RegionsIndex } from "../src/manifest";
import { PMTilesZoneSource } from "../src/pmtilesSource";
import { type Query, QueryEngine } from "../src/query";
import { parseStops } from "../src/transit";
import { FilePMTilesSource, FsDataSource } from "../test/fsdata";

const HERE = new URL(".", import.meta.url).pathname;
const TOWNS: TownRow[] = JSON.parse(readFileSync(join(HERE, "../plausible/towns.json"), "utf8"));
const STANDING = join(HERE, "../../pipeline/hah/plausible_accepted.json");
const TRANSIT_MODES = ["bus", "coach", "train", "transit"] as const;
/** the radius round the biggest town in which a neighbourhood filter should keep some, not all */
const FILTER_RADIUS_M = 5000;
/** errors that say the network failed, not the search ("terminated": undici's dropped connection) */
const TRANSIENT = /terminated|fetch failed|ECONNRESET|ETIMEDOUT|socket|HTTP 5\d\d/i;

interface Opts {
  region?: string;
  data?: string;
  all: boolean;
  towns: number;
  out?: string;
  host: string;
  jobs: number;
  accept: Record<string, string>;
  baseline?: string;
  writeBaseline?: string;
}

function parseArgs(argv: string[]): Opts {
  const o: Opts = { all: false, towns: 5, host: process.env.HAH_DATA_URL ?? "https://data.homearea.info", jobs: 3, accept: {} };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => argv[++i];
    if (a === "--region") o.region = next();
    else if (a === "--data") o.data = next();
    else if (a === "--all") o.all = true;
    else if (a === "--towns") o.towns = Number(next());
    else if (a === "--out") o.out = next();
    else if (a === "--host") o.host = next().replace(/\/$/, "");
    else if (a === "--jobs") o.jobs = Number(next());
    else if (a === "--baseline") o.baseline = next();
    else if (a === "--write-baseline") o.writeBaseline = next();
    else if (a === "--accept") {
      const [id, ...reason] = next().split("=");
      if (!reason.join("=").trim()) throw new Error(`--accept ${id} needs a reason: --accept "${id}=why it's fine"`);
      o.accept[id] = reason.join("=").trim();
    } else throw new Error(`unknown option ${a}`);
  }
  if (!o.all && !o.region) throw new Error("give --region <id> (with --data) or --all");
  return o;
}

const isUrl = (s: string) => /^https?:\/\//.test(s);

function dataSource(data: string): DataSource {
  return isUrl(data) ? new HttpDataSource(data) : new FsDataSource(data);
}

function engineFor(data: string, manifest: RegionManifest): QueryEngine {
  const ds = dataSource(data);
  const pm = isUrl(data)
    ? (f: string) => new PMTilesZoneSource(new PMTiles(`${data.replace(/\/$/, "")}/${f}`))
    : (f: string) => new PMTilesZoneSource(new PMTiles(new FilePMTilesSource(join(data, f))));
  return new QueryEngine(ds, pm(manifest.zones.file), manifest, manifest.walkability ? pm(manifest.walkability.file) : null);
}

async function loadManifest(data: string): Promise<RegionManifest> {
  if (isUrl(data)) {
    const r = await fetch(`${data.replace(/\/$/, "")}/manifest.json`);
    if (!r.ok) throw new Error(`HTTP ${r.status} for ${data}/manifest.json`);
    return (await r.json()) as RegionManifest;
  }
  return JSON.parse(readFileSync(join(data, "manifest.json"), "utf8"));
}

const none = { deprivation: {} };

async function areaOf(engine: QueryEngine, q: Query): Promise<number> {
  return (await engine.run(q)).areaKm2;
}

async function measureTown(engine: QueryEngine, town: Town, transitModes: string[], biggest: boolean, roadModes?: string[]): Promise<TownMeasure> {
  const m: TownMeasure = { town, areas: {}, errors: {} };
  const one = async (mode: string, minutes: number) => {
    const key = `${mode}${minutes}`;
    for (let attempt = 1; ; attempt++) {
      try {
        m.areas[key] = await areaOf(engine, { targets: [{ at: town.at, label: town.name, modes: { [mode]: minutes }, fallbackRadiusM: 1000 }], combine: "all", filters: none });
        delete m.errors[key];
        return;
      } catch (e) {
        const msg = e instanceof Error ? e.message : String(e);
        m.areas[key] = null;
        m.errors[key] = msg;
        // a dropped connection or a busy edge, not an answer: again, twice at most
        if (attempt >= 3 || !TRANSIENT.test(msg)) return;
        await new Promise((r) => setTimeout(r, 2000 * attempt));
      }
    }
  };
  for (const [mode, minutes] of ROAD_QUERIES) if (!roadModes || roadModes.includes(mode)) await one(mode, minutes);
  for (const mode of transitModes) await one(mode, TRANSIT_MINUTES);
  if (biggest) {
    const extent = { kind: "circle" as const, at: town.at, radiusM: FILTER_RADIUS_M, label: town.name };
    try {
      const base = await areaOf(engine, { targets: [], combine: "all", extent, filters: none });
      if (base > 0) {
        m.filterShares = {};
        const ind = engine.manifest.zones.indicators[0]?.id;
        if (ind) m.filterShares.deprivation = (await areaOf(engine, { targets: [], combine: "all", extent, filters: { deprivation: { [ind]: 6 } } })) / base;
        const w = engine.manifest.walkability;
        if (w) {
          const bar = Math.ceil(70 / w.step) * w.step; // "very walkable"
          m.filterShares.walkability = (await areaOf(engine, { targets: [], combine: "all", extent, filters: { deprivation: {}, walkability: bar } })) / base;
        }
      }
    } catch (e) {
      m.errors.filters = e instanceof Error ? e.message : String(e);
    }
  }
  return m;
}

function standingAccepted(region: string): Record<string, string> {
  if (!existsSync(STANDING)) return {};
  const all = JSON.parse(readFileSync(STANDING, "utf8")) as Record<string, Record<string, string>>;
  return { ...(all["*"] ?? {}), ...(all[region] ?? {}) };
}

async function regionsIndex(host: string): Promise<RegionsIndex> {
  const r = await fetch(`${host}/regions.json`, { cache: "no-store" });
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${host}/regions.json`);
  return (await r.json()) as RegionsIndex;
}

/** The cells with the most stops a town's transit is measured from: the first, then the others while it falls short. */
const SPOTS_TRIED = 5;

/**
 * A town whose transit doesn't beat walking from the cell with the most stops is measured from
 * the next cells too (walking and transit only), and keeps the best: its hub may have fewer
 * stops than a suburb's grid (Christchurch, 2026-12-11). Only short towns pay for it.
 */
async function tryOtherSpots(engine: QueryEngine, m: TownMeasure, others: [number, number][], transitModes: string[]): Promise<void> {
  // (a failed search is reported, not routed around)
  if (!transitModes.includes("transit") || Object.keys(m.errors).length) return;
  const bar = m.town.pop >= CITY_POP ? 1.5 : 1;
  const ratio = (a: TownMeasure["areas"]) => (a.transit30 != null && a.walk30 ? a.transit30 / a.walk30 : 0);
  let best = ratio(m.areas);
  let bestAt: [number, number] | null = null;
  for (const at of others) {
    if (best >= bar) break;
    // a candidate costs walking and all-transit only
    const t = await measureTown(engine, { ...m.town, at }, ["transit"], false, ["walk"]);
    if (!Object.keys(t.errors).length && ratio(t.areas) > best) {
      best = ratio(t.areas);
      bestAt = at;
    }
  }
  if (!bestAt) return;
  // the winner, measured again in every mode: every check compares numbers from one point
  const w = await measureTown(engine, { ...m.town, at: bestAt }, transitModes, false);
  m.areas = { ...w.areas };
  m.errors = { ...w.errors };
  m.town = { ...m.town, at: bestAt };
}

/** Measure one region (no peers yet). */
export async function measureRegion(region: string, data: string, nTowns: number, index?: RegionsIndex): Promise<RegionResult> {
  const manifest = await loadManifest(data);
  const engine = engineFor(data, manifest);
  const entry = index?.regions.find((r) => r.id === region);
  const area = manifest.area ?? entry?.area;
  const transitModes = TRANSIT_MODES.filter((m) => engine.usable(m));
  let towns = pickTowns(TOWNS, region, manifest.bbox, area, nTowns);
  const near = new Map<string, number>();
  const spots = new Map<string, [number, number][]>();
  if (transitModes.length && manifest.transit) {
    // searched from where the stops are, not where GeoNames put the name (busiestSpots)
    const bytes = await dataSource(data).getBytes(manifest.transit.stops);
    if (bytes) {
      const s = parseStops(bytes);
      for (const t of towns) {
        near.set(t.name, stopsNear(s.lon, s.lat, t.at));
        spots.set(t.name, busiestSpots(s.lon, s.lat, t.at, SPOTS_TRIED));
      }
      towns = towns.map((t) => ({ ...t, at: spots.get(t.name)![0] }));
    }
  }
  const measured: TownMeasure[] = [];
  for (const [i, t] of towns.entries()) {
    const m = await measureTown(engine, t, transitModes, i === 0);
    if (near.has(t.name)) m.stopsNear = near.get(t.name);
    await tryOtherSpots(engine, m, spots.get(t.name)?.slice(1) ?? [], transitModes);
    measured.push(m);
  }
  return {
    region,
    version: manifest.version,
    measuredAt: new Date().toISOString(),
    transitDate: manifest.transit?.date,
    modes: ["walk", "cycle", "drive", ...transitModes],
    towns: measured,
    findings: regionFindings(measured, transitModes),
    peers: [],
  };
}

function finish(r: RegionResult, peers: PeerRow[], accept: Record<string, string>): RegionResult {
  r.peers = peerRows(r.region, r.towns);
  const findings: Finding[] = [...r.findings, ...peerFindings(r.region, r.peers, peers)];
  r.findings = applyAccepted(findings, { ...standingAccepted(r.region), ...accept });
  return r;
}

function report(r: RegionResult): number {
  const block = blocking(r.findings);
  const warns = r.findings.filter((f) => f.level === "WARN").length;
  console.log(`${r.region} ${r.version}: ${r.towns.map((t) => t.town.name).join(", ")}`);
  for (const f of r.findings) if (f.level !== "PASS") console.log(`  ${f.level}${f.accepted ? " (accepted)" : ""} ${f.id}: ${f.message}`);
  console.log(`  ${block.length} blocking, ${warns} warnings, ${r.findings.length} checks`);
  return block.length;
}

/** The warnings a published version's own run accepted: {id: reason}. */
async function publishedAccepted(host: string, path: string): Promise<Record<string, string>> {
  try {
    const res = await fetch(`${host}/${path}/plausible.json`);
    if (!res.ok) return {};
    const r = (await res.json()) as RegionResult;
    return Object.fromEntries(r.findings.filter((f) => f.accepted).map((f) => [f.id, f.accepted!]));
  } catch {
    return {};
  }
}

/** Other regions' published results, for peers (a region published before this suite has none). */
async function publishedPeers(host: string, index: RegionsIndex, except: string): Promise<PeerRow[]> {
  const rows = await Promise.all(
    index.regions
      .filter((r) => r.id !== except)
      .map(async (r) => {
        try {
          const res = await fetch(`${host}/${r.path}/plausible.json`);
          return res.ok ? (((await res.json()) as RegionResult).peers ?? []) : [];
        } catch {
          return [];
        }
      }),
  );
  return rows.flat();
}

async function pool<T, R>(items: T[], n: number, fn: (t: T) => Promise<R>): Promise<R[]> {
  const out: R[] = new Array(items.length);
  let next = 0;
  await Promise.all(
    Array.from({ length: Math.min(n, items.length) }, async () => {
      while (next < items.length) {
        const i = next++;
        out[i] = await fn(items[i]);
      }
    }),
  );
  return out;
}

async function main() {
  const o = parseArgs(process.argv.slice(2));
  const index = await regionsIndex(o.host).catch(() => undefined);
  if (o.all) {
    if (!index) throw new Error(`can't read ${o.host}/regions.json`);
    const t0 = performance.now();
    let done = 0;
    const results = await pool(index.regions, o.jobs, async (e) => {
      const t1 = performance.now();
      try {
        const r = await measureRegion(e.id, `${o.host}/${e.path}`, o.towns, index);
        console.log(`measured ${e.id} (${++done} of ${index.regions.length}) in ${Math.round((performance.now() - t1) / 1000)} s`);
        return r;
      } catch (err) {
        console.log(`couldn't measure ${e.id} (${++done} of ${index.regions.length}): ${err instanceof Error ? err.message : err}`);
        return { region: e.id, version: e.version, measuredAt: new Date().toISOString(), modes: [], towns: [], peers: [],
          findings: [{ id: "measure", level: "FAIL", message: `couldn't measure: ${err instanceof Error ? err.message : err}` }] } as RegionResult;
      }
    });
    const peers = results.flatMap((r) => peerRows(r.region, r.towns));
    // the warnings each region's publish accepted (in its plausible.json) still stand
    const published = await Promise.all(index.regions.map((e) => publishedAccepted(o.host, e.path)));
    const known: Record<string, string[]> = o.baseline && existsSync(o.baseline) ? JSON.parse(readFileSync(o.baseline, "utf8")).regions : {};
    let blocked = 0;
    for (const [i, r] of results.entries()) {
      finish(r, peers, { ...published[i], ...o.accept });
      r.findings = markKnown(r.findings, known[r.region] ?? []);
      blocked += report(r) ? 1 : 0;
    }
    if (o.writeBaseline) {
      const regions = Object.fromEntries(
        results.map((r) => [r.region, r.findings.filter((f) => f.level !== "PASS" && !f.accepted).map((f) => f.id)] as const).filter(([, ids]) => ids.length),
      );
      writeFileSync(o.writeBaseline, `${JSON.stringify({ made: new Date().toISOString().slice(0, 10), towns: o.towns, regions }, null, 1)}\n`);
      console.log(`wrote ${o.writeBaseline}: ${Object.keys(regions).length} regions with known findings`);
    }
    if (o.out) {
      mkdirSync(o.out, { recursive: true });
      writeFileSync(join(o.out, "plausible-all.json"), JSON.stringify(results, null, 1));
      writeFileSync(join(o.out, "plausible-all.md"), results.map(sheet).join("\n"));
    }
    console.log(`\n${results.length} regions in ${Math.round((performance.now() - t0) / 1000)} s; ${blocked} blocked`);
    process.exit(blocked ? 1 : 0);
  }
  const data = o.data ?? (index?.regions.find((r) => r.id === o.region) ? `${o.host}/${index!.regions.find((r) => r.id === o.region)!.path}` : undefined);
  if (!data) throw new Error(`give --data: ${o.region} isn't published at ${o.host}`);
  const r = await measureRegion(o.region!, data, o.towns, index);
  finish(r, index ? await publishedPeers(o.host, index, r.region) : [], o.accept);
  const out = o.out ?? (!isUrl(data) && statSync(data).isDirectory() ? data : undefined);
  if (out) {
    mkdirSync(out, { recursive: true });
    writeFileSync(join(out, "plausible.json"), JSON.stringify(r, null, 1));
    writeFileSync(join(out, "plausible.md"), sheet(r));
    console.log(`wrote ${join(out, "plausible.json")} and plausible.md`);
  }
  const blocked = report(r);
  if (blocked) console.log(`\nFix these, or accept a warning with a reason: --accept "<id>=<why it's fine>" (a FAIL can't be accepted, except transit-region: accept each short city's transit-beats-walk@Town).`);
  process.exit(blocked ? 1 : 0);
}

await main();
