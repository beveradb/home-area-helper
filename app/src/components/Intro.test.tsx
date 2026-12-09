import type { RegionManifest } from "@homearea/engine";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { COMING_SOON, HOW_IT_WORKS, PITCH } from "../intro";
import { useApp } from "../state/store";
import { newTarget, noFilters } from "../state/types";
import { AboutSheet } from "./InfoSheet";
import { RegionStep } from "./RegionStep";
import { StepFlow } from "./StepFlow";

const manifest = {
  id: "test",
  bbox: [-0.275, 52.56, -0.225, 52.59],
  arriveBy: "09:00",
  units: "imperial",
  modes: { walk: { label: "Walk", enabled: true } },
  zones: { nations: {}, indicators: [] },
  geocode: { postcodes: "", names: "" },
  attribution: [],
  version: "test",
} as unknown as RegionManifest;
const regions = [
  { id: "gb", name: "Great Britain", version: "v", path: "gb", bbox: [-8.7, 49.8, 1.8, 60.9] as [number, number, number, number] },
  { id: "nl", name: "Netherlands", version: "v", path: "nl", bbox: [3.3, 50.7, 7.3, 53.6] as [number, number, number, number] },
];
const pitch = () => screen.queryByRole("heading", { name: `${PITCH.who} ${PITCH.idea}` });

beforeEach(() => {
  localStorage.clear();
  useApp.setState({
    manifest,
    regions: null,
    regionId: "gb",
    regionAsk: null,
    regionPending: false,
    search: { targets: [newTarget({ id: "t1" })], combine: "all", filters: noFilters(), area: null, prefs: { channel: "rent", propertyType: "any" } },
    result: null,
    view: "search",
    wizard: { active: true, step: 1, kind: null },
    sheet: null,
  });
});

describe("what the site is, on the first screen every time", () => {
  test("the first question comes with who it's for, how it works and what's coming", () => {
    render(<StepFlow manifest={manifest} />);
    expect(pitch()).toBeInTheDocument();
    expect(screen.getByText(PITCH.how)).toBeInTheDocument();
    expect(screen.getByText(PITCH.terms)).toBeInTheDocument();
    const steps = screen.getByRole("region", { name: "How it works" });
    expect([...steps.querySelectorAll("li b")].map((b) => b.textContent)).toEqual(HOW_IT_WORKS.map((s) => s.title));
    const coming = screen.getByRole("region", { name: "Coming soon" });
    expect(coming.querySelectorAll("li")).toHaveLength(COMING_SOON.length);
    expect(screen.getByRole("link", { name: "Email feedback@homearea.info" })).toHaveAttribute("href", "mailto:feedback@homearea.info");
    // the question is still there, and still the thing to press
    expect(screen.getByRole("button", { name: /Yes, one place/ })).toBeInTheDocument();
  });

  test("it sits above “Where are you looking?” too, with the likeliest region's example one press away", async () => {
    vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({ timeZone: "Europe/Amsterdam" } as Intl.ResolvedDateTimeFormatOptions);
    const showExample = vi.fn(async () => undefined);
    useApp.setState({ manifest: null, regionId: null, regions, regionAsk: { from: "first", view: "search" }, wizard: { active: true, step: 1, kind: null, region: true }, showExample });
    render(<StepFlow manifest={null} />);
    expect(pitch()).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Where are you looking?" })).toBeInTheDocument();
    // the pitch has said what the site is for: the card only says what there is to choose from
    expect(screen.getByText("We have maps for these places so far.")).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: /See an example first.*Utrecht Centraal/ }));
    expect(showExample).toHaveBeenCalledWith("nl");
    vi.restoreAllMocks();
  });

  test("the later questions don't repeat it", () => {
    useApp.setState({ wizard: { active: true, step: 3, kind: "one" } });
    render(<StepFlow manifest={manifest} />);
    expect(pitch()).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "How it works" })).not.toBeInTheDocument();
  });

  test("it shows again after an answer, after Start again, and after opening a search: the first screen is always the same", async () => {
    useApp.getState().finishWizard();
    useApp.getState().clear();
    const { unmount } = render(<StepFlow manifest={manifest} />);
    expect(pitch()).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "How it works" })).toBeInTheDocument();
    unmount();
    await useApp.getState().load({ targets: [newTarget({ id: "a", label: "Station", at: [-0.25, 52.575], modes: { walk: 10 } })], combine: "all", filters: noFilters(), area: null, prefs: { channel: "rent", propertyType: "any" } });
    useApp.getState().clear();
    render(<StepFlow manifest={manifest} />);
    expect(pitch()).toBeInTheDocument();
    expect(localStorage.getItem("homearea.introSeen")).toBeNull(); // nothing remembers having seen it
  });

  test("once a country is chosen, step 1 keeps How it works but drops the pitch: it would say the same twice", () => {
    useApp.setState({ wizard: { active: true, step: 1, kind: null, region: true } });
    render(<StepFlow manifest={manifest} />);
    expect(pitch()).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "How it works" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Coming soon" })).toBeInTheDocument();
  });

  test("asked again after Start again, the region question has the pitch above it, as on a first visit", () => {
    useApp.setState({ regions, regionAsk: { from: "change", view: "search" }, wizard: { active: true, step: 1, kind: null, region: true } });
    render(<StepFlow manifest={manifest} />);
    expect(pitch()).toBeInTheDocument();
    expect(screen.getByText("We have maps for these places so far.")).toBeInTheDocument();
  });

  test("changing region from the answer asks the plain question, with its own fuller lede", () => {
    useApp.setState({ regions, regionAsk: { from: "change", view: "areas" }, wizard: { active: false, step: 1, kind: "one" } });
    render(<RegionStep />);
    expect(screen.getByText("Choose where you’re house-hunting. We have maps for these places so far.")).toBeInTheDocument();
  });

  test("it is read before a region is chosen, so it uses no word Britain and America spell differently", () => {
    const words = [...Object.values(PITCH), ...HOW_IT_WORKS.flatMap((s) => [s.title, s.detail]), ...COMING_SOON].join(" ");
    expect(words).not.toMatch(/neighbou?r|colou?r|centre|center|metre|meter|favou?rite|postcode|zip code/i);
  });

  test("How this works answers before a region is chosen: what the site is and what's coming", () => {
    render(<AboutSheet onClose={() => undefined} />);
    expect(screen.getByText(/Home Area Helper is for anyone looking for a place to rent or buy/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Coming soon" })).toBeInTheDocument();
    expect(screen.getByText("Email alerts when a home that fits is listed")).toBeInTheDocument();
  });
});
