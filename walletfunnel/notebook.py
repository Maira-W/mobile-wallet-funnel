"""Build and run the notebook that walks through the analysis.

`python -m walletfunnel notebook` needs the extra tools in requirements-notebook.txt. The notebook rebuilds the simulated app in
memory from the raw files (about half a minute), works the main results out by hand, and checks each against the committed tables
in data/processed. It is kept with its outputs so it can be read on GitHub without running anything; a test checks that its code
is the code in this file and that no cell failed.
"""

from __future__ import annotations

import json

from . import config

PATH = config.NOTEBOOKS / "wallet_funnel_walkthrough.ipynb"

SETUP = '''import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT))
# the same functions the pipeline uses
from walletfunnel import config, experiments, funnel, retention, simulate, stats  # noqa: E402

P = ROOT / "data" / "processed"
pd.options.display.float_format = "{:,.4f}".format
plt.rcParams.update({"figure.dpi": 100, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#e1e0d9"})
BLUE, ORANGE, AQUA, YELLOW = config.SERIES
summary = json.loads((P / "summary.json").read_text())

# Rebuild the simulated app from the raw files: solve the four calibrated settings, then simulate the year with the fixed seed.
cal, targets = simulate.calibrate_parameters()
users, months, truth = simulate.simulate(cal)
print(f"{len(users):,} installs, {users['verified_at'].notna().sum():,} verified accounts, {users['activated_at'].notna().sum():,} activated users, "
      f"{len(months):,} active user-months")'''

ANCHORS = '''# The real figures the app is tuned to, next to what the rebuilt app gives (and the committed table, which must agree).
table = simulate.calibration_table(users, months, cal, targets)
committed = pd.read_csv(P / "calibration.csv")                     # stored to six significant figures
assert np.allclose(table["simulated"], committed["simulated"], rtol=1e-5) and table["within_tolerance"].all()
print(f"{int(table['within_tolerance'].sum())} of {len(table)} targets met; base monthly churn solved at {cal.base_churn:.1%}, "
      f"women's share of installs at {cal.female_share_installs:.1%}")
table[["target", "real", "simulated", "set_by"]]'''

FUNNEL = '''usual = funnel.as_usual(users)           # installs with 30 days before the data cut, without experiment 1's treatment arm
f = funnel.overall(usual)
assert np.allclose(f["share"], pd.read_csv(P / "funnel_overall.csv")["share"], rtol=1e-5)
fig, ax = plt.subplots(figsize=(8, 3.2))
ax.barh(f["step"][::-1], f["share"][::-1], height=0.45, color=BLUE)
for y, (share, step) in enumerate(zip(f["share"][::-1], f["step_conversion"][::-1])):
    ax.text(share + 0.01, y, f"{share:.1%}  ({step:.0%} of the step before)", va="center", fontsize=9)
ax.set_xlim(0, 1.35)
ax.set_title("Share of installs reaching each step within 30 days", loc="left")
plt.show()
print(f"{len(usual):,} installs; {f['share'].iloc[-1]:.1%} made a first transaction within 30 days")'''

GAP = '''# Women's activation over men's is the product of the four step ratios, so the log of each ratio is that step's part of the gap.
r = funnel.reached(usual)
women = usual["female"].to_numpy() == 1
rows = []
for before, step in zip(config.STEP_KEYS[:-1], config.STEP_KEYS[1:]):
    ratio = r.loc[women, step].sum() / r.loc[women, before].sum() / (r.loc[~women, step].sum() / r.loc[~women, before].sum())
    rows.append({"step": step, "women / men": ratio, "log ratio": np.log(ratio)})
gap = pd.DataFrame(rows)
overall = r.loc[women, "activated"].mean() / r.loc[~women, "activated"].mean()
assert np.isclose(np.exp(gap["log ratio"].sum()), overall)
gap["share of the gap"] = gap["log ratio"] / gap["log ratio"].sum()
print(f"women activate {overall:.3f} times as often as men ({summary['gender']['ratio']:.3f} in the results)")
gap'''

DRIVERS = '''# The CNIC step model, fitted on installs before the experiments, beside the values the simulation planted.
d = funnel.drivers(users)
cnic = d[d["key"] == "verified"].set_index("term")
planted = {"Intercept": config.STEP2["intercept"], "Women": cal.step2_female, **config.STEP2["channel"]}
cnic["planted"] = [planted.get(t, 0.0) for t in cnic.index]      # provinces play no part at this step: planted at zero
cnic[["coef", "ci_low", "ci_high", "planted"]]'''

