"""The simulated wallet app: who installs it in 2025, how far each person gets through sign-up, and how they use it afterwards.

Everything is drawn from the planted parameters in config.py with a fixed seed, except four things, which are set so that the app
matches real Pakistani figures (calibrate.py reads those from the State Bank and World Bank files):
  * the women's coefficient at the CNIC step, so that women who install end up with a verified account 0.89 times as often as men
    (Findex 2024: accounts among phone owners);
  * the women's share of installs, so that women hold the State Bank's share of accounts;
  * the province mix of installs, the State Bank's mix of accounts;
  * the base monthly churn of activated users, so that accounts more than six months old are as active as the market's.

Two experiments run inside it, as a product team would run them, with effects planted so that the analysis can be checked:
  1. a simpler CNIC check for people installing in September and October (randomised at install);
  2. a bill-payment reminder for users already active in September (randomised by user, measured in October).
A third change was not randomised: more cash-in agents in Sindh from 1 July, which makes a first cash-in more likely for
accounts verified there from that day on.

Outputs: in data/interim (not stored in the repository, since a run rebuilds them), users (one row per install), months (one
row per activated user and calendar month with at least one transaction) and latent (each reminder user's own planted effect,
read only by the checks); in data/processed, simulation.json (the planted and
calibrated values, and the effects they imply, which the checks compare the analysis with), calibration.csv (each real target
next to what the simulated app achieved) and the real State Bank and Findex figures. The analysis reads only users and months.
"""

from __future__ import annotations

import functools
import json
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.stats import norm

from . import calibrate, config

MONTHS = 12                                                       # the calendar months of 2025
TYPE_COLUMNS = ["p2p", "topup", "bill", "merchant", "cashout"]    # transaction types, in the order of config.TYPE_MIX
DATE_COLUMNS = [f"{k}_at" for k in config.STEP_KEYS]
TOLERANCE = {"female_share": 0.01, "ratio": 0.03, "province": 0.01, "active": 0.01}   # how close the simulated app must come


def expit(z):
    return 1.0 / (1.0 + np.exp(-np.asarray(z, dtype=float)))


def _streams(seed: int) -> list[np.random.SeedSequence]:
    """Separate random streams for the funnel, the use after activation and experiment 2, so that changing the churn (while
    calibrating) leaves everything drawn before it unchanged."""
    return np.random.SeedSequence(seed).spawn(3)


# ---------------------------------------------------------------------------
# The planted model
# ---------------------------------------------------------------------------
def _by_channel(table: dict, channel: np.ndarray) -> np.ndarray:
    return np.array([table[c] for c in config.CHANNELS])[channel]


def step_logits(channel, female, province, treated, step2_female: float, launched=0) -> list[np.ndarray]:
    """The log-odds of each of the four steps, given the step before, from a person's channel, gender, province and experiment arm;
    `launched` marks accounts verified in Sindh after the agent launch, whose first cash-in is more likely."""
    z1 = config.STEP1["intercept"] + _by_channel(config.STEP1["channel"], channel) + config.STEP1["female"] * female
    z2 = (config.STEP2["intercept"] + _by_channel(config.STEP2["channel"], channel) + step2_female * female
          + treated * (config.EXP1["effect_logit"] + config.EXP1["extra_female_logit"] * female))
    z3 = (config.STEP3["intercept"] + _by_channel(config.STEP3["channel"], channel) + config.STEP3["female"] * female
          + np.array([config.STEP3["province"][p] for p in config.PROVINCES])[province] + config.LAUNCH["effect_logit"] * launched)
    z4 = config.STEP4["intercept"] + _by_channel(config.STEP4["channel"], channel) + config.STEP4["female"] * female
    return [z1, z2, z3, z4]


LAUNCH_PROVINCE = config.PROVINCES.index(config.LAUNCH["province"])
LAUNCH_START = pd.Timestamp(config.LAUNCH["start"])


def _delays(key: str, rng: np.random.Generator, size: int) -> np.ndarray:
    """Days from the step before, for people who take the step: a log-normal cut off at WINDOW_DAYS (nobody takes longer)."""
    median, spread = config.STEP_DELAY[key]
    top = norm.cdf((np.log(config.WINDOW_DAYS) - np.log(median)) / spread)
    return np.exp(np.log(median) + spread * norm.ppf(rng.random(size) * top))


