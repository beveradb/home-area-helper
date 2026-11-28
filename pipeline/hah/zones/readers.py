"""Readers for each nation's published deprivation index, returning canonical deciles."""

from __future__ import annotations

import csv
import re
from pathlib import Path

import openpyxl

from .canonical import ZoneData, rank_to_decile


def _norm(header: str) -> str:
    return re.sub(r"\s+", " ", header.replace("\n", " ")).strip().lower()


# England IoD2025 File 7: the decile column whose normalised header starts with this text.
_ENGLAND_DECILE_PREFIX = {
    "overall": "index of multiple deprivation (imd) decile",
    "income": "income decile",
    "employment": "employment decile",
    "education": "education, skills and training decile",
    "health": "health deprivation and disability decile",
    "crime": "crime decile",
    "access": "barriers to housing and services decile",
    "environment": "living environment decile",
}


def read_england_iod2025(path: Path) -> dict[str, ZoneData]:
    """IoD2025 File 7 (all ranks, scores, deciles). Headers are long and some contain
    embedded newlines/commas, so columns are matched on normalised header text."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        header = [_norm(h) for h in next(reader)]
        cols: dict[str, int] = {}
        for key, prefix in _ENGLAND_DECILE_PREFIX.items():
            matches = [i for i, h in enumerate(header) if h.startswith(prefix)]
            if len(matches) != 1:
                raise ValueError(f"IoD2025: expected one column for {key!r}, found {len(matches)}")
            cols[key] = matches[0]
        code_i = header.index("lsoa code (2021)")
        name_i = header.index("lsoa name (2021)")
        out: dict[str, ZoneData] = {}
        for row in reader:
            if not row or not row[code_i]:
                continue
            z = ZoneData(row[code_i], row[name_i], "eng", {k: int(float(row[i])) for k, i in cols.items()})
            z.validate()
            out[z.code] = z
    return out


_WALES_DOMAINS = {
    "WIMD": "overall",
    "Income": "income",
    "Employment": "employment",
    "Health": "health",
    "Education": "education",
    "Access to services": "access",
    "Housing": "housing",
    "Community safety": "safety",
    "Physical environment": "environment",
}


def read_wales_wimd2025(path: Path) -> dict[str, ZoneData]:
    """StatsWales WIMD 2025 index and domain table (long format: one row per area,
    domain and measure). Uses the published deciles."""
    out: dict[str, ZoneData] = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["Data description"] != "Decile" or row["Domain"] not in _WALES_DOMAINS:
                continue
            if not row["Area code"].startswith("W01") or not row["Data values"].strip():
                continue  # skip non-LSOA aggregates and "not available" cells
            z = out.setdefault(row["Area code"], ZoneData(row["Area code"], row["Area name"], "wal"))
            z.deciles[_WALES_DOMAINS[row["Domain"]]] = int(float(row["Data values"]))
    for z in out.values():
        z.validate()
    return out


_SCOTLAND_RANK_COLS = {
    "SIMD2020v2_Rank": "overall",
    "SIMD2020v2_Income_Domain_Rank": "income",
    "SIMD2020_Employment_Domain_Rank": "employment",
    "SIMD2020_Health_Domain_Rank": "health",
    "SIMD2020_Education_Domain_Rank": "education",
    "SIMD2020_Access_Domain_Rank": "access",
    "SIMD2020_Crime_Domain_Rank": "crime",
    "SIMD2020_Housing_Domain_Rank": "housing",
}
SCOTLAND_ZONES = 6976


def read_scotland_simd2020v2(
    path: Path, names: dict[str, str] | None = None, expect_all: bool = True
) -> dict[str, ZoneData]:
    """SIMD 2020v2 ranks workbook. Scotland publishes only ranks per domain, so deciles are
    derived as ceil(rank * 10 / 6976), the same banding SIMD uses for its overall decile."""
    wb = openpyxl.load_workbook(path, read_only=True)
    ws = wb["SIMD 2020v2 ranks"]
    rows = ws.iter_rows(values_only=True)
    header = [str(h) for h in next(rows)]
    idx = {name: header.index(name) for name in ["Data_Zone", *_SCOTLAND_RANK_COLS]}
    out: dict[str, ZoneData] = {}
    for row in rows:
        code = row[idx["Data_Zone"]]
        if not code:
            continue
        z = ZoneData(
            code,
            (names or {}).get(code, code),
            "sco",
            {canon: rank_to_decile(int(row[idx[col]]), SCOTLAND_ZONES) for col, canon in _SCOTLAND_RANK_COLS.items()},
        )
        z.validate()
        out[code] = z
    if expect_all and len(out) != SCOTLAND_ZONES:
        raise ValueError(f"SIMD: expected {SCOTLAND_ZONES} data zones, got {len(out)}")
    return out
