# Clear and start again; a zoomable overview map that frames the USA — 2026-12-08

**Project:** home-area-helper (homearea.info)   **Branch/commit:** `feat/sess-20261208-reset-and-world-map` → main 2711273 (PR #96)   **Status:** done, live in production (app 2.32.0)

## Summary
Andrew asked for three things:
- A way to "log out" and see the site as a brand-new visitor. Pressing "All countries" still left him on the region picker without the first-visit pitch.
- A zoomable world map, because tiny countries were hard to press.
- Pressing the USA (a country split into regions) should zoom to the USA. It didn't.

He also asked for `/ux`, then `/shipit`, in `/autonomous` mode. All three changes shipped and were checked on homearea.info in a headless browser.

## What changed
- **Clear and start again** (`app/src/state/reset.ts`, `StartAgain` in `app/src/components/InfoSheet.tsx`):
  - "How this works" (the info button) ends with an "On this device" section, both before and after a region is chosen.
  - The button asks first and says what will go (the saved-search count). Focus lands on Cancel.
  - It then removes every `homearea.` and `hah_` key from localStorage and sessionStorage and opens `/`. The pitch shows again because `homearea.introSeen` has gone.
- **The USA zoom bug** (`app/src/components/OverviewMap.tsx`):
  - Alaska's westernmost Aleutians sit past the antimeridian, at x ≈ +1790, beside Russia. So `pathBounds(AK)` spanned the whole map. The USA level's frame included the apart states, so it framed the world.
  - The new `mainPath`/`frameBounds` drop any ring more than 180° of longitude from the shape's biggest ring.
- **Alaska and Hawaii as insets** at the USA level (`insetFor`):
  - They sit in the sea west of the 48 states, Alaska above Hawaii, each in a hairline `.overview-inset` frame.
  - The level's view includes them.
- **Zoom on the overview map:**
  - The wheel uses a native non-passive listener. Pinch uses two pointers. A drag pans once zoomed.
  - There are 44 px +/− buttons (`.overview-zoom`, `tabIndex -1`, like the map's "All countries").
  - Zoom runs from the level's own view to `MAX_ZOOM` = 16× closer. Pure helpers: `toMap`, `within`, `zoomView`.
  - A drag's closing click is swallowed. At the unzoomed view nothing pans, so a shaky press still chooses.
  - A new level resets the zoom in a layout effect, so there is no flash, and eases from the view that was on screen.
- **Changes from the local review**, by a `feature-dev:code-reviewer` agent:
  - Pointers: main button only, a stale mouse pointer is dropped, `setPointerCapture` is wrapped in try/catch, and pointers are cleaned up on `lostpointercapture` and `pointerleave`.
  - `setZ` updates `live.current` at once, so pinch steps between renders aren't lost.
- New `minus` icon.
- Tests:
  - `reset.test.ts` and `StartAgain.test.tsx`.
  - Overview helper tests: antimeridian, insets, zoom, pan, `toMap`.
  - Three e2e tests in `region.spec.ts`: zoom by buttons and wheel, a drag isn't a choice, a shaky press chooses, and the clear-and-start-again flow.
  - Totals: 82 engine + 544 app unit tests, 52 Playwright.
- Docs:
  - `DESIGN.md`: the overview map paragraph covers zoom and insets; the pitch paragraph names Clear and start again.
  - `docs/DATA.md`: Alaska and Hawaii are now on the map's second level.
- Version: app 2.31.0 → 2.32.0.

## Decisions & rationale
- **The reset lives in "How this works", not the header.** It is reachable from every screen, it's a rare action, and the header is already full. It takes two presses because saved searches can't be brought back.
- **Every key with our prefixes is cleared, the 2019 app's `hah_` saves included.** "Brand new user" means everything. Other sites' keys on the origin are left alone.
- **The zoom buttons are for a pointer only**, consistent with the map being `aria-hidden`. The list beside it is the keyboard's route.
- **`MAX_ZOOM` is 16.** The Natural Earth outlines are stored at 0.1° and look jagged closer than that.
- **Zoom resets on a window resize.** The level's frame depends on the pane's shape.
- **Merged without waiting for the CodeRabbit bot.** It hasn't commented on any recent PR here (#82, #85, #89, #96).

## Learnings / gotchas
- **Pushing from the Bash tool runs as the work GitHub account** (`abeveridge_life360`, a 403), because direnv isn't loaded. Use this:
  `export GH_TOKEN=$(gh auth token --user beveradb)` and
  `git -c credential.helper= -c credential.helper='!gh auth git-credential' push`.
  It is also saved in memory.
- **Overview shapes that cross the antimeridian break any bounding box.** Use `frameBounds`, not `pathBounds`, for anything that frames a view.
- **The wheel listener must attach after the svg mounts.** The svg renders only once `data && view` exist, and `view` comes from `useEased`'s state, a render later than `data`.
- **There's no deploy job in GitHub Actions.** Cloudflare Pages deploys from the repo. To check prod, wait until the new `/assets/index-*.js` contains a new string.
- **Headless checks:** a Playwright script run from inside `app/` (so `@playwright/test` resolves) with `npx vite --port 5291` serves live data from data.homearea.info. There's no need for a visible browser.

## Open threads & next steps
- Two-finger trackpad scroll zooms the map rather than panning it. This is a common map convention, but revisit it if Andrew finds it odd.
- Countries split into regions other than the USA (Canada once there are provinces, Germany by Land) will need their own insets or framing. `insetFor` only knows AK and HI.
- `overview-map.json` holds France and Spain shapes, drawn as land until those regions publish.

## Related docs
- `DESIGN.md`: "The region question" and the first-visit pitch paragraph.
- `docs/ADDING-A-REGION.md`: the overview map, for new countries.
- `docs/sessions/2026-Q4/2026-12-08-countries-overnight.md`, `2026-12-08-us-states.md`