@functools.lru_cache(maxsize=1)
def within_install_window() -> tuple[float, ...]:
    """For each step, the chance that someone who gets that far gets there within WINDOW_DAYS of the install (the delays add up)."""
    rng = np.random.default_rng(1)
    total, out = 0.0, []
    for key in config.STEP_DELAY:
        total = total + _delays(key, rng, 1_000_000)
        out.append(float((total <= config.WINDOW_DAYS).mean()))
    return tuple(out)


def verified_rate(female: int, step2_female: float) -> float:
    """Expected share of installs that end with a verified account, outside the experiment, over the channel mix."""
    codes = np.arange(len(config.CHANNELS))
    weights = np.array(list(config.CHANNELS.values()))
    z = step_logits(codes, np.full(len(codes), female), np.zeros(len(codes), dtype=int), np.zeros(len(codes)), step2_female)
    return float((weights * expit(z[0]) * expit(z[1])).sum())


@dataclass(frozen=True)
class Calibrated:
    step2_female: float              # the women's coefficient at the CNIC step
    female_share_installs: float     # women's share of installs
    province_mix: dict               # the province mix of installs
    base_churn: float                # monthly churn of an activated user whose churn factors are all 1


def _solve(f, lo: float, hi: float, target: float, steps: int = 50) -> float:
    """Bisection: the x between lo and hi where f(x) = target, for an increasing or a decreasing f."""
    f_lo, f_hi = f(lo) - target, f(hi) - target
    if f_lo * f_hi > 0:
        raise ValueError(f"the target {target:.4f} is outside what the setting can reach ({f_lo + target:.4f} to {f_hi + target:.4f})")
    for _ in range(steps):
        mid = (lo + hi) / 2
        f_mid = f(mid) - target
        if f_mid * f_lo > 0:
            lo, f_lo = mid, f_mid
        else:
            hi = mid
    return (lo + hi) / 2


# ---------------------------------------------------------------------------
# Installs and the funnel
# ---------------------------------------------------------------------------
def install_dates(n: int, rng: np.random.Generator) -> pd.DatetimeIndex:
    """Install times over the year: growing, a little lower at weekends, higher in the week before each Eid."""
    days = pd.date_range(config.START, config.END, freq="D")
    weight = 1 + (config.GROWTH - 1) * np.arange(len(days)) / (len(days) - 1)
    weight = weight * np.where(days.dayofweek >= 5, config.WEEKEND_FACTOR, 1.0)
    for day in pd.to_datetime(list(config.EID_DAYS)):
        weight = weight * np.where((days < day) & (days >= day - pd.Timedelta(days=7)), 1 + config.EID_LIFT, 1.0)
    counts = rng.multinomial(n, weight / weight.sum())
    stamps = np.repeat(days.values, counts) + rng.integers(0, 86_400, n).astype("timedelta64[s]")
    return pd.DatetimeIndex(np.sort(stamps))


def funnel(step2_female: float, female_share: float, province_mix: dict, n: int = config.INSTALLS,
           seed: int = config.SEED) -> pd.DataFrame:
    """One row per install: who they are, their experiment-1 arm, and when (if at all) they reached each step."""
    rng = np.random.default_rng(_streams(seed)[0])
    installed = install_dates(n, rng)
    female = (rng.random(n) < female_share).astype(int)
    channel = rng.choice(len(config.CHANNELS), n, p=np.array(list(config.CHANNELS.values())))
    mix = np.array([province_mix[p] for p in config.PROVINCES])
    province = rng.choice(len(config.PROVINCES), n, p=mix / mix.sum())
    in_exp1 = (installed >= pd.Timestamp(config.EXP1["start"])) & (installed < pd.Timestamp(config.EXP1["end"]) + pd.Timedelta(days=1))
    treated = (in_exp1 & (rng.random(n) < config.EXP1["share_treated"])).astype(int)
    zs = step_logits(channel, female, province, treated, step2_female)

    cut = pd.Timestamp(config.END) + pd.Timedelta(days=1)          # nothing after the last day of the year is observed
    previous = pd.Series(installed)
    reached = np.ones(n, dtype=bool)
    steps = {}
    for key, z in zip(config.STEP_KEYS[1:], zs):
        if key == "funded":             # the Sindh launch acts on the first cash-in of accounts verified from its start
            z = z + config.LAUNCH["effect_logit"] * ((province == LAUNCH_PROVINCE) & (previous >= LAUNCH_START).to_numpy())
        takes = rng.random(n) < expit(z)
        at = (previous + pd.to_timedelta(_delays(key, rng, n), unit="D").to_numpy()).dt.floor("s")
        reached = reached & takes & (at < cut).to_numpy()
        steps[f"{key}_at"] = at.where(reached).to_numpy()
        previous = at

    verified = ~np.isnat(steps["verified_at"])
    fraud_rate = np.where(treated == 1, config.EXP1["fraud_treated"], config.EXP1["fraud_control"])
    fraud = (verified & (rng.random(n) < fraud_rate)).astype(int)
    first = np.array(list(config.FIRST_TYPE))[rng.choice(len(config.FIRST_TYPE), n, p=np.array(list(config.FIRST_TYPE.values())))]
    activated = ~np.isnat(steps["activated_at"])
    return pd.DataFrame({"user_id": np.arange(1, n + 1), "installed_at": installed, "female": female,
                         "channel": np.array(list(config.CHANNELS))[channel], "province": np.array(config.PROVINCES)[province],
                         "exp1_arm": np.where(in_exp1, np.where(treated == 1, "treatment", "control"), ""),
                         **steps, "fraud_flag": fraud, "first_type": np.where(activated, first, "")})


