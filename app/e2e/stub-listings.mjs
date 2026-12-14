// A stand-in for the listings service (listings/README.md) for the e2e tests and local work:
// sessions, listings and email alerts, with the same answers' shape, with made-up homes on a fixed lattice so
// a request always gets the same ones. It never calls anything. No dependencies.
import { createServer } from "node:http";

const port = Number(process.env.PORT ?? 8798);
const delay = Number(process.env.STUB_DELAY_MS ?? 120);
const CELL = 0.05;
const STEP = Number(process.env.STUB_STEP ?? 0.006); // one made-up home about every 600 m
const STREETS = ["Wentworth St", "King St", "Rutledge Ave", "Bull St", "Ashley Ave", "Coming St", "Spring St", "Cannon St", "Line St", "Montagu St"];

// a small deterministic hash of two lattice numbers, 0..1
function rnd(i, j, salt = 0) {
  let h = (i * 374761393 + j * 668265263 + salt * 2147483647) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

function inRing(x, y, ring) {
  let inside = false;
  for (let a = 0, b = ring.length - 1; a < ring.length; b = a++) {
    const [xa, ya] = ring[a];
    const [xb, yb] = ring[b];
    if (ya > y !== yb > y && x < ((xb - xa) * (y - ya)) / (yb - ya) + xa) inside = !inside;
  }
  return inside;
}
const inPolygon = (x, y, rings) => inRing(x, y, rings[0]) && !rings.slice(1).some((r) => inRing(x, y, r));

function homesIn(rings, channel, filters = {}) {
  const xs = rings[0].map((p) => p[0]);
  const ys = rings[0].map((p) => p[1]);
  const [w, e, s, n] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const cells = (Math.floor(e / CELL) - Math.floor(w / CELL) + 1) * (Math.floor(n / CELL) - Math.floor(s / CELL) + 1);
  if (cells > 16) return { error: "too_wide" };
  const out = [];
  const without = {};
  const rent = channel === "rent";
  for (let i = Math.ceil(w / STEP); i * STEP <= e; i++)
    for (let j = Math.ceil(s / STEP); j * STEP <= n; j++) {
      const lon = Math.round((i * STEP + (rnd(i, j, 1) - 0.5) * STEP * 0.8) * 1e6) / 1e6;
      const lat = Math.round((j * STEP + (rnd(i, j, 2) - 0.5) * STEP * 0.8) * 1e6) / 1e6;
      if (!inPolygon(lon, lat, rings)) continue;
      // one lattice point in nine is a building with three homes at the same spot
      const here = rnd(i, j, 3) < 0.11 ? 3 : 1;
      for (let k = 0; k < here; k++) {
        const r = rnd(i, j, 10 + k);
        const beds = Math.floor(rnd(i, j, 20 + k) * 5);
        const id = `stub:${channel}:${i}:${j}:${k}`;
        const address = `${100 + Math.floor(r * 400)} ${STREETS[Math.abs(i * 7 + j * 3 + k) % STREETS.length]}${here > 1 ? ` Unit ${k + 1}` : ""}`;
        const home = { id, lat, lon, url: `https://www.redfin.com/SC/Charleston/home/${Math.abs(i * 1000 + j) % 100000}${k}`, source: "redfin", currency: "USD", address };
        if (rent) {
          home.pricePeriod = "month";
          if (rnd(i, j, 30 + k) < 0.2) home.units = { minPrice: 1200 + Math.round(r * 20) * 50, maxPrice: 3400, minBeds: 0, maxBeds: 3 };
          else Object.assign(home, { price: 1100 + Math.round(r * 60) * 50 + beds * 250, beds, baths: 1 + Math.floor(beds / 2), sqft: 550 + beds * 320 });
          // half are houses (whole ones unless they're a unit); some apartments are student blocks; some allow dogs
          const kind = rnd(i, j, 40 + k);
          const house = here === 1 && kind < 0.5;
          home.type = house ? "house" : "flat";
          home.tags = [house ? "house" : "apartment"];
          if (house) home.tags.push("wholeHouse");
          else if (kind > 0.8) home.tags.push("student");
          else if (kind > 0.72 && home.price) {
            // a possible bait listing (listings/hah_listings/bait.py): cheap, its words copied at addresses that don't exist
            Object.assign(home, { price: 650 + beds * 50, extra: { bait: { copies: 396, copiesNotFound: 0.9, notFound: true } } });
            home.tags.push("bait");
          }
          if (rnd(i, j, 41 + k) < 0.4) home.tags.push("dogs");
        } else if (rnd(i, j, 31 + k) < 0.04) {
          // a listing with almost nothing: no price, beds or photo
          home.type = "land";
        } else {
          Object.assign(home, { price: 285000 + Math.round(r * r * 180) * 10000 + beds * 45000, beds: beds + 1, baths: 1 + Math.floor(beds / 2) + (rnd(i, j, 32) < 0.3 ? 0.5 : 0), sqft: 800 + beds * 450 + Math.round(r * 300) });
          Object.assign(home, { type: here > 1 ? "flat" : rnd(i, j, 33) < 0.2 ? "townhouse" : "house", yearBuilt: 1850 + Math.floor(r * 170), status: rnd(i, j, 34 + k) < 0.1 ? "Pending" : "Active" });
          // about half the homes for sale have a photo (as Redfin's do); the host never resolves unless a test serves it
          if (rnd(i, j, 35 + k) < 0.5) home.photo = `https://photos.stub.invalid/${(Math.abs(i + j + k) % 4) + 1}.jpg`;
        }
        const price = home.price ?? home.units?.minPrice;
        const b = home.beds ?? home.units?.maxBeds;
        if (filters.minPrice != null && (price == null || (home.units?.maxPrice ?? price) < filters.minPrice)) continue;
        if (filters.maxPrice != null && (price == null || price > filters.maxPrice)) continue;
        if (filters.minBeds != null && (b == null || b < filters.minBeds)) continue;
        if (filters.maxBeds != null && (home.beds ?? home.units?.minBeds ?? 99) > filters.maxBeds) continue;
        // filters.json filters, as the service applies them, for the few tags made here
        const tags = home.tags ?? [];
        const failed = Object.entries(filters.more ?? {}).filter(([id, v]) => {
          if (v === "either") return false;
          if (id === "types") return tags.some((t) => ["house", "apartment"].includes(t)) && !String(v).split(",").some((t) => tags.includes(t));
          if (["student", "incomeRestricted", "senior", "military", "roomShare", "bait"].includes(id)) return v === "hide" ? tags.includes(id) : !tags.includes(id);
          return !tags.includes(id);
        }).map(([id]) => id);
        if (failed.length === 1) without[failed[0]] = (without[failed[0]] ?? 0) + 1;
        if (failed.length) continue;
        out.push(home);
      }
    }
  return { listings: out.slice(0, 350), truncated: out.length > 350, without };
}

// Email alerts (listings alerts.py), in memory: an address "full@…" finds the region full; no email is sent.
// Each alert's token is the next fixed-shape one; GET /stub/alerts lists them for the tests.
const alerts = new Map();
let made = 0;
const tokenFor = (n) => `stub${String(n).padStart(6, "0")}.${String(n).padStart(32, "0")}`;
function alertState(a) {
  return { status: a.status, region: a.request.region, currency: "USD", channel: a.request.channel, filters: a.request.filters ?? {}, polygon: a.request.polygon, link: a.link ?? null, email: `${a.email[0]}•••@${a.email.split("@")[1]}`, expires: new Date(a.expires).toISOString(), actions: a.status === "pending" ? ["confirm", "delete"] : ["keep", "delete"] };
}

const send = (res, status, body) => {
  res.writeHead(status, { "Content-Type": "application/json" });
  res.end(JSON.stringify(body));
};

createServer((req, res) => {
  res.setHeader("Access-Control-Allow-Origin", req.headers.origin ?? "*");
  res.setHeader("Access-Control-Allow-Headers", "Authorization, Content-Type");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  if (req.method === "OPTIONS") return res.writeHead(204).end();
  let raw = "";
  req.on("data", (c) => (raw += c));
  req.on("end", () => {
    let body;
    try {
      body = JSON.parse(raw || "{}");
    } catch {
      return send(res, 400, { error: "bad_request" });
    }
    const path = new URL(req.url, "http://x").pathname;
    if (req.method === "POST" && path === "/v1/session") {
      if (!body.turnstileToken) return send(res, 401, { error: "turnstile" });
      return send(res, 200, { token: "stub-session", expiresAt: Math.floor(Date.now() / 1000) + 1800, lookupsLeft: 30 });
    }
    if (req.method === "POST" && path === "/v1/listings") {
      if (req.headers.authorization !== "Bearer stub-session") return send(res, 401, { error: "session" });
      const extra = Object.keys(body).filter((k) => !["region", "channel", "polygon", "filters"].includes(k));
      const rings = body.polygon?.coordinates;
      if (extra.length || !body.region || !["buy", "rent"].includes(body.channel) || body.polygon?.type !== "Polygon" || !Array.isArray(rings?.[0])) return send(res, 400, { error: "bad_request" });
      const found = homesIn(rings, body.channel, body.filters);
      if (found.error) return send(res, 400, { error: found.error });
      return setTimeout(
        () =>
          send(res, 200, {
            source: "redfin",
            fetchedAt: new Date().toISOString(),
            cached: true,
            partial: false,
            incomplete: false,
            truncated: found.truncated,
            fields: ["price", "beds", "baths", "sqft", "address", "type", "photo"],
            attribution: { text: "Listings via Redfin", url: "https://www.redfin.com" },
            listings: found.listings,
            ...(Object.keys(found.without).length ? { without: found.without } : {}),
            lookupsLeft: 25,
          }),
        delay,
      );
    }
    if (req.method === "GET" && path === "/v1/alerts/regions") return send(res, 200, { "us-sc": { available: true }, nl: { available: false, freesOn: "2027-01-09" } });
    if (req.method === "GET" && path === "/stub/alerts") return send(res, 200, [...alerts.entries()].map(([token, a]) => ({ token, email: a.email, status: a.status, request: a.request, link: a.link })));
    if (req.method === "POST" && path === "/v1/alerts") {
      if (!body.turnstileToken) return send(res, 401, { error: "turnstile" });
      const email = String(body.email ?? "").trim().toLowerCase();
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(email)) return send(res, 400, { error: "bad_email" });
      if (email.startsWith("full@")) return send(res, 409, { error: "full", freesOn: "2027-01-09" });
      if ([...alerts.values()].some((a) => a.email === email)) return send(res, 409, { error: "exists" });
      const rings = body.request?.polygon?.coordinates;
      if (!Array.isArray(rings?.[0])) return send(res, 400, { error: "bad_request" });
      alerts.set(tokenFor(++made), { email, request: body.request, link: body.link, status: "pending", expires: Date.now() + 48 * 3600e3 });
      return send(res, 202, { status: "sent" });
    }
    if (req.method === "POST" && path === "/v1/alerts/resend") return send(res, 202, { status: "sent" });
    if (req.method === "POST" && (path === "/v1/alerts/view" || path === "/v1/alerts/act")) {
      const a = alerts.get(body.token);
      if (!a) return send(res, 404, { error: "ended" });
      if (path.endsWith("/view")) return send(res, 200, alertState(a));
      if (body.action === "delete") {
        alerts.delete(body.token);
        return send(res, 200, { status: "deleted" });
      }
      if (!["confirm", "keep"].includes(body.action)) return send(res, 400, { error: "bad_request" });
      Object.assign(a, { status: "active", expires: Date.now() + 30 * 86400e3 });
      return send(res, 200, alertState(a));
    }
    send(res, 404, { error: "not_found" });
  });
}).listen(port, () => console.log(`stub listings on http://localhost:${port}`));
