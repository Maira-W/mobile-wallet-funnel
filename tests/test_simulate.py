"""The simulated app follows its own rules: steps in order and within their windows, experiments where they should be, a
reproducible draw, and the calibration targets met."""

import numpy as np
import pandas as pd
from conftest import CAL

from walletfunnel import config, simulate

CUT = pd.Timestamp(config.END) + pd.Timedelta(days=1)


def test_each_step_follows_the_one_before_within_30_days_and_before_the_cut(small_app):
    users, _, _ = small_app
    before = users["installed_at"]
    had_before = pd.Series(True, index=users.index)
    for key in config.STEP_KEYS[1:]:
        at = users[f"{key}_at"]
        has = at.notna()
        assert had_before[has].all()                                       # no step without the one before it
        gap = at[has] - before[has]
        assert (gap >= pd.Timedelta(0)).all() and (gap <= pd.Timedelta(days=config.WINDOW_DAYS)).all()
        assert (at[has] < CUT).all()
        before, had_before = at, has
    assert (users["installed_at"] >= pd.Timestamp(config.START)).all() and (users["installed_at"] < CUT).all()


def test_the_simulation_is_reproducible_and_the_seed_matters():
    a, b, c = (simulate.simulate(CAL, n=3000, seed=s) for s in (4, 4, 5))
    pd.testing.assert_frame_equal(a[0], b[0])
    pd.testing.assert_frame_equal(a[1], b[1])
    assert a[2] == b[2] and not a[0]["activated_at"].equals(c[0]["activated_at"])


def test_experiment_1_covers_every_install_in_september_and_october_and_nothing_else(small_app):
    users, _, _ = small_app
    inside = (users["installed_at"] >= pd.Timestamp(config.EXP1["start"])) & (users["installed_at"] < pd.Timestamp("2025-11-01"))
    assert (users.loc[inside, "exp1_arm"] != "").all() and (users.loc[~inside, "exp1_arm"] == "").all()
    share = (users.loc[inside, "exp1_arm"] == "treatment").mean()
    assert abs(share - 0.5) < 0.03


def test_experiment_2_takes_users_who_started_before_september_and_transacted_in_it(small_app):
    users, months, _ = small_app
    in_exp = users[users["exp2_arm"] != ""]
    assert (in_exp["activated_at"].dt.month < config.EXP2["pre_month"]).all()
    september = set(months.loc[months["month"] == config.EXP2["pre_month"], "user_id"])
    assert set(in_exp["user_id"]) <= september
    eligible = users[users["activated_at"].notna() & (users["activated_at"].dt.month < config.EXP2["pre_month"])]
    assert set(eligible["user_id"]) & september == set(in_exp["user_id"])


def test_the_monthly_panel(small_app):
    users, months, _ = small_app
    activated = users.set_index("user_id")["activated_at"].dropna()
    assert set(months["user_id"]) <= set(activated.index)
    first = activated.dt.month
    assert (months["month"] >= months["user_id"].map(first)).all()
    firsts = months.merge(first.rename("first").reset_index(), on="user_id")
    assert firsts.loc[firsts["month"] == firsts["first"], "user_id"].nunique() == len(activated)   # everyone transacts in their first month
    assert (months["transactions"] >= 1).all()
    assert (months[simulate.TYPE_COLUMNS].sum(axis=1) == months["transactions"]).all()


def test_the_solver_and_the_verified_rate():
    target = 0.887
    b = simulate._solve(lambda x: simulate.verified_rate(1, x) / simulate.verified_rate(0, x), -4.0, 2.0, target)
    assert abs(simulate.verified_rate(1, b) / simulate.verified_rate(0, b) - target) < 1e-9
    window = simulate.within_install_window()
    assert all(0 < w <= 1 for w in window) and list(window) == sorted(window, reverse=True)


def test_the_expected_effect_of_experiment_1_matches_the_simulated_one(small_app):
    users, _, truth = small_app
    e = users[users["exp1_arm"] != ""]
    hit = (e["activated_at"] - e["installed_at"]) <= pd.Timedelta(days=config.WINDOW_DAYS)
    seen = hit[e["exp1_arm"] == "treatment"].mean() - hit[e["exp1_arm"] == "control"].mean()
    se = np.sqrt(2 * 0.4 * 0.6 / (len(e) / 2))
    assert abs(seen - truth["exp1_true_ate"]) < 4 * se


def test_the_committed_app_meets_every_calibration_target():
    c = pd.read_csv(config.PROCESSED / "calibration.csv")
    assert len(c) == 3 + len(config.PROVINCES) and c["within_tolerance"].all()
