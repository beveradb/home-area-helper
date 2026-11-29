"""Calibrate the walkability score against real Walk Scores in Austin, TX.

Uses the 13,414 Austin streets with Walk Score, Bike Score and Transit Score from Andrew's
walkable-streets-polyline project (2022), and a Texas OSM extract clipped to the area they
cover. Scores Austin with exactly the pipeline's code, samples our score at each street's
point, and reports agreement before and after fitting a monotone calibration curve
(raw score quantiles -> Walk Score quantiles, smoothed to a few knots).

    uv run python scripts/calibrate_walkability.py \\
        --pbf ~/Projects/beveradb/hah-data-cache/us/texas-latest.osm.pbf \\
        --csv ~/Projects/beveradb/walkable-streets-polyline/data/batch-geocoder-output-filtered-formatted-with-walkscore.csv

Paste the printed CALIB_RAW / CALIB_WS into hah/walkability/score.py and the table into
docs/ACCURACY.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import subprocess
from pathlib import Path

import numpy as np

from hah.walkability import score as S
from hah.walkability.build import score_grid, walk_graph
from hah.walkability.pois import extract_pois

KNOTS = [0, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100]  # Walk Score values to place knots at


def read_csv(path: Path):
    lon, lat, ws = [], [], []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            try:
                lon.append(float(row["Lng"]))
                lat.append(float(row["Lat"]))
                ws.append(float(row["Walk Score"]))
            except (KeyError, ValueError):
                continue
    return np.array(lon), np.array(lat), np.array(ws)


def spearman(a, b) -> float:
    ra = np.argsort(np.argsort(a))
    rb = np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def agreement(ours: np.ndarray, ws: np.ndarray) -> dict:
    def band(v):
        return np.digitize(v, [25, 50, 70, 90])  # Walk Score's named bands

    return {
        "n": int(len(ws)),
        "pearson": round(float(np.corrcoef(ours, ws)[0, 1]), 3),
        "spearman": round(spearman(ours, ws), 3),
        "mae": round(float(np.abs(ours - ws).mean()), 1),
        "medianAbsErr": round(float(np.median(np.abs(ours - ws))), 1),
        "sameBand": round(float((band(ours) == band(ws)).mean()), 3),
        # "≥ 70" is the filter people will use most: how well does ours agree on it?
        "ws70_precision": round(float(((ours >= 70) & (ws >= 70)).sum() / max(1, (ours >= 70).sum())), 3),
        "ws70_recall": round(float(((ours >= 70) & (ws >= 70)).sum() / max(1, (ws >= 70).sum())), 3),
    }


def fit_curve(raw: np.ndarray, ws: np.ndarray) -> tuple[list[float], list[float]]:
    """Quantile mapping at fixed Walk Score knots: the raw score with the same rank as each
    knot. Monotone by construction; ends pinned to 0 and 100."""
    qs = [float((ws <= k).mean()) for k in KNOTS]
    raw_at = [float(np.quantile(raw, min(max(q, 0.0), 1.0))) for q in qs]
    xs, ys = [0.0], [0.0]
    for x, y in zip(raw_at[1:-1], KNOTS[1:-1]):
        if x > xs[-1] + 0.5 and y > ys[-1]:
            xs.append(round(x, 1))
            ys.append(float(y))
    top = max(xs[-1] + 1.0, float(np.quantile(raw, 0.999)))
    xs.append(round(min(top, 100.0), 1))
    ys.append(100.0)
    return xs, ys


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbf", required=True, type=Path)
    ap.add_argument("--csv", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "out" / "calibration")
    args = ap.parse_args()

    lon, lat, ws = read_csv(args.csv)
    pad = 0.05
    bbox = (lon.min() - pad, lat.min() - pad, lon.max() + pad, lat.max() + pad)
    args.out.mkdir(parents=True, exist_ok=True)
    clip = args.out / "austin.osm.pbf"
    if not clip.exists():
        subprocess.run(["osmium", "extract", "--overwrite", "-b", ",".join(f"{v:.4f}" for v in bbox), "-o", str(clip), str(args.pbf)], check=True)

    g = walk_graph(clip)
    pois = extract_pois(clip)
    grid, stats = score_grid(g, pois, bbox)
    raw = grid.sample(lon, lat)
    ok = np.isfinite(raw)
    raw, ws_ok = raw[ok], ws[ok]

    before = agreement(raw, ws_ok)
    xs, ys = fit_curve(raw, ws_ok)
    after = agreement(np.clip(np.interp(raw, xs, ys), 0, 100), ws_ok)
    # also: how much does the connectivity penalty matter? (score without it, same curve)
    report = {"bbox": [round(v, 4) for v in bbox], "stats": stats, "sampled": int(ok.sum()), "of": int(len(ws)),
              "uncalibrated": before, "calibrated": after, "CALIB_RAW": xs, "CALIB_WS": ys}
    (args.out / "calibration.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
    np.savez_compressed(args.out / "austin-samples.npz", lon=lon[ok], lat=lat[ok], ws=ws_ok, raw=raw)


if __name__ == "__main__":
    main()