# ---------------------------------------------------------------------------
# After the first transaction
# ---------------------------------------------------------------------------
def _hazard(act: pd.DataFrame, base_churn: float) -> np.ndarray:
    """Each activated user's monthly churn: the base times the planted factors for their first transaction, channel and gender."""
    factor = (act["first_type"].map(config.CHURN_FACTOR["first_type"]).to_numpy()
              * act["channel"].map(config.CHURN_FACTOR["channel"]).to_numpy()
              * np.where(act["female"].to_numpy() == 1, config.CHURN_FACTOR["female"], 1.0))
    return np.clip(base_churn * factor, 0.0, 0.95)


def _usage(users: pd.DataFrame, base_churn: float, seed: int) -> dict:
    """Month by month from the first transaction: whether each activated user is still engaged, and whether they transact.

    Churn happens at the start of a month and is final. An engaged user transacts in a month with chance ACTIVE_WHILE_ENGAGED, and
    always in the month of their first transaction."""
    rng = np.random.default_rng(_streams(seed)[1])
    act = users[users["activated_at"].notna()]
    k = len(act)
    first_month = act["activated_at"].dt.month.to_numpy()[:, None]
    month = np.arange(1, MONTHS + 1)[None, :]
    u_churn, u_active = rng.random((k, MONTHS)), rng.random((k, MONTHS))
    churned = np.cumsum((month > first_month) & (u_churn < _hazard(act, base_churn)[:, None]), axis=1) > 0
    engaged = (month >= first_month) & ~churned
    active = engaged & ((month == first_month) | (u_active < config.ACTIVE_WHILE_ENGAGED))
    return {"rng": rng, "act": act, "first_month": first_month[:, 0], "engaged": engaged, "active": active}


def _months(use: dict) -> pd.DataFrame:
    """One row per activated user and month with at least one transaction: how many, split by type."""
    rng, act, active = use["rng"], use["act"], use["active"]
    k = len(act)
    rate = rng.gamma(config.TXN_SHAPE, config.TXN_MEAN / config.TXN_SHAPE, k)        # each user's usual transactions a month
    prefs = rng.dirichlet(12 * np.array(list(config.TYPE_MIX.values())), k)        # and their usual mix of types
    counts = np.where(active, np.maximum(1, rng.poisson(np.broadcast_to(rate[:, None], active.shape))), 0)
    rows, cols = np.nonzero(counts)
    by_type = rng.multinomial(counts[rows, cols], prefs[rows])
    months = pd.DataFrame({"user_id": act["user_id"].to_numpy()[rows], "month": cols + 1, "transactions": counts[rows, cols]})
    months[TYPE_COLUMNS] = by_type
    use.update(rate=rate, prefs=prefs)
    return months


def mature_accounts(users: pd.DataFrame) -> pd.Series:
    """Verified accounts opened at least 180 days before the data cut."""
    cut = pd.Timestamp(config.END) - pd.Timedelta(days=config.ACTIVE_DAYS_SBP)
    return users["verified_at"].notna() & (users["verified_at"] <= cut)


def mature_active_share(users: pd.DataFrame, months: pd.DataFrame) -> float:
    """Among accounts opened at least 180 days before the data cut, the share with a transaction in the last six months."""
    recent = months.loc[months["month"] > MONTHS - 6, "user_id"].unique()
    return float(users.loc[mature_accounts(users), "user_id"].isin(recent).mean())


