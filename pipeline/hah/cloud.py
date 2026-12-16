"""``hah cloud``: build (and publish) a region on a one-off AWS builder instead of this machine.

For regions too big for a laptop (France, Canada, Germany) or to keep a laptop free. Each run
starts a Graviton instance with its own NVMe disk (spot by default) in the stack
``infra/aws/homearea-build.yaml``; it checks out a pushed commit, syncs the source cache from S3,
runs ``hah`` in the pipeline's image (``pipeline/Dockerfile``), saves the cache and the build back
to S3 and terminates itself. Nothing runs between builds. docs/OPERATIONS.md, "Building in the
cloud", is the guide.

    hah cloud build lu                       # build; follow the log; result kept in S3 for 30 days
    hah cloud build ca --publish             # build, validate, publish to R2
    hah cloud run -- "uv run hah build lu --only zones"
    hah cloud logs <run> -f | status [<run>] | stop <run> | fetch <run>
    hah cloud cache push ca/nar              # send sources made on this machine (cache path)
    hah cloud secrets push CLOUDFLARE_API_TOKEN CLOUDFLARE_ACCOUNT_ID
    hah cloud cost                           # this month's spend on the builds (credits not counted)

Credentials: ``HAH_AWS_ACCESS_KEY_ID`` / ``HAH_AWS_SECRET_ACCESS_KEY`` (the ``homearea-operator``
user; ~/Projects/beveradb/.envrc), so run it as ``direnv exec ~/Projects/beveradb uv run hah cloud …``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import os
import secrets
import shlex
import subprocess
import sys
import time
from pathlib import Path

log = logging.getLogger(__name__)

AWS_REGION = "us-east-1"
REPO = "beveradb/home-area-helper"
BUILDER_SCRIPT = Path(__file__).resolve().parents[1] / "cloud" / "builder.sh"
# Graviton with local NVMe, cheapest first at launch time. 64 GB for the big countries; 32 GB
# is plenty for a state or a small country (the Netherlands peaked at 10.6 GB on the Mac).
SIZES = {
    "large": ["m8gd.4xlarge", "m7gd.4xlarge", "r8gd.2xlarge", "r7gd.2xlarge", "m6gd.4xlarge"],
    "small": ["m8gd.2xlarge", "m7gd.2xlarge", "r8gd.xlarge", "r7gd.xlarge", "m6gd.2xlarge"],
    # 128 GB, still 16 vCPU (the on-demand quota): Canada's walkability step was killed at 64 GB
    "xlarge": ["r8gd.4xlarge", "r7gd.4xlarge", "r6gd.4xlarge"],
}
DEFAULT_MAX_HOURS = 6
QUOTA_CODES = ("VcpuLimitExceeded", "MaxSpotInstanceCountExceeded", "InstanceLimitExceeded")


class QuotaFull(Exception):
    """Every builder type was refused for the account's vCPU quota: other builds hold it."""
INTERRUPTED = 75  # exit code of a run whose spot builder AWS took back


# ----------------------------------------------------------------------------------------- AWS
def _creds() -> dict[str, str]:
    key = os.environ.get("HAH_AWS_ACCESS_KEY_ID")
    secret = os.environ.get("HAH_AWS_SECRET_ACCESS_KEY")
    if not key or not secret:
        raise SystemExit("No HAH_AWS_ACCESS_KEY_ID / HAH_AWS_SECRET_ACCESS_KEY: run under ~/Projects/beveradb's "
                         ".envrc (`direnv exec ~/Projects/beveradb uv run hah cloud …`). infra/aws/deploy.sh makes the key.")
    return {"aws_access_key_id": key, "aws_secret_access_key": secret}


def _session():
    import boto3

    return boto3.session.Session(region_name=AWS_REGION, **_creds())


