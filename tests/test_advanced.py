"""The second layer: boundaries and the always-valid p-value, the Bayesian reading, uplift, regression adjustment, the delta method,
the follow-ups and the Sindh launch, each against a published value, a simulation or the planted truth."""

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
from conftest import CAL
from scipy import integrate
from scipy import stats as st

from walletfunnel import advanced, config, experiments, recovery, simulate


def test_obrien_fleming_boundaries_match_the_published_values():
    assert np.allclose(advanced.spending_bounds([0.2, 0.4, 0.6, 0.8, 1.0]), [4.877, 3.357, 2.680, 2.290, 2.031], atol=0.002)
    assert np.allclose(advanced.spending_bounds([0.5, 1.0]), [2.963, 1.969], atol=0.002)
    assert abs(advanced.spending_bounds([1.0])[0] - 1.960) < 0.002


def test_the_boundaries_spend_exactly_alpha_on_unequal_looks():
    t = np.array([0.15, 0.35, 0.5, 0.8, 1.0])
    bounds = advanced.spending_bounds(t)
    rng = np.random.default_rng(0)
    steps = rng.standard_normal((200_000, len(t))) * np.sqrt(np.diff(np.concatenate([[0], t])))
    z = np.cumsum(steps, axis=1) / np.sqrt(t)
    assert abs((np.abs(z) > bounds).any(axis=1).mean() - 0.05) < 0.003


def test_the_mixture_likelihood_ratio_has_mean_one_under_no_effect():
    """The property behind the always-valid p-value: with no effect, the mSPRT statistic is a ratio of densities whose average is
    exactly 1 (so by Ville's inequality it passes 1/alpha with chance at most alpha, at any time). Its tail is too heavy for an
    average of random draws to settle, so the average is worked out by numerical integration."""
    for variance, tau2 in ((1e-4, 4e-4), (5e-5, 1e-4), (4e-4, 1e-4)):
        width = 40 * np.sqrt(variance + tau2)
        mean, _ = integrate.quad(lambda d, v=variance, t=tau2: np.exp(advanced.msprt_log(d, v, t) + st.norm.logpdf(d, scale=np.sqrt(v))),
                                 -width, width, points=[0], limit=200)          # on the log scale, so that no term overflows
        assert abs(mean - 1) < 1e-6
    assert np.isclose(np.exp(advanced.msprt_log(0.01, 1e-4, 4e-4)), np.sqrt(0.2) * np.exp(0.4), rtol=1e-9)


def test_the_always_valid_p_value_keeps_its_promise_however_often_it_is_checked():
    rng = np.random.default_rng(1)
    diff, variance, _ = advanced._z_paths(rng, 3000, 60, 150, 0.4, 0.4)
    rejected = (advanced.msprt_log(diff, variance, 0.02 ** 2) >= np.log(20)).any(axis=1)
    assert rejected.mean() <= 0.05 + 0.008
    diff, variance, _ = advanced._z_paths(rng, 1000, 60, 150, 0.4, 0.45)
    assert (advanced.msprt_log(diff, variance, 0.02 ** 2) >= np.log(20)).any(axis=1).mean() > 0.9   # and finds a large lift


def test_the_design_comparison_puts_naive_peeking_alone_above_five_percent():
    table, info = advanced.compare_designs(0.37, 120, 61, 0.022, sims=1500, seed=3)
    rates = table.set_index("rule")["false_alarms"]
    assert rates["Check every day, stop at p < 0.05"] > 0.2
    assert (rates.drop("Check every day, stop at p < 0.05") < 0.08).all()
    assert info["obf_power"] > info["msprt_power"] and info["bounds"][-1] < 2.2


def test_the_bayesian_reading_agrees_with_the_classical_one(small_app):
    users, _, _ = small_app
    summary, value = advanced.bayesian(users, draws=100_000)
    m = experiments.exp1_metrics(users).set_index("key").loc["activated"]
    assert abs(summary["p_better"] - st.norm.cdf(m["diff"] / m["se"])) < 0.02
    assert abs(summary["lift_mean"] - m["diff"]) < 0.002
    assert (np.diff(value["expected_net"]) < 0).all()              # the dearer a fraud flag, the less shipping is worth


def test_the_delta_method_matches_the_spread_of_clustered_data():
    rng = np.random.default_rng(2)
    estimates, delta, naive = [], [], []
    for _ in range(400):
        transactions = rng.poisson(rng.gamma(1.5, 6, 800)) + 0
        share = rng.beta(2, 8, 800)                                   # each user has their own share of bill payments
        bills = rng.binomial(transactions, share)
        r, se = advanced.delta_ratio(bills, transactions)
        estimates.append(r)
        delta.append(se)
        naive.append(np.sqrt(r * (1 - r) / transactions.sum()))
    spread = np.std(estimates, ddof=1)
    assert abs(np.mean(delta) / spread - 1) < 0.1 and np.mean(naive) < 0.8 * spread


