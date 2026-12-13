import { useCallback, useEffect, useId, useMemo, useState } from "react";
import { LISTINGS_URL, TURNSTILE_SITE_KEY } from "../config";
import { Sheet } from "../components/Sheet";
import { HumanCheck } from "../homes/turnstile";
import { type FeedbackContext, type FeedbackIncluded, type FeedbackKind, type FeedbackResult, MAX_CONTACT, MAX_MESSAGE, sendFeedback } from "./client";
import { APP_VERSION } from "./version";
import "./feedback.css";

export const FEEDBACK_EMAIL = "feedback@homearea.info";
/** The listings service, which also files feedback: as for homes, an override, else the region's, else production's. */
export const feedbackService = (fromManifest?: string | null) => LISTINGS_URL ?? fromManifest ?? "https://listings.homearea.info";

const KINDS: { id: FeedbackKind; label: string; prompt: string }[] = [
  { id: "broken", label: "Something’s wrong", prompt: "What went wrong?" },
  { id: "idea", label: "An idea", prompt: "What would help?" },
  { id: "other", label: "Something else", prompt: "Your message" },
];

const PLACES: Record<NonNullable<FeedbackContext["page"]>, string> = {
  info: "How this works",
  about: "How this works",
  homes: "Homes",
  why: "Why here?",
  search: "Place search",
  areas: "Areas",
};

const FAILED: Record<Exclude<FeedbackResult, { ok: true }>["why"], string> = {
  rate: "That’s a lot of messages from here in a short time. Try again in an hour, or email it.",
  check: "Couldn’t check that you’re a person. If you use a content blocker, allow this site, then try again.",
  unavailable: "Couldn’t send it just now. Try again in a few minutes, or email it.",
  offline: "Couldn’t reach the server. Check your connection and try again, or email it.",
  bad: "Couldn’t send that. Shorten it a little and try again, or email it.",
};

export interface FeedbackProps {
  /** where it was opened, and what the app says was happening */
  context: FeedbackContext;
  /** the kind chosen to begin with (else: a problem, or "something else" from How this works) */
  start?: FeedbackKind;
  /** the region's name, for the "sent with it" line */
  regionName?: string;
  /** search contents the person may choose to include (unticked until they do) */
  offer?: FeedbackIncluded & { linkLabel?: string };
  onClose(): void;
  /** the listings service's address (feedbackService) */
  service?: string;
  /** the network, for tests */
  send?: typeof sendFeedback;
  check?: () => HumanCheck;
}

/**
 * "Report a problem": a short form that becomes a public GitHub issue (listings feedback.py).
 * What goes with it is listed before sending; search contents go only when ticked; a contact goes
 * to the site's author only, never into the issue.
 */