# ---------------------------------------------------------------------------
# The experiments
# ---------------------------------------------------------------------------
def _experiment2(users: pd.DataFrame, months: pd.DataFrame, use: dict, seed: int) -> dict:
    """Users who started before September and transacted in September are split at random on 1 October. The reminder adds
    EXP2 effect_relative to a treated user's usual bill payments in October, if they use the wallet that month."""
    rng = np.random.default_rng(_streams(seed)[2])
    pre, during = config.EXP2["pre_month"], config.EXP2["month"]
    eligible = np.flatnonzero(use["active"][:, pre - 1] & (use["first_month"] < pre))
    treated = rng.random(len(eligible)) < 0.5
    bill_pref = use["prefs"][eligible, TYPE_COLUMNS.index("bill")]
    active_then = use["active"][eligible, during - 1]
    expected_extra = config.EXP2["effect_relative"] * use["rate"][eligible] * bill_pref * active_then
    extra = rng.poisson(expected_extra * treated)
    ids = use["act"]["user_id"].to_numpy()[eligible]
    users["exp2_arm"] = users["user_id"].map(pd.Series(np.where(treated, "treatment", "control"), index=ids)).fillna("")
    in_month = months["month"] == during
    add = months.loc[in_month, "user_id"].map(pd.Series(extra, index=ids)).fillna(0).astype(int).to_numpy()
    months.loc[in_month, "bill"] += add
    months.loc[in_month, "transactions"] += add
    # a user's expected bill payments in a month they are active: E[max(1, Poisson(rate))] = rate + exp(-rate), times their bill share
    control_mean = float(((use["rate"][eligible] + np.exp(-use["rate"][eligible])) * bill_pref * active_then).mean())
    truth = {"exp2_users": int(len(eligible)), "exp2_true_ate_bills": float(expected_extra.mean()),
             "exp2_true_control_bills": control_mean, "exp2_true_relative": float(expected_extra.mean()) / control_mean,
             "exp2_true_later_effect": 0.0}       # the reminder acts in October only: November and December are untouched
    # each user's own planted effect: the extra October bill payments the reminder would bring them (for the uplift check)
    latent = pd.DataFrame({"user_id": ids, "exp2_true_uplift": expected_extra})
    return truth, latent


def _experiment1_truth(users: pd.DataFrame, step2_female: float) -> dict:
    """What the planted model says experiment 1 should find: the effect on activation within 30 days of install, and on the CNIC
    step itself among people who registered."""
    exp = users[users["exp1_arm"] != ""]
    channel = exp["channel"].map({c: i for i, c in enumerate(config.CHANNELS)}).to_numpy()
    province = exp["province"].map({p: i for i, p in enumerate(config.PROVINCES)}).to_numpy()
    female = exp["female"].to_numpy()
    reach = within_install_window()[-1]
    launched = (province == LAUNCH_PROVINCE).astype(float)          # every install in the experiment came after the Sindh launch

    def activation(treated: int) -> np.ndarray:
        zs = step_logits(channel, female, province, np.full(len(exp), treated), step2_female, launched)
        return np.prod([expit(z) for z in zs], axis=0) * reach

    p_c, p_t = activation(0), activation(1)
    z2 = step_logits(channel, female, province, np.zeros(len(exp)), step2_female)[1]
    cnic_lift = expit(z2 + config.EXP1["effect_logit"] + config.EXP1["extra_female_logit"] * female) - expit(z2)
    registered = exp["registered_at"].notna().to_numpy()
    out = {"exp1_installs": int(len(exp)), "exp1_true_rate_control": float(p_c.mean()), "exp1_true_ate": float((p_t - p_c).mean()),
           "exp1_effect_logit_men": config.EXP1["effect_logit"],
           "exp1_effect_logit_women": config.EXP1["effect_logit"] + config.EXP1["extra_female_logit"],
           "exp1_true_fraud_control": config.EXP1["fraud_control"], "exp1_true_fraud_treated": config.EXP1["fraud_treated"]}
    for name, mask in (("women", female == 1), ("men", female == 0)):
        out[f"exp1_true_ate_{name}"] = float((p_t - p_c)[mask].mean())
        out[f"exp1_true_cnic_lift_{name}"] = float(cnic_lift[mask & registered].mean())
    out["exp1_true_churn_ratio"] = 1.0              # the arm plays no part in churn: only the first transaction, channel and gender do
    return out


def launch_sample(users: pd.DataFrame) -> pd.DataFrame:
    """The accounts the launch analysis uses: verified from January to November, so that each had 30 days to cash in."""
    v = users[users["verified_at"].notna()]
    return v[v["verified_at"].dt.month <= config.LAUNCH["last_month"]]


