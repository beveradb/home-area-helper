# Whole house from the listing's words; possible bait listings — 2026-12-05

**Project:** home-area-helper (homearea.info)   **Branch/commit:** main @ 570d529 (PR #66)   **Status:** shipped as app 2.17.0 and listings 0.4.0 (hf2, deployed first with `deploy.sh`); contract check 20/20; post-deploy live checks passed

## Summary
Andrew's deliberately unrealistic test search (a whole house to rent near UT Austin, 1+ bed,
≤ $1,500) showed 9 "whole houses"; the six he checked were apartments and condos. Redfin types
rentals as the lister chooses, and our check only looked for a unit in the address. Three of the
six were part of a bait operation. He asked for a better whole-house check and a way to warn about
and filter out likely scams, then went autonomous.

## Andrew's decisions (2026-12-05)
- **The address is a weak signal:** his own Austin back house (500 sq ft, its own yard) was
  "Unit B" on the lease; "if a description describes something as an 'apartment' or 'condo' that
  is pretty clear".
- **A duplex half counts as a whole house** ("1: yes").
- **Possible bait listings are hidden by default** ("2: yes hide"), like student housing.

## What changed (PR #66)
- `listings/hah_listings/tags.py` `whole_house`: the description decides when it says anything
  (apartment, condo, apartment complex, second-floor unit, fourplex, "our apartments" → no;
  cottage, back house, detached, no shared walls → yes, even with "Unit B"; "isn't an apartment"
  negates); otherwise a big building's unit number (203, H201, D-203) → no; else yes. On 766
  cached "house" rentals: 41 out, 166 back in.
- `listings/hah_listings/bait.py` (new): a text copied at 5+ addresses most of which aren't real,
  or an unreal address at under 60% of the ZIP's median rent for its beds. "Real" = the number is
  on that street, near the listing, in our own published `geocode/addr` files, fetched by the
  service from data.homearea.info. Evidence in `extra.bait`; `seen` and `addresses` tables (30
  days); 6 s budget per lookup; pauses 5 min if the data host fails; never fails a lookup.
- Catalogue: `bait` ("Possible bait", kinds, default hide for Redfin rentals). App: Warning Amber
  text on the card with the evidence and "See it in person before paying anything"; "Possible
  bait" in the list. e2e stub has bait listings.

## Numbers (cached rentals, 2026-12-05)
| | |
|---|---|
| Austin "Looking for a one bedroom…" group | 396 ads, 358 addresses not real; all flagged |
| Austin ShowMojo "REF: # A… call / text 512-521-3014" group | 132 ads, 111 not real; all flagged |
| Other Austin rentals flagged | 0 of 1,832 |
| Raleigh / South Carolina | 1 of 431 (2004 Myron Dr: not in AddressNC, half the area's rent) / 0 of 402 |
| Andrew's search live after deploy | House: 50, "4 possible bait homes are hidden here" (463 and 445 Navasota, 107 and 83 Rainey); Whole house only: 8, none of his six |

## Decisions I made (check these)
- Dropped the "small one-bed" rule I first proposed: his back house was 500 sq ft.
- Not "several listings at one address" as its own rule: a numbered unit covers The Jocey.
- A number only inside a TIGER range isn't "real" (invented numbers are too); every US region has
  an address-point register.
- "Garage apartment" stays "not a whole house"; "detached garage" doesn't make a home detached.
- Words "may", "possible": the evidence is strong, not proof.

## Learnings / gotchas
- **Cloudflare Turnstile fails in the pooled Firefox** (signed out, fresh profile: its challenge
  returned 401 and no lookup was sent); the signed-in pooled Chrome passed it. But Andrew asked the
  same evening for **no pop-up Playwright windows without asking first** (memory
  `no-popup-browsers`): this session's windows (01:35–01:43 UTC) likely appeared over his screen.
  Verify live lookups with the contract check and `curl` where possible; ask before a browser.
- Pressing a pin cluster on the homes map zooms in; finding one listing's pin by script is slow.
  The list (`Homes in view, cheapest first`) is the easier place to check a listing live.
- The listings cache on hf2 (`docker exec homearea-listings /app/.venv/bin/python`, SQLite at
  `/data/listings.sqlite`, `cells.listings` JSON) is the quickest real corpus for testing a
  listing rule: 3,193 US rentals on 2026-12-05.
- hf2's container reaches `data.homearea.info` with a plain `User-Agent: homearea-listings`.

## Open threads
- Four of the 8 whole houses left are ShowMojo ads with no description after the header
  (611 W 37th, 4908 Lynnwood, 1306 Walnut, 4233 Mattie: 400–525 sq ft one-beds). Redfin's search
  gives only ~300 characters; a detail fetch per listing would cost budget.
- The bait groups grow as people search (the `seen` table starts empty on hf2): a text needs 5
  addresses seen before it's flagged.
- The live card warning wasn't seen in a browser (pins clustered); it's unit-tested.
- Earlier threads stand: a text-based student check; Clear all / presets.

## Related docs
- `listings/README.md` (Whole house, Possible bait), `docs/ARCHITECTURE.md` "Home filters",
  `docs/DATA-SOURCES.md` (Redfin), `DESIGN.md` (the card's warning)
- Previous: `docs/sessions/2026-Q4/2026-12-05-home-filters.md`