def _aws_env(max_bandwidth: str | None = None) -> dict[str, str]:
    """Environment for the `aws` CLI (s3 sync): the operator's key, nothing from a profile;
    ``max_bandwidth`` ("4MB/s") caps a transfer so a home connection stays usable."""
    c = _creds()
    env = {k: v for k, v in os.environ.items() if not k.startswith("AWS_")}
    env.update(AWS_ACCESS_KEY_ID=c["aws_access_key_id"], AWS_SECRET_ACCESS_KEY=c["aws_secret_access_key"],
               AWS_DEFAULT_REGION=AWS_REGION)
    if max_bandwidth:
        cfg = Path.home() / ".cache" / "hah-cloud-aws-config"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text(f"[default]\ns3 =\n  max_bandwidth = {max_bandwidth}\n  max_concurrent_requests = 8\n")
        env["AWS_CONFIG_FILE"] = str(cfg)
    return env


class Cloud:
    def __init__(self) -> None:
        self.s = _session()
        self.account = self.s.client("sts").get_caller_identity()["Account"]
        self.bucket = f"homearea-build-{self.account}"
        self.ecr = f"{self.account}.dkr.ecr.{AWS_REGION}.amazonaws.com/homearea-pipeline"
        self.ec2 = self.s.client("ec2")
        self.s3 = self.s.client("s3")

    # runs live under runs/<id>/ (status.json, log.txt); builds under out/<id>/<region>.tar.zst
    def get_bytes(self, key: str, start: int = 0) -> bytes | None:
        try:
            kw = {"Range": f"bytes={start}-"} if start else {}
            return self.s3.get_object(Bucket=self.bucket, Key=key, **kw)["Body"].read()
        except self.s3.exceptions.NoSuchKey:
            return None
        except Exception as e:  # 416: nothing new past `start`
            if "InvalidRange" in str(e):
                return b""
            raise

    def get_text(self, key: str) -> str | None:
        b = self.get_bytes(key)
        return None if b is None else b.decode("utf-8", "replace")

    def status(self, run: str) -> dict | None:
        t = self.get_text(f"runs/{run}/status.json")
        return json.loads(t) if t else None

    def instances(self, run: str | None = None, live: bool = True) -> list[dict]:
        f = [{"Name": "tag:project", "Values": ["homearea"]}]
        if run:
            f.append({"Name": "tag:hah-run", "Values": [run]})
        if live:
            f.append({"Name": "instance-state-name", "Values": ["pending", "running", "shutting-down", "stopping"]})
        out = []
        for r in self.ec2.describe_instances(Filters=f)["Reservations"]:
            out += r["Instances"]
        return out

    def end_reason(self, run: str) -> str | None:
        """Why a run's builder ended, if it has: "interrupted" (AWS took a spot instance back) or
        AWS's own reason."""
        for i in self.instances(run, live=False):
            if i["State"]["Name"] in ("shutting-down", "terminated"):
                code = (i.get("StateReason") or {}).get("Code", "")
                return "interrupted" if "SpotInstanceTermination" in code else (code or "terminated")
        return None

    def spot_prices(self, types: list[str]) -> dict[str, float]:
        now = dt.datetime.now(dt.UTC)
        h = self.ec2.describe_spot_price_history(InstanceTypes=types, ProductDescriptions=["Linux/UNIX"],
                                                 StartTime=now)["SpotPriceHistory"]
        best: dict[str, float] = {}
        for p in h:
            best[p["InstanceType"]] = min(best.get(p["InstanceType"], 1e9), float(p["SpotPrice"]))
        return best

    def launch(self, run: str, user_data: str, size: str, spot: bool, wait_minutes: int = 0) -> dict:
        """Start a builder, the cheapest type first; when every type is refused only for the account's
        quota (other builds hold the vCPUs), try again every 5 minutes for up to ``wait_minutes``."""
        deadline = time.time() + wait_minutes * 60
        while True:
            try:
                return self._launch(run, user_data, size, spot)
            except QuotaFull as e:
                if time.time() >= deadline:
                    raise SystemExit(f"no builder could start: {e}; try later, --on-demand or --size small") from e
                log.warning("every builder type is over the account's quota (other builds): trying again in 5 minutes")
                time.sleep(300)

    def _launch(self, run: str, user_data: str, size: str, spot: bool) -> dict:
        types = SIZES[size]
        if spot:
            prices = self.spot_prices(types)
            types = sorted((t for t in types if t in prices), key=prices.get)
            log.info("spot prices now: %s", ", ".join(f"{t} ${prices[t]:.3f}/h" for t in types))
        last = None
        for t in types:
            kw = dict(
                LaunchTemplate={"LaunchTemplateName": "homearea-builder", "Version": "$Latest"},
                InstanceType=t, MinCount=1, MaxCount=1, UserData=user_data,
                TagSpecifications=[{"ResourceType": "instance", "Tags": [
                    {"Key": "project", "Value": "homearea"}, {"Key": "Name", "Value": f"homearea-builder {run}"},
                    {"Key": "hah-run", "Value": run}]}],
            )
            if spot:
                kw["InstanceMarketOptions"] = {"MarketType": "spot", "SpotOptions": {
                    "SpotInstanceType": "one-time", "InstanceInterruptionBehavior": "terminate"}}
                # only here: AWS refuses a spot request's tags on an on-demand launch
                kw["TagSpecifications"].append({"ResourceType": "spot-instances-request",
                                                "Tags": [{"Key": "project", "Value": "homearea"}]})
            try:
                inst = self.ec2.run_instances(**kw)["Instances"][0]
                log.info("started %s %s (%s) for run %s", "spot" if spot else "on-demand", t, inst["InstanceId"], run)
                return inst
            except Exception as e:  # no capacity for this type: try the next
                code = getattr(e, "response", {}).get("Error", {}).get("Code", "")
                if code in ("InsufficientInstanceCapacity", "SpotMaxPriceTooLow", "Unsupported",
                            "InstanceLimitExceeded", "MaxSpotInstanceCountExceeded", "VcpuLimitExceeded"):
                    log.warning("%s: %s; trying the next type", t, code)
                    last = e
                    continue
                raise
        code = getattr(last, "response", {}).get("Error", {}).get("Code", "")
        if code in QUOTA_CODES:
            raise QuotaFull(code)
        raise SystemExit(f"no builder could start ({last}); try --on-demand or --size small")


