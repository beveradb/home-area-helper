import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_text()


def fixture_json(name: str):
    return json.loads(fixture_text(name))


@pytest.fixture(autouse=True)
def _no_secrets_from_the_shell(monkeypatch):
    """Tests never see real secrets or settings from the developer's environment."""
    import os

    for name in list(os.environ):
        if name.startswith("HAH_LISTINGS_") or name in ("TURNSTILE_SECRET", "SESSION_KEY", "RENTCAST_KEY", "NTFY_TOKEN"):
            monkeypatch.delenv(name, raising=False)
