"""Run the whole analysis on the simulated app and write every table to data/processed, with summary.json holding the numbers the
documents and the dashboard quote. The last step, and only that one, compares the results with the planted truth."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import advanced, config, experiments, funnel, recovery, retention, simulate, stats

RETENTION_MONTHS = (1, 3, 6)          # survival is quoted this many months after the first transaction
VALUE_MONTH = 3                       # channels are compared on users still active this many months after their first transaction


def channel_value(segments: pd.DataFrame, curves: pd.DataFrame) -> pd.DataFrame:
    """Per 100 installs from each channel: how many make a first transaction within 30 days and are still using the wallet
    VALUE_MONTH months later. The interval combines the two on the log scale (they come from different users' outcomes, treated
    as independent)."""
    z = stats.z_value()
    rows = []
    for channel in config.CHANNELS:
        seg = segments[(segments["dimension"] == "Channel") & (segments["segment"] == channel)].iloc[0]
        a, n = float(seg["activated"]), int(seg["installs"])
        s = retention.survival_at(curves, "Channel", channel, VALUE_MONTH)
        se_log = np.sqrt((1 - a) / (n * a) + retention.survival_at(curves, "Channel", channel, VALUE_MONTH, "se_log") ** 2)
        rows.append({"channel": channel, "installs": n, "activated": a, "still_active": s, "per_100": 100 * a * s,
                     "per_100_low": 100 * a * s * np.exp(-z * se_log), "per_100_high": 100 * a * s * np.exp(z * se_log)})
    return pd.DataFrame(rows)


def tables(users: pd.DataFrame, months: pd.DataFrame) -> tuple[dict, dict]:
    """Every result table, and the experiment designs (dicts)."""
    usual = funnel.as_usual(users)
    t = {"funnel_overall": funnel.overall(usual), "funnel_segments": funnel.segments(usual), "funnel_monthly": funnel.monthly(usual),
         "daily_installs": funnel.daily(users), "gender_gap": funnel.gender_gap(usual), "time_to_step": funnel.time_to_step(usual),
         "days_to_activation": funnel.days_to_activation(usual), "step_drivers": funnel.drivers(users)}
    spell = retention.spells(users, months)
    t.update(mau=retention.mau(users, months), retention_cohorts=retention.cohorts(users, months), survival=retention.survival(spell),
             churn_drivers=retention.drivers(spell), usage=retention.usage(months))
    t["channel_value"] = channel_value(t["funnel_segments"], t["survival"])
    t["exp1_metrics"] = experiments.exp1_metrics(users)
    design1 = experiments.exp1_design(users, t["exp1_metrics"])
    t["exp1_segments"] = experiments.exp1_segments(users)
    t["exp1_interactions"], t["exp1_gender_model"] = experiments.exp1_interactions(users)
    t["exp2_metrics"], design2 = experiments.exp2_metrics(users, months)
    t["peeking"], peek = experiments.peeking(design1["baseline"], int(round(design1["per_arm"] / design1["days"])),
                                             design1["days"], design1["mde"])
    return t, {"exp1": design1, "exp2": design2, "peeking": peek, "spells": len(spell)}


def exp1_decision(design: dict, primary: pd.Series, fraud: pd.Series) -> str:
    if design["srm_p"] < 0.001:
        return "stop: the split is broken"
    if primary["ci_low"] <= 0:
        return "do not ship: no clear lift"
    if fraud["ci_low"] > design["fraud_margin"]:
        return "do not ship: fraud rises past the margin"
    return "ship" if design["fraud_passes"] else "ship with a fraud watch"


def build_summary(users: pd.DataFrame, months: pd.DataFrame, t: dict, designs: dict, calibration: pd.DataFrame) -> dict:
    usual = funnel.as_usual(users)
    f = t["funnel_overall"].set_index("key")
    steps = t["funnel_overall"].iloc[1:]
    worst = steps.loc[steps["lost"].idxmax()]
    gap = t["gender_gap"][t["gender_gap"]["key"] != "all"].sort_values("share_of_gap", ascending=False)
    seg = t["funnel_segments"]
    channels = seg[seg["dimension"] == "Channel"].sort_values("activated")
    provinces = seg[(seg["dimension"] == "Province") & ~seg["small"]].sort_values("activated")
    time = t["time_to_step"].set_index("key")
    curves = t["survival"]
    first = {g: {f"s{m}": retention.survival_at(curves, "First transaction", g, m) for m in RETENTION_MONTHS} for g in config.FIRST_TYPE}
    by_first = sorted(first, key=lambda g: first[g]["s3"])
    churn = t["churn_drivers"].set_index("term")
    value = t["channel_value"].sort_values("per_100")
    m1 = t["exp1_metrics"].set_index("key")
    primary, fraud = m1.loc["activated"], m1.loc["fraud"]
    seg1 = t["exp1_segments"].set_index(["dimension", "segment"])
    inter = t["exp1_interactions"].set_index("dimension")
    gender_model = t["exp1_gender_model"].set_index("term")
    m2 = t["exp2_metrics"]
    raw = m2[(m2["role"] == "primary") & (m2["method"] == "difference in means")].iloc[0]
    cup = m2[(m2["role"] == "primary") & (m2["method"].str.startswith("CUPED"))].iloc[0]
    other = m2[m2["metric"].str.startswith("Non-bill")].iloc[0]
    payers = m2[m2["metric"].str.startswith("Paid at least")].iloc[0]
    mau = t["mau"].set_index("month")
    peek = t["peeking"].set_index("looks")["false_positive_rate"]
    return {
        "data": {"installs": int(len(users)), "complete_installs": int(len(funnel.complete(users))), "usual_installs": int(len(usual)),
                 "verified": int(users["verified_at"].notna().sum()), "activated": int(users["activated_at"].notna().sum()),
                 "active_user_months": int(len(months)), "transactions": int(months["transactions"].sum()),
                 "start": config.START, "end": config.END, "spells": designs["spells"]},
        "calibration": {"targets": int(len(calibration)), "met": int(calibration["within_tolerance"].sum()),
                        **{r.target: {"real": r.real, "simulated": r.simulated} for r in calibration.itertuples()}},
        "funnel": {**{f"{k}_share": float(f.loc[k, "share"]) for k in config.STEP_KEYS[1:]},
                   **{f"{k}_step": float(f.loc[k, "step_conversion"]) for k in config.STEP_KEYS[1:]},
                   "activated_low": float(f.loc["activated", "share_low"]), "activated_high": float(f.loc["activated", "share_high"]),
                   "biggest_loss_step": worst["step"], "biggest_loss_users": int(worst["lost"]),
                   "biggest_loss_share": float(worst["lost"] / f.loc["installed", "users"]),
                   "median_hours_to_activation": float(time.loc["activated", "median_hours_from_install"]),
                   "same_day_activation": float(time.loc["activated", "same_day_share"]),
                   "longest_wait_step": time["median_hours_from_step_before"].idxmax(),
                   "longest_wait_hours": float(time["median_hours_from_step_before"].max())},
        "gender": {"activation_women": float(t["gender_gap"].iloc[-1]["women_rate"]),
                   "activation_men": float(t["gender_gap"].iloc[-1]["men_rate"]), "ratio": float(t["gender_gap"].iloc[-1]["ratio"]),
                   "steps": [{"step": r.step, "ratio": r.ratio, "share_of_gap": r.share_of_gap} for r in gap.itertuples()]},
        "segments": {"best_channel": channels.iloc[-1]["segment"], "best_channel_activation": float(channels.iloc[-1]["activated"]),
                     "worst_channel": channels.iloc[0]["segment"], "worst_channel_activation": float(channels.iloc[0]["activated"]),
                     "lowest_province": provinces.iloc[0]["segment"], "lowest_province_activation": float(provinces.iloc[0]["activated"]),
                     "highest_province": provinces.iloc[-1]["segment"],
                     "highest_province_activation": float(provinces.iloc[-1]["activated"]),
                     "small_segments": seg.loc[seg["small"], "segment"].tolist()},
        "retention": {**{f"s{m}": retention.survival_at(curves, "All users", "All users", m) for m in RETENTION_MONTHS},
                      "by_first_type": first, "best_first_type": by_first[-1], "worst_first_type": by_first[0],
                      "mau_december": int(mau.loc[12, "active_users"]), "returning_december": int(mau.loc[12, "returning_users"]),
                      "transactions_per_active_user": float(months["transactions"].mean())},
        "churn_drivers": {r: {"risk_ratio": float(churn.loc[r, "risk_ratio"]), "ci_low": float(churn.loc[r, "ci_low"]),
                              "ci_high": float(churn.loc[r, "ci_high"]), "p_value": float(churn.loc[r, "p_value"])}
                          for r in churn.index if r != "Intercept"},
        "channel_value": {"best": value.iloc[-1]["channel"], "best_per_100": float(value.iloc[-1]["per_100"]),
                          "worst": value.iloc[0]["channel"], "worst_per_100": float(value.iloc[0]["per_100"]),
                          "rows": {r.channel: {"activated": r.activated, "still_active": r.still_active, "per_100": r.per_100}
                                   for r in t["channel_value"].itertuples()}},
        "exp1": {**designs["exp1"],
                 "control_rate": float(primary["p0"]), "treatment_rate": float(primary["p1"]), "diff": float(primary["diff"]),
                 "ci_low": float(primary["ci_low"]), "ci_high": float(primary["ci_high"]), "p_value": float(primary["p_value"]),
                 "relative": float(primary["relative"]), "relative_low": float(primary["relative_low"]),
                 "relative_high": float(primary["relative_high"]),
                 "verified_diff": float(m1.loc["verified", "diff"]), "verified_relative": float(m1.loc["verified", "relative"]),
                 "fraud_control": float(fraud["p0"]), "fraud_treatment": float(fraud["p1"]), "fraud_diff": float(fraud["diff"]),
                 "fraud_ci_low": float(fraud["ci_low"]), "fraud_ci_high": float(fraud["ci_high"]), "fraud_p": float(fraud["p_value"]),
                 "cnic_lift_women": float(seg1.loc[("Gender", "Women"), "diff"]),
                 "cnic_lift_men": float(seg1.loc[("Gender", "Men"), "diff"]),
                 "cnic_lift_women_holm": float(seg1.loc[("Gender", "Women"), "p_holm"]),
                 "segments_significant": int((t["exp1_segments"]["p_holm"] < config.EXP1["alpha"]).sum()),
                 "segments_tested": int(len(t["exp1_segments"])),
                 "interaction_gender_p": float(inter.loc["Gender", "p_value"]), "interaction_gender_holm": float(inter.loc["Gender", "p_holm"]),
                 "interaction_channel_holm": float(inter.loc["Channel", "p_holm"]),
                 "interaction_province_holm": float(inter.loc["Province", "p_holm"]),
                 "extra_log_odds_women": float(gender_model.loc["Treatment x Women", "coef"]),
                 "log_odds_men": float(gender_model.loc["Treatment", "coef"]),
                 "extra_activations_per_10k": float(primary["diff"] * 10_000),
                 "extra_activations_per_10k_low": float(primary["ci_low"] * 10_000),
                 "extra_activations_per_10k_high": float(primary["ci_high"] * 10_000),
                 "decision": exp1_decision(designs["exp1"], primary, fraud)},
        "exp2": {**designs["exp2"], "control_mean": float(raw["mean0"]), "treatment_mean": float(raw["mean1"]),
                 "raw_diff": float(raw["diff"]), "raw_ci_low": float(raw["ci_low"]), "raw_ci_high": float(raw["ci_high"]),
                 "raw_p": float(raw["p_value"]), "raw_relative": float(raw["relative"]),
                 "cuped_diff": float(cup["diff"]), "cuped_ci_low": float(cup["ci_low"]), "cuped_ci_high": float(cup["ci_high"]),
                 "cuped_p": float(cup["p_value"]), "cuped_relative": float(cup["relative"]),
                 "ci_width_ratio": float((cup["ci_high"] - cup["ci_low"]) / (raw["ci_high"] - raw["ci_low"])),
                 "other_diff": float(other["diff"]), "other_ci_low": float(other["ci_low"]), "other_ci_high": float(other["ci_high"]),
                 "payers_control": float(payers["mean0"]), "payers_treatment": float(payers["mean1"]),
                 "decision": "roll out" if cup["ci_low"] > 0 else "no clear effect"},
        "peeking": {**designs["peeking"], "false_positive_rate": {int(k): float(v) for k, v in peek.items()}},
    }


def run(users: pd.DataFrame | None = None, months: pd.DataFrame | None = None, folder=None, interim=None,
        repeat_runs: int = config.REPEATS["runs"]) -> dict:
    """Read the simulated app, write every table and summary.json to data/processed, and return the summary. Last, and apart
    from the analysis, compare it with the planted truth, and repeat the experiment analysis on repeat_runs more simulated years."""
    if users is None or months is None:
        users, months = simulate.load(interim)
    folder = folder or config.PROCESSED
    folder.mkdir(parents=True, exist_ok=True)
    t, designs = tables(users, months)
    second, summary_second, predictions = advanced.tables(users, months, designs["exp1"])
    t.update(second)
    calibration = pd.read_csv(folder / "calibration.csv")
    summary = build_summary(users, months, t, designs, calibration)
    summary["advanced"] = summary_second
    truth = simulate.load_truth(folder)
    t["truth_recovery"] = recovery.table(t, truth)
    summary["recovery"] = recovery.summary(t["truth_recovery"])
    latent_file = (interim or config.INTERIM) / "latent.csv.gz"
    latent = simulate.load_latent(interim) if latent_file.exists() else None
    curve, summary["uplift_check"] = recovery.uplift_check(predictions, latent, config.UPLIFT["target_share"])
    if not curve.empty:
        t["uplift_check"] = curve
    t["repeat_runs"], t["repeat_summary"] = recovery.repeats(truth["calibrated"], runs=repeat_runs, n=truth["n_installs"])
    summary["repeats"] = {r.key: {"quantity": r.quantity, "runs": r.runs, "planted": r.planted, "estimate_mean": r.estimate_mean,
                                  "estimate_sd": r.estimate_sd, "se_mean": r.se_mean, "coverage": r.coverage, "flag": r.flag,
                                  "flag_share": r.flag_share} for r in t["repeat_summary"].itertuples()}
    for name, frame in t.items():
        frame.to_csv(folder / f"{name}.csv", index=False, lineterminator="\n", float_format="%.6g")
    (folder / "summary.json").write_text(json.dumps(summary, indent=1, default=_plain) + "\n", encoding="utf-8", newline="\n")
    r = summary["recovery"]
    print(f"[analyze] {len(t)} tables; the analysis covered {r['covered']} of {r['quantities']} planted values; "
          f"experiments repeated on {repeat_runs} more simulated years", flush=True)
    return summary


def _plain(value):
    """numpy numbers and booleans to plain JSON."""
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    raise TypeError(f"cannot write {type(value)} to JSON")
