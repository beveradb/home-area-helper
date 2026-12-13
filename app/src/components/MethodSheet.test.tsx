import type { RegionManifest } from "@homearea/engine";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";

vi.mock("../worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn(), areaWalkability: vi.fn() }) }));

import { FIXTURE } from "../methodology/test-fixture";
import type { Methodology } from "../methodology/types";
import { useApp } from "../state/store";
import { noFilters } from "../state/types";
import { InfoSheet } from "./InfoSheet";
import { MethodSheet, MethodSheetFrom, sourcesSheet } from "./MethodSheet";
import { NeighbourhoodEditor } from "./NeighbourhoodEditor";

const LEVELS = [
  { value: 0, label: "Any", short: "Any" },
  { value: 4, label: "Avoid the highest 30%", short: "Not top 30%" },
  { value: 6, label: "Lower half", short: "Lower half" },
  { value: 8, label: "Lowest 30%", short: "Lowest 30%" },
  { value: 10, label: "Lowest 10%", short: "Lowest 10%" },
];

/** Brazil-like: one nation in the manifest, ranked within each state. */
const manifest = {
  id: "br",
  name: "Brazil",
  version: "test",
  arriveBy: "08:00",
  units: "metric",
  locale: "en-GB",
  portals: [],
  modes: {
    walk: { label: "Walk", enabled: true },
    cycle: { label: "Cycle", enabled: true },
    drive: { label: "Drive", enabled: true },
    bus: { label: "Bus", enabled: false },
    coach: { label: "Coach", enabled: false },
    train: { label: "Train", enabled: false },
    transit: { label: "Any public transport", enabled: true },
  },
  zones: {
    decileNote: "Ranked among the census areas of the same state.",
    nations: { br: { name: "Brazil", zones: 100 } },
    indicators: [
      {
        id: "overall",
        label: "Economic hardship",
        featured: true,
        nations: { br: "homearea.info index" },
        words: { chip: "Hardship", help: "How much economic hardship an area has.", levels: LEVELS, ends: ["Anywhere", "Only the lowest"], scale: ["Most hardship", "Least hardship"] },
      },
    ],
  },
  walkability: { file: "walkability.pmtiles", layer: "walk", minzoom: 8, maxzoom: 12, step: 10, note: "An open score." },
  geocode: { postcodes: "", names: "" },
  attribution: [{ text: "© OpenStreetMap contributors" }],
} as unknown as RegionManifest;

const loads = (m: Methodology | null) => vi.fn(async () => m);

beforeEach(() => useApp.setState({ manifest, regions: null, sheet: null, search: { ...useApp.getState().search, filters: noFilters() } }));

describe("How the scores are made", () => {
  test("every section in order, each a heading over plain words, from the region's content", async () => {
    const load = loads(FIXTURE);
    render(<MethodSheet manifest={manifest} onClose={() => undefined} onSources={() => undefined} load={load} />);
    expect(screen.getByRole("heading", { level: 2, name: "How the scores are made" })).toBeInTheDocument();
    expect(await screen.findByText(FIXTURE.measure.summary)).toBeInTheDocument();
    expect(load).toHaveBeenCalledWith("br", "Brazil");
    expect(screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual([
      "Economic hardship",
      "What a score from 1 to 10 means",
      "Walkability",
      "Travel times",
      "Finding places",
    ]);
    expect(screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent)).toEqual([
      "Our own index",
      "What goes in",
      "How it’s combined",
      "What’s left out",
      "What an area is",
      "Who areas are compared with",
      "Years",
      "How it was checked",
      "Its limits",
      "Sources",
      "Roads and paths",
      "Public transport",
    ]);
    // our own index says what that means, once, before this region's reason
    expect(screen.getByText(/This is homearea.info’s own index/)).toBeInTheDocument();
    expect(screen.getByText(FIXTURE.measure.ranking.text)).toBeInTheDocument();
    // ingredients and limits are lists
    const lists = screen.getAllByRole("list");
    expect(within(lists[0]).getAllByRole("listitem").map((li) => li.textContent)).toEqual(["Income: The middle household income, from the 2022 census.", "Work: The share of adults out of work."]);
    expect(within(lists[1]).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByText(FIXTURE.travel.publicTransport)).toBeInTheDocument();
    expect(screen.getByText(FIXTURE.search!)).toBeInTheDocument();
  });

  test("sources link only to whole https addresses, in a new tab", async () => {
    render(<MethodSheet manifest={manifest} onClose={() => undefined} onSources={() => undefined} load={loads(FIXTURE)} />);
    const link = await screen.findByRole("link", { name: "Censo Demográfico 2022" });
    expect(link).toHaveAttribute("href", "https://www.ibge.gov.br/censo");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.queryByRole("link", { name: "An old page" })).not.toBeInTheDocument();
    expect(screen.getByText("An old page")).toBeInTheDocument(); // named, not linked
    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  test("the 1 to 10 scale in the region's words, with whom areas are compared and a level as an example", async () => {
    render(<MethodSheet manifest={manifest} onClose={() => undefined} onSources={() => undefined} load={loads(FIXTURE)} />);
    await screen.findByText(FIXTURE.measure.summary);
    expect(screen.getByText(/10 is the tenth at the “least hardship” end and 1 the tenth at the “most hardship” end/)).toBeInTheDocument();
    expect(screen.getByText(/a 7 in Bahia and a 7 in São Paulo aren’t the same level/)).toBeInTheDocument();
    expect(screen.getByText(/“Lowest 30%” keeps the neighbourhoods scoring 8, 9 or 10/)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/decile/i);
  });

  test("a published measure has no own-index paragraph", async () => {
    const published = { ...FIXTURE, measure: { ...FIXTURE.measure, kind: "published" as const } };
    render(<MethodSheet manifest={manifest} onClose={() => undefined} onSources={() => undefined} load={loads(published)} />);
    expect(await screen.findByRole("heading", { level: 4, name: "Why this measure" })).toBeInTheDocument();
    expect(screen.queryByText(/This is homearea.info’s own index/)).not.toBeInTheDocument();
  });

  test("says it's loading, then falls back plainly for a region with no content, pointing to the sources", async () => {
    const u = userEvent.setup();
    let resolve: (m: Methodology | null) => void = () => undefined;
    const onSources = vi.fn();
    render(<MethodSheet manifest={manifest} onClose={() => undefined} onSources={onSources} load={() => new Promise((r) => (resolve = r))} />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading…");
    // the shared parts don't wait
    expect(screen.getByRole("heading", { level: 3, name: "Walkability" })).toBeInTheDocument();
    resolve(null);
    expect(await screen.findByText("Ranked among the census areas of the same state.")).toBeInTheDocument();
    expect(screen.getByText("How much economic hardship an area has.")).toBeInTheDocument();
    await u.click(screen.getByRole("button", { name: "How this works" }));
    expect(onSources).toHaveBeenCalled();
    expect(screen.queryByRole("heading", { level: 4, name: "Roads and paths" })).not.toBeInTheDocument();
  });
});

describe("ways in, and back", () => {
  test("from How this works: the explainer opens, and closing it returns to How this works", async () => {
    const u = userEvent.setup();
    render(<InfoSheet manifest={manifest} onClose={() => undefined} />);
    await u.click(screen.getByRole("button", { name: "How the scores are made" }));
    const sheet = useApp.getState().sheet;
    expect(sheet).toEqual({ kind: "method", back: { kind: "info" } });
  });

  test("closing the explainer goes back where it came from, or to nothing", async () => {
    const u = userEvent.setup();
    useApp.setState({ sheet: { kind: "method", back: { kind: "info" } } });
    const { unmount } = render(<MethodSheetFrom sheet={{ kind: "method", back: { kind: "info" } }} manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: "Close" }));
    expect(useApp.getState().sheet).toEqual({ kind: "info" });
    unmount();
    render(<MethodSheetFrom sheet={{ kind: "method" }} manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: "Done" }));
    expect(useApp.getState().sheet).toBeNull();
  });

  test("where the score is chosen: whom areas are compared with, and how the score is made", async () => {
    const u = userEvent.setup();
    // in the neighbourhood edit sheet: closing the explainer comes back to it
    useApp.setState({ sheet: { kind: "neighbourhood" } });
    const { unmount } = render(<NeighbourhoodEditor manifest={manifest} />);
    expect(screen.getByText("Neighbourhoods are compared only with others in the same state, so a 7 in Bahia and a 7 in São Paulo aren’t the same level.")).toHaveClass("hint");
    await u.click(screen.getByRole("button", { name: "How is this score made?" }));
    expect(useApp.getState().sheet).toEqual({ kind: "method", back: { kind: "neighbourhood" } });
    unmount();
    // on the question card (no sheet): back to the question
    useApp.setState({ sheet: null });
    render(<NeighbourhoodEditor manifest={manifest} />);
    await u.click(screen.getByRole("button", { name: "How is this score made?" }));
    expect(useApp.getState().sheet).toEqual({ kind: "method" });
  });
  test("its sources, from the neighbourhood sheet: How this works, which closes back to that sheet", () => {
    expect(sourcesSheet({ kind: "neighbourhood" })).toEqual({ kind: "info", back: { kind: "neighbourhood" } });
    expect(sourcesSheet({ kind: "info", back: { kind: "neighbourhood" } })).toEqual({ kind: "info", back: { kind: "neighbourhood" } });
    expect(sourcesSheet(undefined)).toEqual({ kind: "info" });
  });

  test("a measure whose help already says whom areas are compared with doesn't say it twice", () => {
    // a single US state: South Carolina's help ends "Areas are compared with the rest of South Carolina."
    const ind = manifest.zones.indicators[0];
    const sc = {
      ...manifest,
      id: "us-sc",
      name: "South Carolina",
      zones: {
        ...manifest.zones,
        nations: { E: { name: "South Carolina" } },
        indicators: [{ ...ind, words: { ...ind.words!, help: "Ten survey measures. Areas are compared with the rest of South Carolina." } }],
      },
    } as unknown as RegionManifest;
    useApp.setState({ sheet: null });
    render(<NeighbourhoodEditor manifest={sc} />);
    expect(screen.queryByText(/^Compared with other/)).toBeNull();
    expect(screen.getByRole("button", { name: "How is this score made?" })).toBeInTheDocument();
  });
});
