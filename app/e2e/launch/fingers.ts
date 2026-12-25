import type { Page, TestInfo } from "@playwright/test";

/**
 * On the phones, press with a finger: every click() becomes a tap(). It is what a phone's owner does,
 * and headless WebKit's mouse can't be trusted: on 2026-12-25 its clicks landed at (-979, 1522) while
 * taps at the same spot worked, so 33 iPhone journeys "failed" on a site that was fine.
 */
export function fingers(page: Page, info: TestInfo) {
  const proto = Object.getPrototypeOf(page.locator("body")) as { click: unknown; tap: unknown; mouse?: unknown };
  proto.mouse ??= proto.click;
  proto.click = info.project.use.hasTouch ? proto.tap : proto.mouse;
}
