import type { RegionManifest } from "@homearea/engine";
import { useMemo } from "react";
import { buildCriteria } from "../criteria";
import { useApp } from "../state/store";
import { COMING_SOON, PITCH } from "../intro";
import { clock, criteriaNames, t } from "../words";
import { FEEDBACK_EMAIL } from "./HomesFallback";
import { Flag } from "./Flag";
import { Sheet } from "./Sheet";

/** What the site is and what's coming: the part of "How this works" that needs no region. */
function About() {
  return (
    <p>
      Home Area Helper is for anyone looking for a place to rent or buy. {PITCH.how} {PITCH.terms}
    </p>
  );
}

function Coming() {
  return (
    <>
      <h3>Coming soon</h3>
      <ul className="coming-list">
        {COMING_SOON.map((c) => (
          <li key={c}>{c[0].toUpperCase() + c.slice(1)}</li>
        ))}
      </ul>
      <p className="sources">
        <a href={`mailto:${FEEDBACK_EMAIL}`}>Ask for somewhere or something sooner: {FEEDBACK_EMAIL}</a>
      </p>
    </>
  );
}

/** Before a region is chosen there is no data to describe: what the site is, and what's coming. */
export function AboutSheet({ onClose }: { onClose(): void }) {
  return (
    <Sheet title="How this works" onClose={onClose}>
      <About />
      <p>Choose where you’re looking to see how the answer is worked out there, and the data it comes from.</p>
      <Coming />
    </Sheet>
  );
}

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
            <Flag region={manifest.id} width={21} /> Showing: <b>{showing}</b>
          </span>
          <button className="btn" onClick={askRegion}>
            Change
          </button>
        </p>
      )}
      <About />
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
          {c.caution ? ` ${c.caution}` : ""}
        </p>
      ))}
      <p>
        Everything is calculated in your browser from open data. {manifest.listings ? "Nothing you search for is sent anywhere unless you ask to see homes." : "Nothing you search for is sent anywhere."} Travel
        times are estimates without live traffic.
      </p>
      {manifest.listings && (
        <p>
          Homes: pressing “Show homes” sends that area’s outline, and whether you’re renting or buying, your price and bedrooms, to homearea.info’s own server, which
          fetches listings from property sites. Cloudflare first checks that you’re a person. Photos load from the property sites. Nothing else about your search
          is sent, there are no accounts, and the server keeps its record of lookups for 14 days.
        </p>
      )}
      <Coming />
      <h3>Data sources</h3>
      <ul className="sources">
        {manifest.attribution.map((a) => (
          <li key={a.text}>
            {/* the manifest comes from the data host: only a whole https address becomes a link */}
            {typeof a.url === "string" && /^https:\/\/[^/]/i.test(a.url) ? (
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
