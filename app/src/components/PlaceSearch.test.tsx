import { render, screen, within } from "@testing-library/react";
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
    const list = () => within(screen.getByRole("listbox"));
    expect(await list().findByText(/^Nothing in South Carolina matches that/)).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/^Nothing in South Carolina/); // said once to screen readers
    await u.type(input, "z");
    expect(await list().findByText("Searching…")).toBeInTheDocument();
    expect(list().queryByText(/^Nothing in South Carolina/)).not.toBeInTheDocument();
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
    expect(await screen.findByText("Not in South Carolina. In Great Britain, and choosing one moves your search there:")).toBeInTheDocument();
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
    await within(screen.getByRole("listbox")).findByText(/^Nothing in South Carolina/);
    expect(search).toHaveBeenLastCalledWith("publix", [-81.03, 34]);
  });
});

test("leaving with words typed but nothing chosen says the search hasn't changed", async () => {
  const u = userEvent.setup();
  const onPick = vi.fn();
  useApp.setState({ geocoder: { search: async () => [{ label: "Greenville", detail: "City", kind: "city", at: [-82.4, 34.85] }] } as never, regions, regionId: "us-sc" });
  render(
    <>
      <PlaceSearch label="Where?" value="Forest Acres" placed onPick={onPick} role="area" />
      <button>Next</button>
    </>,
  );
  const input = screen.getByRole("combobox", { name: "Where?" });
  await u.clear(input);
  await u.type(input, "greenville");
  await u.click(screen.getByRole("button", { name: "Next" }));
  expect(await screen.findByText("Not changed: still “Forest Acres”. Choose “greenville” from the list to use it.")).toBeInTheDocument();
  expect(onPick).not.toHaveBeenCalled();
});

test("Use where I am now is offered, not chosen: Enter in an empty box does nothing", async () => {
  const u = userEvent.setup();
  const getCurrentPosition = vi.fn();
  Object.defineProperty(navigator, "geolocation", { value: { getCurrentPosition }, configurable: true });
  useApp.setState({ geocoder: { search: async () => [] } as never, regions, regionId: "us-sc" });
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={() => undefined} role="target" />);
  await u.click(screen.getByRole("combobox", { name: "Where?" }));
  await u.keyboard("{Enter}");
  expect(getCurrentPosition).not.toHaveBeenCalled();
});

test("a location that arrives after the person has started typing doesn't replace their words", async () => {
  const u = userEvent.setup();
  let answer: ((p: GeolocationPosition) => void) | null = null;
  Object.defineProperty(navigator, "geolocation", { value: { getCurrentPosition: (ok: (p: GeolocationPosition) => void) => (answer = ok) }, configurable: true });
  useApp.setState({ geocoder: { search: async () => [] } as never, regions, regionId: "us-sc" });
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={() => undefined} role="target" />);
  const input = screen.getByRole("combobox", { name: "Where?" });
  await u.click(input);
  await u.click(screen.getByRole("option", { name: /Use where I am now/ }));
  await u.type(input, "columbia");
  answer!({ coords: { latitude: 34, longitude: -81 } } as GeolocationPosition);
  expect(input).toHaveValue("columbia");
});

// Found by the "phone in the street" persona (e2e/live): the coordinates appeared in the box,
// the person moved on, and the search had no place.
test("Use where I am now, inside this region, is used straight away", async () => {
  const u = userEvent.setup();
  Object.defineProperty(navigator, "geolocation", {
    value: { getCurrentPosition: (ok: (p: GeolocationPosition) => void) => ok({ coords: { latitude: 34.0, longitude: -81.03 } } as GeolocationPosition) },
    configurable: true,
  });
  useApp.setState({ geocoder: { search: async () => [] } as never, regions, regionId: "us-sc", manifest: { bbox: [-83.9, 31.6, -78, 35.7] } as never });
  const onPick = vi.fn();
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={onPick} role="target" />);
  await u.click(screen.getByRole("combobox", { name: "Where?" }));
  await u.click(screen.getByRole("option", { name: /Use where I am now/ }));
  expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ at: [-81.03, 34], kind: "point" }));
});

test("emptying the box after a search leaves Use where I am now unchosen", async () => {
  const u = userEvent.setup();
  const getCurrentPosition = vi.fn();
  Object.defineProperty(navigator, "geolocation", { value: { getCurrentPosition }, configurable: true });
  useApp.setState({ geocoder: { search: async () => [{ label: "Columbia", detail: "City", kind: "city", at: [-81, 34] }] } as never, regions, regionId: "us-sc" });
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={() => undefined} role="target" />);
  const input = screen.getByRole("combobox", { name: "Where?" });
  await u.type(input, "colu");
  await screen.findByRole("option", { name: /Columbia/ });
  await u.clear(input);
  await u.keyboard("{Enter}");
  expect(getCurrentPosition).not.toHaveBeenCalled();
});

