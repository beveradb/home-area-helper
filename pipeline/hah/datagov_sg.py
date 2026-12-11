"""Downloads from data.gov.sg, Singapore's open-data portal (2026-12-10).

There is no stable file URL: ``GET …/datasets/<id>/poll-download`` (no key) answers with a signed
S3 link, valid for an hour, to the CSV or GeoJSON. Without a key the API allows about three calls in
ten seconds, then answers ``TOO_MANY_REQUESTS``: wait and ask again. Everything on it is under the
Singapore Open Data Licence 1.0 (commercial use, redistribution and derivatives allowed; name the
source and link the licence; imply no endorsement).
"""

from __future__ import annotations

import time
from pathlib import Path

import requests

from .sources import USER_AGENT, Source, cache_dir, fetch

POLL = "https://api-open.data.gov.sg/v1/public/api/datasets/{id}/poll-download"
LICENCE = "Singapore Open Data Licence 1.0"
LICENCE_URL = "https://data.gov.sg/open-data-licence"


def dataset(dataset_id: str, key: str, attribution: str) -> Source:
    """A data.gov.sg dataset as a ``Source``; fetch it with :func:`fetch_dataset`."""
    return Source(key=key, url=POLL.format(id=dataset_id), licence=LICENCE, attribution=attribution)


def signed_url(src: Source, *, tries: int = 8, session=requests) -> str:
    """The signed link to the file behind ``src``, asking again (slower each time) while the API
    says it is busy or rate-limited."""
    last = ""
    for attempt in range(tries):
        r = session.get(src.url, timeout=60, headers={"User-Agent": USER_AGENT})
        body = {}
        try:
            body = r.json()
        except ValueError:
            pass
        data = body.get("data") or {}
        if r.ok and data.get("url"):  # 201 as often as 200
            return data["url"]
        last = f"HTTP {r.status_code} {str(body)[:200]}"
        time.sleep(5 + 5 * attempt)
    raise RuntimeError(f"{src.key}: data.gov.sg gave no download link ({last})")


def fetch_dataset(src: Source) -> Path:
    """The cached file of a data.gov.sg dataset, downloaded through a fresh signed link if needed."""
    dest = cache_dir() / src.key
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    return fetch(Source(key=src.key, url=signed_url(src), licence=src.licence, attribution=src.attribution))
