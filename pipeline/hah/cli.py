"""``hah`` command line: build, publish and serve region data."""

from __future__ import annotations

import argparse
import importlib
import logging
import time
from functools import partial
from pathlib import Path

#: The steps every region's module has its own function for, in order.
STEPS = ["zones", "roads", "geocode", "basemap", "walkability", "transit", "manifest"]
#: What a build runs: the same, and the towns (one step shared by every region, hah/cities), made
#: from the steps before it and named by the manifest.
BUILD_STEPS = [*STEPS[:-1], "cities", STEPS[-1]]
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "out"


def _region(region_id: str):
    return importlib.import_module(f"hah.regions.{region_id.replace('-', '_')}")


SOURCES_FILE = "sources.json"


def record_sources(out: Path, step: str, read: dict[str, dict]) -> None:
    """Note in the build what ``step`` read (``sources.used``): ``sources.json``, published with
    the build, is how old each layer's data is (``hah refresh status``, docs/REFRESH.md). A step
    run again (``--only``) replaces its own entries and keeps the other steps'."""
    import datetime as dt
    import json

    path = out / SOURCES_FILE
    doc = json.loads(path.read_text()) if path.exists() else {"steps": {}}
    doc["steps"][step] = {"built": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "sources": read}
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True))


def cmd_build(args: argparse.Namespace) -> None:
    from .sources import used

    mod = _region(args.region)
    out = Path(args.out) / args.region
    steps = args.only or BUILD_STEPS
    for step in steps:
        fn = getattr(mod, f"build_{step}", None)
        if step == "cities":
            from .cities import build as cities

            fn = partial(cities.build_step if args.only else cities.build_step_or_keep, mod)
        if fn is None:
            logging.warning("region %s has no %s step, skipping", args.region, step)
            continue
        t0 = time.time()
        logging.info("building %s/%s ...", args.region, step)
        used(clear=True)
        fn(out)
        record_sources(out, step, used())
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
    b.add_argument("--only", nargs="+", choices=BUILD_STEPS)
    b.add_argument("--out", default=str(DEFAULT_OUT))
    b.add_argument("--skip-validate", action="store_true", help="don't run `hah validate` after a full build")
    b.set_defaults(func=cmd_build)
    for name in ("publish", "serve", "validate", "plausible", "cloud", "refresh"):
        try:
            mod = importlib.import_module(f"hah.{name}")
            mod.add_parser(sub)
        except ModuleNotFoundError:
            pass
    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
