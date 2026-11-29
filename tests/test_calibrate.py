"""Reading the State Bank PDFs and the Findex extract, and the calibration targets they give."""

import numpy as np

from walletfunnel import calibrate, config


def test_every_quarter_parses_and_the_provinces_add_up_to_the_country():
    national, provinces = calibrate.sbp_tables()
    assert list(national["quarter"]) == list(config.BB_QUARTERS)
    totals = national.set_index("quarter")["accounts"]
    for quarter, part in provinces.groupby("quarter"):
        assert set(part["province"]) == set(config.PROVINCES)
        assert abs(part["accounts"].sum() - totals[quarter]) < 1
        assert np.isclose(part["share"].sum(), 1)
    assert (national["active_accounts"] < national["accounts"]).all() and (np.diff(national["accounts"]) > 0).all()
    assert national["female_share"].between(0.25, 0.40).all()


def test_the_latest_quarter_has_the_published_figures():
    national, _ = calibrate.sbp_tables()
    latest = national.set_index("quarter").loc[config.BB_LATEST]
    assert latest["accounts"] == 159_367_637
    assert round(latest["active_share"], 4) == 0.4687 and round(latest["female_share"], 4) == 0.3182


def test_the_findex_values_and_the_gender_ratio():
    fx = calibrate.findex().set_index("indicator")["value_pct"]
    assert round(fx["account.t.d.1"], 1) == 11.9 and round(fx["account.t.d.2"], 1) == 42.3
    assert round(fx["con1.1"], 1) == 30.1 and round(fx["con1.2"], 1) == 94.9
    t = calibrate.targets()
    assert np.isclose(t["female_to_male_among_phone_owners"], (fx["account.t.d.1"] / fx["con1.1"]) / (fx["account.t.d.2"] / fx["con1.2"]))
    assert round(t["female_to_male_among_phone_owners"], 3) == 0.887


def test_the_active_share_of_older_accounts_takes_out_the_new_ones():
    national, _ = calibrate.sbp_tables()
    nat = national.set_index("quarter")
    t = calibrate.targets()
    new = nat.loc["2026Q2", "accounts"] - nat.loc["2025Q4", "accounts"]
    assert t["new_accounts_6m"] == new
    assert np.isclose(t["active_share_mature"], (nat.loc["2026Q2", "active_accounts"] - new) / (nat.loc["2026Q2", "accounts"] - new))
    assert t["active_share_mature"] < t["active_share"]
    assert np.isclose(sum(t["province_mix"].values()), 1)
