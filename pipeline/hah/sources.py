"""Download-with-cache for public source datasets.

Sources are cached under ``$HAH_CACHE`` (default ``~/Projects/beveradb/hah-data-cache``)
so re-running a build never re-downloads unless asked. Some publishers block scripted
downloads (gov.scot serves a bot challenge); for those, ``fetch`` raises
``ManualDownloadRequired`` with instructions instead of failing obscurely.
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import requests

log = logging.getLogger(__name__)

# sources whose new download failed in this process: their cached copy is used from then on
_refresh_failed: set[str] = set()
# every source this process read, by cache key: what a build was made from, and how old each
# file was (``used``; ``hah build`` writes it into the build as sources.json, docs/REFRESH.md)
_used: dict[str, dict] = {}


def used(clear: bool = False) -> dict[str, dict]:
    """The sources read so far in this process: ``{key: {url, fetched, bytes}}``, ``fetched`` being
    when the cached copy was downloaded (UTC, ISO). ``clear`` starts a new record (one per step)."""
    out = dict(_used)
    if clear:
        _used.clear()
    return out


def _note(src: "Source", path: Path) -> Path:
    import datetime as dt

    st = path.stat()
    _used[src.key] = {"url": src.url,
                      "fetched": dt.datetime.fromtimestamp(st.st_mtime, dt.UTC).isoformat(timespec="seconds"),
                      "bytes": st.st_size}
    return path


def note_read(key: str, url: str) -> None:
    """Note a source read straight from its publisher, in windows, with no copy in the cache."""
    import datetime as dt

    _used[key] = {"url": url, "fetched": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "bytes": 0}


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
    #: extra request headers a publisher asks for (BusOne's client and use declaration), as pairs
    headers: tuple[tuple[str, str], ...] = ()


class ManualDownloadRequired(RuntimeError):
    pass


def fetch(src: Source, *, refresh: bool = False, max_age_days: float | None = None, timeout: int = 600) -> Path:
    """Return the local path of ``src``, downloading it into the cache if needed (``_fetch``), and
    note it in the record of what this process read (``used``)."""
    return _note(src, _fetch(src, refresh=refresh, max_age_days=max_age_days, timeout=timeout))


#: Waits before asking again after the network failed (no route, reset, timeout): an unattended
#: refresh on a GitHub runner met "Network is unreachable" from Geofabrik once (2026-12-13).
NETWORK_RETRY_WAITS = (30, 120)


def _fetch(src: Source, *, refresh: bool = False, max_age_days: float | None = None, timeout: int = 600,
           _attempt: int = 0, _net: int = 0) -> Path:
    """Return the local path of ``src``, downloading it into the cache if needed.

    ``max_age_days``: a cached copy older than that is downloaded again, for sources the publisher
    replaces in place, like timetables. When that download fails, the cached copy is used, with a
    warning (an agency's server down for an hour mustn't stop a build). Until 2026-12-09
    timetables were only ever read as first downloaded, as the cache (kept in S3) never expires:
    Tulsa's build had no buses though its feed was current
    (docs/handoff/2026-12-09-transit-gaps-handoff.md)."""
    dest = cache_dir() / src.key
    if dest.exists() and dest.stat().st_size > 0 and not refresh:
        age_days = (time.time() - dest.stat().st_mtime) / 86400
        if max_age_days is None or age_days <= max_age_days or src.key in _refresh_failed:
            return dest
        try:
            return _fetch(src, refresh=True, timeout=timeout)
        except Exception as e:  # noqa: BLE001 - any failure: the copy we have is better than none
            # (once a run: a build asks for a feed twice, and a dead server costs minutes each time)
            _refresh_failed.add(src.key)
            log.warning("%s: couldn't download it again (%s); using the copy from %.0f days ago", src.key, e, age_days)
            return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        # asked again after a page came in place of a zip: with a query the cache in front of the
        # server hasn't seen (census.gov kept serving its rejection page for one county's file)
        url = src.url if not _attempt else f"{src.url}{'&' if '?' in src.url else '?'}again={_attempt}"
        with requests.get(url, stream=True, timeout=timeout, headers={"User-Agent": USER_AGENT, **dict(src.headers)}) as r:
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
                return _fetch(src, refresh=refresh, timeout=timeout, _attempt=_attempt + 1)
            raise requests.HTTPError("the server sent a page, not the zip file, five times")
        tmp_path.replace(dest)  # atomic: a half-written file never looks cached
    except (requests.ConnectionError, requests.Timeout) as e:
        if _net < len(NETWORK_RETRY_WAITS):
            log.warning("%s: %s; trying again in %d s", src.key, type(e).__name__, NETWORK_RETRY_WAITS[_net])
            time.sleep(NETWORK_RETRY_WAITS[_net])
            return _fetch(src, refresh=refresh, timeout=timeout, _attempt=_attempt, _net=_net + 1)
        if src.manual:
            raise ManualDownloadRequired(
                f"Could not download {src.url} ({e}).\n{src.manual}\nSave it as: {dest}"
            ) from e
        raise
    except requests.RequestException as e:
        if src.manual:
            raise ManualDownloadRequired(
                f"Could not download {src.url} ({e}).\n{src.manual}\nSave it as: {dest}"
            ) from e
        raise
    return dest
