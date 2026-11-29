"""The second layer: what a stronger experimentation team would add to the first analysis.

1. Sequential testing done properly. O'Brien-Fleming boundaries (Lan-DeMets alpha spending) for weekly looks and an always-valid
   p-value (the mixture sequential probability ratio test, mSPRT) for daily ones, compared by simulation with a single look, naive
   daily peeking and a constant boundary; and experiment 1 replayed as its results arrived, to see when each rule would stop.
2. A Bayesian reading of experiment 1: the chance that the check really helps, the chance that fraud rose past the margin, and
   the expected value of shipping when a fraud flag costs as much as k first transactions.
3. Who to remind: an uplift model for experiment 2 (one model per arm, cross-fitted), and how much of the reminder's extra bill
   payments it keeps when the reminder goes to fewer users.
4. Beyond CUPED: regression adjustment with several pre-test covariates (Lin's estimator), and the delta method for a metric
   counted per transaction while users were randomised, checked against re-randomisation.
5. Did it last? Whether the extra users from experiment 1 leave faster, and whether the reminder changed anything after October.
6. Without randomisation: the Sindh agent launch, by difference-in-differences, an event study and placebo tests.

None of this reads the planted truth; recovery.py checks it afterwards.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as st
from scipy.signal import fftconvolve

from . import config, funnel, retention, stats
from .simulate import launch_sample

ALPHA = config.EXP1["alpha"]
CUT = pd.Timestamp(config.END) + pd.Timedelta(days=1)


# ---------------------------------------------------------------------------
# 1. Sequential testing
# ---------------------------------------------------------------------------
def spending_bounds(fractions, alpha: float = ALPHA, step: float = 0.002, width: float = 8.0) -> np.ndarray:
    """Two-sided O'Brien-Fleming-type boundaries, on the z scale, for looks at the given shares of the final information (the last
    is 1). Lan-DeMets spending with alpha/2 on each side: by information t the test has spent
    alpha(t) = 4 - 4 Phi(z_(1 - alpha/4) / sqrt t) in all, which is alpha at t = 1. The chance of crossing at each look comes from
    the density of the running score B(t) on a grid, carried from look to look by convolution with the paths that already crossed
    taken out (the Armitage-McPherson-Rowe recursion)."""
    t = np.asarray(fractions, dtype=float)
    spent = 4 * (1 - st.norm.cdf(st.norm.ppf(1 - alpha / 4) / np.sqrt(t)))
    budget = np.diff(np.concatenate([[0.0], spent]))
    x = np.arange(-width, width + step / 2, step)
    right = x >= 0
    density = st.norm.pdf(x, scale=np.sqrt(t[0]))
    bounds = []
    for k in range(len(t)):
        if k:
            kernel = st.norm.pdf(x, scale=np.sqrt(t[k] - t[k - 1])) * step
            density = np.clip(fftconvolve(density, kernel, mode="same"), 0, None)
        tail = 2 * np.cumsum((density[right] * step)[::-1])[::-1]          # chance of |B| beyond each cell's lower edge, both sides
        b = float(np.interp(budget[k], tail[::-1], (x[right] - step / 2)[::-1]))
        bounds.append(b / np.sqrt(t[k]))
        density = np.where(np.abs(x) < b, density, 0.0)
    return np.array(bounds)


def msprt_log(diff, variance, tau2: float) -> np.ndarray:
    """Log of the mSPRT statistic for a difference with a normal mixing distribution N(0, tau2) over the true effect. It never
    rejects more often than alpha under no effect, however often it is checked, if it rejects when the statistic passes 1/alpha;
    1 / (its running maximum) is the always-valid p-value."""
    return 0.5 * np.log(variance / (variance + tau2)) + diff ** 2 * tau2 / (2 * variance * (variance + tau2))


def _z_paths(rng, sims: int, days: int, per_day: int, p0: float, p1: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cumulative daily results of `sims` two-arm tests: the difference, its pooled variance and z."""
    n = per_day * np.arange(1, days + 1)
    x1 = rng.binomial(per_day, p1, (sims, days)).cumsum(axis=1)
    x0 = rng.binomial(per_day, p0, (sims, days)).cumsum(axis=1)
    pooled = (x1 + x0) / (2 * n)
    variance = pooled * (1 - pooled) * 2 / n
    diff = (x1 - x0) / n
    return diff, variance, diff / np.sqrt(variance)


