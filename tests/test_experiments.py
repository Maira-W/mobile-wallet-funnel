"""The experiment analysis: the counts behind each comparison, the corrections, CUPED and the peeking simulation."""

import numpy as np

from walletfunnel import experiments, funnel, stats


def test_experiment_1_compares_the_right_counts(small_app):
    users, _, _ = small_app
    m = experiments.exp1_metrics(users).set_index("key")
    e = users[users["exp1_arm"] != ""]
    treated = (e["exp1_arm"] == "treatment").to_numpy()
    hit = funnel.reached(e)["activated"].to_numpy()
    assert m.loc["activated", "x1"] == hit[treated].sum() and m.loc["activated", "n0"] == (~treated).sum()
    verified = e["verified_at"].notna().to_numpy()
    assert m.loc["fraud", "n1"] == (treated & verified).sum()
    assert list(m["role"]) == ["secondary", "secondary", "secondary", "primary", "guardrail"]


def test_the_design_numbers(small_app):
    users, _, _ = small_app
    m = experiments.exp1_metrics(users)
    d = experiments.exp1_design(users, m)
    fraud = m.set_index("key").loc["fraud"]
    assert np.isclose(d["fraud_upper"], fraud["diff"] + 1.6448536 * fraud["se"]) and d["fraud_passes"] == (d["fraud_upper"] < d["fraud_margin"])
    assert stats.sample_size(d["baseline"], d["baseline"] + d["mde"]) - d["per_arm"] in (0, 0.5, 1, 1.5)
    assert d["days"] == 61 and 0 <= d["srm_p"] <= 1


def test_segments_are_holm_adjusted_over_all_ten(small_app):
    users, _, _ = small_app
    seg = experiments.exp1_segments(users)
    assert len(seg) == 10 and np.allclose(seg["p_holm"], stats.holm(seg["p_value"])) and (seg["p_holm"] >= seg["p_value"]).all()


def test_interaction_tests_have_the_right_degrees_of_freedom(small_app):
    users, _, _ = small_app
    tests, model = experiments.exp1_interactions(users)
    assert dict(zip(tests["dimension"], tests["terms"])) == {"Gender": 1, "Channel": 3, "Province": 3}
    assert list(model["term"]) == ["Treatment", "Women", "Treatment x Women"]
    assert np.allclose(tests["p_holm"], stats.holm(tests["p_value"]))


def test_experiment_2_uses_cuped_on_september(small_app):
    users, months, _ = small_app
    m, design = experiments.exp2_metrics(users, months)
    e = users.loc[users["exp2_arm"] != "", ["user_id", "exp2_arm"]]
    treated = (e["exp2_arm"] == "treatment").to_numpy()
    y = months[months["month"] == 10].set_index("user_id")["bill"].reindex(e["user_id"], fill_value=0).to_numpy()
    x = months[months["month"] == 9].set_index("user_id")["bill"].reindex(e["user_id"], fill_value=0).to_numpy()
    cuped = m[m["method"].str.startswith("CUPED")].iloc[0]
    assert np.isclose(cuped["diff"], stats.cuped(y, x, treated)["diff"])
    assert np.isclose(design["variance_reduction"], 1 - cuped["se"] ** 2 / m.iloc[0]["se"] ** 2)
    assert design["users"] == len(e)


def test_peeking_inflates_false_alarms_and_the_boundary_fixes_it():
    table, info = experiments.peeking(0.37, 100, 30, 0.03, sims=4000, seed=1)
    rate = table.set_index("looks")["false_positive_rate"]
    assert abs(rate[1] - 0.05) < 0.012                     # one look at the end keeps its promise
    assert rate.iloc[-1] > rate[1] + 0.1                    # looking every day does not
    assert info["boundary"] > info["critical"] and abs(info["fresh_false_positive_rate"] - 0.05) < 0.015
    assert info["power_boundary"] <= info["power_fixed"] + 0.05
