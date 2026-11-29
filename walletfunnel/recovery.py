"""Did the analysis find what was planted? The analysis never reads truth.json; this module puts its estimates next to the planted
(or calibrated) values and asks whether each interval covers the truth. With 95% intervals about one in twenty should miss by
chance, so a few misses are expected; a miss by many standard errors would mean a mistake.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

from . import advanced, config, experiments, simulate, stats

STEP_TABLE = {"registered": "STEP1", "verified": "STEP2", "funded": "STEP3", "activated": "STEP4"}
PROVINCE_LONG = {short: long for long, short in config.PROVINCE_SHORT.items()}


def _row(group: str, quantity: str, planted: float, estimate: float, low: float, high: float, se: float, log_scale: bool = False) -> dict:
    distance = (np.log(estimate) - np.log(planted)) / se if log_scale else (estimate - planted) / se
    return {"group": group, "quantity": quantity, "planted": float(planted), "estimate": float(estimate), "ci_low": float(low),
            "ci_high": float(high), "covered": bool(low <= planted <= high), "distance_se": float(distance)}


def planted_step(truth: dict, key: str, term: str) -> float:
    """The planted log-odds coefficient of a step model term (zero for a covariate the simulation does not use at that step)."""
    table = truth["planted"][STEP_TABLE[key]]
    if term == "Intercept":
        return table["intercept"]
    if term == "Women":
        return truth["calibrated"]["step2_female"] if key == "verified" else table["female"]
    if term in table["channel"]:
        return table["channel"][term]
    return table.get("province", {}).get(PROVINCE_LONG[term], 0.0)


def planted_churn(truth: dict, term: str) -> float | None:
    """The planted churn risk ratio of a term, relative to its reference group; None for the months-since terms."""
    factors = truth["planted"]["CHURN_FACTOR"]
    if term.startswith("First: "):
        return factors["first_type"][term.removeprefix("First: ")] / factors["first_type"][list(config.FIRST_TYPE)[0]]
    if term in factors["channel"]:
        return factors["channel"][term] / factors["channel"][list(config.CHANNELS)[0]]
    if term == "Women":
        return factors["female"]
    return None


def table(results: dict, truth: dict) -> pd.DataFrame:
    rows = []
    for r in results["step_drivers"].itertuples():
        rows.append(_row("Funnel step models (log-odds)", f"{r.step}: {r.term}", planted_step(truth, r.key, r.term), r.coef,
                         r.ci_low, r.ci_high, r.se))
    for r in results["churn_drivers"].itertuples():
        planted = planted_churn(truth, r.term)
        if planted is not None:
            rows.append(_row("Churn risk ratios", r.term, planted, r.risk_ratio, r.ci_low, r.ci_high, r.se, log_scale=True))

    group = "Experiment 1: simpler CNIC check"
    primary = results["exp1_metrics"].set_index("key").loc["activated"]
    rows.append(_row(group, "Effect on activation within 30 days", truth["exp1_true_ate"], primary["diff"], primary["ci_low"],
                     primary["ci_high"], primary["se"]))
    segments = results["exp1_segments"].set_index(["dimension", "segment"])
    for name, label in (("women", "Women"), ("men", "Men")):
        s = segments.loc[("Gender", label)]
        rows.append(_row(group, f"Effect on the CNIC step for {name}", truth[f"exp1_true_cnic_lift_{name}"], s["diff"], s["ci_low"],
                         s["ci_high"], s["se"]))
    model = results["exp1_gender_model"].set_index("term")
    for term, planted, label in (("Treatment", truth["exp1_effect_logit_men"], "Log-odds effect on the CNIC step for men"),
                                 ("Treatment x Women", truth["exp1_effect_logit_women"] - truth["exp1_effect_logit_men"],
                                  "Extra log-odds effect on the CNIC step for women"),
                                 ("Women", truth["calibrated"]["step2_female"], "Women's log-odds at the CNIC step, against men's")):
        m = model.loc[term]
        rows.append(_row(group, label, planted, m["coef"], m["ci_low"], m["ci_high"], m["se"]))
    fraud = results["exp1_metrics"].set_index("key").loc["fraud"]
    for arm, rate, x, n in (("control", truth["exp1_true_fraud_control"], fraud["x0"], fraud["n0"]),
                            ("treatment", truth["exp1_true_fraud_treated"], fraud["x1"], fraud["n1"])):
        low, high = stats.wilson(x, n)
        p = x / n
        rows.append(_row(group, f"Fraud-flag rate, {arm}", rate, p, low, high, np.sqrt(rate * (1 - rate) / n)))
    rows.append(_row(group, "Rise in the fraud-flag rate", truth["exp1_true_fraud_treated"] - truth["exp1_true_fraud_control"],
                     fraud["diff"], fraud["ci_low"], fraud["ci_high"], fraud["se"]))

    group = "Experiment 2: bill-payment reminder"
    metrics = results["exp2_metrics"]
    for method, label in (("difference in means", "Effect on bill payments per user"),
                          ("CUPED (September bill payments)", "Effect on bill payments per user, CUPED")):
        m = metrics[(metrics["role"] == "primary") & (metrics["method"] == method)].iloc[0]
        rows.append(_row(group, label, truth["exp2_true_ate_bills"], m["diff"], m["ci_low"], m["ci_high"], m["se"]))
    if "adjustment" not in results:                       # a first-layer run only
        return pd.DataFrame(rows)

    group = "Second layer: follow-ups and adjustment"
    lin = results["adjustment"].set_index("estimator").loc["Regression adjustment (Lin)"]
    rows.append(_row(group, "Experiment 2: effect on bill payments, regression-adjusted", truth["exp2_true_ate_bills"], lin["diff"],
                     lin["ci_low"], lin["ci_high"], lin["se"]))
    follow = results["follow_ups"]
    churn = follow[follow["measure"] == "risk ratio"].iloc[0]
    rows.append(_row(group, "Experiment 1: monthly churn of treatment-arm users against control (risk ratio)", truth["exp1_true_churn_ratio"],
                     churn["estimate"], churn["ci_low"], churn["ci_high"], churn["se"], log_scale=True))
    for question, label in (("Experiment 2: transactions in November and December per user", "Experiment 2: effect on November-December transactions"),
                            ("Experiment 2: later transactions per extra October bill payment (instrumental variable)",
                             "Experiment 2: later transactions per extra bill payment")):
        r = follow[follow["question"] == question].iloc[0]
        rows.append(_row(group, label, truth["exp2_true_later_effect"], r["estimate"], r["ci_low"], r["ci_high"], r["se"]))

    group = "Sindh launch: difference-in-differences"
    for r in results["launch_estimates"].itertuples():
        planted = truth["launch_true_att"] if r.kind == "estimate" else truth["launch_true_placebo"]
        rows.append(_row(group, r.test, planted, r.estimate, r.ci_low, r.ci_high, r.se))
    return pd.DataFrame(rows)


def uplift_check(predictions: pd.DataFrame, latent: pd.DataFrame | None, target: float) -> tuple[pd.DataFrame, dict | None]:
    """The uplift model against each user's planted uplift: how well it ranks users, and how much of the reminder's true extra
    bill payments it keeps when only the top share are reminded, against picking at random and against knowing the truth."""
    if latent is None:
        return pd.DataFrame(), None
    p = predictions.merge(latent, on="user_id", how="left")
    true = p["exp2_true_uplift"].to_numpy()
    total = true.sum()
    learners = [c.removeprefix("predicted_") for c in p.columns if c.startswith("predicted_") and c != "predicted_uplift"]
    orders = {name: np.argsort(-p[f"predicted_{name}"].to_numpy(), kind="stable") for name in learners}
    by_truth = np.argsort(-true, kind="stable")
    rows = []
    for share in np.round(np.arange(0.05, 1.0001, 0.05), 2):
        k = int(round(share * len(p)))
        rows.append({"share": share, **{f"{name}_true_kept": true[orders[name][:k]].sum() / total for name in learners},
                     "oracle_kept": true[by_truth[:k]].sum() / total, "random_kept": share})
    curve = pd.DataFrame(rows)
    tenths = p.groupby("tenth").agg(predicted=("predicted_uplift", "mean"), true=("exp2_true_uplift", "mean")).reset_index()
    at = lambda column: float(np.interp(target, curve["share"], curve[column]))  # noqa: E731
    return curve, {"target_share": target, "oracle_kept": at("oracle_kept"), "random_kept": target,
                   **{f"spearman_{name}": float(st.spearmanr(p[f"predicted_{name}"], true)[0]) for name in learners},
                   **{f"true_kept_{name}": at(f"{name}_true_kept") for name in learners},
                   "tenth_true": tenths["true"].tolist(), "tenth_predicted": tenths["predicted"].tolist()}


REPEAT_FLAGS = {"exp1_ate": "significant", "cnic_women": "significant after Holm", "cnic_men": "significant after Holm",
                "extra_women": "gender difference significant after Holm", "fraud_rise": "guardrail passed",
                "exp2_raw": "significant", "exp2_cuped": "significant", "exp2_lin": "significant",
                "exp2_later": "significant (a false alarm)", "launch_did": "significant"}


def repeat_run(cal: dict, seed: int, n: int = config.INSTALLS) -> list[dict]:
    """The experiment results of one more simulated year: the same app and planted effects, new random draws."""
    users, months, truth = simulate.simulate(simulate.Calibrated(**cal), n, seed)
    m1 = experiments.exp1_metrics(users).set_index("key")
    design = experiments.exp1_design(users, m1.reset_index())
    seg = experiments.exp1_segments(users).set_index(["dimension", "segment"])
    tests, model = experiments.exp1_interactions(users)
    m2, _ = experiments.exp2_metrics(users, months)
    alpha = config.EXP1["alpha"]
    extra = model.set_index("term").loc["Treatment x Women"]
    out = [("exp1_ate", "Experiment 1: effect on activation within 30 days", truth["exp1_true_ate"], m1.loc["activated"],
            m1.loc["activated", "p_value"] < alpha),
           ("cnic_women", "Experiment 1: effect on the CNIC step for women", truth["exp1_true_cnic_lift_women"],
            seg.loc[("Gender", "Women")], seg.loc[("Gender", "Women"), "p_holm"] < alpha),
           ("cnic_men", "Experiment 1: effect on the CNIC step for men", truth["exp1_true_cnic_lift_men"], seg.loc[("Gender", "Men")],
            seg.loc[("Gender", "Men"), "p_holm"] < alpha),
           ("extra_women", "Experiment 1: extra log-odds effect on the CNIC step for women",
            truth["exp1_effect_logit_women"] - truth["exp1_effect_logit_men"],
            extra.rename({"coef": "diff"}), tests.set_index("dimension").loc["Gender", "p_holm"] < alpha),
           ("fraud_rise", "Experiment 1: rise in the fraud-flag rate", truth["exp1_true_fraud_treated"] - truth["exp1_true_fraud_control"],
            m1.loc["fraud"], design["fraud_passes"])]
    for key, method in (("exp2_raw", "difference in means"), ("exp2_cuped", "CUPED (September bill payments)")):
        m = m2[(m2["role"] == "primary") & (m2["method"] == method)].iloc[0]
        out.append((key, f"Experiment 2: effect on bill payments per user ({'CUPED' if 'CUPED' in method else 'raw'})",
                    truth["exp2_true_ate_bills"], m, m["p_value"] < alpha))
    f = advanced.exp2_frame(users, months)
    lin = advanced.adjustment(f).set_index("estimator").loc["Regression adjustment (Lin)"]
    out.append(("exp2_lin", "Experiment 2: effect on bill payments per user (regression-adjusted)", truth["exp2_true_ate_bills"], lin,
                lin["p_value"] < alpha))
    treated = f["treated"].to_numpy()
    later = stats.welch(f.loc[treated, "later_transactions"], f.loc[~treated, "later_transactions"])
    out.append(("exp2_later", "Experiment 2: effect on November-December transactions", truth["exp2_true_later_effect"], later,
                later["p_value"] < alpha))
    did = advanced.did_estimate(users)
    out.append(("launch_did", "Sindh launch: effect on first cash-in (difference-in-differences)", truth["launch_true_att"], did,
                did["p_value"] < alpha))
    return [{"seed": seed, "key": key, "quantity": label, "planted": float(planted), "estimate": float(r["diff"]),
             "se": float(r["se"]), "ci_low": float(r["ci_low"]), "ci_high": float(r["ci_high"]),
             "covered": bool(r["ci_low"] <= planted <= r["ci_high"]), "flag": bool(flag)} for key, label, planted, r, flag in out]


def repeats(cal: dict, runs: int = config.REPEATS["runs"], first_seed: int = config.REPEATS["first_seed"],
            n: int = config.INSTALLS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The experiment analysis on `runs` more simulated years, and per quantity: the average estimate, its spread across runs,
    the average standard error the analysis reported, how often the interval covered the truth, and how often the effect was
    found (the power the design really had)."""
    rows = pd.DataFrame([row for seed in range(first_seed, first_seed + runs) for row in repeat_run(cal, seed, n)])
    summary_rows = []
    for key, part in rows.groupby("key", sort=False):
        summary_rows.append({"key": key, "quantity": part["quantity"].iloc[0], "runs": len(part), "planted": part["planted"].mean(),
                             "estimate_mean": part["estimate"].mean(), "estimate_sd": part["estimate"].std(ddof=1),
                             "se_mean": part["se"].mean(), "coverage": part["covered"].mean(), "flag": REPEAT_FLAGS[key],
                             "flag_share": part["flag"].mean()})
    return rows, pd.DataFrame(summary_rows)


def summary(recovered: pd.DataFrame) -> dict:
    by_group = recovered.groupby("group", sort=False)["covered"].agg(["sum", "count"])
    misses = recovered[~recovered["covered"]]
    return {"quantities": int(len(recovered)), "covered": int(recovered["covered"].sum()),
            "share_covered": float(recovered["covered"].mean()), "max_abs_distance_se": float(recovered["distance_se"].abs().max()),
            "by_group": {g: {"covered": int(r["sum"]), "quantities": int(r["count"])} for g, r in by_group.iterrows()},
            "misses": [{"quantity": f"{r.group} - {r.quantity}", "planted": r.planted, "estimate": r.estimate,
                        "distance_se": r.distance_se} for r in misses.itertuples()]}
