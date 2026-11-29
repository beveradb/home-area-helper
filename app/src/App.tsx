import { useEffect, useMemo } from "react";
import { About } from "./components/About";
import { Results } from "./components/Results";
import { Neighbourhood } from "./components/Neighbourhood";
import { Saved } from "./components/Saved";
import { SearchArea } from "./components/SearchArea";
import { TargetCard } from "./components/TargetCard";
import { MapView } from "./map/MapView";
import { canRun, toQuery, useApp } from "./state/store";

export function App() {
  const init = useApp((s) => s.init);
  const manifest = useApp((s) => s.manifest);
  const regionError = useApp((s) => s.regionError);
  const search = useApp((s) => s.search);
  const status = useApp((s) => s.status);
  const autoRun = useApp((s) => s.autoRun);
  const resultFor = useApp((s) => s.resultFor);
  const run = useApp((s) => s.run);
  const addTarget = useApp((s) => s.addTarget);
  const setCombine = useApp((s) => s.setCombine);
  const clear = useApp((s) => s.clear);
  const notice = useApp((s) => s.notice);
  const dismissNotice = useApp((s) => s.dismissNotice);

  useEffect(() => {
    void init();
  }, [init]);

  const queryKey = useMemo(() => JSON.stringify(toQuery(search)), [search]);
  const ready = canRun(search);
  const stale = resultFor !== null && resultFor !== queryKey;

  // After the first search, keep the map in step with the form (debounced).
  useEffect(() => {
    if (!autoRun || !stale || !ready) return;
    const h = setTimeout(() => void run(), 350);
    return () => clearTimeout(h);
  }, [autoRun, stale, ready, queryKey, run]);

  return (
    <div className="shell">
      <aside className="panel">
        <header className="brand">
          <h1>Home Area Helper</h1>
          <p>Find where to live by commute, walkability and neighbourhood (any mix of them), then search those areas for homes.</p>
        </header>

        {notice && (
          <div className="notice" role="status">
            <p>{notice}</p>
            <button className="icon-btn small" onClick={dismissNotice} aria-label="Dismiss">
              ×
            </button>
          </div>
        )}

        {regionError && <p className="error">{regionError}</p>}
        {!manifest && !regionError && <p className="hint">Loading map data…</p>}

        {manifest && (
          <>
            {search.targets.map((t, i) => (
              <TargetCard key={t.id} target={t} index={i} manifest={manifest} canRemove={search.targets.length > 1} />
            ))}
            <div className="target-actions">
              <button className="btn ghost" onClick={addTarget}>
                Add another place
              </button>
              {search.targets.length > 1 && (
                <div className="seg" role="radiogroup" aria-label="Combine places">
                  <button role="radio" aria-checked={search.combine === "all"} className={search.combine === "all" ? "on" : ""} onClick={() => setCombine("all")}>
                    Near all of them
                  </button>
                  <button role="radio" aria-checked={search.combine === "any"} className={search.combine === "any" ? "on" : ""} onClick={() => setCombine("any")}>
                    Near any of them
                  </button>
                </div>
              )}
            </div>
            <SearchArea />
            <Neighbourhood manifest={manifest} />
            <div className="run-row">
              <button className="btn primary" disabled={!ready || status === "running"} onClick={() => void run()}>
                {status === "running" ? "Working it out…" : stale || !resultFor ? "Show where I could live" : "Up to date"}
              </button>
              {(resultFor || search.area || search.targets.some((t) => t.label)) && (
                <button className="btn ghost" onClick={clear}>
                  Start again
                </button>
              )}
            </div>
            <Results />
            <Saved />
            <About />
          </>
        )}
      </aside>
      <main className="map-wrap">
        <MapView />
        {status === "running" && <div className="map-busy" aria-hidden />}
      </main>
    </div>
  );
}