# ------------------------------------------------------------------------------------ commands
def _git(*a: str) -> str:
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()


def _pushed_sha(ref: str) -> str:
    sha = _git("rev-parse", ref)
    subprocess.run(["git", "fetch", "-q", "origin"], check=False)
    remote = _git("branch", "-r", "--contains", sha)
    if not remote:
        raise SystemExit(f"{sha[:10]} isn't on GitHub yet: push it first (the builder checks it out from there)")
    return sha


#: What a refresh (``--fresh``) downloads again instead of reading from the cache: OpenStreetMap
#: extracts and the files clipped or filtered from them, the basemap's tiles, and every timetable
#: (derived feeds are made again from their parents). Globs for ``aws s3 sync --exclude``, matched
#: against paths under ``cache/`` (``*`` crosses folders). Addresses and index tables made by
#: scripts or by hand stay as cached: docs/REFRESH.md, "What a refresh reads again".
FRESH_EXCLUDE = ("osm/*", "basemap/*", "find/*", "transit/*", "*.osm.pbf", "*tmp*")


def user_data(run: str, cloud: Cloud, sha: str, commands: str, max_hours: int, cache_prefixes: list[str],
              save_out: bool, from_run: str = "", cache_exclude: tuple[str, ...] = ()) -> str:
    head = {
        "RUN_ID": run, "BUCKET": cloud.bucket, "ECR": cloud.ecr, "AWS_REGION": AWS_REGION, "SHA": sha,
        "MAX_HOURS": str(max_hours), "CACHE_PREFIXES": " ".join(cache_prefixes),
        "CACHE_EXCLUDE": " ".join(cache_exclude), "COMMANDS": commands,
        "SAVE_OUT": "1" if save_out else "0", "FROM_RUN": from_run,
    }
    script = BUILDER_SCRIPT.read_text()
    lines = script.split("\n")
    vars_ = [f"{k}={shlex.quote(v)}" for k, v in head.items()]
    return "\n".join([lines[0], *vars_, *lines[1:]])


