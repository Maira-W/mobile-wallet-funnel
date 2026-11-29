"""The walkthrough notebook: its code is the code in notebook.py, every cell ran, and what it printed matches the results."""

import json

import pytest

from walletfunnel import config, notebook

nbformat = pytest.importorskip("nbformat")


@pytest.fixture(scope="module")
def nb():
    return nbformat.read(notebook.PATH, as_version=4)


def test_the_notebook_is_the_one_notebook_py_builds(nb):
    expected = notebook.cells()
    assert len(nb.cells) == len(expected)
    for cell, (kind, source) in zip(nb.cells, expected, strict=True):
        assert cell.cell_type == kind and cell.source == source


def test_every_code_cell_ran_without_an_error(nb):
    for cell in nb.cells:
        if cell.cell_type == "code":
            assert cell.execution_count is not None, cell.source[:60]
            assert not [o for o in cell.outputs if o.output_type == "error"], cell.source[:60]


def test_the_notebook_validates_as_nbformat(nb):
    nbformat.validate(nb)


def test_what_the_notebook_printed_matches_the_committed_results(nb):
    s = json.loads((config.PROCESSED / "summary.json").read_text(encoding="utf-8"))
    printed = "\n".join(o.get("text", "") for cell in nb.cells if cell.cell_type == "code" for o in cell.outputs if o.output_type == "stream")
    assert f"{s['data']['installs']:,} installs" in printed and f"{s['calibration']['met']} of {s['calibration']['targets']} targets met" in printed
    assert f"({s['retention']['s3']:.1%} in the results)" in printed and f"({s['gender']['ratio']:.3f} in the results)" in printed
    assert f"{s['recovery']['covered']} of {s['recovery']['quantities']} planted values covered" in printed


def test_the_notebook_has_its_plots(nb):
    images = sum(1 for cell in nb.cells if cell.cell_type == "code" for o in cell.outputs
                 if o.output_type == "display_data" and "image/png" in o.data)
    assert images >= 3
