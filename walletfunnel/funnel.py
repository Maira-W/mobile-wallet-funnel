"""The sign-up funnel: how many installs reach each step within 30 days, where people drop out, how long each step takes, which
groups convert better, where women fall behind men, and what goes with taking each step.

The descriptive tables use installs with a full 30-day window before the data cut (installed by 1 December) and leave out the
treatment arm of experiment 1, which saw a different CNIC check, so that they describe the app as it normally ran.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from . import config, stats

WINDOW = pd.Timedelta(days=config.WINDOW_DAYS)
CUT = pd.Timestamp(config.END) + pd.Timedelta(days=1)          # midnight after the last observed day
STEP_NAME = dict(zip(config.STEP_KEYS, config.STEPS))
MONTH_LABELS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def gender_label(female) -> np.ndarray:
    return np.where(np.asarray(female) == 1, "Women", "Men")


def complete(users: pd.DataFrame) -> pd.DataFrame:
    """Installs with a full 30-day window before the data cut."""
    return users[users["installed_at"] + WINDOW <= CUT]


def as_usual(users: pd.DataFrame) -> pd.DataFrame:
    """Complete installs, without the treatment arm of experiment 1."""
    c = complete(users)
    return c[c["exp1_arm"] != "treatment"]


def reached(users: pd.DataFrame) -> pd.DataFrame:
    """Whether each install reached each step within 30 days of installing."""
    out = pd.DataFrame({"installed": np.ones(len(users), dtype=bool)}, index=users.index)
    for key in config.STEP_KEYS[1:]:
        out[key] = ((users[f"{key}_at"] - users["installed_at"]) <= WINDOW).to_numpy()
    return out


def overall(users: pd.DataFrame) -> pd.DataFrame:
    """Installs reaching each step within 30 days: the share of installs, the share of those at the step before, and how many
    were lost at each step."""
    r = reached(users)
    rows, before = [], len(r)
    for key in config.STEP_KEYS:
        x = int(r[key].sum())
        low, high = stats.wilson(x, len(r))
        step_low, step_high = stats.wilson(x, before)
        rows.append({"step": STEP_NAME[key], "key": key, "users": x, "share": x / len(r), "share_low": float(low),
                     "share_high": float(high), "step_conversion": x / before, "step_low": float(step_low),
                     "step_high": float(step_high), "lost": before - x})
        before = x
    return pd.DataFrame(rows)


def _labelled(users: pd.DataFrame) -> pd.DataFrame:
    return users.assign(gender=gender_label(users["female"]), province_short=users["province"].map(config.PROVINCE_SHORT))


DIMENSIONS = {"Channel": ("channel", list(config.CHANNELS)), "Gender": ("gender", ["Women", "Men"]),
              "Province": ("province_short", [config.PROVINCE_SHORT[p] for p in config.PROVINCES])}


def segments(users: pd.DataFrame) -> pd.DataFrame:
    """The funnel for each channel, gender and province: the share of installs at each step, with an interval for activation.
    Segments under MIN_SEGMENT installs are kept but marked small."""
    frame = _labelled(users)
    r = reached(frame)
    rows = []
    for dimension, (column, order) in DIMENSIONS.items():
        for position, value in enumerate(order):
            mask = (frame[column] == value).to_numpy()
            n = int(mask.sum())
            row = {"dimension": dimension, "segment": value, "position": position, "installs": n, "small": n < config.MIN_SEGMENT}
            for key in config.STEP_KEYS[1:]:
                row[key] = float(r.loc[mask, key].mean()) if n else np.nan
            low, high = stats.wilson(int(r.loc[mask, "activated"].sum()), n)
            rows.append({**row, "activated_low": float(low), "activated_high": float(high)})
    return pd.DataFrame(rows)


def monthly(users: pd.DataFrame) -> pd.DataFrame:
    """By month of install: installs, and the share verified and activated within 30 days. Only months whose every install had
    its full 30 days before the data cut are shown (so not December)."""
    r = reached(users)
    month = users["installed_at"].dt.month.to_numpy()
    full = [m for m in range(1, 13) if pd.Timestamp(year=2025, month=m, day=1) + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1) + WINDOW <= CUT]
    rows = []
    for m in sorted(set(month) & set(full)):
        mask = month == m
        n = int(mask.sum())
        x = int(r.loc[mask, "activated"].sum())
        low, high = stats.wilson(x, n)
        rows.append({"month": int(m), "label": MONTH_LABELS[m - 1], "installs": n, "verified": float(r.loc[mask, "verified"].mean()),
                     "activated": x / n, "activated_low": float(low), "activated_high": float(high)})
    return pd.DataFrame(rows)


def daily(users: pd.DataFrame) -> pd.DataFrame:
    """Installs each day of the year, with weekends and the week before each Eid marked."""
    days = pd.date_range(config.START, config.END, freq="D")
    counts = users["installed_at"].dt.normalize().value_counts().reindex(days, fill_value=0)
    eid = np.zeros(len(days), dtype=bool)
    for day in pd.to_datetime(list(config.EID_DAYS)):
        eid |= (days < day) & (days >= day - pd.Timedelta(days=7))
    return pd.DataFrame({"date": days.strftime("%Y-%m-%d"), "installs": counts.to_numpy(), "weekend": days.dayofweek >= 5,
                         "eid_week": eid})


def gender_gap(users: pd.DataFrame) -> pd.DataFrame:
    """Step by step, women's conversion relative to men's. The logs of the step ratios add up to the log of the ratio for the whole
    funnel, so each step's share of the gap is its log ratio over the total."""
    r = reached(users)
    women = users["female"].to_numpy() == 1
    z = stats.z_value()
    rows = []
    for before, key in zip(config.STEP_KEYS[:-1], config.STEP_KEYS[1:]):
        nw, xw = int(r.loc[women, before].sum()), int(r.loc[women, key].sum())
        nm, xm = int(r.loc[~women, before].sum()), int(r.loc[~women, key].sum())
        pw, pm = xw / nw, xm / nm
        se = np.sqrt((1 - pw) / xw + (1 - pm) / xm)
        rows.append({"step": STEP_NAME[key], "key": key, "women_at_step_before": nw, "women_rate": pw, "men_at_step_before": nm,
                     "men_rate": pm, "ratio": pw / pm, "ratio_low": pw / pm * np.exp(-z * se), "ratio_high": pw / pm * np.exp(z * se)})
    out = pd.DataFrame(rows)
    total = float(np.log(out["ratio"]).sum())
    out["share_of_gap"] = np.log(out["ratio"]) / total if abs(total) > 1e-9 else np.nan
    pw, pm = float(r.loc[women, "activated"].mean()), float(r.loc[~women, "activated"].mean())
    whole = {"step": "Install to first transaction", "key": "all", "women_at_step_before": int(women.sum()), "women_rate": pw,
             "men_at_step_before": int((~women).sum()), "men_rate": pm, "ratio": pw / pm, "ratio_low": np.nan, "ratio_high": np.nan,
             "share_of_gap": 1.0}
    return pd.concat([out, pd.DataFrame([whole])], ignore_index=True)


