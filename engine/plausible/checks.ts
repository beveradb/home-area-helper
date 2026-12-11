/**
 * Plausibility: is a region's answer believable? (docs/TESTING.md, "Plausibility")
 *
 * The comparisons a person makes at a glance, generated for every region from data:
 * - targets are the region's biggest towns from GeoNames (towns.json), not from the build;
 * - the rules are ratios between answers (more time reaches more; a bike beats walking; transit
 *   beats walking in a city), so no number is tuned to one region;
 * - peers: the same ratios in comparable cities in other regions.
 *
 * Pure functions here; `scripts/plausible.ts` runs the searches and writes the report.
 */

export type Level = "FAIL" | "WARN" | "PASS";

export interface Finding {
  /** stable id, `rule` or `rule@Town`: what `--accept` names */
  id: string;
  level: Level;
  message: string;
  /** set when a warning was accepted, with the reason given */
  accepted?: string;
  /** `transit-region`: the cities that fell short. It is accepted when each one's own warning is */
  short?: string[];
  /** in the engine-PR baseline (plausible/baseline.json): a data problem already known, so not the change's */
  known?: boolean;
}

/** [name, lon, lat, population, country, admin1] (towns.json, from GeoNames cities15000) */
export type TownRow = [string, number, number, number, string, string];

export interface Town {
  name: string;
  at: [number, number];
  pop: number;
}

/** Areas in km² by query key ("walk30", "transit30", ...); null where the search failed. */
export interface TownMeasure {
  town: Town;
  areas: Record<string, number | null>;
  /** query key -> error message, for searches that threw */
  errors: Record<string, string>;
  /** biggest town only: share (0..1) of a circle round it that a neighbourhood filter keeps */
  filterShares?: { deprivation?: number; walkability?: number };
  /** timetabled stops within NO_STOPS_RADIUS_M of the town: 0 means no feed covers it at all */
  stopsNear?: number;
}

/**
 * How far round a town to look for a stop before saying no timetable covers it. A town with no stop
 * at all (Mexico's Tijuana and Puebla publish no timetable, 2026-12-09) is a gap in the sources, said
 * as a warning to accept with a reason; a town with stops and no service (Canada's timetable day) is
 * a broken build and still fails.
 */
export const NO_STOPS_RADIUS_M = 5000;

/** How many of the stops are within ``radiusM`` of ``at``. */
export function stopsNear(lon: ArrayLike<number>, lat: ArrayLike<number>, at: [number, number], radiusM = NO_STOPS_RADIUS_M): number {
  const r = Math.PI / 180;
  const kx = Math.cos(at[1] * r) * r * 6_371_000;
  const ky = r * 6_371_000;
  let n = 0;
  for (let i = 0; i < lon.length; i++) if (Math.hypot((lon[i] - at[0]) * kx, (lat[i] - at[1]) * ky) <= radiusM) n++;
  return n;
}

export interface RegionResult {
  region: string;
  version: string;
  measuredAt: string;
  transitDate?: string;
  modes: string[];
  towns: TownMeasure[];
  findings: Finding[];
  /** per town of PEER_MIN_POP or more: the numbers peers are compared on */
  peers: PeerRow[];
}

export interface PeerRow {
  region: string;
  town: string;
  pop: number;
  /** transit 30 ÷ walk 30, where the region offers transit */
  transitRatio?: number;
  /** cycle 20 ÷ walk 20 */
  cycleRatio?: number;
  /** drive 20 ÷ walk 20 */
  driveRatio?: number;
}

export const ROAD_QUERIES = [
  ["walk", 30],
  ["walk", 20],
  ["walk", 10],
  ["cycle", 20],
  ["drive", 20],
] as const;
export const TRANSIT_MINUTES = 30;
/** towns of this size or more should have public transport worth the name, where the region has it */
export const CITY_POP = 200_000;
/** in a city this size, public transport that doesn't beat walking is a broken build, not a gap */
export const BIG_CITY_POP = 1_000_000;
/** towns this size or more are compared with their peers in other regions */
export const PEER_MIN_POP = 500_000;
/** a town closer than this to a bigger one is the same city (New York and Brooklyn) */
export const SAME_CITY_M = 15_000;

/** GeoNames country (and first-level area) for a region id, where the id doesn't say it plainly. */
const REGION_PLACES: Record<string, { cc: string; admin1?: string[]; notAdmin1?: string[] }> = {
  gb: { cc: "GB", notAdmin1: ["NIR"] },
  nir: { cc: "GB", admin1: ["NIR"] },
  isl: { cc: "IS" },
  "ca-on": { cc: "CA", admin1: ["08"] },
};

