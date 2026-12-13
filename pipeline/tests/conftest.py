"""Shared test settings."""

import pytest


@pytest.fixture(autouse=True)
def _no_network_retry_waits(monkeypatch):
    """sources.fetch waits before retrying after a network failure; tests that fail downloads on
    purpose mustn't."""
    from hah import sources

    monkeypatch.setattr(sources, "NETWORK_RETRY_WAITS", (0, 0))
