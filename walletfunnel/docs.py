"""Write README.md and the documents in docs/ from templates and the results, so a number in the text cannot drift from the data.
Edit the templates in walletfunnel/templates/docs, not the output.

A placeholder is {{name}} or {{name:format}} (a Python format such as .1f or ,.0f). A name with no value is an error.
Every sentence that depends on what the data show is built here from the results, never typed in a template; the dashboard
shows the same sentences.
"""

from __future__ import annotations

import json
import re

import pandas as pd

from . import config

TEMPLATE_DIR = config.TEMPLATES / "docs"
PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*(?::([^{}]+?))?\s*\}\}")
ALPHA = config.EXP1["alpha"]
STEP_PROSE = {"Registered": "registration", "CNIC verified": "the CNIC check", "First cash-in": "the first cash-in",
              "First transaction": "the first transaction"}
FIRST_PROSE = {"P2P transfer": "a P2P transfer", "Mobile top-up": "a mobile top-up", "Bill payment": "a bill payment",
               "Merchant payment": "a merchant payment"}
TYPE_PROSE = {"P2P transfer": "P2P transfer", "Mobile top-up": "mobile top-up", "Bill payment": "bill payment",
              "Merchant payment": "merchant payment", "Cash-out": "cash-out"}
DELAY_PROSE = {"registered": "registering", "verified": "CNIC verification", "funded": "first cash-in", "activated": "first transaction"}
WAIT_PROSE = {"registered": "registering", "verified": "CNIC verification", "funded": "the first cash-in", "activated": "the first transaction"}


def outputs() -> dict:
    return {"readme.md": config.ROOT / "README.md", "memo.md": config.DOCS / "recommendation_memo.md",
            "methodology.md": config.DOCS / "methodology.md", "simulation.md": config.DOCS / "simulation_and_data.md"}


def render(template: str, values: dict) -> str:
    def fill(m: re.Match) -> str:
        name, fmt = m.group(1), m.group(2)
        if name not in values:
            raise KeyError(f"template uses {name!r}, which has no value")
        return format(values[name], fmt) if fmt else str(values[name])
    return PLACEHOLDER.sub(fill, template)


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------
def _table(headers: list[str], rows: list[list], align: str) -> str:
    rule = ["---:" if a == "r" else "---" for a in align]
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(rule) + " |"]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def _join(items) -> str:
    items = list(items)
    if not items:
        return "none"
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _pts(x: float, digits: int = 1) -> str:
    """A difference in shares, in signed percentage points: 0.0298 -> +3.0."""
    return f"{x * 100:+.{digits}f}"


def _p(p: float) -> str:
    """A p-value as a reader wants it."""
    return "< 0.001" if p < 0.001 else f"= {p:.3f}" if p < 0.01 else f"= {p:.2f}"


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(config.PROCESSED / name)


def summary() -> dict:
    return json.loads((config.PROCESSED / "summary.json").read_text(encoding="utf-8"))


def truth() -> dict:
    """The planted values, as recorded when the app was simulated (data/processed/simulation.json)."""
    from .simulate import load_truth
    return load_truth(config.PROCESSED)