def compare_designs(baseline: float, per_day: int, days: int, lift: float, sims: int = config.SEQUENTIAL["simulations"],
                    seed: int = config.SEQUENTIAL["seed"], every: int = config.SEQUENTIAL["look_every_days"]) -> tuple[pd.DataFrame, dict]:
    """Five ways to run a test the size of experiment 1, on simulated tests with no real difference and with a real lift: how often
    each declares a winner, and when it stops."""
    rng = np.random.default_rng(seed)
    critical = float(st.norm.ppf(1 - ALPHA / 2))
    looks = np.unique(np.concatenate([np.arange(every, days + 1, every), [days]])) - 1
    bounds = spending_bounds((looks + 1) / days)
    _, _, z_cal = _z_paths(rng, sims, days, per_day, baseline, baseline)
    constant = float(np.quantile(np.abs(z_cal).max(axis=1), 1 - ALPHA))            # set on one batch, judged on fresh ones
    tau2 = lift ** 2

    def stops(diff, variance, z) -> dict:
        never = np.full(len(z), np.inf)
        first = lambda hit: np.where(hit.any(axis=1), np.argmax(hit, axis=1) + 1, never)   # noqa: E731
        weekly = np.abs(z[:, looks]) > bounds
        return {"One look at the end": np.where(np.abs(z[:, -1]) > critical, days, never),
                "Check every day, stop at p < 0.05": first(np.abs(z) > critical),
                f"Check every day, constant |z| > {constant:.2f}": first(np.abs(z) > constant),
                "Check weekly, O'Brien-Fleming": np.where(weekly.any(axis=1), looks[np.argmax(weekly, axis=1)] + 1, never),
                "Check every day, always-valid p (mSPRT)": first(msprt_log(diff, variance, tau2) >= np.log(1 / ALPHA))}

    null = stops(*_z_paths(rng, sims, days, per_day, baseline, baseline))
    real = stops(*_z_paths(rng, sims, days, per_day, baseline, baseline + lift))
    rows = []
    for rule in null:
        found = np.isfinite(real[rule])
        rows.append({"rule": rule, "false_alarms": float(np.isfinite(null[rule]).mean()), "power": float(found.mean()),
                     "median_stop_day": float(np.median(real[rule][found])) if found.any() else np.nan,
                     "average_days_run": float(np.minimum(real[rule], days).mean())})
    table = pd.DataFrame(rows)
    keys = ["fixed", "naive", "constant", "obf", "msprt"]
    return table, {"constant": constant, "bounds": bounds.tolist(), "look_days": (looks + 1).tolist(), "tau": lift,
                   "simulations": sims, **{f"{key}_{column}": float(table.iloc[i][column]) for i, key in enumerate(keys)
                                           for column in ("false_alarms", "power", "median_stop_day")}}


def replay(users: pd.DataFrame, tau: float, every: int = config.SEQUENTIAL["look_every_days"]) -> tuple[pd.DataFrame, dict]:
    """Experiment 1 as its results arrived: each install's 30-day outcome is known 30 days after it installed, so the first results
    came on 1 October and the last on 30 November. For each day: the result so far, the naive p-value, the always-valid p-value,
    and at each weekly look the O'Brien-Fleming boundary for the information gathered by then."""
    e = users[users["exp1_arm"] != ""]
    treated = (e["exp1_arm"] == "treatment").to_numpy()
    hit = funnel.reached(e)["activated"].to_numpy()
    known = (e["installed_at"] + funnel.WINDOW).dt.normalize().to_numpy()        # the day the outcome is known
    days = pd.date_range(known.min(), known.max(), freq="D")
    total = len(e)
    rows, running_max = [], -np.inf
    for day in days:
        seen = known <= day.to_datetime64()
        n1, n0 = int((seen & treated).sum()), int((seen & ~treated).sum())
        x1, x0 = int(hit[seen & treated].sum()), int(hit[seen & ~treated].sum())
        p1, p0 = x1 / n1, x0 / n0
        pooled = (x1 + x0) / (n1 + n0)
        variance = pooled * (1 - pooled) * (1 / n1 + 1 / n0)
        z = (p1 - p0) / np.sqrt(variance)
        running_max = max(running_max, float(msprt_log(p1 - p0, variance, tau ** 2)))
        rows.append({"date": day.strftime("%Y-%m-%d"), "known": n1 + n0, "information": (n1 + n0) / total, "diff": p1 - p0, "z": z,
                     "p_naive": float(2 * st.norm.sf(abs(z))), "p_always_valid": float(min(1.0, np.exp(-running_max)))})
    out = pd.DataFrame(rows)
    look = np.unique(np.concatenate([np.arange(0, len(out), every), [len(out) - 1]]))
    out["look"] = False
    out.loc[look, "look"] = True
    out["obf_bound"] = np.nan
    out.loc[look, "obf_bound"] = spending_bounds(out.loc[look, "information"].to_numpy())

    def first(mask) -> str | None:
        return out.loc[mask, "date"].iloc[0] if mask.any() else None

    obf = out["look"] & (out["z"].abs() > out["obf_bound"])
    summary = {"first_day": out["date"].iloc[0], "last_day": out["date"].iloc[-1], "days": len(out),
               "naive_first": first(out["p_naive"] < ALPHA), "always_valid_first": first(out["p_always_valid"] < ALPHA),
               "obf_first": first(obf), "final_z": float(out["z"].iloc[-1]), "final_p": float(out["p_naive"].iloc[-1]),
               "obf_looks": int(out["look"].sum())}
    for key in ("naive_first", "always_valid_first", "obf_first"):
        summary[key.replace("first", "days_early")] = ((pd.Timestamp(summary["last_day"]) - pd.Timestamp(summary[key])).days
                                                        if summary[key] else None)
    return out, summary


