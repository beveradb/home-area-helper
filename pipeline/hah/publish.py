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
import datetime as dt
import gzip
import hashlib
import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import requests

log = logging.getLogger(__name__)

BUCKET = "homearea-data"
PUBLIC_URL = "https://data.homearea.info"
ZONE_NAME = "homearea.info"
GZIP_SUFFIXES = {".json", ".bin", ".pbf"}
IMMUTABLE = "public, max-age=31536000, immutable"
SHORT = "public, max-age=300"
KEEP_VERSIONS = 2
API = "https://api.cloudflare.com/client/v4"


def _token() -> tuple[str, str]:
    tok = os.environ.get("HAH_CF_TOKEN") or os.environ.get("PERSONAL_CLOUDFLARE_API_TOKEN")
    acct = os.environ.get("HAH_CF_ACCOUNT") or os.environ.get("PERSONAL_CLOUDFLARE_ACCOUNT_ID")
    if not tok or not acct:
        raise SystemExit("Set HAH_CF_TOKEN and HAH_CF_ACCOUNT (or source the personal Cloudflare .envrc).")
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
        if rel.name.endswith("-meta.json") or rel.suffix in (".tmp",):
            continue  # build bookkeeping, not served
        real = src.resolve()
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
    zone = requests.get(f"{API}/zones", params={"name": ZONE_NAME}, headers=h, timeout=30).json()["result"][0]["id"]
    files = [{"url": u, "headers": {"Origin": o}} for u in urls for o in ("https://homearea.info", "https://www.homearea.info")]
    files += urls
    r = requests.post(f"{API}/zones/{zone}/purge_cache", headers=h, json={"files": files}, timeout=30)
    if not r.json().get("success"):
        log.warning("cache purge failed: %s", r.text[:300])


def publish(out_root: Path, region: str, version: str | None, *, prune: bool = True) -> None:
    region_dir = out_root / region
    manifest = json.loads((region_dir / "manifest.json").read_text())
    version = version or manifest["version"]
    if manifest["version"] != version:
        manifest["version"] = version
        (region_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))
    env = rclone_env()
    prefix = f"{region}/{version}"
    with tempfile.TemporaryDirectory(dir=out_root) as tmp:
        staging = Path(tmp)
        n_gz, n_raw = stage(region_dir, staging)
        log.info("uploading %d compressed + %d raw files to r2:%s/%s", n_gz, n_raw, BUCKET, prefix)
        rclone_copy(staging / "gz", f"hahr2:{BUCKET}/{prefix}", env, [f"Cache-Control: {IMMUTABLE}", "Content-Encoding: gzip"])
        rclone_copy(staging / "raw", f"hahr2:{BUCKET}/{prefix}", env, [f"Cache-Control: {IMMUTABLE}"])
    validate(f"{PUBLIC_URL}/{prefix}", manifest)

    # flip the pointer
    try:
        index = requests.get(f"{PUBLIC_URL}/regions.json", timeout=30, headers={"Cache-Control": "no-cache"}).json()
    except Exception:  # first publish
        index = {"regions": []}
    entry = {"id": region, "name": manifest["name"], "version": version, "path": prefix, "bbox": manifest["bbox"],
             "publishedAt": dt.datetime.now(dt.UTC).isoformat(timespec="seconds")}
    previous = [r for r in index.get("regions", []) if r["id"] == region]
    index["regions"] = [r for r in index.get("regions", []) if r["id"] != region] + [entry]
    if previous:
        entry["previous"] = previous[0]["path"]
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "regions.json"
        p.write_text(json.dumps(index, indent=1))
        subprocess.run(["rclone", "copyto", str(p), f"hahr2:{BUCKET}/regions.json", "--s3-no-check-bucket",
                        "--header-upload", f"Cache-Control: {SHORT}", "--header-upload", "Content-Type: application/json"],
                       check=True, env=env)
    purge([f"{PUBLIC_URL}/regions.json"])
    log.info("live: %s -> %s", region, prefix)
    if prune:
        prune_versions(region, env, keep={prefix, *(r["path"] for r in previous)})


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
    index = requests.get(f"{PUBLIC_URL}/regions.json", timeout=30, headers={"Cache-Control": "no-cache"}).json()
    for r in index["regions"]:
        if r["id"] == region:
            if not r.get("previous"):
                raise SystemExit("no previous version recorded")
            r["path"], r["previous"] = r["previous"], r["path"]
            r["version"] = r["path"].split("/")[-1]
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "regions.json"
        p.write_text(json.dumps(index, indent=1))
        subprocess.run(["rclone", "copyto", str(p), f"hahr2:{BUCKET}/regions.json", "--s3-no-check-bucket",
                        "--header-upload", f"Cache-Control: {SHORT}", "--header-upload", "Content-Type: application/json"],
                       check=True, env=env)
    purge([f"{PUBLIC_URL}/regions.json"])


def add_parser(sub: argparse._SubParsersAction) -> None:
    from .cli import DEFAULT_OUT

    p = sub.add_parser("publish", help="upload a built region to R2 and make it live")
    p.add_argument("region")
    p.add_argument("--version", help="defaults to the manifest's version (build date)")
    p.add_argument("--out", default=str(DEFAULT_OUT))
    p.add_argument("--no-prune", action="store_true")
    p.set_defaults(func=lambda a: publish(Path(a.out), a.region, a.version, prune=not a.no_prune))
    r = sub.add_parser("rollback", help="point a region back at its previous published version")
    r.add_argument("region")
    r.set_defaults(func=lambda a: rollback(a.region))
