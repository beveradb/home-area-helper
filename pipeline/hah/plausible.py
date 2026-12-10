"""``hah plausible``: is a built region's answer believable? Real searches at its biggest towns,
with the app's own engine (``engine/scripts/plausible.ts``, rules in ``engine/plausible/checks.ts``):
more time reaches more, a bike beats walking, a car beats a bike, public transport beats walking in
a city, "any public transport" covers each kind, the neighbourhood filters keep some of a city but
not all; and the region's cities against the same numbers in other regions.

Runs after ``hah validate`` in ``hah publish`` and blocks it on a FAIL (``transit-region`` aside, once
each short city's own warning is accepted), or on a warning nobody
accepted. Accept a warning with a reason, for this publish (``--accept "rule@Town=why"``) or for
good (``plausible_accepted.json``, by region). Writes ``plausible.json`` (published with the build:
other regions' publishes compare their cities with it) and ``plausible.md``, the sanity sheet.

Needs Node (the cloud builder's image has it) and the engine's packages, installed on first use.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
from pathlib import Path

from .publish import PUBLIC_URL

log = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
ENGINE = REPO / "engine"
DEFAULT_TOWNS = 5


def ensure_engine_packages() -> None:
    """``npm ci`` for the engine's workspace when its packages aren't there (a fresh checkout on
    the builder)."""
    if (REPO / "node_modules" / "pmtiles").exists() and (REPO / "node_modules" / ".bin" / "tsx").exists():
        return
    if not shutil.which("npm"):
        raise SystemExit("hah plausible needs Node and npm (the cloud image has them; on a Mac: brew install node)")
    log.info("installing the engine's packages (npm ci --workspace engine)")
    subprocess.run(["npm", "ci", "--workspace", "engine", "--no-audit", "--no-fund"], cwd=REPO, check=True)


def plausible(out_root: Path, region: str, *, accept: list[str] | None = None, towns: int = DEFAULT_TOWNS,
              host: str = PUBLIC_URL) -> int:
    """Run the suite on ``out_root/region``; returns its exit code (0: nothing blocks)."""
    region_dir = (out_root / region).resolve()
    if not (region_dir / "manifest.json").exists():
        raise SystemExit(f"{region_dir} has no manifest.json: build the region first")
    ensure_engine_packages()
    cmd = [str(REPO / "node_modules" / ".bin" / "tsx"), "scripts/plausible.ts", "--region", region, "--data", str(region_dir),
           "--towns", str(towns), "--host", host]
    for a in accept or []:
        cmd += ["--accept", a]
    log.info("plausible: %s", " ".join(cmd[1:]))
    return subprocess.run(cmd, cwd=ENGINE, env={**os.environ, "NODE_OPTIONS": os.environ.get("NODE_OPTIONS", "--max-old-space-size=8192")}).returncode


def plausible_build(out_root: Path, region: str, accept: list[str] | None = None) -> None:
    """``hah plausible`` for ``hah publish``: refuse to publish a build whose answers aren't believable."""
    if plausible(out_root, region, accept=accept):
        raise SystemExit(f"{region}: not published: `hah plausible` found answers that aren't believable (above). Fix the "
                         "build, or accept a warning with a reason: --accept \"<id>=<why it's fine>\". "
                         "--skip-plausible only for an emergency.")


def cmd_plausible(args: argparse.Namespace) -> None:
    raise SystemExit(plausible(Path(args.out), args.region, accept=args.accept, towns=args.towns, host=args.host.rstrip("/")))


def add_parser(sub: argparse._SubParsersAction) -> None:
    from .cli import DEFAULT_OUT

    p = sub.add_parser("plausible", help="real searches on a built region: are its answers believable?")
    p.add_argument("region")
    p.add_argument("--out", default=str(DEFAULT_OUT))
    p.add_argument("--towns", type=int, default=DEFAULT_TOWNS, help="how many of the region's biggest towns to search from")
    p.add_argument("--accept", action="append", default=[], metavar="ID=REASON",
                   help="accept a warning (rule or rule@Town), with the reason: recorded in plausible.json")
    p.add_argument("--host", default=PUBLIC_URL, help="data site, for other regions' results (peers)")
    p.set_defaults(func=cmd_plausible)
