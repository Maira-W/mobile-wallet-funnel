"""The dashboard is one self-contained page built from the committed results."""

import json

from walletfunnel import config, dashboard


def test_the_dashboard_is_what_the_results_give_today():
    page = (config.DASHBOARD / "dashboard.html").read_text(encoding="utf-8")
    assert page == dashboard.render(), "dashboard.html is out of date: run python -m walletfunnel report"


def test_the_data_inside_is_strict_json_with_every_table():
    payload = dashboard.payload()
    json.dumps(payload, allow_nan=False)
    assert set(dashboard.TABLES) | {"stats", "text", "memo", "links"} <= set(payload)
    assert payload["text"]["recommendations"] and all(isinstance(r, str) for r in payload["text"]["recommendations"])


def test_the_page_has_its_tabs_and_no_leftover_placeholder():
    page = (config.DASHBOARD / "dashboard.html").read_text(encoding="utf-8")
    assert "__DATA__" not in page and "__PLOTLY__" not in page and config.PLOTLY_JS in page
    for tab in ("answer", "funnel", "stays", "exp1", "exp2", "power", "further", "sindh", "checks", "method"):
        assert f'<section id="{tab}"' in page
    assert "prefers-color-scheme: dark" in page and 'data-theme="dark"' in page
    assert "dashboard/dashboard.html" in (config.ROOT / "index.html").read_text(encoding="utf-8")
