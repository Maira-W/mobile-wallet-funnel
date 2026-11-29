"""The two experiments, analysed the way they were designed: a check that the split worked, the primary metric with its interval,
the guardrail, and where the effect differs; CUPED for the second; and a simulation of what peeking does to false alarms.

Experiment 1, a simpler CNIC check: people installing in September and October were split at install. Primary metric: a first
transaction within 30 days of install. Guardrail: the share of new accounts flagged for fraud may not rise by more than
EXP1 fraud_margin. Every install in it had a full 30 days before the data cut.

Experiment 2, a bill-payment reminder: users who had started before September and transacted in September were split on
1 October. Metric: bill payments in October per user (zero for users who did not transact). September's bill payments, from
before the split, serve as the CUPED covariate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as st

from . import config, stats
from .funnel import STEP_NAME, gender_label, reached

PROVINCE_GROUP = {"Punjab (Including ISB)": "Punjab", "Sindh": "Sindh", "Khyber Pakhtunkhwa": "KP", "Balochistan": "Other",
                  "Azad Kashmir": "Other", "Gilgit-Baltistan": "Other"}
SEGMENTS = {"Gender": ("gender", ["Women", "Men"]), "Channel": ("channel", list(config.CHANNELS)),
            "Province": ("province_group", ["Punjab", "Sindh", "KP", "Other"])}
LOOKS = (1, 2, 4, 9, 61)              # how many times the result is checked during experiment 1's 61 days (9 is about weekly)


def exp1_days() -> int:
    return (pd.Timestamp(config.EXP1["end"]) - pd.Timestamp(config.EXP1["start"])).days + 1


def _frame(users: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    e = users[users["exp1_arm"] != ""]
    e = e.assign(gender=gender_label(e["female"]), province_group=e["province"].map(PROVINCE_GROUP))
    return e, (e["exp1_arm"] == "treatment").to_numpy()


def exp1_metrics(users: pd.DataFrame) -> pd.DataFrame:
    """Each step within 30 days of install, treatment against control (the last is the primary metric), and the fraud guardrail."""
    e, treated = _frame(users)
    r = reached(e)
    rows = []
    for key in config.STEP_KEYS[1:]:
        res = stats.two_proportions(int(r.loc[treated, key].sum()), int(treated.sum()), int(r.loc[~treated, key].sum()), int((~treated).sum()))
        rows.append({"metric": f"{STEP_NAME[key]} within 30 days", "key": key,
                     "role": "primary" if key == "activated" else "secondary", **res})
    verified = e["verified_at"].notna().to_numpy()
    fraud = e["fraud_flag"].to_numpy()
    res = stats.two_proportions(int(fraud[treated & verified].sum()), int((treated & verified).sum()),
                                int(fraud[~treated & verified].sum()), int((~treated & verified).sum()))
    rows.append({"metric": "Accounts flagged for fraud (of verified accounts)", "key": "fraud", "role": "guardrail", **res})
    return pd.DataFrame(rows)


def exp1_design(users: pd.DataFrame, metrics: pd.DataFrame) -> dict:
    """The split check, the power the design had, and the guardrail's one-sided bound against the margin."""
    e, treated = _frame(users)
    pre = users[(users["installed_at"] < pd.Timestamp(config.EXP1["start"]))]
    baseline = float(reached(pre)["activated"].mean())                 # before the experiment, so it is not affected by it
    per_arm = len(e) / 2
    split = stats.srm([int(treated.sum()), int((~treated).sum())], [config.EXP1["share_treated"], 1 - config.EXP1["share_treated"]])
    fraud = metrics.set_index("key").loc["fraud"]
    upper = float(fraud["diff"] + st.norm.ppf(1 - config.EXP1["alpha"]) * fraud["se"])
    margin = config.EXP1["fraud_margin"]
    p0, p1 = float(fraud["p0"]), float(fraud["p1"])
    return {"installs": int(len(e)), "treatment": int(treated.sum()), "control": int((~treated).sum()), "days": exp1_days(),
            "srm_chi2": split["chi2"], "srm_p": split["p_value"], "baseline": baseline, "per_arm": per_arm,
            "mde": stats.mde(baseline, per_arm, config.EXP1["alpha"], config.EXP1["power"]),
            "fraud_upper": upper, "fraud_margin": margin, "fraud_passes": upper < margin,
            "fraud_verified_per_arm": float(fraud["n1"] + fraud["n0"]) / 2,
            # verified accounts per arm for an 80% chance of passing the guardrail: if the change added no fraud, and if it added
            # as much as this test saw
            "fraud_needed_if_no_rise": stats.noninferiority_size(p0, p0, margin),
            "fraud_needed_if_rise_seen": stats.noninferiority_size(p0, p1, margin) if p1 - p0 < margin else None}


