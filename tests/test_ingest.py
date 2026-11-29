"""The raw files and their manifest."""

import re
import shutil

from walletfunnel import config, ingest


def test_every_raw_file_matches_the_manifest():
    assert ingest.verify() == []


def test_the_manifest_records_where_each_file_came_from():
    files = ingest.manifest()["files"]
    assert len(files) == 6 and sum(name.endswith(".pdf") for name in files) == 5
    for entry in files.values():
        assert entry["source"].startswith("https://") and entry["licence"] and entry["retrieved_utc"]
        assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) and entry["bytes"] > 0


def test_a_changed_or_missing_file_is_caught(tmp_path, monkeypatch):
    raw = tmp_path / "raw"
    shutil.copytree(config.RAW, raw)
    monkeypatch.setattr(config, "RAW", raw)
    monkeypatch.setattr(config, "MANIFEST", raw / "MANIFEST.json")
    pdf = raw / "sbp" / "branchless_banking" / "bb_2025Q2.pdf"
    data = bytearray(pdf.read_bytes())
    data[100] ^= 1
    pdf.write_bytes(bytes(data))
    (raw / "worldbank" / "findex_panel_pakistan_and_peers.json").unlink()
    problems = ingest.verify()
    assert "changed: sbp/branchless_banking/bb_2025Q2.pdf" in problems
    assert "missing: worldbank/findex_panel_pakistan_and_peers.json" in problems
