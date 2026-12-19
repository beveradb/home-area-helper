/** Cycling or driving to the station: the choice, the words, the link and the query. */
import type { PointFacts, RegionManifest } from "@homearea/engine";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test } from "vitest";
import { CommuteEditor } from "./components/CommuteEditor";
import { toQuery, useApp } from "./state/store";
import { DEFAULT_PREFS, newTarget, noFilters, type SearchState, type TargetDraft } from "./state/types";
import { decodeSearch, encodeSearch } from "./state/url";
import { explainPoint } from "./explain";
import { stationModes, targetChip } from "./words";

const mode = (label: string, enabled = true) => ({ label, enabled });
const manifest = {
  id: "gb", locale: "en-GB", units: "imperial", arriveBy: "09:00", bbox: [-1, 52, 1, 53],
  modes: { walk: mode("Walk"), cycle: mode("Cycle"), drive: mode("Drive"), bus: mode("Bus"), coach: mode("Coach"), train: mode("Train"), transit: mode("Any public transport") },
  transit: { date: "2026-12-15", modes: {} }, zones: { indicators: [] },
} as unknown as RegionManifest;

const search = (t: Partial<TargetDraft>): SearchState => ({
  targets: [newTarget({ label: "London", at: [-0.12, 52.5], ...t })], combine: "all", filters: noFilters(), area: null, prefs: { ...DEFAULT_PREFS },
});

function Editor() {
  const target = useApp((s) => s.search.targets[0]);
  return <CommuteEditor target={target} index={0} manifest={manifest} canRemove={false} />;
}
const show = (t: Partial<TargetDraft>) => {
  useApp.setState({ manifest, search: search(t) });
  render(<Editor />);
};
const choice = () => screen.queryByRole("combobox", { name: "Getting to the station" });

beforeEach(() => useApp.setState({ search: search({}) }));

describe("getting to the station", () => {
  test("is asked only when a train, coach or any public transport is chosen", async () => {
    show({ modes: { drive: 30, bus: 20 } });
    expect(choice()).toBeNull();
    await userEvent.click(screen.getByRole("checkbox", { name: /Train/ }));
    expect(choice()).toHaveValue("walk");
  });

  test("choosing the car changes the search, and says what we can't know", async () => {
    show({ modes: { train: 60 } });
    expect(screen.queryByText(/has parking/)).toBeNull();
    await userEvent.selectOptions(choice()!, "drive");
    expect(toQuery(useApp.getState().search).targets[0].toStation).toBe("drive");
    expect(screen.getByText(/can’t tell whether a station has parking/)).toBeInTheDocument();
    // the limit is the train's, and the drive comes on top
    expect(screen.getByText("Your limit is for the journey from the station. Driving to it, up to 30 minutes, comes on top. We can’t tell whether a station has parking, or space in it.")).toBeInTheDocument();
    await userEvent.selectOptions(choice()!, "cycle");
    expect(screen.getByText("Your limit is for the journey from the station. Cycling to it, up to 20 minutes, comes on top.")).toBeInTheDocument();
  });

  test("a search that walks is the query it always was", () => {
    for (const t of [{ modes: { train: 60 } }, { modes: { train: 60 }, toStation: "walk" as const }, { modes: { bus: 60 }, toStation: "drive" as const }])
      expect(toQuery(search(t)).targets[0]).not.toHaveProperty("toStation");
  });

  test("a link keeps it, and an old or odd link means walking", () => {
    const back = (t: Partial<TargetDraft>) => decodeSearch(`#${encodeSearch(search(t))}`)!.targets[0].toStation;
    expect(back({ modes: { train: 60 }, toStation: "cycle" })).toBe("cycle");
    expect(back({ modes: { train: 60 } })).toBeUndefined();
    expect(encodeSearch(search({ modes: { train: 60 }, toStation: "walk" }))).toBe(encodeSearch(search({ modes: { train: 60 } })));
    expect(back({ modes: { train: 60 }, toStation: "constructor" as never })).toBeUndefined();
  });

  test("a region whose public transport is only buses isn't asked", async () => {
    const buses = { ...manifest, modes: { ...manifest.modes, train: mode("Train", false), coach: mode("Coach", false) }, transit: { date: "2026-12-15", modes: { bus: [1], transit: [1, 5] } } } as unknown as RegionManifest;
    expect(stationModes(buses)).toEqual([]);
    expect(stationModes({ ...buses, transit: { date: "", modes: { transit: [1, 3] } } } as unknown as RegionManifest)).toEqual(["transit"]);
    expect(targetChip(newTarget({ label: "Work", modes: { walk: 20, train: 60 }, toStation: "drive" }), buses)).toBe("20 min walk to Work");
    expect(toQuery(search({ modes: { transit: 60 }, toStation: "drive" })).targets[0].toStation).toBe("drive"); // the engine answers it as on foot
  });

  test("a checked spot names the ride only for the journey that could have one", () => {
    const facts = (modes: object[], more = {}) => ({ at: [0, 52], inResult: false, combine: "all", targets: [{ label: "Work", ok: true, modes, ...more }], extent: null, zone: null, walkability: null, filters: { deprivation: {} } }) as unknown as PointFacts;
    const say = (f: PointFacts) => explainPoint(f, { ...manifest, zones: { indicators: [], nations: {} } } as unknown as RegionManifest, search({ label: "Work", modes: { drive: 30, train: 60 }, toStation: "drive" })).rows[0].text;
    expect(say(facts([{ mode: "drive", limitMin: 30, minutes: 20 }, { mode: "train", limitMin: 60, minutes: 50 }]))).toBe("20 min by car to Work (up to 30 is fine)");
    expect(say(facts([{ mode: "train", limitMin: 60, minutes: 50 }]))).toBe("50 min by train (not counting a drive to the station) to Work (up to 60 is fine)");
    expect(say(facts([{ mode: "train", limitMin: 60, minutes: 50 }], { ok: false, beyondRadius: true }))).toBe("Further from Work than the distance you set");
  });

  test("the search's own words say it", () => {
    expect(targetChip(newTarget({ label: "London", modes: { train: 60 }, toStation: "drive" }), manifest)).toBe("60 min train to London, plus a drive to the station");
    expect(targetChip(newTarget({ label: "London", modes: { train: 60 }, toStation: "cycle" }), manifest)).toBe("60 min train to London, plus a cycle to the station");
    expect(targetChip(newTarget({ label: "London", modes: { bus: 60 }, toStation: "cycle" }), manifest)).toBe("60 min bus to London");
  });
});