# ---------------------------------------------------------------------------
# 2. A Bayesian reading of experiment 1
# ---------------------------------------------------------------------------
def bayesian(users: pd.DataFrame, draws: int = config.BAYES["draws"], seed: int = config.BAYES["seed"],
             costs=config.BAYES["fraud_costs"]) -> tuple[dict, pd.DataFrame]:
    """Uniform priors and binomial outcomes give Beta posteriors for each arm's rate. From draws of those: the chance that the check
    raises first transactions, the chance that fraud flags rose by more than the margin, and the net value of shipping per 10,000
    installs (first transactions gained minus k times the fraud flags added) for each cost k."""
    rng = np.random.default_rng(seed)
    e = users[users["exp1_arm"] != ""]
    treated = (e["exp1_arm"] == "treatment").to_numpy()
    hit = funnel.reached(e)["activated"].to_numpy()
    verified = e["verified_at"].notna().to_numpy()
    flag = e["fraud_flag"].to_numpy() == 1

    def posterior(success, among):
        x, n = int((success & among).sum()), int(among.sum())
        return rng.beta(1 + x, 1 + n - x, draws)

    lift = posterior(hit, treated) - posterior(hit, ~treated)
    rise = posterior(flag, treated & verified) - posterior(flag, ~treated & verified)            # per verified account
    per_install = posterior(flag, treated) - posterior(flag, ~treated)                           # per install, for the value
    margin = config.EXP1["fraud_margin"]
    summary = {"p_better": float((lift > 0).mean()), "lift_mean": float(lift.mean()), "lift_low": float(np.quantile(lift, 0.025)),
               "lift_high": float(np.quantile(lift, 0.975)), "p_rise_positive": float((rise > 0).mean()),
               "p_rise_over_margin": float((rise > margin).mean()), "rise_mean": float(rise.mean()),
               "rise_low": float(np.quantile(rise, 0.025)), "rise_high": float(np.quantile(rise, 0.975)), "draws": draws,
               "per_install_rise_mean": float(per_install.mean()),
               # the cost of a fraud flag, in first transactions, at which shipping breaks even in expectation
               "breakeven_cost": float(lift.mean() / per_install.mean()) if per_install.mean() > 0 else None}
    rows = []
    for k in costs:
        net = 10_000 * (lift - k * per_install)
        rows.append({"fraud_cost": k, "expected_net": float(net.mean()), "p_positive": float((net > 0).mean()),
                     "loss_if_ship": float(np.maximum(-net, 0).mean()), "loss_if_not": float(np.maximum(net, 0).mean()),
                     "decision": "ship" if net.mean() > 0 else "do not ship"})
    return summary, pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 3. Who to remind: uplift modelling
# ---------------------------------------------------------------------------
def exp2_frame(users: pd.DataFrame, months: pd.DataFrame) -> pd.DataFrame:
    """Experiment 2's users with what was known before 1 October (to predict with or adjust for) and what happened after."""
    e = users.loc[users["exp2_arm"] != "", ["user_id", "exp2_arm", "female", "channel", "first_type", "activated_at"]]
    ids = e["user_id"].to_numpy()

    def month(m: int, column: str) -> np.ndarray:
        return months[months["month"] == m].set_index("user_id")[column].reindex(ids, fill_value=0).to_numpy()

    pre, during = config.EXP2["pre_month"], config.EXP2["month"]
    first = e["activated_at"].dt.month.to_numpy()
    active = months[months["month"] <= pre].groupby("user_id").size().reindex(ids, fill_value=0).to_numpy()
    later = months[months["month"] > during].groupby("user_id")["transactions"].sum().reindex(ids, fill_value=0).to_numpy()
    return pd.DataFrame({"user_id": ids, "treated": (e["exp2_arm"] == "treatment").to_numpy(), "female": e["female"].to_numpy(),
                         "channel": e["channel"].to_numpy(), "first_type": e["first_type"].to_numpy(),
                         "sep_bills": month(pre, "bill"), "sep_transactions": month(pre, "transactions"),
                         "aug_bills": month(pre - 1, "bill"), "aug_transactions": month(pre - 1, "transactions"),
                         "months_since_first": pre - first, "active_share": active / (pre - first + 1),
                         "oct_bills": month(during, "bill"), "oct_transactions": month(during, "transactions"),
                         "later_transactions": later, "later_active": later > 0})


