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

    from hah_listings.config import SECRET_ENV

    for name in list(os.environ):
        if name.startswith("HAH_LISTINGS_") or name in SECRET_ENV.values():
            monkeypatch.delenv(name, raising=False)
