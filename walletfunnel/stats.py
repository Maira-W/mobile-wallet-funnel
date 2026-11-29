"""The statistics the analysis uses, each written out in a few lines so the tests can check it against statsmodels or a textbook
value: an interval for a share, two-group comparisons, CUPED, the Holm correction, the sample-ratio check, sample sizes and
Kaplan-Meier survival."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

from . import config


def z_value(confidence: float = config.CONFIDENCE) -> float:
    return float(st.norm.ppf(0.5 + confidence / 2))


def wilson(successes, n, confidence: float = config.CONFIDENCE):
    """Wilson score interval for a share (numbers or arrays). It stays inside 0 to 1 and behaves for small groups."""
    z = z_value(confidence)
    successes, n = np.asarray(successes, dtype=float), np.asarray(n, dtype=float)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = successes / n
        centre = (p + z * z / (2 * n)) / (1 + z * z / n)
        half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def two_proportions(x1: int, n1: int, x0: int, n0: int, confidence: float = config.CONFIDENCE) -> dict:
    """Group 1 against group 0: the difference with a Wald interval, the two-sided p-value of the pooled z-test, and the relative
    change with an interval taken from the log of the ratio."""
    p1, p0 = x1 / n1, x0 / n0
    z = z_value(confidence)
    se = float(np.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0))
    pooled = (x1 + x0) / (n1 + n0)
    se0 = float(np.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n0)))
    stat = (p1 - p0) / se0 if se0 > 0 else 0.0
    ratio = p1 / p0 if p0 > 0 else np.nan
    log_se = float(np.sqrt((1 - p1) / x1 + (1 - p0) / x0)) if x1 > 0 and x0 > 0 else np.nan
    return {"n1": int(n1), "x1": int(x1), "p1": p1, "n0": int(n0), "x0": int(x0), "p0": p0, "diff": p1 - p0, "se": se,
            "ci_low": p1 - p0 - z * se, "ci_high": p1 - p0 + z * se, "z": stat, "p_value": float(2 * st.norm.sf(abs(stat))),
            "relative": ratio - 1, "relative_low": ratio * np.exp(-z * log_se) - 1, "relative_high": ratio * np.exp(z * log_se) - 1}


def welch(y1, y0, confidence: float = config.CONFIDENCE) -> dict:
    """Difference in means, with Welch's standard error and degrees of freedom (the groups may differ in spread)."""
    y1, y0 = np.asarray(y1, dtype=float), np.asarray(y0, dtype=float)
    n1, n0 = len(y1), len(y0)
    v1, v0 = y1.var(ddof=1) / n1, y0.var(ddof=1) / n0
    se = float(np.sqrt(v1 + v0))
    df = float((v1 + v0) ** 2 / (v1 ** 2 / (n1 - 1) + v0 ** 2 / (n0 - 1)))
    diff = float(y1.mean() - y0.mean())
    t = float(st.t.ppf(0.5 + confidence / 2, df))
    return {"n1": n1, "mean1": float(y1.mean()), "n0": n0, "mean0": float(y0.mean()), "diff": diff, "se": se,
            "ci_low": diff - t * se, "ci_high": diff + t * se, "t": diff / se, "df": df,
            "p_value": float(2 * st.t.sf(abs(diff / se), df)), "relative": diff / float(y0.mean())}


def cuped(y, x, treated, confidence: float = config.CONFIDENCE) -> dict:
    """CUPED: take theta * (x - mean of x) off each outcome, where x was measured before the test started and
    theta = cov(y, x) / var(x) over both arms. The difference in adjusted means estimates the same effect, with the variance cut
    by about corr(y, x) squared."""
    y, x, treated = np.asarray(y, dtype=float), np.asarray(x, dtype=float), np.asarray(treated, dtype=bool)
    theta = float(np.cov(y, x, ddof=1)[0, 1] / x.var(ddof=1))
    adjusted = y - theta * (x - x.mean())
    raw = welch(y[treated], y[~treated], confidence)
    out = welch(adjusted[treated], adjusted[~treated], confidence)
    out.update(theta=theta, correlation=float(np.corrcoef(y, x)[0, 1]), variance_reduction=1 - out["se"] ** 2 / raw["se"] ** 2,
               mean1=raw["mean1"], mean0=raw["mean0"], relative=out["diff"] / raw["mean0"])
    return out


