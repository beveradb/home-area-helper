import type { AreaInfo, Mode, QueryResult, RegionManifest } from "@homearea/engine";
import { CompareTowns } from "../cities/CitiesView";
import type { CityJourney } from "../cities/filter";
import { useEffect, useMemo, useRef, useState } from "react";
import { activeCriteria, buildCriteria, chipText, type Criterion, relaxed, withLevel } from "../criteria";
import { canRun, readyToRun, useApp } from "../state/store";
import { areaSize, homesIn, journeyText, listWords } from "../words";
import { Icon } from "./Icon";
import { ReportLink } from "../feedback/ReportLink";

/** Areas under this share of the biggest one are "small pockets": listed, but folded away. */
const POCKET_SHARE = 0.03;
const POCKET_KM2 = 0.08;

export function splitAreas(areas: AreaInfo[]): { main: AreaInfo[]; pockets: AreaInfo[] } {
  const floor = Math.max(POCKET_KM2, (areas[0]?.areaKm2 ?? 0) * POCKET_SHARE);
  const main = areas.filter((a, i) => i === 0 || a.areaKm2 >= floor);
  return { main, pockets: areas.filter((a) => !main.includes(a)) };
}

function AreaCard({ area, manifest }: { area: AreaInfo; manifest: RegionManifest }) {
  const name = useApp((s) => s.areaNames[area.index]) ?? "This area";
  const walk = useApp((s) => s.areaWalk?.[area.index]);
  const targets = useApp((s) => s.result?.targets) ?? [];
  const selected = useApp((s) => s.selectedArea);
  const selectArea = useApp((s) => s.selectArea);
  const openSheet = useApp((s) => s.openSheet);
  const ref = useRef<HTMLLIElement>(null);
  const isSel = selected?.index === area.index;
  useEffect(() => {
    if (isSel && selected?.from === "map") ref.current?.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  }, [isSel, selected]);
  // two fixed lines: the journey, then the neighbourhood facts (no line can end on a separator)
  // a huge area is more than one place: say which towns it takes in
  const towns = useApp((s) => s.areaTowns[area.index]);
  const facts = [
    journeyText(area, targets, manifest.locale),
    [walk != null ? `walkability ${walk}` : "", areaSize(area.areaKm2, manifest.units === "imperial")].filter(Boolean).join(" · "),
    towns?.length ? `Includes ${listWords(towns)}` : "",
  ].filter(Boolean);
  return (
    <li ref={ref} className={`area ${isSel ? "sel" : ""}`}>
      <button className="area-main" aria-pressed={isSel} onClick={() => selectArea(isSel ? null : area.index, "list")}>
        <b>{name}</b>
        <small>
          {facts.map((f) => (
            <span key={f}>{f}</span>
          ))}
        </small>
      </button>
      {/* every region has it: listings on the map, a property site, or why there are none (HomesFallback) */}
      <button className="btn primary" aria-label={homesIn(name)} onClick={() => openSheet({ kind: "homes", index: area.index })}>
        Homes
      </button>
    </li>
  );
}

/** When nothing matches: say why, and offer to loosen each neighbourhood choice in one tap. */
/**
 * Why nowhere matched, in the words the choices are made in: "Nothing near PE1 1QL fits
 * “Deprivation: best 10%” or “Income: best 10%”." (the engine's own line says "Income ≥ 10").
 */
export function emptyLine(result: Pick<QueryResult, "emptyBecause" | "emptyFilters">, criteria: Criterion[]): string | undefined {
  const named = (result.emptyFilters?.filters ?? []).map(({ id, level }) => {
    const c = criteria.find((x) => x.id === id);
    return c ? `“${chipText(c, level)}”` : null;
  });
  if (!result.emptyFilters || !named.length || named.some((n) => !n)) return result.emptyBecause;
  return `Nothing ${result.emptyFilters.where} fits ${named.join(" or ")}.`;
}

function EmptyHelp({ manifest }: { manifest: RegionManifest }) {
  const filters = useApp((s) => s.search.filters);
  const setFilters = useApp((s) => s.setFilters);
  const criteria = useMemo(() => buildCriteria(manifest), [manifest]);
  const on = activeCriteria(filters, criteria);
  if (!on.length) return null;
  return (
    <div className="btn-row">
      {on.map(({ criterion, value }) => {
        const to = relaxed(criterion, value);
        return (
          <button key={criterion.id} className="btn" onClick={() => setFilters(withLevel(filters, criterion, to))}>
            {to > 0 ? `Loosen to “${chipText(criterion, to)}”` : `Drop “${chipText(criterion, value)}”`}
          </button>
        );
      })}
    </div>
  );
}

