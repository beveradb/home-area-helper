import { render } from "@testing-library/react";
import { expect, test } from "vitest";
import { Flag } from "./Flag";

test("each region has its flag, 3:2 and hidden from screen readers; an unknown region has none", () => {
  for (const region of ["gb", "us-sc"]) {
    const { container, unmount } = render(<Flag region={region} width={36} />);
    const svg = container.querySelector("svg.flag")!;
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    expect([svg.getAttribute("width"), svg.getAttribute("height")]).toEqual(["36", "24"]);
    unmount();
  }
  expect(render(<Flag region="xx" />).container.innerHTML).toBe("");
});

test("two Union Flags on one page don't share clip paths", () => {
  const { container } = render(
    <>
      <Flag region="gb" />
      <Flag region="gb" />
    </>,
  );
  const ids = [...container.querySelectorAll("clipPath")].map((c) => c.id);
  expect(new Set(ids).size).toBe(ids.length);
});
