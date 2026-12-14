import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";
import type { HumanCheck } from "../homes/turnstile";
import type { LookupRequest } from "../homes/types";
import { t } from "../words";
import { AlertForm, forgetSlots } from "./AlertForm";
import { AlertPage, shapePath } from "./AlertPage";
import { actOnAlert, type AlertState, alertRegions, createAlert, dateWords, parseFragment, searchSummary, viewAlert } from "./client";

const w = t("en-GB");
const human = () => ({ mount: () => undefined, onInteractive: null, token: () => Promise.resolve("tok") }) as unknown as HumanCheck;
const REQ: LookupRequest = { region: "us-sc", channel: "rent", polygon: { type: "Polygon", coordinates: [[[0, 0], [1, 0], [1, 1], [0, 0]]] } };
const TOKEN = `abcDEF_-12.${"0123456789abcdef".repeat(2)}`;
const reply = (status: number, body?: unknown) => vi.fn(async () => new Response(body === undefined ? null : JSON.stringify(body), { status }));

beforeEach(() => forgetSlots());

test("the client maps the service's answers", async () => {
  const body = { turnstileToken: "t", email: " a@b.co ", request: REQ };
  expect(await createAlert("https://s", body, reply(202, { status: "sent" }))).toEqual({ ok: true });
  expect(await createAlert("https://s", body, reply(409, { error: "full", freesOn: "2027-01-09" }))).toEqual({ ok: false, why: "full", freesOn: "2027-01-09" });
  expect(await createAlert("https://s", body, reply(409, { error: "exists" }))).toEqual({ ok: false, why: "exists" });
  expect(await createAlert("https://s", body, reply(429, { error: "rate" }))).toEqual({ ok: false, why: "rate" });
  expect(await createAlert("https://s", body, reply(401, { error: "turnstile" }))).toEqual({ ok: false, why: "check" });
  expect(await createAlert("https://s", body, reply(400, { error: "too_wide" }))).toEqual({ ok: false, why: "too_big" });
  expect(await createAlert("https://s", body, reply(400, { error: "bad_email" }))).toEqual({ ok: false, why: "bad_email" });
  expect(await createAlert("https://s", body, reply(503))).toEqual({ ok: false, why: "unavailable" });
  expect(await createAlert("https://s", body, vi.fn(() => Promise.reject(new TypeError("down"))))).toEqual({ ok: false, why: "offline" });
  const f = reply(202);
  await createAlert("https://s/", body, f);
  expect(f).toHaveBeenCalledWith("https://s/v1/alerts", expect.objectContaining({ method: "POST", credentials: "omit" }));
  expect(JSON.parse((f.mock.calls[0] as unknown as [string, RequestInit])[1].body as string).email).toBe("a@b.co");
  expect(await alertRegions("https://s", reply(500))).toEqual({});
  expect(await viewAlert("https://s", TOKEN, reply(404, { error: "ended" }))).toEqual({ ok: false, why: "ended" });
  const act = reply(200, { status: "deleted" });
  expect(await actOnAlert("https://s", TOKEN, "delete", act)).toEqual({ ok: true, state: { status: "deleted" } });
  expect((act.mock.calls[0] as unknown as [string])[0]).toBe("https://s/v1/alerts/act"); // the token is never in the URL
});

test("the fragment carries the token and what the email's button meant", () => {
  expect(parseFragment(`#${TOKEN}`)).toEqual({ token: TOKEN, intent: null });
  expect(parseFragment(`#${TOKEN}:stop`)).toEqual({ token: TOKEN, intent: "stop" });
  expect(parseFragment("#nonsense")).toBeNull();
  expect(parseFragment(`#${TOKEN}:explode`)).toBeNull();
  expect(parseFragment("")).toBeNull();
});

test("summaries and dates", () => {
  const money = (n: number) => `£${n.toLocaleString("en-GB")}`;
  expect(searchSummary("rent", { maxPrice: 1400, minBeds: 2 }, money)).toBe("To rent · up to £1,400 · 2+ beds");
  expect(searchSummary("buy", { minPrice: 100000, maxPrice: 200000, more: { dogs: true, bait: "either" } }, money)).toBe("For sale · £100,000–£200,000 · 1 more filter");
  expect(dateWords("2027-01-09", new Date("2027-01-01"))).toBe("9 January");
  expect(dateWords("2027-01-09", new Date("2026-12-14"))).toBe("9 January 2027");
});

function form(over: Partial<Parameters<typeof AlertForm>[0]> = {}) {
  const send = vi.fn(async () => ({ ok: true as const }));
  const load = vi.fn(async () => ({ "us-sc": { available: true } }));
  render(<AlertForm service="https://s" region="us-sc" channel="rent" filters={{ maxPrice: 2000 }} w={w} area={() => ({ request: REQ, whole: true })} load={load} send={send} check={human} {...over} />);
  return { send, load };
}