# ---------------------------------------------------------------------------
# The sentences that follow the numbers (shared with the dashboard)
# ---------------------------------------------------------------------------
def statements(s: dict) -> dict:
    f, d, g, e1, e2, k = s["funnel"], s["data"], s["gender"], s["exp1"], s["exp2"], s["peeking"]
    out = {}
    out["funnel"] = (f"Of {d['usual_installs']:,} installs up to 1 December, {f['activated_share']:.1%} made a first transaction "
                     f"within 30 days. The biggest loss is at {STEP_PROSE[f['biggest_loss_step']]}: {f['biggest_loss_users']:,} people, "
                     f"{f['biggest_loss_share']:.0%} of all installs, got to the step before it and went no further. A first "
                     f"transaction comes a median of {f['median_hours_to_activation'] / 24:.1f} days after install; the longest "
                     f"wait is before {WAIT_PROSE[f['longest_wait_step']]} (a median of {f['longest_wait_hours'] / 24:.1f} days).")

    first, second = g["steps"][0], g["steps"][1]
    if first["share_of_gap"] >= 0.6:
        where = f"Most of the gap opens at {STEP_PROSE[first['step']]} ({first['share_of_gap']:.0%} of it)."
    elif first["share_of_gap"] + second["share_of_gap"] >= 0.6:
        where = (f"Most of the gap opens at two steps: {STEP_PROSE[first['step']]} ({first['share_of_gap']:.0%} of it) and "
                 f"{STEP_PROSE[second['step']]} ({second['share_of_gap']:.0%}).")
    else:
        where = f"The gap builds up across the steps; the largest part is at {STEP_PROSE[first['step']]} ({first['share_of_gap']:.0%})."
    out["gender"] = (f"Women made a first transaction {g['ratio']:.2f} times as often as men ({g['activation_women']:.1%} against "
                     f"{g['activation_men']:.1%}). {where}")

    seg, v, churn = s["segments"], s["channel_value"], s["churn_drivers"]
    text = (f"{seg['best_channel']} installs reach a first transaction most often ({seg['best_channel_activation']:.0%}) and "
            f"{seg['worst_channel']} installs least often ({seg['worst_channel_activation']:.0%}).")
    if v["best"] == seg["best_channel"]:
        text += (f" Counting only users still active three months after their first transaction, {v['best']} keeps the lead: "
                 f"{v['best_per_100']:.0f} per 100 installs, against {v['worst_per_100']:.0f} for {v['worst']}")
        rr = churn.get(v["best"])
        text += (f", even though its users leave faster afterwards (a monthly churn {rr['risk_ratio']:.2f} times that of organic "
                 f"users)." if rr and rr["ci_low"] > 1 else ".")
    else:
        text += (f" Counting only users still active three months after their first transaction, the order changes: {v['best']} "
                 f"gives the most ({v['best_per_100']:.0f} per 100 installs) and {v['worst']} the fewest ({v['worst_per_100']:.0f}).")
    out["channels"] = text

    r = s["retention"]
    best, worst = r["best_first_type"], r["worst_first_type"]
    out["retention"] = (f"{r['s3']:.0%} of new users are still using the wallet three months after their first transaction and "
                        f"{r['s6']:.0%} after six. Users whose first transaction was {FIRST_PROSE[best]} stay longest "
                        f"({r['by_first_type'][best]['s6']:.0%} at six months); those who began with {FIRST_PROSE[worst]} leave "
                        f"fastest ({r['by_first_type'][worst]['s6']:.0%}).")
    found = []
    for term, label in (("First: Bill payment", "users who began with a bill payment"), ("First: Mobile top-up", "a top-up"),
                        ("First: Merchant payment", "a merchant payment"), ("Paid social", "paid-social users"),
                        ("Referral", "referred users"), ("Agent-assisted", "users who signed up with an agent"), ("Women", "women")):
        c = churn[term]
        if c["p_value"] < ALPHA:
            found.append(f"{c['risk_ratio']:.2f} times as high for {label}" if not found else f"{c['risk_ratio']:.2f} for {label}")
    out["churn"] = ("Against a man who came in organically and began with a P2P transfer, the monthly chance of leaving is "
                    f"{_join(found)}. These are associations: the model cannot say that steering new users to a bill payment "
                    "would keep them." if found else
                    "No user characteristic in the model goes with a clearly different chance of leaving.")

    if e1["ci_low"] > 0:
        out["exp1"] = (f"The simpler CNIC check raised first transactions within 30 days of install from {e1['control_rate']:.1%} to "
                       f"{e1['treatment_rate']:.1%}: {_pts(e1['diff'])} percentage points (95% CI {_pts(e1['ci_low'])} to "
                       f"{_pts(e1['ci_high'])}; p {_p(e1['p_value'])}), about {e1['extra_activations_per_10k']:,.0f} more first "
                       f"transactions per 10,000 installs. The lift starts where the change acts: CNIC verification rose by "
                       f"{_pts(e1['verified_diff'])} points.")
    else:
        out["exp1"] = (f"The simpler CNIC check did not clearly change first transactions within 30 days ({_pts(e1['diff'])} points, "
                       f"95% CI {_pts(e1['ci_low'])} to {_pts(e1['ci_high'])}).")
    fraud = (f"Accounts flagged for fraud went from {e1['fraud_control']:.2%} to {e1['fraud_treatment']:.2%} "
             f"({_pts(e1['fraud_diff'], 2)} points, 95% CI {_pts(e1['fraud_ci_low'], 2)} to {_pts(e1['fraud_ci_high'], 2)}). ")
    margin = f"{e1['fraud_margin'] * 100:.1f}"
    if e1["fraud_passes"]:
        fraud += f"The one-sided upper bound, {_pts(e1['fraud_upper'], 2)} points, is inside the {margin}-point margin, so the guardrail passes."
    else:
        fraud += (f"The one-sided upper bound, {_pts(e1['fraud_upper'], 2)} points, is above the {margin}-point margin the team set, so "
                  f"the test cannot rule out a rise bigger than it accepts. It was too small to settle this: it had "
                  f"{e1['fraud_verified_per_arm']:,.0f} verified accounts per arm, where about {e1['fraud_needed_if_no_rise']:,} would "
                  f"pass with 80% probability if the change added no fraud")
        fraud += (f", and about {e1['fraud_needed_if_rise_seen']:,} if it adds as much as this test saw." if e1["fraud_needed_if_rise_seen"]
                  else ".")
    out["fraud"] = fraud
    het = (f"On the CNIC step itself the change helped women by {_pts(e1['cnic_lift_women'])} points and men by "
           f"{_pts(e1['cnic_lift_men'])}. ")
    if e1["interaction_gender_holm"] < ALPHA:
        het += "The gap between those effects is significant after correcting for the three dimensions tested."
    else:
        het += (f"The gap between those effects is not significant once the three dimensions tested (gender, channel and province) "
                f"are corrected for (Holm p = {e1['interaction_gender_holm']:.2f}), so this test alone cannot show that the change "
                f"helps women more.")
    out["exp1_gender"] = het

    moved = ("did not move clearly" if e2["other_ci_low"] <= 0 <= e2["other_ci_high"] else
             "fell" if e2["other_ci_high"] < 0 else "rose")
    out["exp2"] = (f"The reminder raised bill payments in October from {e2['control_mean']:.2f} to {e2['treatment_mean']:.2f} per user "
                   f"({e2['raw_relative']:+.0%}). Adjusting for each user's September bill payments (CUPED) gives "
                   f"{e2['cuped_diff']:+.2f} per user (95% CI {e2['cuped_ci_low']:+.2f} to {e2['cuped_ci_high']:+.2f}; "
                   f"{e2['cuped_relative']:+.0%}), with an interval {1 - e2['ci_width_ratio']:.0%} narrower than the raw comparison's "
                   f"({e2['raw_ci_low']:+.2f} to {e2['raw_ci_high']:+.2f}). Other transactions {moved} "
                   f"({e2['other_diff']:+.2f} per user, 95% CI {e2['other_ci_low']:+.2f} to {e2['other_ci_high']:+.2f}).")

    fpr = k["false_positive_rate"]
    out["peeking"] = (f"In {k['simulations']:,} simulated A/A tests the size of experiment 1, checking the result every day and stopping "
                      f"at the first p < 0.05 declared a winner {fpr['61']:.0%} of the time instead of 5%; weekly checks gave "
                      f"{fpr['9']:.0%}. A constant boundary of |z| > {k['boundary']:.2f} brings daily checking back to "
                      f"{k['fresh_false_positive_rate']:.1%}, at a price: a real lift of {k['lift'] * 100:.1f} points is then found "
                      f"{k['power_boundary']:.0%} of the time, against {k['power_fixed']:.0%} with one look at the end.")

    rec, rep = s["recovery"], s["repeats"]
    missed = [f"{q['quantities'] - q['covered']} of the {q['quantities']} {GROUP_PROSE[g]}" for g, q in rec["by_group"].items()
              if q["covered"] < q["quantities"]]
    out["checks"] = (f"Every effect in the simulation was planted, so the analysis can be marked. Its 95% intervals covered "
                     f"{rec['covered']} of the {rec['quantities']} planted values ({rec['share_covered']:.0%}), close to the 95% that "
                     f"chance allows." + (f" The misses are {_join(missed)}, none more than {rec['max_abs_distance_se']:.1f} standard "
                                          f"errors out." if missed else ""))
    main = [rep[key]["flag_share"] for key in ("exp1_ate", "exp2_raw", "exp2_cuped")]
    found = ("The main effects were found in every year" if min(main) == 1 else
             f"The main effects were found in {min(main):.0%} to {max(main):.0%} of the years")
    women = rep["extra_women"]["flag_share"]
    this_year = "which this project's year missed" if e1["interaction_gender_holm"] >= ALPHA else "which this project's year found"
    out["repeats"] = (f"Repeating both experiments on {rep['exp1_ate']['runs']} more simulated years shows how far one test can be "
                      f"trusted. {found}. The women's extra effect on the CNIC step, {this_year}, was found in {women:.0%} of them, "
                      f"and the fraud guardrail passed in {rep['fraud_rise']['flag_share']:.0%} although the planted rise "
                      f"({rep['fraud_rise']['planted'] * 100:.1f} points) is inside the margin"
                      + (": the design was underpowered for both." if women < 0.9 and rep["fraud_rise"]["flag_share"] < 0.8 else "."))
    if "launch_did" in rep:
        out["repeats"] += (f" The second layer held up too: the Sindh difference-in-differences interval covered the planted effect in "
                           f"{rep['launch_did']['coverage']:.0%} of the years, and the reminder's effect on November and December, which "
                           f"is zero, came out significant in {rep['exp2_later']['flag_share']:.0%} of them, the false-alarm rate a 5% test "
                           f"should have.")
    out.update(second_layer(s))
    out["recommendations"] = recommendations(s)
    return out


