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
    from .validate import published  # validate imports this module

    n_gz = n_raw = 0
    for src in region_dir.rglob("*"):
        if src.is_dir():
            continue
        rel = src.relative_to(region_dir)
        if not published(rel):  # build-only files (validate.published)
            continue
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
            try:  # a hard link where it can; across two mounts of one disk (a container's) it can't
                os.link(real, dest)
            except OSError:
                shutil.copy2(real, dest)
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


class IndexChanged(RuntimeError):
    """regions.json changed between our read and our write (another publisher got there first)."""


def _s3(env: dict):
    """An S3 client for R2 (the rclone credentials). regions.json goes through it, not rclone,
    because only the S3 API has conditional writes."""
    import boto3

    return boto3.client("s3", endpoint_url=env["RCLONE_CONFIG_HAHR2_ENDPOINT"], region_name="auto",
                        aws_access_key_id=env["RCLONE_CONFIG_HAHR2_ACCESS_KEY_ID"],
                        aws_secret_access_key=env["RCLONE_CONFIG_HAHR2_SECRET_ACCESS_KEY"])


def read_index_etag(env: dict) -> tuple[dict, str | None]:
    """The live regions.json, read from R2 itself (never through the CDN cache), and its ETag
    (None: there is none yet). Only a missing object counts as 'first publish'; any other
    failure aborts."""
    s3 = _s3(env)
    try:
        obj = s3.get_object(Bucket=BUCKET, Key="regions.json")
        body, etag = obj["Body"].read().decode("utf-8"), obj["ETag"]
    except Exception as e:
        code = getattr(e, "response", {}).get("Error", {}).get("Code", "")
        if code in ("NoSuchKey", "404"):
            return {"regions": []}, None
        raise IndexReadError(f"could not read regions.json from R2: {str(e)[:300]}") from e
    try:
        index = json.loads(body)
    except json.JSONDecodeError as e:
        raise IndexReadError(f"regions.json in R2 is not valid JSON: {e}") from e
    if not isinstance(index.get("regions"), list):
        raise IndexReadError("regions.json in R2 has no 'regions' list")
    return index, etag


def read_index(env: dict) -> dict:
    return read_index_etag(env)[0]


def write_index(index: dict, env: dict, etag: str | None) -> None:
    """Write regions.json only if it is still the version read (ETag ``etag``; None: only if there
    is none yet). Publishers on different machines (the Mac, a cloud builder) can't share a lock,
    so this is what stops one switch from undoing another's. Raises IndexChanged otherwise."""
    cond = {"IfMatch": etag} if etag else {"IfNoneMatch": "*"}
    try:
        _s3(env).put_object(Bucket=BUCKET, Key="regions.json", Body=json.dumps(index, indent=1).encode(),
                            ContentType="application/json", CacheControl=SHORT, **cond)
    except Exception as e:
        code = getattr(e, "response", {}).get("Error", {}).get("Code", "")
        if code in ("PreconditionFailed", "412", "ConditionalRequestConflict"):
            raise IndexChanged("regions.json changed since it was read") from e
        raise
    try:  # the switch is done; a cache purge that fails only delays it by up to five minutes
        purge([f"{PUBLIC_URL}/regions.json"])
    except Exception as e:
        log.warning("regions.json switched, but the cache purge failed (%s): it updates within 5 minutes", e)


def update_index(env: dict, change, attempts: int = 8):
    """Read regions.json, apply ``change(index)`` (which edits it and returns a result), write it
    back if nobody else has meanwhile, else start again from a fresh read."""
    for attempt in range(attempts):
        index, etag = read_index_etag(env)
        result = change(index)
        try:
            write_index(index, env, etag)
            return result
        except IndexChanged:
            log.info("regions.json changed under us (another publish); reading it again (%d)", attempt + 1)
            time.sleep(1 + attempt)
    raise SystemExit("regions.json kept changing during the switch; nothing was switched. Run the publish again "
                     "with --force (the upload is done).")