SPOT_RETRIES = 2  # spot launches after an interruption before trying on demand


def start(args: argparse.Namespace, commands: str, _interrupted: int = 0) -> tuple[str, int]:
    """Start a run; follow it unless --detach. Returns the run's id and exit code (0 if detached)."""
    cloud = Cloud()
    sha = _pushed_sha(args.ref)
    run = dt.datetime.now(dt.UTC).strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
    ud = user_data(run, cloud, sha, commands, args.max_hours, args.cache or [], not args.no_save, " ".join(args.from_run or []),
                   FRESH_EXCLUDE if getattr(args, "fresh", False) else ())
    cloud.launch(run, ud, args.size, spot=not args.on_demand, wait_minutes=getattr(args, "wait", 0))
    print(f"run {run}: {sha[:10]}: {commands}")
    print(f"  logs:   hah cloud logs {run} -f\n  status: hah cloud status {run}\n  stop:   hah cloud stop {run}")
    rc = 0 if args.detach else follow(cloud, run)
    if rc == INTERRUPTED and not args.on_demand and not args.no_retry:
        # nothing of the run was saved (the cache goes up at the end): start again, on spot a
        # couple of times (reclaims come in waves, and the on-demand vCPU quota is small), then
        # where AWS can't take the builder back
        _interrupted += 1
        if _interrupted > SPOT_RETRIES:
            print("AWS took the spot builder back again: starting the run on demand (--no-retry to stop this)")
            args.on_demand = True
        else:
            print(f"AWS took the spot builder back: starting the run again ({_interrupted} of {SPOT_RETRIES} on spot)")
        return start(args, commands, _interrupted)
    return run, rc


def _offline_errors() -> tuple[type[Exception], ...]:
    from botocore.exceptions import ConnectionClosedError, ConnectTimeoutError, EndpointConnectionError, ReadTimeoutError

    return (EndpointConnectionError, ConnectionClosedError, ConnectTimeoutError, ReadTimeoutError)


def follow(cloud: Cloud, run: str, poll: float = 10.0) -> int:
    """Print the run's log as it grows; return its exit code when it ends."""
    import codecs

    OFFLINE = _offline_errors()
    pos = 0
    text = codecs.getincrementaldecoder("utf-8")(errors="replace")  # a chunk may end mid-character
    missing_since = time.time()

    def show() -> None:
        nonlocal pos
        chunk = cloud.get_bytes(f"runs/{run}/log.txt", pos)
        if chunk:
            pos += len(chunk)
            sys.stdout.write(text.decode(chunk))
            sys.stdout.flush()

    while True:
        try:
            show()
            st = cloud.status(run)
            alive = bool(cloud.instances(run))
        except OFFLINE as e:  # this machine lost its connection (a laptop on the move): the run goes on
            log.warning("lost the connection (%s); the run goes on: trying again in a minute", type(e).__name__)
            time.sleep(60)
            missing_since = time.time()
            continue
        if st and st["phase"] in ("done", "failed"):
            time.sleep(5)  # the builder's last copy of the log lands just after its status
            show()
            print(f"\nrun {run} {st['phase']} (exit {st['exit']})")
            return int(st["exit"] if st["exit"] is not None else 1)
        if not alive and time.time() - missing_since > 60:
            reason = cloud.end_reason(run)
            print(f"\nrun {run}: the builder is gone without a final status ({reason or 'unknown'}). Last status: {st}")
            return INTERRUPTED if reason == "interrupted" else 1
        if alive:
            missing_since = time.time()
        time.sleep(poll)