def exp1_segments(users: pd.DataFrame) -> pd.DataFrame:
    """The CNIC step itself (verified, among those who registered) by arm within each segment, with Holm-adjusted p-values over all
    the segments looked at."""
    e, treated = _frame(users)
    registered = e["registered_at"].notna().to_numpy()
    verified = e["verified_at"].notna().to_numpy()
    rows = []
    for dimension, (column, order) in SEGMENTS.items():
        for value in order:
            mask = registered & (e[column] == value).to_numpy()
            res = stats.two_proportions(int(verified[mask & treated].sum()), int((mask & treated).sum()),
                                        int(verified[mask & ~treated].sum()), int((mask & ~treated).sum()))
            rows.append({"dimension": dimension, "segment": value, **res})
    out = pd.DataFrame(rows)
    out["p_holm"] = stats.holm(out["p_value"])
    return out


def _cnic_model(e: pd.DataFrame, treated: np.ndarray, dimension: str):
    """A logistic model of the CNIC step among those who registered: arm, women, channel, and (for the province test) province
    group, plus the arm's interaction with the dimension tested."""
    registered = e["registered_at"].notna().to_numpy()
    part, arm = e[registered], treated[registered].astype(float)
    x = pd.DataFrame({"Intercept": 1.0, "Treatment": arm, "Women": part["female"].astype(float).to_numpy()}, index=part.index)
    for channel in list(config.CHANNELS)[1:]:
        x[channel] = (part["channel"] == channel).astype(float)
    if dimension == "Province":
        for group in SEGMENTS["Province"][1][1:]:
            x[group] = (part["province_group"] == group).astype(float)
    terms = {"Gender": ["Women"], "Channel": list(config.CHANNELS)[1:], "Province": SEGMENTS["Province"][1][1:]}[dimension]
    for term in terms:
        x[f"Treatment x {term}"] = x["Treatment"] * x[term]
    fit = sm.Logit(part["verified_at"].notna().astype(float), x).fit(disp=0)
    return fit, [f"Treatment x {t}" for t in terms]


