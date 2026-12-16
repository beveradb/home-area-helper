"""`hah cloud`: what a builder is given, and how a launch picks an instance (no AWS calls)."""

import subprocess
import types

import pytest

from hah import cloud


def _cloud():
    c = cloud.Cloud.__new__(cloud.Cloud)
    c.bucket, c.ecr = "homearea-build-1", "1.dkr.ecr.us-east-1.amazonaws.com/homearea-pipeline"
    return c


def test_user_data_puts_the_runs_settings_after_the_shebang_quoted(tmp_path):
    ud = cloud.user_data("r1", _cloud(), "abc123", "uv run hah build lu && echo 'it's done'", 6, ["lu", "osm"], True)
    lines = ud.split("\n")
    assert lines[0] == "#!/bin/bash"
    assert "RUN_ID=r1" in lines[1:12] and "SAVE_OUT=1" in lines[1:12] and "MAX_HOURS=6" in lines[1:12]
    # the shell reads back exactly what was asked, quotes and all
    head = "\n".join(lines[:12])
    got = subprocess.run(["bash", "-c", head + '\nprintf "%s|%s" "$COMMANDS" "$CACHE_PREFIXES"'], capture_output=True, text=True).stdout
    assert got == "uv run hah build lu && echo 'it's done'|lu osm"
    assert len(ud.encode()) < 16_000  # EC2's user-data limit


def test_a_fresh_build_leaves_regenerable_sources_out_of_the_sync(tmp_path):
    """--fresh: the builder's sync gets one --exclude per glob, unexpanded by the shell."""
    ud = cloud.user_data("r1", _cloud(), "abc", "true", 6, [], True, "", cloud.FRESH_EXCLUDE)
    head = "\n".join(ud.split("\n")[:12])
    (tmp_path / "osm").mkdir()  # a glob the shell could expand, if it were let
    script = head + '\nexcl=(); set -f; for g in ${CACHE_EXCLUDE:-}; do excl+=(--exclude "$g"); done; set +f; printf "%s\\n" "${excl[@]}"'
    got = subprocess.run(["bash", "-c", script], capture_output=True, text=True, cwd=tmp_path).stdout.split()
    assert got == [x for g in cloud.FRESH_EXCLUDE for x in ("--exclude", g)]
    assert "set -f; for g in ${CACHE_EXCLUDE:-}" in ud  # the builder does the same


class FakeEC2:
    def __init__(self, refuse):
        self.refuse = set(refuse)
        self.tried = []

    def describe_spot_price_history(self, **kw):
        return {"SpotPriceHistory": [{"InstanceType": t, "SpotPrice": str(p)} for t, p in
                                     (("m8gd.4xlarge", 0.30), ("m7gd.4xlarge", 0.20), ("r8gd.2xlarge", 0.25), ("r8gd.2xlarge", 0.22))]}

    def run_instances(self, **kw):
        self.tried.append((kw["InstanceType"], "InstanceMarketOptions" in kw))
        kinds = [t["ResourceType"] for t in kw["TagSpecifications"]]
        # AWS refuses a spot request's tags when there is no spot request
        assert ("spot-instances-request" in kinds) == ("InstanceMarketOptions" in kw)
        if kw["InstanceType"] in self.refuse:
            e = Exception("no capacity")
            e.response = {"Error": {"Code": "InsufficientInstanceCapacity"}}
            raise e
        return {"Instances": [{"InstanceId": "i-1", "InstanceType": kw["InstanceType"]}]}


def test_launch_tries_the_cheapest_spot_type_first_and_moves_on_when_there_is_no_capacity():
    c = _cloud()
    c.ec2 = FakeEC2(refuse={"m7gd.4xlarge"})
    inst = c.launch("r1", "#!/bin/bash", "large", spot=True)
    # priced types only, cheapest first (r8gd at its lowest zone price); unpriced ones skipped
    assert c.ec2.tried == [("m7gd.4xlarge", True), ("r8gd.2xlarge", True)]
    assert inst["InstanceType"] == "r8gd.2xlarge"


def test_launch_on_demand_uses_the_listed_order_and_gives_up_cleanly():
    c = _cloud()
    c.ec2 = FakeEC2(refuse=set(cloud.SIZES["small"]))
    with pytest.raises(SystemExit, match="no builder could start"):
        c.launch("r1", "#!/bin/bash", "small", spot=False)
    assert [t for t, spot in c.ec2.tried] == cloud.SIZES["small"] and not any(s for _, s in c.ec2.tried)


