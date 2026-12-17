"""Add City Finder's towns (``cities.json``) to versions that are already live (2026-12).

New whole builds make the file themselves; this gives it to the versions published before the
``cities`` step existed, without rebuilding them. For each region it reads the live manifest and
the two tile files the step needs, counts from the cached OpenStreetMap extract (which may be a few
weeks newer than the version), and adds the one file. Nothing published is changed: uploads only go
where there is no file (``--ignore-existing``), a version that has towns is left alone, and a region
published again while this ran is skipped. Run it on a builder, which has every extract:

    hah cloud run --no-save -- "uv run python scripts/backfill_cities.py lu"            # build only
    hah cloud run --no-save -- "uv run python scripts/backfill_cities.py --upload lu"   # and add it
    … --upload --all
"""

from __future__ import annotations

import argparse
import gzip
import importlib
import json
import logging
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import requests

from hah.cities.build import FILE, build_step
from hah.publish import BUCKET, IMMUTABLE, PUBLIC_URL, rclone_env
from hah.sources import USER_AGENT
from hah.validate import MAX_CITIES_BYTES

log = logging.getLogger("backfill_cities")


class Live:
    """The published data: read over the public address, added to through R2."""

    def get(self, path: str) -> bytes | None:
        # asked afresh each time: an edge remembers a 404 for minutes
        r = requests.get(f"{PUBLIC_URL}/{path}?fresh={secrets.token_hex(6)}", timeout=600, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.content

    def upload(self, folder: Path, dest: str) -> None:
        subprocess.run(["rclone", "copy", str(folder), f"hahr2:{BUCKET}/{dest}", "--ignore-existing", "--s3-no-check-bucket",
                        "--header-upload", f"Cache-Control: {IMMUTABLE}", "--header-upload", "Content-Encoding: gzip"],
                       check=True, env=rclone_env())


#: The largest extracts, after everything else: a failure there costs no other region its turn.
LAST = ("de", "fr", "ca")


def in_order(regions) -> list[str]:
    return sorted(regions, key=lambda r: (LAST.index(r) + 1 if r in LAST else 0, r))


def live_regions(site) -> dict[str, dict]:
    return {r["id"]: r for r in json.loads(site.get("regions.json"))["regions"]}


def one(region: str, site, work: Path, upload: bool) -> str:
    entry = live_regions(site).get(region)
    if entry is None:
        raise RuntimeError("isn't live")
    path = entry["path"]
    if site.get(f"{path}/{FILE}") is not None:
        return "has towns already"
    out = work / region
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    manifest = json.loads(site.get(f"{path}/manifest.json"))
    for key in ("zones", "walkability"):
        part = manifest.get(key)
        if not part:
            continue
        # the step reads the builds' own *-meta.json, which versions before 2026-12-13 don't carry
        (out / f"{key}-meta.json").write_text(json.dumps(part))
        data = site.get(f"{path}/{part['file']}")
        if data is None:
            raise RuntimeError(f"{path}/{part['file']} is missing")
        (out / part["file"]).write_bytes(data)
    found = build_step(importlib.import_module(f"hah.regions.{region.replace('-', '_')}"), out)["towns"]
    towns = len(found)
    # a file that parses can still hold the wrong towns: these are for someone to read
    print(f"TOWNS {region}: " + "; ".join(f"{t['name']} {t['people']:,}" for t in sorted(found, key=lambda t: -t["people"])[:12]), flush=True)
    body = (out / FILE).read_bytes()
    size = len(zlib.compress(body, 9))
    if not towns:
        raise RuntimeError("no towns")
    if size > MAX_CITIES_BYTES:
        raise RuntimeError(f"{size:,} bytes compressed, limit {MAX_CITIES_BYTES:,}")
    if not upload:
        return f"would add {path}/{FILE}: {towns} towns"
    now = live_regions(site)[region]["path"]
    if now != path:
        return f"skipped: {now.split('/')[-1]} is live now"
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / FILE).write_bytes(gzip.compress(body, compresslevel=9, mtime=0))
        site.upload(Path(tmp), path)
    return f"added: {towns} towns"


def backfill(regions: list[str], site, work: Path, *, upload: bool) -> dict[str, str]:
    done = {}
    for region in regions:
        t0 = time.time()
        try:
            done[region] = one(region, site, work, upload)
        except Exception as e:  # noqa: BLE001 - the other regions still get theirs
            log.exception("%s", region)
            done[region] = f"FAILED: {e}"
        shutil.rmtree(work / region, ignore_errors=True)
        print(f"BACKFILL {region}: {done[region]} ({time.time() - t0:.0f} s)", flush=True)
    return done


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("regions", nargs="*")
    ap.add_argument("--all", action="store_true", help="every live region")
    ap.add_argument("--upload", action="store_true", help="add the file to the live version (else only build it)")
    args = ap.parse_args()
    site = Live()
    regions = in_order(live_regions(site)) if args.all else args.regions
    if not regions:
        ap.error("name regions, or --all")
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as tmp:
        done = backfill(regions, site, Path(tmp), upload=args.upload)
    bad = [r for r, what in done.items() if what.startswith("FAILED")]
    print(f"BACKFILL {len(done)} regions, {len(bad)} failed{': ' + ', '.join(bad) if bad else ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
