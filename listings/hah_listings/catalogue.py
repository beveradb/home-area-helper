"""The home filters every part of homearea.info shares (filters.json), and how they are applied.

A filter is applied by a source (its `up` template for that source and channel) or by us, on the
listing's tags and fields. A source that applied one stamps `ok:<id>` on every home it returned.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field as dc_field
from importlib import resources
from typing import Any

Value = bool | str | int | float
MAX_KEYS = 40
MAX_TEXT = 100
_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


@dataclass(frozen=True)
class Entry:
    id: str
    label: str
    kind: str  # flag | category | types | min | max | date | text
    section: str
    channels: tuple[str, ...]
    sources: tuple[str, ...]
    tag: str | None = None
    field: str | None = None
    # our own check sees every home the source sends: true, or per channel ({"rent": true})
    complete: bool | dict = False
    choices: Any = None
    default: dict[str, str] = dc_field(default_factory=dict)
    up: dict[str, dict[str, dict[str, str]]] = dc_field(default_factory=dict)

    def values(self, channel: str) -> set[str]:
        c = self.choices[channel] if isinstance(self.choices, dict) else self.choices
        return {str(v) for v, _ in c or []}


def _text() -> str:
    return resources.files("hah_listings").joinpath("filters.json").read_text("utf-8")


# which catalogue is running, for /healthz: the app's live checks compare it with main's filters.json
CATALOGUE_HASH = hashlib.sha256(_text().encode("utf-8")).hexdigest()[:12]


def _load() -> tuple[dict[str, Entry], list[tuple[str, str]]]:
    raw = json.loads(_text())
    out = {}
    for e in raw["filters"]:
        out[e["id"]] = Entry(
            id=e["id"], label=e["label"], kind=e["kind"], section=e["section"], channels=tuple(e["channels"]),
            sources=tuple(e["sources"]), tag=e.get("tag"), field=e.get("field"), complete=e.get("complete", False),
            choices=e.get("choices"), default=e.get("default", {}), up=e.get("up", {}),
        )
    return out, [tuple(s) for s in raw["sections"]]


CATALOGUE, SECTIONS = _load()


def _number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and 0 <= v <= 1e9


def _valid(e: Entry, channel: str, v: Any) -> bool:
    if e.kind == "flag":
        return v is True
    if e.kind == "category":
        return v in ("only", "hide", "either")
    if e.kind == "types":
        parts = v.split(",") if isinstance(v, str) else []
        return bool(parts) and set(parts) <= e.values(channel)
    if e.kind in ("min", "max"):
        return _number(v)
    if e.kind == "date":
        return isinstance(v, str) and bool(_DATE.match(v))
    if e.kind == "text":
        return isinstance(v, str) and 0 < len(v.strip()) <= MAX_TEXT
    return False


def validate_more(channel: str, more: dict[str, Any]) -> dict[str, Value]:
    """The filters as sent, or ValueError naming the first that isn't one of ours."""
    if len(more) > MAX_KEYS:
        raise ValueError("too many filters")
    for k, v in more.items():
        e = CATALOGUE.get(k)
        if e is None or channel not in e.channels or not _valid(e, channel, v):
            raise ValueError(f"filter {k!r}")
    return more


def _token(e: Entry, v: Value) -> list[str]:
    """The keys into an `up` template a value uses."""
    if e.kind == "flag":
        return ["true"]
    if e.kind == "category":
        return [str(v)]
    if e.kind == "types":
        return str(v).split(",")
    return ["*"]


def _fill(t: str, v: Value) -> str:
    if isinstance(v, str) and (m := _DATE.match(v)):
        t = t.replace("{mdy}", f"{m[2]}/{m[3]}/{m[1]}")
    num = (str(int(v)) if float(v) == int(v) else str(v)) if _number(v) else str(v)
    return t.replace("{v}", num)


def upstream(source: str, channel: str, more: dict[str, Value] | None) -> tuple[list[tuple[str, str]], list[str]]:
    """The parameters a source is sent for these filters (same names merged with commas), and the ids it applies."""
    merged: dict[str, list[str]] = {}
    ids = []
    for k, v in sorted((more or {}).items()):
        e = CATALOGUE.get(k)
        templates = (e.up.get(source) or {}).get(channel) if e else None
        if not templates:
            continue
        tokens = _token(e, v)
        # a value the source can take only in part (one type of two) isn't sent: we apply it ourselves
        if not all(t in templates for t in tokens):
            continue
        ids.append(k)
        for t in (templates[t] for t in tokens):
            # the template is split before the value goes in, so a value can't add a parameter
            for pair in t.split("&"):
                name, _, val = pair.partition("=")
                val = _fill(val, v)
                if val not in merged.setdefault(name, []):
                    merged[name].append(val)
    return [(n, ",".join(vs)) for n, vs in merged.items()], ids


def ours(e: Entry, channel: str | None = None) -> bool:
    """We can apply it ourselves to every home a source sends (on this channel)."""
    complete = e.complete.get(channel, False) if isinstance(e.complete, dict) else e.complete
    return bool(complete) and (e.tag is not None or e.field is not None or e.kind == "types")


def base_ids(source: str, channel: str, more: dict[str, Value] | None) -> list[str]:
    """The upstream filters we couldn't apply ourselves: a cached answer without them can't stand in."""
    _, ids = upstream(source, channel, more)
    return [i for i in ids if not ours(CATALOGUE[i], channel)]


# the type of a home that's none of the choices (Redfin's "other"): known, so a type filter leaves it out
OTHER_TYPE = "otherType"


def _type_tags(e: Entry) -> set[str]:
    out: set[str] = {OTHER_TYPE}
    for c in (e.choices.values() if isinstance(e.choices, dict) else [e.choices or []]):
        out |= {str(v) for v, _ in c}
    return out


def check(id: str, home: Any, v: Value) -> bool:
    """Whether a home passes one filter, on what its listing says and what its source applied."""
    e = CATALOGUE[id]
    tags = set(home.tags or ())
    stamped = f"ok:{id}" in tags
    if e.kind == "category":
        if v == "either":
            return True
        known = e.tag is not None and e.tag in tags
        if v == "hide":
            return not known
        return known or stamped
    if e.kind == "flag":
        return (e.tag is not None and e.tag in tags) or stamped
    if e.kind == "types":
        known = tags & _type_tags(e)
        return not known or bool(known & set(str(v).split(","))) or stamped
    if e.kind == "text":
        text = (getattr(home, e.field, None) or "") if e.field else ""
        if text:
            low = text.lower()
            return all(w in low for w in str(v).lower().split())
        return stamped
    value = getattr(home, e.field, None) if e.field else None
    if value is None:
        # an unknown size or year passes a check we make ourselves (every such entry is complete on both channels)
        return stamped or ours(e)
    if e.kind == "min":
        return value >= v
    if e.kind == "max":
        return value <= v
    if e.kind == "date":
        return str(value)[:10] <= str(v)
    return True
