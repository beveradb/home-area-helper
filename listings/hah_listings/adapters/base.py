"""The interface every listings source implements."""

from __future__ import annotations

from typing import Protocol

from ..config import RegionConfig
from ..models import Filters, Listing

Ring = list[tuple[float, float]]
BBox = tuple[float, float, float, float]


class Blocked(Exception):
    """The source refused or challenged us (403, 429, or a page where JSON was expected)."""


class SourceError(Exception):
    """Any other failure: timeout, server error, unexpected shape."""


class Adapter(Protocol):
    name: str
    attribution: dict[str, str]

    async def search(
        self, channel: str, ring: Ring, bbox: BBox, filters: Filters, region: RegionConfig
    ) -> tuple[list[Listing], bool]:
        """Homes inside `ring`, and whether the source's result cap was reached."""
        ...
