"""sources.fetch with max_age_days: timetables are downloaded again when the cached copy is old."""

import os
import time

import pytest
import requests

from hah import sources
from hah.sources import Source, fetch

SRC = Source(key="transit/x/feed.zip", url="https://example.test/feed.zip", licence="", attribution="")


class _Response:
    status_code = 200
    headers: dict = {}

    def __init__(self, body: bytes):
        import io

        self.raw = io.BytesIO(body)
        self.raw.decode_content = False

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def cached(tmp_path, monkeypatch):
    def make(age_days: float):
        monkeypatch.setenv("HAH_CACHE", str(tmp_path))
        dest = tmp_path / SRC.key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"PKold")
        t = time.time() - age_days * 86400
        os.utime(dest, (t, t))
        return dest

    return make


def test_without_an_age_any_cached_copy_is_used(cached, monkeypatch):
    dest = cached(400)
    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: pytest.fail("downloaded"))
    assert fetch(SRC) == dest


def test_a_recent_copy_is_used_as_it_is(cached, monkeypatch):
    dest = cached(2)
    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: pytest.fail("downloaded"))
    assert fetch(SRC, max_age_days=7) == dest


def test_an_old_copy_is_downloaded_again(cached, monkeypatch):
    dest = cached(30)
    monkeypatch.setattr(sources.requests, "get", lambda *a, **k: _Response(b"PKnew"))
    assert fetch(SRC, max_age_days=7) == dest
    assert dest.read_bytes() == b"PKnew"


def test_when_the_new_download_fails_the_old_copy_is_used(cached, monkeypatch):
    dest = cached(30)

    def down(*_a, **_k):
        raise requests.ConnectionError("agency's server is down")

    monkeypatch.setattr(sources.requests, "get", down)
    assert fetch(SRC, max_age_days=7) == dest
    assert dest.read_bytes() == b"PKold"


def test_a_failed_download_is_tried_once_a_run(cached, monkeypatch):
    dest = cached(30)
    calls = []

    def down(*_a, **_k):
        calls.append(1)
        raise requests.ConnectionError("down")

    monkeypatch.setattr(sources, "_refresh_failed", set())
    monkeypatch.setattr(sources.requests, "get", down)
    assert fetch(SRC, max_age_days=7) == dest
    assert fetch(SRC, max_age_days=7) == dest
    assert len(calls) == 1 + len(sources.NETWORK_RETRY_WAITS)  # the first run's tries, none after


def test_used_records_what_was_read_and_how_old(cached):
    """``hah build`` writes ``used()`` into the build as sources.json: each layer's data age."""
    sources.used(clear=True)
    cached(age_days=10)
    fetch(SRC)
    rec = sources.used(clear=True)[SRC.key]
    assert rec["url"] == SRC.url and rec["bytes"] == 5
    age = time.time() - __import__("datetime").datetime.fromisoformat(rec["fetched"]).timestamp()
    assert 9.9 < age / 86400 < 10.1
    assert sources.used() == {}  # cleared


def test_record_sources_keeps_other_steps(tmp_path):
    import json

    from hah.cli import record_sources

    record_sources(tmp_path, "roads", {"osm/x.pbf": {"url": "u", "fetched": "2026-12-01T00:00:00+00:00", "bytes": 1}})
    record_sources(tmp_path, "transit", {"transit/a.zip": {"url": "v", "fetched": "2026-12-02T00:00:00+00:00", "bytes": 2}})
    record_sources(tmp_path, "transit", {"transit/b.zip": {"url": "w", "fetched": "2027-01-05T00:00:00+00:00", "bytes": 3}})
    doc = json.loads((tmp_path / "sources.json").read_text())
    assert set(doc["steps"]) == {"roads", "transit"}
    assert list(doc["steps"]["transit"]["sources"]) == ["transit/b.zip"]  # a step run again replaces its own


def test_a_network_failure_is_tried_again(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_CACHE", str(tmp_path))
    monkeypatch.setattr(sources, "NETWORK_RETRY_WAITS", (0, 0))
    calls = []

    def get(url, **kw):
        calls.append(url)
        if len(calls) < 3:
            raise requests.ConnectionError("Network is unreachable")
        return _Response(b"PKnew")

    monkeypatch.setattr(sources.requests, "get", get)
    assert fetch(SRC).read_bytes() == b"PKnew" and len(calls) == 3


def test_a_network_failure_that_persists_is_raised(tmp_path, monkeypatch):
    monkeypatch.setenv("HAH_CACHE", str(tmp_path))
    monkeypatch.setattr(sources, "NETWORK_RETRY_WAITS", (0,))

    def get(url, **kw):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(sources.requests, "get", get)
    with pytest.raises(requests.ConnectionError):
        fetch(SRC)