SURVIVAL = '''spell = retention.spells(users, months)
fig, ax = plt.subplots(figsize=(8, 3.8))
for colour, kind in zip(config.SERIES, config.FIRST_TYPE):
    part = spell[spell["first_type"] == kind]
    km = stats.kaplan_meier(part["duration"], part["churned"])
    ax.step(km["time"], km["survival"], where="post", color=colour, label=f"{kind} ({len(part):,})")
ax.set_xlabel("months after the month of the first transaction")
ax.set_ylabel("share still using the wallet")
ax.legend(fontsize=8)
plt.show()
everyone = stats.kaplan_meier(spell["duration"], spell["churned"])
s3 = everyone.loc[everyone["time"] <= 3, "survival"].iloc[-1]
print(f"{s3:.1%} still using the wallet three months after their first transaction ({summary['retention']['s3']:.1%} in the results)")
assert abs(s3 - summary["retention"]["s3"]) < 1e-9'''

CHURN = '''# Risk ratios: the factor by which each characteristic multiplies the monthly chance of leaving (months-since terms left out).
drivers = retention.drivers(spell).set_index("term")
drivers.loc[~drivers.index.str.startswith("Month") & (drivers.index != "Intercept"), ["risk_ratio", "ci_low", "ci_high", "p_value"]]'''

EXP1 = '''# Experiment 1 by hand: the primary metric is a first transaction within 30 days of install.
e = users[users["exp1_arm"] != ""]
treated = (e["exp1_arm"] == "treatment").to_numpy()
hit = funnel.reached(e)["activated"].to_numpy()
n1, n0, x1, x0 = treated.sum(), (~treated).sum(), hit[treated].sum(), hit[~treated].sum()
p1, p0 = x1 / n1, x0 / n0
se = np.sqrt(p1 * (1 - p1) / n1 + p0 * (1 - p0) / n0)
pooled = (x1 + x0) / (n1 + n0)
z = (p1 - p0) / np.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n0))
chi2 = ((n1 - (n1 + n0) / 2) ** 2 + (n0 - (n1 + n0) / 2) ** 2) / ((n1 + n0) / 2)
print(f"sample-ratio check: {n1:,} against {n0:,}, chi-square {chi2:.2f}")
print(f"control {p0:.2%}, treatment {p1:.2%}: {100 * (p1 - p0):+.2f} points, 95% CI {100 * (p1 - p0 - 1.96 * se):+.2f} to {100 * (p1 - p0 + 1.96 * se):+.2f}, z = {z:.2f}")
check = stats.two_proportions(x1, n1, x0, n0)
assert np.isclose(check["diff"], summary["exp1"]["diff"]) and np.isclose(check["se"], se)
fraud = experiments.exp1_metrics(users).set_index("key").loc["fraud"]
upper = fraud["diff"] + 1.6449 * fraud["se"]
print(f"fraud flags {fraud['p0']:.2%} -> {fraud['p1']:.2%}; one-sided upper bound {100 * upper:+.2f} points against a margin of "
      f"{100 * config.EXP1['fraud_margin']:+.1f}: {'passes' if upper < config.EXP1['fraud_margin'] else 'not settled'}")'''

SEGMENTS = '''# Does the effect on the CNIC step differ by gender, channel or province? Joint Wald tests on the log-odds scale, then Holm.
tests, gender_model = experiments.exp1_interactions(users)
by_hand = np.minimum(1, np.maximum.accumulate(np.sort(tests["p_value"].to_numpy()) * np.arange(len(tests), 0, -1)))
assert np.allclose(np.sort(tests["p_holm"].to_numpy()), by_hand)
display(tests)
gender_model'''

