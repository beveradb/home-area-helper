/** Cycling or driving to the station: the choice, the words, the link and the query. */
import type { RegionManifest } from "@homearea/engine";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test } from "vitest";
import { CommuteEditor } from "./components/CommuteEditor";
import { toQuery, useApp } from "./state/store";
import { DEFAULT_PREFS, newTarget, noFilters, type SearchState, type TargetDraft } from "./state/types";
import { decodeSearch, encodeSearch } from "./state/url";
import { targetChip } from "./words";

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

  test("the search's own words say it", () => {
    expect(targetChip(newTarget({ label: "London", modes: { train: 60 }, toStation: "drive" }), manifest)).toBe("60 min train to London, driving to the station");
    expect(targetChip(newTarget({ label: "London", modes: { train: 60 }, toStation: "cycle" }), manifest)).toBe("60 min train to London, cycling to the station");
    expect(targetChip(newTarget({ label: "London", modes: { bus: 60 }, toStation: "cycle" }), manifest)).toBe("60 min bus to London");
  });
});
