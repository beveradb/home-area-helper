import type { AreaInfo, QueryResult, RegionManifest } from "@homearea/engine";
import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, onTestFinished, test, vi } from "vitest";

vi.mock("../worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn(), areaWalkability: vi.fn() }) }));

import { exampleFor } from "../examples";
import { saveSearch } from "../state/saved";
import { allWhyLayers, canRun, kindOf, readyToRun, toQuery, useApp } from "../state/store";
import { newTarget, noFilters } from "../state/types";
import { targetChip } from "../words";
import { AreaEditor } from "./AreaEditor";
import { AreasView, splitAreas } from "./AreasView";
import { Chips } from "./Chips";
import { CommuteEditor } from "./CommuteEditor";
import { HomesSheet } from "./HomesSheet";
import { InfoSheet } from "./InfoSheet";
import { PlaceSearch } from "./PlaceSearch";
import { RegionStep } from "./RegionStep";
import { SearchSummary } from "./SearchSummary";
import { NeighbourhoodEditor } from "./NeighbourhoodEditor";
import { SavedView } from "./SavedView";
import { StepFlow } from "./StepFlow";
import { TabBar } from "./TabBar";
import { WhySheet } from "./WhySheet";

const manifest = {
  id: "test",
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
      { id: "crime", label: "Crime", nations: { eng: "Crime", sco: "Crime" } },
      { id: "environment", label: "Living environment", nations: { eng: "Living Environment" } },
    ],
  },
  walkability: { file: "walkability.pmtiles", layer: "walk", minzoom: 8, maxzoom: 12, step: 10, note: "An open score." },
  geocode: { postcodes: "", names: "" },
  attribution: [{ text: "© OpenStreetMap contributors" }],
  version: "test",
} as unknown as RegionManifest;

const ring = (x: number) => [[x, 52.57], [x + 0.02, 52.57], [x + 0.02, 52.58], [x, 52.58], [x, 52.57]];
const square = { type: "MultiPolygon" as const, coordinates: [[ring(-0.26)]] };
const area = (index: number, areaKm2: number, minutes = 12): AreaInfo => ({ index, areaKm2, centre: [-0.25, 52.575], minutes: [{ target: 0, mode: "cycle", minutes }] });

const result = (over: Partial<QueryResult> = {}): QueryResult => ({
  targets: [{ label: "Station", at: [-0.25, 52.575], modes: { walk: square }, area: square, areaKm2: 3, warnings: ["Bus isn't available yet, so it was left out."] }],
  extent: null,
  excluded: null,
  warnings: [],
  result: square,
  areaKm2: 3,
  parts: 1,
  areas: [area(0, 3)],
  stats: { ms: 1200, bytes: 1, cells: 1 },
  ...over,
});

beforeEach(() => {
  history.replaceState(null, "", "/");
  localStorage.clear();
  useApp.setState({
    manifest,
    regions: null,
    regionId: "gb",
    regionAsk: null,
    regionPending: false,
    search: { targets: [newTarget({ id: "t1" })], combine: "all", filters: noFilters(), area: null, prefs: { channel: "rent", propertyType: "any" } },
    result: null,
    resultFor: null,
    status: "idle",
    error: null,
    view: "search",
    wizard: { active: true, step: 1, kind: null },
    sheet: null,
    selectedArea: null,
    areaNames: {},
    areaTowns: {},
    areasNamed: false,
    areaWalk: null,
    fallbackOk: {},
    why: allWhyLayers(),
    choropleth: null,
    notice: null,
    saved: [],
    viewBBox: [-0.3, 52.55, -0.2, 52.6],
  });
});

describe("the three questions", () => {
  test("one place: answer, place it, choose a way to travel, then the neighbourhood, then areas", async () => {
    const u = userEvent.setup();
    render(<StepFlow manifest={manifest} />);
    expect(screen.getByRole("img", { name: "Step 1 of 3" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Show me an example/ })).not.toBeInTheDocument(); // this region has none
    await u.click(screen.getByRole("button", { name: /Yes, one place/ }));
    expect(useApp.getState().wizard).toMatchObject({ step: 2, kind: "one" });
    const next = screen.getByRole("button", { name: "Next" });
    expect(next).toBeDisabled();
    expect(screen.getByText("Choose a place to continue.")).toBeInTheDocument();
    act(() => useApp.getState().updateTarget("t1", { at: [-0.25, 52.57], label: "Station" }));
    expect(next).toBeDisabled(); // a pin with no way to travel would only draw a meaningless circle
    expect(screen.getByText("Choose how you’d travel to continue.")).toBeInTheDocument();
    await u.click(screen.getByRole("checkbox", { name: "Cycle" }));
    expect(useApp.getState().search.targets[0].modes.cycle).toBe(30);
    await u.selectOptions(screen.getByRole("combobox", { name: "Cycle: longest journey" }), "45");
    expect(useApp.getState().search.targets[0].modes.cycle).toBe(45);
    await u.click(next);
    expect(screen.getByRole("heading", { name: "What should the neighbourhood be like?" })).toBeInTheDocument();
    // the button says what it will show; with no engine in this test the answer never arrives
    await u.click(screen.getByRole("button", { name: "Working it out…" }));
    expect(useApp.getState()).toMatchObject({ view: "areas", wizard: { active: false } });
  });

  test("two or more: a card per place, all-or-any, and more can be added", async () => {
    const u = userEvent.setup();
    render(<StepFlow manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: /Yes, two or more/ }));
    expect(useApp.getState().search.targets).toHaveLength(2);
    expect(screen.getByRole("combobox", { name: "And where else?" })).toBeInTheDocument();
    await u.click(screen.getByRole("radio", { name: "Near any of them" }));
    expect(useApp.getState().search.combine).toBe("any");
    await u.click(screen.getByRole("button", { name: /Add another place/ }));
    expect(useApp.getState().search.targets).toHaveLength(3);
    expect(screen.getAllByRole("button", { name: /^Remove/ })).toHaveLength(3);
  });

  test("no commute: asks where to look, and going back to 'one place' drops the unplaced area", async () => {
    const u = userEvent.setup();
    render(<StepFlow manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: /No, just a good area/ }));
    expect(useApp.getState().search.area).toMatchObject({ kind: "circle", at: null, miles: 3 });
    expect(screen.getByRole("combobox", { name: "Which town or area do you want to look in?" })).toBeInTheDocument();
    expect(screen.getByText("Choose a place to look around to continue.")).toBeInTheDocument();
    act(() => useApp.getState().wizardGo(1)); // Back lives in the header
    await u.click(screen.getByRole("button", { name: /Yes, one place/ }));
    expect(useApp.getState().search.area).toBeNull();
  });
});