/** The GeoNames filter for a region: `us-xx` is a state, a two-letter id is a country. */
export function regionPlaces(region: string): { cc: string; admin1?: string[]; notAdmin1?: string[] } | null {
  if (REGION_PLACES[region]) return REGION_PLACES[region];
  const us = /^us-([a-z]{2})$/.exec(region);
  if (us) return { cc: "US", admin1: [us[1].toUpperCase()] };
  if (/^[a-z]{2}$/.test(region)) return { cc: region.toUpperCase() };
  return null;
}

export function pointInRing(p: [number, number], ring: [number, number][]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function distanceM(a: [number, number], b: [number, number]): number {
  const r = Math.PI / 180;
  const x = (b[0] - a[0]) * r * Math.cos(((a[1] + b[1]) / 2) * r);
  const y = (b[1] - a[1]) * r;
  return Math.hypot(x, y) * 6_371_000;
}

/**
 * A region's biggest towns: in its country (and state), inside its area (or box), biggest first,
 * one per city (a town within SAME_CITY_M of a bigger one is left out).
 */
export function pickTowns(
  rows: TownRow[],
  region: string,
  bbox: [number, number, number, number],
  area: [number, number][] | undefined,
  n: number,
): Town[] {
  const where = regionPlaces(region);
  if (!where) return [];
  const out: Town[] = [];
  for (const [name, lon, lat, pop, cc, admin1] of rows) {
    if (cc !== where.cc) continue;
    if (where.admin1 && !where.admin1.includes(admin1)) continue;
    if (where.notAdmin1?.includes(admin1)) continue;
    const at: [number, number] = [lon, lat];
    if (lon < bbox[0] || lon > bbox[2] || lat < bbox[1] || lat > bbox[3]) continue;
    if (area && area.length > 3 && !pointInRing(at, area)) continue;
    if (out.some((t) => distanceM(t.at, at) < SAME_CITY_M)) continue;
    out.push({ name, at, pop });
    if (out.length >= n) break;
  }
  return out;
}

/** walk 30 ÷ walk 20 under this: the town's land runs out (open ground gives about 2) */
export const BOUNDED_GROWTH = 1.5;

/** how far from a town's GeoNames point its centre may be looked for */
export const CENTRE_RADIUS_M = 3000;
const CENTRE_CELL_M = 500;

/**
 * A town's centre for transit: the 500 m cell with the most stops within 3 km of its GeoNames
 * point (the mean of those stops). GeoNames puts some cities on a park or a hill (Montréal: Mount
 * Royal, out of reach of any stop in a short walk), where no one would start a transit search.
 * The point itself when no stop is near.
 */
export function busiestSpot(lon: ArrayLike<number>, lat: ArrayLike<number>, at: [number, number], radiusM = CENTRE_RADIUS_M): [number, number] {
  return busiestSpots(lon, lat, at, 1, radiusM)[0];
}

/**
 * The `k` 500 m cells with the most stops within 3 km of the point, most first (the point itself
 * when no stop is near). The most stops isn't always the most service: Christchurch's busiest
 * cell has 19 stops and 101 departures 07:00-09:00, its bus interchange 13 stops and 390
 * (2026-12-11), so a town that falls short is tried from the next ones too (scripts/plausible.ts).
 */
export function busiestSpots(lon: ArrayLike<number>, lat: ArrayLike<number>, at: [number, number], k: number, radiusM = CENTRE_RADIUS_M): [number, number][] {
  const r = Math.PI / 180;
  const kx = Math.cos(at[1] * r) * r * 6_371_000;
  const ky = r * 6_371_000;
  const cells = new Map<string, { n: number; sx: number; sy: number }>();
  for (let i = 0; i < lon.length; i++) {
    const x = (lon[i] - at[0]) * kx;
    const y = (lat[i] - at[1]) * ky;
    if (Math.abs(x) > radiusM || Math.abs(y) > radiusM || Math.hypot(x, y) > radiusM) continue;
    const key = `${Math.floor(x / CENTRE_CELL_M)},${Math.floor(y / CENTRE_CELL_M)}`;
    const c = cells.get(key) ?? { n: 0, sx: 0, sy: 0 };
    c.n++;
    c.sx += lon[i];
    c.sy += lat[i];
    cells.set(key, c);
  }
  const ranked = [...cells.values()].sort((a, b) => b.n - a.n).slice(0, k);
  return ranked.length ? ranked.map((c) => [c.sx / c.n, c.sy / c.n] as [number, number]) : [at];
}

const fmt = (x: number | null | undefined) => (x == null ? "none" : `${x.toFixed(1)} km²`);

/** The rules for one town. `transitModes`: the transit modes the region offers. */
export function townFindings(m: TownMeasure, transitModes: string[]): Finding[] {
  const out: Finding[] = [];
  const t = m.town.name;
  const a = m.areas;
  const add = (rule: string, level: Level, message: string) => out.push({ id: `${rule}@${t}`, level, message: `${t}: ${message}` });

  for (const [key, err] of Object.entries(m.errors)) {
    add(`search-${key}`, "FAIL", `${key} failed: ${err}`);
  }
  const w10 = a.walk10, w20 = a.walk20, w30 = a.walk30, c20 = a.cycle20, d20 = a.drive20;
  if (w10 != null && w20 != null && w30 != null) {
    if (!(w10 > 0 && w20 > w10 && w30 > w20)) add("more-time", "FAIL", `walking 10, 20, 30 min reach ${fmt(w10)}, ${fmt(w20)}, ${fmt(w30)}: more time should reach more`);
    else add("more-time", "PASS", `walking 10/20/30 min: ${fmt(w10)} < ${fmt(w20)} < ${fmt(w30)}`);
  }
  // Land runs out: walking 30 minutes barely reaches more than 20 (a disc grows 2.25×), so the town
  // is a small island or headland (Cheung Chau, car-free, 2.5 km²). A faster mode can't reach
  // further there: the bike and car rules don't apply. Towns only: a city's walk that stops
  // growing is a broken road graph.
  const bounded = m.town.pop < CITY_POP && w20 != null && w30 != null && w20 > 0 && w30 > w20 && w30 < BOUNDED_GROWTH * w20;
  if (bounded) {
    add("land-runs-out", "PASS", `walking 30 min reaches ${fmt(w30)}, 20 min ${fmt(w20)}: the land runs out, so faster modes aren't compared`);
  } else if (c20 != null && w20 != null) {
    if (c20 < 1.5 * w20) add("cycle-beats-walk", "FAIL", `cycling 20 min reaches ${fmt(c20)}, walking 20 min ${fmt(w20)}: a bike should reach at least 1.5× as far`);
    else add("cycle-beats-walk", "PASS", `cycle 20 ${fmt(c20)} vs walk 20 ${fmt(w20)}`);
  }
  if (!bounded && d20 != null && w20 != null && d20 < 2 * w20) add("drive-beats-walk", "FAIL", `driving 20 min reaches ${fmt(d20)}, walking ${fmt(w20)}: a car should reach at least twice as far`);
  if (!bounded && d20 != null && c20 != null) {
    // a warning: at 9 am in a city centre a car can be slower than a bike (GB's driving is tuned to
    // TravelTime's rush-hour answers: central London 21.6 km² by car, 77 by bike)
    if (d20 < c20) add("drive-beats-cycle", "WARN", `driving 20 min reaches ${fmt(d20)}, cycling ${fmt(c20)}: a car should usually reach at least as far`);
    else add("drive-beats-cycle", "PASS", `drive 20 ${fmt(d20)} vs cycle 20 ${fmt(c20)}`);
  }
  if (transitModes.includes("transit")) {
    const any = a.transit30;
    for (const mode of transitModes.filter((x) => x !== "transit")) {
      const one = a[`${mode}30`];
      if (any == null || one == null) continue;
      if (any < 0.98 * one) add(`any-covers-${mode}`, "FAIL", `any public transport 30 min reaches ${fmt(any)}, ${mode} alone ${fmt(one)}: "any" should cover each`);
    }
  }
  const tr = a.transit30 ?? null;
  if (tr != null && w30 != null && w30 > 0) {
    const ratio = tr / w30;
    if (m.town.pop >= CITY_POP && ratio < 1.5 && m.stopsNear === 0)
      add("no-timetable", "WARN", `no timetabled stop within ${NO_STOPS_RADIUS_M / 1000} km of ${m.town.name} (a town of ${m.town.pop.toLocaleString("en")}): no feed covers it, so public transport here is walking only`);
    else if (m.town.pop >= CITY_POP && ratio < 1.5)
      add("transit-beats-walk", m.town.pop >= BIG_CITY_POP ? "FAIL" : "WARN", `public transport 30 min reaches ${fmt(tr)}, walking 30 min ${fmt(w30)} (${ratio.toFixed(1)}×) in a town of ${m.town.pop.toLocaleString("en")}: a city's transit should reach at least 1.5× as far`);
    // a smaller town's agency may publish no timetable: said once for the region (transit-towns)
    else add("transit-beats-walk", "PASS", `transit 30 ${fmt(tr)} = ${ratio.toFixed(1)}× walk 30`);
  }
  const fs = m.filterShares;
  if (fs?.deprivation != null) {
    if (fs.deprivation < 0.02 || fs.deprivation > 0.98)
      add("measure-varies", "WARN", `the top half of the neighbourhood measure keeps ${(fs.deprivation * 100).toFixed(0)}% of 5 km round the centre: the measure looks flat here`);
    else add("measure-varies", "PASS", `top half of the measure keeps ${(fs.deprivation * 100).toFixed(0)}% of 5 km round the centre`);
  }
  if (fs?.walkability != null) {
    // all of it can be right (central London is 99%); none of a big town's centre is a gap in the data
    if (fs.walkability < 0.02)
      add("walkability-varies", "WARN", `"very walkable" keeps ${(fs.walkability * 100).toFixed(0)}% of 5 km round the centre: no very walkable streets in the biggest town?`);
    else add("walkability-varies", "PASS", `"very walkable" keeps ${(fs.walkability * 100).toFixed(0)}% of 5 km round the centre`);
  }
  return out;
}

/**
 * Rules across a region's towns. Public transport that doesn't beat walking in one city is a
 * warning (its agency may publish no timetable); in a city of a million, or in a third of the
 * region's cities, it's a broken build (Canada's timetable day, 2026-12-09: TTC, STM and TransLink had no service).
 */
export function regionFindings(towns: TownMeasure[], transitModes: string[]): Finding[] {
  const out: Finding[] = [];
  if (!towns.length) {
    out.push({ id: "towns", level: "FAIL", message: "no towns of 15,000+ people found for this region in towns.json: add it to REGION_PLACES in engine/plausible/checks.ts" });
    return out;
  }
  if (transitModes.includes("transit")) {
    // (a town no feed reaches is a gap in the sources, warned of per town: "no-timetable")
    const covered = towns.filter((t) => t.stopsNear !== 0);
    const cities = covered.filter((t) => t.town.pop >= CITY_POP && t.areas.transit30 != null && t.areas.walk30);
    // a region of small towns only: many publish no timetable, so a gap is a warning
    const pool = cities.length ? cities : covered.filter((t) => t.areas.transit30 != null && t.areas.walk30);
    const bar = cities.length ? 1.5 : 1;
    const good = pool.filter((t) => (t.areas.transit30 as number) >= bar * (t.areas.walk30 as number));
    const list = pool.map((t) => `${t.town.name} ${((t.areas.transit30 as number) / (t.areas.walk30 as number)).toFixed(1)}×`).join(", ");
    const what = cities.length ? "cities of 200,000+" : "biggest towns";
    if (pool.length && (pool.length - good.length) * 3 >= pool.length)
      out.push({
        id: cities.length ? "transit-region" : "transit-towns",
        level: cities.length ? "FAIL" : "WARN",
        message: `public transport beats walking ${bar}× in ${good.length} of the region's ${pool.length} ${what} (${list}): the timetables are missing service (the service day? a big feed missing?)`,
        short: pool.filter((t) => !good.includes(t)).map((t) => t.town.name),
      });
    else if (pool.length) out.push({ id: "transit-region", level: "PASS", message: `public transport beats walking ${bar}× in ${good.length} of ${pool.length} ${what}` });
  }
  for (const t of towns) out.push(...townFindings(t, transitModes));
  return out;
}

export function peerRows(region: string, towns: TownMeasure[]): PeerRow[] {
  return towns
    .filter((t) => t.town.pop >= PEER_MIN_POP)
    .map((t) => {
      const a = t.areas;
      const row: PeerRow = { region, town: t.town.name, pop: t.town.pop };
      if (a.transit30 != null && a.walk30) row.transitRatio = a.transit30 / a.walk30;
      if (a.cycle20 != null && a.walk20) row.cycleRatio = a.cycle20 / a.walk20;
      if (a.drive20 != null && a.walk20) row.driveRatio = a.drive20 / a.walk20;
      return row;
    });
}

function median(xs: number[]): number {
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
}

/** Enough peers to say what's normal */
export const MIN_PEERS = 5;
/** a city under this share of its peers' median stands out */
export const PEER_FLOOR = 1 / 3;

/**
 * This region's cities against the same numbers in other regions' cities (warnings): Vancouver at
 * 0.4× transit-to-walk beside Toronto and Montréal at 5× would have stood out at once.
 */
export function peerFindings(region: string, mine: PeerRow[], others: PeerRow[]): Finding[] {
  const out: Finding[] = [];
  const pool = others.filter((r) => r.region !== region);
  for (const key of ["transitRatio", "cycleRatio", "driveRatio"] as const) {
    const vals = pool.map((r) => r[key]).filter((v): v is number => v != null && Number.isFinite(v));
    if (vals.length < MIN_PEERS) continue;
    const med = median(vals);
    for (const r of mine) {
      const v = r[key];
      if (v == null) continue;
      const label = { transitRatio: "transit 30 ÷ walk 30", cycleRatio: "cycle 20 ÷ walk 20", driveRatio: "drive 20 ÷ walk 20" }[key];
      if (v < med * PEER_FLOOR)
        out.push({ id: `peer-${key}@${r.town}`, level: "WARN", message: `${r.town}: ${label} is ${v.toFixed(1)}×, against a median of ${med.toFixed(1)}× in ${vals.length} cities of 500,000+ in other regions` });
    }
  }
  return out;
}

/**
 * Accepted warnings: `rule` (every town) or `rule@Town`, with a reason. A FAIL can't be accepted,
 * with one exception: `transit-region`, once every city it names as short has its own
 * `transit-beats-walk` warning accepted. A region of two big cities, one with a current timetable
 * and little service (Fort Wayne, Columbus GA: checked 2026-12-10), could otherwise never publish;
 * a city nobody has looked at still fails it.
 * Returns the findings with `accepted` set where it applies.
 */
export function applyAccepted(findings: Finding[], accepted: Record<string, string>): Finding[] {
  const reasonFor = (id: string) => accepted[id] ?? accepted[id.split("@")[0]];
  return findings.map((f) => {
    if (f.level === "FAIL" && f.id === "transit-region" && f.short?.length) {
      // (by town only: a rule-wide accept would wave through Canada's 2026-12-09 day, no TTC or STM)
      const reasons = f.short.map((town) => accepted[`transit-beats-walk@${town}`]);
      return reasons.every(Boolean) ? { ...f, accepted: `each city short of it accepted: ${f.short.map((t, i) => `${t} (${reasons[i]})`).join("; ")}` } : f;
    }
    if (f.level !== "WARN") return f;
    const reason = reasonFor(f.id);
    return reason ? { ...f, accepted: reason } : f;
  });
}

/**
 * Findings already known before an engine change (`plausible/baseline.json`, {region: [id]}): an
 * engine PR is blocked only by what it changed. Used on engine PRs only; a publish fixes or
 * accepts every finding of its own.
 */
export function markKnown(findings: Finding[], known: string[]): Finding[] {
  const set = new Set(known);
  return findings.map((f) => (f.level !== "PASS" && !f.accepted && set.has(f.id) ? { ...f, known: true } : f));
}

/** What stops a publish or a merge: a FAIL, or a warning nobody accepted (and not a known one). */
export function blocking(findings: Finding[]): Finding[] {
  // (a FAIL is accepted only as applyAccepted allows: transit-region, city by city)
  return findings.filter((f) => !f.known && (f.level === "FAIL" || f.level === "WARN") && !f.accepted);
}

/** The sanity sheet: one page a session reads before calling a region done. */
export function sheet(r: RegionResult): string {
  const lines: string[] = [];
  const block = blocking(r.findings);
  lines.push(`# ${r.region} ${r.version}: ${block.length ? `${block.length} to fix` : "plausible"}`, "");
  lines.push(`Measured ${r.measuredAt}${r.transitDate ? `; timetables for ${r.transitDate}` : ""}; modes ${r.modes.join(", ")}.`, "");
  const keys = [...new Set(r.towns.flatMap((t) => Object.keys(t.areas)))];
  lines.push(`| Town | Population | ${keys.join(" | ")} |`, `|---|---:|${keys.map(() => "---:").join("|")}|`);
  for (const t of r.towns)
    lines.push(`| ${t.town.name} | ${t.town.pop.toLocaleString("en")} | ${keys.map((k) => (t.areas[k] == null ? "—" : t.areas[k]!.toFixed(1))).join(" | ")} |`);
  lines.push("", "Areas in km². Walk, cycle and drive at 10–30 minutes; public transport at 30.", "");
  const order: Record<Level, number> = { FAIL: 0, WARN: 1, PASS: 2 };
  lines.push("## Findings", "");
  for (const f of [...r.findings].sort((a, b) => order[a.level] - order[b.level]))
    lines.push(`- **${f.level}${f.accepted ? " (accepted)" : f.known ? " (known)" : ""}** \`${f.id}\`: ${f.message}${f.accepted ? ` — accepted: ${f.accepted}` : ""}`);
  return `${lines.join("\n")}\n`;
}
