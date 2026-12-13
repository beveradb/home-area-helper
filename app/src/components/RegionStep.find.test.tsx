import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test, vi } from "vitest";
import type { RegionEntry } from "../data/region";
import { useApp } from "../state/store";
import { FIND_FROM, matchGroups, RegionStep } from "./RegionStep";

const entry = (id: string, name: string): RegionEntry => ({ id, name, version: "v", path: `${id}/v`, bbox: [-10, 40, 10, 60] });
// the countries the site had on 2026-12-13, enough for the box to show
const countries = [
  entry("gb", "Great Britain"),
  entry("nl", "Netherlands"),
  entry("nz", "New Zealand"),
  entry("ie", "Ireland"),
  entry("nir", "Northern Ireland"),
  entry("no", "Norway"),
  entry("be", "Belgium"),
  entry("de", "Germany"),
  entry("fr", "France"),
  entry("es", "Spain"),
];
const states = ["South Carolina:sc", "Texas:tx", "Ohio:oh", "Utah:ut", "Iowa:ia", "Maine:me", "Idaho:id", "Kansas:ks", "Nevada:nv", "Oregon:or", "Kentucky:ky"].map((s) => {
  const [name, code] = s.split(":");
  return entry(`us-${code}`, name);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("finding a country in a long list", () => {
  test("by name, by the line under it, or by one of its regions", () => {
    const groups = [...countries.map((r) => ({ country: null, regions: [r] })), { country: "us", regions: states }];
    const names = (typed: string) => matchGroups(groups, typed).map((g) => g.country ?? g.regions[0].name);
    expect(names("ger")).toEqual(["Germany"]);
    expect(names("ireland")).toEqual(["Ireland", "Northern Ireland"]);
    expect(names("england")).toEqual(["Great Britain"]); // "England, Scotland and Wales"
    expect(names("united")).toEqual(["us"]);
    expect(names("texas")).toEqual(["us"]);
    expect(names("")).toHaveLength(groups.length);
  });

  test("the box shows once there are many countries; Enter on a region's name opens its country, narrowed to it", async () => {
    expect(countries.length + 1).toBeGreaterThanOrEqual(FIND_FROM);
    const u = userEvent.setup();
    const chooseRegion = vi.fn(async () => undefined);
    useApp.setState({ manifest: null, regionId: null, regions: [...countries, ...states], regionAsk: { from: "first", view: "search" }, regionLevel: null, chooseRegion });
    render(<RegionStep />);
    const box = screen.getByRole("textbox", { name: "Find a country" });
    await u.type(box, "spa");
    expect(screen.getAllByRole("button", { name: /Spain/ })).toHaveLength(1);
    expect(screen.queryByRole("button", { name: /Germany/ })).not.toBeInTheDocument();
    await u.clear(box);
    await u.type(box, "zz");
    expect(screen.getByRole("status")).toHaveTextContent("No map of “zz” yet.");
    await u.clear(box);
    // one state by that name: straight there
    await u.type(box, "texas{Enter}");
    expect(chooseRegion).toHaveBeenCalledWith("us-tx");
    // several ("k" starts Kansas and Kentucky, and no country or its line): the country, with what was typed in its own box
    await u.clear(box);
    await u.type(box, "k{Enter}");
    expect(await screen.findByRole("heading", { name: "Where in the United States?" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Find a state" })).toHaveValue("k");
    expect(screen.getAllByRole("button", { name: /Kansas|Kentucky|Texas/ }).map((b) => b.textContent)).toEqual(["Kansas", "Kentucky"]);
  });
});
