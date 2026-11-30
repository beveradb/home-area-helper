import type { RegionManifest } from "@homearea/engine";
import { Sheet } from "./Sheet";

export function InfoSheet({ manifest, onClose }: { manifest: RegionManifest; onClose(): void }) {
  return (
    <Sheet title="How this works" onClose={onClose}>
      <p>
        For each place you need to get to, we work out where you could set off from and still arrive by {manifest.arriveBy} on a
        weekday, for each way of travelling you choose, using OpenStreetMap roads and paths. You can also look around a town
        without any journey. Then neighbourhoods that don’t meet your walkability and deprivation choices are taken out.
      </p>
      {manifest.walkability && <p>{manifest.walkability.note}</p>}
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