CUPED = '''# Experiment 2 and CUPED by hand: y is a user's October bill payments, x their September ones (before the split).
e2 = users.loc[users["exp2_arm"] != "", ["user_id", "exp2_arm"]]
t2 = (e2["exp2_arm"] == "treatment").to_numpy()
y = months[months["month"] == 10].set_index("user_id")["bill"].reindex(e2["user_id"], fill_value=0).to_numpy()
x = months[months["month"] == 9].set_index("user_id")["bill"].reindex(e2["user_id"], fill_value=0).to_numpy()
theta = np.cov(y, x)[0, 1] / x.var(ddof=1)
adjusted = y - theta * (x - x.mean())
raw_se = np.sqrt(y[t2].var(ddof=1) / t2.sum() + y[~t2].var(ddof=1) / (~t2).sum())
adj_se = np.sqrt(adjusted[t2].var(ddof=1) / t2.sum() + adjusted[~t2].var(ddof=1) / (~t2).sum())
print(f"raw: {y[t2].mean() - y[~t2].mean():+.3f} per user (standard error {raw_se:.4f})")
print(f"CUPED: {adjusted[t2].mean() - adjusted[~t2].mean():+.3f} per user (standard error {adj_se:.4f}); theta {theta:.3f}")
print(f"variance cut {1 - adj_se ** 2 / raw_se ** 2:.1%}, close to the squared correlation {np.corrcoef(y, x)[0, 1] ** 2:.1%}")
assert np.isclose(adjusted[t2].mean() - adjusted[~t2].mean(), summary["exp2"]["cuped_diff"])
fig, ax = plt.subplots(figsize=(6, 3.6))
jitter = np.random.default_rng(0).uniform(-0.25, 0.25, (2, len(x)))
ax.scatter(x + jitter[0], y + jitter[1], s=4, alpha=0.25, color=BLUE)
ax.set_xlabel("bill payments in September (before the split)")
ax.set_ylabel("bill payments in October")
ax.set_xlim(-0.5, 12)
ax.set_ylim(-0.5, 12)
plt.show()'''

PEEKING = '''# Peeking: the committed simulation of 2,000 A/A tests, and the boundary that keeps daily checking honest.
k = summary["peeking"]
print(f"checking daily and stopping at the first p < 0.05: {k['false_positive_rate']['61']:.0%} false alarms; with |z| > {k['boundary']:.2f}: "
      f"{k['fresh_false_positive_rate']:.1%} on fresh simulations")
peek = pd.read_csv(P / "peeking.csv")
ax = peek.plot(x="looks", y="false_positive_rate", marker="o", logx=True, legend=False, figsize=(6, 3), color=BLUE)
ax.axhline(0.05, color="grey", lw=0.8)
ax.set_ylabel("false alarms")
plt.show()'''

RECOVERY = '''# Every effect was planted, so the analysis can be marked: does each 95% interval cover the planted value?
rec = pd.read_csv(P / "truth_recovery.csv")
print(f"{int(rec['covered'].sum())} of {len(rec)} planted values covered ({rec['covered'].mean():.0%})")
display(rec[~rec["covered"]][["group", "quantity", "planted", "estimate", "ci_low", "ci_high", "distance_se"]])
pd.read_csv(P / "repeat_summary.csv")[["quantity", "planted", "estimate_mean", "estimate_sd", "se_mean", "coverage", "flag", "flag_share"]]'''


SEQUENTIAL = '''# O'Brien-Fleming boundaries from the Lan-DeMets spending function, against the published values for five equal looks.
from walletfunnel import advanced  # noqa: E402

bounds = advanced.spending_bounds([0.2, 0.4, 0.6, 0.8, 1.0])
print("five equal looks:", np.round(bounds, 3), "(published: 4.877 3.357 2.680 2.290 2.031)")
assert np.allclose(bounds, [4.877, 3.357, 2.680, 2.290, 2.031], atol=0.002)
# The always-valid p-value of the replay, by hand: 1 / (the largest mixture likelihood ratio so far).
replay = pd.read_csv(P / "seq_replay.csv")
tau2 = summary["advanced"]["sequential_design"]["tau"] ** 2
v = (replay["diff"] / replay["z"]) ** 2                                  # the variance of each day's difference
log_lambda = 0.5 * np.log(v / (v + tau2)) + replay["diff"] ** 2 * tau2 / (2 * v * (v + tau2))
p_valid = np.minimum(1, np.exp(-np.maximum.accumulate(log_lambda)))
assert np.allclose(p_valid, replay["p_always_valid"], rtol=1e-3, atol=1e-6)
r = summary["advanced"]["replay"]
print(f"first p < 0.05: {r['naive_first']}; always-valid p < 0.05: {r['always_valid_first']}; O'Brien-Fleming crossed: {r['obf_first']}")
pd.read_csv(P / "seq_designs.csv")'''

