import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import data from "../data/overview-map.json";
import { useApp } from "../state/store";
import { startLevel } from "../data/region";
import { frameBounds, frameFor, insetFor, lit, mainPath, MAX_ZOOM, OverviewMap, type OverviewData, pathBounds, project, shapeFor, toMap, type View, within, zoomView } from "./OverviewMap";

const map = data as unknown as OverviewData;
const box = (w: number, s: number, e: number, n: number) => [w, s, e, n] as [number, number, number, number];
const regions = [
  { id: "gb", name: "Great Britain", version: "v1", path: "gb/v1", bbox: box(-8.7, 49.8, 1.8, 60.9) },
  { id: "us-sc", name: "South Carolina", version: "v1", path: "us-sc/v1", bbox: box(-83.9, 31.6, -78, 35.7) },
  { id: "us-nc", name: "North Carolina", version: "v1", path: "us-nc/v1", bbox: box(-84.9, 33.4, -75.2, 37.05) },
];

describe("the overview map's data", () => {
  it("has every region's shape: Great Britain's own, and each US state's", () => {
    for (const id of ["gb", "us-sc", "us-nc", "us-tx", "us-ca", "us-ny"]) expect(shapeFor(map, id), id).toMatch(/^M-?\d/);
    expect(shapeFor(map, "nl")).toMatch(/^M/); // the Netherlands, a country that is one region
    expect(shapeFor(map, "jp")).toBeUndefined(); // not drawn yet: Japan has no map
    expect(map.states.TX[0]).toBe("Texas");
    // the land is every country but the USA (its states are drawn instead), with names to say "no map yet"
    const names = map.land.map(([n]) => n);
    expect(names).toEqual(expect.arrayContaining(["France", "Germany", "Mexico", "Canada", "Ireland"]));
    expect(names).not.toContain("United States of America");
  });

  it("has the USA whole, for the first level, and the view of its 48 contiguous states", () => {
    const [d, frame] = map.countries.us;
    expect(d).toMatch(/^M-?\d/);
    const [x0, y0, x1, y1] = frame;
    const [wx, ny] = project(-124.8, 49.4); // Cape Flattery-ish, the north-west corner
    const [ex, sy] = project(-66.9, 24.5); // Maine's east, the Keys' south
    expect(Math.abs(x0 - wx)).toBeLessThan(10);
    expect(Math.abs(y0 - ny)).toBeLessThan(10);
    expect(Math.abs(x1 - ex)).toBeLessThan(10);
    expect(Math.abs(y1 - sy)).toBeLessThan(10);
  });

  it("stays small: it is bundled", () => {
    // the whole inhabited world since 2026-12-08 (it was North America and Europe: 55 kB); about
    // 30 kB compressed, in its own chunk, loaded only when the question is shown on a desktop
    expect(JSON.stringify(data).length).toBeLessThan(120_000);
  });
});

describe("frameFor", () => {
  const shapes = ["gb", "us-sc", "us-nc"].map((id) => pathBounds(shapeFor(map, id)!));

  it("reads a shape's bounds: about where the region is", () => {
    const [x0, y0, x1, y1] = pathBounds(shapeFor(map, "us-sc")!);
    const [ax, ay] = project(-83.4, 35.2); // the north-west corner of South Carolina
    const [bx, by] = project(-78.5, 32.0);
    expect(Math.abs(x0 - ax)).toBeLessThan(5);
    expect(Math.abs(y0 - ay)).toBeLessThan(5);
    expect(Math.abs(x1 - bx)).toBeLessThan(5);
    expect(Math.abs(y1 - by)).toBeLessThan(5);
    expect(pathBounds("M10 20l5 -5l-10 0z")).toEqual([5, 15, 15, 20]);
  });

  it("holds every region, with room round it, at the pane's shape", () => {
    for (const aspect of [0.8, 1.4, 2.2]) {
      const [x, y, w, h] = frameFor(map, shapes, aspect);
      expect(w / h).toBeCloseTo(aspect, 5);
      for (const [ax, ay, bx, by] of shapes) {
        expect(ax).toBeGreaterThan(x);
        expect(bx).toBeLessThan(x + w);
        expect(ay).toBeGreaterThan(y);
        expect(by).toBeLessThan(y + h);
      }
    }
  });

  it("keeps to the land the file has where it can", () => {
    const [x, y, w, h] = frameFor(map, [shapes[1]], 1.4); // one small state: a close view
    const [bx0, by0, bx1, by1] = map.bounds;
    expect(x).toBeGreaterThanOrEqual(bx0);
    expect(y).toBeGreaterThanOrEqual(by0);
    expect(x + w).toBeLessThanOrEqual(bx1);
    expect(y + h).toBeLessThanOrEqual(by1);
  });
});

