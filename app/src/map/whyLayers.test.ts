import type { QueryResult, RegionManifest } from "@homearea/engine";
import { describe, expect, test } from "vitest";
import { resultQuery, toQuery } from "../state/store";
import { newTarget, noFilters, type SearchState } from "../state/types";
import { MODE_COLOURS } from "./style";
import { howItsMade, reachLayers } from "./whyLayers";

const manifest = { id: "gb", name: "Great Britain", locale: "en-GB", modes: {} } as unknown as RegionManifest;
const shape: GeoJSON.MultiPolygon = { type: "MultiPolygon", coordinates: [[[[0, 0], [1, 0], [1, 1], [0, 0]]]] };
const target = (label: string, modes: Record<string, GeoJSON.MultiPolygon>) => ({ label, at: [0, 0] as [number, number], modes, area: shape, areaKm2: 1, warnings: [] });
const result = (over: Partial<QueryResult>): QueryResult =>
  ({ targets: [], extent: null, excluded: null, warnings: [], result: shape, areaKm2: 1, parts: 1, areas: [], stats: { ms: 1, bytes: 1, cells: 1 }, ...over }) as QueryResult;
const search = (targets: SearchState["targets"]) => toQuery({ targets, combine: "all", filters: noFilters(), area: null, prefs: { channel: "rent", propertyType: "any" } } as SearchState);

describe("why layers: each way of travelling, named", () => {
  test("one place: the mode and its time; several: the place too, in the search's order", () => {
    const one = reachLayers(result({ targets: [target("Work", { drive: shape, transit: shape })] }), search([newTarget({ at: [0, 0], modes: { drive: 20, transit: 30 } })]), manifest);
    expect(one.map((l) => l.label)).toEqual(["Drive · 20 min", "Any public transport · 30 min"]);
    expect(one[0]).toMatchObject({ key: "0:drive", colour: MODE_COLOURS.drive });
    const two = reachLayers(
      result({ targets: [target("Work", { cycle: shape }), target("School", { walk: shape })] }),
      // an unplaced target in the search doesn't shift the numbering
      search([newTarget({ at: [0, 0], modes: { cycle: 15 } }), newTarget(), newTarget({ at: [1, 1], modes: { walk: 10 } })]),
      manifest,
    );
    expect(two.map((l) => [l.key, l.label])).toEqual([
      ["0:cycle", "Cycle to Work · 15 min"],
      ["1:walk", "Walk to School · 10 min"],
    ]);
  });

  test("times come from the search the answer was worked out for, not one edited since", () => {
    const shown = search([newTarget({ at: [0, 0], modes: { drive: 20 } })]);
    const edited = { targets: [newTarget({ at: [0, 0], modes: { drive: 45 } })], combine: "all", filters: noFilters(), area: null, prefs: { channel: "rent", propertyType: "any" } } as SearchState;
    const q = resultQuery({ resultFor: JSON.stringify(shown), search: edited });
    expect(reachLayers(result({ targets: [target("Work", { drive: shape })] }), q, manifest)[0].label).toBe("Drive · 20 min");
    expect(resultQuery({ resultFor: null, search: edited }).targets[0].modes.drive).toBe(45);
  });

  test("an empty reach (nothing in time) gets no row", () => {
    const empty: GeoJSON.MultiPolygon = { type: "MultiPolygon", coordinates: [] };
    expect(reachLayers(result({ targets: [target("Work", { walk: empty })] }), search([newTarget({ at: [0, 0], modes: { walk: 5 } })]), manifest)).toEqual([]);
  });

  test("how the answer was made, from what the search had", () => {
    const work = target("Work", { drive: shape });
    expect(howItsMade(result({ targets: [work] }), [{} as never], "all")).toBe("anywhere you can get to Work in your time");
    expect(howItsMade(result({ targets: [work], extent: shape, excluded: shape }), [{} as never, {} as never], "all")).toBe(
      "anywhere one of your ways of getting to Work fits your time, inside the area you chose, and not ruled out by your neighbourhood choices",
    );
    expect(howItsMade(result({ targets: [work, work] }), [], "any")).toMatch(/at least one of your places/);
    expect(howItsMade(result({ targets: [work, work] }), [], "all")).toMatch(/every one of your places/);
    expect(howItsMade(result({ excluded: shape }), [], "all", "neighborhood")).toBe("not ruled out by your neighborhood choices");
    expect(howItsMade(result({ extent: shape }), [], "all")).toBe("anywhere inside the area you chose");
  });
});
