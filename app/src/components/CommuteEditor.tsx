import { ALL_MODES, type Mode, type RegionManifest, STATION_ACCESS } from "@homearea/engine";
import { useApp } from "../state/store";
import { stationRide, type TargetDraft } from "../state/types";
import { clock, modesNotHere, DEFAULT_MINUTES, MINUTE_CHOICES, modeLabel, stationModes, t, timetableNote } from "../words";
import { Icon } from "./Icon";
import { PlaceSearch } from "./PlaceSearch";

/** One place to get to: where it is, how you'd travel and for how long. */
export function CommuteEditor({ target, index, manifest, canRemove }: { target: TargetDraft; index: number; manifest: RegionManifest; canRemove: boolean }) {
  const removeTarget = useApp((s) => s.removeTarget);
  const updateTarget = useApp((s) => s.updateTarget);
  const setMode = useApp((s) => s.setMode);
  const setActive = useApp((s) => s.setActive);
  const modes = ALL_MODES.filter((m) => manifest.modes[m]?.enabled);
  const missing = modesNotHere(manifest);
  const w = t(manifest.locale);
  const stations = stationModes(manifest).some((m) => (target.modes[m] ?? 0) > 0);
  const anyMode = Object.values(target.modes).some((v) => (v ?? 0) > 0);

  return (
    <section className="editor" aria-label={`Place ${index + 1}`}>
      <div className="editor-row">
        <PlaceSearch
          label={index === 0 ? "Where do you need to get to?" : "And where else?"}
          value={target.label}
          placed={!!target.at}
          onPick={(r) => updateTarget(target.id, { label: r.label, at: r.at })}
          role="target"
          onFocus={() => setActive(target.id)}
          hint={`${w.placeKinds}. You can paste an address or a map link.`}
          mapHint="You can also click the map to drop a pin."
        />
        {canRemove && (
          <button className="icon-btn" onClick={() => removeTarget(target.id)} aria-label={`Remove ${target.label || `place ${index + 1}`}`}>
            <Icon name="bin" />
          </button>
        )}
      </div>
      <fieldset className="modes">
        <legend>How would you travel, and for how long at most?</legend>
        {modes.map((m: Mode) => {
          const label = modeLabel(m, manifest);
          const v = target.modes[m] ?? 0;
          const choices = v > 0 && !MINUTE_CHOICES.includes(v) ? [...MINUTE_CHOICES, v].sort((a, b) => a - b) : MINUTE_CHOICES;
          return (
            <div key={m} className="mode">
              <label className="pill">
                <input type="checkbox" checked={v > 0} onChange={(e) => setMode(target.id, m, e.target.checked ? (DEFAULT_MINUTES[m] ?? 30) : 0)} />
                <span>
                  <Icon name={m} size={20} /> {label}
                </span>
              </label>
              {v > 0 && (
                <select aria-label={`${label}: longest journey`} value={v} onChange={(e) => setMode(target.id, m, Number(e.target.value))}>
                  {choices.map((c) => (
                    <option key={c} value={c}>
                      up to {c} min
                    </option>
                  ))}
                </select>
              )}
            </div>
          );
        })}
        {stations && (
          <label className="to-station">
            Getting to the station
            <select value={target.toStation ?? "walk"} onChange={(e) => updateTarget(target.id, { toStation: e.target.value as TargetDraft["toStation"] })}>
              <option value="walk">On foot</option>
              {manifest.modes.cycle?.enabled && <option value="cycle">By bike, up to {STATION_ACCESS.cycle.capS / 60} min</option>}
              {manifest.modes.drive?.enabled && <option value="drive">By car, up to {STATION_ACCESS.drive.capS / 60} min</option>}
            </select>
          </label>
        )}
        {stations && stationRide(target) && (
          <p className="hint">
            {target.toStation === "drive"
              ? `Your limit is for the journey from the station. Driving to it, up to ${STATION_ACCESS.drive.capS / 60} minutes, comes on top. We can’t tell whether a station has parking, or space in it.`
              : `Your limit is for the journey from the station. Cycling to it, up to ${STATION_ACCESS.cycle.capS / 60} minutes, comes on top.`}
          </p>
        )}
        <p className="hint">
          {target.at && !anyMode ? "Choose at least one way to travel. " : ""}
          Times are for arriving by {clock(manifest.arriveBy, manifest.locale)} on a weekday.{(target.modes.drive ?? 0) > 0 ? " Driving times are estimates without live traffic." : ""}
          {missing ? ` ${missing}` : ""}
          {timetableNote(manifest, target.modes) ? ` ${timetableNote(manifest, target.modes)}` : ""}
        </p>
      </fieldset>
      <details className="more">
        <summary>More options</summary>
        <label className="inline-field">
          Never further than
          <span className="unit-input">
            <input
              type="number"
              inputMode="decimal"
              min={0}
              max={100}
              step={0.5}
              value={target.maxMiles}
              onChange={(e) => updateTarget(target.id, { maxMiles: Math.max(0, Number(e.target.value) || 0) })}
            />
            miles (0 for no limit)
          </span>
        </label>
      </details>
    </section>
  );
}
