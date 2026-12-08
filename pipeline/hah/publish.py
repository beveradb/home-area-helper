"""``hah publish``: upload a built region to R2 under a versioned prefix, validate it over the
public URL, then point ``regions.json`` at it (atomic switch; rollback = point back).

Credentials: an R2 S3 key pair is derived from a Cloudflare API token (key id = token id,
secret = sha256(token)), read from ``HAH_CF_TOKEN`` or ``PERSONAL_CLOUDFLARE_API_TOKEN``, with
``HAH_CF_ACCOUNT`` / ``PERSONAL_CLOUDFLARE_ACCOUNT_ID``.

JSON, tile and glyph files are uploaded gzip-compressed with ``Content-Encoding: gzip`` (the
browser decompresses them); PMTiles and images are uploaded as-is (PMTiles compresses tiles
internally and needs byte-range requests).
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import gzip
import hashlib
import json
import logging
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)

BUCKET = "homearea-data"
PUBLIC_URL = "https://data.homearea.info"
ZONE_NAME = "homearea.info"
GZIP_SUFFIXES = {".json", ".bin", ".pbf"}
IMMUTABLE = "public, max-age=31536000, immutable"
SHORT = "public, max-age=300"
MAX_OBJECT_BYTES = 500_000_000  # Cloudflare's edge won't cache > 512 MB, and then breaks range requests
KEEP_VERSIONS = 2  # live + previous (rollback; a tab opened before the publish keeps working). Andrew, 2026-12-04
API = "https://api.cloudflare.com/client/v4"


def _token() -> tuple[str, str]:
    # ~/Projects/beveradb/.envrc gives CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID (direnv loads it
    # for anything under ~/Projects/beveradb): the usual source
    tok = os.environ.get("HAH_CF_TOKEN") or os.environ.get("CLOUDFLARE_API_TOKEN") or os.environ.get("PERSONAL_CLOUDFLARE_API_TOKEN")
    acct = os.environ.get("HAH_CF_ACCOUNT") or os.environ.get("CLOUDFLARE_ACCOUNT_ID") or os.environ.get("PERSONAL_CLOUDFLARE_ACCOUNT_ID")
    if not tok or not acct:
        raise SystemExit("No Cloudflare token: run under ~/Projects/beveradb's .envrc "
                         "(`direnv exec ~/Projects/beveradb uv run hah publish …`), or set HAH_CF_TOKEN and HAH_CF_ACCOUNT.")
    return tok, acct


def rclone_env() -> dict[str, str]:
    tok, acct = _token()
    h = {"Authorization": f"Bearer {tok}"}
    # user tokens verify at /user/..., account-owned tokens at /accounts/<id>/...
    r = requests.get(f"{API}/user/tokens/verify", headers=h, timeout=30)
    if r.status_code == 401:
        r = requests.get(f"{API}/accounts/{acct}/tokens/verify", headers=h, timeout=30)
    r.raise_for_status()
    token_id = r.json()["result"]["id"]
    env = dict(os.environ)
    env.update(
        {
            "RCLONE_CONFIG_HAHR2_TYPE": "s3",
            "RCLONE_CONFIG_HAHR2_PROVIDER": "Cloudflare",
            "RCLONE_CONFIG_HAHR2_ACCESS_KEY_ID": token_id,
            "RCLONE_CONFIG_HAHR2_SECRET_ACCESS_KEY": hashlib.sha256(tok.encode()).hexdigest(),
            "RCLONE_CONFIG_HAHR2_ENDPOINT": f"https://{acct}.r2.cloudflarestorage.com",
            "RCLONE_CONFIG_HAHR2_NO_CHECK_BUCKET": "true",
        }
    )
    return env


def stage(region_dir: Path, staging: Path) -> tuple[int, int]:
    """Split the build into gz/ (to compress) and raw/ trees; resolves symlinks."""
    n_gz = n_raw = 0
    for src in region_dir.rglob("*"):
        if src.is_dir():
            continue
        rel = src.relative_to(region_dir)
        if rel.name.endswith("-meta.json") or rel.suffix in (".tmp", ".npz"):  # build-only files
            continue  # build bookkeeping, not served
        real = src.resolve()
        if real.stat().st_size > MAX_OBJECT_BYTES:
            raise SystemExit(f"{rel} is {real.stat().st_size / 1e6:.0f} MB; objects over "
                             f"{MAX_OBJECT_BYTES / 1e6:.0f} MB aren't edge-cached and range requests to them fail. "
                             "Lower the basemap maxzoom or split the file.")
        if rel.suffix in GZIP_SUFFIXES:
            dest = staging / "gz" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            with open(real, "rb") as f_in, open(dest, "wb") as raw_out:
                with gzip.GzipFile(fileobj=raw_out, mode="wb", compresslevel=9, mtime=0) as f_out:
                    shutil.copyfileobj(f_in, f_out)
            n_gz += 1
        else:
            dest = staging / "raw" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.link(real, dest) if real.stat().st_dev == staging.stat().st_dev else shutil.copy2(real, dest)
            n_raw += 1
    return n_gz, n_raw


def rclone_copy(src: Path, dest: str, env: dict, headers: list[str]) -> None:
    cmd = ["rclone", "copy", str(src), dest, "--transfers", "48", "--checkers", "48", "--checksum",
           "--s3-no-check-bucket", "--stats-one-line", "--stats", "30s"]
    for h in headers:
        cmd += ["--header-upload", h]
    subprocess.run(cmd, check=True, env=env)


class IndexReadError(RuntimeError):
    pass


def read_index(env: dict) -> dict:
    """The live regions.json, read from R2 itself (never through the CDN cache).
    Only a missing object counts as 'first publish'; any other failure aborts."""
    r = subprocess.run(["rclone", "cat", f"hahr2:{BUCKET}/regions.json"], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        exists = subprocess.run(["rclone", "lsf", f"hahr2:{BUCKET}/", "--include", "regions.json"],
                                capture_output=True, text=True, env=env)
        if exists.returncode == 0 and "regions.json" not in exists.stdout:
            return {"regions": []}
        raise IndexReadError(f"could not read regions.json from R2: {r.stderr.strip()[:300]}")
    try:
        index = json.loads(r.stdout)
    except json.JSONDecodeError as e:
        raise IndexReadError(f"regions.json in R2 is not valid JSON: {e}") from e
    if not isinstance(index.get("regions"), list):
        raise IndexReadError("regions.json in R2 has no 'regions' list")
    return index


def write_index(index: dict, env: dict) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "regions.json"
        p.write_text(json.dumps(index, indent=1))
        subprocess.run(["rclone", "copyto", str(p), f"hahr2:{BUCKET}/regions.json", "--s3-no-check-bucket",
                        "--header-upload", f"Cache-Control: {SHORT}", "--header-upload", "Content-Type: application/json"],
                       check=True, env=env)
    purge([f"{PUBLIC_URL}/regions.json"])


def prefix_exists(prefix: str, env: dict) -> bool:
    r = subprocess.run(["rclone", "lsf", f"hahr2:{BUCKET}/{prefix}/", "--include", "manifest.json"],
                       capture_output=True, text=True, env=env)
    return r.returncode == 0 and "manifest.json" in r.stdout


def validate(url_base: str, manifest: dict) -> None:
    s = requests.Session()
    m = s.get(f"{url_base}/manifest.json", timeout=30)
    m.raise_for_status()
    if m.json()["version"] != manifest["version"]:
        raise RuntimeError("published manifest version mismatch")
    rng = s.get(f"{url_base}/{manifest['zones']['file']}", headers={"Range": "bytes=0-126"}, timeout=30)
    if rng.status_code != 206 or not rng.content.startswith(b"PMTiles"):
        raise RuntimeError(f"zones.pmtiles range request failed ({rng.status_code})")
    log.info("validated %s", url_base)


def purge(urls: list[str]) -> None:
    tok, _ = _token()
    h = {"Authorization": f"Bearer {tok}"}
    zones = requests.get(f"{API}/zones", params={"name": ZONE_NAME}, headers=h, timeout=30).json().get("result") or []
    if not zones:
        log.warning("cache purge skipped: zone %s not visible to this token", ZONE_NAME)
        return
    zone = zones[0]["id"]
    files = [{"url": u, "headers": {"Origin": o}} for u in urls for o in ("https://homearea.info", "https://www.homearea.info")]
    files += urls
    r = requests.post(f"{API}/zones/{zone}/purge_cache", headers=h, json={"files": files}, timeout=30)
    if not r.json().get("success"):
        log.warning("cache purge failed: %s", r.text[:300])


def validate_build(out_root: Path, region: str) -> None:
    """``hah validate`` against the live version; refuse to publish a build that fails it."""
    from .validate import run

    if run(out_root, region, against=PUBLIC_URL).failed:
        raise SystemExit(f"{region} failed validation (see FAIL lines above); not publishing. "
                         "Fix the build, or pass --skip-validate if you're sure.")


def publish(out_root: Path, region: str, version: str | None, *, prune: bool = True, force: bool = False,
            skip_validate: bool = False, live_checks: bool = True) -> None:
    region_dir = out_root / region
    if skip_validate:
        log.warning("--skip-validate: publishing %s without checking it", region)
    else:
        validate_build(out_root, region)  # also writes counts.json, published with the build
    manifest = json.loads((region_dir / "manifest.json").read_text())
    version = version or manifest["version"]
    if manifest["version"] != version:
        manifest["version"] = version
        (region_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    env = rclone_env()
    prefix = f"{region}/{version}"
    index = read_index(env)  # fail before uploading anything if the live index is unreadable
    if prefix_exists(prefix, env) and not force:
        # Versioned objects are cached as immutable; overwriting them would mix builds in
        # clients' caches (HAHR foreign refs are indices into other tiles of the same build).
        raise SystemExit(f"{prefix} is already published. Use a new --version (e.g. {version}b), or --force "
                         "only if nothing has been served from it yet.")
    with tempfile.TemporaryDirectory(dir=out_root) as tmp:
        staging = Path(tmp)
        n_gz, n_raw = stage(region_dir, staging)
        log.info("uploading %d compressed + %d raw files to r2:%s/%s", n_gz, n_raw, BUCKET, prefix)
        rclone_copy(staging / "gz", f"hahr2:{BUCKET}/{prefix}", env, [f"Cache-Control: {IMMUTABLE}", "Content-Encoding: gzip"])
        rclone_copy(staging / "raw", f"hahr2:{BUCKET}/{prefix}", env, [f"Cache-Control: {IMMUTABLE}"])
    validate(f"{PUBLIC_URL}/{prefix}", manifest)

    # flip the pointer. The list is read again first: an upload takes minutes, and another
    # session may have published a region meanwhile (two sessions added regions on 2026-12-08);
    # writing back the copy read before the upload would drop theirs.
    with flip_lock():
        keep = _flip(region, version, prefix, manifest, env)
    if prune:
        prune_versions(region, env, keep=keep)
    if live_checks:
        start_live_checks(f"published {prefix}")
    else:
        log.info("live checks not started (--no-live-checks): the deploy of the app that needs this data starts them")


@contextlib.contextmanager
def flip_lock():
    """With HAH_PUBLISH_FLIP_LOCK=1, hold the sessions' shared lock (a folder, ``.publish.lock`` in
    the data cache) only while regions.json is read and written back, so uploads by two sessions
    can run side by side and only the switch waits its turn. Without it nothing is locked here:
    a session that takes the lock itself around the whole publish (the first convention,
    2026-12-08) must not set it, or it would wait for itself."""
    if os.environ.get("HAH_PUBLISH_FLIP_LOCK") != "1":
        yield
        return
    from .sources import cache_dir

    lock = cache_dir() / ".publish.lock"
    waited = 0
    while True:
        try:
            lock.mkdir()
            break
        except FileExistsError:
            if waited == 0:
                log.info("waiting for %s (another session is publishing)", lock)
            time.sleep(10)
            waited += 10
    try:
        yield
    finally:
        lock.rmdir()


def _flip(region: str, version: str, prefix: str, manifest: dict, env: dict) -> set[str]:
    """Point regions.json at the new version; returns the versions to keep (this one and the last)."""
    index = read_index(env)
    entry = {"id": region, "name": manifest["name"], "version": version, "path": prefix, "bbox": manifest["bbox"],
             "publishedAt": dt.datetime.now(dt.UTC).isoformat(timespec="seconds")}
    if manifest.get("area"):
        # where in the bbox the region has data: the app asks "which region is this point in?"
        # of this list, without loading each region's manifest
        entry["area"] = manifest["area"]
    previous = [r for r in index.get("regions", []) if r["id"] == region]
    # a republished region keeps its place in the list (the app's fallback is the first region);
    # a new one goes at the end
    regions = index.get("regions", [])
    if previous:
        index["regions"] = [entry if r["id"] == region else r for r in regions]
    else:
        index["regions"] = regions + [entry]
    if previous and previous[0]["path"] != prefix:
        entry["previous"] = previous[0]["path"]
    elif previous and previous[0].get("previous"):
        entry["previous"] = previous[0]["previous"]  # --force republish of the live version keeps rollback
    write_index(index, env)
    log.info("live: %s -> %s", region, prefix)
    return {prefix, *(r["path"] for r in previous)}


def start_live_checks(reason: str) -> None:
    """Start the live-checks workflow (real searches and journeys against what's now live), if
    the GitHub CLI is here. Best effort: a publish never fails because of it."""
    if not shutil.which("gh"):
        log.info("gh not found: run `gh workflow run live-checks.yml` to check the live site")
        return
    r = subprocess.run(["gh", "workflow", "run", "live-checks.yml", "-R", "beveradb/home-area-helper", "-f", f"reason={reason}"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode == 0:
        log.info("started live checks: gh run list -w live-checks.yml -R beveradb/home-area-helper")
    else:
        log.warning("couldn't start live checks (%s); run `gh workflow run live-checks.yml` yourself", r.stderr.strip()[:200])


def prune_versions(region: str, env: dict, keep: set[str]) -> None:
    out = subprocess.run(["rclone", "lsf", "--dirs-only", f"hahr2:{BUCKET}/{region}/"], capture_output=True, text=True,
                         check=True, env=env).stdout.split()
    versions = sorted(d.rstrip("/") for d in out)
    for v in versions[:-KEEP_VERSIONS]:
        if f"{region}/{v}" in keep:
            continue
        log.info("pruning old version %s/%s", region, v)
        subprocess.run(["rclone", "purge", f"hahr2:{BUCKET}/{region}/{v}"], check=True, env=env)


def rollback(region: str) -> None:
    """Point regions.json back at the previous version recorded in it."""
    env = rclone_env()
    index = read_index(env)
    entries = [r for r in index["regions"] if r["id"] == region]
    if not entries:
        raise SystemExit(f"region {region} is not published")
    r = entries[0]
    if not r.get("previous"):
        raise SystemExit("no previous version recorded")
    if not prefix_exists(r["previous"], env):
        raise SystemExit(f"previous version {r['previous']} no longer exists in R2")
    r["path"], r["previous"] = r["previous"], r["path"]
    r["version"] = r["path"].split("/")[-1]
    write_index(index, env)


def add_parser(sub: argparse._SubParsersAction) -> None:
    from .cli import DEFAULT_OUT

    p = sub.add_parser("publish", help="upload a built region to R2 and make it live")
    p.add_argument("region")
    p.add_argument("--version", help="defaults to the manifest's version (build date)")
    p.add_argument("--out", default=str(DEFAULT_OUT))
    p.add_argument("--no-prune", action="store_true")
    p.add_argument("--force", action="store_true", help="overwrite an already-published version (dangerous)")
    p.add_argument("--skip-validate", action="store_true", help="publish even if `hah validate` fails")
    p.add_argument("--no-live-checks", action="store_true",
                   help="don't start the live checks: for a new region, whose checks are in the app's PR, not yet on main")
    p.set_defaults(func=lambda a: publish(Path(a.out), a.region, a.version, prune=not a.no_prune, force=a.force,
                                          skip_validate=a.skip_validate, live_checks=not a.no_live_checks))
    r = sub.add_parser("rollback", help="point a region back at its previous published version")
    r.add_argument("region")
    r.set_defaults(func=lambda a: rollback(a.region))
