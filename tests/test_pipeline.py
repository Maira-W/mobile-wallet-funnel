"""The whole pipeline end to end: a small app from scratch to documents, then the full-size run against the committed results."""

import json

import numpy as np
import pandas as pd
import pytest

from walletfunnel import analysis, config, dashboard, report, simulate


@pytest.fixture(scope="module")
def small_run(tmp_path_factory):
    """Calibrate and simulate 15,000 installs from the raw files, then run the whole analysis, into temporary folders."""
    interim, processed = tmp_path_factory.mktemp("interim"), tmp_path_factory.mktemp("processed")
    simulate.run(n=15_000, interim=interim, processed=processed)
    summary = analysis.run(folder=processed, interim=interim, repeat_runs=2)
    return processed, summary


def test_every_table_is_written(small_run):
    folder, summary = small_run
    names = {p.name for p in folder.iterdir()}
    assert {f"{name}.csv" for name in dashboard.TABLES.values()} <= names
    assert {"summary.json", "simulation.json", "sbp_provinces.csv", "findex_pakistan.csv"} <= names
    assert summary["data"]["installs"] == 15_000 and summary["calibration"]["targets"] == 9


def test_the_figures_dashboard_and_documents_can_be_made_from_any_run(small_run, tmp_path, monkeypatch):
    """report.run() draws every figure, builds the dashboard and writes the documents: here from the small run, whose results
    differ from the committed ones, so every sentence chosen from the data is exercised again."""
    folder, _ = small_run
    for name, value in (("PROCESSED", folder), ("DOCS", tmp_path / "docs"), ("FIGURES", tmp_path / "docs" / "figures"),
                        ("DASHBOARD", tmp_path / "dashboard"), ("ROOT", tmp_path)):
        monkeypatch.setattr(config, name, value)
    report.run()
    assert len(list((tmp_path / "docs" / "figures").glob("*.png"))) == 22
    assert (tmp_path / "dashboard" / "dashboard.html").stat().st_size > 100_000 and (tmp_path / "index.html").exists()
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "{{" not in readme and "15,000 installs" in readme
    assert {p.name for p in (tmp_path / "docs").glob("*.md")} == {"recommendation_memo.md", "methodology.md", "simulation_and_data.md"}


def _close(a: pd.DataFrame, b: pd.DataFrame, name: str) -> None:
    assert list(a.columns) == list(b.columns) and len(a) == len(b), name
    for column in a.columns:
        if pd.api.types.is_numeric_dtype(a[column]) and pd.api.types.is_numeric_dtype(b[column]):
            assert np.allclose(a[column], b[column], rtol=1e-5, atol=1e-9, equal_nan=True), f"{name}: {column}"
        else:
            assert a[column].astype(str).equals(b[column].astype(str)), f"{name}: {column}"


def test_a_fresh_full_run_reproduces_the_committed_results(tmp_path):
    """The committed tables are what the code gives today: simulate the full app again and compare every table."""
    interim, processed = tmp_path / "interim", tmp_path / "processed"
    simulate.run(interim=interim, processed=processed)
    analysis.run(folder=processed, interim=interim)
    committed = sorted(p.name for p in config.PROCESSED.glob("*.csv"))
    assert committed == sorted(p.name for p in processed.glob("*.csv"))
    for name in committed:
        _close(pd.read_csv(processed / name), pd.read_csv(config.PROCESSED / name), name)
    fresh = json.loads((processed / "summary.json").read_text(encoding="utf-8"))
    stored = json.loads((config.PROCESSED / "summary.json").read_text(encoding="utf-8"))
    assert fresh.keys() == stored.keys()
    assert fresh["data"] == stored["data"] and fresh["recovery"]["covered"] == stored["recovery"]["covered"]
    assert np.isclose(fresh["exp1"]["diff"], stored["exp1"]["diff"]) and fresh["exp1"]["decision"] == stored["exp1"]["decision"]
