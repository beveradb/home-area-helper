import type { PointFacts, RegionManifest } from "@homearea/engine";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, expect, test, vi } from "vitest";

vi.mock("../worker/client", () => ({ engineWorker: () => ({ init: vi.fn(), run: vi.fn(), areaWalkability: vi.fn(), explain: vi.fn() }) }));

import { useApp } from "../state/store";
import { newTarget, noFilters } from "../state/types";
import { CheckSheet } from "./CheckSheet";

const manifest = {
  id: "gb",
  units: "imperial",
  modes: { cycle: { label: "Cycle", enabled: true } },
  zones: { indicators: [{ id: "overall", label: "Overall deprivation", nations: {} }], nations: {} },
} as unknown as RegionManifest;

const facts: PointFacts = {
  at: [-1.6, 53.8],
  inResult: false,
  combine: "all",
  targets: [{ label: "Leeds station", ok: false, modes: [{ mode: "cycle", limitMin: 20, minutes: 26 }] }],
  extent: null,
  zone: { name: "x", nat: "E", deciles: { overall: 7 } },
  walkability: null,
  filters: { deprivation: { overall: 6 } },
};

beforeEach(() =>
  useApp.setState({
    manifest,
    search: { targets: [{ ...newTarget(), label: "Leeds station", at: [-1.54, 53.79], modes: { cycle: 20 } }], combine: "all", area: null, filters: { ...noFilters(), deprivation: { overall: 6 } }, prefs: {} as never },
    geocoder: { search: async () => [] } as never,
  }),
);

test("before a spot is chosen it asks for one", () => {
  useApp.setState({ check: null });
  render(<CheckSheet manifest={manifest} onClose={() => undefined} />);
  expect(screen.getByRole("heading", { name: "Check a place" })).toBeInTheDocument();
  expect(screen.getByRole("combobox", { name: "Look up an address or place" })).toBeInTheDocument();
});

test("a checked spot: its name, the verdict, misses first, read out as missed or met; Done clears the pin", async () => {
  const u = userEvent.setup();
  const onClose = vi.fn();
  useApp.setState({ check: { at: facts.at, place: "Near Headingley", facts } });
  render(<CheckSheet manifest={manifest} onClose={onClose} />);
  expect(screen.getByRole("heading", { name: "Why not here?" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Near Headingley" })).toBeInTheDocument();
  expect(screen.getByText("It misses one thing:")).toBeInTheDocument();
  const rows = screen.getAllByRole("listitem");
  expect(rows[0]).toHaveTextContent("Missed: 26 min by bike to Leeds station, over your 20");
  expect(rows[1]).toHaveTextContent(/^Met: Overall deprivation: 7 out of 10/);
  await u.click(screen.getByRole("button", { name: "Done" }));
  expect(useApp.getState().check).toBeNull();
  expect(onClose).toHaveBeenCalled();
});

test("while it's worked out, and when it can't be", () => {
  useApp.setState({ check: { at: facts.at, facts: null } });
  const { unmount } = render(<CheckSheet manifest={manifest} onClose={() => undefined} />);
  expect(screen.getByRole("heading", { name: "Checking this spot" })).toBeInTheDocument();
  expect(screen.getByText("Working it out…")).toBeInTheDocument();
  unmount();
  useApp.setState({ check: { at: facts.at, facts: null, error: "Couldn’t check that spot. Try again." } });
  render(<CheckSheet manifest={manifest} onClose={() => undefined} />);
  expect(screen.getByText("Couldn’t check that spot. Try again.")).toBeInTheDocument();
});