test("the form says what is kept, sends the search, and asks to confirm by email", async () => {
  const { send } = form();
  fireEvent.click(await screen.findByRole("button", { name: "Email me new homes here" }));
  expect(screen.getByText(/^To rent · up to £2,000/)).toBeInTheDocument();
  expect(screen.getByText(/only while the alert runs, then delete both/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Send confirm link" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Your email"), { target: { value: "me@example.com" } });
  fireEvent.click(screen.getByRole("button", { name: "Send confirm link" }));
  expect(await screen.findByText("Check your email to confirm. Nothing is sent until you do.")).toBeInTheDocument();
  expect(send).toHaveBeenCalledWith("https://s", { turnstileToken: "tok", email: "me@example.com", request: REQ });
});

test("a full region says when a slot frees instead of offering the button", async () => {
  form({ load: vi.fn(async () => ({ "us-sc": { available: false, freesOn: "2027-01-09" } })) });
  expect(await screen.findByText(/All email alerts here are taken; one frees on 9 January/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Email me new homes here" })).toBeNull();
});

test("nothing is shown where alerts aren't offered", async () => {
  const load = vi.fn(async () => ({ nl: { available: true } }));
  form({ load });
  await waitFor(() => expect(load).toHaveBeenCalled());
  expect(screen.queryByRole("button", { name: "Email me new homes here" })).toBeNull();
});

test("an address that has an alert can ask for its link", async () => {
  const resend = vi.fn(async () => true);
  form({ send: vi.fn(async () => ({ ok: false as const, why: "exists" as const })), resend });
  fireEvent.click(await screen.findByRole("button", { name: "Email me new homes here" }));
  fireEvent.change(screen.getByLabelText("Your email"), { target: { value: "me@example.com" } });
  fireEvent.click(screen.getByRole("button", { name: "Send confirm link" }));
  fireEvent.click(await screen.findByRole("button", { name: "Email me its link" }));
  expect(await screen.findByText("If that address has an alert, its link is on the way.")).toBeInTheDocument();
  expect(resend).toHaveBeenCalledWith("https://s", { turnstileToken: "tok", email: "me@example.com" });
});

test("too big an area asks to zoom in and can't be sent", async () => {
  form({ area: () => null });
  fireEvent.click(await screen.findByRole("button", { name: "Email me new homes here" }));
  fireEvent.change(screen.getByLabelText("Your email"), { target: { value: "me@example.com" } });
  expect(screen.getByText(/This area is too big for an alert/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Send confirm link" })).toBeDisabled();
});

const STATE: AlertState = {
  status: "pending", region: "us-sc", currency: "USD", channel: "rent", filters: { maxPrice: 2000 }, polygon: REQ.polygon as AlertState["polygon"],
  link: "https://homearea.info/us/sc#s=x", email: "m•••@example.com", expires: "2027-01-17T08:00:00Z", actions: ["confirm", "delete"],
};

test("the page changes nothing on opening, confirms on a press, and says what happened", async () => {
  const view = vi.fn(async () => ({ ok: true as const, state: STATE }));
  const act = vi.fn(async () => ({ ok: true as const, state: { ...STATE, status: "active" as const, actions: ["keep", "delete"] as AlertState["actions"] } }));
  render(<AlertPage hash={`#${TOKEN}:confirm`} service="https://s" view={view} act={act} />);
  expect(await screen.findByText("Not confirmed yet: nothing is sent until you confirm.")).toBeInTheDocument();
  expect(act).not.toHaveBeenCalled();
  expect(screen.getByText("To rent · up to $2,000 · South Carolina")).toBeInTheDocument();
  expect(screen.getByText("Emails go to m•••@example.com.")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Confirm the alert" }));
  expect(await screen.findByText("Confirmed. The first email comes when a new home that fits is listed.")).toBeInTheDocument();
  expect(act).toHaveBeenCalledWith("https://s", TOKEN, "confirm");
  expect(screen.getByRole("button", { name: "Keep it for 30 more days" })).toBeInTheDocument();
});

test("stopping deletes, and a bad link names nothing", async () => {
  const act = vi.fn(async () => ({ ok: true as const, state: { status: "deleted" as const } }));
  const { unmount } = render(<AlertPage hash={`#${TOKEN}`} service="https://s" view={vi.fn(async () => ({ ok: true as const, state: STATE }))} act={act} />);
  fireEvent.click(await screen.findByRole("button", { name: "Stop and delete" }));
  expect(await screen.findByRole("heading", { name: "Alert stopped" })).toBeInTheDocument();
  unmount();
  const view = vi.fn();
  render(<AlertPage hash="#garbage" service="https://s" view={view} />);
  expect(screen.getByText("This alert has ended, or the link is out of date.")).toBeInTheDocument();
  expect(view).not.toHaveBeenCalled();
});

test("the outline is drawn from the polygon", () => {
  const { d, w: width, h } = shapePath([[[0, 0], [2, 0], [2, 1], [0, 1], [0, 0]]], 100);
  expect(d.startsWith("M0.0 ")).toBe(true);
  expect(width).toBeCloseTo(100);
  expect(h).toBeCloseTo(50);
});
