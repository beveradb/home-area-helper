import type { RegionManifest } from "@homearea/engine";
import { useEffect, useMemo, useRef } from "react";
import { formatPoint } from "../coords";
import { explainPoint } from "../explain";
import { useApp } from "../state/store";
import { Icon } from "./Icon";
import { PlaceSearch } from "./PlaceSearch";
import { Sheet } from "./Sheet";
import { ReportLink } from "../feedback/ReportLink";

/**
 * "Why not here?": a spot on the map (tapped, or found with the search) against each part of
 * the search, met or missed, in plain words. The sheet leaves the map in view so the spot's pin
 * and the areas stay visible while reading.
 */
export function CheckSheet({ manifest, onClose }: { manifest: RegionManifest; onClose(): void }) {
  const check = useApp((s) => s.check);
  const search = useApp((s) => s.search);
  const resultFor = useApp((s) => s.resultFor);
  const checkPoint = useApp((s) => s.checkPoint);
  const why = useMemo(() => (check?.facts ? explainPoint(check.facts, manifest, search) : null), [check?.facts, manifest, search]);

  // when the search changes, the same spot is checked against the new one
  const seenFor = useRef(resultFor);
  useEffect(() => {
    if (seenFor.current === resultFor) return;
    seenFor.current = resultFor;
    const c = useApp.getState().check;
    if (c && resultFor) void checkPoint(c.at, c.label);
  }, [resultFor, checkPoint]);

  const close = () => {
    useApp.setState({ check: null });
    onClose();
  };
  const title = !check ? "Check a place" : !why ? "Checking this spot" : check.facts?.inResult ? "Why here?" : "Why not here?";
  return (
    <Sheet title={title} onClose={close} variant="edit" short>
      <PlaceSearch
        label="Look up an address or place"
        value={check?.label ?? ""}
        placed={!!check?.label}
        onPick={(r) => void checkPoint(r.at, r.label)}
        role="check"
        placeholder={manifest.locale === "en-US" ? "Address, place or ZIP code" : "Address, place or postcode"}
      />
      {check && (
        <div className="check-body" aria-live="polite">
          <h3 className="check-where">{check.label ?? check.place ?? `The spot at ${formatPoint(check.at)}`}</h3>
          {check.error && <p className="error">{check.error}</p>}
          {!why && !check.error && <p className="hint">Working it out…</p>}
          {why && (
            <>
              <p className={check.facts?.inResult ? "check-verdict in" : "check-verdict"}>{why.verdict}</p>
              <ul className="check-rows">
                {why.rows.map((r) => (
                  <li key={r.text} className={r.met === false ? "miss" : r.met ? "met" : "fact"}>
                    <span className="check-mark" aria-hidden>
                      {r.met === false ? <Icon name="close" size={18} /> : r.met ? <Icon name="check" size={18} /> : "·"}
                    </span>
                    <span>
                      <span className="sr-only">{r.met === false ? "Missed: " : r.met ? "Met: " : ""}</span>
                      {r.text}
                    </span>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
      )}
      <p className="hint">Tap anywhere on the map to check another spot.</p>
      {why && check && (
        <ReportLink
          page="why"
          label="Something wrong here?"
          doing={check.facts?.inResult ? "Why here?" : "Why not here?"}
          offer={{ detail: [check.label ?? check.place ?? formatPoint(check.at), why.verdict, ...why.rows.map((r) => r.text)].join(" · ").slice(0, 400) }}
        />
      )}
    </Sheet>
  );
}
