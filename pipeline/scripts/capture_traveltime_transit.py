"""Capture TravelTime's public transport areas for a region, as the accuracy reference for our own
timetables (engine/bench/transit-accuracy.ts; docs/ACCURACY.md).

    uv run python scripts/capture_traveltime_transit.py nl --date 2026-12-15 [--tz +01:00]

Arrive-by searches at the region's arrive-by time on the build's service date (transit-meta.json),
for each origin in ORIGINS[region] x mode x minutes. Responses are kept privately in the data cache
(``transit/refs/<region>-traveltime.geojson``), never published.

Every request goes through the listings service's guard (``listings/hah_listings/guarded.py``;
Andrew, 2026-12-07: no direct calls): a request asked before is answered from its record for
nothing, and the service enforces our caps (10 a day, 90 a month). Needs ADMIN_TOKEN (the
service's operator token) in the environment; ``--via`` names the service.

**The key allows 100 hits a month** (and 120 a minute). Ask Andrew before running this, and say
how many searches it will make: ``--max-hits`` must be given and the run refuses to plan more.
It stops at the first 429 (it may be the monthly cap: never retry) and saves what it has after
every search, so nothing already paid for is lost.
"""

from __future__ import annotations

import argparse
import json
import os
import time

import requests

from hah.sources import USER_AGENT, cache_dir

# (label, lon, lat): city centres, a suburb or two, and smaller towns, so sparse service is tested too
ORIGINS = {
    "nl": [
        ("Utrecht Centraal", 5.1101, 52.0894),
        ("Utrecht Science Park", 5.1745, 52.0855),
        ("Amsterdam Dam", 4.8926, 52.3731),
        ("Amsterdam Zuidas", 4.8730, 52.3380),
        ("Rotterdam Coolsingel", 4.4777, 51.9225),
        ("Den Haag Centrum", 4.3130, 52.0790),
        ("Eindhoven Centrum", 5.4790, 51.4381),
        ("Groningen Grote Markt", 6.5680, 53.2190),
        ("Zwolle Centrum", 6.0940, 52.5130),
        ("Nijmegen Centrum", 5.8640, 51.8460),
        ("Leiden Centrum", 4.4900, 52.1600),
        ("Maastricht Vrijthof", 5.6880, 50.8490),
        ("Enschede Centrum", 6.8940, 52.2210),
        ("Almere Centrum", 5.2180, 52.3720),
        ("Schiphol Plaza", 4.7610, 52.3090),
        ("Zeist", 5.2330, 52.0890),
        ("Assen", 6.5620, 52.9930),
        ("Hoorn", 5.0590, 52.6420),
        ("Middelburg", 3.6100, 51.4990),
        ("Veenendaal", 5.5560, 52.0270),
    ],
    "gb": [
        ("Trafalgar Square", -0.1281, 51.5080),
        ("Canary Wharf", -0.0195, 51.5049),
        ("Manchester Piccadilly Gardens", -2.2368, 53.4810),
        ("Leeds City Square", -1.5466, 53.7958),
        ("Birmingham New Street", -1.8990, 52.4778),
        ("Glasgow George Square", -4.2502, 55.8612),
        ("Edinburgh Princes Street", -3.1960, 55.9520),
        ("Cardiff Queen Street", -3.1750, 51.4820),
        ("Bristol Temple Meads", -2.5810, 51.4490),
        ("Peterborough Cathedral Square", -0.2426, 52.5726),
        ("Norwich Market", 1.2930, 52.6290),
        ("Kendal", -2.7470, 54.3280),
    ],
    "us-sc": [("Columbia Main St", -81.0348, 33.9988), ("Charleston King St", -79.9370, 32.7830), ("Greenville Main St", -82.3990, 34.8510),
              ("Rock Hill", -81.0251, 34.9249), ("Spartanburg", -81.9320, 34.9496), ("Myrtle Beach", -78.8867, 33.6891)],
    "us-nc": [("Raleigh Fayetteville St", -78.6390, 35.7770), ("Durham downtown", -78.9020, 35.9960), ("Charlotte uptown", -80.8431, 35.2271),
              ("UNC Chapel Hill", -79.0469, 35.9049), ("Greensboro", -79.7920, 36.0726), ("Asheville", -82.5540, 35.5951)],
    "us-tx": [("UT Austin", -97.7341, 30.2849), ("Downtown Houston", -95.3632, 29.7589), ("Downtown Dallas", -96.7970, 32.7767),
              ("San Antonio downtown", -98.4936, 29.4241), ("Fort Worth downtown", -97.3308, 32.7555), ("El Paso downtown", -106.4850, 31.7587)],
    "us-ny": [("Midtown Manhattan", -73.9851, 40.7549), ("Downtown Brooklyn", -73.9874, 40.6928), ("Flushing", -73.8303, 40.7590),
              ("Buffalo downtown", -78.8784, 42.8864), ("Rochester downtown", -77.6088, 43.1566), ("Albany downtown", -73.7562, 42.6526)],
    "us-ca": [("Downtown Los Angeles", -118.2437, 34.0522), ("Santa Monica", -118.4912, 34.0195), ("San Francisco Market St", -122.4064, 37.7853),
              ("Oakland downtown", -122.2711, 37.8044), ("San Jose downtown", -121.8863, 37.3382), ("San Diego downtown", -117.1611, 32.7157)],
}
MODES = {"transit": "public_transport", "bus": "bus", "train": "train"}
MINUTES = [30, 60]



