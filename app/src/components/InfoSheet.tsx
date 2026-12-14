import type { RegionManifest } from "@homearea/engine";
import { useEffect, useMemo, useRef, useState } from "react";
import { buildCriteria } from "../criteria";
import { useApp } from "../state/store";
import { PITCH } from "../intro";
import { clock, criteriaNames, t } from "../words";
import { ReportLink } from "../feedback/ReportLink";
import { Flag } from "./Flag";
import { Sheet } from "./Sheet";
import { clearAndStartAgain } from "../state/reset";

/** What the site is: the part of "How this works" that needs no region. */
function About() {
  return (
    <p>
      Home Area Helper is for anyone looking for a place to rent or buy. {PITCH.how} {PITCH.terms}
    </p>
  );
}

/** Where to say something is wrong or missing, or to suggest something: the feedback form. */
function Feedback({ page }: { page: "info" | "about" }) {
  return <ReportLink page={page} label="Report a problem or suggest something" />;
}

/**
 * What this browser keeps, and a way to clear it and see the site as a first visit does. Two
 * presses, the second saying what will go, because saved searches can't be brought back.
 */
export function StartAgain({ go }: { go?: (url: string) => void }) {
  const saved = useApp((s) => s.saved.length);
  const [asking, setAsking] = useState(false);
  // the pressed button goes when the question opens or closes: the keyboard moves with it, to
  // the safe answer when asked, and back to the first button after
  const cancel = useRef<HTMLButtonElement>(null);
  const open = useRef<HTMLButtonElement>(null);
  const moved = useRef(false);
  useEffect(() => {
    if (!moved.current) return;
    (asking ? cancel : open).current?.focus();
  }, [asking]);
  const ask = (on: boolean) => {
    moved.current = true;
    setAsking(on);
  };
  return (
    <section className="start-again" aria-labelledby="start-again-title">
      <h3 id="start-again-title">On this device</h3>
      <p>Your saved searches and the place you chose are kept in this browser, and nowhere else.</p>
      {asking ? (
        <div role="group" aria-label="Clear and start again?" aria-describedby="start-again-what">
          <p id="start-again-what">
            {saved ? `Your ${saved === 1 ? "saved search" : `${saved} saved searches`} and everything else this site keeps in this browser will go.` : "Everything this site keeps in this browser will go."}{" "}
            The site then opens as it does on a first visit.
          </p>
          <div className="btn-row">
            <button className="btn" onClick={() => clearAndStartAgain(go)}>
              Clear everything
            </button>
            <button className="btn quiet" ref={cancel} onClick={() => ask(false)}>
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <button className="btn" ref={open} onClick={() => ask(true)}>
          Clear and start again
        </button>
      )}
    </section>
  );
}

/** Before a region is chosen there is no data to describe: what the site is. */
export function AboutSheet({ onClose }: { onClose(): void }) {
  return (
    <Sheet title="How this works" onClose={onClose}>
      <About />
      <p>Choose where you’re looking to see how the answer is worked out there, and the data it comes from.</p>
      <Feedback page="about" />
      <StartAgain />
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
  const openSheet = useApp((s) => s.openSheet);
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
      {(manifest.zones.indicators.length > 0 || manifest.walkability) && (
        <p>
          <button
            className="link"
            data-opens-method
            // back to this sheet as it is, with where it returns to itself
            onClick={() => {
              const here = useApp.getState().sheet;
              openSheet({ kind: "method", back: here?.kind === "info" ? here : { kind: "info" } });
            }}
          >
            How the scores are made
          </button>
        </p>
      )}
      <p>
        Everything is calculated in your browser from open data. {manifest.listings ? "Nothing you search for is sent anywhere unless you ask to see homes." : "Nothing you search for is sent anywhere."} We count
        visits, never what you search for. No cookies, nothing personal. Travel times are estimates without live traffic.
      </p>
      {manifest.listings && (
        <p>
          Homes: pressing “Show homes” sends that area’s outline, and whether you’re renting or buying, your price and bedrooms, to homearea.info’s own server, which
          fetches listings from property sites. Cloudflare first checks that you’re a person. Photos load from the property sites. Nothing else about your search
          is sent, there are no accounts, and the server keeps its record of lookups for 14 days.
        </p>
      )}
      {manifest.listings && (
        <p>
          Email alerts: if you ask to be emailed new homes, we keep your email address and that search (the area, renting or buying, your price, bedrooms and
          filters) on our server while the alert runs, and delete both when you stop it or it ends, after 30 days unless you keep it. Postmark sends the emails
          and keeps a copy for 45 days. We don’t track whether you open them.
        </p>
      )}
      <Feedback page="info" />
      <h3 id="info-sources" tabIndex={-1}>
        Data sources
      </h3>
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
      <StartAgain />
    </Sheet>
  );
}
