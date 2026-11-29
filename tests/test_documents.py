"""The documents are generated from the results and are up to date; nothing in them is left unfilled or points nowhere."""

import re

import pytest

from walletfunnel import config, docs


def test_every_document_is_what_the_templates_and_results_give_today():
    values = docs.values()
    for template, path in docs.outputs().items():
        expected = docs.render((docs.TEMPLATE_DIR / template).read_text(encoding="utf-8"), values)
        assert path.read_text(encoding="utf-8") == expected, f"{path.name} is out of date: run python -m walletfunnel report"


def test_no_placeholder_is_left_and_every_local_link_and_figure_exists():
    for path in docs.outputs().values():
        text = path.read_text(encoding="utf-8")
        assert "{{" not in text and "}}" not in text, path.name
        for link in re.findall(r"\]\(([^)#\s]+)\)", text):
            if not link.startswith("http"):
                assert (path.parent / link).exists(), f"{path.name} links to {link}, which does not exist"
    assert len(list(config.FIGURES.glob("*.png"))) == 22


def test_a_placeholder_without_a_value_is_an_error():
    with pytest.raises(KeyError):
        docs.render("{{missing}}", {})
    assert docs.render("{{x:,}} and {{y}}", {"x": 1234, "y": "z"}) == "1,234 and z"


def test_the_readme_says_up_front_that_the_users_are_simulated():
    readme = (config.ROOT / "README.md").read_text(encoding="utf-8")
    assert "The users are simulated" in readme[:2500]
    assert "Limits" in readme and "dashboard" in readme.lower()


def test_the_sentences_follow_the_numbers():
    s = docs.summary()
    st = docs.statements(s)
    assert f"{s['funnel']['activated_share']:.1%}" in st["funnel"]
    assert f"{s['exp2']['cuped_diff']:+.2f}" in st["exp2"]
    worse = {**s, "exp1": {**s["exp1"], "ci_low": -0.01, "decision": "do not ship: no clear lift"}}
    assert "did not clearly change" in docs.statements(worse)["exp1"]
    assert docs.recommendations(worse)[0].startswith("**Do not ship")
    passed = {**s, "exp1": {**s["exp1"], "fraud_passes": True, "decision": "ship"}}
    assert "guardrail passes" in docs.statements(passed)["fraud"] and docs.memo_parts(passed)["exp1_heading"].endswith("passed")