def exp1_interactions(users: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Does the effect on the CNIC step differ by gender, channel or province? A joint Wald test of the interaction terms for each,
    on the log-odds scale, Holm-adjusted over the three; and the coefficients of the gender model."""
    e, treated = _frame(users)
    tests, coefficients = [], []
    for dimension in SEGMENTS:
        fit, terms = _cnic_model(e, treated, dimension)
        restriction = np.zeros((len(terms), len(fit.params)))
        for i, term in enumerate(terms):
            restriction[i, list(fit.params.index).index(term)] = 1
        wald = fit.wald_test(restriction, scalar=True)
        tests.append({"dimension": dimension, "terms": len(terms), "chi2": float(wald.statistic), "p_value": float(wald.pvalue)})
        if dimension == "Gender":
            ci = fit.conf_int(alpha=1 - config.CONFIDENCE)
            for term in ("Treatment", "Women", "Treatment x Women"):
                coefficients.append({"term": term, "coef": float(fit.params[term]), "se": float(fit.bse[term]),
                                     "ci_low": float(ci.loc[term, 0]), "ci_high": float(ci.loc[term, 1]),
                                     "p_value": float(fit.pvalues[term])})
    tests = pd.DataFrame(tests)
    tests["p_holm"] = stats.holm(tests["p_value"])
    return tests, pd.DataFrame(coefficients)


def exp2_metrics(users: pd.DataFrame, months: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """October bill payments by arm, raw and with CUPED; the share paying any bill; whether other transactions or the share
    active moved (guardrails); and September, before the split, as a check that the arms started alike."""
    e = users.loc[users["exp2_arm"] != "", ["user_id", "exp2_arm"]]
    treated = (e["exp2_arm"] == "treatment").to_numpy()
    during = months[months["month"] == config.EXP2["month"]].set_index("user_id")
    before = months[months["month"] == config.EXP2["pre_month"]].set_index("user_id")
    y = during["bill"].reindex(e["user_id"], fill_value=0).to_numpy()
    x = before["bill"].reindex(e["user_id"], fill_value=0).to_numpy()
    other = (during["transactions"] - during["bill"]).reindex(e["user_id"], fill_value=0).to_numpy()
    active = e["user_id"].isin(during.index).to_numpy()
    raw = stats.welch(y[treated], y[~treated])
    adjusted = stats.cuped(y, x, treated)
    rows = [{"metric": "Bill payments in October per user", "method": "difference in means", "role": "primary", **raw},
            {"metric": "Bill payments in October per user", "method": "CUPED (September bill payments)", "role": "primary",
             **{k: v for k, v in adjusted.items() if k not in ("theta", "correlation", "variance_reduction")}},
            {"metric": "Non-bill transactions in October per user", "method": "difference in means", "role": "guardrail",
             **stats.welch(other[treated], other[~treated])},
            {"metric": "Bill payments in September per user (before the split)", "method": "difference in means", "role": "balance check",
             **stats.welch(x[treated], x[~treated])}]
    for metric, flag, role in (("Paid at least one bill in October", y > 0, "secondary"), ("Transacted in October", active, "guardrail")):
        res = stats.two_proportions(int(flag[treated].sum()), int(treated.sum()), int(flag[~treated].sum()), int((~treated).sum()))
        rows.append({"metric": metric, "method": "difference in shares", "role": role, "mean1": res["p1"], "mean0": res["p0"],
                     **{k: res[k] for k in ("n1", "n0", "diff", "se", "ci_low", "ci_high", "p_value", "relative")}})
    split = stats.srm([int(treated.sum()), int((~treated).sum())])
    design = {"users": int(len(e)), "treatment": int(treated.sum()), "control": int((~treated).sum()), "srm_chi2": split["chi2"],
              "srm_p": split["p_value"], "theta": adjusted["theta"], "correlation": adjusted["correlation"],
              "variance_reduction": adjusted["variance_reduction"],
              "equivalent_sample_factor": 1 / (1 - adjusted["variance_reduction"])}
    return pd.DataFrame(rows), design


def peeking(baseline: float, per_arm_per_day: int, days: int, lift: float, sims: int = config.PEEKING["simulations"],
            seed: int = config.PEEKING["seed"], alpha: float = config.EXP1["alpha"]) -> tuple[pd.DataFrame, dict]:
    """A/A tests (no true difference) with experiment 1's size and length, checked after every day: how often a team that stops at
    the first p < 0.05 declares a winner, by how often it looks. Then a constant boundary that keeps false alarms at alpha with
    daily looks (set on one batch of simulations and checked on a fresh one), and what it costs in power for a real lift.
    The outcome is treated as known the day a user joins; with a 30-day outcome the looks start a month later, but the arithmetic
    of repeated looks is the same."""
    rng = np.random.default_rng(seed)
    n = per_arm_per_day * np.arange(1, days + 1)

    def abs_z(p_treated: float) -> np.ndarray:
        x1 = rng.binomial(per_arm_per_day, p_treated, (sims, days)).cumsum(axis=1)
        x0 = rng.binomial(per_arm_per_day, baseline, (sims, days)).cumsum(axis=1)
        pooled = (x1 + x0) / (2 * n)
        return np.abs((x1 - x0) / n) / np.sqrt(pooled * (1 - pooled) * 2 / n)

    critical = float(st.norm.ppf(1 - alpha / 2))
    null = abs_z(baseline)
    rows = []
    for looks in LOOKS:
        at = np.unique(np.round(np.linspace(days / looks, days, looks)).astype(int)) - 1
        rows.append({"looks": looks, "false_positive_rate": float((null[:, at] > critical).any(axis=1).mean())})
    boundary = float(np.quantile(null.max(axis=1), 1 - alpha))
    fresh = abs_z(baseline)
    real = abs_z(baseline + lift)
    stopped = real.max(axis=1) > boundary
    first_day = np.argmax(real > boundary, axis=1) + 1
    return pd.DataFrame(rows), {
        "simulations": sims, "days": days, "per_arm_per_day": per_arm_per_day, "baseline": baseline, "lift": lift,
        "critical": critical, "boundary": boundary, "fresh_false_positive_rate": float((fresh.max(axis=1) > boundary).mean()),
        "power_fixed": float((real[:, -1] > critical).mean()), "power_boundary": float(stopped.mean()),
        "median_stop_day": float(np.median(first_day[stopped])) if stopped.any() else None}
