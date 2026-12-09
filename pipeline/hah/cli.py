"""``hah`` command line: build, publish and serve region data."""

from __future__ import annotations

import argparse
import importlib
import logging
import time
from pathlib import Path

STEPS = ["zones", "roads", "geocode", "basemap", "walkability", "transit", "manifest"]
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "out"


def _region(region_id: str):
    return importlib.import_module(f"hah.regions.{region_id.replace('-', '_')}")


def cmd_build(args: argparse.Namespace) -> None:
    mod = _region(args.region)
    out = Path(args.out) / args.region
    steps = args.only or STEPS
    for step in steps:
        fn = getattr(mod, f"build_{step}", None)
        if fn is None:
            logging.warning("region %s has no %s step, skipping", args.region, step)
            continue
        t0 = time.time()
        logging.info("building %s/%s ...", args.region, step)
        fn(out)
        logging.info("built %s/%s in %.0fs", args.region, step, time.time() - t0)
    if not args.only and not args.skip_validate:
        from .validate import run

        if run(Path(args.out), args.region).failed:
            raise SystemExit(f"{args.region} built, but failed validation (see FAIL lines above); don't publish it")


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(prog="hah", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="build region data into OUT/<region>/")
    b.add_argument("region")
    b.add_argument("--only", nargs="+", choices=STEPS)
    b.add_argument("--out", default=str(DEFAULT_OUT))
    b.add_argument("--skip-validate", action="store_true", help="don't run `hah validate` after a full build")
    b.set_defaults(func=cmd_build)
    for name in ("publish", "serve", "validate", "plausible", "cloud"):
        try:
            mod = importlib.import_module(f"hah.{name}")
            mod.add_parser(sub)
        except ModuleNotFoundError:
            pass
    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
