"""Retention on hand-made users whose months are known."""

import numpy as np
import pandas as pd
from conftest import make_users

from walletfunnel import retention


def hand_made():
    users = make_users([
        {"installed_at": "2025-03-01", "registered": 0.1, "verified": 1, "funded": 2, "activated": 3, "first_type": "P2P transfer"},
        {"installed_at": "2025-03-01", "registered": 0.1, "verified": 1, "funded": 2, "activated": 3, "first_type": "Bill payment"},
        {"installed_at": "2025-10-01", "registered": 0.1, "verified": 1, "funded": 2, "activated": 3, "first_type": "Mobile top-up"},
        {"installed_at": "2025-11-01", "registered": 0.1, "verified": 1, "funded": 2, "activated": 3, "first_type": "P2P transfer"},
        {"installed_at": "2025-02-01", "registered": 0.1, "verified": 1, "funded": 2, "activated": 3, "first_type": "Merchant payment"},
    ])
    active = {1: [3, 4], 2: [3, 11], 3: [10], 4: [11, 12], 5: [2, 3, 5, 12]}
    months = pd.DataFrame([{"user_id": u, "month": m, "transactions": 1} for u, ms in active.items() for m in ms])
    return users, months


def test_spells_follow_the_churn_rule():
    s = retention.spells(*hand_made()).set_index("user_id")
    assert list(s.index) == [1, 2, 3, 5]                            # user 4 began in November: churn cannot be seen
    assert s.loc[1, "churned"] and s.loc[1, "duration"] == 2         # last transaction in April: left in May, 2 months after March
    assert not s.loc[2, "churned"] and s.loc[2, "duration"] == 8     # transacted in November: still a user, followed to November
    assert s.loc[3, "churned"] and s.loc[3, "duration"] == 1         # October only, then two silent months
    assert not s.loc[5, "churned"] and s.loc[5, "duration"] == 9     # skipped a month but came back


def test_person_months_put_the_event_in_the_last_row():
    pm = retention.person_months(retention.spells(*hand_made()))
    assert len(pm) == 2 + 8 + 1 + 9 and pm["event"].sum() == 2
    assert pm.groupby("user_id")["month_since"].max().to_dict() == {1: 2, 2: 8, 3: 1, 5: 9}
    assert pm.loc[pm["event"] == 1, "user_id"].tolist() == [1, 3]


def test_monthly_actives_and_cohorts():
    users, months = hand_made()
    mau = retention.mau(users, months).set_index("month")
    assert mau.loc[3, "active_users"] == 3 and mau.loc[3, "new_users"] == 2 and mau.loc[3, "returning_users"] == 1
    assert (mau["active_users"] == mau["new_users"] + mau["returning_users"]).all()
    c = retention.cohorts(users, months)
    march = c[c["cohort"] == 3].set_index("months_since")["share"]
    assert march[0] == 1 and march[1] == 0.5 and march[8] == 0.5 and march[9] == 0
    assert np.isclose(c.loc[c["months_since"] == 0, "share"], 1).all()


def test_survival_starts_at_one_and_never_rises(small_app):
    users, months, _ = small_app
    curves = retention.survival(retention.spells(users, months))
    for _, part in curves.groupby(["group_type", "group"]):
        s = part.sort_values("time")["survival"].to_numpy()
        assert s[0] == 1 and (np.diff(s) <= 1e-12).all() and (s >= 0).all()


def test_churn_drivers_are_risk_ratios_near_the_planted_factors(small_app):
    users, months, _ = small_app
    d = retention.drivers(retention.spells(users, months)).set_index("term")
    assert np.allclose(d["risk_ratio"], np.exp(d["coef"]))
    assert 1.1 < d.loc["First: Mobile top-up", "risk_ratio"] < 1.45 and 0.55 < d.loc["First: Bill payment", "risk_ratio"] < 0.85