def build_by_step(args: argparse.Namespace) -> tuple[str, int]:
    """``hah build`` one step a run, each run starting from the ones before (``--from``), so an
    interrupted spot builder loses one step, not the whole build. The last run validates."""
    from .cli import BUILD_STEPS

    region = shlex.quote(args.region)
    done: list[str] = list(args.from_run or [])
    run, rc = "", 0
    for step in (args.steps or BUILD_STEPS):
        args.from_run = list(done)
        run, rc = start(args, f"uv run hah build {region} --only {step}")
        if rc:
            print(f"step {step} failed (run {run}); the steps before it are saved: hah cloud build {args.region} "
                  f"--step-by-step --from {' '.join(done)}")
            return run, rc
        done.append(run)
    args.from_run = done
    return run, rc


def cmd_build(args: argparse.Namespace) -> None:
    region = args.region
    if args.fresh and args.cache:
        raise SystemExit("--fresh can't be combined with --cache: the exclusions are relative to the whole cache")
    if args.step_by_step:
        if args.detach:
            raise SystemExit("--step-by-step follows each step: it can't --detach")
        args.wait = args.wait or 120  # a step waits for a free builder rather than end the build
        run, rc = build_by_step(args)
        if rc:
            raise SystemExit(rc)
        # the steps are in args.from_run: validate (and the rest) in one last run on top of them
        cmds = [f"uv run hah validate {shlex.quote(region)}"]
    else:
        cmds = [f"uv run hah build {shlex.quote(region)}"]
    if args.corpus:
        # the held-out addresses are in the builder's cache: make the answer key there
        cmds.append(f"uv run python scripts/make_search_corpus.py {shlex.quote(region)}")
    if args.publish:
        version = f" --version {shlex.quote(args.version)}" if args.version else ""
        # the live checks are started from here when the run ends (the builder has no gh)
        accept = "".join(f" --accept {shlex.quote(a)}" for a in (args.accept or []))
        nxt = " --next-free-version" if args.next_free_version else ""
        nxt += f" --expect-live {shlex.quote(args.expect_live)}" if args.expect_live else ""
        cmds.append(f"uv run hah publish {shlex.quote(region)} --no-live-checks{version}{accept}{nxt}")
    run, rc = start(args, " && ".join(cmds))
    if args.publish and not args.detach and rc == 0 and not args.no_live_checks:
        from .publish import start_live_checks

        start_live_checks(f"cloud publish {region} ({run})")
    raise SystemExit(rc)


def cmd_run(args: argparse.Namespace) -> None:
    if args.commands[:1] == ["--"]:
        args.commands = args.commands[1:]
    if not args.commands:
        raise SystemExit("nothing to run: hah cloud run -- \"uv run hah build lu --only zones\"")
    raise SystemExit(start(args, " ".join(args.commands))[1])


def cmd_logs(args: argparse.Namespace) -> None:
    cloud = Cloud()
    if args.follow:
        raise SystemExit(follow(cloud, args.run))
    print(cloud.get_text(f"runs/{args.run}/log.txt") or "(no log yet)")


def cmd_status(args: argparse.Namespace) -> None:
    cloud = Cloud()
    if args.run:
        runs = [args.run]
    else:
        pages = cloud.s3.list_objects_v2(Bucket=cloud.bucket, Prefix="runs/", Delimiter="/")
        runs = sorted((p["Prefix"].split("/")[1] for p in pages.get("CommonPrefixes", [])), reverse=True)[:10]
    for run in runs:
        st = cloud.status(run) or {}
        inst = cloud.instances(run)
        state = ", ".join(f"{i['InstanceType']} {i['State']['Name']}" for i in inst) or "no instance"
        if not inst and st.get("phase") not in ("done", "failed"):
            st["phase"] = cloud.end_reason(run) or "lost"  # gone without a final status
        print(f"{run}  {st.get('phase', '?'):<10} exit={st.get('exit')}  {state}  updated {st.get('updated', '?')}")
    others = [i for i in cloud.instances() if not any(t["Key"] == "hah-run" for t in i.get("Tags", []))]
    for i in others:
        print(f"untracked instance {i['InstanceId']} {i['InstanceType']} {i['State']['Name']}")


