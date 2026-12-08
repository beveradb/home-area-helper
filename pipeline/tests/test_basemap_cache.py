from hah import basemap


def test_an_extract_into_a_fresh_cache_makes_its_folder(tmp_path, monkeypatch):
    """A cloud builder starts with an empty cache: pmtiles can't write into a missing folder."""
    monkeypatch.setenv("HAH_CACHE", str(tmp_path / "cache"))
    ran = []

    def fake_run(cmd, check):
        out = cmd[3]
        assert (tmp_path / "cache/basemap").is_dir()
        open(out, "wb").write(b"PMTiles")
        ran.append(cmd)

    monkeypatch.setattr(basemap.subprocess, "run", fake_run)
    p = basemap.extract_basemap([5.59, 49.36, 6.67, 50.27], 14, "lu", build="20261207.pmtiles")
    assert p.read_bytes() == b"PMTiles" and len(ran) == 1
