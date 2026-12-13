import { useState } from "react";
import type { HomesState } from "./controller";
import { homesCount, waitText } from "./format";
import type { Channel } from "./types";
import { ReportLink } from "../feedback/ReportLink";

/** What the Homes sheet says about where things stand, and whether "Try again" goes with it. */
export interface StatusWords {
  /** the state these words are for: what is read out changes only when this does */
  key: string;
  title: string;
  detail: string | null;
  canRetry: boolean;
  /** true while something is being waited for */
  busy: boolean;
}

export function statusWords(state: HomesState, o: { checking: boolean; challenge: boolean; channel: Channel; channels: readonly Channel[]; hasPortals: boolean; filtered?: boolean }): StatusWords {
  const { status } = state;
  const n = state.inView.length;
  if (o.checking) return { key: o.challenge ? "challenge" : "checking", title: "Checking you’re a person…", detail: o.challenge ? "Please answer the check above." : null, canRetry: false, busy: true };
  switch (status.kind) {
    case "loading":
    case "idle":
      return { key: "loading", title: status.kind === "loading" && status.more && n > 0 ? `${homesCount(n)} so far…` : "Finding homes…", detail: null, canRetry: false, busy: true };
    case "zoom":
      return { key: "zoom", title: "Zoom in to see homes", detail: "Homes load for the part of this area that’s on the map.", canRetry: false, busy: false };
    case "away":
      return { key: "away", title: "This area isn’t on the map", detail: "Homes load for the part of this area that’s on the map.", canRetry: false, busy: false };
    case "limit": {
      const title = "You’ve looked up a lot of homes";
      // the wait is over: the way on is the button, not a time that has already passed
      if (status.over) return { key: "limit-over", title, detail: "You can try again now.", canRetry: true, busy: false };
      if (status.until === null) return { key: "limit", title, detail: "Try again later.", canRetry: true, busy: false };
      return { key: "limit", title, detail: `Try again in ${waitText(Math.max(0, (status.until - Date.now()) / 1000))}.`, canRetry: false, busy: false };
    }
    case "unavailable":
      // (the sheet adds the apology and where to send a source: HomesFallback)
      return { key: "unavailable", title: "Homes aren’t available right now", detail: o.hasPortals ? "You can still search this area on a property site." : "Try again in a little while.", canRetry: true, busy: false };
    case "offline":
      return { key: "offline", title: "You’re offline", detail: "Homes will show when you’re back online.", canRetry: false, busy: false };
    case "check":
      return { key: "check", title: "Couldn’t check that you’re a person", detail: "If you use a content blocker, allow this site, then try again.", canRetry: true, busy: false };
    case "ready": {
      if (n === 0) {
        const other: Channel = o.channel === "rent" ? "buy" : "rent";
        const detail = o.filtered
          ? "Try fewer filters, a wider price range, or move the map."
          : o.channels.includes(other) ? `Try a wider price range, ${other === "buy" ? "homes to buy" : "homes to rent"}, or move the map.` : "Try a wider price range, or move the map.";
        return { key: "ready", title: "No homes listed here right now", detail, canRetry: false, busy: false };
      }
      const detail = state.truncated ? "Showing some of the homes here. Zoom in to see them all." : state.incomplete ? "Some homes couldn’t be loaded." : null;
      return { key: "ready", title: `${homesCount(n)} in view`, detail, canRetry: false, busy: false };
    }
  }
}

interface Said {
  key: string;
  title: string;
  detail: string | null;
}

/**
 * What a screen reader is told. It changes only when the state does (finding, found, zoom in,
 * something wrong), never because the map moved over homes already held: the count on show
 * follows the view, the count read out is the one each lookup settled on. A lookup begun by
 * moving the map is not announced; its result is.
 */
function useSaid(w: StatusWords): Said {
  const fresh = (): Said => ({ key: w.key, title: w.key === "loading" ? "Finding homes…" : w.title, detail: w.detail });
  const [said, setSaid] = useState(fresh);
  if (said.key === w.key) return said;
  const next = w.key === "loading" && said.key === "ready" ? { ...said, key: w.key } : fresh();
  setSaid(next);
  return next;
}

/** The count (or what went wrong) on show, the same said politely to a screen reader, the credit, and "Try again". */
/** Whether to offer "Report a problem" under the status: nothing came back, or the person check is in the way. */
export const reportable = (w: StatusWords) => w.key === "check" || w.key === "challenge" || (w.key === "ready" && w.title.startsWith("No homes"));

export function HomesStatus({ words, credit, onRetry }: { words: StatusWords; credit: string | null | undefined; onRetry(): void }) {
  const said = useSaid(words);
  return (
    <div className="homes-status">
      <p className="homes-title">{words.title}</p>
      {words.detail && <p className="hint">{words.detail}</p>}
      <div className="sr-only" role="status" aria-live="polite">
        <p>{said.title}</p>
        {said.detail && <p>{said.detail}</p>}
      </div>
      {credit && <p className="hint">{credit}</p>}
      {words.canRetry && (
        <button className="btn" onClick={onRetry}>
          Try again
        </button>
      )}
      {/* where scrapers break: no homes, or a person check that fails or won't clear ("unavailable" has its own, in HomesFallback) */}
      {reportable(words) && <ReportLink page="homes" doing={`Homes: ${words.title}`} />}
    </div>
  );
}