def cmd_stop(args: argparse.Namespace) -> None:
    cloud = Cloud()
    ids = [i["InstanceId"] for i in cloud.instances(args.run)]
    if not ids:
        print("no running builder for", args.run)
        return
    cloud.ec2.terminate_instances(InstanceIds=ids)
    print("terminating", ", ".join(ids))


def cmd_fetch(args: argparse.Namespace) -> None:
    """Download a run's build into pipeline/out (for the search corpus, `hah serve`, or a publish from here)."""
    cloud = Cloud()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    listing = cloud.s3.list_objects_v2(Bucket=cloud.bucket, Prefix=f"out/{args.run}/").get("Contents", [])
    if not listing:
        raise SystemExit(f"no saved build for run {args.run} (results are kept 30 days)")
    repo_root = Path(_git("rev-parse", "--show-toplevel"))
    for obj in listing:
        name = obj["Key"].rsplit("/", 1)[1]
        if name == "repo-files.tar.zst" and args.no_repo_files:
            continue
        # the build goes to pipeline/out; files the run made in the repo (a corpus) to this checkout
        dest = repo_root if name == "repo-files.tar.zst" else out
        log.info("fetching %s (%.0f MB) into %s", name, obj["Size"] / 1e6, dest)
        get = subprocess.Popen(["aws", "s3", "cp", f"s3://{cloud.bucket}/{obj['Key']}", "-"], stdout=subprocess.PIPE,
                               env=_aws_env())
        unz = subprocess.Popen(["zstd", "-dcq"], stdin=get.stdout, stdout=subprocess.PIPE)
        subprocess.run(["tar", "-xv" if dest == repo_root else "-x", "-C", str(dest)], stdin=unz.stdout, check=True)
        if get.wait() or unz.wait():
            raise SystemExit("download failed")


def cmd_cache(args: argparse.Namespace) -> None:
    from .sources import cache_dir

    cloud = Cloud()
    dest = f"s3://{cloud.bucket}/cache"
    if args.action == "ls":
        prefix = (args.paths[0].rstrip("/") + "/") if args.paths else ""
        subprocess.run(["aws", "s3", "ls", f"{dest}/{prefix}"], env=_aws_env(), check=False)
        return
    if args.action == "push" and args.all:
        # everything this machine has, but nothing half-written or local-only
        cmd = ["aws", "s3", "sync", str(cache_dir()), dest, "--exclude", ".DS_Store", "--exclude", "*/.DS_Store",
               "--exclude", ".publish.lock/*", "--exclude", ".secrets/*", "--exclude", "*tmp*", "--exclude", "osm-dev/*", "--no-progress"]
        log.info("%s", " ".join(cmd))
        if not args.until_done:
            subprocess.run(cmd, env=_aws_env(args.max_bandwidth), check=True)
            return
        # a laptop on the move: wait for the network, sync (only what S3 lacks), and again until a
        # pass ends with nothing failed. Each pass's output: ~/.cache/hah-cloud/cache-push.log
        logf = Path.home() / ".cache" / "hah-cloud" / "cache-push.log"
        logf.parent.mkdir(parents=True, exist_ok=True)
        n = 0
        while True:
            while subprocess.run(["curl", "-s", "-o", "/dev/null", "--max-time", "10", "https://s3.us-east-1.amazonaws.com"]).returncode:
                time.sleep(30)
            n += 1
            with open(logf, "a") as out:
                out.write(f"\n== pass {n} {dt.datetime.now().isoformat(timespec='seconds')}\n")
                out.flush()
                r = subprocess.run(cmd, env=_aws_env(args.max_bandwidth), stdout=out, stderr=subprocess.STDOUT)
            failed = logf.read_text(errors="replace").split(f"== pass {n} ")[-1].count("upload failed")
            log.info("pass %d: exit %d, %d failed", n, r.returncode, failed)
            if r.returncode == 0 and failed == 0:
                log.info("the cache is all in S3")
                return
            time.sleep(60)
    for p in args.paths or []:
        local = cache_dir() / p
        if args.action == "push" and not local.exists():
            raise SystemExit(f"{local} doesn't exist")
        remote = f"{dest}/{p.rstrip('/')}"
        verb = "sync" if (local.is_dir() or p.endswith("/")) else "cp"
        src, dst = (str(local), remote) if args.action == "push" else (remote, str(local))
        cmd = ["aws", "s3", verb, src, dst, *(["--exclude", ".DS_Store"] if verb == "sync" else [])]
        log.info("%s", " ".join(cmd))
        subprocess.run(cmd, env=_aws_env(args.max_bandwidth), check=True)


