import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, test } from "vitest";
import { useApp } from "../state/store";
import { DEFAULT_PREFS, newTarget, noFilters } from "../state/types";
import { FilterChips, FilterNotes, FilterPanel, hidingLine, sectionSummary } from "./FilterPanel";
import { entriesFor } from "./filters";

const prefs = () => useApp.getState().search.prefs;
beforeEach(() => useApp.setState({ search: { targets: [newTarget()], combine: "all", filters: noFilters(), area: null, prefs: { ...DEFAULT_PREFS, channel: "rent" } } }));

function Panel({ source = "redfin" }: { source?: string }) {
  const p = useApp((s) => s.search.prefs);
  return <FilterPanel prefs={p} source={source} />;
}

describe("the filter panel", () => {
  test("US rent: type pills, and the defaults are visible as hidden", async () => {
    render(<Panel />);
    expect(screen.getByRole("checkbox", { name: "House" })).toBeInTheDocument();
    const more = screen.getByText(/^More filters/);
    expect(more.textContent).toBe("More filters");
    await userEvent.click(more);
    expect(screen.getByText("Hiding student housing, income-restricted, senior (55+), possible bait")).toBeInTheDocument();
    await userEvent.click(screen.getByText("Kinds of housing"));
    const student = screen.getByRole("group", { name: "Student housing" });
    expect(within(student).getByRole("radio", { name: "Hide" })).toBeChecked();
    await userEvent.click(within(student).getByRole("radio", { name: "Either" }));
    expect(prefs().more).toEqual({ student: "either" });
  });

  test("choosing house and dogs sets filters and counts them", async () => {
    render(<Panel />);
    await userEvent.click(screen.getByRole("checkbox", { name: "House" }));
    await userEvent.click(screen.getByText(/^More filters/));
    await userEvent.click(screen.getByText("Must haves"));
    await userEvent.click(screen.getByRole("checkbox", { name: "Dogs allowed" }));
    expect(prefs().more).toEqual({ types: "house", dogs: true });
    expect(screen.getByText(/^More filters/).textContent).toBe("More filters · 1 on");
    await userEvent.click(screen.getByRole("checkbox", { name: "House" }));
    expect(prefs().more).toEqual({ dogs: true });
  });

  test("Great Britain: Rightmove's filters, and the old include boxes stay in step", async () => {
    render(<Panel source="rightmove" />);
    expect(screen.getByRole("checkbox", { name: "Semi-detached" })).toBeInTheDocument();
    await userEvent.click(screen.getByText(/^More filters/));
    await userEvent.click(screen.getByText("Must haves"));
    expect(screen.getByRole("checkbox", { name: "Garden" })).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "Dogs allowed" })).toBeNull();
    await userEvent.click(screen.getByRole("checkbox", { name: "Flat" }));
    expect(prefs()).toMatchObject({ propertyType: "flats", includeShared: false, includeRetirement: false, more: { propertyTypes: "flat" } });
  });

  test("the price fields say the source's money, and a week where rent is quoted by the week", async () => {
    const { unmount } = render(<Panel />);
    expect(screen.getByText("Rent, £ per month")).toBeInTheDocument(); // the test locale is British
    unmount();
    // New Zealand (homes.co.nz): dollars a week; bathrooms and floor area among the filters, no type pills
    const nz = render(<Panel source="homesnz" />);
    expect(screen.getByText("Rent, $ per week")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox", { name: "House" })).toBeNull();
    await userEvent.click(screen.getByText(/^More filters/));
    await userEvent.click(screen.getByText("Size"));
    expect(screen.getByLabelText("Bathrooms, at least")).toBeInTheDocument();
    expect(screen.getByLabelText("Floor area, at least")).toBeInTheDocument();
    nz.unmount();
    useApp.setState({ search: { ...useApp.getState().search, prefs: { ...DEFAULT_PREFS, channel: "buy" } } });
    render(<Panel source="homesnz" />);
    expect(screen.getByText("Price, $")).toBeInTheDocument();
  });

  test("every control is a real control with a name", () => {
    render(<Panel />);
    for (const e of entriesFor("redfin", "rent")) if (e.kind === "category") expect(screen.getAllByRole("group", { name: e.label, hidden: true })).toHaveLength(1);
  });
});