describe("CommuteEditor", () => {
  function Live() {
    const target = useApp((s) => s.search.targets[0]);
    return <CommuteEditor target={target} index={0} manifest={manifest} canRemove={false} />;
  }

  test("offers only the ways of travelling this region has, with one line for the rest", async () => {
    const u = userEvent.setup();
    render(<Live />);
    expect(screen.getAllByRole("checkbox").map((c) => c.getAttribute("name") ?? (c as HTMLInputElement).labels?.[0]?.textContent?.trim())).toEqual(["Walk", "Cycle", "Drive"]);
    expect(screen.getByText(/Bus, coach and train journeys aren’t available here yet/)).toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: /longest journey/ })).not.toBeInTheDocument();
    await u.click(screen.getByRole("checkbox", { name: "Drive" }));
    expect(screen.getByText(/Driving times are estimates/)).toBeInTheDocument();
    await u.click(screen.getByRole("checkbox", { name: "Drive" }));
    expect(useApp.getState().search.targets[0].modes.drive).toBe(0);
  });

  test("a time from an older link that isn't on the list is still shown", () => {
    act(() => useApp.getState().setMode("t1", "walk", 35));
    render(<Live />);
    expect(screen.getByRole("combobox", { name: "Walk: longest journey" })).toHaveValue("35");
  });
});

describe("NeighbourhoodEditor", () => {
  test("featured criteria up front in words, the rest behind More detail", async () => {
    const u = userEvent.setup();
    render(<NeighbourhoodEditor manifest={manifest} />);
    const overall = screen.getByRole("group", { name: "Overall deprivation" });
    await u.click(within(overall).getByRole("radio", { name: "Better half" }));
    expect(useApp.getState().search.filters.deprivation.overall).toBe(6);
    await u.click(within(screen.getByRole("group", { name: "Walkability" })).getByRole("radio", { name: "Very walkable" }));
    expect(useApp.getState().search.filters.walkability).toBe(70);
    await u.click(within(overall).getByRole("radio", { name: "Any" }));
    expect(useApp.getState().search.filters.deprivation.overall).toBe(0);
    const more = screen.getByText("More detail").closest("details")!;
    expect(more).not.toHaveAttribute("open");
    expect(within(more).getByRole("group", { name: "Living environment", hidden: true })).toBeInTheDocument();
    expect(screen.getByText(/compared only with others in the same nation \(England or Scotland\), so a 7 in England and a 7 in Scotland aren’t the same level/)).toBeInTheDocument();
  });

  test("a set detail opens More detail, shows an off-scale value, and warns about missing nations", () => {
    useApp.getState().setFilter("environment", 7);
    render(<NeighbourhoodEditor manifest={manifest} />);
    expect(screen.getByText("More detail (1 set)").closest("details")).toHaveAttribute("open");
    expect(screen.getByRole("radio", { name: "Best 40%" })).toBeChecked();
    expect(screen.getByText(/Not published for Scotland/)).toBeInTheDocument();
  });

  test("a caution shows under its criterion only while that criterion is in use", async () => {
    const GB_LEVELS = [
      { value: 0, label: "Any", short: "Any" },
      { value: 4, label: "Avoid the worst 30%", short: "Top 70%" },
      { value: 6, label: "Better half", short: "Top half" },
      { value: 8, label: "Best 30%", short: "Top 30%" },
      { value: 10, label: "Best 10%", short: "Top 10%" },
    ];
    const u = userEvent.setup();
    const CAUTION = "This score counts disability among its measures. Use it to understand an area, not to rule people out.";
    const withCaution = {
      ...manifest,
      zones: { ...manifest.zones, indicators: manifest.zones.indicators.map((i) => (i.id === "overall" ? { ...i, words: { chip: "Deprivation", levels: GB_LEVELS, ends: ["Anywhere", "Only the best areas"], caution: CAUTION } } : i)) },
    } as RegionManifest;
    render(<NeighbourhoodEditor manifest={withCaution} />);
    expect(screen.queryByText(CAUTION)).not.toBeInTheDocument();
    const overall = screen.getByRole("group", { name: "Overall deprivation" });
    await u.click(within(overall).getByRole("radio", { name: "Better half" }));
    const note = within(overall).getByText(CAUTION);
    expect(note).toHaveClass("hint");
    expect(note).not.toHaveClass("warn"); // a reminder, not an alarm
    // another criterion in use doesn't bring it with it
    await u.click(within(overall).getByRole("radio", { name: "Any" }));
    await u.click(within(screen.getByRole("group", { name: "Crime" })).getByRole("radio", { name: "Better half" }));
    expect(screen.queryByText(CAUTION)).not.toBeInTheDocument();
  });

  test("no walkability for a region without the data", () => {
    render(<NeighbourhoodEditor manifest={{ ...manifest, walkability: undefined }} />);
    expect(screen.queryByRole("group", { name: "Walkability" })).not.toBeInTheDocument();
  });
});

describe("changing your mind", () => {
  const twoRegions = [
    { id: "gb", name: "Great Britain", version: "v", path: "gb/v", bbox: [-8.7, 49.8, 1.8, 60.9] as [number, number, number, number] },
    { id: "nl", name: "Netherlands", version: "v", path: "nl/v", bbox: [3.3, 50.7, 7.3, 53.6] as [number, number, number, number] },
  ];

  test("the neighbourhood goes back to Any in one tap, and Undo restores it", async () => {
    const u = userEvent.setup();
    render(<NeighbourhoodEditor manifest={manifest} />);
    expect(screen.queryByRole("button", { name: "Set all back to Any" })).not.toBeInTheDocument(); // nothing to undo yet
    act(() => {
      useApp.getState().setFilter("crime", 8);
      useApp.getState().setWalkability(70);
    });
    await u.click(screen.getByRole("button", { name: "Set all back to Any" }));
    expect(useApp.getState().search.filters).toEqual(noFilters());
    expect(useApp.getState().notice?.text).toBe("Neighbourhood set back to Any.");
    act(() => useApp.getState().notice!.undo!());
    expect(useApp.getState().search.filters).toMatchObject({ walkability: 70, deprivation: { crime: 8 } });
  });

  test("removing a chosen place says so, with Undo; an empty one goes quietly", () => {
    useApp.getState().updateTarget("t1", { at: [-0.25, 52.57], label: "Station" });
    useApp.getState().addTarget();
    const blank = useApp.getState().search.targets[1].id;
    useApp.getState().removeTarget(blank);
    expect(useApp.getState().notice).toBeNull();
    useApp.getState().removeTarget("t1");
    expect(useApp.getState().search.targets[0].at).toBeNull();
    expect(useApp.getState().notice?.text).toBe("Removed Station.");
    act(() => useApp.getState().notice!.undo!());
    expect(useApp.getState().search.targets[0].label).toBe("Station");
  });

  test("Undo puts back only the removed place: changes made since are kept", () => {
    useApp.getState().updateTarget("t1", { at: [-0.25, 52.57], label: "Station" });
    useApp.getState().addTarget();
    const b = useApp.getState().search.targets[1].id;
    useApp.getState().updateTarget(b, { at: [-0.24, 52.58], label: "School" });
    useApp.getState().removeTarget("t1");
    useApp.getState().setMode(b, "cycle", 20);
    useApp.getState().setWalkability(70);
    act(() => useApp.getState().notice!.undo!());
    const s = useApp.getState().search;
    expect(s.targets.map((t) => t.label)).toEqual(["Station", "School"]);
    expect(s.targets[1].modes.cycle).toBe(20);
    expect(s.filters.walkability).toBe(70);
  });

  test("opening a saved search over an answered one can be undone", async () => {
    const u = userEvent.setup();
    useApp.getState().updateTarget("t1", { at: [-0.25, 52.57], label: "Station" });
    useApp.setState({ view: "saved", wizard: { active: false, step: 1, kind: "one" }, saved: saveSearch("Work", { targets: [newTarget({ id: "w", label: "Office", at: [-0.24, 52.58] })], combine: "all", filters: noFilters(), area: null, prefs: { channel: "rent", propertyType: "any" } }, "gb") });
    // the engine isn't here: opening the search mustn't try to run it
    const run = useApp.getState().run;
    useApp.setState({ run: async () => {} });
    onTestFinished(() => useApp.setState({ run }));
    render(<SavedView />);
    await u.click(screen.getByRole("button", { name: /^Work/ }));
    expect(useApp.getState().search.targets[0].label).toBe("Office");
    expect(useApp.getState().notice?.text).toBe("Your search was replaced.");
    act(() => useApp.getState().notice!.undo!());
    expect(useApp.getState().search.targets[0].label).toBe("Station");
    expect(useApp.getState().view).toBe("saved");
  });

  test("the first question says where you're looking and offers somewhere else, unless it just asked", async () => {
    const u = userEvent.setup();
    useApp.setState({ regions: twoRegions });
    const { unmount } = render(<StepFlow manifest={manifest} />);
    expect(screen.getByText(/Looking in Great Britain\./)).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Look somewhere else" }));
    expect(useApp.getState().regionAsk).toMatchObject({ from: "change" });
    unmount();
    useApp.setState({ regionAsk: null, wizard: { active: true, step: 1, kind: null, region: true } });
    render(<StepFlow manifest={manifest} />);
    expect(screen.queryByRole("button", { name: "Look somewhere else" })).not.toBeInTheDocument();
  });

  test("with only one region there's nowhere else to offer", () => {
    render(<StepFlow manifest={manifest} />);
    expect(screen.queryByText(/Looking in/)).not.toBeInTheDocument();
  });
});