def cmd_secrets(args: argparse.Namespace) -> None:
    cloud = Cloud()
    ssm = cloud.s.client("ssm")
    if args.action == "ls":
        for p in ssm.get_parameters_by_path(Path="/homearea/env/", Recursive=True)["Parameters"]:
            print(p["Name"].removeprefix("/homearea/env/"))
        return
    for name in args.names:
        if args.action == "rm":
            ssm.delete_parameter(Name=f"/homearea/env/{name}")
            print("removed", name)
            continue
        value = os.environ.get(name)
        if not value:
            raise SystemExit(f"{name} isn't set here")
        ssm.put_parameter(Name=f"/homearea/env/{name}", Value=value, Type="SecureString", Overwrite=True)
        print("stored", name)


def cmd_cost(args: argparse.Namespace) -> None:
    ce = _session().client("ce")
    today = dt.date.today()
    start_ = today.replace(day=1)
    r = ce.get_cost_and_usage(
        TimePeriod={"Start": start_.isoformat(), "End": (today + dt.timedelta(days=1)).isoformat()},
        Granularity="MONTHLY", Metrics=["UnblendedCost"],
        Filter={"And": [{"Tags": {"Key": "project", "Values": ["homearea"]}},
                        {"Not": {"Dimensions": {"Key": "RECORD_TYPE", "Values": ["Credit"]}}}]},
        GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}])
    total = 0.0
    for g in r["ResultsByTime"][0]["Groups"]:
        amt = float(g["Metrics"]["UnblendedCost"]["Amount"])
        total += amt
        print(f"  {g['Keys'][0]:<45} ${amt:7.2f}")
    print(f"homearea builds since {start_}: ${total:.2f} (paid from credits; budget alert at $100). "
          "Tagged costs show up a day late.")