def next_free_version(version: str, taken) -> str:
    """``version`` if ``taken(version)`` is false, else ``version`` + b, c, … (a second publish on
    one day; ``hah refresh``)."""
    base = version.rstrip("bcdefghijklmnopqrstuvwxyz") if version[-1:].isalpha() else version
    for v in [base, *(base + c for c in "bcdefghijklmnopqrstuvwxyz")]:
        if not taken(v):
            return v
    raise SystemExit(f"every version of {base} is taken")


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
            skip_validate: bool = False, live_checks: bool = True, skip_plausible: bool = False,
            accept: list[str] | None = None, next_free: bool = False, expect_live: str | None = None) -> None:
    region_dir = out_root / region
    if skip_validate:
        log.warning("--skip-validate: publishing %s without checking it", region)
    else:
        validate_build(out_root, region)  # also writes counts.json, published with the build
    manifest = json.loads((region_dir / "manifest.json").read_text())
    version = version or manifest["version"]
    if next_free:  # an unattended refresh: the date, else the date with the next free letter
        version = next_free_version(version, lambda v: prefix_exists(f"{region}/{v}", rclone_env()))
    if manifest["version"] != version:
        manifest["version"] = version
        (region_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    if skip_plausible or skip_validate:
        log.warning("publishing %s without `hah plausible`", region)
    else:
        from .plausible import plausible_build

        plausible_build(out_root, region, accept)  # writes plausible.json and .md, published with the build
    env = rclone_env()
    prefix = f"{region}/{version}"
    index = read_index(env)  # fail before uploading anything if the live index is unreadable
    if expect_live is not None:
        check_live(index, region, expect_live)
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
    # writing back the copy read before the upload would drop theirs. The write is conditional on
    # the copy read (update_index), so a publisher on another machine can't be overwritten either.
    with flip_lock():
        keep = _flip(region, version, prefix, manifest, env, expect_live)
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


class LiveChanged(SystemExit):
    pass


def check_live(index: dict, region: str, expected: str) -> None:
    """A refresh rebuilt part of ``expected`` (``hah refresh``): refuse if another publish (a hand
    publish from the Mac, say) has made a different version live since, which this one would undo."""
    live = next((r["version"] for r in index.get("regions", []) if r["id"] == region), "")
    if live != expected:
        raise LiveChanged(f"{region}: live is {live or 'nothing'}, not {expected} this was built from: "
                          "someone published meanwhile; not switching (run the refresh again)")


def _flip(region: str, version: str, prefix: str, manifest: dict, env: dict, expect_live: str | None = None) -> set[str]:
    """Point regions.json at the new version; returns the versions to keep (this one and the last)."""
    def change(index: dict) -> set[str]:
        if expect_live is not None:
            check_live(index, region, expect_live)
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
        return {prefix, *(r["path"] for r in previous)}

    keep = update_index(env, change)
    log.info("live: %s -> %s", region, prefix)
    return keep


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

    def change(index: dict) -> None:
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

    update_index(env, change)


def retire(region: str, *, purge: bool = False) -> None:
    """Take a region out of regions.json (a region replaced by another: Ontario by Canada,
    2026-12-08). Its files stay in R2, so a tab opened before keeps working, unless ``purge``."""
    env = rclone_env()

    def change(index: dict) -> list[str]:
        gone = [r for r in index["regions"] if r["id"] == region]
        if not gone:
            raise SystemExit(f"region {region} is not in regions.json")
        index["regions"] = [r for r in index["regions"] if r["id"] != region]
        return [p for r in gone for p in (r["path"], r.get("previous")) if p]

    paths = update_index(env, change)
    log.info("retired %s: no longer in regions.json (its versions %s are %s)", region, ", ".join(paths),
             "being deleted" if purge else "kept in R2")
    if purge:
        subprocess.run(["rclone", "purge", f"hahr2:{BUCKET}/{region}"], check=True, env=env)


def add_parser(sub: argparse._SubParsersAction) -> None:
    from .cli import DEFAULT_OUT

    p = sub.add_parser("publish", help="upload a built region to R2 and make it live")
    p.add_argument("region")
    p.add_argument("--version", help="defaults to the manifest's version (build date)")
    p.add_argument("--out", default=str(DEFAULT_OUT))
    p.add_argument("--no-prune", action="store_true")
    p.add_argument("--force", action="store_true", help="overwrite an already-published version (dangerous)")
    p.add_argument("--expect-live", metavar="VERSION",
                   help="switch only if VERSION is still live (a refresh built from it; hah refresh)")
    p.add_argument("--next-free-version", action="store_true",
                   help="if the version is taken, publish as the next free one (2027-01-12b): for unattended refreshes")
    p.add_argument("--skip-validate", action="store_true", help="publish even if `hah validate` fails")
    p.add_argument("--no-live-checks", action="store_true",
                   help="don't start the live checks: for a new region, whose checks are in the app's PR, not yet on main")
    p.add_argument("--skip-plausible", action="store_true", help="publish without `hah plausible` (an emergency only)")
    p.add_argument("--accept", action="append", default=[], metavar="ID=REASON",
                   help="accept a `hah plausible` warning (rule or rule@Town) with the reason")
    p.set_defaults(func=lambda a: publish(Path(a.out), a.region, a.version, prune=not a.no_prune, force=a.force,
                                          skip_validate=a.skip_validate, live_checks=not a.no_live_checks,
                                          skip_plausible=a.skip_plausible, accept=a.accept,
                                          next_free=a.next_free_version, expect_live=a.expect_live))
    r = sub.add_parser("rollback", help="point a region back at its previous published version")
    r.add_argument("region")
    r.set_defaults(func=lambda a: rollback(a.region))
    t = sub.add_parser("retire", help="take a region out of regions.json (its files stay in R2 unless --purge)")
    t.add_argument("region")
    t.add_argument("--purge", action="store_true", help="delete its files from R2 too")
    t.set_defaults(func=lambda a: retire(a.region, purge=a.purge))
