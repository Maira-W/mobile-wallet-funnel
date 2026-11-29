"""The funnel on hand-made users with known answers, and the step models against the planted truth."""

import numpy as np
import pandas as pd
from conftest import CAL, make_users

from walletfunnel import config, funnel

STEPS = {"registered": 0.05, "verified": 1, "funded": 3, "activated": 4}


def hand_made():
    return make_users([
        {"installed_at": "2025-03-01 10:00", **STEPS},                                           # every step
        {"installed_at": "2025-03-01 11:00", "registered": 0.1},                                 # registered only
        {"installed_at": "2025-03-02 09:00", "registered": 0.1, "verified": 35},                 # verified too late
        {"installed_at": "2025-12-15 09:00", **STEPS},                                           # too late to count
        {"installed_at": "2025-05-01 09:00", "female": 1, "registered": 1, "verified": 2, "funded": 6},
        {"installed_at": "2025-05-01 12:00", "female": 1},
    ])


def test_only_installs_with_30_days_before_the_cut_count():
    users = hand_made()
    assert len(funnel.complete(users)) == 5
    assert funnel.CUT == pd.Timestamp("2026-01-01")              # an install on 1 December still has its 30 days


def test_the_funnel_counts_steps_within_30_days_of_install():
    f = funnel.overall(funnel.complete(hand_made())).set_index("key")
    assert list(f["users"]) == [5, 4, 2, 2, 1]
    assert np.allclose(f["share"], [1, 0.8, 0.4, 0.4, 0.2])
    assert np.allclose(f["step_conversion"], [1, 0.8, 0.5, 1, 0.5]) and list(f["lost"]) == [0, 1, 2, 0, 1]
    assert (f["share_low"] <= f["share"]).all() and (f["share"] <= f["share_high"]).all()


def test_the_treatment_arm_is_left_out_of_the_usual_funnel():
    users = hand_made()
    users.loc[0, "exp1_arm"] = "treatment"
    users.loc[1, "exp1_arm"] = "control"
    assert list(funnel.as_usual(users)["user_id"]) == [2, 3, 5, 6]


def test_the_gender_gap_steps_multiply_to_the_whole(small_app):
    users, _, _ = small_app
    gap = funnel.gender_gap(funnel.as_usual(users))
    steps, whole = gap[gap["key"] != "all"], gap[gap["key"] == "all"].iloc[0]
    assert np.isclose(np.prod(steps["ratio"]), whole["ratio"])
    assert np.isclose(steps["share_of_gap"].sum(), 1)


def test_months_are_shown_only_when_every_install_had_its_30_days(small_app):
    users, _, _ = small_app
    assert funnel.monthly(funnel.as_usual(users))["month"].max() == 11


def test_the_step_models_recover_the_planted_log_odds(small_app):
    users, _, truth = small_app
    from walletfunnel.recovery import planted_step
    record = {"planted": {"STEP1": config.STEP1, "STEP2": config.STEP2, "STEP3": config.STEP3, "STEP4": config.STEP4},
              "calibrated": {"step2_female": CAL.step2_female}}
    d = funnel.drivers(users)
    assert len(d) == 4 * (2 + 3 + 5)
    distance = [(r.coef - planted_step(record, r.key, r.term)) / r.se for r in d.itertuples()]
    assert np.max(np.abs(distance)) < 4                     # with 40 coefficients, a 4-standard-error miss would mean a mistake