def test_lin_estimator_is_least_squares_with_interactions_and_sharper_than_the_raw_difference():
    rng = np.random.default_rng(3)
    n = 4000
    x = rng.normal(size=(n, 2))
    t = rng.random(n) < 0.5
    y = 1 + 0.5 * t + x @ [2.0, -1.0] + 0.5 * t * x[:, 0] + rng.normal(size=n)
    lin = advanced.lin_estimate(y, t, x)
    xc = x - x.mean(axis=0)
    design = np.column_stack([np.ones(n), t, xc, t[:, None] * xc])
    assert np.isclose(lin["diff"], sm.OLS(y, design).fit().params[1])
    assert abs(lin["diff"] - 0.5) < 3 * lin["se"]
    raw = y[t].mean() - y[~t].mean()
    assert lin["se"] < 0.6 * np.sqrt(y[t].var() / t.sum() + y[~t].var() / (~t).sum()) and abs(raw - 0.5) < 0.3


def test_regression_adjustment_and_cuped_shrink_the_variance(small_app):
    users, months, _ = small_app
    a = advanced.adjustment(advanced.exp2_frame(users, months)).set_index("estimator")
    assert a.loc["Difference in means", "variance_reduction"] == 0
    assert 0 < a.loc["CUPED", "variance_reduction"] <= a.loc["Regression adjustment (Lin)", "variance_reduction"] + 0.05


def test_the_uplift_models_rank_users_by_their_planted_uplift():
    users, months, truth, latent = simulate.simulate_with_latent(CAL, n=40_000, seed=21)
    predictions, tenths, curve, summary = advanced.uplift(users, months)
    assert set(predictions["user_id"]) == set(latent["user_id"]) and len(tenths) == 10
    assert np.isclose(latent["exp2_true_uplift"].mean(), truth["exp2_true_ate_bills"])
    check_curve, check = recovery.uplift_check(predictions, latent, 0.3)
    assert check["spearman_proportional"] > 0.3 and check["true_kept_proportional"] > 0.45
    assert check["oracle_kept"] >= check["true_kept_proportional"] - 1e-9 and np.isclose(check_curve["oracle_kept"].iloc[-1], 1)


def test_the_follow_ups_find_what_was_planted(small_app):
    users, months, truth = small_app
    table, summary = advanced.follow_ups(users, months, advanced.exp2_frame(users, months))
    assert list(table["measure"]) == ["risk ratio", "difference in shares", "difference in means", "ratio"]
    churn = table.iloc[0]
    assert abs(np.log(churn["estimate"]) - np.log(truth["exp1_true_churn_ratio"])) < 4 * churn["se"]
    later = table.iloc[2]
    assert abs(later["estimate"] - truth["exp2_true_later_effect"]) < 4 * later["se"]
    assert summary["first_stage_f"] > 0


def test_the_launch_analysis_finds_the_planted_effect_and_its_placebos_find_nothing(small_app):
    users, _, truth = small_app
    cells, estimates, event, summary = advanced.launch(users)
    main = estimates.iloc[0]
    assert abs(main["estimate"] - truth["launch_true_att"]) < 4 * main["se"]
    placebos = estimates[estimates["kind"] != "estimate"]
    assert len(placebos) == 6 and (placebos["estimate"].abs() < 4 * placebos["se"]).all()
    assert list(event["month"]) == list(range(1, config.LAUNCH["last_month"] + 1))
    assert event.loc[event["reference"], "estimate"].iloc[0] == 0 and summary["pretrend_terms"] == 5
    assert cells["accounts"].sum() == summary["accounts"] == len(simulate.launch_sample(users))
    assert np.isclose(advanced.did_estimate(users)["diff"], main["estimate"])


def test_the_launch_sample_and_the_planted_rise(small_app):
    users, _, _ = small_app
    sample = simulate.launch_sample(users)
    assert sample["verified_at"].dt.month.between(1, config.LAUNCH["last_month"]).all()
    sindh = sample[sample["province"] == config.LAUNCH["province"]]
    after = sindh["verified_at"] >= pd.Timestamp(config.LAUNCH["start"])
    assert sindh.loc[after, "funded_at"].notna().mean() > sindh.loc[~after, "funded_at"].notna().mean()


@pytest.mark.parametrize("key", ["seq_designs", "seq_replay", "bayes_value", "uplift_tenths", "uplift_curve", "uplift_check",
                                 "adjustment", "per_transaction", "follow_ups", "launch_cells", "launch_estimates", "launch_event"])
def test_every_second_layer_table_is_committed(key):
    assert (config.PROCESSED / f"{key}.csv").exists()