describe("AreaEditor", () => {
  test("around a place with a distance, or the area the map shows", async () => {
    const u = userEvent.setup();
    useApp.getState().setArea({ kind: "circle", label: "", at: null, miles: 3 });
    render(<AreaEditor />);
    await u.selectOptions(screen.getByRole("combobox", { name: "How far around it?" }), "10");
    expect(useApp.getState().search.area).toMatchObject({ kind: "circle", miles: 10 });
    await u.click(screen.getByRole("button", { name: "Use the area shown on the map" }));
    expect(useApp.getState().search.area).toEqual({ kind: "bbox", label: "the map view", bbox: [-0.3, 52.55, -0.2, 52.6] });
    await u.click(screen.getByRole("button", { name: "Choose a place instead" }));
    expect(useApp.getState().search.area).toMatchObject({ kind: "circle", at: null });
  });
});

describe("Chips", () => {
  test("say the search in words and open the matching editor", async () => {
    const u = userEvent.setup();
    useApp.setState({
      search: {
        ...useApp.getState().search,
        targets: [newTarget({ id: "t1", label: "Leeds station", at: [-1.55, 53.79], modes: { cycle: 30 } })],
        filters: { deprivation: { overall: 6, crime: 8, environment: 4 }, walkability: 70 },
        area: { kind: "circle", label: "Leeds", at: [-1.55, 53.8], miles: 1 },
      },
    });
    render(<Chips manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: "30 min cycle to Leeds station" }));
    expect(useApp.getState().sheet).toEqual({ kind: "target", id: "t1" });
    expect(screen.getByRole("button", { name: "Within 1 mile of Leeds" })).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Very walkable, Deprivation: better half +2" }));
    expect(useApp.getState().sheet).toEqual({ kind: "neighbourhood" });
    expect(screen.queryByRole("button", { name: /Area$/ })).not.toBeInTheDocument(); // one is already set
    await u.click(screen.getByRole("button", { name: /Place$/ }));
    expect(useApp.getState().search.targets).toHaveLength(2);
    expect(useApp.getState().sheet).toMatchObject({ kind: "target" });
  });
});

