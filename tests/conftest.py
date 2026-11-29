"""Shared test data: a small simulated app with the project's planted truths, and hand-made users with known answers."""

from __future__ import annotations

import pandas as pd
import pytest

from walletfunnel import config, simulate

# Calibrated settings close to the real ones, typed in so that the unit tests need not read the State Bank PDFs.
CAL = simulate.Calibrated(step2_female=-0.3756, female_share_installs=0.3447, base_churn=0.1232,
                          province_mix={"Punjab (Including ISB)": 0.6099, "Sindh": 0.2067, "Khyber Pakhtunkhwa": 0.1315,
                                        "Balochistan": 0.0297, "Azad Kashmir": 0.0173, "Gilgit-Baltistan": 0.0049})


@pytest.fixture(scope="session")
def small_app():
    """A simulated year with 24,000 installs: users, months and the truth that goes with them."""
    return simulate.simulate(CAL, n=24_000, seed=11)


def make_users(rows: list[dict]) -> pd.DataFrame:
    """Users in the shape simulate.load returns. Each row gives installed_at and any of the step times as offsets in days."""
    out = []
    for i, row in enumerate(rows, 1):
        installed = pd.Timestamp(row["installed_at"])
        record = {"user_id": i, "installed_at": installed, "female": row.get("female", 0), "channel": row.get("channel", "Organic"),
                  "province": row.get("province", config.PROVINCES[0]), "exp1_arm": row.get("exp1_arm", ""),
                  "fraud_flag": 0, "first_type": row.get("first_type", ""), "exp2_arm": ""}
        for key in config.STEP_KEYS[1:]:
            days = row.get(key)
            record[f"{key}_at"] = installed + pd.Timedelta(days=days) if days is not None else pd.NaT
        out.append(record)
    return pd.DataFrame(out)
