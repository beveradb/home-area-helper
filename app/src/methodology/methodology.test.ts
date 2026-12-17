import type { RegionManifest } from "@homearea/engine";
import { describe, expect, test } from "vitest";
import { REGIONS } from "../config";
import { contentId, hasMethodology, loadMethodology } from "./index";
import { rankedInParts, rankingLine, rankingScope } from "./ranking";
import { FIXTURE } from "./test-fixture";

const modules = {
  "./regions/br.ts": async () => ({ methodology: FIXTURE }),
  "./regions/us.ts": async () => ({ methodology: (state: string) => ({ ...FIXTURE, measure: { ...FIXTURE.measure, title: `Hardship in ${state}` } }) }),
  "./regions/old.ts": async () => ({ default: FIXTURE }),
  "./regions/broken.ts": async () => {
    throw new Error("chunk failed");
  },
};

describe("loadMethodology", () => {
  test("loads a region's own module, lazily", async () => {
    let loaded = 0;
    const lazy = { "./regions/br.ts": async () => (loaded++, { methodology: FIXTURE }) };
    expect(hasMethodology("br", lazy)).toBe(true);
    expect(loaded).toBe(0); // knowing it exists loads nothing
    expect(await loadMethodology("br", "Brazil", lazy)).toBe(FIXTURE);
    expect(loaded).toBe(1);
  });

  test("every US state reads us.ts, given the state's name", async () => {
    expect(contentId("us-sc")).toBe("us");
    expect(contentId("gb")).toBe("gb");
    expect(hasMethodology("us-wy", modules)).toBe(true);
    expect((await loadMethodology("us-sc", "South Carolina", modules))?.measure.title).toBe("Hardship in South Carolina");
  });

  test("a default export works too; a region with no file, or a file that fails to load, gives null", async () => {
    expect(await loadMethodology("old", "", modules)).toBe(FIXTURE);
    expect(hasMethodology("zz", modules)).toBe(false);
    expect(await loadMethodology("zz", "", modules)).toBeNull();
    expect(await loadMethodology("broken", "", modules)).toBeNull();
  });
});

const base = {
  id: "xx",
  name: "Somewhere",
  locale: "en-GB",
  zones: {
    decileNote: "",
    nations: { xx: { name: "Chile", zones: 5000 } },
    indicators: [{ id: "overall", label: "Economic hardship", nations: { xx: "index" }, words: { chip: "Hardship", help: "A score.", levels: [], ends: ["Anywhere", "Least"] } }],
  },
} as unknown as RegionManifest;
const withZones = (id: string, nations: Record<string, string>, over: Partial<RegionManifest> = {}): RegionManifest =>
  ({ ...base, id, ...over, zones: { ...base.zones, nations: Object.fromEntries(Object.entries(nations).map(([k, name]) => [k, { name, zones: 1 }])) } }) as RegionManifest;