LAUNCH = '''# The Sindh launch: the two-by-two difference-in-differences by hand, then the regression on the rebuilt app.
cells = pd.read_csv(P / "launch_cells.csv").set_index(["group", "period"])["cash_in_rate"]
raw = ((cells["Sindh", "After (Jul-Nov)"] - cells["Sindh", "Before (Jan-Jun)"])
       - (cells["Other provinces", "After (Jul-Nov)"] - cells["Other provinces", "Before (Jan-Jun)"]))
fresh = advanced.did_estimate(users)
assert abs(raw - summary["advanced"]["launch"]["raw_did"]) < 1e-5 and np.isclose(fresh["diff"], summary["advanced"]["launch"]["did"])
print(f"by hand: {100 * raw:+.2f} points; with month and province effects: {100 * fresh['diff']:+.2f} "
      f"(95% CI {100 * fresh['ci_low']:+.2f} to {100 * fresh['ci_high']:+.2f})")
ev = pd.read_csv(P / "launch_event.csv")
fig, ax = plt.subplots(figsize=(7, 3.2))
ax.errorbar(ev["month"], 100 * ev["estimate"], yerr=[100 * (ev["estimate"] - ev["ci_low"]), 100 * (ev["ci_high"] - ev["estimate"])],
            fmt="o", color=BLUE)
ax.axhline(0, color="grey", lw=0.8)
ax.axvline(6.5, color="black", lw=0.8)
ax.set_xticks(range(1, 12))
ax.set_xlabel("month of verification (June is the reference)")
ax.set_ylabel("Sindh minus others, points")
plt.show()'''

DELTA = '''# The delta method by hand, for the treatment arm's share of October transactions that were bill payments.
f2 = advanced.exp2_frame(users, months)
arm = f2[f2["treated"]]
y, x = arm["oct_bills"].to_numpy(float), arm["oct_transactions"].to_numpy(float)
ratio = y.mean() / x.mean()
se = np.sqrt((y.var(ddof=1) - 2 * ratio * np.cov(y, x)[0, 1] + ratio ** 2 * x.var(ddof=1)) / (len(y) * x.mean() ** 2))
naive = np.sqrt(ratio * (1 - ratio) / x.sum())                          # as if every transaction were independent
assert np.allclose((ratio, se), advanced.delta_ratio(y, x))
print(f"bill share {ratio:.4f}: delta-method standard error {se:.5f}, counting transactions as independent {naive:.5f} "
      f"({se / naive:.2f} times smaller than it should be)")'''


