import { ALL_MODES, type Mode, type RegionManifest } from "@homearea/engine";
import { useState } from "react";
import { MODE_COLOURS } from "../map/style";
import { useApp } from "../state/store";
import type { TargetDraft } from "../state/types";
import { PlaceSearch } from "./PlaceSearch";

const MINUTE_CHOICES = [0, 5, 10, 15, 20, 25, 30, 40, 45, 50, 60, 75, 90, 105, 120];

export function decileText(v: number): string {
  if (v <= 1) return "Any";
  return `Least deprived ${(11 - v) * 10}%`;
}

function ModeRow({ target, mode, manifest }: { target: TargetDraft; mode: Mode; manifest: RegionManifest }) {
  const setMode = useApp((s) => s.setMode);
  const meta = manifest.modes[mode];
  const value = target.modes[mode] ?? 0;
  const id = `${target.id}-${mode}`;
  return (
    <div className={`mode-row ${meta.enabled ? "" : "disabled"}`}>
      <span className="mode-swatch" style={{ background: MODE_COLOURS[mode] }} aria-hidden />
      <label htmlFor={id}>{meta.label}</label>
      {meta.enabled ? (
        <select id={id} value={value} onChange={(e) => setMode(target.id, mode, Number(e.target.value))}>
          {MINUTE_CHOICES.map((m) => (
            <option key={m} value={m}>
              {m === 0 ? "Off" : `${m} min`}
            </option>
          ))}
        </select>
      ) : (
        <span className="soon">{meta.note ?? "Unavailable"}</span>
      )}
    </div>
  );
}

function Filters({ target, manifest }: { target: TargetDraft; manifest: RegionManifest }) {
  const setFilter = useApp((s) => s.setFilter);
  const nations = Object.keys(manifest.zones.nations);
  return (
    <div className="filters">
      {manifest.zones.indicators.map((ind) => {
        const v = target.filters[ind.id] ?? 0;
        const missing = nations.filter((n) => !ind.nations[n]).map((n) => manifest.zones.nations[n].name);
        const id = `${target.id}-f-${ind.id}`;
        return (
          <div key={ind.id} className="filter-row">
            <div className="filter-head">
              <label htmlFor={id}>{ind.label}</label>
              <output htmlFor={id} className={v > 1 ? "on" : ""}>
                {decileText(v)}
              </output>
            </div>
            <input
              id={id}
              type="range"
              min={1}
              max={10}
              step={1}
              value={Math.max(1, v)}
              aria-valuetext={decileText(v)}
              // decile 1 lets every area through, so it means "off" (and doesn't exclude
              // nations that don't publish this indicator)
              onChange={(e) => {
                const n = Number(e.target.value);
                setFilter(target.id, ind.id, n <= 1 ? 0 : n);
              }}
            />
            {missing.length > 0 && v > 1 && (
              <p className="hint warn">Not published for {missing.join(" or ")}: areas there are excluded by this filter.</p>
            )}
          </div>
        );
      })}
      <p className="hint">{manifest.zones.decileNote}</p>
    </div>
  );
}

export function TargetCard({ target, index, manifest, canRemove }: { target: TargetDraft; index: number; manifest: RegionManifest; canRemove: boolean }) {
  const removeTarget = useApp((s) => s.removeTarget);
  const updateTarget = useApp((s) => s.updateTarget);
  const activeFilters = Object.values(target.filters).filter((v) => v > 1).length;
  const [showFilters, setShowFilters] = useState(activeFilters > 0 || index === 0);
  const [showMore, setShowMore] = useState(false);
  const anyMode = Object.values(target.modes).some((v) => (v ?? 0) > 0);

  return (
    <section className="target" aria-label={`Target ${index + 1}`}>
      <div className="target-head">
        <span className="target-num" aria-hidden>
          {index + 1}
        </span>
        <div className="grow">
          <PlaceSearch target={target} index={index} />
        </div>
        {canRemove && (
          <button className="icon-btn" onClick={() => removeTarget(target.id)} aria-label={`Remove target ${index + 1}`} title="Remove">
            ×
          </button>
        )}
      </div>

      <fieldset className="modes">
        <legend>Longest acceptable journey, arriving by {manifest.arriveBy}</legend>
        {ALL_MODES.map((m) => (
          <ModeRow key={m} target={target} mode={m} manifest={manifest} />
        ))}
        {(target.modes.drive ?? 0) > 0 && (
          <p className="hint">Driving times are estimates for a weekday morning, including a minute to park, without live traffic.</p>
        )}
        {!anyMode && (
          <p className="hint">
            No journey set: you'll get a {target.fallbackMiles} mile circle around this place.
          </p>
        )}
      </fieldset>

      <button className="disclosure" aria-expanded={showFilters} onClick={() => setShowFilters((s) => !s)}>
        Neighbourhood filters{activeFilters ? ` (${activeFilters} on)` : ""}
      </button>
      {showFilters && <Filters target={target} manifest={manifest} />}

      <button className="disclosure" aria-expanded={showMore} onClick={() => setShowMore((s) => !s)}>
        Distance limits
      </button>
      {showMore && (
        <div className="limits">
          <label>
            Circle when no journey is set
            <span className="unit-input">
              <input
                type="number"
                min={0.1}
                max={30}
                step={0.1}
                value={target.fallbackMiles}
                onChange={(e) => updateTarget(target.id, { fallbackMiles: Math.max(0.1, Number(e.target.value) || 1) })}
              />
              miles
            </span>
          </label>
          <label>
            Never further than (0 = no limit)
            <span className="unit-input">
              <input
                type="number"
                min={0}
                max={100}
                step={0.5}
                value={target.maxMiles}
                onChange={(e) => updateTarget(target.id, { maxMiles: Math.max(0, Number(e.target.value) || 0) })}
              />
              miles
            </span>
          </label>
        </div>
      )}
    </section>
  );
}