GROUP_PROSE = {"Funnel step models (log-odds)": "funnel-model coefficients", "Churn risk ratios": "churn risk ratios",
               "Experiment 1: simpler CNIC check": "experiment-1 quantities", "Experiment 2: bill-payment reminder": "experiment-2 effects",
               "Second layer: follow-ups and adjustment": "second-layer follow-ups",
               "Sindh launch: difference-in-differences": "Sindh launch estimates"}
LEARNER_PROSE = {"proportional": "the model in which the reminder multiplies each user's usual bill payments",
                 "two_models": "the two-model approach (one model per arm)"}


def _day(iso: str) -> str:
    d = pd.Timestamp(iso)
    return f"{d.day} {d:%B}"


def second_layer(s: dict) -> dict:
    """The sentences of the second layer, chosen from its results."""
    a = s.get("advanced")
    if not a:
        return {}
    out = {}
    rp, sd = a["replay"], a["sequential_design"]
    replay_intro = f"In a replay of experiment 1 as its 30-day results arrived ({_day(rp['first_day'])} to {_day(rp['last_day'])})"
    naive = (f"{replay_intro}, a team stopping at the first p < 0.05 would have stopped on {_day(rp['naive_first'])}, "
             f"{rp['naive_days_early']} days early, by a rule that in simulation declares a winner in {sd['naive_false_alarms']:.0%} of "
             f"tests with no real difference. " if rp["naive_first"] else f"{replay_intro}, no day showed p < 0.05 before the end. ")
    obf = (f"Weekly O'Brien-Fleming boundaries were crossed on {_day(rp['obf_first'])}, {rp['obf_days_early']} days before the last "
           f"results came in" if rp["obf_first"] else "Weekly O'Brien-Fleming boundaries were never crossed before the last results came in")
    valid = (f"the always-valid p-value fell below 0.05 on {_day(rp['always_valid_first'])}" if rp["always_valid_first"]
             else "the always-valid p-value never fell below 0.05")
    out["sequential"] = (f"{naive}{obf}, and "
                         f"{valid}. In {sd['simulations']:,} simulated tests of this size, weekly O'Brien-Fleming looks kept false alarms "
                         f"at {sd['obf_false_alarms']:.0%} and found a lift of the planned size {sd['obf_power']:.0%} of the time, close to "
                         f"one look at the end ({sd['fixed_power']:.0%}); the always-valid p-value is stricter "
                         f"({sd['msprt_false_alarms']:.0%} false alarms, {sd['msprt_power']:.0%} power) but may be checked at any time.")
    b = a["bayes"]
    margin = config.EXP1["fraud_margin"] * 100
    weigh = (f" Weighing the two, shipping pays in expectation as long as a fraud flag costs less than about {b['breakeven_cost']:.0f} first "
             f"transactions." if b["breakeven_cost"] else " Fraud flags did not rise on average, so shipping pays whatever a flag costs.")
    out["bayes"] = (f"With flat priors, the chance that the simpler check raises first transactions is {b['p_better']:.2%} (95% credible "
                    f"interval {_pts(b['lift_low'])} to {_pts(b['lift_high'])} points), and the chance that fraud flags rose by more than "
                    f"the {margin:.1f}-point margin is {b['p_rise_over_margin']:.0%}.{weigh}")
    u = a["uplift"]
    chosen = u["chosen"]
    other = "two_models" if chosen == "proportional" else "proportional"
    kept_chosen, kept_other = u[f"observed_kept_{chosen}"], u[f"observed_kept_{other}"]
    out["uplift"] = (f"Two uplift models were fitted on half of the reminder's users and judged on the other half. "
                     f"{LEARNER_PROSE[chosen][0].upper()}{LEARNER_PROSE[chosen][1:]} did better: reminding the top {u['target_share']:.0%} "
                     f"of users by its prediction kept an estimated {kept_chosen:.0%} of the extra bill payments, against {kept_other:.0%} "
                     f"for {LEARNER_PROSE[other]}. Held-out estimates like these are noisy, and picking the better of two flatters the "
                     f"winner.")
    c = s.get("uplift_check")
    if c:
        true_chosen = c[f"true_kept_{chosen}"]
        verdict = (f"The held-out estimate of {kept_chosen:.0%} was optimistic." if kept_chosen > true_chosen + 0.05 else
                   "The held-out estimate was close.")
        out["uplift_truth"] = (f"Checked against each user's planted uplift, reminding the top {c['target_share']:.0%} by the proportional "
                               f"model keeps {c['true_kept_proportional']:.0%} of the true extra bill payments and by the two-model "
                               f"approach {c['true_kept_two_models']:.0%}, against {c['oracle_kept']:.0%} with perfect knowledge and "
                               f"{c['random_kept']:.0%} at random (rank correlations with the truth: {c['spearman_proportional']:.2f} and "
                               f"{c['spearman_two_models']:.2f}). {verdict}")
    adj, p = a["adjustment"], a["per_transaction"]
    out["adjustment"] = (f"Regression adjustment on everything known before the split (Lin's estimator) cut the variance of the reminder's "
                         f"estimated effect by {adj['lin_variance_reduction']:.0%}, against {adj['cuped_variance_reduction']:.0%} for "
                         f"CUPED on September's bill payments alone: the same precision as {adj['lin_equivalent_users']:.2f} times the "
                         f"users ({adj['lin_diff']:+.3f} bill payments per user, 95% CI {adj['lin_low']:+.3f} to {adj['lin_high']:+.3f}).")
    out["per_transaction"] = (f"Counting each October transaction as an independent observation makes the standard error of the share of "
                              f"transactions that are bill payments {p['naive_too_small']:.1f} times too small ({p['naive_se'] * 100:.2f} "
                              f"points, against {p['delta_se'] * 100:.2f} with the delta method and {p['shuffle_se'] * 100:.2f} from 2,000 "
                              f"re-randomisations of the arms): users were randomised, so users are the units.")
    fu = a["follow_ups"]
    faster = ("leave no faster than the others" if fu["churn_ratio_low"] <= 1 <= fu["churn_ratio_high"] else
              "leave faster than the others" if fu["churn_ratio_low"] > 1 else "leave more slowly than the others")
    later = ("changed October and nothing after" if fu["later_low"] <= 0 <= fu["later_high"] else "also moved November and December")
    weak = (f" Its effect on October bill payments is too weak an instrument (first-stage F = {fu['first_stage_f']:.1f}, under the usual "
            f"10) to say what one more bill payment does to later activity, so the bill-first association with retention still needs "
            f"its own test." if fu["first_stage_f"] < 10 else
            f" Per extra October bill payment, later transactions changed by {fu['per_bill']:+.2f} (95% CI {fu['per_bill_low']:+.2f} to "
            f"{fu['per_bill_high']:+.2f}).")
    out["follow_ups"] = (f"Users brought in by the simpler check {faster} (monthly churn risk ratio {fu['churn_ratio']:.2f}, 95% CI "
                         f"{fu['churn_ratio_low']:.2f} to {fu['churn_ratio_high']:.2f}), so its extra first transactions carry through: "
                         f"{_pts(fu['december'])} points more of the test's installs transacted in December. The reminder {later} "
                         f"(November-December transactions {fu['later']:+.2f} per user, 95% CI {fu['later_low']:+.2f} to "
                         f"{fu['later_high']:+.2f}).{weak}")
    L = a["launch"]
    pre = (f"The months before July do not drift apart (joint test p = {L['pretrend_p']:.2f})" if L["pretrend_p"] >= 0.10 else
           f"The months before July only narrowly pass the test of not drifting apart (joint test p = {L['pretrend_p']:.2f})"
           if L["pretrend_p"] >= ALPHA else f"The months before July drift apart (joint test p = {L['pretrend_p']:.2f}), a warning sign")
    placebos = (f"none of the {L['placebos']} placebo launches in the other provinces is significant" if L["placebo_significant"] == 0
                else f"{L['placebo_significant']} of the {L['placebos']} placebo launches in the other provinces is significant")
    time = (f" But a placebo launch in Sindh in April, using only the months before July, also comes out significant "
            f"({_pts(L['time_placebo'])} points, p = {L['time_placebo_p']:.2f}): with one treated province, its own month-to-month "
            f"swings can pass for an effect, so the evidence is weaker than the narrow interval suggests." if L["time_placebo_p"] < ALPHA
            else f" A placebo launch in Sindh in April, using only the months before July, finds nothing ({_pts(L['time_placebo'])} "
                 f"points, p = {L['time_placebo_p']:.2f}).")
    out["launch"] = (f"The share of new accounts making a first cash-in in Sindh rose from {L['sindh_before']:.1%} before the July agent "
                     f"launch to {L['sindh_after']:.1%} after, while in the other provinces it went from {L['other_before']:.1%} to "
                     f"{L['other_after']:.1%}. Difference-in-differences with month and province effects puts the launch's effect at "
                     f"{_pts(L['did'])} points (95% CI {_pts(L['did_low'])} to {_pts(L['did_high'])}). {pre}, and {placebos}.{time}")
    return out


