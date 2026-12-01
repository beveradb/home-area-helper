import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "vitest";
import { TURNSTILE_SCRIPT } from "./homes/turnstile";

// The page may fetch only from its own origin and the data host, with two exceptions that
// exist for homes on the map and are used only once someone asks for homes: the listings
// service (and the photo hosts of the sources it uses), and Cloudflare Turnstile.
// Adding anything here is a decision about the product's privacy promise, not a build fix.
test("the Content-Security-Policy allows exactly what the app needs", () => {
  const headers = readFileSync(resolve(process.cwd(), "public/_headers"), "utf8") // vitest runs from app/;
  const line = headers.split("\n").find((l) => l.trim().startsWith("Content-Security-Policy:"));
  const policy = Object.fromEntries(
    line!
      .trim()
      .replace("Content-Security-Policy:", "")
      .split(";")
      .map((d) => d.trim().split(/\s+/))
      .map(([name, ...values]) => [name, values]),
  );
  expect(policy).toEqual({
    "default-src": ["'self'"],
    "script-src": ["'self'", "https://challenges.cloudflare.com"],
    "worker-src": ["'self'", "blob:"],
    "style-src": ["'self'", "'unsafe-inline'"],
    // Redfin's photo CDN, and Realtor.com's (ap.rdcpix.com, ar.rdcpix.com and its other lettered hosts)
    "img-src": ["'self'", "data:", "blob:", "https://ssl.cdn-redfin.com", "https://*.rdcpix.com"],
    "font-src": ["'self'"],
    "connect-src": ["'self'", "https://data.homearea.info", "https://listings.homearea.info"],
    "frame-src": ["https://challenges.cloudflare.com"],
    "frame-ancestors": ["'none'"],
    "base-uri": ["'self'"],
  });
  expect(new URL(TURNSTILE_SCRIPT).origin).toBe("https://challenges.cloudflare.com");
});
