import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { loadMap, MapUnavailable } from "./lazy";

test("when the map's code doesn't arrive, the map's place says so and offers a reload, instead of failing the app", async () => {
  const err = vi.spyOn(console, "error").mockImplementation(() => undefined);
  const mod = await loadMap(() => Promise.reject(new TypeError("Failed to fetch dynamically imported module")));
  expect(mod.default).toBe(MapUnavailable);
  const Map = mod.default;
  render(<Map />);
  expect(screen.getByRole("alert")).toHaveTextContent("The map didn’t load.");
  expect(screen.getByRole("button", { name: "Reload" })).toBeInTheDocument();
  err.mockRestore();
});

test("when it arrives, it is the map", async () => {
  const Real = () => null;
  expect((await loadMap(() => Promise.resolve({ default: Real }))).default).toBe(Real);
});