def recommendations(s: dict) -> list[str]:
    e1, e2, g, v, r, k = s["exp1"], s["exp2"], s["gender"], s["channel_value"], s["retention"], s["peeking"]
    out = []
    lift = (f"about {e1['extra_activations_per_10k']:,.0f} more first transactions per 10,000 installs (95% CI "
            f"{e1['extra_activations_per_10k_low']:,.0f} to {e1['extra_activations_per_10k_high']:,.0f})")
    if e1["decision"] == "ship":
        out.append(f"**Ship the simpler CNIC check to every new user.** It brings {lift}, and the fraud guardrail passed.")
    elif e1["decision"] == "ship with a fraud watch":
        bayes = s.get("advanced", {}).get("bayes", {})
        cost = (f" Read the Bayesian way, shipping pays as long as a fraud flag costs less than about {bayes['breakeven_cost']:.0f} first "
                f"transactions, so the team should put a number on that cost." if bayes.get("breakeven_cost") else "")
        out.append(f"**Ship the simpler CNIC check, with a fraud watch.** It brings {lift}. The fraud guardrail was not settled, so "
                   f"keep a tenth of new users on the old check for the next three months and compare fraud flags; stop the rollout "
                   f"if the gap passes {e1['fraud_margin'] * 100:.1f} points.{cost}")
    else:
        out.append(f"**Do not ship the simpler CNIC check yet** ({e1['decision']}).")
    if e2["decision"] == "roll out":
        others = ("with no clear change in other transactions" if e2["other_ci_low"] <= 0 <= e2["other_ci_high"] else
                  "and other transactions rose too" if e2["other_ci_low"] > 0 else
                  "but other transactions fell, so check what it displaces before rolling it out")
        u = s.get("advanced", {}).get("uplift")
        ranked = "predicted usual bill payments" if u and u["chosen"] == "proportional" else "predicted uplift"
        target = (f" If each reminder costs money, send it first to the top {u['target_share']:.0%} of users by {ranked}, who carry "
                  f"most of the gain." if u else "")
        out.append(f"**Send the bill-payment reminder to active users.** It adds {e2['cuped_diff']:+.2f} bill payments per user a month "
                   f"({e2['cuped_relative']:+.0%}), {others}.{target}")
    else:
        out.append("**Do not roll out the bill-payment reminder on this evidence:** the test found no clear effect.")
    first, second = g["steps"][0], g["steps"][1]
    out.append(f"**Work on {STEP_PROSE[first['step']]} and {STEP_PROSE[second['step']]} for women,** where "
               f"{first['share_of_gap'] + second['share_of_gap']:.0%} of the gender gap opens. The data cannot say why; the next "
               f"tests could be women agents for cash-in and help with CNIC verification at home, with the 30-day first transaction "
               f"as the metric and women's results planned for from the start (experiment 1 shows how easily a difference between "
               f"groups goes undetected).")
    out.append(f"**Judge channels by users still active, not installs.** {v['best']} gives {v['best_per_100']:.0f} users still active "
               f"three months on per 100 installs and {v['worst']} {v['worst_per_100']:.0f}; if their costs per install are close, the "
               f"budget should move toward {v['best']}. (The simulated app has no cost data.)")
    out.append(f"**Test a bill payment as the first transaction.** Users who began with one were still active at six months "
               f"{r['by_first_type'][r['best_first_type']]['s6']:.0%} of the time against {r['s6']:.0%} overall, but that is an "
               f"association; an onboarding test would show whether nudging people to it keeps them.")
    a = s.get("advanced")
    if not a:
        out.append(f"**Decide experiment lengths in advance and do not stop at the first good day.** Daily peeking turned a 5% "
                   f"false-alarm rate into {k['false_positive_rate']['61']:.0%}; if the team must look early, use a boundary such as "
                   f"|z| > {k['boundary']:.2f}. Size guardrails as well as the main metric.")
        return out
    rp, sd = a["replay"], a["sequential_design"]
    early = (f" and would have called the CNIC check on {_day(rp['obf_first'])}, {rp['obf_days_early']} days early" if rp["obf_first"] else "")
    out.append(f"**Plan early stopping instead of peeking.** Daily peeking turned a 5% false-alarm rate into "
               f"{k['false_positive_rate']['61']:.0%}. Weekly O'Brien-Fleming boundaries keep it near 5% ({sd['obf_false_alarms']:.0%} in "
               f"simulation){early}. Size guardrails as well as the main metric.")
    L = a["launch"]
    fragile = (" (a placebo launch in Sindh in April was itself significant)" if L["time_placebo_p"] < ALPHA else "")
    out.append(f"**Randomise the next agent launches.** By difference-in-differences the Sindh agent launch raised first cash-ins by "
               f"about {L['did'] * 100:.1f} points, but one treated province makes for fragile evidence{fragile}. Rolling the agents out "
               f"to the other provinces in a random order (a stepped-wedge design) would settle it and spread the gain at the same time.")
    adj, p = a["adjustment"], a["per_transaction"]
    out.append(f"**Make regression adjustment and the delta method the defaults.** Adjusting for behaviour before the test cut the "
               f"variance of experiment 2's estimate by {adj['lin_variance_reduction']:.0%}, as good as {adj['lin_equivalent_users']:.1f} "
               f"times the users; and a metric counted per transaction needs the delta method (the naive standard error was "
               f"{p['naive_too_small']:.1f} times too small).")
    return out


