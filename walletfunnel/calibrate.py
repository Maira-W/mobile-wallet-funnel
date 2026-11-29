"""The real figures the simulation is anchored to, read from the raw files.

State Bank of Pakistan, quarterly branchless-banking statistics: the number of m-wallet accounts, how many are active, how they split
between women and men, and by province. Each PDF has a national table, a province table and an account table by gender; the layout
moves between releases, so tables are found by their headings and every quarter is checked (the provinces must add up to the
national total). The parsing follows portfolio project 1, which reads the same files.

World Bank Global Findex (2024 round for Pakistan): account and phone ownership by gender. Accounts among phone owners give the gap
between women and men once the phone gap is set aside: (women's account rate / women's phone rate) / (men's account rate / men's
phone rate).

The targets these give, and what the simulation sets to meet each:
  * women's share of accounts                          -> the women's share of installs
  * women-to-men ratio of accounts among phone owners  -> the women's coefficient at the CNIC step
  * province mix of accounts                           -> the province mix of installs
  * active share of accounts more than six months old  -> the base monthly churn of activated users
"""

from __future__ import annotations

import functools
import json
import re

import pandas as pd
import pdfplumber

from . import config

BB_DIR = config.RAW / "sbp" / "branchless_banking"
_NATIONAL_ROWS = {"Number of Agents": "agents", "Number of Active BB Ag": "active_agents", "Number of Active Agents": "active_agents",
                  "Number of Accounts": "accounts", "Number of Active Accou": "active_accounts", "Deposits as on Quarter": "deposits_pkr_mn"}


def _number(text: str) -> float | None:
    cleaned = text.replace(",", "").strip()
    return float(cleaned) if re.fullmatch(r"\d+(\.\d+)?", cleaned) else None


def _row(cells: list) -> list[str]:
    return [" ".join(str(c or "").split()) for c in cells]


def _national(tables: list) -> dict:
    out: dict[str, float] = {}
    for table in tables:
        for cells in map(_row, table):
            for prefix, key in _NATIONAL_ROWS.items():
                if cells and cells[0].startswith(prefix) and key not in out:
                    values = [_number(c) for c in cells[1:] if _number(c) is not None]
                    if values:
                        out[key] = values[0]                    # the first number is the current quarter
    missing = set(_NATIONAL_ROWS.values()) - out.keys()
    if missing:
        raise ValueError(f"missing national indicators: {sorted(missing)}")
    return out


def _province_accounts(tables: list) -> pd.DataFrame:
    for table in tables:
        rows = [_row(r) for r in table]
        header = " ".join(" ".join(r) for r in rows[:3])
        if "Province" not in header or "BB Accounts" not in header or "BB Agents" not in header:
            continue
        order = []
        for r in rows[:2]:
            for cell in r:
                if cell.startswith("BB ") and cell not in order:
                    order.append(cell)
        names = {"BB Accounts": "accounts", "BB Agents": "agents", "BB Transactions": "transactions"}
        out = []
        for cells in rows:
            label = next((c for c in cells if c in config.PROVINCES), None)
            if label is None:
                continue
            values = [_number(c) for c in cells if _number(c) is not None and not c.endswith("%")]
            if len(values) != len(order):
                raise ValueError(f"could not read the province row for {label}: {cells}")
            out.append({"province": label, **{names[o]: v for o, v in zip(order, values)}})
        return pd.DataFrame(out)
    raise ValueError("province table not found")


def _gender(tables: list) -> pd.DataFrame:
    for table in tables:
        rows = [_row(r) for r in table]
        header = " ".join(" ".join(r) for r in rows[:3])
        if "Male" not in header or "Female" not in header or "Province" not in header:
            continue
        out = []
        for cells in rows:
            label = next((c for c in cells if c in config.PROVINCES), None)
            if label is None:
                continue
            values = [_number(c) for c in cells if _number(c) is not None and not c.endswith("%")]
            if len(values) >= 3:
                out.append({"province": label, "male": values[0], "female": values[1]})
        if out:
            return pd.DataFrame(out)
    raise ValueError("gender table not found")