test("Enter while the next answer is coming doesn't choose a row from the last one", async () => {
  const u = userEvent.setup();
  const onPick = vi.fn();
  let release: ((r: PlaceResult[]) => void) | null = null;
  useApp.setState({
    geocoder: { search: (q: string) => (q.startsWith("colu") ? Promise.resolve([{ label: "Columbia", detail: "City", kind: "city", at: [-81, 34] }]) : new Promise((r) => (release = r))) } as never,
    regions,
    regionId: "us-sc",
  });
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={onPick} role="target" />);
  const input = screen.getByRole("combobox", { name: "Where?" });
  await u.type(input, "colu");
  await screen.findByRole("option", { name: /Columbia/ });
  await u.clear(input);
  await u.type(input, "green");
  await u.keyboard("{Enter}");
  expect(onPick).not.toHaveBeenCalled();
  expect(input).toHaveValue("green");
  await vi.waitFor(() => expect(release).not.toBeNull());
  release!([{ label: "Greenville", detail: "City", kind: "city", at: [-82.4, 34.85] }]);
  expect(await screen.findByRole("option", { name: /Greenville/ })).not.toHaveAttribute("aria-disabled");
});

// North Carolina's box takes in Atlanta and Columbia; its data (the ring) doesn't
const NC_AREA: [number, number][] = [
  [-82.2, 37.05], [-75.2, 37.05], [-75.2, 35.0], [-76.2, 34.2], [-77.6, 33.4], [-79.0, 33.4], [-80.0, 34.3], [-81.3, 34.35],
  [-82.6, 34.6], [-83.3, 34.5], [-84.9, 34.5], [-84.9, 35.5], [-84.2, 36.0], [-83.2, 36.6], [-82.2, 37.05],
];
const ncEntry = { id: "us-nc", name: "North Carolina", version: "v", path: "us-nc/v", bbox: [-84.9, 33.4, -75.2, 37.05] as [number, number, number, number], area: NC_AREA };

function locateAt(longitude: number, latitude: number) {
  Object.defineProperty(navigator, "geolocation", {
    value: { getCurrentPosition: (ok: (p: GeolocationPosition) => void) => ok({ coords: { latitude, longitude } } as GeolocationPosition) },
    configurable: true,
  });
}

test("Use where I am now, in the region's box but outside its area, offers the region it belongs to", async () => {
  const u = userEvent.setup();
  locateAt(-81.0348, 34.0007); // Columbia SC, on North Carolina's map
  const search = vi.fn(async (): Promise<PlaceResult[]> => [{ label: "34.00070, -81.03480", detail: "Coordinates", kind: "point", at: [-81.0348, 34.0007], outside: true }]);
  useApp.setState({ geocoder: { search } as never, regions: [...regions, ncEntry], regionId: "us-nc", manifest: { bbox: ncEntry.bbox, area: NC_AREA } as never });
  const onPick = vi.fn();
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={onPick} role="target" />);
  await u.click(screen.getByRole("combobox", { name: "Where?" }));
  await u.click(screen.getByRole("option", { name: /Use where I am now/ }));
  expect(await screen.findByRole("option", { name: /34\.00070, -81\.03480.*Switch to South Carolina/ })).toBeInTheDocument();
  expect(onPick).not.toHaveBeenCalled();
});

test("Use where I am now, outside the area and in no other region, says it's off our maps", async () => {
  const u = userEvent.setup();
  locateAt(-84.388, 33.749); // Atlanta
  const search = vi.fn(async (): Promise<PlaceResult[]> => [{ label: "33.74900, -84.38800", detail: "Coordinates", kind: "point", at: [-84.388, 33.749], outside: true }]);
  useApp.setState({ geocoder: { search } as never, regions: [...regions, ncEntry], regionId: "us-nc", manifest: { bbox: ncEntry.bbox, area: NC_AREA } as never });
  const onPick = vi.fn();
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={onPick} role="target" />);
  await u.click(screen.getByRole("combobox", { name: "Where?" }));
  await u.click(screen.getByRole("option", { name: /Use where I am now/ }));
  expect(await screen.findByText("That’s outside the places we have maps for.")).toBeInTheDocument();
  expect(onPick).not.toHaveBeenCalled();
});

test("Use where I am now, inside the region's area, is used straight away", async () => {
  const u = userEvent.setup();
  locateAt(-80.8431, 35.2271); // Charlotte
  useApp.setState({ geocoder: { search: async () => [] } as never, regions: [...regions, ncEntry], regionId: "us-nc", manifest: { bbox: ncEntry.bbox, area: NC_AREA } as never });
  const onPick = vi.fn();
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={onPick} role="target" />);
  await u.click(screen.getByRole("combobox", { name: "Where?" }));
  await u.click(screen.getByRole("option", { name: /Use where I am now/ }));
  expect(onPick).toHaveBeenCalledWith(expect.objectContaining({ at: [-80.8431, 35.2271], kind: "point" }));
});

test("typed coordinates in Greenville SC, from Great Britain, offer South Carolina and not North Carolina", async () => {
  const u = userEvent.setup();
  useApp.setState({
    geocoder: { search: async () => [{ label: "34.85260, -82.39400", detail: "Coordinates", kind: "point", at: [-82.394, 34.8526], outside: true }] } as never,
    regions: [...regions, ncEntry],
    regionId: "gb",
  });
  render(<PlaceSearch label="Where?" value="" placed={false} onPick={() => undefined} role="target" />);
  await u.type(screen.getByRole("combobox", { name: "Where?" }), "34.8526, -82.394");
  expect(await screen.findByRole("option", { name: /Switch to South Carolina/ })).toBeInTheDocument();
});
