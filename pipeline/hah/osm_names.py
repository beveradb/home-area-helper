"""English names in an extract whose ``name`` tags carry two languages (Hong Kong, 2026-12-09).

Hong Kong maps names as "Chinese English" in one tag ("黃竹坑道 Wong Chuk Hang Road"), with
``name:en`` and ``name:zh`` beside it on almost every named road and place. The site is in English
(Andrew's rule), and search folds text to ASCII, so the Chinese half only gets in the way of what
is shown. :func:`english_extract` writes a copy of the clipped extract in which each of
``NAME_KEYS`` holds its English form: the ``<key>:en`` tag where there is one, else the value with
its Chinese characters taken out (when anything Latin is left). The Chinese stays in ``name:zh``.
Every build step that reads the extract (roads, walkability, search) then sees English names.
"""

from __future__ import annotations

import re
from pathlib import Path

import osmium

#: the tags people read or search by
NAME_KEYS = ("name", "addr:street", "addr:place", "addr:housename", "addr:city", "official_name", "short_name",
             "alt_name", "old_name")

#: CJK ideographs and their punctuation and full-width forms
_CJK = re.compile(r"[⺀-⿟　-〿぀-ヿ㐀-䶿一-鿿豈-﫿︰-﹏＀-￯]+")
_LATIN = re.compile(r"[A-Za-z]")


def english(value: str) -> str | None:
    """The Latin part of a two-language value ("英皇道 King's Road" -> "King's Road"), or None when
    there is no Chinese in it or nothing Latin besides."""
    if not _CJK.search(value):
        return None
    rest = re.sub(r"\s+", " ", _CJK.sub(" ", value)).strip(" ,;/-()")
    return rest if _LATIN.search(rest) else None


#: what ``addr:city`` holds for the whole territory ("Hong Kong", "九龍"): no town at all, so
#: dropped, and search gives each street its suburb instead
TERRITORY = {"hong kong", "hongkong", "hk", "kowloon", "new territories", "hong kong island", "香港", "九龍", "九龙", "新界",
             "香港島", "香港岛", "香港 hong kong", "九龍 kowloon", "新界 new territories"}


def english_tags(tags) -> dict[str, str] | None:
    """The object's tags with English names, or None when nothing changes."""
    d = {t.k: t.v for t in tags}
    changed = False
    for k in NAME_KEYS:
        v = d.get(k)
        if not v:
            continue
        en = d.get(f"{k}:en") or english(v)
        if en and en != v:
            d[k] = en
            changed = True
    if d.get("addr:city", "").strip().lower() in TERRITORY:
        del d["addr:city"]
        changed = True
    return d if changed else None


def english_extract(src: Path, dest: Path) -> Path:
    """``src`` rewritten with English names (above) at ``dest``; cached until ``src`` changes."""
    if dest.exists() and dest.stat().st_size > 0 and dest.stat().st_mtime >= src.stat().st_mtime:
        return dest
    tmp = dest.with_name(dest.name + ".partial.osm.pbf")
    tmp.unlink(missing_ok=True)
    header = osmium.io.Reader(str(src), osmium.osm.osm_entity_bits.NOTHING).header()
    writer = osmium.SimpleWriter(str(tmp), header=header)
    try:
        for obj in osmium.FileProcessor(str(src)):
            tags = english_tags(obj.tags)
            out = obj.replace(tags=tags) if tags is not None else obj
            if obj.is_node():
                writer.add_node(out)
            elif obj.is_way():
                writer.add_way(out)
            elif obj.is_relation():
                writer.add_relation(out)
    finally:
        writer.close()
    tmp.replace(dest)
    return dest
