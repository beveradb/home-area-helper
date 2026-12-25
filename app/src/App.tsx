import { lazy, Suspense, useEffect, useMemo, useRef } from "react";
import { AreaEditor } from "./components/AreaEditor";
import { AreasView } from "./components/AreasView";
import { Chips } from "./components/Chips";
import { CommuteEditor } from "./components/CommuteEditor";
import { HomesSheet } from "./components/HomesSheet";
import { CheckSheet } from "./components/CheckSheet";
import { Flag } from "./components/Flag";
import { Icon } from "./components/Icon";
import { AboutSheet, InfoSheet } from "./components/InfoSheet";
import { MethodSheetFrom } from "./components/MethodSheet";
import { NeighbourhoodEditor } from "./components/NeighbourhoodEditor";
import { SavedView } from "./components/SavedView";
import { SearchSummary } from "./components/SearchSummary";
import { Sheet } from "./components/Sheet";
import { StepFlow } from "./components/StepFlow";
import { TabBar } from "./components/TabBar";
import { WhySheet } from "./components/WhySheet";
import { RegionStep } from "./components/RegionStep";
import { OverviewMap } from "./components/OverviewMap";
import { CitiesView } from "./cities/CitiesView";
import { useCities } from "./cities/state";
import { isCitiesPath, regionFromPath } from "./data/region";
import { loadMap } from "./map/lazy";
import { decodeSearch, linkRegion } from "./state/url";
import { earlyRegion, canRun, isPending, readyToRun, stepCount, toQuery, useApp, useWords } from "./state/store";
import NAMES from "./seo/names.json";
import { cap } from "./words";
import { track } from "./analytics";
import { FeedbackFrom } from "./feedback/FeedbackFrom";

// Homes on the map (and everything it needs: the listings client, Turnstile, the clipper) is
// fetched only when someone opens Homes in a region that has listings.
const ListingsSheet = lazy(() => import("./homes/ListingsSheet"));
// The map (MapLibre, the basemap style, pmtiles) is its own chunk, fetched as the app starts: the
// questions beside it don't wait for it, so the first screen is ready sooner (docs/ANALYTICS.md).
const mapChunk = loadMap();
const MapView = lazy(() => mapChunk);

function Sheets() {
  const sheet = useApp((s) => s.sheet);
  const manifest = useApp((s) => s.manifest);
  const targets = useApp((s) => s.search.targets);
  const openSheet = useApp((s) => s.openSheet);
  const w = useWords();
  const close = () => openSheet(null);
  // before a region is chosen the info button still answers: what the site is
  if (sheet?.kind === "info" && !manifest) return <AboutSheet onClose={close} />;
  // the feedback form works with or without a region
  if (sheet?.kind === "feedback") return <FeedbackFrom sheet={sheet} />;
  if (!sheet || !manifest) return null;
  if (sheet.kind === "homes")
    return manifest.listings ? (
      <Suspense fallback={null}>
        <ListingsSheet index={sheet.index} manifest={manifest} onClose={close} />
      </Suspense>
    ) : (
      <HomesSheet index={sheet.index} onClose={close} />
    );
  if (sheet.kind === "why") return <WhySheet manifest={manifest} onClose={close} />;
  if (sheet.kind === "info") return <InfoSheet manifest={manifest} onClose={() => openSheet(sheet.back ?? null)} />;
  // closing the explainer returns to where it was opened from
  if (sheet.kind === "method") return <MethodSheetFrom sheet={sheet} manifest={manifest} />;
  if (sheet.kind === "check") return <CheckSheet manifest={manifest} onClose={close} />;
  if (sheet.kind === "neighbourhood")
    return (
      <Sheet title={cap(w.neighbourhood)} onClose={close} variant="edit">
        <NeighbourhoodEditor manifest={manifest} />
      </Sheet>
    );
  if (sheet.kind === "area")
    return (
      <Sheet
        title="Where to look"
        onClose={() => {
          // "+ Area" closed without a place: no limit, rather than a chip that limits nothing
          const { search: s, setArea } = useApp.getState();
          if (s.area?.kind === "circle" && !s.area.at && s.targets.some((t) => t.at)) setArea(null);
          close();
        }}
        variant="edit"
      >
        <AreaEditor label="Only look around this place" />
      </Sheet>
    );
  const i = targets.findIndex((t) => t.id === sheet.id);
  if (i < 0) return null;
  return (
    <Sheet title={targets[i].label ? `Getting to ${targets[i].label}` : "A place you need to get to"} onClose={close} variant="edit">
      <CommuteEditor target={targets[i]} index={i} manifest={manifest} canRemove />
    </Sheet>
  );
}

