import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import type { HumanCheck } from "../homes/turnstile";
import { bodyOf, type FeedbackBody, sendFeedback } from "./client";
import { FeedbackSheet } from "./FeedbackSheet";

const human = (token: string | Error = "tok") =>
  ({
    mount: () => undefined,
    onInteractive: null,
    token: () => (token instanceof Error ? Promise.reject(token) : Promise.resolve(token)),
  }) as unknown as HumanCheck;

function setup(props: Partial<Parameters<typeof FeedbackSheet>[0]> = {}) {
  const send = vi.fn(async (_base: string, _b: FeedbackBody) => ({ ok: true as const, issue: 151, url: "https://github.com/beveradb/home-area-helper/issues/151" }));
  render(
    <FeedbackSheet
      context={{ region: "nir", page: "homes", doing: "Homes: none came back" }}
      regionName="Northern Ireland"
      onClose={() => undefined}
      send={send}
      check={() => human()}
      {...props}
    />,
  );
  return send;
}

const type = (name: RegExp | string, value: string) => fireEvent.change(screen.getByRole("textbox", { name }), { target: { value } });

test("says what goes with the message before it is sent, and that the issue is public", () => {
  setup();
  expect(screen.getByText(/becomes a public issue on GitHub, without your email/)).toBeInTheDocument();
  expect(screen.getByText(/Sent with it: Northern Ireland · version \S+ · opened from Homes · Homes: none came back · your browser’s name/)).toBeInTheDocument();
});

test("Send waits for a few words", () => {
  setup();
  expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  expect(screen.getByText("Write a few words to send it.")).toBeInTheDocument();
  type("What went wrong?", "No homes in Belfast");
  expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
});

test("sends the message, the kind, the context and a contact; then says where it is", async () => {
  const send = setup();
  fireEvent.click(screen.getByRole("radio", { name: "An idea" }));
  type("What would help?", "Show bus stops");
  fireEvent.change(screen.getByLabelText(/Your email/), { target: { value: "me@example.com" } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByRole("heading", { name: "Thank you" });
  const body = send.mock.calls[0][1];
  expect(body).toMatchObject({ turnstileToken: "tok", kind: "idea", message: "Show bus stops", contact: "me@example.com" });
  expect(body.context).toMatchObject({ region: "nir", page: "homes", doing: "Homes: none came back" });
  expect(body.include).toEqual({ query: undefined, detail: undefined, link: undefined });
  expect(screen.getByRole("link", { name: "See issue #151 on GitHub" })).toHaveAttribute("href", "https://github.com/beveradb/home-area-helper/issues/151");
});

test("search contents are offered, unticked, and sent only when ticked (and as edited)", async () => {
  const send = setup({ context: { page: "search" }, offer: { query: "Ormeau Rd", link: "https://homearea.info/nir#s=abc" } });
  type("What went wrong?", "Can't find my street");
  expect(screen.queryByRole("textbox", { name: "What you searched for" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox", { name: "Include what you searched for" }));
  type("What you searched for", "Ormeau Road");
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await screen.findByRole("heading", { name: "Thank you" });
  expect(send.mock.calls[0][1].include).toEqual({ query: "Ormeau Road", detail: undefined, link: undefined });
});

test("a failed send says why and offers email", async () => {
  const send = vi.fn(async () => ({ ok: false as const, why: "rate" as const }));
  setup({ send });
  type("What went wrong?", "Broken");
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/try again in an hour/i);
  expect(screen.getByRole("link", { name: "Email feedback@homearea.info" })).toHaveAttribute("href", expect.stringMatching(/^mailto:feedback@homearea\.info\?subject=/));
});

test("the person check failing is said, and nothing is sent", async () => {
  const send = setup({ check: () => human(new Error("blocked")) });
  type("What went wrong?", "Broken");
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(/content blocker/);
  expect(send).not.toHaveBeenCalled();
});

test("the request: empty fields dropped, to the service's /v1/feedback, without cookies", async () => {
  expect(bodyOf({ turnstileToken: "t", kind: "other", message: "  hi there ", contact: " ", context: { region: "gb", doing: "" }, include: { query: "", link: undefined } })).toEqual({
    turnstileToken: "t",
    kind: "other",
    message: "hi there",
    context: { region: "gb" },
  });
  const fetchImpl = vi.fn(async () => new Response(JSON.stringify({ issue: 7, url: "u" }), { status: 200 }));
  expect(await sendFeedback("https://listings.example/", { turnstileToken: "t", kind: "broken", message: "abc", context: {} }, fetchImpl as unknown as typeof fetch)).toEqual({ ok: true, issue: 7, url: "u" });
  const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
  expect(url).toBe("https://listings.example/v1/feedback");
  expect(init.credentials).toBe("omit");
  for (const [status, why] of [[429, "rate"], [401, "check"], [400, "bad"], [503, "unavailable"]] as const) {
    const f = vi.fn(async () => new Response("{}", { status }));
    expect(await sendFeedback("https://x", { turnstileToken: "t", kind: "broken", message: "abc", context: {} }, f as unknown as typeof fetch)).toEqual({ ok: false, why });
  }
  const down = vi.fn(async () => {
    throw new TypeError("offline");
  });
  expect(await sendFeedback("https://x", { turnstileToken: "t", kind: "broken", message: "abc", context: {} }, down as unknown as typeof fetch)).toEqual({ ok: false, why: "offline" });
  await waitFor(() => undefined);
});