PRE_NUMERIC = ["sep_bills", "sep_transactions", "aug_bills", "aug_transactions", "months_since_first", "active_share"]


def _uplift_design(f: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame({"Intercept": 1.0}, index=f.index)
    for column in ("sep_bills", "sep_transactions", "aug_bills", "aug_transactions"):
        x[f"log {column}"] = np.log1p(f[column])
    x["months since first"] = f["months_since_first"].astype(float)
    x["share of months active"] = f["active_share"]
    for kind in list(config.FIRST_TYPE)[1:]:
        x[kind] = (f["first_type"] == kind).astype(float)
    for channel in list(config.CHANNELS)[1:]:
        x[channel] = (f["channel"] == channel).astype(float)
    x["Women"] = f["female"].astype(float)
    return x


LEARNERS = {"two_models": "Two models, one per arm", "proportional": "One model, effect proportional to usual use"}


def _kept(order: np.ndarray, y: np.ndarray, treated: np.ndarray, share: float, total: float) -> float:
    """Of the reminder's estimated extra bill payments, the share kept if only the top `share` of users (in `order`) get it: the
    difference in means between the arms within that group, times its size, over the same for everyone."""
    top = order[: int(round(share * len(order)))]
    t, c = top[treated[top]], top[~treated[top]]
    return float((y[t].mean() - y[c].mean()) * len(top) / total) if len(t) and len(c) else np.nan


def uplift(users: pd.DataFrame, months: pd.DataFrame, folds: int = config.UPLIFT["folds"], seed: int = config.UPLIFT["seed"],
           target: float = config.UPLIFT["target_share"]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Predict each user's uplift from what was known before the split, two ways: one Poisson model of October bill payments per arm
    (a 'T-learner', flexible but noisy, since the uplift is a small difference between two predictions), and one Poisson model for
    both arms in which the reminder multiplies a user's usual bill payments (so the users expected to pay most gain most). Each user
    is predicted by models fitted on the other fold, so nobody grades their own prediction. The learner that keeps more of the
    observed extra bill payments at the target share, on held-out users, is the one used; the truth is never consulted."""
    f = exp2_frame(users, months)
    x = _uplift_design(f).to_numpy()
    y, treated = f["oct_bills"].to_numpy().astype(float), f["treated"].to_numpy()
    fold = np.random.default_rng(seed).permutation(len(f)) % folds
    predicted = {name: np.empty(len(f)) for name in LEARNERS}
    poisson = sm.families.Poisson()
    for k in range(folds):
        train, test = fold != k, fold == k
        arms = [sm.GLM(y[train & arm], x[train & arm], family=poisson).fit() for arm in (treated, ~treated)]
        predicted["two_models"][test] = arms[0].predict(x[test]) - arms[1].predict(x[test])
        both = sm.GLM(y[train], np.column_stack([x[train], treated[train]]), family=poisson).fit()
        gamma = both.params[-1]
        predicted["proportional"][test] = np.exp(x[test] @ both.params[:-1]) * np.expm1(gamma)
    total = (y[treated].mean() - y[~treated].mean()) * len(f)
    shares = np.round(np.arange(0.05, 1.0001, 0.05), 2)
    orders = {name: np.argsort(-p, kind="stable") for name, p in predicted.items()}
    curve = pd.DataFrame({"share": shares, **{f"{name}_kept": [_kept(orders[name], y, treated, s, total) for s in shares]
                                               for name in LEARNERS}})
    observed_at = {name: float(np.interp(target, curve["share"], curve[f"{name}_kept"])) for name in LEARNERS}
    chosen = max(observed_at, key=observed_at.get)
    out = pd.DataFrame({"user_id": f["user_id"], "treated": treated, "oct_bills": y, "fold": fold,
                        **{f"predicted_{name}": p for name, p in predicted.items()}})
    out["predicted_uplift"] = predicted[chosen]
    tenth = np.empty(len(f), dtype=int)
    tenth[orders[chosen]] = np.arange(len(f)) * 10 // len(f) + 1          # 1 = the tenth predicted to gain most
    out["tenth"] = tenth
    rows = []
    for d in range(1, 11):
        part = out[out["tenth"] == d]
        res = stats.welch(part.loc[part["treated"], "oct_bills"], part.loc[~part["treated"], "oct_bills"])
        rows.append({"tenth": d, "users": len(part), "predicted": part["predicted_uplift"].mean(), "observed": res["diff"],
                     "ci_low": res["ci_low"], "ci_high": res["ci_high"]})
    tenths = pd.DataFrame(rows)
    summary = {"folds": folds, "users": len(f), "target_share": target, "chosen": chosen, "chosen_name": LEARNERS[chosen],
               **{f"observed_kept_{name}": value for name, value in observed_at.items()},
               "top_tenth_effect": float(tenths["observed"].iloc[0]), "bottom_tenth_effect": float(tenths["observed"].iloc[-1]),
               "reminder_effect": float(y[treated].mean() - y[~treated].mean())}
    return out, tenths, curve, summary


# ---------------------------------------------------------------------------
# 4. Beyond CUPED, and the delta method
# ---------------------------------------------------------------------------
def lin_estimate(y, treated, covariates) -> dict:
    """Lin's regression adjustment: y on the arm, the centred covariates and their interactions with the arm, with robust (HC2)
    errors. The arm's coefficient estimates the average effect; it cannot do worse than the difference in means in large samples."""
    xc = covariates - covariates.mean(axis=0)
    t = np.asarray(treated, dtype=float)[:, None]
    design = np.column_stack([np.ones(len(t)), t, xc, t * xc])
    fit = sm.OLS(np.asarray(y, dtype=float), design).fit(cov_type="HC2")
    ci = fit.conf_int(alpha=1 - config.CONFIDENCE)[1]
    return {"diff": float(fit.params[1]), "se": float(fit.bse[1]), "ci_low": float(ci[0]), "ci_high": float(ci[1]),
            "p_value": float(fit.pvalues[1])}


def adjustment(f: pd.DataFrame) -> pd.DataFrame:
    """The reminder's effect on October bill payments three ways: no adjustment, CUPED on September's bill payments, and Lin's
    regression on everything known before the split."""
    y, treated = f["oct_bills"].to_numpy(), f["treated"].to_numpy()
    raw = stats.welch(y[treated], y[~treated])
    cup = stats.cuped(y, f["sep_bills"].to_numpy(), treated)
    lin = lin_estimate(y, treated, f[PRE_NUMERIC].to_numpy(dtype=float))
    rows = [{"estimator": "Difference in means", "covariates": "none", **{k: raw[k] for k in ("diff", "se", "ci_low", "ci_high", "p_value")}},
            {"estimator": "CUPED", "covariates": "September bill payments", **{k: cup[k] for k in ("diff", "se", "ci_low", "ci_high", "p_value")}},
            {"estimator": "Regression adjustment (Lin)", "covariates": "bill payments and transactions in August and September, "
             "months since the first transaction, share of months active", **lin}]
    out = pd.DataFrame(rows)
    out["variance_reduction"] = 1 - out["se"] ** 2 / raw["se"] ** 2
    out["equivalent_users"] = 1 / (1 - out["variance_reduction"])
    return out


def delta_ratio(numerator, denominator) -> tuple[float, float]:
    """A ratio of means across users and its delta-method standard error (users, not transactions, are the independent units)."""
    y, x = np.asarray(numerator, dtype=float), np.asarray(denominator, dtype=float)
    r = y.mean() / x.mean()
    variance = (y.var(ddof=1) - 2 * r * np.cov(y, x, ddof=1)[0, 1] + r * r * x.var(ddof=1)) / (len(y) * x.mean() ** 2)
    return float(r), float(np.sqrt(variance))


def per_transaction(f: pd.DataFrame, shuffles: int = 2000, seed: int = 12) -> tuple[pd.DataFrame, dict]:
    """The share of October transactions that were bill payments, treatment against control. Counting transactions as if each were
    independent (a two-proportion test) ignores that one user makes many; the delta method treats users as the units, as the
    randomisation did. Re-randomising the arms many times gives the spread the right standard error should match."""
    bills, txns, treated = f["oct_bills"].to_numpy(), f["oct_transactions"].to_numpy(), f["treated"].to_numpy()
    r1, se1 = delta_ratio(bills[treated], txns[treated])
    r0, se0 = delta_ratio(bills[~treated], txns[~treated])
    naive = stats.two_proportions(int(bills[treated].sum()), int(txns[treated].sum()), int(bills[~treated].sum()), int(txns[~treated].sum()))
    rng = np.random.default_rng(seed)
    spread = []
    for start in range(0, shuffles, 250):                         # in batches, to keep memory small
        arms = np.argsort(rng.random((min(250, shuffles - start), len(f))), axis=1) < treated.sum()
        b1, x1 = arms @ bills, arms @ txns
        spread.append(b1 / x1 - (bills.sum() - b1) / (txns.sum() - x1))
    shuffle_sd = float(np.std(np.concatenate(spread), ddof=1))
    z = stats.z_value()
    delta_se = float(np.hypot(se1, se0))
    rows = [{"method": "Each transaction counted as independent", "diff": naive["diff"], "se": naive["se"],
             "ci_low": naive["ci_low"], "ci_high": naive["ci_high"]},
            {"method": "Delta method (users as the units)", "diff": r1 - r0, "se": delta_se, "ci_low": r1 - r0 - z * delta_se,
             "ci_high": r1 - r0 + z * delta_se},
            {"method": "Re-randomisation (2,000 shuffles of the arms)", "diff": r1 - r0, "se": shuffle_sd,
             "ci_low": r1 - r0 - z * shuffle_sd, "ci_high": r1 - r0 + z * shuffle_sd}]
    return pd.DataFrame(rows), {"control_share": r0, "treatment_share": r1, "naive_se": naive["se"], "delta_se": delta_se,
                                "shuffle_se": shuffle_sd, "naive_too_small": delta_se / naive["se"]}


# ---------------------------------------------------------------------------
# 5. Did it last?
# ---------------------------------------------------------------------------
def follow_ups(users: pd.DataFrame, months: pd.DataFrame, f: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Experiment 1: do the users the simpler check brought in leave faster (churn risk ratio, treatment against control, among
    users who made a first transaction), and how many more users were active in December? Experiment 2: did the reminder change
    November and December, and per extra bill payment it caused (an instrumental-variable ratio)?"""
    rows = []
    spell = retention.spells(users, months)
    arm = users.set_index("user_id")["exp1_arm"]
    spell = spell[spell["user_id"].map(arm) != ""].reset_index(drop=True)
    pm = retention.person_months(spell)
    x = pd.DataFrame({"Intercept": 1.0, "Treatment": (pm["user_id"].map(arm) == "treatment").astype(float)}, index=pm.index)
    for kind in list(config.FIRST_TYPE)[1:]:
        x[kind] = (pm["first_type"] == kind).astype(float)
    for channel in list(config.CHANNELS)[1:]:
        x[channel] = (pm["channel"] == channel).astype(float)
    x["Women"] = pm["female"].astype(float)
    x["Month 2"] = (pm["month_since"] >= 2).astype(float)
    fit = sm.GLM(pm["event"], x, family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": pm["user_id"].to_numpy()})
    ci = fit.conf_int(alpha=1 - config.CONFIDENCE).loc["Treatment"]
    rows.append({"question": "Experiment 1: do the extra users leave faster? (monthly churn, treatment against control)",
                 "measure": "risk ratio", "estimate": float(np.exp(fit.params["Treatment"])), "ci_low": float(np.exp(ci[0])),
                 "ci_high": float(np.exp(ci[1])), "se": float(fit.bse["Treatment"]), "p_value": float(fit.pvalues["Treatment"]),
                 "users": len(spell)})
    e = users[users["exp1_arm"] != ""]
    december = e["user_id"].isin(months.loc[months["month"] == 12, "user_id"]).to_numpy()
    t1 = (e["exp1_arm"] == "treatment").to_numpy()
    res = stats.two_proportions(int(december[t1].sum()), int(t1.sum()), int(december[~t1].sum()), int((~t1).sum()))
    rows.append({"question": "Experiment 1: share of installs transacting in December", "measure": "difference in shares",
                 "estimate": res["diff"], "ci_low": res["ci_low"], "ci_high": res["ci_high"], "se": res["se"],
                 "p_value": res["p_value"], "users": len(e)})
    treated = f["treated"].to_numpy()
    later, bills = f["later_transactions"].to_numpy(dtype=float), f["oct_bills"].to_numpy(dtype=float)
    itt = stats.welch(later[treated], later[~treated])
    rows.append({"question": "Experiment 2: transactions in November and December per user", "measure": "difference in means",
                 "estimate": itt["diff"], "ci_low": itt["ci_low"], "ci_high": itt["ci_high"], "se": itt["se"],
                 "p_value": itt["p_value"], "users": len(f)})
    a, b = itt["diff"], bills[treated].mean() - bills[~treated].mean()
    var_a, var_b = itt["se"] ** 2, bills[treated].var(ddof=1) / treated.sum() + bills[~treated].var(ddof=1) / (~treated).sum()
    cov_ab = (np.cov(later[treated], bills[treated])[0, 1] / treated.sum() + np.cov(later[~treated], bills[~treated])[0, 1] / (~treated).sum())
    ratio = a / b
    se = float(np.sqrt(var_a / b ** 2 - 2 * a * cov_ab / b ** 3 + a ** 2 * var_b / b ** 4))
    z = stats.z_value()
    rows.append({"question": "Experiment 2: later transactions per extra October bill payment (instrumental variable)",
                 "measure": "ratio", "estimate": ratio, "ci_low": ratio - z * se, "ci_high": ratio + z * se, "se": se,
                 "p_value": float(2 * st.norm.sf(abs(ratio / se))), "users": len(f)})
    table = pd.DataFrame(rows)
    keys = ["churn_ratio", "december", "later", "per_bill"]
    return table, {"first_stage_f": float(b ** 2 / var_b), "extra_october_bills": float(b),
                   **{f"{key}{suffix}": float(table.iloc[i][column]) for i, key in enumerate(keys)
                      for suffix, column in (("", "estimate"), ("_low", "ci_low"), ("_high", "ci_high"), ("_p", "p_value"))}}


# ---------------------------------------------------------------------------
# 6. Without randomisation: the Sindh launch
# ---------------------------------------------------------------------------
def _launch_frame(users: pd.DataFrame) -> pd.DataFrame:
    v = launch_sample(users)
    return pd.DataFrame({"cashed_in": v["funded_at"].notna().to_numpy(dtype=float), "month": v["verified_at"].dt.month.to_numpy(),
                         "province": v["province"].map(config.PROVINCE_SHORT).to_numpy(), "female": v["female"].to_numpy(dtype=float),
                         "channel": v["channel"].to_numpy()})


def _did_fit(frame: pd.DataFrame, treated_province: str, start_month: int, event: bool = False):
    """A linear probability model of cash-in with province and month fixed effects, women and channel, and either one term for the
    treated province after the start (difference-in-differences) or one per month against the reference month (event study)."""
    x = pd.DataFrame({"Intercept": 1.0, "Women": frame["female"]}, index=frame.index)
    for channel in list(config.CHANNELS)[1:]:
        x[channel] = (frame["channel"] == channel).astype(float)
    provinces = sorted(frame["province"].unique())
    for p in provinces[1:]:
        x[f"province {p}"] = (frame["province"] == p).astype(float)
    month_list = sorted(frame["month"].unique())
    for m in month_list[1:]:
        x[f"month {m}"] = (frame["month"] == m).astype(float)
    group = (frame["province"] == treated_province).astype(float)
    if event:
        terms = [m for m in month_list if m != config.LAUNCH["reference_month"]]
        for m in terms:
            x[f"{treated_province} x month {m}"] = group * (frame["month"] == m)
    else:
        x["treated after"] = group * (frame["month"] >= start_month)
    return sm.OLS(frame["cashed_in"], x).fit(cov_type="HC1")


def did_estimate(users: pd.DataFrame) -> dict:
    """The difference-in-differences estimate alone (for the repeated simulated years)."""
    sindh = config.PROVINCE_SHORT[config.LAUNCH["province"]]
    fit = _did_fit(_launch_frame(users), sindh, pd.Timestamp(config.LAUNCH["start"]).month)
    ci = fit.conf_int(alpha=1 - config.CONFIDENCE).loc["treated after"]
    return {"diff": float(fit.params["treated after"]), "se": float(fit.bse["treated after"]), "ci_low": float(ci[0]),
            "ci_high": float(ci[1]), "p_value": float(fit.pvalues["treated after"])}


def launch(users: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """The Sindh agent launch (1 July), which was not randomised. A 2x2 table of cash-in rates, the difference-in-differences
    regression, an event study by month of verification (June the reference) with a joint test of the months before, and placebo
    launches: each other province in turn (Sindh left out), and a fake launch in April using only the months before July."""
    frame = _launch_frame(users)
    sindh = config.PROVINCE_SHORT[config.LAUNCH["province"]]
    start = pd.Timestamp(config.LAUNCH["start"]).month
    z = stats.z_value()
    cells = []
    for group, in_group in (("Sindh", frame["province"] == sindh), ("Other provinces", frame["province"] != sindh)):
        for period, in_period in (("Before (Jan-Jun)", frame["month"] < start), ("After (Jul-Nov)", frame["month"] >= start)):
            part = frame.loc[in_group & in_period, "cashed_in"]
            cells.append({"group": group, "period": period, "accounts": len(part), "cash_in_rate": part.mean()})
    cells = pd.DataFrame(cells)
    rate = cells.set_index(["group", "period"])["cash_in_rate"]
    raw = (rate[("Sindh", "After (Jul-Nov)")] - rate[("Sindh", "Before (Jan-Jun)")]) - (
        rate[("Other provinces", "After (Jul-Nov)")] - rate[("Other provinces", "Before (Jan-Jun)")])

    fit = _did_fit(frame, sindh, start)
    estimates = [{"test": "Sindh after the launch", "kind": "estimate", "estimate": float(fit.params["treated after"]),
                  "se": float(fit.bse["treated after"]), "accounts": len(frame)}]
    others = frame[frame["province"] != sindh]
    for province in [config.PROVINCE_SHORT[p] for p in config.PROVINCES if config.PROVINCE_SHORT[p] != sindh]:
        f = _did_fit(others, province, start)
        estimates.append({"test": f"Placebo: {province} from July", "kind": "placebo province", "estimate": float(f.params["treated after"]),
                          "se": float(f.bse["treated after"]), "accounts": int((others["province"] == province).sum())})
    before = frame[frame["month"] < start]
    f = _did_fit(before, sindh, config.LAUNCH["placebo_month"])
    estimates.append({"test": f"Placebo: Sindh from {pd.Timestamp(2025, config.LAUNCH['placebo_month'], 1):%B} (months before July only)",
                      "kind": "placebo time", "estimate": float(f.params["treated after"]), "se": float(f.bse["treated after"]),
                      "accounts": len(before)})
    estimates = pd.DataFrame(estimates)
    estimates["ci_low"] = estimates["estimate"] - z * estimates["se"]
    estimates["ci_high"] = estimates["estimate"] + z * estimates["se"]
    estimates["p_value"] = 2 * st.norm.sf((estimates["estimate"] / estimates["se"]).abs())

    ev = _did_fit(frame, sindh, start, event=True)
    rows = [{"month": config.LAUNCH["reference_month"], "estimate": 0.0, "ci_low": 0.0, "ci_high": 0.0, "reference": True}]
    for name in ev.params.index:
        if name.startswith(f"{sindh} x month "):
            m = int(name.rsplit(" ", 1)[1])
            ci = ev.conf_int(alpha=1 - config.CONFIDENCE).loc[name]
            rows.append({"month": m, "estimate": float(ev.params[name]), "ci_low": float(ci[0]), "ci_high": float(ci[1]), "reference": False})
    event = pd.DataFrame(rows).sort_values("month").reset_index(drop=True)
    pre_terms = [f"{sindh} x month {m}" for m in sorted(frame["month"].unique()) if m < start and m != config.LAUNCH["reference_month"]]
    restriction = np.zeros((len(pre_terms), len(ev.params)))
    for i, term in enumerate(pre_terms):
        restriction[i, list(ev.params.index).index(term)] = 1
    pre = ev.wald_test(restriction, scalar=True)
    main = estimates.iloc[0]
    placebo = estimates[estimates["kind"] == "placebo province"]
    summary = {"raw_did": float(raw), "did": float(main["estimate"]), "did_low": float(main["ci_low"]), "did_high": float(main["ci_high"]),
               "did_p": float(main["p_value"]), "pretrend_chi2": float(pre.statistic), "pretrend_p": float(pre.pvalue),
               "pretrend_terms": len(pre_terms), "placebo_largest": float(placebo["estimate"].abs().max()),
               "placebo_significant": int((placebo["p_value"] < ALPHA).sum()), "placebos": len(placebo),
               "rank_among_placebos": int(((placebo["estimate"] / placebo["se"]).abs() >= abs(main["estimate"] / main["se"])).sum()) + 1,
               "time_placebo": float(estimates.loc[estimates["kind"] == "placebo time", "estimate"].iloc[0]),
               "time_placebo_p": float(estimates.loc[estimates["kind"] == "placebo time", "p_value"].iloc[0]),
               "accounts": len(frame), "sindh_before": float(rate[("Sindh", "Before (Jan-Jun)")]),
               "sindh_after": float(rate[("Sindh", "After (Jul-Nov)")]), "other_before": float(rate[("Other provinces", "Before (Jan-Jun)")]),
               "other_after": float(rate[("Other provinces", "After (Jul-Nov)")])}
    return cells, estimates, event, summary


# ---------------------------------------------------------------------------
# Everything
# ---------------------------------------------------------------------------
def tables(users: pd.DataFrame, months: pd.DataFrame, design1: dict) -> tuple[dict, dict, pd.DataFrame]:
    """Every table of the second layer, its summary, and the uplift predictions (kept for the checks, not written out)."""
    t, s = {}, {}
    per_day = int(round(design1["per_arm"] / design1["days"]))
    t["seq_designs"], s["sequential_design"] = compare_designs(design1["baseline"], per_day, design1["days"], design1["mde"])
    t["seq_replay"], s["replay"] = replay(users, design1["mde"])
    s["bayes"], t["bayes_value"] = bayesian(users)
    predictions, t["uplift_tenths"], t["uplift_curve"], s["uplift"] = uplift(users, months)
    f = exp2_frame(users, months)
    t["adjustment"] = adjustment(f)
    a = t["adjustment"].set_index("estimator")
    s["adjustment"] = {"cuped_variance_reduction": float(a.loc["CUPED", "variance_reduction"]),
                       "lin_variance_reduction": float(a.loc["Regression adjustment (Lin)", "variance_reduction"]),
                       "lin_equivalent_users": float(a.loc["Regression adjustment (Lin)", "equivalent_users"]),
                       "lin_diff": float(a.loc["Regression adjustment (Lin)", "diff"]),
                       "lin_low": float(a.loc["Regression adjustment (Lin)", "ci_low"]),
                       "lin_high": float(a.loc["Regression adjustment (Lin)", "ci_high"])}
    t["per_transaction"], s["per_transaction"] = per_transaction(f)
    t["follow_ups"], s["follow_ups"] = follow_ups(users, months, f)
    t["launch_cells"], t["launch_estimates"], t["launch_event"], s["launch"] = launch(users)
    return t, s, predictions
