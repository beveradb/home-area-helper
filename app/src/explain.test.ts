import type { PointFacts, RegionManifest } from "@homearea/engine";
import { describe, expect, test } from "vitest";
import { explainPoint } from "./explain";
import { newTarget, noFilters, type SearchState } from "./state/types";

const manifest = {
  id: "gb",
  units: "imperial",
  locale: "en-GB",
  modes: { walk: { label: "Walk", enabled: true }, cycle: { label: "Cycle", enabled: true } },
  zones: {
    indicators: [
      { id: "overall", label: "Overall deprivation", nations: {} },
      { id: "crime", label: "Crime", nations: {} },
    ],
    nations: {},
  },
  walkability: { file: "w", layer: "w", minzoom: 8, maxzoom: 12, step: 10, note: "" },
} as unknown as RegionManifest;

const search = (over: Partial<SearchState> = {}): SearchState => ({
  targets: [{ ...newTarget(), label: "Leeds station", at: [-1.54, 53.79], modes: { cycle: 20 } }],
  combine: "all",
  area: null,
  filters: { ...noFilters(), walkability: 70, deprivation: { overall: 6 } },
  prefs: {} as SearchState["prefs"],
  ...over,
});

const facts = (over: Partial<PointFacts> = {}): PointFacts => ({
  at: [-1.6, 53.8],
  inResult: false,
  combine: "all",
  targets: [{ label: "Leeds station", ok: true, modes: [{ mode: "cycle", limitMin: 20, minutes: 14 }] }],
  extent: null,
  zone: { name: "Leeds 042A", nat: "E", deciles: { overall: 3, crime: 7 } },
  walkability: 80,
  filters: { deprivation: { overall: 6 }, walkability: 70 },
  ...over,
});

describe("why not here, in words", () => {
  test("one thing missed: deprivation, said with the scale and what was asked", () => {
    const e = explainPoint(facts(), manifest, search());
    expect(e.verdict).toBe("It misses one thing:");
    expect(e.rows[0]).toEqual({
      met: false,
      text: "Overall deprivation: 3 out of 10 here (1 is worst, 10 best). You asked for better half, 6 or more.",
    });
    expect(e.rows).toContainEqual({ met: true, text: "14 min by bike to Leeds station (up to 20 is fine)" });
    expect(e.rows).toContainEqual({ met: true, text: "Walkability 80 here (you asked for 70+, very walkable)" });
    // a measure the search didn't use is a plain fact at the end
    expect(e.rows.at(-1)).toEqual({ met: null, text: "Crime: 7 out of 10 (1 is worst, 10 best)" });
  });

  test("too far: how long it would take, or that it's past the limit", () => {
    const over = facts({ targets: [{ label: "Leeds station", ok: false, modes: [{ mode: "cycle", limitMin: 20, minutes: 26 }] }], zone: { name: "x", nat: "E", deciles: { overall: 8 } } });
    expect(explainPoint(over, manifest, search()).rows[0]).toEqual({ met: false, text: "26 min by bike to Leeds station, over your 20" });
    const far = facts({ targets: [{ label: "Leeds station", ok: false, modes: [{ mode: "cycle", limitMin: 20, minutes: null }] }] });
    expect(explainPoint(far, manifest, search()).rows[0]).toEqual({ met: false, text: "More than 20 min by bike to Leeds station" });
    const two = facts({ targets: [{ label: "Leeds station", ok: false, modes: [{ mode: "cycle", limitMin: 20, minutes: 26 }, { mode: "walk", limitMin: 30, minutes: null }] }] });
    expect(explainPoint(two, manifest, search()).rows[0].text).toBe("Too far from Leeds station: 26 min by bike (you said 20), more than 30 min on foot");
  });

  test("outside where you chose to look, in the region's units", () => {
    const s = search({ targets: [newTarget()], area: { kind: "circle", label: "Headingley", at: [-1.58, 53.82], miles: 2 } });
    const f = facts({ targets: [], extent: { label: "Headingley", inside: false }, zone: { name: "x", nat: "E", deciles: { overall: 9 } } });
    const e = explainPoint(f, manifest, s);
    expect(e.rows[0]).toEqual({ met: false, text: "Outside 2 miles of Headingley" });
  });

  test("in the answer: it meets everything", () => {
    const e = explainPoint(facts({ inResult: true, zone: { name: "x", nat: "E", deciles: { overall: 7 } } }), manifest, search());
    expect(e.verdict).toBe("This spot is in your areas: it meets everything you asked for.");
    expect(e.rows.every((r) => r.met !== false)).toBe(true);
  });

  test("no figures here (over a border) is a miss, said plainly", () => {
    const e = explainPoint(facts({ zone: null }), manifest, search());
    expect(e.rows[0]).toMatchObject({ met: false, text: expect.stringMatching(/^No overall deprivation figures here/) });
  });

  test("near any of two places: one is enough", () => {
    const s = search({ combine: "any", targets: [search().targets[0], { ...newTarget(), label: "Work", at: [-1.5, 53.8], modes: { walk: 10 } }] });
    const f = facts({
      combine: "any",
      inResult: true,
      zone: { name: "x", nat: "E", deciles: { overall: 7 } },
      targets: [facts().targets[0], { label: "Work", ok: false, modes: [{ mode: "walk", limitMin: 10, minutes: null }] }],
    });
    const e = explainPoint(f, manifest, s);
    expect(e.rows.filter((r) => r.met === false)).toEqual([]);
    // both places are still listed: the one that's enough, then the other
    expect(e.rows.map((r) => r.text)).toEqual(
      expect.arrayContaining(["14 min by bike to Leeds station (up to 20 is fine)", "More than 10 min on foot to Work"]),
    );
    expect(e.rows.find((r) => r.text.endsWith("to Work"))!.met).toBeNull();
  });
});