def _launch_truth(users: pd.DataFrame, step2_female: float) -> dict:
    """The planted effect of the Sindh launch on the chance of a first cash-in, averaged over the accounts it reached in the
    analysis sample (verified in Sindh from the launch to the end of November)."""
    v = launch_sample(users)
    part = v[(v["province"] == config.LAUNCH["province"]) & (v["verified_at"] >= LAUNCH_START)]
    channel = part["channel"].map({c: i for i, c in enumerate(config.CHANNELS)}).to_numpy()
    zero = np.zeros(len(part))
    z3 = step_logits(channel, part["female"].to_numpy(), np.full(len(part), LAUNCH_PROVINCE), zero, step2_female)[2]
    return {"launch_true_att": float((expit(z3 + config.LAUNCH["effect_logit"]) - expit(z3)).mean()), "launch_accounts": int(len(part)),
            "launch_effect_logit": config.LAUNCH["effect_logit"], "launch_true_placebo": 0.0}


# ---------------------------------------------------------------------------
# Calibration and the whole run
# ---------------------------------------------------------------------------
def calibrate_parameters(n: int = config.INSTALLS, seed: int = config.SEED) -> tuple[Calibrated, dict]:
    """Solve the four calibrated settings (see the module docstring); returns them and the real targets."""
    t = calibrate.targets()
    step2_female = _solve(lambda b: verified_rate(1, b) / verified_rate(0, b), -4.0, 2.0, t["female_to_male_among_phone_owners"])
    women, men = verified_rate(1, step2_female), verified_rate(0, step2_female)
    s = t["female_share_accounts"]
    female_share = s * men / (s * men + (1 - s) * women)       # women's share of installs that gives them s of the accounts
    users = funnel(step2_female, female_share, t["province_mix"], n, seed)
    mature = users.loc[mature_accounts(users), "user_id"]

    def active_share(base: float) -> float:
        use = _usage(users, base, seed)
        return float(mature.isin(use["act"]["user_id"].to_numpy()[use["active"][:, MONTHS - 6:].any(axis=1)]).mean())

    base_churn = _solve(active_share, 0.0, 0.6, t["active_share_mature"], steps=30)
    return Calibrated(step2_female, female_share, t["province_mix"], base_churn), t


def simulate_with_latent(cal: Calibrated, n: int = config.INSTALLS, seed: int = config.SEED):
    """The simulated year (users, months), its truth (planted effects), and each reminder user's own planted uplift."""
    users = funnel(cal.step2_female, cal.female_share_installs, cal.province_mix, n, seed)
    use = _usage(users, cal.base_churn, seed)
    months = _months(use)
    exp2_truth, latent = _experiment2(users, months, use, seed)
    truth = {**exp2_truth, **_experiment1_truth(users, cal.step2_female), **_launch_truth(users, cal.step2_female)}
    return users, months, truth, latent


def simulate(cal: Calibrated, n: int = config.INSTALLS, seed: int = config.SEED) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    users, months, truth, _ = simulate_with_latent(cal, n, seed)
    return users, months, truth


def calibration_table(users: pd.DataFrame, months: pd.DataFrame, cal: Calibrated, t: dict) -> pd.DataFrame:
    """Each real target next to what the simulated app achieved, and the setting that was tuned to meet it."""
    sbp = f"State Bank of Pakistan, branchless banking, {t['quarter_label']}"
    verified = users[users["verified_at"].notna()]
    rate = users["verified_at"].notna().groupby(users["female"]).mean()
    rows = [{"target": "Women's share of accounts", "source": sbp, "real": t["female_share_accounts"],
             "simulated": verified["female"].mean(), "tolerance": TOLERANCE["female_share"],
             "set_by": f"women's share of installs ({cal.female_share_installs:.1%})"},
            {"target": "Accounts, women relative to men, among people with a phone", "source": f"World Bank Global Findex {t['findex_year']}",
             "real": t["female_to_male_among_phone_owners"], "simulated": rate[1] / rate[0], "tolerance": TOLERANCE["ratio"],
             "set_by": f"women's coefficient at the CNIC step ({cal.step2_female:+.3f})"}]
    for p in config.PROVINCES:
        rows.append({"target": f"Share of accounts in {config.PROVINCE_SHORT[p]}", "source": sbp, "real": t["province_mix"][p],
                     "simulated": (verified["province"] == p).mean(), "tolerance": TOLERANCE["province"],
                     "set_by": "province mix of installs"})
    rows.append({"target": "Active share of accounts more than six months old",
                 "source": f"{sbp}: {t['active_share']:.1%} of all accounts active, less those opened since {t['growth_since']}",
                 "real": t["active_share_mature"], "simulated": mature_active_share(users, months), "tolerance": TOLERANCE["active"],
                 "set_by": f"base monthly churn ({cal.base_churn:.1%})"})
    table = pd.DataFrame(rows)
    table["within_tolerance"] = (table["simulated"] - table["real"]).abs() <= table["tolerance"]
    return table