export function AreasView({ manifest }: { manifest: RegionManifest }) {
  const status = useApp((s) => s.status);
  const result = useApp((s) => s.result);
  const error = useApp((s) => s.error);
  const search = useApp((s) => s.search);
  const base = useApp((s) => s.regionBase);
  const fallbackOk = useApp((s) => s.fallbackOk);
  const openSheet = useApp((s) => s.openSheet);
  const setView = useApp((s) => s.setView);
  const shareUrl = useApp((s) => s.shareUrl);
  const clear = useApp((s) => s.clear);
  const [copied, setCopied] = useState(false);
  const criteria = useMemo(() => buildCriteria(manifest), [manifest]);

  if (!result && status === "error" && error)
    return (
      <div className="areas" role="alert">
        <h2 className="view-title">That search didn’t work</h2>
        <p className="lede">{error}</p>
        <button className="btn primary wide" onClick={() => void useApp.getState().run()}>
          Try again
        </button>
        <button className="btn wide" onClick={() => setView("search")}>
          Change the search
        </button>
      </div>
    );
  // a place with no way to travel yet: the search waits for one, so ask for it rather than wait
  const noWay = !result && canRun(search) && !readyToRun(search, fallbackOk) ? search.targets.find((t) => t.at && !fallbackOk[t.id] && !Object.values(t.modes).some((m) => (m ?? 0) > 0)) : undefined;
  if (noWay)
    return (
      <div className="areas">
        <h2 className="view-title">How would you get to {noWay.label || "your place"}?</h2>
        <p className="lede">Choose a way to travel and how long for, and your areas appear here.</p>
        <button className="btn primary wide" onClick={() => openSheet({ kind: "target", id: noWay.id })}>
          Choose how you’d travel
        </button>
      </div>
    );
  if (!result)
    return (
      <div className="areas">
        <h2 className="view-title">{canRun(search) ? "Working it out…" : "No search yet"}</h2>
        {!canRun(search) && (
          <>
            <p className="lede">Answer a few questions and your areas appear here.</p>
            <button className="btn primary wide" onClick={() => setView("search")}>
              Start a search
            </button>
          </>
        )}
      </div>
    );

  const { main, pockets } = splitAreas(result.areas);
  const placed = search.targets.filter((t) => t.at);
  const firstMode = placed.length === 1 && !search.area ? (Object.entries(placed[0].modes) as [Mode, number][]).find(([, v]) => v > 0) : undefined;
  const regionWide: CityJourney | undefined = firstMode && placed[0].at
    ? { label: placed[0].label || "your place", at: placed[0].at, mode: firstMode[0], minutes: firstMode[1], ...(placed[0].toStation ? { toStation: placed[0].toStation } : {}) }
    : undefined;
  const warnings = [...new Set([...result.targets.flatMap((t) => t.warnings), ...(result.warnings ?? [])])];
  const n = result.parts ? main.length : 0;
  return (
    <div className="areas" aria-live="polite" aria-busy={status === "running"}>
      <h2 className="view-title">{n === 0 ? "Nowhere matches yet" : n === 1 ? "1 area matches" : `${n} areas match`}</h2>
      {status === "error" && error && <p className="hint warn">{error}</p>}
      {n === 0 && (
        <>
          <p className="lede">{emptyLine(result, criteria)}</p>
          <EmptyHelp manifest={manifest} />
          <ReportLink page="areas" label="Should something match? Tell us" doing="Areas: nowhere matched" />
        </>
      )}
      {warnings.map((w) => (
        <p key={w} className="hint warn">
          {w}
        </p>
      ))}
      {n > 0 && (
        <ul className="area-list">
          {main.map((a) => (
            <AreaCard key={a.index} area={a} manifest={manifest} />
          ))}
        </ul>
      )}
      {/* after the areas: on a phone these two pushed the answer and its Homes buttons out of sight (2026-12-25) */}
      {/* the way to "why not here?": the map itself, or a search for a place */}
      <div className="check-invite">
        <p className="hint">Wondering why somewhere isn’t in? Tap it on the map, or look it up.</p>
        <button className="btn" onClick={() => useApp.getState().openSheet({ kind: "check" })}>
          <Icon name="search" size={18} /> Check a place
        </button>
      </div>
      {/* a journey over the whole region: its towns side by side may help choose where to look */}
      {regionWide && <CompareTowns manifest={manifest} base={base} as="journey" journey={regionWide} />}
      {pockets.length > 0 && (
        <details className="more pockets">
          <summary>
            Plus {pockets.length} small {pockets.length === 1 ? "pocket" : "pockets"}
          </summary>
          <ul className="area-list">
            {pockets.map((a) => (
              <AreaCard key={a.index} area={a} manifest={manifest} />
            ))}
          </ul>
        </details>
      )}
      <div className="btn-row">
        <button
          className="btn"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(shareUrl());
            } catch {
              // no clipboard (permissions, or not a secure page): the address bar has the same link
              useApp.setState({ notice: { text: "Couldn’t copy the link. It’s in your browser’s address bar." } });
              return;
            }
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
          }}
        >
          <Icon name="link" size={18} /> {copied ? "Link copied" : "Copy link"}
        </button>
        <button className="btn" onClick={() => setView("saved")}>
          <Icon name="saved" size={18} /> Save
        </button>
        {/* a new search, perhaps somewhere else: back to the first question (Undo puts this one back) */}
        <button className="btn" onClick={clear}>
          <Icon name="restart" size={18} /> Start again
        </button>
      </div>
      <p className="hint">Worked out in your browser in {(result.stats.ms / 1000).toFixed(1)} s.</p>
    </div>
  );
}
