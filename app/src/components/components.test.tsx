import type { QueryResult, RegionManifest } from "@homearea/engine";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

vi.mock("../worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn() }) }));

import { toQuery, useApp } from "../state/store";
import { newTarget } from "../state/types";
import { Results } from "./Results";
import { decileText, TargetCard } from "./TargetCard";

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
} as unknown as RegionManifest;

const square = { type: "MultiPolygon" as const, coordinates: [[[[-0.26, 52.57], [-0.24, 52.57], [-0.24, 52.58], [-0.26, 52.58], [-0.26, 52.57]]]] };

beforeEach(() => {
  useApp.setState({ manifest, search: { targets: [newTarget({ id: "t1" })], combine: "all", prefs: { channel: "rent", propertyType: "any" } }, result: null, status: "idle", error: null });
});

test("decileText", () => {
  expect(decileText(0)).toBe("Any");
  expect(decileText(1)).toBe("Any");
  expect(decileText(7)).toBe("Least deprived 40%");
  expect(decileText(10)).toBe("Least deprived 10%");
});

describe("TargetCard", () => {
  function Live() {
    const target = useApp((s) => s.search.targets[0]);
    return <TargetCard target={target} index={0} manifest={manifest} canRemove={false} />;
  }
  const card = () => render(<Live />);

  test("offers enabled modes and marks transit as coming soon", () => {
    card();
    expect(screen.getByRole("combobox", { name: "Walk" })).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: "Bus" })).not.toBeInTheDocument();
    expect(screen.getAllByText("Coming soon")).toHaveLength(4);
    expect(screen.getByText(/1 mile circle/)).toBeInTheDocument();
  });

  test("choosing minutes and a filter updates the store; decile 1 means off", async () => {
    const u = userEvent.setup();
    card();
    await u.selectOptions(screen.getByRole("combobox", { name: "Drive" }), "30");
    expect(useApp.getState().search.targets[0].modes.drive).toBe(30);
    const slider = screen.getByRole("slider", { name: "Overall deprivation" });
    fireEvent.change(slider, { target: { value: "3" } });
    expect(useApp.getState().search.targets[0].filters.overall).toBe(3);
    expect(screen.getByText("Least deprived 80%")).toBeInTheDocument();
    fireEvent.change(slider, { target: { value: "1" } });
    expect(useApp.getState().search.targets[0].filters.overall).toBe(0);
  });

  test("warns when a filter isn't published for a nation", () => {
    useApp.getState().setFilter("t1", "environment", 6);
    card();
    expect(screen.getByText(/Not published for Scotland/)).toBeInTheDocument();
  });
});

describe("Results", () => {
  const result = (over: Partial<QueryResult> = {}): QueryResult => ({
    targets: [{ label: "Station", at: [-0.25, 52.575], modes: { walk: square }, excluded: null, area: square, areaKm2: 3, warnings: ["Bus isn't available yet, so it was left out."] }],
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
  test("toQuery keeps placed targets and converts miles", () => {
    const q = toQuery({
      combine: "any",
      prefs: { channel: "rent", propertyType: "any" },
      targets: [newTarget({ label: "", at: [0, 52], fallbackMiles: 2, maxMiles: 5 }), newTarget({ label: "Nowhere", at: null })],
    });
    expect(q.combine).toBe("any");
    expect(q.targets).toHaveLength(1);
    expect(q.targets[0].label).toBe("your target");
    expect(q.targets[0].fallbackRadiusM).toBeCloseTo(3218.7, 0);
    expect(q.targets[0].maxRadiusM).toBeCloseTo(8046.7, 0);
  });

  test("run without a placed target asks the user to pick one", async () => {
    await useApp.getState().run();
    expect(useApp.getState().status).toBe("error");
    expect(useApp.getState().error).toMatch(/Pick a place/);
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
