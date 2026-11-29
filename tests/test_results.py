"""The committed results agree with each other, and the analysis found what was planted."""

import json

import numpy as np
import pandas as pd
import pytest

from walletfunnel import config

P = config.PROCESSED


@pytest.fixture(scope="module")
def s():
    return json.loads((P / "summary.json").read_text(encoding="utf-8"))


def read(name):
    return pd.read_csv(P / name)


def test_the_summary_matches_the_tables(s):
    f = read("funnel_overall.csv").set_index("key")
    assert np.isclose(s["funnel"]["activated_share"], f.loc["activated", "share"], rtol=1e-5)
    assert s["data"]["usual_installs"] == f.loc["installed", "users"]
    m = read("exp1_metrics.csv").set_index("key")
    assert np.isclose(s["exp1"]["diff"], m.loc["activated", "diff"], rtol=1e-5)
    assert np.isclose(s["exp1"]["fraud_diff"], m.loc["fraud", "diff"], rtol=1e-5)
    e2 = read("exp2_metrics.csv")
    assert np.isclose(s["exp2"]["cuped_diff"], e2.loc[e2["method"].str.startswith("CUPED"), "diff"].iloc[0], rtol=1e-5)
    assert s["calibration"]["met"] == s["calibration"]["targets"] == len(read("calibration.csv"))


def test_each_table_is_consistent_in_itself():
    v = read("channel_value.csv")
    assert np.allclose(v["per_100"], 100 * v["activated"] * v["still_active"], rtol=1e-5)
    mau = read("mau.csv")
    assert (mau["active_users"] == mau["new_users"] + mau["returning_users"]).all()
    gap = read("gender_gap.csv")
    assert np.isclose(gap.loc[gap["key"] != "all", "share_of_gap"].sum(), 1, atol=1e-4)
    cohorts = read("retention_cohorts.csv")
    assert cohorts["share"].between(0, 1).all() and (cohorts.loc[cohorts["months_since"] == 0, "share"] == 1).all()
    sv = read("survival.csv")
    assert ((sv["ci_low"] <= sv["survival"] + 1e-9) & (sv["survival"] <= sv["ci_high"] + 1e-9)).all()
    for _, part in sv.groupby(["group_type", "group"]):
        assert (np.diff(part.sort_values("time")["survival"]) <= 1e-9).all()
    seg = read("exp1_segments.csv")
    assert (seg["p_holm"] >= seg["p_value"] - 1e-12).all()
    assert len(read("step_drivers.csv")) == 4 * (2 + 3 + 5)


def test_the_analysis_recovers_the_planted_values(s):
    r = read("truth_recovery.csv")
    assert len(r) == s["recovery"]["quantities"] and r["covered"].sum() == s["recovery"]["covered"]
    assert (r["covered"] == ((r["ci_low"] <= r["planted"]) & (r["planted"] <= r["ci_high"]))).all()
    assert r["covered"].mean() >= 0.9 and r["distance_se"].abs().max() < 4


def test_on_more_simulated_years_the_methods_are_unbiased_and_their_intervals_honest():
    runs = read("repeat_runs.csv")
    assert runs["seed"].nunique() == config.REPEATS["runs"]
    for key, part in runs.groupby("key"):
        z = (part["estimate"] - part["planted"]) / part["se"]
        assert abs(z.mean()) < 3 / np.sqrt(len(part)), key           # no bias beyond what 20 draws allow
        assert part["covered"].mean() >= 0.8, key


def test_the_second_layer_tables_agree_with_the_summary(s):
    a = s["advanced"]
    designs = read("seq_designs.csv").set_index("rule")
    assert np.isclose(designs.loc["One look at the end", "false_alarms"], a["sequential_design"]["fixed_false_alarms"])
    assert abs(designs.loc["One look at the end", "false_alarms"] - 0.05) < 0.015 and designs["false_alarms"].max() > 0.2
    replay = read("seq_replay.csv")
    assert (replay["p_always_valid"].diff().dropna() <= 1e-12).all()            # an always-valid p-value never rises
    assert (replay["p_always_valid"] >= replay["p_naive"] - 1e-9).sum() >= 0.9 * len(replay)
    assert replay["known"].is_monotonic_increasing and replay["information"].iloc[-1] == 1
    cells = read("launch_cells.csv")
    assert cells["accounts"].sum() == a["launch"]["accounts"]
    estimates = read("launch_estimates.csv")
    assert np.isclose(estimates.iloc[0]["estimate"], a["launch"]["did"], rtol=1e-5) and len(estimates) == 7
    adj = read("adjustment.csv").set_index("estimator")
    assert np.isclose(adj.loc["Regression adjustment (Lin)", "variance_reduction"], a["adjustment"]["lin_variance_reduction"], rtol=1e-4)
    per = read("per_transaction.csv")
    assert per["diff"].nunique() == 1 and per.iloc[0]["se"] < per.iloc[1]["se"]
    curve = read("uplift_check.csv")
    assert (curve["oracle_kept"] >= curve["proportional_true_kept"] - 1e-9).all() and np.isclose(curve["oracle_kept"].iloc[-1], 1)


def test_the_peeking_simulation_keeps_one_look_at_five_percent(s):
    p = read("peeking.csv").set_index("looks")["false_positive_rate"]
    assert abs(p[1] - 0.05) < 0.015 and p.iloc[-1] > 0.2
    assert abs(s["peeking"]["fresh_false_positive_rate"] - 0.05) < 0.015
