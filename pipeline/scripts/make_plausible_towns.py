"""Write ``engine/plausible/towns.json``: every town of 15,000 or more people in the world, from
GeoNames' ``cities15000`` (CC BY 4.0, https://download.geonames.org/export/dump/), as
``[name, lon, lat, population, country, admin1]`` rows, biggest first.

The plausibility suite (``engine/scripts/plausible.ts``) picks each region's targets from it: a
list kept apart from every build, so a region can't pass by leaving its towns out. Kept in the repo
so CI makes no call to GeoNames. Refresh it now and then:

    curl -sSO https://download.geonames.org/export/dump/cities15000.zip && unzip cities15000.zip
    uv run python scripts/make_plausible_towns.py cities15000.txt
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "engine" / "plausible" / "towns.json"
# populated places, not their sections (PPLX: a district of a city, often with its own population),
# nor abandoned, historical or destroyed ones
SKIP_CODES = {"PPLX", "PPLH", "PPLQ", "PPLW", "PPLCH"}
# GeoNames populations that are wrong, found by the suite: (name, country, admin1) -> why
WRONG = {
    ("Meads", "US", "KY"): "a small place near Ashland given 288,649 people (2026-12-09)",
}


def rows(path: Path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            c = line.rstrip("\n").split("\t")
            if len(c) < 15 or c[6] != "P" or c[7] in SKIP_CODES:
                continue
            pop = int(c[14] or 0)
            if pop < 15_000 or (c[1], c[8], c[10]) in WRONG:
                continue
            yield [c[1], round(float(c[5]), 4), round(float(c[4]), 4), pop, c[8], c[10]]


def main(argv: list[str]) -> None:
    if len(argv) != 1:
        raise SystemExit(__doc__)
    towns = sorted(rows(Path(argv[0])), key=lambda r: -r[3])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    body = ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in towns)
    OUT.write_text("[\n" + body + "\n]\n", encoding="utf-8")
    print(f"{len(towns)} towns -> {OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
