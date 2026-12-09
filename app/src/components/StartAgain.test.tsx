import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { useApp } from "../state/store";
import { StartAgain } from "./InfoSheet";

describe("On this device: clear and start again", () => {
  it("asks first, saying what will go, with the keyboard on Cancel; Cancel changes nothing", () => {
    useApp.setState({ saved: [{}, {}] as never });
    localStorage.setItem("homearea.introSeen", "1");
    const go = vi.fn();
    render(<StartAgain go={go} />);
    fireEvent.click(screen.getByRole("button", { name: "Clear and start again" }));
    expect(screen.getByText(/Your 2 saved searches and everything else/)).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Clear and start again" }));
    expect(localStorage.getItem("homearea.introSeen")).toBe("1");
    expect(go).not.toHaveBeenCalled();
  });

  it("clears what this site keeps and opens the site at its start", () => {
    useApp.setState({ saved: [] });
    localStorage.setItem("homearea.introSeen", "1");
    const go = vi.fn();
    render(<StartAgain go={go} />);
    fireEvent.click(screen.getByRole("button", { name: "Clear and start again" }));
    expect(screen.getByText(/^Everything this site keeps/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Clear everything" }));
    expect(localStorage.getItem("homearea.introSeen")).toBeNull();
    expect(go).toHaveBeenCalledWith("/");
  });
});