export function FeedbackSheet({ context, start, regionName, offer, onClose, service = feedbackService(), send = sendFeedback, check }: FeedbackProps) {
  const id = useId();
  const [kind, setKind] = useState<FeedbackKind>(start ?? (context.page === "info" || context.page === "about" ? "other" : "broken"));
  const [message, setMessage] = useState("");
  const [contact, setContact] = useState("");
  const [query, setQuery] = useState(offer?.query ?? "");
  const [withQuery, setWithQuery] = useState(false);
  const [withDetail, setWithDetail] = useState(false);
  const [withLink, setWithLink] = useState(false);
  const [busy, setBusy] = useState(false);
  const [challenge, setChallenge] = useState(false);
  const [result, setResult] = useState<FeedbackResult | null>(null);
  const human = useMemo(() => (check ? check() : new HumanCheck(TURNSTILE_SITE_KEY, undefined, "feedback")), [check]);
  const mount = useCallback((el: HTMLDivElement | null) => human.mount(el), [human]);
  useEffect(() => {
    human.onInteractive = setChallenge;
    return () => {
      human.onInteractive = null;
      human.mount(null);
    };
  }, [human]);

  const sentWith = [regionName, `version ${context.version ?? APP_VERSION}`, context.page ? `opened from ${PLACES[context.page]}` : null, context.doing, "your browser’s name"]
    .filter(Boolean)
    .join(" · ");
  const ready = message.trim().length >= 3 && !busy;

  const submit = async () => {
    if (!ready) return;
    setBusy(true);
    setResult(null);
    let token: string;
    try {
      token = await human.token();
    } catch {
      setBusy(false);
      setResult({ ok: false, why: "check" });
      return;
    }
    const include: FeedbackIncluded = {
      query: withQuery ? query : undefined,
      detail: withDetail ? offer?.detail : undefined,
      link: withLink ? offer?.link : undefined,
    };
    const r = await send(service, {
      turnstileToken: token,
      kind,
      message,
      contact,
      context: { ...context, version: context.version ?? APP_VERSION, userAgent: navigator.userAgent.slice(0, 300) },
      include,
    });
    setBusy(false);
    setResult(r);
  };

  if (result?.ok)
    return (
      <Sheet title="Thank you" onClose={onClose} short>
        <p>
          It’s on GitHub as issue #{result.issue}, where you can follow what happens to it.
          {contact.trim() ? " If a reply helps, it will come to the address you gave." : ""}
        </p>
        <a className="btn wide" href={result.url} target="_blank" rel="noopener noreferrer">
          See issue #{result.issue} on GitHub
        </a>
      </Sheet>
    );

  const prompt = KINDS.find((k) => k.id === kind)!.prompt;
  const mail = `mailto:${FEEDBACK_EMAIL}?subject=${encodeURIComponent(`Home Area Helper: ${KINDS.find((k) => k.id === kind)!.label}`)}&body=${encodeURIComponent(message)}`;
  return (
    <Sheet title="Report a problem or an idea" onClose={onClose} className="feedback">
      <form
        className="feedback-form"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <fieldset className="level">
          <legend>What is it?</legend>
          <div className="pills">
            {KINDS.map((k) => (
              <label key={k.id} className="pill">
                <input type="radio" name={`${id}-kind`} checked={kind === k.id} onChange={() => setKind(k.id)} />
                <span>{k.label}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="field">
          <span className="field-label">{prompt}</span>
          <textarea value={message} maxLength={MAX_MESSAGE} rows={5} onChange={(e) => setMessage(e.target.value)} />
        </label>
        {offer?.query !== undefined && (
          <div className="include">
            <label className="check">
              <input type="checkbox" checked={withQuery} onChange={(e) => setWithQuery(e.target.checked)} />
              <span>Include what you searched for</span>
            </label>
            {withQuery && <input type="text" aria-label="What you searched for" value={query} maxLength={200} onChange={(e) => setQuery(e.target.value)} />}
          </div>
        )}
        {offer?.detail && (
          <label className="check include">
            <input type="checkbox" checked={withDetail} onChange={(e) => setWithDetail(e.target.checked)} />
            <span>Include “{offer.detail}”</span>
          </label>
        )}
        {offer?.link && (
          <label className="check include">
            <input type="checkbox" checked={withLink} onChange={(e) => setWithLink(e.target.checked)} />
            <span>{offer.linkLabel ?? "Include a link to your search (its places and choices)"}</span>
          </label>
        )}
        <label className="field">
          <span className="field-label">Your email, if you’d like a reply</span>
          <input type="email" autoComplete="email" value={contact} maxLength={MAX_CONTACT} onChange={(e) => setContact(e.target.value)} />
          <span className="hint">Optional. Only the site’s author sees it.</span>
        </label>
        <p className="hint">
          Your message becomes a public issue on GitHub, without your email. Sent with it: {sentWith}.
        </p>
        <div className="human-check" ref={mount} hidden={!challenge} />
        {result && !result.ok && (
          <div role="alert">
            <p className="hint warn">{FAILED[result.why]}</p>
            <a className="link" href={mail}>
              Email {FEEDBACK_EMAIL}
            </a>
          </div>
        )}
        <button className="btn primary wide" type="submit" disabled={!ready}>
          {busy ? "Sending…" : "Send"}
        </button>
        {!busy && message.trim().length < 3 && <p className="hint">Write a few words to send it.</p>}
      </form>
    </Sheet>
  );
}
