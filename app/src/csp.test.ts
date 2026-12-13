import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "vitest";
import { CF_BEACON, GOATCOUNTER } from "./analytics";
import { TURNSTILE_SCRIPT } from "./homes/turnstile";

// The page may fetch only from its own origin and the data host, with two exceptions that
// exist for homes on the map and are used only once someone asks for homes: the listings
// service (and the photo hosts of the sources it uses), and Cloudflare Turnstile. And the two
// cookieless counters (analytics.ts, docs/ANALYTICS.md), used on homearea.info only: Cloudflare
// Web Analytics' beacon (script from static.cloudflareinsights.com, reports to cloudflareinsights.com)
// and GoatCounter's counter (homearea.goatcounter.com).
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
    "script-src": ["'self'", "https://challenges.cloudflare.com", "https://static.cloudflareinsights.com"],
    "worker-src": ["'self'", "blob:"],
    "style-src": ["'self'", "'unsafe-inline'"],
    // Redfin's photo CDN, Realtor.com's (ap.rdcpix.com, ar.rdcpix.com and its other lettered hosts),
    // Funda's (the Netherlands: cloud.funda.nl/tiara-media/…), homes.co.nz's (New Zealand: one bucket
    // on a host it shares with the rest of Amazon S3, so the bucket's path is named, not the whole host),
    // view.com.au's (Australia: the site's own host, so only its listing-images folder), Oikotie's
    // (Finland), HomeQ's (Sweden), Bien'ici's (France) and Sreality's (Czechia: one host of Seznam's
    // image network, the only one its listing photos came from)
    "img-src": [
      "'self'", "data:", "blob:", "https://ssl.cdn-redfin.com", "https://*.rdcpix.com", "https://cloud.funda.nl", "https://s3-ap-southeast-2.amazonaws.com/homes-listing-images/",
      "https://view.com.au/viewstatic/images/", "https://cdn.asunnot.oikotie.fi", "https://media.homeq.se",
      "https://file.bienici.com", "https://d18-a.sdn.cz",
      "https://media.daft.ie", "https://media.propertypal.com", "https://images.boligsiden.dk", "https://image-lambda.boligportal.dk", "https://static.fotocasa.es/images/ads/", "https://pictures.immobilienscout24.de",
      // Centaline's (Hong Kong: listing photos on hkvrdata, a few on hkcdn)
      "https://hkvrdata.centanet.com", "https://hkcdn.centanet.com",
      // Casa Sapo's (Portugal)
      "https://media.casasapo.pt",
      // Flatfox's (Switzerland)
      "https://flatfox.ch/thumb/",
      // City24's (Estonia)
      "https://static.img-city24.ee/object/",
      // Inmuebles24's (Mexico: Navent's image CDN, the listings' folder only) and Casas y Terrenos' (Mexico)
      "https://img10.naventcdn.com/avisos/", "https://cyt-media.s3.amazonaws.com", "https://cyt-media.s3-us-west-2.amazonaws.com", "https://cdn.casasyterrenos.com",
      // willhaben's (Austria: its listing photos under /mmo/)
      "https://cache.willhaben.at/mmo/",
      // Goplaceit's and Portal Inmobiliario's (Chile)
      "https://goplaceit.s3.amazonaws.com", "https://gpi-resized-img.s3.amazonaws.com", "https://http2.mlstatic.com",
      // Otodom's (Poland: OLX Group's image service, its files only)
      "https://ireland.apollo.olxcdn.com/v1/files/",
      // Subito's (Italy: its listing photos under the ads' images path)
      "https://images.sbito.it/api/v1/sbt-ads-images-pro/",
      // 99.co's (Singapore)
      "https://pic2.99.co",
      // QuintoAndar's (Brazil: its listing photos under /img/)
      "https://www.quintoandar.com.br/img/",
    ],
    "font-src": ["'self'"],
    "connect-src": ["'self'", "https://data.homearea.info", "https://listings.homearea.info", "https://cloudflareinsights.com", "https://homearea.goatcounter.com"],
    "frame-src": ["https://challenges.cloudflare.com"],
    "frame-ancestors": ["'none'"],
    "base-uri": ["'self'"],
  });
  expect(new URL(TURNSTILE_SCRIPT).origin).toBe("https://challenges.cloudflare.com");
  expect(new URL(CF_BEACON).origin).toBe("https://static.cloudflareinsights.com");
  expect(new URL(GOATCOUNTER).origin).toBe("https://homearea.goatcounter.com");
});

test("assets are not given a long cache lifetime in _headers", () => {
  // Pages answers a missing /assets/ file with the app's HTML (single-page fallback). During a
  // deploy switch-over a browser can ask for a new script a moment before it exists; with a
  // year-long "immutable" header that HTML was cached under the script's address, at the edge
  // and in browsers, and the site showed a blank page (2026-12-01). Pages' default
  // (max-age=0, must-revalidate, with an ETag) revalidates instead.
  const headers = readFileSync(resolve(process.cwd(), "public/_headers"), "utf8");
  expect(headers).not.toMatch(/immutable/i);
  expect(headers).not.toMatch(/max-age=(?!0\b)\d{3,}/);
});
