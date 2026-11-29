"""After the first transaction: who keeps using the wallet, for how long, and what goes with leaving.

A user is active in a calendar month if they made at least one transaction in it. A user has churned once two calendar months
pass with no transaction and none follows; the month after their last transaction is when they left. Time is counted in months
since the month of the first transaction. Because churn takes two silent months to see, it can be seen up to November; anyone
who transacted in November or December is counted as still a user (censored). Users whose first transaction came in November or
December cannot be seen to churn at all and are left out of the survival tables.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from . import config, stats
from .funnel import MONTH_LABELS, gender_label

MONTHS = 12
LAST_CHURN_MONTH = MONTHS - config.CHURN_DEFINITION_MONTHS + 1      # the last month in which churn can be seen (November)
FIRST_TYPES = list(config.FIRST_TYPE)
SURVIVAL_GROUPS = {"All users": None, "First transaction": "first_type", "Channel": "channel", "Gender": "gender"}


def activity(users: pd.DataFrame, months: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """The activated users (with the month of their first transaction) and a users-by-months grid of who transacted when."""
    act = users[users["activated_at"].notna()].reset_index(drop=True)
    act = act.assign(first_month=act["activated_at"].dt.month)
    position = pd.Series(np.arange(len(act)), index=act["user_id"])
    grid = np.zeros((len(act), MONTHS), dtype=bool)
    grid[position.loc[months["user_id"]].to_numpy(), months["month"].to_numpy() - 1] = True
    return act, grid


def mau(users: pd.DataFrame, months: pd.DataFrame) -> pd.DataFrame:
    """Monthly active users, split into those in their first month and those returning, with transactions per active user."""
    act, grid = activity(users, months)
    new = grid & (np.arange(1, MONTHS + 1)[None, :] == act["first_month"].to_numpy()[:, None])
    transactions = months.groupby("month")["transactions"].sum().reindex(range(1, MONTHS + 1), fill_value=0)
    out = pd.DataFrame({"month": range(1, MONTHS + 1), "label": MONTH_LABELS, "active_users": grid.sum(axis=0),
                        "new_users": new.sum(axis=0), "transactions": transactions.to_numpy()})
    out["returning_users"] = out["active_users"] - out["new_users"]
    out["transactions_per_active_user"] = out["transactions"] / out["active_users"].where(out["active_users"] > 0)
    return out


def cohorts(users: pd.DataFrame, months: pd.DataFrame) -> pd.DataFrame:
    """For each month of first transaction, the share of the cohort that transacted in each later month."""
    act, grid = activity(users, months)
    first = act["first_month"].to_numpy()
    rows = []
    for cohort in range(1, MONTHS + 1):
        members = first == cohort
        if not members.any():                                   # nobody made a first transaction that month
            continue
        for since in range(MONTHS - cohort + 1):
            active = int(grid[members, cohort - 1 + since].sum())
            rows.append({"cohort": cohort, "label": MONTH_LABELS[cohort - 1], "users": int(members.sum()), "months_since": since,
                         "active": active, "share": active / members.sum()})
    return pd.DataFrame(rows)


def spells(users: pd.DataFrame, months: pd.DataFrame) -> pd.DataFrame:
    """One row per activated user who could be seen to churn (first transaction by October): the months from the first
    transaction until they left, or until the last month churn can be seen, and whether they left."""
    act, grid = activity(users, months)
    last = MONTHS - np.argmax(grid[:, ::-1], axis=1)                 # the last month with a transaction
    first = act["first_month"].to_numpy()
    churned = last <= LAST_CHURN_MONTH - 1
    duration = np.where(churned, last + 1 - first, LAST_CHURN_MONTH - first)
    out = act[["user_id", "female", "channel", "province", "first_type", "first_month"]].assign(
        gender=gender_label(act["female"]), last_month=last, churned=churned, duration=duration)
    return out[first <= LAST_CHURN_MONTH - 1].reset_index(drop=True)


def survival(spell: pd.DataFrame) -> pd.DataFrame:
    """Kaplan-Meier: the share still using the wallet each month after the first transaction, for everyone and by group."""
    parts = []
    for group_type, column in SURVIVAL_GROUPS.items():
        groups = [("All users", spell)] if column is None else [(g, part) for g, part in spell.groupby(column, sort=False)]
        for group, part in groups:
            km = stats.kaplan_meier(part["duration"], part["churned"])
            parts.append(km.assign(group_type=group_type, group=group, users=len(part)))
    out = pd.concat(parts, ignore_index=True)
    return out[["group_type", "group", "users", "time", "at_risk", "events", "censored", "survival", "se_log", "ci_low", "ci_high"]]


def survival_at(curves: pd.DataFrame, group_type: str, group: str, month: int, column: str = "survival") -> float:
    """Survival (or another column of the curve) at a month after the first transaction; the curve is a step function."""
    part = curves[(curves["group_type"] == group_type) & (curves["group"] == group) & (curves["time"] <= month)]
    return float(part.sort_values("time")[column].iloc[-1])


def person_months(spell: pd.DataFrame) -> pd.DataFrame:
    """One row per user and month at risk of churning (months 1 to their duration); the event is in the last row if they left."""
    rows = spell.loc[spell.index.repeat(spell["duration"])].copy()
    rows["month_since"] = rows.groupby(level=0).cumcount() + 1
    rows["event"] = (rows["churned"] & (rows["month_since"] == rows["duration"])).astype(float)
    return rows.reset_index(drop=True)


def drivers(spell: pd.DataFrame) -> pd.DataFrame:
    """What goes with churning: a Poisson model of the monthly churn indicator with robust errors clustered by user ("modified
    Poisson"), so each exp(coefficient) is a risk ratio, the factor by which the monthly chance of leaving is multiplied. Months
    since the first transaction enter as their own terms, so the baseline can change with time."""
    pm = person_months(spell)
    x = pd.DataFrame({"Intercept": 1.0}, index=pm.index)
    for kind in FIRST_TYPES[1:]:
        x[f"First: {kind}"] = (pm["first_type"] == kind).astype(float)
    for channel in list(config.CHANNELS)[1:]:
        x[channel] = (pm["channel"] == channel).astype(float)
    x["Women"] = pm["female"].astype(float)
    for since in (2, 3):
        x[f"Month {since}"] = (pm["month_since"] == since).astype(float)
    x["Month 4+"] = (pm["month_since"] >= 4).astype(float)
    fit = sm.GLM(pm["event"], x, family=sm.families.Poisson()).fit(cov_type="cluster", cov_kwds={"groups": pm["user_id"].to_numpy()})
    ci = fit.conf_int(alpha=1 - config.CONFIDENCE)
    return pd.DataFrame([{"term": term, "coef": float(fit.params[term]), "se": float(fit.bse[term]),
                          "risk_ratio": float(np.exp(fit.params[term])), "ci_low": float(np.exp(ci.loc[term, 0])),
                          "ci_high": float(np.exp(ci.loc[term, 1])), "p_value": float(fit.pvalues[term]),
                          "person_months": len(pm), "users": int(spell.shape[0])} for term in x.columns])


def usage(months: pd.DataFrame) -> pd.DataFrame:
    """Transactions by type each month, as shares of the month's transactions."""
    from .simulate import TYPE_COLUMNS
    totals = months.groupby("month")[["transactions", *TYPE_COLUMNS]].sum()
    out = pd.DataFrame({"month": totals.index, "label": [MONTH_LABELS[m - 1] for m in totals.index],
                        "transactions": totals["transactions"].to_numpy()})
    for kind, column in zip(config.TYPE_MIX, TYPE_COLUMNS):
        out[kind] = (totals[column] / totals["transactions"]).to_numpy()
    return out