def memo_parts(s: dict) -> dict:
    """The memo's headings, risks and next measurements, which depend on what the experiments found."""
    e1, e2, g = s["exp1"], s["exp2"], s["gender"]
    margin = f"{e1['fraud_margin'] * 100:.1f}"
    exp1_heading = {"ship": "The simpler CNIC check works, and the fraud guardrail passed",
                    "ship with a fraud watch": "The simpler CNIC check works; its fraud cost is not yet known",
                    "do not ship: no clear lift": "The simpler CNIC check showed no clear lift",
                    "do not ship: fraud rises past the margin": "The simpler CNIC check works but raises fraud too much",
                    "stop: the split is broken": "Experiment 1's split failed its check, so its results cannot be used"}[e1["decision"]]
    first, second = g["steps"][0], g["steps"][1]
    gender_heading = (f"Women fall behind mostly at {STEP_PROSE[first['step']]}" if first["share_of_gap"] >= 0.6 else
                      f"Women fall behind mostly at {STEP_PROSE[first['step']]} and {STEP_PROSE[second['step']]}")
    watch = e1["decision"] == "ship with a fraud watch"
    risk_fraud = (f"**Fraud.** The guardrail is the open question. If the holdout shows the fraud-flag gap above {margin} points, "
                  "roll the CNIC change back or pair it with a second check for accounts that look risky." if watch else
                  "**Fraud.** A two-month test sees only early fraud; keep watching the fraud-flag rate of new accounts after the rollout.")
    if e1["interaction_gender_holm"] >= ALPHA:
        risk_women = (f"**Women's results.** Experiment 1 could not separate the effect for women from the effect for men, although the "
                      f"estimates differ ({_pts(e1['cnic_lift_women'])} against {_pts(e1['cnic_lift_men'])} points on the CNIC step). A "
                      "test built to answer that question needs about four times the sample of one that only checks the average effect.")
    else:
        risk_women = ("**Women's results.** Experiment 1 found a larger effect for women; check that it holds in the rollout data "
                      "before building on it.")
    steps = [f"The fraud-flag rate in the 10% holdout, every month, against the {margin}-point margin." if watch else
             "The fraud-flag rate of new accounts after the rollout.",
             "Three-month survival of experiment 1's treated cohort against its control cohort.",
             "An onboarding test that suggests a bill payment as the first transaction, measured on six-month survival.",
             "Tests aimed at women's verification and cash-in, sized from the start to detect a difference between women and men."]
    return {"exp1_heading": exp1_heading, "gender_heading": gender_heading, "risk_fraud": risk_fraud, "risk_women": risk_women,
            "exp2_heading": "The bill-payment reminder works" if e2["decision"] == "roll out" else
                            "The bill-payment reminder showed no clear effect",
            "measure_next": "\n".join(f"{i}. {x}" for i, x in enumerate(steps, 1))}


# ---------------------------------------------------------------------------
# Tables for the documents
# ---------------------------------------------------------------------------
def calibration_table() -> str:
    c = _read("calibration.csv")
    rows = []
    for r in c.itertuples():
        fmt = (lambda v: f"{v:.3f}") if "relative" in r.target else (lambda v: f"{v:.1%}")
        rows.append([r.target, fmt(r.real), fmt(r.simulated), "yes" if r.within_tolerance else "**no**", r.set_by, r.source])
    return _table(["Target", "Real", "Simulated", "Within tolerance", "Set by", "Source"], rows, "lrrlll")


