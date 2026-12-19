"""Add ``prices.json`` (each town's typical price by type of home) to Great Britain's live version
(2026-12-18).

New whole builds write it beside ``towns.json``; this gives it to the version that is live now,
without rebuilding it. It reads the live ``towns.json`` for the towns and their outlines, works out
the prices from the Land Registry's sales, and adds the one file. Nothing published is changed:
the upload only goes where there is no file (``--ignore-existing``), and a version that has the file
is left alone.

    uv run python scripts/backfill_prices.py            # work it out, and say what would be added
    uv run python scripts/backfill_prices.py --upload   # and add it
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import shapely

sys.path.insert(0, str(Path(__file__).resolve().parent))
from backfill_cities import Live, live_regions

from hah.cities.build import FILE, Side, write_side

log = logging.getLogger("backfill_prices")
REGION = "gb"


def one(site, side: Side, work: Path, *, upload: bool) -> str:
    path = live_regions(site)[REGION]["path"]
    if site.get(f"{path}/{side.name}") is not None:
        return f"skipped: {path} has {side.name}"
    live = site.get(f"{path}/{FILE}")
    if live is None:
        raise RuntimeError(f"{path} has no {FILE}")
    towns = [SimpleNamespace(id=t["id"], outline=shapely.MultiPolygon([shapely.Polygon(r) for r in t["outline"]]))
             for t in json.loads(live)["towns"]]
    doc = write_side(side, towns, work)
    found = len(doc["towns"])
    if not found:
        raise RuntimeError("no town has a price")
    if not upload:
        return f"would add {path}/{side.name}: {found} of {len(towns)} towns"
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / side.name).write_bytes(gzip.compress((work / side.name).read_bytes(), compresslevel=9, mtime=0))
        site.upload(Path(tmp), path)
    return f"added: {found} of {len(towns)} towns"


def main() -> int:
    from hah.regions import gb

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--upload", action="store_true", help="add the file to the live version (else only work it out)")
    ap.add_argument("--force-window", action="store_true", help="upload even between 03:15 and 06:30 UTC (an emergency)")
    ap.add_argument("--keep", help="also write the file to this folder, to look at")
    args = ap.parse_args()
    side = next(e.side for e in gb.city_extras() if e.side)
    with tempfile.TemporaryDirectory() as tmp:
        print(f"BACKFILL prices: {one(Live(force_window=args.force_window), side, Path(tmp), upload=args.upload)}", flush=True)
        if args.keep and (Path(tmp) / side.name).exists():
            Path(args.keep).mkdir(parents=True, exist_ok=True)
            (Path(args.keep) / side.name).write_bytes((Path(tmp) / side.name).read_bytes())
    return 0


if __name__ == "__main__":
    sys.exit(main())
