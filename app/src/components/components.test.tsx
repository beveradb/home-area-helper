import type { QueryResult, RegionManifest } from "@homearea/engine";
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

vi.mock("../worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn() }) }));

import { canRun, toQuery, useApp } from "../state/store";
import { newTarget, noFilters } from "../state/types";
import { decileText, Neighbourhood, walkText } from "./Neighbourhood";
import { Results } from "./Results";
import { SearchArea } from "./SearchArea";
import { TargetCard } from "./TargetCard";

const manifest = {
  id: "gb",
  arriveBy: "09:00",
  units: "imperial",
  portals: ["zoopla", "rightmove", "onthemarket"],
  modes: {
    walk: { label: "Walk", enabled: true },
    cycle: { label: "Cycle", enabled: true },
    drive: { label: "Drive", enabled: true },
    bus: { label: "Bus", enabled: false, note: "Coming soon" },
    coach: { label: "Coach", enabled: false, note: "Coming soon" },
    train: { label: "Train, Tube & tram", enabled: false, note: "Coming soon" },
    transit: { label: "Any public transport", enabled: false, note: "Coming soon" },
  },
  zones: {
    decileNote: "Deciles are relative within each nation.",
    nations: { eng: { name: "England", zones: 1 }, sco: { name: "Scotland", zones: 1 } },
    indicators: [
      { id: "overall", label: "Overall deprivation", nations: { eng: "IMD", sco: "SIMD" } },
      { id: "environment", label: "Living environment", nations: { eng: "Living Environment" } },
    ],
  },
  walkability: { file: "walkability.pmtiles", layer: "walk", minzoom: 8, maxzoom: 12, step: 10, note: "An open score." },
} as unknown as RegionManifest;

const square = { type: "MultiPolygon" as const, coordinates: [[[[-0.26, 52.57], [-0.24, 52.57], [-0.24, 52.58], [-0.26, 52.58], [-0.26, 52.57]]]] };

beforeEach(() => {
  useApp.setState({
    manifest,
    search: { targets: [newTarget({ id: "t1" })], combine: "all", filters: noFilters(), area: null, prefs: { channel: "rent", propertyType: "any" } },
    result: null,
    status: "idle",
    error: null,
    viewBBox: [-0.3, 52.55, -0.2, 52.6],
  });
});

test("decileText and walkText", () => {
  expect(decileText(0)).toBe("Any");
  expect(decileText(1)).toBe("Any");
  expect(decileText(7)).toBe("Least deprived 40%");
  expect(decileText(10)).toBe("Least deprived 10%");
  expect(walkText(0)).toBe("Any");
  expect(walkText(70)).toMatch(/very walkable/);
  expect(walkText(90)).toMatch(/walker's paradise/);
  expect(walkText(30)).toMatch(/car-dependent/);
});

describe("TargetCard", () => {
  function Live() {
    const target = useApp((s) => s.search.targets[0]);
    return <TargetCard target={target} index={0} manifest={manifest} canRemove={false} />;
  }
  const card = () => render(<Live />);

  test("offers enabled modes and marks transit as coming soon", async () => {
    card();
    expect(screen.getByRole("combobox", { name: "Walk" })).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: "Bus" })).not.toBeInTheDocument();
    expect(screen.getAllByText("Coming soon")).toHaveLength(4);
    expect(screen.queryByText(/1 mile circle/)).not.toBeInTheDocument(); // not until it's placed
    act(() => useApp.getState().updateTarget("t1", { at: [-0.25, 52.57] }));
    expect(await screen.findByText(/1 mile circle/)).toBeInTheDocument();
  });

  test("choosing minutes updates the store", async () => {
    const u = userEvent.setup();
    card();
    await u.selectOptions(screen.getByRole("combobox", { name: "Drive" }), "30");
    expect(useApp.getState().search.targets[0].modes.drive).toBe(30);
    expect(screen.queryByRole("slider")).not.toBeInTheDocument(); // filters live outside targets now
  });
});

describe("Neighbourhood", () => {
  test("deprivation and walkability are search-wide; decile 1 and walkability 0 mean off", () => {
    render(<Neighbourhood manifest={manifest} />);
    const dep = screen.getByRole("slider", { name: "Overall deprivation" });
    fireEvent.change(dep, { target: { value: "3" } });
    expect(useApp.getState().search.filters.deprivation.overall).toBe(3);
    expect(screen.getByText("Least deprived 80%")).toBeInTheDocument();
    fireEvent.change(dep, { target: { value: "1" } });
    expect(useApp.getState().search.filters.deprivation.overall).toBe(0);
    const walk = screen.getByRole("slider", { name: "Walkability" });
    fireEvent.change(walk, { target: { value: "4" } }); // 0, 30, 50, 60, [70]
    expect(useApp.getState().search.filters.walkability).toBe(70);
    expect(screen.getByText(/70\+ · very walkable/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Neighbourhood filters \(1 on\)/ })).toBeInTheDocument();
  });

  test("warns when a filter isn't published for a nation", () => {
    useApp.getState().setFilter("environment", 6);
    render(<Neighbourhood manifest={manifest} />);
    expect(screen.getByText(/Not published for Scotland/)).toBeInTheDocument();
  });

  test("no walkability control for a region without the data", () => {
    render(<Neighbourhood manifest={{ ...manifest, walkability: undefined }} />);
    expect(screen.queryByRole("slider", { name: "Walkability" })).not.toBeInTheDocument();
  });
});

