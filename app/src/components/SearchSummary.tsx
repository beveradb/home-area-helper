import type { RegionManifest } from "@homearea/engine";
import { useMemo } from "react";
import { buildCriteria } from "../criteria";
import { useApp } from "../state/store";
import { areaChip, cap, neighbourhoodChip, t, targetChip } from "../words";
import { Icon } from "./Icon";
import { CombineChoice } from "./StepFlow";

function Row({ label, value, onClick }: { label: string; value: string; onClick(): void }) {
  return (
    <li>
      <button className="row" onClick={onClick}>
        <span>
          <small>{label}</small>
          {value}
        </span>
        <Icon name="edit" size={20} />
      </button>
    </li>
  );
}

/** The search after the first-visit questions: one row per choice, each opening its editor. */
export function SearchSummary({ manifest }: { manifest: RegionManifest }) {
  const search = useApp((s) => s.search);
  const addTarget = useApp((s) => s.addTarget);
  const setArea = useApp((s) => s.setArea);
  const openSheet = useApp((s) => s.openSheet);
  const clear = useApp((s) => s.clear);
  const setView = useApp((s) => s.setView);
  const criteria = useMemo(() => buildCriteria(manifest), [manifest]);
  const placed = search.targets.filter((t) => t.at);
  const imperial = manifest.units === "imperial";
  return (
    <div className="steps">
      <h2 className="view-title">Your search</h2>
      <ul className="rows">
        {placed.map((t, i) => (
          <Row key={t.id} label={placed.length > 1 ? `Place ${i + 1}` : "Getting to"} value={targetChip(t, manifest)} onClick={() => openSheet({ kind: "target", id: t.id })} />
        ))}
        {search.area && <Row label="Looking" value={areaChip(search.area, imperial).replace(/^(Within|In)/, (m) => m.toLowerCase())} onClick={() => openSheet({ kind: "area" })} />}
        <Row label={cap(t(manifest.locale).neighbourhood)} value={neighbourhoodChip(search.filters, criteria, manifest.locale)} onClick={() => openSheet({ kind: "neighbourhood" })} />
      </ul>
      {placed.length > 1 && (
        <div className="plain">
          <CombineChoice />
        </div>
      )}
      <div className="btn-row">
        <button
          className="btn"
          onClick={() => {
            addTarget();
            openSheet({ kind: "target", id: useApp.getState().search.targets.at(-1)!.id });
          }}
        >
          <Icon name="plus" size={18} /> {placed.length ? "Another place" : "A place to get to"}
        </button>
        {!search.area && (
          <button
            className="btn"
            onClick={() => {
              setArea({ kind: "circle", label: "", at: null, miles: 3 });
              openSheet({ kind: "area" });
            }}
          >
            <Icon name="plus" size={18} /> Limit to one area
          </button>
        )}
      </div>
      <div className="step-nav">
        <button className="btn primary wide" onClick={() => setView("areas")}>
          Show my areas
        </button>
        <button className="btn quiet wide" onClick={clear}>
          Start again
        </button>
      </div>
    </div>
  );
}
