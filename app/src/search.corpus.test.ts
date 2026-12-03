/**
 * The scored place-search corpus: hundreds of real queries per region, each with an answer from
 * a source that isn't ours (app/corpus/search/README.md). Skipped unless HAH_DATA_URL is set:
 *
 *   HAH_DATA_URL=http://localhost:8788 npx vitest run src/search.corpus.test.ts        # a local build
 *   HAH_DATA_URL=https://data.homearea.info npx vitest run src/search.corpus.test.ts   # live
 *
 * It prints a scorecard per category, writes every miss to app/corpus/search/results/, and
 * fails when a category scores below its floor in thresholds.json (a drop is a regression).
 * HAH_CORPUS_ONLY=gb limits it to one region. HAH_CORPUS_DIR=../docs/handoff/2026-12-02-search-failures
 * scores the adversarial backlog instead (the same shape, no floors).
 */
import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, test } from "vitest";
import { geocoderFor, type PlaceResult } from "./geocode";

const DATA = process.env.HAH_DATA_URL;
const ONLY = process.env.HAH_CORPUS_ONLY;
/** HAH_CORPUS_DIR: score another set of cases in the same shape (the adversarial backlog); no floors apply */
const CORPUS = join(dirname(fileURLToPath(import.meta.url)), "../corpus/search");
const DIR = process.env.HAH_CORPUS_DIR ?? CORPUS;
const RESULTS = join(CORPUS, "results", process.env.HAH_CORPUS_DIR ? "backlog" : "");

export interface CorpusCase {
  q: string;
  cat: string;
  at: [number, number];
  km: number;
  src: string;
  /** the kind the result must be ("address"): a nearby street doesn't count */
  want?: string;
  /** judged on the first `top` results rather than the first (a bare "Newport") */
  top?: number;
}

export interface Score {
  cat: string;
  n: number;
  top1: number;
  top5: number;
  /** median distance of the first result from the answer, km (empty results excluded) */
  medianKm: number | null;
  empty: number;
}

const km = (a: [number, number], b: [number, number]) =>
  Math.hypot((a[0] - b[0]) * 111.32 * Math.cos((a[1] * Math.PI) / 180), (a[1] - b[1]) * 110.57);

/** Does a result answer the case? Close enough, and the right kind where that matters. */
export const answers = (c: CorpusCase, r: PlaceResult) => !r.note && km(r.at, c.at) <= c.km && (!c.want || r.kind === c.want);

export function scoreCases(cases: CorpusCase[], results: PlaceResult[][]): Score[] {
  const cats = new Map<string, { n: number; top1: number; top5: number; d: number[]; empty: number }>();
  cases.forEach((c, i) => {
    const rs = results[i];
    const s = cats.get(c.cat) ?? { n: 0, top1: 0, top5: 0, d: [], empty: 0 };
    s.n++;
    const first = rs.slice(0, c.top ?? 1);
    if (first.some((r) => answers(c, r))) s.top1++;
    if (rs.slice(0, 5).some((r) => answers(c, r))) s.top5++;
    if (rs.length && !rs[0].note) s.d.push(km(rs[0].at, c.at));
    else s.empty++;
    cats.set(c.cat, s);
  });
  return [...cats].map(([cat, s]) => {
    const d = s.d.sort((a, b) => a - b);
    return { cat, n: s.n, top1: s.top1 / s.n, top5: s.top5 / s.n, medianKm: d.length ? Math.round(d[Math.floor(d.length / 2)] * 100) / 100 : null, empty: s.empty };
  });
}

/** Run `fn` over `items`, `width` at a time, keeping order. */
async function pool<T, R>(items: T[], width: number, fn: (t: T) => Promise<R>): Promise<R[]> {
  const out: R[] = new Array(items.length);
  let next = 0;
  await Promise.all(
    Array.from({ length: width }, async () => {
      while (next < items.length) {
        const i = next++;
        out[i] = await fn(items[i]);
      }
    }),
  );
  return out;
}

const pct = (x: number) => `${Math.round(x * 100)}%`.padStart(5);

const index: RegionsIndex = DATA ? await (await fetch(`${DATA}/regions.json`, { cache: "no-store" })).json() : { regions: [] };
const thresholds: Record<string, Record<string, number>> = !process.env.HAH_CORPUS_DIR && existsSync(join(DIR, "thresholds.json"))
  ? JSON.parse(readFileSync(join(DIR, "thresholds.json"), "utf8"))
  : {};

describe.skipIf(!DATA)(`search corpus against ${DATA}`, () => {
  for (const entry of index.regions) {
    const file = join(DIR, `${entry.id}.jsonl`);
    if ((ONLY && ONLY !== entry.id) || !existsSync(file)) continue;
    test(entry.name, { timeout: 30 * 60_000 }, async () => {
      const base = `${DATA}/${entry.path}`;
      const manifest = (await (await fetch(`${base}/manifest.json`)).json()) as RegionManifest;
      const geo = geocoderFor(manifest, base);
      const cases: CorpusCase[] = readFileSync(file, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l));
      const t0 = Date.now();
      // a search that throws is a bug, not an empty answer: counted, listed, and failed on
      const errors: { q: string; error: string }[] = [];
      const results = await pool(cases, 8, (c) =>
        geo.search(c.q).catch((e: unknown) => {
          errors.push({ q: c.q, error: String(e) });
          return [] as PlaceResult[];
        }),
      );
      const scores = scoreCases(cases, results);
      const all = scoreCases(cases.map((c) => ({ ...c, cat: "all" })), results)[0];
      const lines = [...scores, all].map((s) => `${s.cat.padEnd(28)} ${String(s.n).padStart(4)}  top1 ${pct(s.top1)}  top5 ${pct(s.top5)}  empty ${String(s.empty).padStart(3)}  median ${s.medianKm ?? "-"} km`);
      console.log(`\n${entry.name} (${entry.path}), ${cases.length} queries in ${Math.round((Date.now() - t0) / 1000)} s\n${lines.join("\n")}`);
      mkdirSync(RESULTS, { recursive: true });
      const misses = cases
        .map((c, i) => ({ ...c, got: results[i].slice(0, 3).map((r) => ({ label: r.label, detail: r.detail, kind: r.kind, km: Math.round(km(r.at, c.at) * 100) / 100 })) }))
        .filter((c, i) => !results[i].slice(0, c.top ?? 1).some((r) => answers(c, r)));
      writeFileSync(join(RESULTS, `${entry.id}.json`), JSON.stringify({ data: entry.path, scores: [...scores, all], errors, misses }, null, 1));
      expect(errors, "searches that threw").toEqual([]);
      const floor = thresholds[entry.id] ?? {};
      const below = [...scores, all].filter((s) => floor[s.cat] !== undefined && s.top1 < floor[s.cat]).map((s) => `${s.cat} ${pct(s.top1)} < ${pct(floor[s.cat])}`);
      expect(below, "categories below their floor").toEqual([]);
    });
  }
});