describe("AreasView", () => {
  test("a place with no way to travel yet asks for one, instead of waiting for ever", async () => {
    const u = userEvent.setup();
    const t = newTarget({ label: "WC1X 8TP", at: [-0.115, 51.528], modes: {} });
    useApp.setState({ search: { ...useApp.getState().search, targets: [t], area: null }, result: null, resultFor: null, status: "idle", fallbackOk: {}, view: "areas" });
    render(<AreasView manifest={manifest} />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("How would you get to WC1X 8TP?");
    expect(screen.queryByText("Working it out…")).not.toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Choose how you’d travel" }));
    expect(useApp.getState().sheet).toEqual({ kind: "target", id: t.id });
  });

  test("names each area with its journey, walkability and size; selecting and Homes work", async () => {
    const u = userEvent.setup();
    useApp.setState({ result: result(), status: "done", view: "areas", areaNames: { 0: "Woodston & Fletton" }, areaWalk: [84] });
    render(<AreasView manifest={manifest} />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("1 area matches");
    expect(screen.getByText(/Bus isn't available yet/)).toBeInTheDocument();
    const card = screen.getByRole("button", { name: /Woodston & Fletton/, pressed: false });
    expect(card).toHaveTextContent("from 12 min by bike");
    expect(card).toHaveTextContent("walkability 84 · 1.2 sq miles");
    await u.click(card);
    expect(useApp.getState().selectedArea).toEqual({ index: 0, from: "list" });
    await u.click(screen.getByRole("button", { name: "Homes in Woodston & Fletton" }));
    expect(useApp.getState().sheet).toEqual({ kind: "homes", index: 0 });
  });

  test("a huge area's card says which towns it takes in", () => {
    useApp.setState({ result: result(), status: "done", view: "areas", areaNames: { 0: "Around Belfast" }, areaTowns: { 0: ["Lisburn", "Bangor", "Newtownards"] }, areaWalk: [14] });
    render(<AreasView manifest={manifest} />);
    expect(screen.getByRole("button", { name: /Around Belfast/, pressed: false })).toHaveTextContent("Includes Lisburn, Bangor and Newtownards");
  });

  test("small pockets are folded away and not counted", () => {
    const polys = { type: "MultiPolygon" as const, coordinates: [[ring(-0.26)], [ring(-0.2)], [ring(-0.1)]] };
    const areas = [area(0, 5), area(1, 1), area(2, 0.05)];
    expect(splitAreas(areas).main.map((a) => a.index)).toEqual([0, 1]);
    useApp.setState({ result: result({ result: polys, parts: 3, areas }), status: "done", areaNames: { 0: "A", 1: "B", 2: "C" } });
    render(<AreasView manifest={manifest} />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("2 areas match");
    expect(screen.getByText("Plus 1 small pocket")).toBeInTheDocument();
  });

  test("an empty result says why and loosens a choice in one tap", async () => {
    const u = userEvent.setup();
    useApp.getState().setFilter("crime", 10);
    useApp.getState().setWalkability(50);
    useApp.setState({ result: result({ result: { type: "MultiPolygon", coordinates: [] }, parts: 0, areaKm2: 0, areas: [], emptyBecause: "No area near Station meets Crime ≥ 10 or walkability ≥ 50.", emptyFilters: { where: "near Station", filters: [{ id: "crime", level: 10 }, { id: "walkability", level: 50 }] } }), status: "done" });
    render(<AreasView manifest={manifest} />);
    expect(screen.getByRole("heading", { level: 2 })).toHaveTextContent("Nowhere matches yet");
    // in the words the choices are made in, not thresholds
    expect(screen.getByText("Nothing near Station fits “Crime: best 10%” or “Somewhat walkable”.")).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Loosen to “Crime: best 30%”" }));
    expect(useApp.getState().search.filters.deprivation.crime).toBe(8);
    await u.click(screen.getByRole("button", { name: "Drop “Somewhat walkable”" }));
    expect(useApp.getState().search.filters.walkability).toBe(0);
    expect(screen.queryByRole("button", { name: /^Homes/ })).not.toBeInTheDocument();
  });

  test("Start again sits under the answer, whether or not anything matched, and goes back to the first question", async () => {
    const u = userEvent.setup();
    useApp.getState().updateTarget("t1", { at: [-0.25, 52.57], label: "Station" });
    useApp.setState({ result: result({ result: { type: "MultiPolygon", coordinates: [] }, parts: 0, areaKm2: 0, areas: [], emptyBecause: "Nothing." }), status: "done", view: "areas", wizard: { active: false, step: 1, kind: "one" } });
    const { unmount } = render(<AreasView manifest={manifest} />);
    expect(screen.getByRole("button", { name: "Start again" })).toBeInTheDocument();
    unmount();
    useApp.setState({ result: result(), areaNames: { 0: "Woodston" } });
    render(<AreasView manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: "Start again" }));
    expect(useApp.getState()).toMatchObject({ view: "search", wizard: { active: true, step: 1 }, result: null });
    expect(useApp.getState().search.targets[0].at).toBeNull();
    expect(useApp.getState().notice?.undo).toBeTypeOf("function");
  });

  test("a failed search is an alert with a way back; no search yet invites one", async () => {
    const u = userEvent.setup();
    useApp.setState({ status: "error", error: "No walkable roads within 2 km of this point." });
    const { unmount } = render(<AreasView manifest={manifest} />);
    expect(screen.getByRole("alert")).toHaveTextContent("No walkable roads");
    unmount();
    useApp.setState({ status: "idle", error: null, view: "areas" });
    render(<AreasView manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: "Start a search" }));
    expect(useApp.getState().view).toBe("search");
  });
});

describe("HomesSheet", () => {
  test("preferences flow into the portal links for that area", async () => {
    const u = userEvent.setup();
    useApp.setState({ result: result(), areaNames: { 0: "Near Yaxley" } });
    render(<HomesSheet index={0} onClose={() => undefined} />);
    expect(screen.getByRole("heading", { name: "Homes near Yaxley" })).toBeInTheDocument();
    const zoopla = () => screen.getByRole("link", { name: "Zoopla" });
    expect(zoopla()).toHaveAttribute("href", expect.stringMatching(/to-rent.*polyenc=/));
    await u.click(screen.getByRole("radio", { name: "Buy" }));
    await u.type(screen.getByRole("textbox", { name: "Maximum price" }), "300000");
    expect(zoopla()).toHaveAttribute("href", expect.stringMatching(/for-sale.*price_max=300000/));
    expect(screen.getByRole("link", { name: "Rightmove" })).toHaveAttribute("target", "_blank");
    expect(screen.queryByText(/patches cut out/)).not.toBeInTheDocument();
  });

  test("warns when the area has holes Rightmove can't honour", () => {
    const holed = { type: "MultiPolygon" as const, coordinates: [[ring(-0.26), [[-0.255, 52.572], [-0.25, 52.572], [-0.25, 52.576], [-0.255, 52.572]]]] };
    useApp.setState({ result: result({ result: holed }), areaNames: { 0: "Woodston" } });
    render(<HomesSheet index={0} onClose={() => undefined} />);
    expect(screen.getByText(/patches cut out/)).toBeInTheDocument();
  });

  test("the Netherlands: Funda takes the area's shape, and the hints name only the sites offered", () => {
    const holed = { type: "MultiPolygon" as const, coordinates: [[ring(4.9), [[4.905, 52.572], [4.91, 52.572], [4.91, 52.576], [4.905, 52.572]]]] };
    useApp.setState({ manifest: { ...manifest, name: "Netherlands", units: "metric", portals: ["funda"] }, result: result({ result: holed }), areaNames: { 0: "Utrecht" } });
    render(<HomesSheet index={0} onClose={() => undefined} />);
    expect(screen.getByRole("link", { name: "Funda" })).toHaveAttribute("href", expect.stringMatching(/^https:\/\/www\.funda\.nl\/zoeken\/kaart\/huur\?custom_area=/));
    expect(screen.queryByText(/Zoopla|Rightmove|OnTheMarket/)).not.toBeInTheDocument();
    expect(screen.getByText(/patches cut out of it\. Funda can’t, so its results may include them/)).toBeInTheDocument();
  });

  test("a region with no source of homes yet says sorry, where to send one, and offers its rough links honestly", () => {
    useApp.setState({
      manifest: { ...manifest, name: "Germany", portals: [], homeLinks: [{ name: "Example Homes", url: "https://homes.example/search?lat={lat}&lon={lon}&r={km:1,5,10}", shape: "circle" }] },
      result: result(),
      areaNames: { 0: "Mitte" },
    });
    render(<HomesSheet index={0} onClose={() => undefined} />);
    expect(screen.getByRole("heading", { name: /no homes to show here yet/ })).toBeInTheDocument();
    expect(screen.getByText(/in Germany that this site could fetch/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Suggest a source" })).toBeInTheDocument();
    // a circle around the area's middle, rounded up to a radius the site offers
    expect(screen.getByRole("link", { name: "Example Homes" })).toHaveAttribute("href", expect.stringMatching(/^https:\/\/homes\.example\/search\?lat=52\.575&lon=-0\.25&r=1$/));
    expect(screen.getByText(/rather defeats the point of this site/)).toBeInTheDocument();
    // nothing to filter, and no property sites to hand the shape to
    expect(screen.queryByRole("radio", { name: "Buy" })).not.toBeInTheDocument();
  });

  test("with neither a source nor rough links: the apology and the address alone", () => {
    useApp.setState({ manifest: { ...manifest, name: "Germany", portals: [] }, result: result(), areaNames: { 0: "Mitte" } });
    render(<HomesSheet index={0} onClose={() => undefined} />);
    expect(screen.getByRole("button", { name: "Suggest a source" })).toBeInTheDocument();
    expect(screen.queryByText(/defeats the point/)).not.toBeInTheDocument();
  });
});

describe("HomesFallback when the listings service fails", () => {
  test("says the sources aren't answering, not that the region has none", async () => {
    const { HomesFallback } = await import("./HomesFallback");
    useApp.setState({ manifest: { ...manifest, name: "Texas" }, result: result() });
    render(<HomesFallback reason="failed" index={0} />);
    expect(screen.getByRole("heading", { name: /can’t fetch homes right now/ })).toBeInTheDocument();
    expect(screen.getByText(/Everything else on this site still works/)).toBeInTheDocument();
    // "Report a problem" opens the form, which comes back here when closed
    useApp.setState({ sheet: { kind: "homes", index: 0 } });
    screen.getByRole("button", { name: "Report a problem" }).click();
    expect(useApp.getState().sheet).toEqual({ kind: "feedback", page: "homes", doing: "Homes: the listings sites aren’t answering", back: { kind: "homes", index: 0 } });
  });
});

describe("WhySheet", () => {
  test("opening it turns every layer on; each way of travelling gets its own named, coloured row", async () => {
    const u = userEvent.setup();
    const st = useApp.getState();
    useApp.setState({
      result: result({ excluded: square, targets: [{ ...result().targets[0], modes: { walk: square, cycle: square } }] }),
      search: { ...st.search, targets: [newTarget({ id: "t1", label: "Station", at: [-0.25, 52.575], modes: { walk: 15, cycle: 20 } })] },
      why: { excluded: false, extent: false, hiddenReach: ["0:walk"] },
    });
    useApp.getState().openSheet({ kind: "why" });
    expect(useApp.getState().why).toEqual(allWhyLayers()); // a fresh look every time it opens
    render(<WhySheet manifest={manifest} onClose={() => undefined} />);
    expect(screen.getByText(/one of your ways of getting to Station fits your time, and not ruled out/)).toBeInTheDocument();
    const walk = screen.getByRole("checkbox", { name: "Walk · 15 min" });
    const cycle = screen.getByRole("checkbox", { name: "Cycle · 20 min" });
    const ruledOut = screen.getByRole("checkbox", { name: /Ruled out/ });
    for (const box of [walk, cycle, ruledOut]) expect(box).toBeChecked();
    await u.click(walk);
    expect(useApp.getState().why.hiddenReach).toEqual(["0:walk"]);
    await u.click(walk);
    expect(useApp.getState().why.hiddenReach).toEqual([]);
    await u.click(ruledOut);
    expect(useApp.getState().why.excluded).toBe(false);
    expect(screen.queryByRole("checkbox", { name: /Within|In the map area/ })).not.toBeInTheDocument(); // no extent in this search
    await u.selectOptions(screen.getByRole("combobox", { name: "Colour the whole map by" }), "crime");
    expect(useApp.getState().choropleth).toBe("crime");
    expect(screen.getByText("Worst")).toBeInTheDocument();
  });

  test("the area searched is named as it was chosen", () => {
    const st = useApp.getState();
    useApp.setState({
      result: result({ extent: square }),
      search: { ...st.search, area: { kind: "circle", at: [-0.25, 52.575], miles: 3, label: "Peterborough" } },
      why: allWhyLayers(),
    });
    render(<WhySheet manifest={manifest} onClose={() => undefined} />);
    expect(screen.getByRole("checkbox", { name: /Within 3 miles of Peterborough/ })).toBeChecked();
    expect(screen.getByText(/inside the area you chose/)).toBeInTheDocument();
  });
});

/** A US region: its own index and wording, American spelling, ZIP codes, no property portals. */
const usManifest = {
  ...manifest,
  id: "us-sc",
  name: "South Carolina",
  bbox: [-83.9, 31.6, -78.0, 35.7],
  locale: "en-US",
  portals: [],
  zones: {
    decileNote: "Ranked among South Carolina census block groups.",
    coverageNote: "Economic hardship is only measured inside South Carolina. Places over the state line are left out when you use it.",
    nations: { sc: { name: "South Carolina", zones: 3371 } },
    indicators: [
      {
        id: "overall",
        label: "Economic hardship",
        featured: true,
        nations: { sc: "homearea.info index" },
        words: {
          chip: "Hardship",
          help: "Ten Census survey measures of an area's economic circumstances.",
          levels: [
            { value: 0, label: "Any", short: "Any" },
            { value: 4, label: "Avoid the highest 30%", short: "Not top 30%" },
            { value: 6, label: "Lower half", short: "Lower half" },
            { value: 8, label: "Lowest 30%", short: "Lowest 30%" },
            { value: 10, label: "Lowest 10%", short: "Lowest 10%" },
          ],
          ends: ["Anywhere", "Only the lowest-hardship areas"],
          scale: ["Most hardship", "Least hardship"],
        },
      },
    ],
  },
  geocode: { postcodes: "", names: "", postcode: "us-zip" },
  attribution: [{ text: "© OpenStreetMap contributors" }, { text: "U.S. Census Bureau, 2020–2024 American Community Survey 5-Year Estimates." }],
} as unknown as RegionManifest;

describe("a region with its own words (South Carolina)", () => {
  beforeEach(() => useApp.setState({ manifest: usManifest }));

  test("the questions use the region's spelling, its ways of travelling and its place search", async () => {
    const u = userEvent.setup();
    render(<StepFlow manifest={usManifest} />);
    expect(screen.getByRole("button", { name: /Yes, one place/ })).toHaveTextContent("Work, a school, a hospital");
    expect(screen.getByRole("button", { name: /See an example first/ })).toHaveTextContent("Within a 20 minute bike ride of the College of Charleston, very walkable");
    await u.click(screen.getByRole("button", { name: /Yes, one place/ }));
    expect(screen.getByRole("combobox", { name: "Where do you need to get to?" })).toHaveAttribute("placeholder", "Address, place or ZIP code");
    expect(screen.getAllByRole("checkbox").map((c) => (c as HTMLInputElement).labels?.[0]?.textContent?.trim())).toEqual(["Walk", "Bike", "Drive"]);
    expect(screen.getByText(/Times are for arriving by 9 am on a weekday\./)).toBeInTheDocument();
    expect(screen.getByText(/Bus and train journeys aren’t available here yet\./)).toBeInTheDocument();
    await u.click(screen.getByRole("checkbox", { name: "Bike" }));
    expect(screen.getByRole("combobox", { name: "Bike: longest journey" })).toBeInTheDocument();
    act(() => useApp.getState().updateTarget("t1", { at: [-79.94, 32.78], label: "College of Charleston" }));
    await u.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByRole("heading", { name: "What should the neighborhood be like?" })).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/neighbourhood|cycle|postcode|deprivation/i);
  });

  test("the hardship measure has its own levels, help and a note about the state line while in use", async () => {
    const u = userEvent.setup();
    render(<NeighbourhoodEditor manifest={usManifest} />);
    const hardship = screen.getByRole("group", { name: "Economic hardship" });
    expect(within(hardship).getAllByRole("radio").map((r) => r.getAttribute("aria-label"))).toEqual(["Any", "Avoid the highest 30%", "Lower half", "Lowest 30%", "Lowest 10%"]);
    expect(within(hardship).getByText("Ten Census survey measures of an area's economic circumstances.")).toBeInTheDocument();
    expect(within(hardship).getByText("Only the lowest-hardship areas")).toBeInTheDocument();
    expect(screen.queryByText(/only measured inside South Carolina/)).not.toBeInTheDocument();
    await u.click(within(hardship).getByRole("radio", { name: "Lower half" }));
    expect(within(hardship).getByText(/only measured inside South Carolina\. Places over the state line are left out/)).toBeInTheDocument();
    expect(screen.queryByText("More detail")).not.toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/best|worst|deprivation|nation/i);
    expect(screen.getByRole("region", { name: "Neighborhood" })).toBeInTheDocument();
  });

  test("an off-scale value from a link is worded the region's way", () => {
    useApp.getState().setFilter("overall", 7);
    render(<NeighbourhoodEditor manifest={usManifest} />);
    expect(screen.getByRole("radio", { name: "Lowest 40%" })).toBeChecked();
  });

  test("chips and the summary say bike ride, hardship and neighborhood", () => {
    useApp.setState({ search: { ...useApp.getState().search, targets: [newTarget({ id: "t1", label: "College of Charleston", at: [-79.94, 32.78], modes: { cycle: 20 } })] } });
    const { unmount } = render(<Chips manifest={usManifest} />);
    expect(screen.getByRole("button", { name: "20 min bike ride to College of Charleston" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Any neighborhood" })).toBeInTheDocument();
    unmount();
    act(() => useApp.getState().setFilters({ walkability: 70, deprivation: { overall: 6 } }));
    render(<SearchSummary manifest={usManifest} />);
    expect(screen.getByRole("button", { name: /Neighborhood\s*Very walkable, Hardship: lower half/ })).toBeInTheDocument();
  });

  test("with no property sites to hand an area to, area cards still have Homes: every journey ends there", () => {
    // (it opens the apology and where to send a source: HomesFallback; Andrew, 2026-12-06)
    useApp.setState({ result: result(), status: "done", view: "areas", areaNames: { 0: "Harleston Village" }, areaWalk: [84] });
    render(<AreasView manifest={usManifest} />);
    expect(screen.getByRole("button", { name: /^Harleston Village/ })).toHaveTextContent("from 12 min by bike");
    expect(screen.getByRole("button", { name: /^Homes/ })).toBeInTheDocument();
  });

  test("the map key names the ends of the hardship scale, in American spelling", async () => {
    const u = userEvent.setup();
    useApp.setState({ result: result({ excluded: square }) });
    render(<WhySheet manifest={usManifest} onClose={() => undefined} />);
    expect(screen.getByText(/The colored areas are where you could live/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Ruled out by your neighborhood choices/ })).toBeInTheDocument();
    await u.selectOptions(screen.getByRole("combobox", { name: "Color the whole map by" }), "overall");
    expect(screen.getByText("Most hardship")).toBeInTheDocument();
    expect(screen.getByText("Least hardship")).toBeInTheDocument();
    expect(screen.queryByText("Worst")).not.toBeInTheDocument();
  });

  test("How this works describes this region's data, not Great Britain's", () => {
    render(<InfoSheet manifest={usManifest} onClose={() => undefined} />);
    expect(screen.getByText(/arrive by 9 am on a weekday/)).toBeInTheDocument();
    expect(screen.getByText(/neighborhoods that don’t meet your walkability and hardship choices are taken out/)).toBeInTheDocument();
    expect(screen.getByText(/Economic hardship: Ten Census survey measures/)).toBeInTheDocument();
    expect(screen.getByText(/U\.S\. Census Bureau/)).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/deprivation|neighbourhood|England/i);
  });

  test("How this works repeats a measure's caution after its description", () => {
    const caution = "This score counts disability among its measures. Use it to understand an area, not to rule people out.";
    const ind = usManifest.zones.indicators[0];
    const m = { ...usManifest, zones: { ...usManifest.zones, indicators: [{ ...ind, words: { ...ind.words!, caution } }] } } as RegionManifest;
    render(<InfoSheet manifest={m} onClose={() => undefined} />);
    expect(screen.getByText(/Economic hardship: Ten Census survey measures/)).toHaveTextContent(/not to rule people out\.$/);
  });

  test("the place search says ZIP code, and names the region, when nothing is found", async () => {
    const u = userEvent.setup();
    useApp.setState({ geocoder: { search: async () => [] } as never, regions: null });
    render(<PlaceSearch label="Where?" value="" placed={false} onPick={() => undefined} role="target" />);
    await u.type(screen.getByRole("combobox", { name: "Where?" }), "zzzz");
    expect(await within(screen.getByRole("listbox")).findByText(/^Nothing in .+ matches that\. Try a ZIP code, a street or a nearby town/)).toBeInTheDocument();
  });
});

describe("How this works (Great Britain)", () => {
  test("the wording is unchanged for a manifest without the new fields", () => {
    render(<InfoSheet manifest={manifest} onClose={() => undefined} />);
    expect(
      screen.getByText(
        "For each place you need to get to, we work out where you could set off from and still arrive by 09:00 on a weekday, for each way of travelling you choose, using OpenStreetMap roads and paths. You can also look around a town without any journey. Then neighbourhoods that don’t meet your walkability and deprivation choices are taken out.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Overall deprivation:/)).not.toBeInTheDocument();
  });
});

describe("Where are you looking?", () => {
  const regions = [
    { id: "gb", name: "Great Britain", version: "v", path: "gb/v", bbox: [-8.7, 49.8, 1.8, 60.9] as [number, number, number, number] },
    { id: "us-sc", name: "South Carolina", version: "v", path: "us-sc/v", bbox: [-83.9, 31.6, -78, 35.7] as [number, number, number, number] },
  ];
  const zone = (timeZone: string) => vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone } as Intl.ResolvedDateTimeFormatOptions);
  afterEach(() => vi.restoreAllMocks());

  const tx = { id: "us-tx", name: "Texas", version: "v", path: "us-tx/v", bbox: [-106.7, 25.8, -93.5, 36.5] as [number, number, number, number] };
  afterEach(() => useApp.setState({ regionLevel: null, regionHover: null }));

  test("the first of four questions: countries first, then a country's states, and tapping one moves on", async () => {
    const u = userEvent.setup();
    zone("Europe/London");
    const chooseRegion = vi.fn(async () => undefined);
    useApp.setState({ manifest: null, regionId: null, regions: [...regions, tx], regionAsk: { from: "first", view: "search" }, regionLevel: null, wizard: { active: true, step: 1, kind: null, region: true }, chooseRegion });
    render(<StepFlow manifest={null} />);
    expect(screen.getByRole("heading", { name: "Where are you looking?" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "Step 1 of 4" })).toBeInTheDocument();
    // the country rows (the likeliest region's example sits below them)
    const rows = screen.getAllByRole("button").filter((b) => b.classList.contains("option"));
    expect(rows.map((r) => r.textContent)).toEqual(["Great BritainEngland, Scotland and Wales", "United StatesMaps of 2 states"]);
    expect(rows.every((r) => !r.hasAttribute("aria-pressed") && !r.hasAttribute("aria-current"))).toBe(true); // rows have no chosen state
    expect(screen.queryByRole("button", { name: /Yes, one place/ })).not.toBeInTheDocument(); // one question at a time
    expect(screen.queryByRole("button", { name: "Next" })).not.toBeInTheDocument();

    // the USA: its states, and the keyboard goes with it
    screen.getByRole("button", { name: /United States/ }).focus();
    await u.keyboard("{Enter}");
    expect(chooseRegion).not.toHaveBeenCalled();
    expect(useApp.getState().regionLevel).toBe("us");
    expect(screen.getByRole("heading", { name: "Where in the United States?" })).toBeInTheDocument();
    expect(screen.getAllByRole("button").filter((b) => !b.classList.contains("example")).map((r) => r.textContent)).toEqual(["All countries", "South Carolina", "Texas"]);
    expect(screen.getByRole("button", { name: "South Carolina" })).toHaveFocus();
    // and back, to the country it came from
    screen.getByRole("button", { name: "All countries" }).focus();
    await u.keyboard("{Enter}");
    expect(screen.getByRole("heading", { name: "Where are you looking?" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /United States/ })).toHaveFocus();
    // a pointer's press doesn't move the focus (a focused row would light its shape on the map)
    await u.click(screen.getByRole("button", { name: /United States/ }));
    expect(screen.getByRole("button", { name: "South Carolina" })).not.toHaveFocus();
    // the focus isn't lost with the pressed row: it's on the new heading
    expect(screen.getByRole("heading", { name: "Where in the United States?" })).toHaveFocus();
    await u.click(screen.getByRole("button", { name: "Texas" }));
    expect(chooseRegion).toHaveBeenCalledWith("us-tx");
  });

  test("Escape on a country's states goes back to the countries, on a first visit", async () => {
    zone("Europe/London");
    useApp.setState({ manifest: null, regionId: null, regions, regionAsk: { from: "first", view: "search" }, regionLevel: "us" });
    render(<RegionStep />);
    expect(screen.getByRole("heading", { name: "Where in the United States?" })).toBeInTheDocument();
    act(() => void fireEvent.keyDown(document, { key: "Escape" }));
    expect(screen.getByRole("heading", { name: "Where are you looking?" })).toBeInTheDocument();
  });

  test("asked again to change region: the current one is marked, and Keep changes nothing", async () => {
    const u = userEvent.setup();
    zone("Europe/London");
    const chooseRegion = vi.fn(async () => undefined);
    useApp.setState({ manifest, regionId: "us-sc", regions, regionAsk: { from: "change", view: "areas" }, regionLevel: "us", chooseRegion });
    render(<RegionStep />);
    expect(screen.getByRole("button", { name: /^South Carolina/ })).toHaveAccessibleDescription("Now");
    // at the countries, its country carries the mark
    await u.click(screen.getByRole("button", { name: "All countries" }));
    expect(screen.getByRole("button", { name: /^United States/ })).toHaveAccessibleDescription("Now");
    await u.click(screen.getByRole("button", { name: "Keep South Carolina" }));
    expect(chooseRegion).toHaveBeenCalledWith("us-sc");
  });

  test("many states: a box finds one by the start of its name or its two letters, and Enter takes the first", async () => {
    const u = userEvent.setup();
    zone("America/Chicago");
    const names = ["Alabama", "Arizona", "Colorado", "Florida", "Illinois", "New Jersey", "New Mexico", "North Carolina", "Ohio", "West Virginia"];
    const codes = ["al", "az", "co", "fl", "il", "nj", "nm", "nc", "oh", "wv"];
    const states = names.map((name, i) => ({ id: `us-${codes[i]}`, name, version: "v", path: `us-${codes[i]}/v`, bbox: [-100, 30, -90, 40] as [number, number, number, number] }));
    const chooseRegion = vi.fn(async () => undefined);
    useApp.setState({ manifest: null, regionId: null, regions: [regions[0], ...states], regionAsk: { from: "first", view: "search" }, regionLevel: "us", chooseRegion });
    render(<RegionStep />);
    const rows = () => screen.getAllByRole("button").map((r) => r.textContent).slice(1); // after "All countries"
    expect(rows()).toEqual(names); // by name, whatever the time zone guessed
    const box = screen.getByRole("textbox", { name: "Find a state" });
    await u.type(box, "new");
    expect(rows()).toEqual(["New Jersey", "New Mexico"]);
    await u.clear(box);
    await u.type(box, "car");
    expect(rows()).toEqual(["North Carolina"]); // any word of the name
    await u.clear(box);
    await u.type(box, "wv");
    expect(rows()).toEqual(["West Virginia"]);
    await u.clear(box);
    await u.type(box, "zz");
    expect(rows()).toEqual([]);
    expect(screen.getByRole("status")).toHaveTextContent("No map of a state called “zz” yet.");
    // Escape clears what was typed, and only then means "back to the countries"
    await u.keyboard("{Escape}");
    expect(box).toHaveValue("");
    expect(screen.getByRole("heading", { name: "Where in the United States?" })).toBeInTheDocument();
    await u.type(box, "flo{Enter}");
    expect(chooseRegion).toHaveBeenCalledWith("us-fl");
  });

  test("a few states: no box", () => {
    zone("Europe/London");
    useApp.setState({ manifest: null, regionId: null, regions: [...regions, tx], regionAsk: { from: "first", view: "search" }, regionLevel: "us" });
    render(<RegionStep />);
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });

  test("changing from a state opens at its country's states", () => {
    useApp.setState({ manifest, regionId: "us-sc", regions, regionAsk: null, regionLevel: null, view: "search" });
    useApp.getState().askRegion();
    expect(useApp.getState().regionLevel).toBe("us");
  });

  test("in the Americas the USA comes first", () => {
    zone("America/New_York");
    useApp.setState({ manifest: null, regionId: null, regions, regionAsk: { from: "first", view: "search" } });
    render(<RegionStep />);
    expect(screen.getAllByRole("button").map((r) => r.textContent)).toEqual(["United StatesMaps of 1 state", "Great BritainEngland, Scotland and Wales"]);
  });

  test("pointing at a country lights its row, whether at the row, the country's shape or one of its states", () => {
    zone("Europe/London");
    useApp.setState({ manifest: null, regionId: null, regions: [...regions, tx], regionAsk: { from: "first", view: "search" }, regionHover: null });
    render(<RegionStep />);
    const us = screen.getByRole("button", { name: /United States/ });
    fireEvent.mouseEnter(us);
    expect(useApp.getState().regionHover).toBe("country:us");
    expect(us).toHaveAttribute("data-hover", "1");
    act(() => useApp.setState({ regionHover: "us-tx" }));
    expect(us).toHaveAttribute("data-hover", "1");
    act(() => useApp.setState({ regionHover: "gb" }));
    expect(us).not.toHaveAttribute("data-hover");
  });

  test("a row pointed at lights up its shape on the overview, and is forgotten when the question closes", () => {
    zone("Europe/London");
    useApp.setState({ manifest: null, regionId: null, regions, regionAsk: { from: "first", view: "search" }, regionLevel: "us", regionHover: null });
    const { unmount } = render(<RegionStep />);
    const row = screen.getByRole("button", { name: /South Carolina/ });
    fireEvent.mouseEnter(row);
    expect(useApp.getState().regionHover).toBe("us-sc");
    expect(row).toHaveAttribute("data-hover", "1");
    fireEvent.mouseLeave(row);
    expect(useApp.getState().regionHover).toBeNull();
    fireEvent.focus(row);
    expect(useApp.getState().regionHover).toBe("us-sc");
    unmount(); // pressing it closes the question with the row still focused
    expect(useApp.getState().regionHover).toBeNull();
  });

  test("changing region: Escape keeps the one you have, as Keep does", () => {
    const chooseRegion = vi.fn(async () => {});
    useApp.setState({ manifest, regionId: "us-sc", regions, regionAsk: { from: "change", view: "areas" }, chooseRegion });
    render(<RegionStep />);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(chooseRegion).toHaveBeenCalledWith("us-sc");
  });

  test("on a first visit Escape does nothing: there is no region to keep", () => {
    const chooseRegion = vi.fn(async () => {});
    useApp.setState({ manifest: null, regionId: null, regions, regionAsk: { from: "first", view: "search" }, chooseRegion });
    render(<RegionStep />);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(chooseRegion).not.toHaveBeenCalled();
  });

  test("once answered, the three questions are steps 2 to 4", () => {
    useApp.setState({ regions, wizard: { active: true, step: 1, kind: null, region: true } });
    render(<StepFlow manifest={manifest} />);
    expect(screen.getByRole("img", { name: "Step 2 of 4" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Yes, one place/ })).toBeInTheDocument();
  });

  test("changing with a search in hand says what it costs", () => {
    zone("Europe/London");
    useApp.setState({
      regions,
      regionAsk: { from: "change", view: "areas" },
      search: { ...useApp.getState().search, targets: [newTarget({ id: "t1", label: "Leeds station", at: [-1.5, 53.8], modes: { walk: 10 } })] },
    });
    render(<RegionStep />);
    expect(screen.getByText("You’re looking in Great Britain now. Choosing somewhere else clears your search.")).toBeInTheDocument();
  });

  test("How this works says which region is showing, with a way to change it when there is another", async () => {
    const u = userEvent.setup();
    const { unmount } = render(<InfoSheet manifest={usManifest} onClose={() => undefined} />);
    expect(screen.queryByRole("button", { name: "Change" })).not.toBeInTheDocument(); // one region: nothing to change to
    unmount();
    useApp.setState({ regions, manifest: usManifest, regionId: "us-sc", view: "areas", sheet: { kind: "info" } });
    render(<InfoSheet manifest={usManifest} onClose={() => undefined} />);
    expect(screen.getByText("South Carolina").closest("p")).toHaveTextContent("Showing: South Carolina");
    await u.click(screen.getByRole("button", { name: "Change" }));
    expect(useApp.getState()).toMatchObject({ regionAsk: { from: "change", view: "areas" }, view: "search", sheet: null });
  });

  test("an example shows only where the region's data reaches it", () => {
    expect(exampleFor({ id: "gb", bbox: [-8.7, 49.8, 1.8, 60.9] })?.caption).toMatch(/Leeds station/);
    expect(exampleFor({ id: "gb", bbox: [-0.275, 52.56, -0.225, 52.59] })).toBeUndefined(); // the cut-down test region
    expect(exampleFor({ id: "nowhere", bbox: [0, 0, 1, 1] })).toBeUndefined();
    const sc = exampleFor({ id: "us-sc", bbox: [-83.9, 31.6, -78.0, 35.7] })!;
    expect(sc.caption).toBe("Within a 20 minute bike ride of the College of Charleston, very walkable");
    expect(targetChip(sc.search.targets[0], usManifest)).toBe("20 min bike ride to College of Charleston");
    expect(sc.search.filters).toEqual({ deprivation: {}, walkability: 70 });
    expect(exampleFor({ id: "us-sc", bbox: [-0.275, 52.56, -0.225, 52.59] })).toBeUndefined();
    const nc = exampleFor({ id: "us-nc", bbox: [-84.9, 33.4, -75.2, 37.05] })!;
    expect(nc.caption).toBe("Within a 20 minute bike ride of NC State University, very walkable");
    expect(targetChip(nc.search.targets[0], usManifest)).toBe("20 min bike ride to NC State University");
    expect(nc.search.filters).toEqual({ deprivation: {}, walkability: 70 });
    expect(nc.image).not.toBe(sc.image);
    expect(exampleFor({ id: "us-nc", bbox: [-83.9, 31.6, -78.0, 35.7] })).toBeUndefined(); // Raleigh is not on South Carolina's map
    const tx = exampleFor({ id: "us-tx", bbox: [-107.23, 25.24, -92.87, 37.06] })!;
    expect(tx.caption).toBe("Within a 20 minute bike ride of the University of Texas at Austin, very walkable");
    expect(targetChip(tx.search.targets[0], usManifest)).toBe("20 min bike ride to University of Texas at Austin");
    expect(new Set([sc.image, nc.image, tx.image]).size).toBe(3);
  });
});

describe("Saved and tabs", () => {
  test("saves with an inline name, reopens, and deleting can be undone", async () => {
    const u = userEvent.setup();
    localStorage.clear();
    useApp.getState().updateTarget("t1", { at: [-0.25, 52.57], label: "Station" });
    render(<SavedView />);
    const name = screen.getByRole("textbox", { name: "Save the current search as" });
    expect(name).toHaveValue("Station");
    await u.clear(name);
    await u.type(name, "Office walk");
    await u.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByRole("button", { name: /^Office walk/ })).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "Delete Office walk" }));
    expect(useApp.getState().saved).toHaveLength(0);
    act(() => useApp.getState().notice!.undo!());
    expect(useApp.getState().saved.map((s) => s.name)).toEqual(["Office walk"]);
  });

  test("the Saved list is the current region's only", () => {
    const search = useApp.getState().search;
    saveSearch("Leeds flat hunt", search, "gb");
    useApp.setState({ saved: saveSearch("Charleston", search, "us-sc") });
    const { unmount } = render(<SavedView />);
    expect(screen.getByRole("button", { name: /^Leeds flat hunt/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Charleston/ })).not.toBeInTheDocument();
    unmount();
    useApp.setState({ regionId: "us-sc" });
    render(<SavedView />);
    expect(screen.getByRole("button", { name: /^Charleston/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Leeds flat hunt/ })).not.toBeInTheDocument();
  });

  test("the tab bar switches views and counts the main areas", async () => {
    const u = userEvent.setup();
    useApp.setState({ result: result({ areas: [area(0, 5), area(1, 1), area(2, 0.05)], parts: 3 }) });
    render(<TabBar />);
    expect(screen.getByRole("button", { name: "Search" })).toHaveAttribute("aria-current", "page");
    await u.click(screen.getByRole("button", { name: /^Areas\s*2$/ }));
    expect(useApp.getState().view).toBe("areas");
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

  test("a placed target waits for a way to travel, unless it came from a link", () => {
    const placed = { ...useApp.getState().search, targets: [newTarget({ id: "a", at: [0, 52] })] };
    expect(readyToRun(placed)).toBe(false);
    expect(readyToRun(placed, { a: true })).toBe(true);
    expect(readyToRun({ ...placed, targets: [newTarget({ id: "a", at: [0, 52], modes: { walk: 10 } }), newTarget({ id: "b" })] })).toBe(true);
    expect(kindOf(placed)).toBe("one");
    expect(kindOf(useApp.getState().search)).toBe("none");
  });

  test("loading a search skips the questions and lands on Areas", async () => {
    await useApp.getState().load({ targets: [newTarget({ id: "x", label: "Pin", at: [-0.25, 52.57] })], combine: "all" });
    expect(useApp.getState()).toMatchObject({ view: "areas", wizard: { active: false, kind: "one" }, fallbackOk: { x: true } });
  });

  test("start again clears the search and can be undone", () => {
    useApp.getState().updateTarget("t1", { at: [-0.25, 52.57], label: "Station" });
    useApp.setState({ view: "areas", wizard: { active: false, step: 1, kind: "one" } });
    useApp.getState().clear();
    expect(useApp.getState()).toMatchObject({ view: "search", wizard: { active: true, step: 1 } });
    expect(useApp.getState().search.targets[0].at).toBeNull();
    act(() => useApp.getState().notice!.undo!());
    expect(useApp.getState().search.targets[0].label).toBe("Station");
    expect(useApp.getState().view).toBe("areas");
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
