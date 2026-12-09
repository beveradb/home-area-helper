import { describe, expect, it, vi } from "vitest";
import { clearAndStartAgain, clearOurs } from "./reset";

describe("clear and start again", () => {
  it("removes only this site's keys, the 2019 app's included", () => {
    localStorage.clear();
    for (const k of ["homearea.region", "homearea.saved.v2", "homearea.introSeen", "hah_saved_searches"]) localStorage.setItem(k, "1");
    localStorage.setItem("someone.else", "keep");
    expect(clearOurs(localStorage)).toBe(4);
    expect(localStorage.length).toBe(1);
    expect(localStorage.getItem("someone.else")).toBe("keep");
  });

  it("clears both stores and goes to the bare site, so the search in the address goes too", () => {
    localStorage.setItem("homearea.introSeen", "1");
    sessionStorage.setItem("homearea.x", "1");
    const go = vi.fn();
    clearAndStartAgain(go);
    expect(localStorage.getItem("homearea.introSeen")).toBeNull();
    expect(sessionStorage.getItem("homearea.x")).toBeNull();
    expect(go).toHaveBeenCalledWith("/");
  });

  it("still starts again when storage is blocked", () => {
    const spy = vi.spyOn(Storage.prototype, "key").mockImplementation(() => {
      throw new Error("blocked");
    });
    const go = vi.fn();
    clearAndStartAgain(go);
    expect(go).toHaveBeenCalledWith("/");
    spy.mockRestore();
  });
});
