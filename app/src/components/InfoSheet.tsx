import type { RegionManifest } from "@homearea/engine";
import { useMemo } from "react";
import { buildCriteria } from "../criteria";
import { useApp } from "../state/store";
import { clock, criteriaNames, t } from "../words";
import { Sheet } from "./Sheet";

/** How the answer is worked out, and what data this region's answer is made from. */
export function InfoSheet({ manifest, onClose }: { manifest: RegionManifest; onClose(): void }) {
  const w = t(manifest.locale);
  const criteria = useMemo(() => buildCriteria(manifest), [manifest]);
  const choices = criteriaNames(criteria);
  // measures that explain themselves in the manifest are described here in its words
  const explained = criteria.filter((c) => c.kind !== "walkability" && c.help);
  // which region this is, and a way to another when there is one
  const regions = useApp((s) => s.regions);
  const askRegion = useApp((s) => s.askRegion);
  const showing = regions?.find((r) => r.id === manifest.id)?.name ?? manifest.name;
  return (
    <Sheet title="How this works" onClose={onClose}>
      {(regions?.length ?? 0) > 1 && (
        <p className="showing">
          <span>
            Showing: <b>{showing}</b>
          </span>
          <button className="btn" onClick={askRegion}>
            Change
          </button>
        </p>
      )}
      <p>
        For each place you need to get to, we work out where you could set off from and still arrive by {clock(manifest.arriveBy, manifest.locale)} on a
        weekday, for each way of travelling you choose, using OpenStreetMap roads and paths. You can also look around a town
        without any journey.{choices ? ` Then ${w.neighbourhoods} that don’t meet your ${choices} choices are taken out.` : ""}
      </p>
      {manifest.walkability && <p>{manifest.walkability.note}</p>}
      {explained.map((c) => (
        <p key={c.id}>
          {c.label}: {c.help}
          {c.coverageNote ? ` ${c.coverageNote}` : ""}
        </p>
      ))}
      <p>Everything is calculated in your browser from open data. Nothing you search for is sent anywhere. Travel times are estimates without live traffic.</p>
      <h3>Data sources</h3>
      <ul className="sources">
        {manifest.attribution.map((a) => (
          <li key={a.text}>
            {a.url ? (
              <a href={a.url} target="_blank" rel="noopener noreferrer">
                {a.text}
              </a>
            ) : (
              a.text
            )}
          </li>
        ))}
      </ul>
      <p className="hint">
        Data version {manifest.version}. A hobby project, free and open source on{" "}
        <a href="https://github.com/beveradb/home-area-helper" target="_blank" rel="noopener noreferrer">
          GitHub
        </a>
        .
      </p>
    </Sheet>
  );
}