def sbp_table() -> str:
    q = _read("sbp_quarters.csv")
    rows = [[r.label, f"{r.accounts / 1e6:,.1f}", f"{r.active_accounts / 1e6:,.1f}", f"{r.active_share:.1%}", f"{r.female_share:.1%}"]
            for r in q.itertuples()]
    return _table(["Quarter", "Accounts (million)", "Active (million)", "Active share", "Women's share"], rows, "lrrrr")


def findex_table() -> str:
    f = _read("findex_pakistan.csv")
    rows = [[r.label, r.indicator, f"{r.value_pct:.1f}%"] for r in f.itertuples()]
    return _table(["Indicator (adults 15+)", "Findex code", f"Pakistan, {config.FINDEX_YEAR}"], rows, "llr")


def steps_table(t: dict) -> str:
    planted = t["planted"]
    tables = [planted["STEP1"], planted["STEP2"], planted["STEP3"], planted["STEP4"]]
    terms = (["Intercept", "Women"] + list(config.CHANNELS)[1:] + [config.PROVINCE_SHORT[p] for p in config.PROVINCES[1:]])
    rows = []
    for term in terms:
        row = [term]
        for i, table in enumerate(tables):
            if term == "Intercept":
                value = table["intercept"]
            elif term == "Women":
                value = t["calibrated"]["step2_female"] if i == 1 else table["female"]
            elif term in table["channel"]:
                value = table["channel"][term]
            else:
                long = {v: k for k, v in config.PROVINCE_SHORT.items()}[term]
                value = table.get("province", {}).get(long)
            row.append("" if value is None else (f"**{value:+.3f}**" if term == "Women" and i == 1 else f"{value:+.2f}"))
        rows.append(row)
    return _table(["Log-odds term", *config.STEPS[1:]], rows, "lrrrr")


def recovery_table() -> str:
    r = _read("truth_recovery.csv")
    groups = r.groupby("group", sort=False)["covered"].agg(["sum", "count"])
    rows = [[g, f"{int(x['sum'])} of {int(x['count'])}"] for g, x in groups.iterrows()]
    rows.append(["**All**", f"**{int(r['covered'].sum())} of {len(r)}**"])
    return _table(["Planted values", "Covered by the 95% interval"], rows, "lr")


def misses_table() -> str:
    r = _read("truth_recovery.csv")
    m = r[~r["covered"]]
    if m.empty:
        return "Every planted value was covered."
    rows = [[x.group, x.quantity, f"{x.planted:.4g}", f"{x.estimate:.4g} ({x.ci_low:.4g} to {x.ci_high:.4g})", f"{x.distance_se:+.1f}"]
            for x in m.itertuples()]
    return _table(["Group", "Quantity", "Planted", "Estimate (95% CI)", "Standard errors away"], rows, "llrrr")


def repeats_table() -> str:
    r = _read("repeat_summary.csv")
    rows = [[x.quantity, f"{x.planted:.4g}", f"{x.estimate_mean:.4g}", f"{x.estimate_sd:.3g}", f"{x.se_mean:.3g}", f"{x.coverage:.0%}",
             f"{x.flag}: {x.flag_share:.0%}"] for x in r.itertuples()]
    return _table(["Quantity", "Planted (average)", "Average estimate", "Spread across years", "Average standard error",
                   "Interval covered the truth", "Found"], rows, "lrrrrrl")


def exp1_table() -> str:
    m = _read("exp1_metrics.csv")
    rows = [[x.metric, x.role, f"{x.p0:.2%}", f"{x.p1:.2%}", f"{_pts(x.diff, 2)} ({_pts(x.ci_low, 2)} to {_pts(x.ci_high, 2)})",
             f"p {_p(x.p_value)}"] for x in m.itertuples()]
    return _table(["Metric", "Role", "Control", "Treatment", "Difference, points (95% CI)", "Test"], rows, "llrrrl")


def exp1_segments_table() -> str:
    m = _read("exp1_segments.csv")
    rows = [[f"{x.dimension}: {x.segment}", f"{x.n0 + x.n1:,}", f"{x.p0:.1%}", f"{x.p1:.1%}",
             f"{_pts(x.diff)} ({_pts(x.ci_low)} to {_pts(x.ci_high)})", f"{x.p_holm:.3g}"] for x in m.itertuples()]
    return _table(["Segment (registered users)", "Users", "Control verified", "Treatment verified", "Difference, points (95% CI)",
                   "Holm p"], rows, "lrrrrr")


def exp2_table() -> str:
    m = _read("exp2_metrics.csv")
    rows = []
    for x in m.itertuples():
        share = x.method == "difference in shares"
        fmt = (lambda v: f"{v:.1%}") if share else (lambda v: f"{v:.3f}")
        diff = (f"{_pts(x.diff)} pts ({_pts(x.ci_low)} to {_pts(x.ci_high)})" if share else
                f"{x.diff:+.3f} ({x.ci_low:+.3f} to {x.ci_high:+.3f})")
        rows.append([x.metric, x.method, x.role, fmt(x.mean0), fmt(x.mean1), diff, f"p {_p(x.p_value)}"])
    return _table(["Metric", "Method", "Role", "Control", "Treatment", "Difference (95% CI)", "Test"], rows, "lllrrrl")


def seq_table() -> str:
    d = _read("seq_designs.csv")
    rows = [[x.rule, f"{x.false_alarms:.1%}", f"{x.power:.0%}", f"{x.median_stop_day:.0f}" if pd.notna(x.median_stop_day) else "",
             f"{x.average_days_run:.0f}"] for x in d.itertuples()]
    return _table(["Rule", "False alarms (no real difference)", "Power (a real lift of the planned size)", "Median day it stops",
                   "Average days run"], rows, "lrrrr")


def bayes_table() -> str:
    v = _read("bayes_value.csv")
    rows = [[f"{x.fraud_cost}", f"{x.expected_net:+,.0f}", f"{x.p_positive:.0%}", f"{x.loss_if_ship:,.0f}", f"{x.loss_if_not:,.0f}",
             x.decision] for x in v.itertuples()]
    return _table(["A fraud flag costs (first transactions)", "Expected net per 10,000 installs", "Chance shipping pays",
                   "Expected loss if shipped", "Expected loss if not", "Decision"], rows, "rrrrrl")