@functools.cache
def parse_quarter(quarter: str) -> tuple[dict, pd.DataFrame]:
    """National indicators and the province table (with accounts by gender) of one release, checked against each other."""
    tables = []
    with pdfplumber.open(BB_DIR / f"bb_{quarter}.pdf") as pdf:
        for page in pdf.pages:
            tables.extend(page.extract_tables())
    national = _national(tables)
    provinces = _province_accounts(tables).merge(_gender(tables), on="province", how="left")
    if abs(provinces["accounts"].sum() - national["accounts"]) > 0.5:
        raise ValueError(f"{quarter}: provinces add up to {provinces['accounts'].sum():,.0f} accounts, the national total is {national['accounts']:,.0f}")
    return national, provinces


def sbp_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per quarter (national), and one per quarter and province."""
    nat, prov = [], []
    for q in config.BB_QUARTERS:
        national, provinces = parse_quarter(q)
        women, men = provinces["female"].sum(), provinces["male"].sum()
        nat.append({"quarter": q, "label": config.BB_LABELS[q], **national, "active_share": national["active_accounts"] / national["accounts"],
                    "accounts_female": women, "accounts_male": men, "female_share": women / (women + men)})
        prov.append(provinces.assign(quarter=q, share=provinces["accounts"] / provinces["accounts"].sum()))
    return pd.DataFrame(nat), pd.concat(prov, ignore_index=True)


def findex() -> pd.DataFrame:
    """Pakistan's values of the Findex indicators the project uses, for the calibration year."""
    raw = json.loads(config.FINDEX_FILE.read_text(encoding="utf-8"))
    rows = []
    for indicator, label in config.FINDEX_USED.items():
        value = next(float(i["value"]) for i in raw[indicator] if i["country"] == "PAK" and int(i["year"]) == config.FINDEX_YEAR)
        rows.append({"indicator": indicator, "label": label, "year": config.FINDEX_YEAR, "value_pct": value})
    return pd.DataFrame(rows)


def mature_active_share(national: pd.DataFrame) -> dict:
    """The market's active share among accounts more than six months old.

    The State Bank counts an account as active if it was opened or used in the last 180 days, so every account opened in that time
    is active by definition. The simulated app is checked on accounts old enough for that not to matter, so its target is the
    market's share with those accounts taken out of both the active count and the total. The growth in accounts over the last two
    quarters stands in for the accounts opened in them; if some accounts were also closed, more were opened than that, and the
    true share would be a little lower still.
    """
    nat = national.set_index("quarter")
    position = config.BB_QUARTERS.index(config.BB_LATEST)
    start = config.BB_QUARTERS[position - 2]
    latest, before = nat.loc[config.BB_LATEST], nat.loc[start]
    new = latest["accounts"] - before["accounts"]
    if new <= 0:
        raise ValueError("accounts did not grow over the last two quarters; the six-month adjustment does not apply")
    return {"accounts": float(latest["accounts"]), "new_accounts_6m": float(new), "new_share_6m": float(new / latest["accounts"]),
            "active_share_mature": float((latest["active_accounts"] - new) / (latest["accounts"] - new)),
            "growth_since": config.BB_LABELS[start]}


def targets() -> dict:
    """The calibration targets, with where each comes from."""
    national, provinces = sbp_tables()
    latest = national.set_index("quarter").loc[config.BB_LATEST]
    fx = findex().set_index("indicator")["value_pct"]
    ratio = (fx["account.t.d.1"] / fx["con1.1"]) / (fx["account.t.d.2"] / fx["con1.2"])
    mix = provinces[provinces["quarter"] == config.BB_LATEST].set_index("province")["share"]
    return {"female_share_accounts": float(latest["female_share"]), "female_to_male_among_phone_owners": float(ratio),
            "active_share": float(latest["active_share"]), **mature_active_share(national),
            "province_mix": {p: float(mix[p]) for p in config.PROVINCES},
            "quarter": config.BB_LATEST, "quarter_label": config.BB_LABELS[config.BB_LATEST], "findex_year": config.FINDEX_YEAR}
