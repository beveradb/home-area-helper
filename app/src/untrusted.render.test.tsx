/**
 * Names from OpenStreetMap, the zone files and the listings service reach the page. Each place
 * that shows one must show it as text: a name like `<img src=x onerror=…>` is drawn as those
 * characters, never as an element.
 */
import type { AreaInfo, PointFacts, QueryResult, RegionManifest } from "@homearea/engine";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

vi.mock("./worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn(), areaWalkability: vi.fn(), explain: vi.fn() }) }));
vi.mock("./data/elsewhere", async (orig) => ({ ...(await orig<typeof import("./data/elsewhere")>()), searchElsewhere: async () => [] }));
// a stand-in for MapLibre's markers: enough to see the element a pin is drawn with
vi.mock("maplibre-gl", () => {
  class Marker {
    el: HTMLElement;
    constructor({ element }: { element: HTMLElement }) {
      this.el = element;
      document.body.appendChild(element);
    }
    setLngLat() {
      return this;
    }
    addTo() {
      return this;
    }
    getElement() {
      return this.el;
    }
    remove() {
      this.el.remove();
    }
  }
  class LngLatBounds {
    extend() {
      return this;
    }
  }
  return { Marker, LngLatBounds, default: { Marker, LngLatBounds } };
});

import { AreasView } from "./components/AreasView";
import { CheckSheet } from "./components/CheckSheet";
import { InfoSheet } from "./components/InfoSheet";
import { PlaceSearch } from "./components/PlaceSearch";
import type { PlaceResult } from "./geocode";
import { cleanListing } from "./homes/client";
import { HomeCard, HomeList } from "./homes/ListingsSheet";
import { HomePins } from "./homes/pins";
import type { Listing } from "./homes/types";
import { areaLabel, zonePopup } from "./map/nodes";
import { useApp } from "./state/store";
import { newTarget, noFilters } from "./state/types";
import { t } from "./words";

const EVIL = `<img src=x onerror="window.__xss=1">`;
const EVIL_SCRIPT = `<script>window.__xss=1</script>`;

/** Nothing was made into an element: no image, no script, no handler, and the text is there. */
function expectInert(root: ParentNode = document.body) {
  expect(root.querySelector("img[src='x'], img[onerror], script, [onerror], [onload]")).toBeNull();
  expect((window as unknown as { __xss?: number }).__xss).toBeUndefined();
}

const manifest = {
  id: "gb",
  locale: "en-GB",
  units: "imperial",
  arriveBy: "09:00",
  version: "test",
  modes: { cycle: { label: "Cycle", enabled: true }, walk: { label: "Walk", enabled: true } },
  zones: { nations: { eng: { name: "England", zones: 1 } }, indicators: [{ id: "overall", label: "Overall deprivation", nations: { eng: "IMD" } }] },
  geocode: {},
  attribution: [
    { text: EVIL, url: "javascript:window.__xss=1" },
    { text: "© OpenStreetMap contributors", url: "https://www.openstreetmap.org/copyright" },
  ],
} as unknown as RegionManifest;

beforeEach(() => {
  delete (window as unknown as { __xss?: number }).__xss;
  useApp.setState({
    manifest,
    regionId: "gb",
    regions: [{ id: "gb", name: "Great Britain", version: "v", path: "gb/v", bbox: [-8.7, 49.8, 1.8, 60.9] }],
    search: { targets: [newTarget({ label: EVIL, at: [-1.54, 53.79], modes: { cycle: 20 } })], combine: "all", area: null, filters: noFilters(), prefs: { channel: "rent", propertyType: "any" } },
    areaNames: {},
    areaTowns: {},
    viewBBox: null,
  });
});
afterEach(() => {
  document.body.innerHTML = "";
});

describe("names from the data host are text, wherever they're shown", () => {
  test("place search: a result's name and detail", async () => {
    const u = userEvent.setup();
    const evil: PlaceResult = { label: EVIL, detail: EVIL_SCRIPT, kind: "poi", at: [-1.54, 53.79] };
    useApp.setState({ geocoder: { search: async () => [evil] } as never });
    render(<PlaceSearch label="Where?" value="" placed={false} onPick={() => undefined} role="target" />);
    await u.type(screen.getByRole("combobox", { name: "Where?" }), "img");
    const option = await screen.findByRole("option", { name: /<img src=x/ });
    expect(option).toHaveTextContent(EVIL);
    expect(option).toHaveTextContent(EVIL_SCRIPT);
    expectInert();
  });

  test("why not here: the spot's name, the place's name in each reason", () => {
    const facts: PointFacts = {
      at: [-1.6, 53.8],
      inResult: false,
      combine: "all",
      targets: [{ label: EVIL, ok: false, modes: [{ mode: "cycle", limitMin: 20, minutes: 26 }] }],
      extent: null,
      zone: { name: EVIL_SCRIPT, nat: "E", deciles: { overall: 7 } },
      walkability: null,
      filters: { deprivation: {} },
    };
    useApp.setState({ check: { at: facts.at, label: EVIL, place: EVIL_SCRIPT, facts }, geocoder: { search: async () => [] } as never });
    render(<CheckSheet manifest={manifest} onClose={() => undefined} />);
    expect(screen.getByRole("heading", { name: EVIL })).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")[0]).toHaveTextContent(EVIL);
    expectInert();
  });

  test("the list of areas: an area's name from OpenStreetMap", () => {
    const sq = { type: "MultiPolygon" as const, coordinates: [[[[-0.26, 52.57], [-0.24, 52.57], [-0.24, 52.58], [-0.26, 52.57]]]] };
    const area: AreaInfo = { index: 0, areaKm2: 3, centre: [-0.25, 52.575], minutes: [{ target: 0, mode: "cycle", minutes: 12 }] };
    const result: QueryResult = { targets: [{ label: EVIL, at: [-0.25, 52.575], modes: { cycle: sq }, area: sq, areaKm2: 3, warnings: [EVIL_SCRIPT] }], extent: null, excluded: null, warnings: [], result: sq, areaKm2: 3, parts: 1, areas: [area], stats: { ms: 1, bytes: 1, cells: 1 } };
    useApp.setState({ result, status: "done", view: "areas", areaNames: { 0: EVIL }, areaWalk: null });
    render(<AreasView manifest={manifest} />);
    // the area's own button and its Homes button both carry the name
    expect(screen.getAllByRole("button", { name: new RegExp(EVIL.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")) })).toHaveLength(2);
    expectInert();
  });

  test("an area's name written on the map", () => {
    const onPress = vi.fn();
    const node = areaLabel(EVIL, `${EVIL} & ${EVIL_SCRIPT}`, true, onPress);
    document.body.appendChild(node);
    expect(node.textContent).toBe(EVIL);
    expect(node.getAttribute("aria-label")).toBe(`${EVIL} & ${EVIL_SCRIPT}`);
    expect(node.children).toHaveLength(0);
    node.click();
    expect(onPress).toHaveBeenCalled();
    expectInert();
  });

  test("the neighbourhood popup on the coloured map: zone name, nation, indicator labels and values", () => {
    const pop = zonePopup({ n: EVIL, c: EVIL_SCRIPT, overall: `7${EVIL}` }, [{ id: "overall", label: EVIL }], [EVIL, "Least deprived"]);
    document.body.appendChild(pop);
    expect(pop.querySelector("strong")!.textContent).toBe(EVIL);
    expect(pop.querySelector(".muted")!.textContent).toContain(EVIL_SCRIPT);
    expect([...pop.querySelectorAll("td")].map((c) => c.textContent)).toEqual([EVIL, `7${EVIL}`]);
    expectInert();
  });

  test("data sources in About: the text is text, and only an https address is a link", () => {
    useApp.setState({ sheet: { kind: "info" } as never });
    render(<InfoSheet manifest={manifest} onClose={() => undefined} />);
    expect(screen.getByText(EVIL)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: EVIL })).not.toBeInTheDocument(); // its javascript: address isn't a link
    expect(screen.getByRole("link", { name: "© OpenStreetMap contributors" })).toHaveAttribute("href", "https://www.openstreetmap.org/copyright");
    expectInert();
  });
});

describe("homes from the listings service are text, wherever they're shown", () => {
  const w = t("en-US");
  const home = cleanListing({ id: "h1", lat: 32.78, lon: -79.94, url: "https://www.redfin.com/h1", source: EVIL, price: 450000, beds: 2, address: EVIL, status: EVIL_SCRIPT, type: "house" })!;

  test("a home's card and the list of homes", () => {
    render(
      <>
        <HomeCard home={home} w={w} spot={null} onClose={() => undefined} onStep={() => undefined} />
        <HomeList homes={[home, { ...home, id: "h2", price: undefined }]} w={w} onHot={() => undefined} />
      </>,
    );
    expect(screen.getAllByText(EVIL).length).toBeGreaterThan(0);
    expect(screen.getByText(new RegExp(EVIL_SCRIPT.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&")))).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /View on/ })).toHaveTextContent(`View on ${EVIL}`);
    expectInert();
  });

  test("a home's pin on the map, and the listing site's credit", () => {
    const container = document.createElement("div");
    container.innerHTML = `<div class="maplibregl-ctrl-bottom-left"></div>`;
    document.body.appendChild(container);
    const map = { on: vi.fn(), off: vi.fn(), getContainer: () => container, project: () => ({ x: 10, y: 10 }), getZoom: () => 14 };
    const pins = new HomePins(map as never, { words: w, onPick: vi.fn() });
    pins.set([home], null, null);
    const pin = document.querySelector(".home-pin")!;
    expect(pin.getAttribute("aria-label")).toContain(EVIL);
    expect(pin.children).toHaveLength(0);
    pins.setCredit({ text: EVIL, url: "https://www.redfin.com" });
    expect(container.querySelector(".homes-credit")!.textContent).toBe(EVIL);
    pins.setCredit({ text: EVIL_SCRIPT, url: "javascript:window.__xss=1" });
    expect(container.querySelector(".homes-credit a")).toBeNull();
    pins.destroy();
    expectInert();
  });

  test("fields of the wrong type are dropped, so a card can always be drawn", () => {
    const odd = { id: "h3", lat: 32.78, lon: -79.94, url: "https://www.redfin.com/h3", source: "redfin", price: "lots", beds: { n: 2 }, address: { street: "x" }, status: ["x"], type: "castle", units: "many", photo: "javascript:x", currency: 5 };
    const l = cleanListing(odd) as Listing;
    expect(l).toEqual({ id: "h3", lat: 32.78, lon: -79.94, url: "https://www.redfin.com/h3", source: "redfin" });
    render(<HomeCard home={l} w={w} spot={null} onClose={() => undefined} onStep={() => undefined} />);
    expect(screen.getByRole("heading", { name: "Home" })).toBeInTheDocument();
    // a home with no place on the map, or no source, isn't shown at all (its pin would throw)
    for (const bad of [{ lat: "32.78" }, { lat: NaN }, { lon: 999 }, { lat: undefined }, { source: undefined }, { source: 7 }, { id: "" }])
      expect(cleanListing({ ...odd, ...bad })).toBeNull();
  });
});