def cells() -> list[tuple[str, str]]:
    s = json.loads((config.PROCESSED / "summary.json").read_text(encoding="utf-8"))
    d, f, e1, e2, rec = s["data"], s["funnel"], s["exp1"], s["exp2"], s["recovery"]
    intro = f"""# Mobile-wallet funnel: a walkthrough

**The question.** In a Pakistani mobile-wallet app, where do people drop out between installing it and making a first transaction, who keeps using it, and did two product changes (a simpler CNIC check and a bill-payment reminder) work?

**The data are simulated, and say so.** No wallet provider publishes user-level data, so the app's year ({d['installs']:,} installs in 2025) comes from a model with planted behaviour, with four settings tuned to real State Bank of Pakistan and World Bank Findex figures. Because every effect was planted, the analysis can be checked against the truth.

**Short answer.** {f['activated_share']:.1%} of installs make a first transaction within 30 days, and the biggest loss is at {f['biggest_loss_step']}. The simpler CNIC check adds {e1['diff'] * 100:+.1f} percentage points (95% CI {e1['ci_low'] * 100:+.1f} to {e1['ci_high'] * 100:+.1f}); the reminder adds {e2['cuped_diff']:+.2f} bill payments per user. The analysis's intervals covered {rec['covered']} of {rec['quantities']} planted values.

This notebook rebuilds the app from the raw files and works the main numbers out by hand, checking each against the committed results. The full pipeline is `python -m walletfunnel all`."""
    limits = ("## 15. Limits\n\n"
              "- **Simulated users.** The findings describe the simulated app; a real one would differ in every effect size.\n"
              "- **Four real anchors.** Women's share of accounts, the province mix and the activity of older accounts (State Bank), and the "
              "gender gap in account ownership (Findex). Everything else is an assumption.\n"
              "- **Associations.** The churn drivers would need an experiment before anyone acted on them.\n"
              "- **Clean experiments.** No novelty effects, no interference between users, no logging bugs.\n"
              "- **One treated province.** The Sindh estimate assumes no shocks shared by a province and a month; the placebo tests check that.")
    return [
        ("markdown", intro),
        ("code", SETUP),
        ("markdown", "## 1. The real anchors\n\nFour settings are solved so that the app matches real figures: the women's share of installs, the women's coefficient at the CNIC step, the province mix and the base monthly churn. The State Bank counts every account opened in the last 180 days as active, so the churn is matched on accounts more than six months old."),
        ("code", ANCHORS),
        ("markdown", "## 2. The funnel\n\nA step counts if it happens within 30 days of install, so only installs with 30 days before the data cut are used. Experiment 1's treatment arm is left out: it saw a different CNIC check."),
        ("code", FUNNEL),
        ("markdown", "## 3. Where women fall behind\n\nOnly the overall gap is anchored to real data (Findex); how it splits across the steps is planted."),
        ("code", GAP),
        ("markdown", "## 4. What goes with each step\n\nA logistic model of each step among the people who reached the step before. The analysis is not told which terms matter where; here the CNIC step is shown beside the planted values."),
        ("code", DRIVERS),
        ("markdown", "## 5. Who stays\n\nA user has left once two calendar months pass with no transaction and none follows. Kaplan-Meier curves by the type of the first transaction:"),
        ("code", SURVIVAL),
        ("markdown", "## 6. What goes with leaving\n\nA Poisson model of each user-month's churn with errors clustered by user gives risk ratios. They are associations: a real team would test before steering users to a bill payment."),
        ("code", CHURN),
        ("markdown", "## 7. Experiment 1: a simpler CNIC check\n\nEveryone installing in September and October was split at install. The guardrail is a non-inferiority question: the one-sided 95% upper bound of the rise in fraud flags must stay under the margin."),
        ("code", EXP1),
        ("markdown", "## 8. Where the effect differs\n\nInteractions are tested on the log-odds scale: in percentage points, the same change looks bigger wherever a step's rate is nearer one half. Holm's correction keeps the chance of any false alarm across the three tests at 5%."),
        ("code", SEGMENTS),
        ("markdown", "## 9. Experiment 2 and CUPED\n\nA user's bill payments before the test predict their payments during it. Subtracting that predictable part leaves the effect unchanged and the noise smaller."),
        ("code", CUPED),
        ("markdown", "## 10. Peeking\n\nChecking a running test every day and stopping at the first p < 0.05 turns a 5% false-alarm rate into something much larger."),
        ("code", PEEKING),
        ("markdown", "## 11. Checking the analysis\n\nThe committed tables compare every estimate with its planted value, and repeat the experiments on 20 more simulated years to show the power each test really had."),
        ("code", RECOVERY),
        ("markdown", "## 12. Going further: stopping early, properly\n\nO'Brien-Fleming boundaries spend the 5% false-alarm budget slowly, so early looks need overwhelming evidence; the always-valid p-value (mSPRT) may be checked every day. Both are worked out here from their formulas and checked against the committed results."),
        ("code", SEQUENTIAL),
        ("markdown", "## 13. A launch that was not randomised\n\nMore cash-in agents arrived in Sindh on 1 July. Difference-in-differences compares Sindh's change with the other provinces' change; the event study shows whether they moved together before July."),
        ("code", LAUNCH),
        ("markdown", "## 14. The delta method\n\nUsers were randomised, but a share of transactions counts each transaction. Users are the independent units, so the standard error must come from them."),
        ("code", DELTA),
        ("markdown", limits),
    ]


def _merge_streams(notebook) -> None:
    """Join consecutive printed outputs of a cell into one. The kernel may deliver a line and its newline separately, which would
    make the saved file differ from run to run for no reason."""
    for cell in notebook.cells:
        if cell.cell_type != "code":
            continue
        merged = []
        for output in cell.outputs:
            if merged and output.output_type == "stream" and merged[-1].output_type == "stream" and merged[-1].name == output.name:
                merged[-1].text += output.text
            else:
                merged.append(output)
        cell.outputs = merged


def build(execute: bool = True) -> None:
    import nbformat
    from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

    notebook_cells = []
    for number, (kind, source) in enumerate(cells(), 1):
        cell = new_code_cell(source) if kind == "code" else new_markdown_cell(source)
        cell["id"] = f"cell-{number:02d}"
        notebook_cells.append(cell)
    notebook = new_notebook(cells=notebook_cells, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                                           "language_info": {"name": "python"}})
    if execute:
        from nbclient import NotebookClient
        config.NOTEBOOKS.mkdir(parents=True, exist_ok=True)
        NotebookClient(notebook, timeout=900, kernel_name="python3", record_timing=False,
                       resources={"metadata": {"path": str(config.NOTEBOOKS)}}).execute()
        _merge_streams(notebook)
    text = nbformat.writes(notebook)
    PATH.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8", newline="\n")      # Unix line endings on every machine


def run() -> None:
    build(execute=True)
    print(f"[notebook] wrote {PATH.relative_to(config.ROOT)}")