def adjustment_table() -> str:
    a = _read("adjustment.csv")
    rows = [[x.estimator, x.covariates, f"{x.diff:+.3f} ({x.ci_low:+.3f} to {x.ci_high:+.3f})", f"{x.se:.4f}", f"{x.variance_reduction:.0%}",
             f"{x.equivalent_users:.2f}"] for x in a.itertuples()]
    return _table(["Estimator", "Covariates", "Effect per user (95% CI)", "Standard error", "Variance cut", "Worth this many times the users"],
                  rows, "llrrrr")


def per_transaction_table() -> str:
    p = _read("per_transaction.csv")
    rows = [[x.method, f"{_pts(x.diff, 2)} ({_pts(x.ci_low, 2)} to {_pts(x.ci_high, 2)})", f"{x.se * 100:.2f}"] for x in p.itertuples()]
    return _table(["Standard error from", "Difference in the bill share, points (95% CI)", "Standard error, points"], rows, "lrr")


def follow_ups_table() -> str:
    f = _read("follow_ups.csv")
    rows = []
    for x in f.itertuples():
        fmt = ((lambda v: f"{v:.2f}") if x.measure in ("risk ratio", "ratio") else
               (lambda v: _pts(v)) if x.measure == "difference in shares" else (lambda v: f"{v:+.2f}"))
        rows.append([x.question, x.measure, f"{fmt(x.estimate)} ({fmt(x.ci_low)} to {fmt(x.ci_high)})", f"p {_p(x.p_value)}"])
    return _table(["Question", "Measure", "Estimate (95% CI)", "Test"], rows, "llrl")


def launch_table() -> str:
    e = _read("launch_estimates.csv")
    rows = [[x.test, f"{x.accounts:,}", f"{_pts(x.estimate)} ({_pts(x.ci_low)} to {_pts(x.ci_high)})", f"p {_p(x.p_value)}"]
            for x in e.itertuples()]
    return _table(["Estimate", "Accounts", "Effect on cash-in, points (95% CI)", "Test"], rows, "lrrl")


def launch_cells_table() -> str:
    c = _read("launch_cells.csv")
    rows = [[x.group, x.period, f"{x.accounts:,}", f"{x.cash_in_rate:.1%}"] for x in c.itertuples()]
    return _table(["Accounts verified in", "Period", "Accounts", "Made a first cash-in"], rows, "llrr")


def churn_table() -> str:
    d = _read("churn_drivers.csv")
    d = d[d["term"] != "Intercept"]
    rows = [[x.term, f"{x.risk_ratio:.2f}", f"{x.ci_low:.2f} to {x.ci_high:.2f}", f"{x.p_value:.2g}"] for x in d.itertuples()]
    return _table(["Term", "Risk ratio", "95% CI", "p"], rows, "lrrr")