def time_to_step(users: pd.DataFrame) -> pd.DataFrame:
    """For people who reached each step within 30 days, how long it took: from the install, and from the step before (hours)."""
    r = reached(users)
    rows = []
    for before, key in zip(config.STEP_KEYS[:-1], config.STEP_KEYS[1:]):
        mask = r[key].to_numpy()
        done = users.loc[mask]
        from_install = (done[f"{key}_at"] - done["installed_at"]).dt.total_seconds() / 3600
        from_before = (done[f"{key}_at"] - done[f"{before}_at"]).dt.total_seconds() / 3600
        rows.append({"step": STEP_NAME[key], "key": key, "users": int(mask.sum()),
                     "median_hours_from_install": float(from_install.median()), "p90_hours_from_install": float(from_install.quantile(0.9)),
                     "median_hours_from_step_before": float(from_before.median()),
                     "p90_hours_from_step_before": float(from_before.quantile(0.9)),
                     "same_day_share": float((from_install < 24).mean())})
    return pd.DataFrame(rows)


def days_to_activation(users: pd.DataFrame) -> pd.DataFrame:
    """For people who made a first transaction within 30 days, the whole day after install on which they made it."""
    r = reached(users)
    done = users.loc[r["activated"].to_numpy()]
    day = ((done["activated_at"] - done["installed_at"]).dt.total_seconds() // 86_400).astype(int)
    counts = day.value_counts().reindex(range(config.WINDOW_DAYS + 1), fill_value=0)
    return pd.DataFrame({"day": counts.index, "users": counts.to_numpy(), "cumulative_share": counts.cumsum().to_numpy() / len(done)})


def design(frame: pd.DataFrame) -> pd.DataFrame:
    """The covariates of the step models: women, each channel against Organic, each province against Punjab."""
    x = pd.DataFrame({"Intercept": 1.0, "Women": frame["female"].astype(float)}, index=frame.index)
    for channel in list(config.CHANNELS)[1:]:
        x[channel] = (frame["channel"] == channel).astype(float)
    for province in config.PROVINCES[1:]:
        x[config.PROVINCE_SHORT[province]] = (frame["province"] == province).astype(float)
    return x


def drivers(users: pd.DataFrame) -> pd.DataFrame:
    """A logistic model of each step among those who reached the step before, fitted on installs before experiment 1 began, all of
    which had time to finish every step before the data cut. The cash-in model leaves out accounts verified in Sindh after the agent
    launch, which changed that step there. The analysis is not told which covariates matter at which step, so each model has them
    all."""
    pre = users[users["installed_at"] < pd.Timestamp(config.EXP1["start"])]
    x = design(pre)
    launched = ((pre["province"] == config.LAUNCH["province"]) & (pre["verified_at"] >= pd.Timestamp(config.LAUNCH["start"]))).to_numpy()
    rows = []
    before = np.ones(len(pre), dtype=bool)
    for key in config.STEP_KEYS[1:]:
        took = pre[f"{key}_at"].notna().to_numpy()
        if key == "funded":
            before = before & ~launched
        fit = sm.Logit(took[before].astype(float), x[before]).fit(disp=0)
        ci = fit.conf_int(alpha=1 - config.CONFIDENCE)
        for term in x.columns:
            rows.append({"step": STEP_NAME[key], "key": key, "term": term, "n": int(before.sum()), "coef": float(fit.params[term]),
                         "se": float(fit.bse[term]), "ci_low": float(ci.loc[term, 0]), "ci_high": float(ci.loc[term, 1]),
                         "odds_ratio": float(np.exp(fit.params[term])), "p_value": float(fit.pvalues[term])})
        before = took
    return pd.DataFrame(rows)