describe("SearchArea", () => {
  test("around a place, or the map view", async () => {
    const u = userEvent.setup();
    render(<SearchArea />);
    expect(screen.getByRole("radio", { name: "Not set" })).toBeChecked();
    await u.click(screen.getByRole("radio", { name: "Around a place" }));
    expect(useApp.getState().search.area).toMatchObject({ kind: "circle", at: null, miles: 3 });
    expect(screen.getByRole("combobox", { name: "Town, city or place" })).toBeInTheDocument();
    fireEvent.change(screen.getByRole("spinbutton"), { target: { value: "500" } });
    expect(useApp.getState().search.area).toMatchObject({ miles: 50 }); // capped
    await u.click(screen.getByRole("radio", { name: "The map view" }));
    expect(useApp.getState().search.area).toEqual({ kind: "bbox", label: "the map view", bbox: [-0.3, 52.55, -0.2, 52.6] });
    await u.click(screen.getByRole("radio", { name: "Not set" }));
    expect(useApp.getState().search.area).toBeNull();
  });
});

describe("Results", () => {
  const result = (over: Partial<QueryResult> = {}): QueryResult => ({
    targets: [{ label: "Station", at: [-0.25, 52.575], modes: { walk: square }, area: square, areaKm2: 3, warnings: ["Bus isn't available yet, so it was left out."] }],
    extent: null,
    excluded: null,
    warnings: [],
    result: square,
    areaKm2: 3,
    parts: 1,
    stats: { ms: 1200, bytes: 1, cells: 1 },
    ...over,
  });

  test("shows the area, warnings, legend and portal links", () => {
    useApp.setState({ result: result(), status: "done" });
    render(<Results />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("1.2 sq miles");
    expect(screen.getByText(/Bus isn't available yet/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Walk reach/ })).toBeChecked();
    expect(screen.getByRole("link", { name: "Zoopla" })).toHaveAttribute("href", expect.stringContaining("polyenc="));
  });

  test("explains an empty result and offers no links", () => {
    useApp.setState({ result: result({ result: { type: "MultiPolygon", coordinates: [] }, parts: 0, areaKm2: 0, emptyBecause: "No area near Station meets Income ≥ 10." }), status: "done" });
    render(<Results />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("No matching area");
    expect(screen.getByText(/meets Income ≥ 10/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Zoopla" })).not.toBeInTheDocument();
  });

  test("shows run errors as alerts", () => {
    useApp.setState({ status: "error", error: "No walkable roads within 2 km of this point." });
    render(<Results />);
    expect(screen.getByRole("alert")).toHaveTextContent("No walkable roads");
  });
});

describe("store", () => {
  test("toQuery keeps placed targets, converts miles, and passes area and filters", () => {
    const q = toQuery({
      combine: "any",
      prefs: { channel: "rent", propertyType: "any" },
      filters: { deprivation: { overall: 6 }, walkability: 70 },
      area: { kind: "circle", label: "Bath", at: [-2.36, 51.38], miles: 2 },
      targets: [newTarget({ label: "", at: [0, 52], fallbackMiles: 2, maxMiles: 5 }), newTarget({ label: "Nowhere", at: null })],
    });
    expect(q.combine).toBe("any");
    expect(q.filters).toEqual({ deprivation: { overall: 6 }, walkability: 70 });
    expect(q.extent).toMatchObject({ kind: "circle", label: "Bath", radiusM: expect.closeTo(3218.7, 0) });
    expect(q.targets).toHaveLength(1);
    expect(q.targets[0].label).toBe("your target");
    expect(q.targets[0].fallbackRadiusM).toBeCloseTo(3218.7, 0);
    expect(q.targets[0].maxRadiusM).toBeCloseTo(8046.7, 0);
  });

  test("run without a placed target or an area asks for one", async () => {
    await useApp.getState().run();
    expect(useApp.getState().status).toBe("error");
    expect(useApp.getState().error).toMatch(/Pick a place .* or choose an area/);
  });

  test("an area alone is enough to run; an unplaced circle isn't", () => {
    const base = useApp.getState().search;
    expect(canRun(base)).toBe(false);
    expect(canRun({ ...base, area: { kind: "circle", label: "Bath", at: null, miles: 2 } })).toBe(false);
    expect(canRun({ ...base, area: { kind: "circle", label: "Bath", at: [-2.36, 51.38], miles: 2 } })).toBe(true);
    expect(canRun({ ...base, area: { kind: "bbox", label: "the map view", bbox: [-2.4, 51.3, -2.3, 51.4] } })).toBe(true);
  });

  test("add and remove targets, never fewer than one", () => {
    const s = useApp.getState();
    s.addTarget();
    expect(useApp.getState().search.targets).toHaveLength(2);
    const [a, b] = useApp.getState().search.targets;
    s.removeTarget(a.id);
    s.removeTarget(b.id);
    expect(useApp.getState().search.targets).toHaveLength(1);
  });
});
