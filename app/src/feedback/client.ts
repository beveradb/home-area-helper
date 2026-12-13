/**
 * "Report a problem": the form's request to the listings service, which files it as a GitHub issue
 * in the public repo (listings/hah_listings/feedback.py). Only what the form shows is sent.
 */

export type FeedbackKind = "broken" | "idea" | "other";

/** Where the form was opened, and what the app says was happening: shown to the person before sending. */
export interface FeedbackContext {
  region?: string;
  version?: string;
  page?: "info" | "homes" | "why" | "search" | "areas" | "about";
  doing?: string;
}

/** Search contents, sent only when the person ticks to include them. */
export interface FeedbackIncluded {
  query?: string;
  detail?: string;
  link?: string;
}

export interface FeedbackBody {
  turnstileToken: string;
  kind: FeedbackKind;
  message: string;
  contact?: string;
  context: FeedbackContext & { userAgent?: string };
  include?: FeedbackIncluded;
}

export type FeedbackResult = { ok: true; issue: number; url: string } | { ok: false; why: "rate" | "check" | "unavailable" | "bad" | "offline" };

export const MAX_MESSAGE = 2000;
export const MAX_CONTACT = 200;

/** Drops empty fields; trims the message. */
export function bodyOf(b: FeedbackBody): FeedbackBody {
  const out: FeedbackBody = { turnstileToken: b.turnstileToken, kind: b.kind, message: b.message.trim().slice(0, MAX_MESSAGE), context: {} };
  for (const [k, v] of Object.entries(b.context)) if (v) (out.context as Record<string, string>)[k] = v;
  const contact = b.contact?.trim();
  if (contact) out.contact = contact.slice(0, MAX_CONTACT);
  const inc = Object.fromEntries(Object.entries(b.include ?? {}).filter(([, v]) => typeof v === "string" && v.trim()));
  if (Object.keys(inc).length) out.include = inc;
  return out;
}

export async function sendFeedback(base: string, body: FeedbackBody, fetchImpl: typeof fetch = fetch): Promise<FeedbackResult> {
  let r: Response;
  try {
    r = await fetchImpl(`${base.replace(/\/$/, "")}/v1/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(bodyOf(body)),
      credentials: "omit",
    });
  } catch {
    return { ok: false, why: "offline" };
  }
  if (r.ok) {
    const j = (await r.json()) as { issue: number; url: string };
    return { ok: true, issue: j.issue, url: j.url };
  }
  if (r.status === 429) return { ok: false, why: "rate" };
  if (r.status === 401) return { ok: false, why: "check" };
  if (r.status === 400 || r.status === 413) return { ok: false, why: "bad" };
  return { ok: false, why: "unavailable" };
}