export function App() {
  const whyOpen = useApp((s) => s.sheet?.kind === "why");
  const init = useApp((s) => s.init);
  const manifest = useApp((s) => s.manifest);
  const regionError = useApp((s) => s.regionError);
  const search = useApp((s) => s.search);
  const fallbackOk = useApp((s) => s.fallbackOk);
  const status = useApp((s) => s.status);
  const resultFor = useApp((s) => s.resultFor);
  const run = useApp((s) => s.run);
  const view = useApp((s) => s.view);
  const wizard = useApp((s) => s.wizard);
  const notice = useApp((s) => s.notice);
  const dismissNotice = useApp((s) => s.dismissNotice);
  const openSheet = useApp((s) => s.openSheet);
  const hasResult = useApp((s) => !!s.result);
  const regionAsk = useApp((s) => s.regionAsk);
  const regionPending = useApp((s) => s.regionPending);
  const canChoose = useApp((s) => (s.regions?.length ?? 0) > 1);
  const askRegion = useApp((s) => s.askRegion);
  const regionName = useApp((s) => s.regions?.find((r) => r.id === s.regionId)?.name);
  const regionId = useApp((s) => s.regionId);
  const regions = useApp((s) => s.regions);
  // until its data has loaded, the region the address names (as its pre-rendered page shows it)
  const early = useApp(earlyRegion);
  const earlyName = early ? (NAMES as Record<string, string>)[early] : undefined;

  useEffect(() => {
    void init();
  }, [init]);

  // City Finder has an address of its own (/gb/cities): opened from it once the region is in, and
  // followed by the browser's Back and Forward
  const base = useApp((s) => s.regionBase);
  useEffect(() => {
    if (base && isCitiesPath(location.pathname) && !linkRegion(location.hash) && useApp.getState().view !== "cities") void useCities.getState().open({ replace: true });
  }, [base]);
  useEffect(() => {
    const follow = () => {
      const s = useApp.getState();
      const region = regionFromPath(location.pathname);
      // an entry from before the region was changed: that region's page is loaded afresh
      if (s.regionId && region && region !== s.regionId) location.reload();
      else if (isCitiesPath(location.pathname)) void useCities.getState().open({ replace: true });
      else if (s.view === "cities") {
        // forward to an answer, or back to the first question
        const m = s.manifest;
        const there = m && decodeSearch(location.hash, m, m.zones.indicators.map((i) => i.id));
        if (there) void s.load(there, { run: true });
        else useCities.getState().leave();
      }
    };
    addEventListener("popstate", follow);
    return () => removeEventListener("popstate", follow);
  }, []);
  // a shared link pasted into a tab already on the site: only the part after # changes, so the
  // browser doesn't load the page again (2026-12-25: nothing happened, on every browser)
  useEffect(() => {
    const pasted = () => {
      const s = useApp.getState();
      if (!/^#(s=|\{|%7b)/i.test(location.hash) || s.view === "cities") return; // towns: `follow` has it
      const m = s.manifest;
      const link = m && decodeSearch(location.hash, m, m.zones.indicators.map((i) => i.id));
      const region = linkRegion(location.hash) ?? (link ? "gb" : null); // a link that names none is Great Britain's
      // another region's, a 2019 link, or the region still loading: start from the address
      if (!link || (region && region !== s.regionId)) return location.reload();
      // Back and Forward come here too: to the search already on screen there's nothing to do
      if (JSON.stringify(toQuery(link)) === JSON.stringify(toQuery(s.search))) return;
      track("link-opened", s.regionId);
      void s.load(link, { run: true, undoable: true });
    };
    addEventListener("hashchange", pasted);
    return () => removeEventListener("hashchange", pasted);
  }, []);

  const queryKey = useMemo(() => JSON.stringify(toQuery(search)), [search]);
  const ready = readyToRun(search, fallbackOk);

  // No run button: the map follows the search as soon as it can be answered (debounced).
  useEffect(() => {
    if (!manifest || !ready || resultFor === queryKey) return;
    const h = setTimeout(() => void run(), 350);
    return () => clearTimeout(h);
  }, [manifest, ready, queryKey, resultFor, run]);

  // A search that can no longer run (its last place was removed) shouldn't leave a stale answer up.
  useEffect(() => {
    if (!canRun(search) && hasResult) useApp.setState({ result: null, resultFor: null, status: "idle", areaNames: {}, areaWalk: null, selectedArea: null });
  }, [search, hasResult]);

  // each screen starts at its top (the panel scrolls on desktop, the page on phones)
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    panel.current?.scrollTo?.(0, 0);
    window.scrollTo?.(0, 0);
  }, [view, wizard.step, wizard.active, regionAsk]);

  const pending = useApp(isPending);
  const busy = pending || status === "running";
  const asking = !!regionAsk && view === "search";
  const inWizard = wizard.active && view === "search";
  const count = stepCount({ wizard, view, regionAsk });
  // on a phone the map joins the questions once it has something to show
  const live = view === "search" && !asking && (wizard.active ? wizard.step > 1 : true) && (hasResult || busy);
  // back: to the question before, which on the first of the three is "Where are you looking?" when it was asked
  const back = view === "cities" ? () => useCities.getState().leave() : !inWizard || asking ? null : wizard.step > 1 ? () => useApp.getState().wizardGo(wizard.step === 3 ? 2 : 1) : wizard.region && canChoose ? askRegion : null;
  return (
    <div className="shell" data-view={view} data-live={live ? "1" : undefined}>
      <header className="top" data-back={back ? "1" : undefined}>
        {back && (
          <button className="icon-btn back" onClick={back} aria-label="Back">
            <Icon name="back" />
          </button>
        )}
        <h1>Home Area Helper</h1>
        {/* which region this is, on every screen, and the way to another (it used to hide in "How this works") */}
        {canChoose && manifest && regionName && !asking ? (
          <button className="region-pill" onClick={askRegion} aria-label={`Showing ${regionName}. Change where you’re looking`}>
            {regionId && <Flag region={regionId} width={21} />}
            <span>{regionName}</span>
            <Icon name="down" size={18} />
          </button>
        ) : (
          early &&
          earlyName &&
          !asking && (
            // the same pill, drawn before the list of regions it opens has loaded
            <button className="region-pill" onClick={() => canChoose && askRegion()} aria-label={`Showing ${earlyName}. Change where you’re looking`}>
              <Flag region={early} width={21} />
              <span>{earlyName}</span>
              <Icon name="down" size={18} />
            </button>
          )
        )}
        <button className="icon-btn" onClick={() => openSheet({ kind: "info" })} aria-label="How this works">
          <Icon name="info" />
        </button>
      </header>

      {notice && (
        <div className="notice" role="status">
          <p>{notice.text}</p>
          {notice.undo && (
            <button className="btn" onClick={notice.undo}>
              Undo
            </button>
          )}
          <button className="icon-btn" onClick={dismissNotice} aria-label="Dismiss">
            <Icon name="close" />
          </button>
        </div>
      )}

      {manifest && view === "areas" && <Chips manifest={manifest} />}

      <main className="map-wrap">
        {/* under the overview the region's own map is out of reach, for the keyboard too */}
        <div inert={asking || undefined}>
          <Suspense fallback={null}>
            <MapView />
          </Suspense>
        </div>
        {/* desktop: the blank map pane beside "Where are you looking?" shows where there are maps */}
        {asking && regions && regions.length > 1 && <OverviewMap regions={regions} />}
        {busy && (
          <p className="map-status" role="status">
            Updating…
          </p>
        )}
        {/* hidden while its sheet is open, where it would only cover a layer's name */}
        {manifest && hasResult && !asking && !whyOpen && view !== "cities" && (
          <button className="map-why" onClick={() => openSheet({ kind: "why" })}>
            <Icon name="layers" size={18} /> Why these areas?
          </button>
        )}
      </main>

      <div className="panel" ref={panel}>
        {regionError && (
          <div className="card" role="alert">
            <p className="error">{regionError}</p>
            <div className="btn-row">
              <button className="btn primary" onClick={() => void init()}>
                Try again
              </button>
              {canChoose && (
                <button className="btn" onClick={askRegion}>
                  Choose somewhere else
                </button>
              )}
            </div>
          </div>
        )}
        {!manifest && !regionError && (regionPending || !inWizard) && <p className="lede">Loading map data…</p>}
        {view === "search" && wizard.active && !regionError && !regionPending && <StepFlow manifest={manifest} />}
        {asking && !wizard.active && !regionError && (
          <div className="steps">
            <RegionStep />
          </div>
        )}
        {manifest && view === "search" && !wizard.active && !asking && <SearchSummary manifest={manifest} />}
        {manifest && view === "areas" && <AreasView manifest={manifest} />}
        {manifest && view === "saved" && <SavedView />}
        {manifest && view === "cities" && <CitiesView manifest={manifest} />}
      </div>

      <TabBar />
      <Sheets />
    </div>
  );
}
