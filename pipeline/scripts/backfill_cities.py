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

``--keep`` leaves each file in pipeline/out (saved with the run, `hah cloud fetch`). ``--replace
lu/2026-12-13/cities.json`` is the one exception to adding only: that exact file, already live, is
written again. It was needed once, for six files made before towns took in their suburbs (2026-12-17).
"""

from __future__ import annotations

import argparse
import gzip
import importlib
import json
import logging
import re
import secrets
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unicodedata
import zlib
from pathlib import Path

import requests

from hah.cli import DEFAULT_OUT
from hah.cities.build import FILE, build_step
from hah.publish import BUCKET, IMMUTABLE, PUBLIC_URL, rclone_env
from hah.sources import USER_AGENT
from hah.validate import MAX_CITIES_BYTES

log = logging.getLogger("backfill_cities")
#: GeoNames' places of 15,000 people or more (scripts/make_plausible_towns.py)
OFFICIAL = Path(__file__).resolve().parents[2] / "engine/plausible/towns.json"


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

    def replace(self, folder: Path, dest: str) -> None:
        """Write the one file again, over what is live."""
        subprocess.run(["rclone", "copyto", str(folder / FILE), f"hahr2:{BUCKET}/{dest}/{FILE}", "--ignore-times", "--s3-no-check-bucket",
                        "--header-upload", f"Cache-Control: {IMMUTABLE}", "--header-upload", "Content-Encoding: gzip"],
                       check=True, env=rclone_env())


def _plain(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name.casefold())
    return re.sub(r"[^\w]+", " ", "".join(c for c in folded if not unicodedata.combining(c))).strip()


def own(region: str, official: list[list]) -> list[list]:
    """GeoNames' rows for the region itself, by its country and (a US state) its first division."""
    country, _, state = region.partition("-")
    code = {"isl": "IS", "nir": "GB"}.get(country, country.upper())
    rows = [r for r in official if r[4] == code]
    if country == "us":
        return [r for r in rows if r[5] == state.upper()]
    if code == "GB":
        return [r for r in rows if (r[5] == "NIR") == (region == "nir")]
    return rows


def compare(towns: list[dict], official: list[list], bbox, least: int = 20_000) -> dict:
    """Our populations over GeoNames' (``[name, lon, lat, people, …]``, the official figure for the
    place itself), for places of ``least`` people or more: matched by name within about 10 km."""
    by_name: dict[str, list[dict]] = {}
    for t in towns:
        by_name.setdefault(_plain(t["name"]), []).append(t)
    w, s, e, n = bbox
    got, absent = [], []
    for name, lon, lat, people, *_ in official:
        if people < least or not (w <= lon <= e and s <= lat <= n):
            continue
        near = [t for t in by_name.get(_plain(name), []) if abs(t["point"][0] - lon) < 0.15 and abs(t["point"][1] - lat) < 0.1]
        if near:
            got.append((near[0]["people"] / people, name))
        else:
            absent.append((people, name))
    got.sort()
    return {"matched": len(got), "median": round(statistics.median(r for r, _ in got), 2) if got else None,
            "within": sum(0.6 <= r <= 1.67 for r, _ in got), "low": [f"{n} {r:.2f}" for r, n in got[:8]],
            "high": [f"{n} {r:.2f}" for r, n in got[::-1][:8]], "absent": [f"{n} {p:,}" for p, n in sorted(absent, reverse=True)[:8]]}


#: The largest extracts, after everything else: a failure there costs no other region its turn.
LAST = ("de", "fr", "ca")


def in_order(regions) -> list[str]:
    return sorted(regions, key=lambda r: (LAST.index(r) + 1 if r in LAST else 0, r))


def live_regions(site) -> dict[str, dict]:
    return {r["id"]: r for r in json.loads(site.get("regions.json"))["regions"]}


def one(region: str, site, work: Path, upload: bool, replace: set[str], keep: Path | None) -> str:
    entry = live_regions(site).get(region)
    if entry is None:
        raise RuntimeError("isn't live")
    path = entry["path"]
    again = f"{path}/{FILE}" in replace
    if upload and not again and site.get(f"{path}/{FILE}") is not None:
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
    if OFFICIAL.exists() and manifest.get("bbox"):
        print(f"CHECK {region}: " + json.dumps(compare(found, own(region, json.loads(OFFICIAL.read_text())), manifest["bbox"]), ensure_ascii=False), flush=True)
    body = (out / FILE).read_bytes()
    if keep:
        (keep / region).mkdir(parents=True, exist_ok=True)
        (keep / region / FILE).write_bytes(body)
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
        (site.replace if again else site.upload)(Path(tmp), path)
    return f"{'replaced' if again else 'added'}: {towns} towns"


def backfill(regions: list[str], site, work: Path, *, upload: bool, replace: set[str] = frozenset(), keep: Path | None = None) -> dict[str, str]:
    done = {}
    for region in regions:
        t0 = time.time()
        try:
            done[region] = one(region, site, work, upload, replace, keep)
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
    ap.add_argument("--replace", action="append", default=[], metavar="KEY", help="write this exact live file again (region/version/cities.json)")
    ap.add_argument("--keep", action="store_true", help="leave each file in pipeline/out/<region>")
    args = ap.parse_args()
    site = Live()
    regions = in_order(live_regions(site)) if args.all else args.regions
    if not regions:
        ap.error("name regions, or --all")
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as tmp:
        done = backfill(regions, site, Path(tmp), upload=args.upload, replace=set(args.replace), keep=DEFAULT_OUT if args.keep else None)
    bad = [r for r, what in done.items() if what.startswith("FAILED")]
    print(f"BACKFILL {len(done)} regions, {len(bad)} failed{': ' + ', '.join(bad) if bad else ''}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