describe("Alaska across the antimeridian", () => {
  it("frames Alaska by its own land, not by the Aleutians drawn beside Russia", () => {
    const ak = map.states.AK[1];
    // the whole path spans the map (its westernmost islands are at the far east)
    expect(pathBounds(ak)[2]).toBeGreaterThan(1000);
    const [x0, , x1] = frameBounds(ak, map.units);
    expect(x1).toBeLessThan(project(-129, 60)[0]);
    expect(x0).toBeGreaterThanOrEqual(map.bounds[0]);
    expect(mainPath(ak, map.units).length).toBeLessThan(ak.length);
    // a shape of one ring, or all on one side, is left as it is
    expect(mainPath(map.states.TX[1], map.units)).toBe(map.states.TX[1]);
  });

  it("draws Alaska and Hawaii in the sea west of the contiguous states, Alaska above, and nothing else", () => {
    const us = map.countries.us[1];
    const ak = insetFor(us, "AK", map.states.AK[1], map.units)!;
    const hi = insetFor(us, "HI", map.states.HI[1], map.units)!;
    for (const { box } of [ak, hi]) {
      expect(box[0] + box[2]).toBeLessThan(us[0]);
      expect(box[1]).toBeGreaterThanOrEqual(us[1]);
      expect(box[2]).toBeLessThan((us[2] - us[0]) / 2);
    }
    expect(ak.box[1] + ak.box[3]).toBeLessThan(hi.box[1]);
    expect(hi.box[1] + hi.box[3]).toBeLessThanOrEqual(us[3]);
    expect(ak.transform).toMatch(/^translate\(.+\) scale\(.+\) translate\(.+\)$/);
    expect(insetFor(us, "TX", map.states.TX[1], map.units)).toBeNull();
  });
});

describe("zooming the overview", () => {
  const home: View = [0, 0, 1000, 500];
  it("keeps the point under the pointer still, and stops at the level's view and at MAX_ZOOM", () => {
    const z = zoomView(home, home, 0.5, [800, 100])!;
    expect(z[2]).toBe(500);
    expect(z[3]).toBe(250);
    // the point keeps its place in the view: 80% across, 20% down
    expect((800 - z[0]) / z[2]).toBeCloseTo(0.8);
    expect((100 - z[1]) / z[3]).toBeCloseTo(0.2);
    expect(zoomView(z, home, 4, [500, 250])).toBeNull(); // back out to the level's own view
    let v: View | null = home;
    for (let i = 0; i < 20; i++) v = zoomView(v!, home, 0.5, [500, 250]);
    expect(v![2]).toBeCloseTo(home[2] / MAX_ZOOM);
  });

  it("never shows past the level's view when panned", () => {
    expect(within([-50, 400, 200, 100], home)).toEqual([0, 400, 200, 100]);
    expect(within([900, -10, 200, 100], home)).toEqual([800, 0, 200, 100]);
  });

  it("reads a screen point onto the map, with the map centred in a pane of another shape", () => {
    const rect = { left: 100, top: 50, width: 400, height: 400 };
    // a 2:1 view in a square pane: 2.5 units a pixel, the map centred with 100 px above and below
    expect(toMap(home, rect, 100, 150)).toEqual([0, 0]);
    expect(toMap(home, rect, 500, 350)).toEqual([1000, 500]);
  });
});