def test_unpushed_commits_are_refused(monkeypatch):
    def fake_git(*a):
        return {"rev-parse": "deadbeef", "branch": ""}[a[0]]

    monkeypatch.setattr(cloud, "_git", fake_git)
    monkeypatch.setattr(cloud.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=0))
    with pytest.raises(SystemExit, match="isn't on GitHub yet"):
        cloud._pushed_sha("HEAD")


def test_an_interrupted_spot_run_starts_again_on_spot_then_on_demand(monkeypatch):
    launched = []

    class C:
        bucket, ecr = "b", "e"

        def launch(self, run, ud, size, spot, wait_minutes=0):
            launched.append(spot)

    monkeypatch.setattr(cloud, "Cloud", C)
    monkeypatch.setattr(cloud, "_pushed_sha", lambda ref: "abc1234567")
    args = types.SimpleNamespace(ref="HEAD", max_hours=6, cache=None, no_save=False, size="small",
                                 on_demand=False, detach=False, no_retry=False, from_run=None, wait=0)
    # reclaims come in waves: twice more on spot, then on demand
    results = iter([cloud.INTERRUPTED] * 3 + [0])
    monkeypatch.setattr(cloud, "follow", lambda c, run: next(results))
    run, rc = cloud.start(args, "uv run hah build lu")
    assert launched == [True, True, True, False] and rc == 0
    launched.clear()
    results = iter([cloud.INTERRUPTED])
    args.on_demand, args.no_retry = False, True
    assert cloud.start(args, "x")[1] == cloud.INTERRUPTED and launched == [True]


def test_step_by_step_runs_each_step_on_top_of_the_ones_before(monkeypatch):
    from hah.cli import BUILD_STEPS as STEPS

    calls = []

    def fake_start(args, commands, _interrupted=0):
        calls.append((commands, list(args.from_run or [])))
        return f"r{len(calls)}", 0

    monkeypatch.setattr(cloud, "start", fake_start)
    args = types.SimpleNamespace(region="ca", from_run=["r0"], steps=None)
    run, rc = cloud.build_by_step(args)
    assert [c for c, _ in calls] == [f"uv run hah build ca --only {s}" for s in STEPS]
    assert calls[1][1] == ["r0", "r1"] and args.from_run == ["r0", *[f"r{i}" for i in range(1, len(STEPS) + 1)]]
    # a failed step stops there, and says how to carry on
    calls.clear()
    monkeypatch.setattr(cloud, "start", lambda a, c, _i=0: ("rx", 1) if "roads" in c else ("ry", 0))
    args = types.SimpleNamespace(region="ca", from_run=None, steps=None)
    assert cloud.build_by_step(args) == ("rx", 1)
    # carrying on: only the steps asked for
    monkeypatch.setattr(cloud, "start", lambda a, c, _i=0: calls.append(c) or ("rz", 0))
    calls.clear()
    cloud.build_by_step(types.SimpleNamespace(region="ca", from_run=["r1"], steps=["roads", "manifest"]))
    assert calls == ["uv run hah build ca --only roads", "uv run hah build ca --only manifest"]


def test_a_launch_waits_while_other_builds_hold_the_quota(monkeypatch):
    c = _cloud()
    c.ec2 = FakeEC2(refuse=set())
    tries = iter([cloud.QuotaFull("VcpuLimitExceeded"), {"InstanceId": "i-1"}])

    def fake(run, ud, size, spot):
        t = next(tries)
        if isinstance(t, Exception):
            raise t
        return t

    monkeypatch.setattr(c, "_launch", fake)
    monkeypatch.setattr(cloud.time, "sleep", lambda s: None)
    assert c.launch("r", "#!/bin/bash", "large", spot=True, wait_minutes=10)["InstanceId"] == "i-1"
    tries = iter([cloud.QuotaFull("VcpuLimitExceeded")])
    with pytest.raises(SystemExit, match="no builder could start"):
        c.launch("r", "#!/bin/bash", "large", spot=True, wait_minutes=0)


def test_following_a_run_rides_out_a_lost_connection(monkeypatch, capsys):
    from botocore.exceptions import EndpointConnectionError

    c = _cloud()
    calls = iter([EndpointConnectionError(endpoint_url="https://s3"), b"hello\n", b""])

    def get_bytes(key, start=0):
        v = next(calls)
        if isinstance(v, Exception):
            raise v
        return v

    c.get_bytes = get_bytes
    c.status = lambda run: {"phase": "done", "exit": 0}
    c.instances = lambda run=None, live=True: []
    monkeypatch.setattr(cloud.time, "sleep", lambda s: None)
    assert cloud.follow(c, "r1") == 0 and "hello" in capsys.readouterr().out
