"""Each statistic against statsmodels, scipy or a textbook value."""

import numpy as np
from scipy import stats as st
from statsmodels.duration.survfunc import SurvfuncRight
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import proportion_confint, proportions_ztest

from walletfunnel import stats


def test_wilson_matches_statsmodels():
    for x, n in [(0, 10), (3, 10), (37, 120), (980, 1000)]:
        assert np.allclose(stats.wilson(x, n), proportion_confint(x, n, alpha=0.05, method="wilson"), atol=1e-12)


def test_two_proportions_matches_the_pooled_z_test():
    res = stats.two_proportions(430, 1000, 304, 800)                 # unequal arms, so each arm's size must be used for its own share
    z, p = proportions_ztest([430, 304], [1000, 800])
    assert np.isclose(res["z"], z) and np.isclose(res["p_value"], p)
    assert np.isclose(res["diff"], 0.05)
    half = st.norm.ppf(0.975) * np.sqrt(0.43 * 0.57 / 1000 + 0.38 * 0.62 / 800)
    assert np.isclose(res["ci_low"], 0.05 - half) and np.isclose(res["ci_high"], 0.05 + half)
    assert res["relative_low"] < res["relative"] < res["relative_high"] and np.isclose(res["relative"], 0.43 / 0.38 - 1)


def test_welch_matches_scipy():
    rng = np.random.default_rng(1)
    a, b = rng.normal(1.2, 2, 300), rng.normal(1.0, 1, 500)
    res = stats.welch(a, b)
    ref = st.ttest_ind(a, b, equal_var=False)
    ci = ref.confidence_interval(0.95)
    assert np.isclose(res["t"], ref.statistic) and np.isclose(res["p_value"], ref.pvalue)
    assert np.isclose(res["ci_low"], ci.low) and np.isclose(res["ci_high"], ci.high)


def test_cuped_is_unbiased_cuts_the_variance_by_the_squared_correlation_and_agrees_with_regression():
    rng = np.random.default_rng(2)
    n = 40_000
    x = rng.gamma(2, 1, n)
    treated = rng.random(n) < 0.5
    y = 0.8 * x + rng.normal(0, 1, n) + 0.1 * treated
    res = stats.cuped(y, x, treated)
    assert abs(res["diff"] - 0.1) < 3 * res["se"]
    assert abs(res["variance_reduction"] - np.corrcoef(y, x)[0, 1] ** 2) < 0.02
    design = np.column_stack([np.ones(n), treated, x])
    assert abs(res["diff"] - np.linalg.lstsq(design, y, rcond=None)[0][1]) < 0.002


def test_holm_matches_statsmodels():
    p = np.array([0.01, 0.04, 0.03, 0.005, 0.2, 0.04])
    assert np.allclose(stats.holm(p), multipletests(p, method="holm")[1])


def test_the_sample_ratio_check_is_a_chi_square_test():
    res, ref = stats.srm([5100, 4900]), st.chisquare([5100, 4900])
    assert np.isclose(res["chi2"], ref.statistic) and np.isclose(res["p_value"], ref.pvalue)
    assert stats.srm([7000, 3000], [0.7, 0.3])["chi2"] == 0


def test_sample_size_gives_the_textbook_value_and_the_smallest_lift_is_its_inverse():
    assert stats.sample_size(0.10, 0.12) == 3839                  # (1.96 + 0.84)^2 (0.09 + 0.1056) / 0.02^2 = 3,838.1
    for p0, n in [(0.374, 7525), (0.05, 20_000), (0.6, 900)]:
        assert stats.sample_size(p0, p0 + stats.mde(p0, n)) in (n, n + 1)


def test_noninferiority_size():
    z = st.norm.ppf(0.95) + st.norm.ppf(0.8)
    assert stats.noninferiority_size(0.008, 0.008, 0.005) == int(np.ceil(z ** 2 * 2 * 0.008 * 0.992 / 0.005 ** 2))
    assert stats.noninferiority_size(0.008, 0.010, 0.005) > stats.noninferiority_size(0.008, 0.008, 0.005)


def test_kaplan_meier_matches_statsmodels():
    rng = np.random.default_rng(3)
    t, e = rng.integers(1, 10, 400), rng.random(400) < 0.6
    km = stats.kaplan_meier(t, e).set_index("time")
    ref = SurvfuncRight(t, e.astype(int))
    for time, prob, se in zip(ref.surv_times, ref.surv_prob, ref.surv_prob_se):
        assert np.isclose(km.loc[time, "survival"], prob)
        assert np.isclose(km.loc[time, "survival"] * km.loc[time, "se_log"], se)
    assert km.loc[0, "survival"] == 1 and (km["ci_low"] <= km["survival"]).all() and (km["survival"] <= km["ci_high"]).all()