describe("chips and notes", () => {
  test("chips list what's set beyond the defaults, and remove it", async () => {
    useApp.getState().setPrefs({ more: { dogs: true, student: "only" } });
    render(<FilterChips prefs={prefs()} source="redfin" channel="rent" />);
    expect(screen.getAllByRole("button", { name: /^Remove filter/ }).map((b) => b.getAttribute("aria-label"))).toEqual(["Remove filter: Dogs allowed", "Remove filter: Only student housing"]);
    await userEvent.click(screen.getByRole("button", { name: "Remove filter: Only student housing" }));
    expect(prefs().more).toEqual({ dogs: true });
  });

  test("two chips or more: Clear all takes them away (not bedrooms or price), with Undo", async () => {
    useApp.getState().setPrefs({ minBeds: 3, more: { dogs: true, student: "only" } });
    render(<FilterChips prefs={prefs()} source="redfin" channel="rent" />);
    await userEvent.click(screen.getByRole("button", { name: "Clear all" }));
    expect([prefs().more, prefs().minBeds]).toEqual([{}, 3]);
    await useApp.getState().notice!.undo!();
    expect(prefs().more).toEqual({ dogs: true, student: "only" });
  });

  test("hidden homes are said, with a way to show them", async () => {
    render(<FilterNotes prefs={prefs()} source="redfin" channel="rent" without={{ student: 10, incomeRestricted: 2, dogs: 4 }} count={5} ready />);
    expect(screen.getByText(/12 student housing or income-restricted homes are hidden here/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show them" }));
    expect(prefs().more).toMatchObject({ student: "either", incomeRestricted: "either" });
  });

  test("nothing left: the filter that would bring most back", async () => {
    useApp.getState().setPrefs({ more: { dogs: true, wholeHouse: true } });
    render(<FilterNotes prefs={prefs()} source="redfin" channel="rent" without={{ dogs: 4, wholeHouse: 41 }} count={0} ready unchecked={["dogs"]} lookupsLeft={3} />);
    expect(screen.getByText("Whole house only").closest("p")!.textContent).toMatch(/there would be 41 homes here/);
    expect(screen.getByText(/couldn’t be checked for dogs allowed/)).toBeInTheDocument();
    expect(screen.getByText(/A few more new lookups left this visit \(3\)/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove that filter" }));
    expect(prefs().more).toEqual({ dogs: true });
  });

  test("section summaries", () => {
    const kinds = entriesFor("redfin", "rent").filter((e) => e.section === "kinds");
    expect(sectionSummary(kinds, { student: "only", senior: "hide" }, "rent")).toBe("Hiding senior (55+) · Only student housing");
  });
});

describe("review fixes", () => {
  test("choosing House puts Whole house only right under the type pills", async () => {
    render(<Panel />);
    expect(screen.getByRole("checkbox", { name: "Whole house only" }).closest(".filter-section")).not.toBeNull(); // under Size, until House is chosen
    await userEvent.click(screen.getByRole("checkbox", { name: "House" }));
    const whole = screen.getByRole("checkbox", { name: "Whole house only" });
    expect(whole.closest(".filter-section")).toBeNull(); // right under the pills, not inside a section
    expect(screen.getAllByRole("checkbox", { name: "Whole house only" })).toHaveLength(1);
    await userEvent.click(whole);
    expect(prefs().more).toEqual({ types: "house", wholeHouse: true });
  });

  test("the defaults are said before More filters is opened", () => {
    render(<Panel />);
    expect(screen.getByText("Hiding student housing, income-restricted, senior (55+), possible bait homes")).toBeInTheDocument();
  });
});

describe("what the defaults hide, in one line", () => {
  test("says homes once, even when the last kind already ends in it", () => {
    expect(hidingLine(["House shares", "Retirement homes"])).toBe("Hiding house shares, retirement homes");
    expect(hidingLine(["Student housing", "Possible bait"])).toBe("Hiding student housing, possible bait homes");
    expect(hidingLine([])).toBe("");
  });
});

describe("clearing the filters, with a way back", () => {
  test("Clear filters puts every choice back to the defaults, keeps rent or buy, and Undo restores them", async () => {
    const u = userEvent.setup();
    useApp.setState({ search: { ...useApp.getState().search, prefs: { ...DEFAULT_PREFS, channel: "rent", minBeds: 2, maxPrice: 1500, more: { pets: true } } } });
    render(<FilterPanel prefs={useApp.getState().search.prefs} source="redfin" />);
    await u.click(screen.getByRole("button", { name: "Clear filters" }));
    const p = useApp.getState().search.prefs;
    expect([p.channel, p.minBeds, p.maxPrice, p.more]).toEqual(["rent", undefined, undefined, {}]);
    expect(useApp.getState().notice?.text).toBe("Filters cleared.");
    await useApp.getState().notice!.undo!();
    const back = useApp.getState().search.prefs;
    expect([back.minBeds, back.maxPrice, back.more]).toEqual([2, 1500, { pets: true }]);
    expect(useApp.getState().notice).toBeNull();
  });

  test("nothing set, nothing to clear", () => {
    render(<FilterPanel prefs={{ ...DEFAULT_PREFS, channel: "rent" }} source="redfin" />);
    expect(screen.queryByRole("button", { name: "Clear filters" })).not.toBeInTheDocument();
  });
});
