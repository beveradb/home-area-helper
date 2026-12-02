import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

vi.mock("../worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn(), areaWalkability: vi.fn() }) }));
const searchElsewhere = vi.fn();
vi.mock("../data/elsewhere", async (orig) => ({ ...(await orig<typeof import("../data/elsewhere")>()), searchElsewhere: (...a: unknown[]) => searchElsewhere(...a) }));

import type { PlaceResult } from "../geocode";
import { useApp } from "../state/store";
import { PlaceSearch } from "./PlaceSearch";

const regions = [
  { id: "gb", name: "Great Britain", version: "v", path: "gb/v", bbox: [-8.7, 49.8, 1.8, 60.9] as [number, number, number, number] },
  { id: "us-sc", name: "South Carolina", version: "v", path: "us-sc/v", bbox: [-83.9, 31.6, -78, 35.7] as [number, number, number, number] },
];

function setup(search: (q: string) => Promise<PlaceResult[]>) {
  const onPick = vi.fn();
  const moveToRegion = vi.fn(async () => undefined);
  useApp.setState({ geocoder: { search } as never, regions, regionId: "us-sc", moveToRegion });
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={onPick} role="target" hint="Work, a school." />);
  return { onPick, moveToRegion, input: screen.getByRole("combobox", { name: "Where?" }) };
}

beforeEach(() => {
  searchElsewhere.mockReset().mockResolvedValue([]);
  useApp.setState({ search: { ...useApp.getState().search, targets: [], area: null }, viewBBox: null });
});

describe("PlaceSearch", () => {
  test("picks a named building with the keyboard", async () => {
    const u = userEvent.setup();
    const building: PlaceResult = { label: "John R. Welsh Humanities Building", detail: "University building, 1620 College Street, Columbia", kind: "poi", at: [-81.02447, 33.99882] };
    const { onPick, input } = setup(async () => [building]);
    await u.type(input, "welsh hum");
    expect(await screen.findByRole("option", { name: /Welsh Humanities Building/ })).toHaveAttribute("aria-selected", "true");
    await u.keyboard("{Enter}");
    expect(onPick).toHaveBeenCalledWith(building);
    expect(input).toHaveValue("John R. Welsh Humanities Building");
  });

  test("says it's searching rather than showing a stale 'nothing found'", async () => {
    const u = userEvent.setup();
    let release: ((r: PlaceResult[]) => void) | null = null;
    const { input } = setup((q) => (q === "zz" ? Promise.resolve([]) : new Promise((r) => (release = r))));
    await u.type(input, "zz");
    expect(await screen.findByText(/^Nothing in South Carolina matches that/)).toBeInTheDocument();
    await u.type(input, "z");
    expect(await screen.findByText("Searching…")).toBeInTheDocument();
    expect(screen.queryByText(/^Nothing in South Carolina/)).not.toBeInTheDocument();
    await vi.waitFor(() => expect(release).not.toBeNull()); // the search has started
    release!([{ label: "Zzz Cafe", detail: "Cafe", kind: "poi", at: [-81, 34] }]);
    expect(await screen.findByRole("option", { name: /Zzz Cafe/ })).toBeInTheDocument();
  });

  test("nothing here but something in another region: offered there, and choosing it moves the search", async () => {
    const u = userEvent.setup();
    const waverley: PlaceResult = { label: "Edinburgh Waverley", detail: "Station", kind: "station", at: [-3.19, 55.952] };
    searchElsewhere.mockResolvedValue([{ region: regions[0], results: [waverley] }]);
    const { onPick, moveToRegion, input } = setup(async () => []);
    await u.type(input, "waverley");
    expect(await screen.findByText("Not in South Carolina. Found in Great Britain:")).toBeInTheDocument();
    await u.click(screen.getByRole("option", { name: /Edinburgh Waverley.*Switch to Great Britain/ }));
    expect(moveToRegion).toHaveBeenCalledWith("gb", { label: "Edinburgh Waverley", at: [-3.19, 55.952] }, "target");
    expect(onPick).not.toHaveBeenCalled();
  });

  test("coordinates in another region offer that region; off every map, they say so", async () => {
    const u = userEvent.setup();
    const { input } = setup(async (q) =>
      q.startsWith("51")
        ? [{ label: "51.50000, -0.12000", detail: "Coordinates", kind: "point", at: [-0.12, 51.5], outside: true }]
        : [{ label: "40.70000, -74.00000", detail: "Coordinates", kind: "point", at: [-74, 40.7], outside: true }],
    );
    await u.type(input, "51.5, -0.12");
    expect(await screen.findByRole("option", { name: /51\.50000, -0\.12000.*Switch to Great Britain/ })).toBeInTheDocument();
    await u.clear(input);
    await u.type(input, "40.7, -74");
    expect(await screen.findByText("That’s outside the places we have maps for.")).toBeInTheDocument();
    expect(screen.queryByRole("option", { selected: true })).not.toBeInTheDocument();
  });

  test("a short link is explained, not chosen", async () => {
    const u = userEvent.setup();
    const { onPick, input } = setup(async () => [{ label: "Short links can’t be opened here", detail: "Open it in your maps app…", kind: "note", at: [0, 0], note: true }]);
    await u.type(input, "https://maps.app.goo.gl/x");
    expect(await screen.findByText("Short links can’t be opened here")).toBeInTheDocument();
    await u.keyboard("{Enter}");
    expect(onPick).not.toHaveBeenCalled();
    expect(searchElsewhere).not.toHaveBeenCalled(); // advice isn't "nothing found"
  });

  test("nearer things rank first: the search is told where the person is already looking", async () => {
    const u = userEvent.setup();
    const search = vi.fn(async () => []);
    useApp.setState({ search: { ...useApp.getState().search, area: { kind: "circle", label: "Columbia", at: [-81.03, 34], miles: 3 } } });
    const { input } = setup(search);
    await u.type(input, "publix");
    await screen.findByText(/^Nothing in South Carolina/);
    expect(search).toHaveBeenLastCalledWith("publix", [-81.03, 34]);
  });
});
