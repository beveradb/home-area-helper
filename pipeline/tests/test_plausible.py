import json
import types

import pytest

from hah import plausible


def test_plausible_runs_the_engine_suite_on_the_build_with_accepted_warnings(tmp_path, monkeypatch):
    (tmp_path / "ca").mkdir()
    (tmp_path / "ca" / "manifest.json").write_text(json.dumps({"id": "ca"}))
    calls = []
    monkeypatch.setattr(plausible, "ensure_engine_packages", lambda: None)
    monkeypatch.setattr(plausible.subprocess, "run", lambda cmd, **kw: calls.append((cmd, kw)) or types.SimpleNamespace(returncode=1))
    assert plausible.plausible(tmp_path, "ca", accept=["measure-varies=flat by design"], towns=3) == 1
    cmd, kw = calls[0]
    assert cmd[1:] == ["scripts/plausible.ts", "--region", "ca", "--data", str((tmp_path / "ca").resolve()), "--towns", "3",
                       "--host", "https://data.homearea.info", "--accept", "measure-varies=flat by design"]
    assert kw["cwd"] == plausible.ENGINE
    with pytest.raises(SystemExit, match="not published"):
        plausible.plausible_build(tmp_path, "ca")


def test_plausible_needs_a_build(tmp_path):
    with pytest.raises(SystemExit, match="no manifest.json"):
        plausible.plausible(tmp_path, "zz")


def test_the_standing_accepted_warnings_give_a_reason_for_each():
    accepted = json.loads((plausible.REPO / "pipeline/hah/plausible_accepted.json").read_text())
    for region, rules in accepted.items():
        assert isinstance(rules, dict), region
        for rule, reason in rules.items():
            assert "@" in rule or rule.replace("-", "").isalpha(), rule
            assert len(reason) > 20, f"{region} {rule}: say why it's fine"