def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("region")
    p.add_argument("--date", required=True, help="service date, YYYY-MM-DD (transit-meta.json)")
    p.add_argument("--tz", default="+01:00", help="UTC offset on that date")
    p.add_argument("--arrive", default="09:00")
    p.add_argument("--modes", default=",".join(MODES))
    p.add_argument("--minutes", default=",".join(map(str, MINUTES)))
    p.add_argument("--via", default="https://listings.homearea.info", help="the listings service (its guard makes the calls)")
    p.add_argument("--max-hits", type=int, required=True, help="the most searches this run may make (the key allows 100 a month)")
    p.add_argument("--origins", type=int, default=0, help="only the first N origins (0: all)")
    a = p.parse_args()
    headers = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}",
               "Content-Type": "application/json", "Accept": "application/geo+json", "User-Agent": USER_AGENT}
    arrival = f"{a.date}T{a.arrive}:00{a.tz}"
    searches = []
    for label, lon, lat in ORIGINS[a.region][: a.origins or None]:
        for mode in a.modes.split(","):
            for minutes in map(int, a.minutes.split(",")):
                searches.append({"id": f"{mode}|{minutes}|{label}", "coords": {"lat": lat, "lng": lon},
                                 "transportation": {"type": MODES[mode]}, "arrival_time": arrival, "travel_time": minutes * 60})
    if len(searches) > a.max_hits:
        raise SystemExit(f"{len(searches)} searches planned, over --max-hits {a.max_hits}: use fewer origins, modes or minutes")
    out = cache_dir() / "transit" / "refs" / f"{a.region}-traveltime.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    features = json.loads(out.read_text())["features"] if out.exists() else []
    # a search is the same only with the same mode, minutes, place, point and arrival time
    def ident(mode, minutes, label, origin, arrival):
        return (mode, int(minutes), label, round(origin[0], 6), round(origin[1], 6), arrival)

    done = {ident(p["mode"], p["minutes"], p["label"], p["origin"], p["arrival_time"]) for p in (f["properties"] for f in features)}
    searches = [x for x in searches
                if ident(*x["id"].split("|", 2)[:1], int(x["id"].split("|")[1]), x["id"].split("|", 2)[2],
                         [x["coords"]["lng"], x["coords"]["lat"]], x["arrival_time"]) not in done]
    print(f"{len(searches)} searches to make ({len(done)} already captured)", flush=True)
    for i in range(0, len(searches), 1):
        batch = searches[i:i + 1]
        r = requests.post(f"{a.via.rstrip('/')}/v1/traveltime/time-map", headers=headers, json={"arrival_searches": batch}, timeout=180)
        if r.status_code == 429:  # our guard's cap, or TravelTime's: stop either way
            raise SystemExit(f"429 from TravelTime after {i} searches: stopping (it may be the monthly cap). Saved {len(features)}.")
        r.raise_for_status()
        for f in r.json()["features"]:
            mode, minutes, label = f["properties"]["search_id"].split("|", 2)
            s = next(x for x in batch if x["id"] == f["properties"]["search_id"])
            f["properties"] = {"mode": mode, "minutes": int(minutes), "label": label,
                               "origin": [s["coords"]["lng"], s["coords"]["lat"]], "arrival_time": arrival}
            features.append(f)
        out.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
        print(f"{i + len(batch)}/{len(searches)}", flush=True)
        time.sleep(2)
    print(f"wrote {len(features)} areas to {out}")


if __name__ == "__main__":
    main()