def add_parser(sub: argparse._SubParsersAction) -> None:
    from .cli import DEFAULT_OUT

    c = sub.add_parser("cloud", help="build or publish on a one-off AWS builder (docs/OPERATIONS.md)")
    cs = c.add_subparsers(dest="cloud_cmd", required=True)

    def launch_opts(p: argparse.ArgumentParser) -> None:
        p.add_argument("--ref", default="HEAD", help="commit or branch to build (must be pushed); default HEAD")
        p.add_argument("--size", choices=sorted(SIZES), default="large", help="large: 16 vCPU 64 GB; small: 8 vCPU 32 GB; xlarge: 16 vCPU 128 GB")
        p.add_argument("--on-demand", action="store_true", help="not spot (dearer; can't be interrupted)")
        p.add_argument("--max-hours", type=int, default=DEFAULT_MAX_HOURS, help="the builder powers off after this")
        p.add_argument("--cache", nargs="+", metavar="PREFIX",
                       help="sync only these cache folders down (default: the whole cache)")
        p.add_argument("--no-save", action="store_true", help="don't keep pipeline/out in S3")
        p.add_argument("--from", dest="from_run", metavar="RUN", nargs="+",
                       help="start from these runs' saved builds (pipeline/out), in order: add the next steps of a long build")
        p.add_argument("--detach", action="store_true", help="start it and return")
        p.add_argument("--wait", type=int, default=0, metavar="MINUTES",
                       help="if other builds hold the account's vCPU quota, keep trying this long (--step-by-step: 120)")
        p.add_argument("--no-retry", action="store_true",
                       help="if AWS takes a spot builder back, don't start again on demand")

    b = cs.add_parser("build", help="build a region (and with --publish, publish it)")
    b.add_argument("region")
    b.add_argument("--publish", action="store_true")
    b.add_argument("--accept", action="append", default=[], metavar="ID=REASON",
                   help="with --publish: accept a `hah plausible` warning, with the reason (hah publish --accept)")
    b.add_argument("--version", help="data version for the publish (default: the manifest's)")
    b.add_argument("--next-free-version", action="store_true",
                   help="with --publish: if the version is taken, the next free one (2027-01-12b): unattended refreshes")
    b.add_argument("--expect-live", metavar="VERSION",
                   help="with --publish: switch only if VERSION is still live then (a refresh; hah publish --expect-live)")
    b.add_argument("--no-live-checks", action="store_true",
                   help="with --publish: don't start the live checks after it (a refresh starts them once, at its end)")
    b.add_argument("--step-by-step", action="store_true",
                   help="one build step a run, each saved: for long builds on spot (an interruption loses a step)")
    b.add_argument("--steps", nargs="+", metavar="STEP",
                   help="with --step-by-step: only these steps, in order (to carry on: --from the runs of the ones done)")
    b.add_argument("--fresh", action="store_true",
                   help="a refresh: download OSM, the basemap and timetables again instead of reading the cache (docs/REFRESH.md)")
    b.add_argument("--corpus", action="store_true",
                   help="also make the search corpus (app/corpus/search/<region>.jsonl); `hah cloud fetch` brings it back")
    launch_opts(b)
    b.set_defaults(func=cmd_build)

    r = cs.add_parser("run", help="run any commands in the pipeline folder on a builder")
    r.add_argument("commands", nargs=argparse.REMAINDER)
    launch_opts(r)
    r.set_defaults(func=cmd_run)

    lg = cs.add_parser("logs", help="a run's log")
    lg.add_argument("run")
    lg.add_argument("-f", "--follow", action="store_true")
    lg.set_defaults(func=cmd_logs)

    st = cs.add_parser("status", help="recent runs, or one")
    st.add_argument("run", nargs="?")
    st.set_defaults(func=cmd_status)

    sp = cs.add_parser("stop", help="terminate a run's builder")
    sp.add_argument("run")
    sp.set_defaults(func=cmd_stop)

    f = cs.add_parser("fetch", help="download a run's build into pipeline/out")
    f.add_argument("run")
    f.add_argument("--out", default=str(DEFAULT_OUT))
    f.add_argument("--no-repo-files", action="store_true", help="only the build, not files the run made in the repo")
    f.set_defaults(func=cmd_fetch)

    ca = cs.add_parser("cache", help="the S3 source cache: ls, push (from this machine's cache) or pull")
    ca.add_argument("action", choices=["ls", "push", "pull"])
    ca.add_argument("paths", nargs="*", help="paths relative to the cache folder")
    ca.add_argument("--all", action="store_true", help="push: this machine's whole cache (what S3 lacks)")
    ca.add_argument("--until-done", action="store_true",
                    help="with --all: wait out disconnections and sync again until a pass is clean (log: ~/.cache/hah-cloud/)")
    ca.add_argument("--max-bandwidth", help='cap the transfer, e.g. "4MB/s" (a home upload is about 7 MB/s)')
    ca.set_defaults(func=cmd_cache)

    se = cs.add_parser("secrets", help="environment for the builder (SSM /homearea/env/): ls, push NAME…, rm NAME…")
    se.add_argument("action", choices=["ls", "push", "rm"])
    se.add_argument("names", nargs="*")
    se.set_defaults(func=cmd_secrets)

    co = cs.add_parser("cost", help="this month's spend on builds")
    co.set_defaults(func=cmd_cost)
