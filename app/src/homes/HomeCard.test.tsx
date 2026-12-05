import { render, screen } from "@testing-library/react";
import { describe, expect, test } from "vitest";
import { t } from "../words";
import { HomeCard } from "./ListingsSheet";
import type { Listing } from "./types";

const home = (o: Partial<Listing> = {}): Listing => ({ id: "redfin:1", lat: 30.26, lon: -97.73, url: "https://www.redfin.com/x", source: "redfin", price: 818, pricePeriod: "month", beds: 1, address: "463 Navasota St", ...o });

describe("a home's card", () => {
  test("a possible bait listing says why, in warning text, above its link", () => {
    render(<HomeCard home={home({ tags: ["bait", "flat"], extra: { bait: { copies: 396, copiesNotFound: 0.9, notFound: true } } })} w={t("en-US")} spot={null} onClose={() => {}} onStep={() => {}} />);
    const warning = screen.getByText(/^This may be a bait listing\./);
    expect(warning).toHaveClass("hint", "warn");
    expect(warning).toHaveTextContent("The same words advertise 396 addresses, and 9 in 10 of them aren’t real addresses.");
    expect(screen.getByRole("link", { name: /View on Redfin/ })).toBeInTheDocument();
  });

  test("any other home has no warning", () => {
    render(<HomeCard home={home({ tags: ["house", "wholeHouse"] })} w={t("en-US")} spot={null} onClose={() => {}} onStep={() => {}} />);
    expect(screen.queryByText(/bait/)).toBeNull();
  });
});