describe("lit and startLevel", () => {
  it("lights a region for itself or its whole country", () => {
    expect(lit("us-sc", "us-sc")).toBe(true);
    expect(lit("country:us", "us-tx")).toBe(true);
    expect(lit("country:us", "gb")).toBe(false);
    expect(lit("gb", "us-sc")).toBe(false);
    expect(lit(null, "gb")).toBe(false);
  });

  it("opens at the world, or at the country of the state you're changing from", () => {
    expect(startLevel(null)).toBeNull();
    expect(startLevel("gb")).toBeNull();
    expect(startLevel("us-sc")).toBe("us");
  });
});

describe("OverviewMap", () => {
  afterEach(() => useApp.setState({ regionHover: null, regionLevel: null, manifest: null, regionId: null, regionAsk: null }));
  const stateAt = (c: HTMLElement, id: string) => c.querySelector(`[data-region="${id}"]`)!;
  const landNamed = (c: HTMLElement, name: string) => [...c.querySelectorAll(".overview-land")].find((p) => p.getAttribute("d") === map.land.find(([n]) => n === name)![1])!;

  it("shows countries first: Great Britain chosen at once, the USA opening its states", async () => {
    const chooseRegion = vi.fn(async () => {});
    useApp.setState({ chooseRegion, regionHover: null });
    const { container } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(container.querySelector('[data-country="us"]')).not.toBeNull());
    expect(container.querySelector(".overview")).toHaveAttribute("aria-hidden", "true"); // the list is the accessible way
    expect(container.querySelector(".overview")).toHaveAttribute("data-level", "world");
    // the world: Great Britain and the USA, no states
    expect([...container.querySelectorAll(".overview-region")].map((p) => p.getAttribute("data-region") ?? p.getAttribute("data-country"))).toEqual(["us", "gb"]);
    expect(stateAt(container, "us-sc")).toBeNull();
    expect(screen.getByText("Press a highlighted place to start there")).toBeInTheDocument();
    expect(screen.queryByText("All countries")).not.toBeInTheDocument();

    const us = container.querySelector('[data-country="us"]')!;
    fireEvent.mouseEnter(us);
    expect(useApp.getState().regionHover).toBe("country:us");
    expect(screen.getByText("United States: maps of 2 states")).toBeInTheDocument();
    fireEvent.click(landNamed(container, "France"));
    fireEvent.mouseLeave(us);
    expect(screen.getByText("No map of France yet")).toBeInTheDocument();
    // Alaska is apart from the 48 states' shape: land, and says so
    fireEvent.click([...container.querySelectorAll(".overview-land")].find((p) => p.getAttribute("d") === map.states.AK[1])!);
    expect(screen.getByText("No map of Alaska yet")).toBeInTheDocument();

    fireEvent.click(us);
    expect(chooseRegion).not.toHaveBeenCalled();
    await waitFor(() => expect(stateAt(container, "us-sc")).not.toBeNull());
    expect(container.querySelector(".overview")).toHaveAttribute("data-level", "us");
    expect(container.querySelector('[data-country="us"]')).toBeNull();
    expect(screen.getByText("Press a highlighted state to start there")).toBeInTheDocument();
    // the states that aren't regions are land, each saying so
    expect(container.querySelectorAll(".overview-land").length).toBe(map.land.length + Object.keys(map.states).length - 2);
    const ohio = [...container.querySelectorAll(".overview-land")].find((p) => p.getAttribute("d") === map.states.OH[1])!;
    fireEvent.click(ohio);
    expect(screen.getByText("No map of Ohio yet")).toBeInTheDocument();
    fireEvent.mouseEnter(stateAt(container, "us-sc"));
    expect(screen.getByText("South Carolina")).toBeInTheDocument();
    fireEvent.click(stateAt(container, "us-sc"));
    expect(chooseRegion).toHaveBeenCalledWith("us-sc");

    // and back to the world
    fireEvent.click(screen.getByText("All countries"));
    await waitFor(() => expect(container.querySelector('[data-country="us"]')).not.toBeNull());
    expect(stateAt(container, "us-sc")).toBeNull();
    fireEvent.click(stateAt(container, "gb"));
    expect(chooseRegion).toHaveBeenCalledWith("gb");
  });

  it("the back button is for a pointer: the list beside it is the keyboard's way", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}) });
    const { container } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(container.querySelector('[data-country="us"]')).not.toBeNull());
    fireEvent.click(container.querySelector('[data-country="us"]')!);
    expect(screen.getByText("All countries").closest("button")).toHaveAttribute("tabindex", "-1");
  });

  it("a published state away from the 48 (Alaska) is pressable at both levels, and in the states' view", async () => {
    const chooseRegion = vi.fn(async () => {});
    useApp.setState({ chooseRegion });
    const ak = { id: "us-ak", name: "Alaska", version: "v1", path: "us-ak/v1", bbox: box(-170, 51, -130, 71.5) };
    const { container } = render(<OverviewMap regions={[...regions, ak]} />);
    await waitFor(() => expect(stateAt(container, "us-ak")).not.toBeNull());
    fireEvent.click(stateAt(container, "us-ak"));
    expect(chooseRegion).toHaveBeenCalledWith("us-ak");
    fireEvent.click(container.querySelector('[data-country="us"]')!);
    await waitFor(() => expect(stateAt(container, "us-sc")).not.toBeNull());
    expect(stateAt(container, "us-ak")).not.toBeNull();
  });

  it("a country with no published region is land like any other", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}) });
    const { container } = render(<OverviewMap regions={[regions[0]]} />);
    await waitFor(() => expect(stateAt(container, "gb")).not.toBeNull());
    expect(container.querySelector('[data-country="us"]')).toBeNull();
    fireEvent.click([...container.querySelectorAll(".overview-land")].find((p) => p.getAttribute("d") === map.countries.us[0])!);
    expect(screen.getByText("No map of United States yet")).toBeInTheDocument();
  });

  it("lights up the shape whose row is pointed at in the list: a state lights its country at the first level", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}) });
    const { container } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(stateAt(container, "gb")).not.toBeNull());
    act(() => useApp.setState({ regionHover: "gb" }));
    expect(stateAt(container, "gb")).toHaveAttribute("data-hover", "1");
    expect(screen.getByText("Great Britain")).toBeInTheDocument();
    act(() => useApp.setState({ regionHover: "us-nc" }));
    expect(container.querySelector('[data-country="us"]')).toHaveAttribute("data-hover", "1");
    expect(screen.getByText("North Carolina")).toBeInTheDocument();
  });

  it("forgets the shape pointed at once it's gone: pressing one closes the question under the pointer", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}) });
    const { container, unmount } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(stateAt(container, "gb")).not.toBeNull());
    fireEvent.mouseEnter(stateAt(container, "gb"));
    expect(useApp.getState().regionHover).toBe("gb");
    unmount();
    expect(useApp.getState().regionHover).toBeNull();
  });

  it("changing from a state: opens at its country, with that state ringed; none ringed on a first visit", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}), manifest: { id: "us-sc" } as never, regionId: "us-sc", regionAsk: { from: "change", view: "search" }, regionLevel: "us" });
    const { container, unmount } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(stateAt(container, "us-sc")).not.toBeNull());
    expect(stateAt(container, "us-sc")).toHaveAttribute("data-now", "1");
    expect(stateAt(container, "us-nc")).not.toHaveAttribute("data-now");
    // at the world, the ring is on the whole country
    fireEvent.click(screen.getByText("All countries"));
    await waitFor(() => expect(container.querySelector('[data-country="us"]')).toHaveAttribute("data-now", "1"));
    expect(stateAt(container, "gb")).not.toHaveAttribute("data-now");
    unmount();
    useApp.setState({ manifest: null, regionId: null, regionLevel: null, regionAsk: { from: "first", view: "search" } });
    const first = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(stateAt(first.container, "gb")).not.toBeNull());
    expect(first.container.querySelectorAll("[data-now]")).toHaveLength(0);
  });
});

describe("how many parts of a country have maps", () => {
  it("counts them, until every one has a map: then says so (DC isn't a state)", async () => {
    const { partsOf } = await import("../config");
    expect(partsOf("us", 1)).toBe("1 state");
    expect(partsOf("us", 3)).toBe("3 states");
    expect(partsOf("us", 51)).toBe("every state and DC");
  });
});
