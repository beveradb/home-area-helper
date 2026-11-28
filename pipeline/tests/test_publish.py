import gzip
import json

from hah.publish import stage
from hah.serve import write_local_index


def test_stage_splits_compressed_and_raw(tmp_path):
    region = tmp_path / "out" / "gb"
    (region / "roads/walk/12/1").mkdir(parents=True)
    (region / "roads/walk/12/1/2.bin").write_bytes(b"HAHR" + b"\0" * 100)
    (region / "manifest.json").write_text(json.dumps({"id": "gb"}))
    (region / "zones-meta.json").write_text("{}")  # bookkeeping: not published
    big = tmp_path / "big.pmtiles"
    big.write_bytes(b"PMTiles" + b"\1" * 50)
    (region / "basemap").mkdir()
    (region / "basemap/gb.pmtiles").symlink_to(big)
    staging = tmp_path / "stage"
    staging.mkdir()
    assert stage(region, staging) == (2, 1)
    assert gzip.decompress((staging / "gz/roads/walk/12/1/2.bin").read_bytes()).startswith(b"HAHR")
    assert (staging / "raw/basemap/gb.pmtiles").read_bytes().startswith(b"PMTiles")
    assert not (staging / "gz/zones-meta.json").exists()


def test_local_index(tmp_path):
    (tmp_path / "gb").mkdir()
    (tmp_path / "gb/manifest.json").write_text(json.dumps({"id": "gb", "name": "Great Britain", "version": "dev", "bbox": [0, 0, 1, 1]}))
    (tmp_path / "empty").mkdir()
    idx = write_local_index(tmp_path)
    assert idx == {"regions": [{"id": "gb", "name": "Great Britain", "version": "dev", "path": "gb", "bbox": [0, 0, 1, 1]}]}
