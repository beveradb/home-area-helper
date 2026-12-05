import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import data from "../data/overview-map.json";
import { useApp } from "../state/store";
import { frameFor, OverviewMap, type OverviewData, pathBounds, project, shapeFor } from "./OverviewMap";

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
    expect(shapeFor(map, "nl")).toBeUndefined(); // not drawn yet: the list still offers it
    expect(map.states.TX[0]).toBe("Texas");
    // the land is every country but the USA (its states are drawn instead), with names to say "no map yet"
    const names = map.land.map(([n]) => n);
    expect(names).toEqual(expect.arrayContaining(["France", "Germany", "Mexico", "Canada", "Ireland"]));
    expect(names).not.toContain("United States of America");
  });

  it("stays small: it is bundled", () => {
    expect(JSON.stringify(data).length).toBeLessThan(60_000);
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

describe("OverviewMap", () => {
  afterEach(() => useApp.setState({ regionHover: null }));

  it("draws the published regions, chooses one when pressed, and says where there is no map yet", async () => {
    const chooseRegion = vi.fn(async () => {});
    useApp.setState({ chooseRegion, regionHover: null });
    const { container } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(container.querySelectorAll(".overview-region")).toHaveLength(3));
    expect(container.querySelector(".overview")).toHaveAttribute("aria-hidden", "true"); // the list is the accessible way
    expect(screen.getByText("Press a highlighted place to start there")).toBeInTheDocument();

    const sc = container.querySelector('[data-region="us-sc"]')!;
    fireEvent.mouseEnter(sc);
    expect(useApp.getState().regionHover).toBe("us-sc");
    expect(screen.getByText("South Carolina")).toBeInTheDocument();
    fireEvent.click(sc);
    expect(chooseRegion).toHaveBeenCalledWith("us-sc");

    fireEvent.mouseLeave(sc);
    const france = [...container.querySelectorAll(".overview-land")].find((p) => p.getAttribute("d") === map.land.find(([n]) => n === "France")![1])!;
    fireEvent.click(france);
    expect(screen.getByText("No map of France yet")).toBeInTheDocument();
    // a state that isn't a region is land like any other
    expect(container.querySelectorAll(".overview-land").length).toBe(map.land.length + Object.keys(map.states).length - 2);
  });

  it("lights up the region whose row is pointed at in the list", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}) });
    const { container } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(container.querySelector('[data-region="gb"]')).not.toBeNull());
    act(() => useApp.setState({ regionHover: "gb" }));
    expect(container.querySelector('[data-region="gb"]')).toHaveAttribute("data-hover", "1");
    expect(screen.getByText("Great Britain")).toBeInTheDocument();
  });

  it("forgets the shape pointed at once it's gone: pressing one closes the question under the pointer", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}) });
    const { container, unmount } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(container.querySelector('[data-region="us-sc"]')).not.toBeNull());
    fireEvent.mouseEnter(container.querySelector('[data-region="us-sc"]')!);
    expect(useApp.getState().regionHover).toBe("us-sc");
    unmount();
    expect(useApp.getState().regionHover).toBeNull();
  });

  it("rings the region you're in when you're changing it, and none on a first visit", async () => {
    useApp.setState({ chooseRegion: vi.fn(async () => {}), manifest: { id: "us-sc" } as never, regionId: "us-sc", regionAsk: { from: "change", view: "search" } });
    const { container, unmount } = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(container.querySelector('[data-region="us-sc"]')).not.toBeNull());
    expect(container.querySelector('[data-region="us-sc"]')).toHaveAttribute("data-now", "1");
    expect(container.querySelector('[data-region="gb"]')).not.toHaveAttribute("data-now");
    unmount();
    useApp.setState({ manifest: null, regionId: null, regionAsk: { from: "first", view: "search" } });
    const first = render(<OverviewMap regions={regions} />);
    await waitFor(() => expect(first.container.querySelector('[data-region="us-sc"]')).not.toBeNull());
    expect(first.container.querySelectorAll("[data-now]")).toHaveLength(0);
  });
});