describe("rankingLine: whom areas are compared with", () => {
  test("a US state: within that state, in American spelling", () => {
    const sc = withZones("us-sc", { sc: "South Carolina" }, { name: "South Carolina", locale: "en-US" });
    expect(rankingLine(sc)).toBe("Compared with other neighborhoods in South Carolina.");
    const dc = withZones("us-dc", { dc: "District of Columbia" }, { name: "District of Columbia", locale: "en-US" });
    expect(rankingLine(dc)).toBe("Compared with other neighborhoods in the District of Columbia.");
    expect(rankingScope("us-sc")).toBe("state");
    expect(rankedInParts("us-sc", sc)).toBe(false);
  });

  test("a country ranked as one: the whole country", () => {
    expect(rankingLine(withZones("cl", { cl: "Chile" }))).toBe("Compared with other neighbourhoods in Chile.");
    expect(rankingLine(withZones("nl", { nl: "the Netherlands" }))).toBe("Compared with other neighbourhoods in the Netherlands.");
    expect(rankingScope("cl")).toBe("region");
  });

  test("Brazil: each state on its own, and what that means across a state line", () => {
    const br = withZones("br", { br: "Brazil" });
    expect(rankingLine(br)).toBe("Neighbourhoods are compared only with others in the same state, so a 7 in Bahia and a 7 in São Paulo aren’t the same level.");
    expect(rankingScope("br")).toBe("state");
  });

  test("Canada: each province on its own; too many to list", () => {
    const names = ["Alberta", "British Columbia", "Manitoba", "New Brunswick", "Ontario", "Quebec"];
    const ca = withZones("ca", Object.fromEntries(names.map((n) => [n.slice(0, 2), n])));
    expect(rankingLine(ca)).toBe("Neighbourhoods are compared only with others in the same province, so a 7 in Quebec and a 7 in Ontario aren’t the same level.");
    expect(rankingScope("ca")).toBe("province");
  });

  test("Great Britain: each nation on its own, named; an older manifest says what the scores are first", () => {
    const gb = withZones("gb", { eng: "England", sco: "Scotland", wal: "Wales" });
    expect(rankingLine(gb)).toBe("Neighbourhoods are compared only with others in the same nation (England, Scotland or Wales), so a 7 in England and a 7 in Scotland aren’t the same level.");
    const old = { ...gb, zones: { ...gb.zones, indicators: [{ id: "overall", label: "Overall deprivation", nations: {} }] } } as unknown as RegionManifest;
    expect(rankingLine(old)).toMatch(/^“Best” and “worst” compare neighbourhoods on official deprivation measures\. Neighbourhoods are compared only with others in the same nation/);
    expect(rankingScope("gb")).toBe("nation");
  });

  test("a region with several nations we have no words for is still said to be ranked in parts", () => {
    expect(rankingLine(withZones("zz", { a: "North", b: "South" }))).toBe("Neighbourhoods are compared only with others in the same nation (North or South), so a 7 in North and a 7 in South aren’t the same level.");
  });

  test("no neighbourhood measure: nothing to say", () => {
    expect(rankingLine({ ...base, zones: { ...base.zones, indicators: [] } } as RegionManifest)).toBeNull();
  });
});

/**
 * Every region the app offers must explain itself (docs/ADDING-A-REGION.md). While the content is
 * being written this reports what's missing; set STRICT once every region has its file.
 */
const STRICT = true;
const CONTENT = import.meta.glob("./regions/*.ts");

describe("every region has a 'How the scores are made' module", () => {
  const ids = Object.keys(REGIONS);
  const needed = [...new Set(ids.map(contentId))].sort();
  const have = Object.keys(CONTENT).map((p) => p.replace(/^\.\/regions\/|\.ts$/g, ""));

  test("a content file for every region (US states share us.ts)", () => {
    const missing = needed.filter((id) => !have.includes(id));
    if (missing.length) console.warn(`No methodology content yet for: ${missing.join(", ")}`);
    if (STRICT) expect(missing).toEqual([]);
    // never a file for a region the app doesn't offer (a typo, or a retired region)
    expect(have.filter((id) => !needed.includes(id))).toEqual([]);
  });

  test("each file's ranking scope agrees with the line shown where the score is chosen, and its links are https", async () => {
    for (const id of have) {
      const regionId = id === "us" ? "us-sc" : id;
      const m = await loadMethodology(regionId, "South Carolina");
      expect(m, `${id}.ts exports a methodology`).not.toBeNull();
      expect(m!.measure.ranking.scope, `${id}.ts ranking scope`).toBe(rankingScope(regionId));
      for (const s of m!.measure.sources) if (s.url) expect(s.url, `${id}.ts source ${s.name}`).toMatch(/^https:\/\/[^/]/);
    }
  });
});

test("the explainer says which journey a public transport time is, where there is any", async () => {
  const { travelParagraphs } = await import("./shared");
  const m = { arriveBy: "09:00", locale: "en-GB", units: "imperial" } as unknown as RegionManifest;
  expect(travelParagraphs(m).join(" ")).not.toContain("08:30");
  expect(travelParagraphs({ ...m, transit: { date: "2026-12-15" } } as unknown as RegionManifest).join(" ")).toContain("gets in between 08:30 and 09:00");
});