# ---------------------------------------------------------------------------
# All the values the templates use
# ---------------------------------------------------------------------------
def values() -> dict:
    s, t = summary(), truth()
    st = statements(s)
    cal = _read("calibration.csv").set_index("target")
    women_target, active_target = "Women's share of accounts", "Active share of accounts more than six months old"
    q = _read("sbp_quarters.csv").set_index("quarter").loc[config.BB_LATEST]
    tg = t["targets"]
    e1, e2, k, f = s["exp1"], s["exp2"], s["peeking"], s["funnel"]
    v = {
        "repo_url": config.REPO_URL, "dashboard_url": config.DASHBOARD_URL, "installs": s["data"]["installs"],
        "usual_installs": s["data"]["usual_installs"], "complete_installs": s["data"]["complete_installs"],
        "verified": s["data"]["verified"], "activated": s["data"]["activated"], "user_months": s["data"]["active_user_months"],
        "transactions": s["data"]["transactions"], "spells": s["data"]["spells"],
        "quarter_label": tg["quarter_label"], "findex_year": tg["findex_year"],
        "real_female_share": f"{tg['female_share_accounts']:.1%}", "real_ratio": f"{tg['female_to_male_among_phone_owners']:.3f}",
        "real_active": f"{tg['active_share']:.1%}", "real_active_mature": f"{tg['active_share_mature']:.1%}",
        "real_accounts": f"{tg['accounts'] / 1e6:,.1f} million", "real_new_6m": f"{tg['new_accounts_6m'] / 1e6:,.1f} million",
        "real_new_share": f"{tg['new_share_6m']:.1%}", "growth_since": tg["growth_since"],
        "real_active_accounts": f"{q['active_accounts'] / 1e6:,.1f} million",
        "calibration_met": s["calibration"]["met"], "calibration_targets": s["calibration"]["targets"],
        "female_share_installs": f"{t['calibrated']['female_share_installs']:.1%}",
        "step2_female": f"{t['calibrated']['step2_female']:+.3f}", "base_churn": f"{t['calibrated']['base_churn']:.1%}",
        "sim_female_share": f"{cal.loc[women_target, 'simulated']:.1%}",
        "sim_active_mature": f"{cal.loc[active_target, 'simulated']:.1%}",
        "finding_funnel": st["funnel"], "finding_gender": st["gender"], "finding_channels": st["channels"],
        "finding_retention": st["retention"], "finding_churn": st["churn"], "finding_exp1": st["exp1"], "finding_fraud": st["fraud"],
        "finding_exp1_gender": st["exp1_gender"], "finding_exp2": st["exp2"], "finding_peeking": st["peeking"],
        "finding_checks": st["checks"], "finding_repeats": st["repeats"],
        "recommendations": "\n".join(f"{i}. {r}" for i, r in enumerate(st["recommendations"], 1)),
        "calibration_table": calibration_table(), "sbp_table": sbp_table(), "findex_table": findex_table(),
        "steps_table": steps_table(t), "recovery_table": recovery_table(), "misses_table": misses_table(),
        "repeats_table": repeats_table(), "exp1_table": exp1_table(), "exp1_segments_table": exp1_segments_table(),
        "exp2_table": exp2_table(), "churn_table": churn_table(),
        "recovered": s["recovery"]["covered"], "quantities": s["recovery"]["quantities"],
        "activation": f"{f['activated_share']:.1%}", "s3": f"{s['retention']['s3']:.0%}", "s6": f"{s['retention']['s6']:.0%}",
        "exp1_installs": e1["installs"], "exp1_treatment": e1["treatment"], "exp1_control": e1["control"], "exp1_days": e1["days"],
        "exp1_srm_p": f"{e1['srm_p']:.2f}", "exp1_baseline": f"{e1['baseline']:.1%}", "exp1_mde": f"{e1['mde'] * 100:.1f}",
        "exp1_per_arm": f"{e1['per_arm']:,.0f}", "exp1_diff": _pts(e1["diff"]), "exp1_ci": f"{_pts(e1['ci_low'])} to {_pts(e1['ci_high'])}",
        "exp1_decision": e1["decision"], "fraud_margin": f"{e1['fraud_margin'] * 100:.1f}", "fraud_upper": _pts(e1["fraud_upper"], 2),
        "exp2_users": e2["users"], "exp2_srm_p": f"{e2['srm_p']:.2f}", "exp2_theta": f"{e2['theta']:.3f}",
        "exp2_correlation": f"{e2['correlation']:.2f}", "exp2_variance_reduction": f"{e2['variance_reduction']:.0%}",
        "exp2_factor": f"{e2['equivalent_sample_factor']:.2f}", "exp2_decision": e2["decision"],
        "peek_sims": f"{k['simulations']:,}", "peek_boundary": f"{k['boundary']:.2f}", "peek_daily": f"{k['false_positive_rate']['61']:.0%}",
        "peek_fresh": f"{k['fresh_false_positive_rate']:.1%}", "peek_per_day": k["per_arm_per_day"],
        "repeat_runs": config.REPEATS["runs"], "repeat_first": config.REPEATS["first_seed"],
        "repeat_last": config.REPEATS["first_seed"] + config.REPEATS["runs"] - 1,
        "seed": config.SEED, "window_days": config.WINDOW_DAYS, "churn_months": config.CHURN_DEFINITION_MONTHS,
        "alpha": config.EXP1["alpha"], "power": f"{config.EXP1['power']:.0%}", "min_segment": config.MIN_SEGMENT, "growth": config.GROWTH, "weekend": config.WEEKEND_FACTOR, "eid_lift": f"{config.EID_LIFT:.0%}",
        "channel_mix": _join(f"{c} {w:.0%}" for c, w in config.CHANNELS.items()),
        "first_type_mix": _join(f"{TYPE_PROSE[c]} {w:.0%}" for c, w in config.FIRST_TYPE.items()),
        "type_mix": _join(f"{TYPE_PROSE[c]} {w:.0%}" for c, w in config.TYPE_MIX.items()),
        "active_engaged": f"{config.ACTIVE_WHILE_ENGAGED:.0%}", "txn_mean": config.TXN_MEAN, "txn_shape": config.TXN_SHAPE,
        "delays": _join(f"{DELAY_PROSE[k]} {m:g} days, spread {sd:g}" for k, (m, sd) in config.STEP_DELAY.items()),
        "churn_first": _join(f"{TYPE_PROSE[c]} {x:g}" for c, x in config.CHURN_FACTOR["first_type"].items()),
        "churn_channel": _join(f"{c} {x:g}" for c, x in config.CHURN_FACTOR["channel"].items()),
        "churn_female": f"{config.CHURN_FACTOR['female']:g}",
        "exp1_effect": f"{config.EXP1['effect_logit']:+.2f}", "exp1_extra": f"{config.EXP1['extra_female_logit']:+.2f}",
        "fraud_control": f"{config.EXP1['fraud_control']:.1%}", "fraud_treated": f"{config.EXP1['fraud_treated']:.1%}",
        "exp2_effect": f"{config.EXP2['effect_relative']:.0%}",
        "true_exp1_ate": _pts(t["exp1_true_ate"], 2), "true_exp2_ate": f"{t['exp2_true_ate_bills']:+.3f}",
        **{f"n_{key}_terms": s["recovery"]["by_group"][group]["quantities"] for key, group in
           (("step", "Funnel step models (log-odds)"), ("churn", "Churn risk ratios"), ("exp1", "Experiment 1: simpler CNIC check"),
            ("exp2", "Experiment 2: bill-payment reminder"), ("second", "Second layer: follow-ups and adjustment"),
            ("launch", "Sindh launch: difference-in-differences"))},
        **memo_parts(s),
    }
    a = s["advanced"]
    v.update({
        "finding_sequential": st["sequential"], "finding_bayes": st["bayes"], "finding_uplift": st["uplift"],
        "finding_uplift_truth": st.get("uplift_truth", ""), "finding_adjustment": st["adjustment"],
        "finding_per_transaction": st["per_transaction"], "finding_follow_ups": st["follow_ups"], "finding_launch": st["launch"],
        "seq_table": seq_table(), "bayes_table": bayes_table(), "adjustment_table": adjustment_table(),
        "per_transaction_table": per_transaction_table(), "follow_ups_table": follow_ups_table(), "launch_table": launch_table(),
        "launch_cells_table": launch_cells_table(),
        "look_every": config.SEQUENTIAL["look_every_days"], "seq_sims": f"{config.SEQUENTIAL['simulations']:,}",
        "obf_looks": a["replay"]["obf_looks"], "msprt_tau": f"{a['sequential_design']['tau'] * 100:.1f}",
        "bayes_draws": f"{config.BAYES['draws']:,}", "fraud_costs": _join(str(k) for k in config.BAYES["fraud_costs"]),
        "uplift_folds": config.UPLIFT["folds"], "uplift_target": f"{config.UPLIFT['target_share']:.0%}",
        "first_stage_f": f"{a['follow_ups']['first_stage_f']:.1f}",
        "launch_name": config.LAUNCH["name"], "launch_start": _day(config.LAUNCH["start"]), "launch_logit": f"{config.LAUNCH['effect_logit']:+.2f}",
        "launch_true_att": _pts(t["launch_true_att"]), "launch_accounts": f"{t['launch_accounts']:,}",
        "launch_did": _pts(a["launch"]["did"]), "launch_pretrend_p": f"{a['launch']['pretrend_p']:.2f}",
        "launch_sample": f"{a['launch']['accounts']:,}",
        "reference_month": pd.Timestamp(2025, config.LAUNCH["reference_month"], 1).strftime("%B"),
        "placebo_month": pd.Timestamp(2025, config.LAUNCH["placebo_month"], 1).strftime("%B"),
    })
    return v


def build() -> None:
    v = values()
    for template, path in outputs().items():
        text = render((TEMPLATE_DIR / template).read_text(encoding="utf-8"), v)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"[docs] wrote {', '.join(p.name for p in outputs().values())}")
