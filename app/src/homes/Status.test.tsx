import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import type { HomesState, Status } from "./controller";
import { HomesStatus, reportable, statusWords } from "./Status";
import type { Listing } from "./types";

const home = (id: string): Listing => ({ id, lat: 32.75, lon: -79.95, url: `https://www.redfin.com/${id}`, source: "redfin" });
const homes = (n: number) => Array.from({ length: n }, (_, i) => home(`h${i}`));
const state = (status: Status, inView = 0, more: Partial<HomesState> = {}): HomesState => ({ status, homes: homes(Math.max(inView, 3)), inView: homes(inView), truncated: false, incomplete: false, attribution: null, ...more });

const view = (s: HomesState, onRetry = () => undefined) => (
  <HomesStatus words={statusWords(s, { checking: false, challenge: false, channel: "buy", channels: ["buy", "rent"], hasPortals: false })} credit={null} onRetry={onRetry} />
);
const live = () => screen.getByRole("status").textContent;
const shown = () => document.querySelector(".homes-title")!.textContent;

test("the count is on show outside the live region, which is polite", () => {
  render(view(state({ kind: "ready" }, 3)));
  expect(shown()).toBe("3 homes in view");
  expect(screen.getByRole("status")).toHaveAttribute("aria-live", "polite");
  expect(screen.getByRole("status").contains(document.querySelector(".homes-title"))).toBe(false);
  expect(live()).toBe("3 homes in view");
});

test("the live text does not change when only the homes in view change", () => {
  const { rerender } = render(view(state({ kind: "ready" }, 3)));
  const node = screen.getByRole("status");
  for (const n of [2, 1, 0, 7]) {
    rerender(view(state({ kind: "ready" }, n))); // panning over homes already held
    expect(live()).toBe("3 homes in view");
  }
  expect(shown()).toBe("7 homes in view"); // what is on show keeps up
  expect(screen.getByRole("status")).toBe(node); // the same region, not a new one
});

test("the count is said once per load that settles, and not while a move is being fetched", () => {
  const { rerender } = render(view(state({ kind: "loading", more: false })));
  expect(live()).toBe("Finding homes…");
  rerender(view(state({ kind: "loading", more: true }, 2)));
  expect(shown()).toBe("2 homes so far…");
  expect(live()).toBe("Finding homes…");
  rerender(view(state({ kind: "ready" }, 4)));
  expect(live()).toBe("4 homes in view");
  // the map moves: a new lookup, quietly, then its count
  rerender(view(state({ kind: "ready" }, 1)));
  rerender(view(state({ kind: "loading", more: false }, 1)));
  rerender(view(state({ kind: "loading", more: true }, 5)));
  expect(live()).toBe("4 homes in view");
  rerender(view(state({ kind: "ready" }, 6, { truncated: true })));
  expect(live()).toBe("6 homes in viewShowing some of the homes here. Zoom in to see them all.");
  rerender(view(state({ kind: "loading", more: false }, 6)));
  rerender(view(state({ kind: "ready" }, 0)));
  expect(live()).toBe("No homes listed here right now" + "Try a wider price range, homes to rent, or move the map.");
});

test("a change of state is said: zoom in, unavailable, offline, the limit and its end", async () => {
  const retry = vi.fn();
  const { rerender } = render(view(state({ kind: "ready" }, 3), retry));
  rerender(view(state({ kind: "zoom", fitsArea: true, centre: [0, 0], zoomBy: 1 }), retry));
  expect(live()).toContain("Zoom in to see homes");
  rerender(view(state({ kind: "unavailable" }), retry));
  expect(live()).toContain("Homes aren’t available right now");
  rerender(view(state({ kind: "offline" }), retry));
  expect(live()).toContain("You’re offline");
  rerender(view(state({ kind: "limit", until: Date.now() + 1_500_000, over: false }), retry));
  expect(live()).toContain("Try again in 25 minutes.");
  expect(screen.queryByRole("button", { name: "Try again" })).not.toBeInTheDocument();
  rerender(view(state({ kind: "limit", until: null, over: true }), retry));
  expect(live()).toContain("You can try again now.");
  expect(shown()).toBe("You’ve looked up a lot of homes");
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  expect(retry).toHaveBeenCalledTimes(1);
});

test("with filters on and nothing left, the hint says to loosen the filters", () => {
  const words = statusWords(state({ kind: "ready" }, 0), { checking: false, challenge: false, channel: "rent", channels: ["buy", "rent"], hasPortals: false, filtered: true });
  expect(words.detail).toBe("Try fewer filters, a wider price range, or move the map.");
});

test("Report a problem is offered where homes break: none came back, or the person check is in the way", () => {
  const w = (key: string, title = "") => ({ key, title, detail: null, canRetry: false, busy: false });
  expect(reportable(w("ready", "No homes listed here right now"))).toBe(true);
  expect(reportable(w("check"))).toBe(true);
  expect(reportable(w("challenge"))).toBe(true);
  expect(reportable(w("ready", "12 homes in view"))).toBe(false);
  expect(reportable(w("loading"))).toBe(false);
  expect(reportable(w("unavailable"))).toBe(false); // HomesFallback has its own
});
