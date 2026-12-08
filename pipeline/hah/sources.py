"""Download-with-cache for public source datasets.

Sources are cached under ``$HAH_CACHE`` (default ``~/Projects/beveradb/hah-data-cache``)
so re-running a build never re-downloads unless asked. Some publishers block scripted
downloads (gov.scot serves a bot challenge); for those, ``fetch`` raises
``ManualDownloadRequired`` with instructions instead of failing obscurely.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import requests

USER_AGENT = "homearea.info data pipeline (+https://github.com/beveradb/home-area-helper)"


def cache_dir() -> Path:
    return Path(os.environ.get("HAH_CACHE", Path.home() / "Projects/beveradb/hah-data-cache"))


@dataclass(frozen=True)
class Source:
    """A downloadable public dataset."""

    key: str  # relative cache path, e.g. "zones/iod2025_file7.csv"
    url: str
    licence: str
    attribution: str
    manual: str | None = None  # instructions when scripted download is blocked


class ManualDownloadRequired(RuntimeError):
    pass


def fetch(src: Source, *, refresh: bool = False, timeout: int = 600, _attempt: int = 0) -> Path:
    """Return the local path of ``src``, downloading it into the cache if needed."""
    dest = cache_dir() / src.key
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        # asked again after a page came in place of a zip: with a query the cache in front of the
        # server hasn't seen (census.gov kept serving its rejection page for one county's file)
        url = src.url if not _attempt else f"{src.url}{'&' if '?' in src.url else '?'}again={_attempt}"
        with requests.get(url, stream=True, timeout=timeout, headers={"User-Agent": USER_AGENT}) as r:
            if r.status_code != 200 or not int(r.headers.get("content-length", "1") or "1"):
                raise requests.HTTPError(f"HTTP {r.status_code}")
            r.raw.decode_content = True  # undo transport gzip, keep the file as published
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
                shutil.copyfileobj(r.raw, tmp)
            tmp_path = Path(tmp.name)
        if tmp_path.stat().st_size == 0:
            tmp_path.unlink()
            raise requests.HTTPError("empty response")
        # a firewall's "Request Rejected" page comes with HTTP 200 (census.gov, when several
        # builds download at once, 2026-12-08): a .zip that isn't one is not cached. Wait and ask again.
        if src.key.endswith(".zip") and tmp_path.read_bytes()[:2] != b"PK":
            tmp_path.unlink()
            if _attempt < 4:
                time.sleep(5 + 20 * _attempt)
                return fetch(src, refresh=refresh, timeout=timeout, _attempt=_attempt + 1)
            raise requests.HTTPError("the server sent a page, not the zip file, five times")
        tmp_path.replace(dest)  # atomic: a half-written file never looks cached
    except requests.RequestException as e:
        if src.manual:
            raise ManualDownloadRequired(
                f"Could not download {src.url} ({e}).\n{src.manual}\nSave it as: {dest}"
            ) from e
        raise
    return dest