def holm(p_values) -> np.ndarray:
    """Holm's step-down adjustment: the k-th smallest p-value is multiplied by (m - k + 1), and the result is kept increasing."""
    p = np.asarray(p_values, dtype=float)
    adjusted = np.empty(len(p))
    running = 0.0
    for rank, i in enumerate(np.argsort(p, kind="stable")):
        running = max(running, (len(p) - rank) * p[i])
        adjusted[i] = min(1.0, running)
    return adjusted


def srm(counts, shares=None) -> dict:
    """Sample-ratio check: a chi-square test that the arms got the shares the design set. A small p-value means the split itself
    went wrong (a bug in assignment or logging), and the comparison cannot be trusted."""
    counts = np.asarray(counts, dtype=float)
    shares = np.full(len(counts), 1 / len(counts)) if shares is None else np.asarray(shares, dtype=float)
    expected = counts.sum() * shares
    chi2 = float(((counts - expected) ** 2 / expected).sum())
    return {"chi2": chi2, "p_value": float(st.chi2.sf(chi2, len(counts) - 1))}


def mde(p0: float, n_per_arm: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """The smallest rise d in a share that a two-arm test of n_per_arm users each detects with the given power (two-sided): the
    d for which sample_size(p0, p0 + d) asks for exactly n_per_arm, so the two functions are inverses. Writing z2 for the squared
    sum of the z-values, n d^2 = z2 (2 p0 (1 - p0) + d (1 - 2 p0) - d^2) is a quadratic in d; this is its positive root."""
    z2 = (st.norm.ppf(1 - alpha / 2) + st.norm.ppf(power)) ** 2
    a, b, c = n_per_arm + z2, -z2 * (1 - 2 * p0), -2 * z2 * p0 * (1 - p0)
    return float((-b + np.sqrt(b * b - 4 * a * c)) / (2 * a))


def sample_size(p0: float, p1: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Users per arm needed to detect a change in a share from p0 to p1 (two-sided test)."""
    z = st.norm.ppf(1 - alpha / 2) + st.norm.ppf(power)
    return int(np.ceil(z ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / (p1 - p0) ** 2))


def noninferiority_size(p0: float, p1: float, margin: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Users per arm needed to show, one-sided, that a share rose by less than the margin, when it truly rose from p0 to p1."""
    z = st.norm.ppf(1 - alpha) + st.norm.ppf(power)
    return int(np.ceil(z ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / (margin - (p1 - p0)) ** 2))


def kaplan_meier(durations, events, confidence: float = config.CONFIDENCE) -> pd.DataFrame:
    """Survival at each time, starting from 1 at time 0, with Greenwood's variance and a log-log interval (which stays inside
    0 to 1). Events at a time count before people censored at that time leave the risk set."""
    t, e = np.asarray(durations), np.asarray(events, dtype=bool)
    z = z_value(confidence)
    rows = [{"time": 0, "at_risk": int(len(t)), "events": 0, "censored": 0, "survival": 1.0, "se_log": 0.0, "ci_low": 1.0, "ci_high": 1.0}]
    survival, greenwood = 1.0, 0.0
    for time in np.unique(t):
        at_risk = int((t >= time).sum())
        events = int((e & (t == time)).sum())
        if events:
            survival *= 1 - events / at_risk
            greenwood += events / (at_risk * (at_risk - events)) if at_risk > events else np.inf
        if 0 < survival < 1 and np.isfinite(greenwood):
            spread = z * np.sqrt(greenwood) / abs(np.log(survival))
            low, high = survival ** np.exp(spread), survival ** np.exp(-spread)
        else:
            low = high = survival
        rows.append({"time": time, "at_risk": at_risk, "events": events, "censored": int((~e & (t == time)).sum()),
                     "survival": survival, "se_log": float(np.sqrt(greenwood)), "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)