def _whole(frame: pd.DataFrame) -> pd.DataFrame:
    """Counts read from the PDFs arrive as floats; store them as whole numbers so that nothing is rounded."""
    out = frame.copy()
    for column in out.columns:
        values = out[column]
        if pd.api.types.is_float_dtype(values) and values.notna().all() and (values % 1 == 0).all():
            out[column] = values.astype("int64")
    return out


def run(n: int = config.INSTALLS, seed: int = config.SEED, interim=None, processed=None) -> dict:
    """Calibrate and simulate; write data/interim (users, months) and, in data/processed, simulation.json and the calibration."""
    interim, processed = interim or config.INTERIM, processed or config.PROCESSED
    interim.mkdir(parents=True, exist_ok=True)
    processed.mkdir(parents=True, exist_ok=True)
    cal, t = calibrate_parameters(n, seed)
    users, months, truth, latent = simulate_with_latent(cal, n, seed)
    gz = {"method": "gzip", "mtime": 0}                         # no timestamp in the file, so the same run gives the same bytes
    users.to_csv(interim / "users.csv.gz", index=False, lineterminator="\n", compression=gz)
    months.to_csv(interim / "months.csv.gz", index=False, lineterminator="\n", compression=gz)
    latent.to_csv(interim / "latent.csv.gz", index=False, lineterminator="\n", compression=gz, float_format="%.6g")
    table = calibration_table(users, months, cal, t)
    table.to_csv(processed / "calibration.csv", index=False, lineterminator="\n", float_format="%.6g")
    national, provinces = calibrate.sbp_tables()                # the real figures, kept for the documents and the dashboard
    _whole(national).to_csv(processed / "sbp_quarters.csv", index=False, lineterminator="\n", float_format="%.6g")
    _whole(provinces).to_csv(processed / "sbp_provinces.csv", index=False, lineterminator="\n", float_format="%.6g")
    calibrate.findex().to_csv(processed / "findex_pakistan.csv", index=False, lineterminator="\n", float_format="%.6g")
    truth.update(calibrated=asdict(cal), targets=t, n_installs=n, seed=seed,
                 within_install_window=list(within_install_window()),
                 planted={"STEP1": config.STEP1, "STEP2": config.STEP2, "STEP3": config.STEP3, "STEP4": config.STEP4,
                          "CHURN_FACTOR": config.CHURN_FACTOR, "EXP1": config.EXP1, "EXP2": config.EXP2, "LAUNCH": config.LAUNCH})
    (processed / "simulation.json").write_text(json.dumps(truth, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"[simulate] {len(users):,} installs, {users['verified_at'].notna().sum():,} verified accounts, "
          f"{users['activated_at'].notna().sum():,} activated users, {len(months):,} active user-months; "
          f"{int(table['within_tolerance'].sum())} of {len(table)} calibration targets met", flush=True)
    return {"calibrated": asdict(cal), "targets": t, "table": table, "truth": truth}


def load(folder=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The simulated users and months, as the analysis sees them."""
    folder = folder or config.INTERIM
    users = pd.read_csv(folder / "users.csv.gz", parse_dates=DATE_COLUMNS, keep_default_na=False,
                        na_values={c: [""] for c in DATE_COLUMNS}, dtype={"exp1_arm": str, "exp2_arm": str, "first_type": str})
    return users, pd.read_csv(folder / "months.csv.gz")


def load_truth(folder=None) -> dict:
    """The planted and calibrated values of the simulated app (data/processed/simulation.json)."""
    return json.loads(((folder or config.PROCESSED) / "simulation.json").read_text(encoding="utf-8"))


def load_latent(folder=None) -> pd.DataFrame:
    """Each reminder user's planted uplift (data/interim/latent.csv.gz): only the checks read it, never the analysis."""
    return pd.read_csv((folder or config.INTERIM) / "latent.csv.gz")
